"""Core L2 co-simulation orchestrator (PLC polling + command routing + SolidWorks sync + SSE).

Key safety & concurrency guarantees:
  - PLC polling loop runs at 25 Hz (40 ms) completely decoupled from SolidWorks COM rebuilds.
  - Rising-edge inputs (CarCall, HallUp, HallDown, SimReset, FaultReset) are cleanly pulsed
    for >= 180 ms (> 100 ms OB30 cycle) and automatically cleared.
  - Dead-man inspection jog inputs (InspectionUp, InspectionDown) auto-release to FALSE if
    no keepalive arrives within 1.5 s (browser crash, tab blur, or network disconnect).
  - Hard safety interlocks are audited on every single PLC sample.
"""

from __future__ import annotations

import collections
import queue
import statistics
import threading
import time
from typing import Any

from bridge.plc_client import PLCBackend
from bridge.protocol import (
    STATE_NAMES,
    CmdState,
    ElevatorSnapshot,
    check_hard_interlocks,
    clamp_time_scale,
    encode_cmd_area,
)
from bridge.sw_driver import SolidWorksDriver

_ALLOWED_TOGGLES = {
    "system_enable",
    "door_open_btn",
    "door_close_btn",
    "door_safety_edge",
    "overload",
    "fire_recall",
    "emergency_stop",
    "inspection_mode",
}

_ALLOWED_PULSES = {
    "door_open_btn",
    "door_close_btn",
    "sim_reset",
    "fault_reset",
    "door_safety_edge",
}


class CoSimEngine:
    """Thread-safe coordinator between PLC backend, SolidWorks COM driver, and Web HMI."""

    def __init__(
        self,
        plc: PLCBackend,
        sw_driver: SolidWorksDriver | None = None,
        *,
        poll_hz: float = 25.0,
        initial_scale: float | None = None,
        jog_watchdog_s: float = 1.5,
    ) -> None:
        self.plc = plc
        self.sw_driver = sw_driver
        self.poll_interval_s = 1.0 / max(5.0, float(poll_hz))
        self.jog_watchdog_s = float(jog_watchdog_s)
        self._initial_scale = initial_scale

        self._lock = threading.Lock()
        self._stop_evt = threading.Event()
        self._cmd_dirty_evt = threading.Event()
        self._plc_thread: threading.Thread | None = None

        self._base_cmd = CmdState()
        self._last_written_bytes: bytes | None = None
        self._pulses: dict[str, float] = {}  # key -> monotonic expiry
        self._jog_up_until = 0.0
        self._jog_down_until = 0.0

        self._snapshot: ElevatorSnapshot | None = None
        self._prev_state_code: int | None = None
        self._prev_floor: int | None = None
        self._prev_heartbeat: int | None = None
        self._hb_last_change_ts = 0.0

        self._rtt_window_ms: collections.deque[float] = collections.deque(maxlen=100)
        self._plc_reads = 0
        self._plc_errors = 0
        self._last_plc_error = ""
        self._interlock_violations = 0
        self._events: collections.deque[dict[str, Any]] = collections.deque(maxlen=80)

        self._sse_clients: list[queue.Queue[dict[str, Any]]] = []
        self._last_broadcast_ts = 0.0
        self._start_ts = time.time()

    def _log_event_locked(self, level: str, text: str) -> None:
        self._events.appendleft(
            {
                "ts": time.strftime("%H:%M:%S"),
                "level": level,
                "text": text,
            }
        )

    def start(self) -> None:
        self.plc.connect()
        snap, rtt_ms = self.plc.read_snapshot()
        with self._lock:
            self._snapshot = snap
            self._rtt_window_ms.append(rtt_ms)
            self._plc_reads = 1
            self._prev_state_code = snap.state_code
            self._prev_floor = snap.current_floor
            self._prev_heartbeat = snap.heartbeat
            self._hb_last_change_ts = time.monotonic()

            # Sync initial latching toggles from live PLC so attaching doesn't clobber active state
            init_cmd = snap.cmd_state()
            init_cmd.car_call = [False] * 5
            init_cmd.hall_up = [False] * 5
            init_cmd.hall_down = [False] * 5
            init_cmd.sim_reset = False
            init_cmd.fault_reset = False
            init_cmd.inspection_up = False
            init_cmd.inspection_down = False
            if self._initial_scale is not None:
                init_cmd.sim_time_scale = clamp_time_scale(self._initial_scale)
            elif init_cmd.sim_time_scale < 0.5 or init_cmd.sim_time_scale > 3.0:
                init_cmd.sim_time_scale = 1.0
            self._base_cmd = init_cmd
            self._last_written_bytes = None
            self._log_event_locked("info", f"已连接 PLC ({self.plc.endpoint_label})，当前 {snap.current_floor}F")

        if self.sw_driver is not None:
            self.sw_driver.start()
            self.sw_driver.submit_snapshot(snap)
            sw_m = self.sw_driver.get_metrics()
            with self._lock:
                if sw_m["connected"]:
                    self._log_event_locked("info", f"已连接 SolidWorks {sw_m['version']} COM 实时驱动")
                else:
                    self._log_event_locked("warn", f"SolidWorks COM 未就绪：{sw_m['last_error']}")

        self._stop_evt.clear()
        self._plc_thread = threading.Thread(target=self._plc_loop, name="PLC-PollLoop", daemon=True)
        self._plc_thread.start()

    def stop(self) -> None:
        self._stop_evt.set()
        self._cmd_dirty_evt.set()
        if self._plc_thread is not None:
            self._plc_thread.join(timeout=3.0)
            self._plc_thread = None
        # Ensure dead-man jog switches are released cleanly on shutdown
        try:
            with self._lock:
                self._jog_up_until = 0.0
                self._jog_down_until = 0.0
                self._pulses.clear()
                safe_cmd = self._build_effective_cmd_locked(time.monotonic())
            if self.plc.is_connected():
                self.plc.write_cmd(safe_cmd)
        except Exception:
            pass
        if self.sw_driver is not None:
            self.sw_driver.stop()
        self.plc.close()

    def _build_effective_cmd_locked(self, now: float) -> CmdState:
        cmd = self._base_cmd.copy()
        expired = [k for k, exp in self._pulses.items() if now >= exp]
        for k in expired:
            self._pulses.pop(k, None)

        for key in self._pulses:
            if key.startswith("car:"):
                f = int(key.split(":")[1])
                cmd.car_call[f - 1] = True
            elif key.startswith("hall_up:"):
                f = int(key.split(":")[1])
                cmd.hall_up[f - 1] = True
            elif key.startswith("hall_down:"):
                f = int(key.split(":")[1])
                cmd.hall_down[f - 1] = True
            elif key == "door_open_btn":
                cmd.door_open_btn = True
            elif key == "door_close_btn":
                cmd.door_close_btn = True
            elif key == "sim_reset":
                cmd.sim_reset = True
            elif key == "fault_reset":
                cmd.fault_reset = True
            elif key == "door_safety_edge":
                cmd.door_safety_edge = True

        cmd.inspection_up = now < self._jog_up_until
        cmd.inspection_down = now < self._jog_down_until
        return cmd

    def _plc_loop(self) -> None:
        while not self._stop_evt.is_set():
            loop_t0 = time.monotonic()
            try:
                if not self.plc.is_connected():
                    self.plc.connect()

                with self._lock:
                    eff_cmd = self._build_effective_cmd_locked(time.monotonic())
                    eff_bytes = encode_cmd_area(eff_cmd)
                    need_write = eff_bytes != self._last_written_bytes

                if need_write:
                    w_rtt = self.plc.write_cmd(eff_cmd)
                    with self._lock:
                        self._last_written_bytes = eff_bytes
                        self._rtt_window_ms.append(w_rtt)

                snap, r_rtt = self.plc.read_snapshot()
                now_mono = time.monotonic()
                important_change = False

                with self._lock:
                    self._snapshot = snap
                    self._plc_reads += 1
                    self._rtt_window_ms.append(r_rtt)
                    self._last_plc_error = ""

                    if self._prev_heartbeat is None or snap.heartbeat != self._prev_heartbeat:
                        self._prev_heartbeat = snap.heartbeat
                        self._hb_last_change_ts = now_mono

                    if self._prev_state_code != snap.state_code:
                        en, zh = STATE_NAMES.get(snap.state_code, (str(snap.state_code), "未知"))
                        self._log_event_locked("state", f"状态切换 → {en} ({zh}) @ {snap.current_floor}F")
                        self._prev_state_code = snap.state_code
                        important_change = True

                    if self._prev_floor != snap.current_floor:
                        self._prev_floor = snap.current_floor
                        important_change = True

                    violations = check_hard_interlocks(snap)
                    if violations:
                        self._interlock_violations += len(violations)
                        for v in violations:
                            self._log_event_locked("error", f"硬互锁告警: {v}")
                        important_change = True

                if self.sw_driver is not None:
                    self.sw_driver.submit_snapshot(snap)

                if important_change or (now_mono - self._last_broadcast_ts >= 0.065):
                    self._broadcast_state()
                    self._last_broadcast_ts = now_mono

            except Exception as exc:  # noqa: BLE001
                with self._lock:
                    self._plc_errors += 1
                    self._last_plc_error = str(exc)
                time.sleep(0.25)

            elapsed = time.monotonic() - loop_t0
            wait_s = max(0.005, self.poll_interval_s - elapsed)
            self._cmd_dirty_evt.wait(timeout=wait_s)
            self._cmd_dirty_evt.clear()

    # ------------------------------------------------------------------
    # Public Control Actions (Web API & Automated Acceptance Scripts)
    # ------------------------------------------------------------------
    def pulse_call(self, kind: str, floor: int, duration_s: float = 0.22) -> None:
        floor = int(floor)
        if not (1 <= floor <= 5):
            raise ValueError(f"floor must be 1..5, got {floor}")
        if kind == "hall_up" and floor == 5:
            raise ValueError("5F has no HallUp call button")
        if kind == "hall_down" and floor == 1:
            raise ValueError("1F has no HallDown call button")
        if kind not in ("car", "hall_up", "hall_down"):
            raise ValueError(f"Unsupported call kind: {kind}")

        label_map = {"car": f"轿内选层 {floor}F", "hall_up": f"厅外 {floor}F 上呼", "hall_down": f"厅外 {floor}F 下呼"}
        with self._lock:
            self._pulses[f"{kind}:{floor}"] = time.monotonic() + max(0.15, float(duration_s))
            self._log_event_locked("cmd", f"按下 {label_map[kind]}")
        self._cmd_dirty_evt.set()

    def pulse_button(self, name: str, duration_s: float = 0.25) -> None:
        if name not in _ALLOWED_PULSES:
            raise ValueError(f"Unsupported pulse button: {name}")
        with self._lock:
            self._pulses[name] = time.monotonic() + max(0.15, min(3.0, float(duration_s)))
            if name == "sim_reset":
                # Also clear latched UI safety toggles on full simulation reset
                self._base_cmd.use_external_sensor = False
                self._base_cmd.door_safety_edge = False
                self._base_cmd.overload = False
                self._base_cmd.fire_recall = False
                self._base_cmd.emergency_stop = False
                self._base_cmd.inspection_mode = False
                self._base_cmd.system_enable = True
                self._jog_up_until = 0.0
                self._jog_down_until = 0.0
            self._log_event_locked("cmd", f"触发脉冲 {name} ({int(duration_s * 1000)}ms)")
        self._cmd_dirty_evt.set()

    def set_toggle(self, name: str, value: bool) -> None:
        if name not in _ALLOWED_TOGGLES:
            raise ValueError(f"Unsupported toggle: {name}")
        val = bool(value)
        with self._lock:
            setattr(self._base_cmd, name, val)
            if name == "inspection_mode" and not val:
                self._jog_up_until = 0.0
                self._jog_down_until = 0.0
            self._log_event_locked("cmd", f"切换 {name} = {'ON' if val else 'OFF'}")
        self._cmd_dirty_evt.set()

    def set_jog(self, direction: str, active: bool) -> None:
        if direction not in ("up", "down"):
            raise ValueError(f"Invalid jog direction: {direction}")
        now = time.monotonic()
        with self._lock:
            if direction == "up":
                self._jog_up_until = (now + self.jog_watchdog_s) if active else 0.0
            else:
                self._jog_down_until = (now + self.jog_watchdog_s) if active else 0.0
        self._cmd_dirty_evt.set()

    def set_time_scale(self, scale: float) -> float:
        clamped = clamp_time_scale(scale)
        with self._lock:
            self._base_cmd.sim_time_scale = clamped
            self._log_event_locked("cmd", f"仿真倍速调整为 {clamped:.1f}x")
        self._cmd_dirty_evt.set()
        return clamped

    def inject_overtravel(self, mode: str) -> None:
        """Test TC-15 UpperLimit/LowerLimit protection via Cmd.UseExternalSensor."""
        if mode not in ("upper", "lower", "clear"):
            raise ValueError(f"Invalid overtravel mode: {mode}")
        if mode in ("upper", "lower"):
            pos = 12200.0 if mode == "upper" else -200.0
            with self._lock:
                self._base_cmd.use_external_sensor = True
                self._log_event_locked("warn", f"注入越程故障 ({mode}: CarPos={pos:.0f}mm)")
            self.plc.write_ext_sensor(pos, 2.0)
            self._cmd_dirty_evt.set()
        else:
            # Clamp back into safe range first, let PLC observe safe position, then restore internal shaft
            with self._lock:
                cur_pos = self._snapshot.car_pos_mm if self._snapshot else 0.0
            safe_pos = 12000.0 if cur_pos > 12000.0 else (0.0 if cur_pos < 0.0 else cur_pos)
            self.plc.write_ext_sensor(safe_pos, 2.0)
            time.sleep(0.18)
            with self._lock:
                self._base_cmd.use_external_sensor = False
                self._log_event_locked("info", f"恢复内置虚拟井道传感器 (CarPos={safe_pos:.0f}mm)")
            self._cmd_dirty_evt.set()

    def set_sw_config(self, *, ropes_enabled: bool | None = None, paused: bool | None = None) -> dict[str, Any]:
        if self.sw_driver is None:
            return {"enabled": False, "connected": False}
        if ropes_enabled is not None:
            self.sw_driver.set_ropes_enabled(ropes_enabled)
            with self._lock:
                self._log_event_locked("info", f"SolidWorks 动态钢丝绳: {'开启' if ropes_enabled else '抑制(高速模式)'}")
        if paused is not None:
            self.sw_driver.set_paused(paused)
            with self._lock:
                self._log_event_locked("info", f"SolidWorks 实时驱动: {'已暂停' if paused else '已恢复'}")
        return self.sw_driver.get_metrics()

    # ------------------------------------------------------------------
    # State Snapshot & SSE Subscribers
    # ------------------------------------------------------------------
    def get_snapshot(self) -> ElevatorSnapshot:
        with self._lock:
            if self._snapshot is None:
                raise RuntimeError("Engine not started yet")
            return self._snapshot

    def get_state_payload(self) -> dict[str, Any]:
        with self._lock:
            snap = self._snapshot
            rtt_list = list(self._rtt_window_ms)
            rtt_mean = statistics.mean(rtt_list) if rtt_list else 0.0
            rtt_p95 = sorted(rtt_list)[max(0, int(len(rtt_list) * 0.95) - 1)] if rtt_list else 0.0
            hb_alive = (time.monotonic() - self._hb_last_change_ts) < 2.0
            plc_info = {
                "mode": self.plc.mode_name,
                "endpoint": self.plc.endpoint_label,
                "connected": self.plc.is_connected(),
                "heartbeat_alive": hb_alive,
                "reads_count": self._plc_reads,
                "errors_count": self._plc_errors,
                "rtt_mean_ms": round(rtt_mean, 2),
                "rtt_p95_ms": round(rtt_p95, 2),
                "last_error": self._last_plc_error,
                "interlock_violations": self._interlock_violations,
            }
            events = list(self._events)
            uptime_s = round(time.time() - self._start_ts, 1)

        sw_info = (
            self.sw_driver.get_metrics()
            if self.sw_driver is not None
            else {"enabled": False, "connected": False, "paused": False, "ropes_enabled": False}
        )
        return {
            "uptime_s": uptime_s,
            "plc": plc_info,
            "sw": sw_info,
            "data": snap.to_dict() if snap is not None else None,
            "events": events[:25],
        }

    def subscribe_sse(self) -> queue.Queue[dict[str, Any]]:
        q: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=4)
        with self._lock:
            self._sse_clients.append(q)
        return q

    def unsubscribe_sse(self, q: queue.Queue[dict[str, Any]]) -> None:
        with self._lock:
            if q in self._sse_clients:
                self._sse_clients.remove(q)

    def _broadcast_state(self) -> None:
        with self._lock:
            clients = list(self._sse_clients)
        if not clients:
            return
        payload = self.get_state_payload()
        for q in clients:
            try:
                if q.full():
                    try:
                        q.get_nowait()
                    except queue.Empty:
                        pass
                q.put_nowait(payload)
            except queue.Full:
                pass
