"""PLC runtime backends: live S7-PLCSIM Advanced (python-snap7) and isomorphic MockPLC mirror.

MockPLCBackend faithfully ports all 5 TIA Portal S7-1500 SCL blocks:
  - FB_VirtualShaft
  - FB_CallQueue
  - FB_Dispatcher
  - FB_ElevatorFSM
  - Main (OB1) + Cyclic_100ms (OB30)
so that offline tests and no-Siemens demos exhibit identical state transitions & kinematics.
"""

from __future__ import annotations

import math
import struct
import threading
import time
from abc import ABC, abstractmethod

from bridge.protocol import (
    DB_NUM,
    DB_SIZE,
    STATE_DOOR_CLOSING,
    STATE_DOOR_HOLD,
    STATE_DOOR_OPENING,
    STATE_FAULT_ESTOP,
    STATE_FIRE_RECALL,
    STATE_IDLE,
    STATE_INSPECTION,
    STATE_LEVEL_STOP,
    STATE_PREPARE_RUN,
    STATE_RUN_HIGH,
    STATE_RUN_LOW,
    CmdState,
    ElevatorSnapshot,
    clamp_time_scale,
    decode_db100,
    encode_cmd_area,
)

# Fire recall sub-states matching FB_ElevatorFSM.scl
_FIRE_STOP_STABILIZE = 0
_FIRE_DOOR_CLOSING = 1
_FIRE_PREPARE_DOWN = 2
_FIRE_RUN_HIGH = 3
_FIRE_RUN_LOW = 4
_FIRE_LEVEL_STOP_1F = 5
_FIRE_OPEN_HOLD_1F = 6

# Shared contract constants matching specs/dimensions.yaml & FB_*.scl
_FLOOR_HEIGHT_MM = 3000.0
_TRAVEL_MIN_MM = 0.0
_TRAVEL_MAX_MM = 12000.0
_HIGH_SPEED_MM_S = 1000.0
_LOW_SPEED_MM_S = 200.0
_DOOR_SPEED_MM_S = 300.0
_DOOR_CLOSED_MM = 2.0
_DOOR_MAX_OPEN_MM = 450.0
_DOOR_CLOSED_THRESH_MM = 5.0
_DOOR_OPENED_THRESH_MM = 445.0
_DECEL_DIST_MM = 400.0
_LEVEL_TOL_MM = 10.0
_BRAKE_DELAY_MS = 200
_DOOR_HOLD_MS = 3000
_SHEAVE_RADIUS_MM = 300.0
_RAD_TO_DEG = 57.29578
_UPPER_LIMIT_MM = 12150.0
_LOWER_LIMIT_MM = -150.0


class PLCBackend(ABC):
    """Common interface for live S7-1500 PLC and offline Mock PLC."""

    mode_name: str = "unknown"
    endpoint_label: str = ""

    @abstractmethod
    def connect(self) -> None: ...

    @abstractmethod
    def close(self) -> None: ...

    @abstractmethod
    def is_connected(self) -> bool: ...

    @abstractmethod
    def read_snapshot(self) -> tuple[ElevatorSnapshot, float]:
        """Return (snapshot, rtt_ms)."""

    @abstractmethod
    def write_cmd(self, cmd: CmdState) -> float:
        """Write 14-byte Cmd area and return rtt_ms."""

    @abstractmethod
    def write_ext_sensor(self, car_pos_mm: float, door_open_mm: float = 2.0) -> float:
        """Write external sensor override (DB100 bytes 14..21) and return rtt_ms."""


class Snap7PLCBackend(PLCBackend):
    """Live Siemens S7-PLCSIM Advanced V9.0 client over S7 TCP protocol (python-snap7)."""

    mode_name = "plcsim"

    def __init__(self, host: str = "192.168.0.1", rack: int = 0, slot: int = 1) -> None:
        self.host = host
        self.rack = rack
        self.slot = slot
        self.endpoint_label = f"S7-PLCSIM {host} (R{rack}/S{slot})"
        self._lock = threading.Lock()
        self._client = None

    def connect(self) -> None:
        import snap7

        with self._lock:
            if self._client is not None:
                try:
                    if self._client.get_connected():
                        return
                except Exception:
                    pass
                try:
                    self._client.destroy()
                except Exception:
                    pass
            client = snap7.client.Client()
            client.connect(self.host, self.rack, self.slot)
            if not client.get_connected():
                raise RuntimeError(
                    f"Failed to connect to S7 PLC at {self.host} (rack={self.rack}, slot={self.slot})"
                )
            self._client = client

    def close(self) -> None:
        with self._lock:
            if self._client is not None:
                try:
                    if self._client.get_connected():
                        self._client.disconnect()
                except Exception:
                    pass
                try:
                    self._client.destroy()
                except Exception:
                    pass
                self._client = None

    def is_connected(self) -> bool:
        with self._lock:
            if self._client is None:
                return False
            try:
                return bool(self._client.get_connected())
            except Exception:
                return False

    def read_snapshot(self) -> tuple[ElevatorSnapshot, float]:
        with self._lock:
            if self._client is None or not self._client.get_connected():
                raise ConnectionError("Snap7 client not connected")
            t0 = time.perf_counter()
            raw = self._client.db_read(DB_NUM, 0, DB_SIZE)
            rtt_ms = (time.perf_counter() - t0) * 1000.0
            return decode_db100(raw), rtt_ms

    def write_cmd(self, cmd: CmdState) -> float:
        payload = encode_cmd_area(cmd)
        with self._lock:
            if self._client is None or not self._client.get_connected():
                raise ConnectionError("Snap7 client not connected")
            t0 = time.perf_counter()
            self._client.db_write(DB_NUM, 0, bytearray(payload))
            return (time.perf_counter() - t0) * 1000.0

    def write_ext_sensor(self, car_pos_mm: float, door_open_mm: float = 2.0) -> float:
        payload = struct.pack(">ff", float(car_pos_mm), float(door_open_mm))
        with self._lock:
            if self._client is None or not self._client.get_connected():
                raise ConnectionError("Snap7 client not connected")
            t0 = time.perf_counter()
            self._client.db_write(DB_NUM, 14, bytearray(payload))
            return (time.perf_counter() - t0) * 1000.0


class MockPLCBackend(PLCBackend):
    """Exact Python mirror of S7-1500 Main + FB_CallQueue + FB_Dispatcher + FB_ElevatorFSM + FB_VirtualShaft."""

    mode_name = "mock"

    def __init__(self, *, realtime: bool = True, initial_scale: float = 1.0) -> None:
        self.realtime = realtime
        self.endpoint_label = "Mock S7-1500 SCL Mirror (100ms OB30)"
        self._lock = threading.Lock()
        self._connected = False
        self._last_wall_ts = time.monotonic()
        self._accum_s = 0.0

        # Cmd image
        self._cmd = CmdState(sim_time_scale=clamp_time_scale(initial_scale))

        # Runtime DB state (Main + OB30)
        self._prev_sim_reset = False
        self._prev_fault_reset = False
        self._clear_floor = 0
        self._clear_car = False
        self._clear_hall_up = False
        self._clear_hall_down = False
        self._heartbeat = 0

        # FB_VirtualShaft state
        self._vs_initialized = False
        self._vs_car_pos_mm = _TRAVEL_MIN_MM
        self._vs_door_open_mm = _DOOR_CLOSED_MM
        self._ext_car_pos_mm = _TRAVEL_MIN_MM
        self._ext_door_open_mm = _DOOR_CLOSED_MM

        # FB_CallQueue state
        self._q_car = [False] * 5
        self._q_up = [False] * 5
        self._q_down = [False] * 5
        self._q_prev_car = [False] * 5
        self._q_prev_up = [False] * 5
        self._q_prev_down = [False] * 5

        # FB_ElevatorFSM state
        self._fsm_state = STATE_IDLE
        self._fsm_dir = 0
        self._fsm_target = 0
        self._fsm_timer_ms = 0
        self._fsm_fire_sub = _FIRE_STOP_STABILIZE

        # Published DB100 areas (Actuator + SimSensor + Telemetry)
        self._act_motor_up = False
        self._act_motor_down = False
        self._act_speed_high = False
        self._act_speed_low = False
        self._act_brake_release = False
        self._act_door_open = False
        self._act_door_close = False
        self._act_alarm_buzzer = False
        self._act_car_lamp = [False] * 5
        self._act_up_lamp = [False] * 5
        self._act_down_lamp = [False] * 5

        self._snapshot = self._scan_once(delta_ticks=0)

    def connect(self) -> None:
        with self._lock:
            self._connected = True
            self._last_wall_ts = time.monotonic()

    def close(self) -> None:
        with self._lock:
            self._connected = False

    def is_connected(self) -> bool:
        with self._lock:
            return self._connected

    def step_ticks(self, ticks: int = 1) -> ElevatorSnapshot:
        """Deterministic OB30/OB1 scan helper for offline unit tests."""
        with self._lock:
            if ticks <= 0:
                self._snapshot = self._scan_once(delta_ticks=0)
            else:
                for _ in range(ticks):
                    self._snapshot = self._scan_once(delta_ticks=1)
            return self._snapshot

    def _consume_wall_ticks(self) -> int:
        if not self.realtime:
            return 0
        now = time.monotonic()
        dt = max(0.0, now - self._last_wall_ts)
        self._last_wall_ts = now
        self._accum_s += dt
        ticks = int(self._accum_s // 0.1)
        if ticks > 0:
            self._accum_s -= ticks * 0.1
        return min(ticks, 5)

    def read_snapshot(self) -> tuple[ElevatorSnapshot, float]:
        t0 = time.perf_counter()
        with self._lock:
            ticks = self._consume_wall_ticks()
            if ticks > 1:
                for _ in range(ticks):
                    self._snapshot = self._scan_once(delta_ticks=1)
            else:
                self._snapshot = self._scan_once(delta_ticks=ticks)
            snap = self._snapshot
        return snap, (time.perf_counter() - t0) * 1000.0

    def write_cmd(self, cmd: CmdState) -> float:
        t0 = time.perf_counter()
        with self._lock:
            self._cmd = cmd.copy()
            ticks = self._consume_wall_ticks()
            if ticks > 1:
                for _ in range(ticks):
                    self._snapshot = self._scan_once(delta_ticks=1)
            else:
                self._snapshot = self._scan_once(delta_ticks=ticks)
        return (time.perf_counter() - t0) * 1000.0

    def write_ext_sensor(self, car_pos_mm: float, door_open_mm: float = 2.0) -> float:
        t0 = time.perf_counter()
        with self._lock:
            self._ext_car_pos_mm = float(car_pos_mm)
            self._ext_door_open_mm = float(door_open_mm)
            self._snapshot = self._scan_once(delta_ticks=0)
        return (time.perf_counter() - t0) * 1000.0

    def _scan_once(self, delta_ticks: int) -> ElevatorSnapshot:
        cmd = self._cmd
        reset_pulse = cmd.sim_reset and (not self._prev_sim_reset)
        self._prev_sim_reset = cmd.sim_reset

        fault_reset_pulse = cmd.fault_reset and (not self._prev_fault_reset)
        self._prev_fault_reset = cmd.fault_reset

        time_scale = clamp_time_scale(cmd.sim_time_scale)
        delta_sim_ms = int(round(delta_ticks * 100.0 * time_scale))

        # ------------------------------------------------------------------
        # 1. FB_VirtualShaft
        # ------------------------------------------------------------------
        if (not self._vs_initialized) or reset_pulse:
            self._vs_car_pos_mm = _TRAVEL_MIN_MM
            self._vs_door_open_mm = _DOOR_CLOSED_MM
            self._vs_initialized = True
        elif (not cmd.use_external_sensor) and (delta_ticks > 0):
            dt_s = delta_ticks * 0.1 * time_scale
            vel = 0.0
            if self._act_brake_release:
                if self._act_speed_high:
                    vel = _HIGH_SPEED_MM_S
                elif self._act_speed_low:
                    vel = _LOW_SPEED_MM_S

            prev_pos = self._vs_car_pos_mm
            new_pos = prev_pos
            if self._act_motor_up and (not self._act_motor_down):
                new_pos = prev_pos + vel * dt_s
            elif self._act_motor_down and (not self._act_motor_up):
                new_pos = prev_pos - vel * dt_s

            if self._act_speed_low and (1 <= self._fsm_target <= 5):
                target_pos = (self._fsm_target - 1) * _FLOOR_HEIGHT_MM
                if self._act_motor_up and (prev_pos <= target_pos) and (new_pos >= target_pos):
                    new_pos = target_pos
                elif self._act_motor_down and (prev_pos >= target_pos) and (new_pos <= target_pos):
                    new_pos = target_pos

            new_pos = max(_TRAVEL_MIN_MM, min(_TRAVEL_MAX_MM, new_pos))
            self._vs_car_pos_mm = new_pos

            if self._act_door_open and (not self._act_door_close):
                self._vs_door_open_mm += _DOOR_SPEED_MM_S * dt_s
            elif self._act_door_close and (not self._act_door_open):
                self._vs_door_open_mm -= _DOOR_SPEED_MM_S * dt_s
            self._vs_door_open_mm = max(_DOOR_CLOSED_MM, min(_DOOR_MAX_OPEN_MM, self._vs_door_open_mm))

        if cmd.use_external_sensor:
            cur_pos = self._ext_car_pos_mm
            cur_door = self._ext_door_open_mm
            self._vs_car_pos_mm = cur_pos
            self._vs_door_open_mm = cur_door
        else:
            cur_pos = self._vs_car_pos_mm
            cur_door = self._vs_door_open_mm

        floor_idx = int(round(cur_pos / _FLOOR_HEIGHT_MM)) + 1
        floor_idx = max(1, min(5, floor_idx))
        nearest_floor_pos = (floor_idx - 1) * _FLOOR_HEIGHT_MM
        at_lvl = abs(cur_pos - nearest_floor_pos) <= _LEVEL_TOL_MM

        raw_deg = (cur_pos / _SHEAVE_RADIUS_MM) * _RAD_TO_DEG
        turns = math.trunc(raw_deg / 360.0)
        mod_deg = raw_deg - (turns * 360.0)
        if mod_deg < 0.0:
            mod_deg += 360.0

        door_closed_limit = cur_door <= _DOOR_CLOSED_THRESH_MM
        door_opened_limit = cur_door >= _DOOR_OPENED_THRESH_MM
        upper_limit = cur_pos >= _UPPER_LIMIT_MM
        lower_limit = cur_pos <= _LOWER_LIMIT_MM
        cwt_pos_mm = _TRAVEL_MAX_MM - cur_pos
        hall_door_open = [
            cur_door if (at_lvl and (f == floor_idx)) else _DOOR_CLOSED_MM for f in range(1, 6)
        ]

        # ------------------------------------------------------------------
        # 2. FB_CallQueue
        # ------------------------------------------------------------------
        clear_all = (
            reset_pulse
            or cmd.emergency_stop
            or upper_limit
            or lower_limit
            or cmd.inspection_mode
            or cmd.fire_recall
            or (self._fsm_state == STATE_FAULT_ESTOP)
        )
        same_floor_pulse = False
        is_at_door_state = self._fsm_state in (
            STATE_IDLE,
            STATE_DOOR_OPENING,
            STATE_DOOR_HOLD,
            STATE_DOOR_CLOSING,
        )

        if clear_all:
            for idx in range(5):
                self._q_car[idx] = False
                self._q_up[idx] = False
                self._q_down[idx] = False
                self._q_prev_car[idx] = cmd.car_call[idx]
                self._q_prev_up[idx] = cmd.hall_up[idx]
                self._q_prev_down[idx] = cmd.hall_down[idx]
        else:
            if 1 <= self._clear_floor <= 5:
                cf = self._clear_floor - 1
                if self._clear_car:
                    self._q_car[cf] = False
                if self._clear_hall_up:
                    self._q_up[cf] = False
                if self._clear_hall_down:
                    self._q_down[cf] = False

            for i in range(1, 6):
                idx = i - 1
                edge_car = cmd.car_call[idx] and (not self._q_prev_car[idx])
                edge_up = (i <= 4) and cmd.hall_up[idx] and (not self._q_prev_up[idx])
                edge_down = (i >= 2) and cmd.hall_down[idx] and (not self._q_prev_down[idx])

                self._q_prev_car[idx] = cmd.car_call[idx]
                self._q_prev_up[idx] = cmd.hall_up[idx]
                self._q_prev_down[idx] = cmd.hall_down[idx]

                if (i == floor_idx) and is_at_door_state:
                    if edge_car:
                        same_floor_pulse = True
                    if edge_up:
                        if self._fsm_state in (STATE_IDLE, STATE_DOOR_OPENING, STATE_DOOR_HOLD) or self._fsm_dir >= 0:
                            same_floor_pulse = True
                        else:
                            self._q_up[idx] = True
                    if edge_down:
                        if self._fsm_state in (STATE_IDLE, STATE_DOOR_OPENING, STATE_DOOR_HOLD) or self._fsm_dir <= 0:
                            same_floor_pulse = True
                        else:
                            self._q_down[idx] = True
                else:
                    if edge_car:
                        self._q_car[idx] = True
                    if edge_up:
                        self._q_up[idx] = True
                    if edge_down:
                        self._q_down[idx] = True

        self._q_up[4] = False
        self._q_down[0] = False
        self._act_car_lamp = list(self._q_car)
        self._act_up_lamp = list(self._q_up)
        self._act_down_lamp = list(self._q_down)

        # ------------------------------------------------------------------
        # 3. FB_Dispatcher
        # ------------------------------------------------------------------
        is_moving = self._fsm_state in (STATE_RUN_HIGH, STATE_RUN_LOW)
        lock_target = self._fsm_state in (STATE_RUN_LOW, STATE_LEVEL_STOP)

        has_above = False
        has_below = False
        has_current = False
        up_primary = 0
        up_fallback = 0
        dn_primary = 0
        dn_fallback = 0
        best_floor = 0
        best_dist = 99

        for i in range(1, 6):
            idx = i - 1
            any_at_floor = self._q_car[idx] or self._q_up[idx] or self._q_down[idx]
            if any_at_floor:
                if i > floor_idx:
                    has_above = True
                elif i < floor_idx:
                    has_below = True
                else:
                    has_current = True
                if i != floor_idx:
                    dist = abs(i - floor_idx)
                    if (dist < best_dist) or ((dist == best_dist) and (i > floor_idx)):
                        best_dist = dist
                        best_floor = i

            floor_pos = (i - 1) * _FLOOR_HEIGHT_MM
            if not is_moving:
                can_stop_up = i > floor_idx
                can_stop_down = i < floor_idx
            else:
                if (self._fsm_dir == 1) and (i == self._fsm_target) and (floor_pos >= cur_pos - _LEVEL_TOL_MM):
                    can_stop_up = True
                else:
                    can_stop_up = (floor_pos - cur_pos) >= _DECEL_DIST_MM

                if (self._fsm_dir == -1) and (i == self._fsm_target) and (floor_pos <= cur_pos + _LEVEL_TOL_MM):
                    can_stop_down = True
                else:
                    can_stop_down = (cur_pos - floor_pos) >= _DECEL_DIST_MM

            if can_stop_up and (self._q_car[idx] or self._q_up[idx]) and (up_primary == 0):
                up_primary = i
            if can_stop_up and self._q_down[idx]:
                up_fallback = i
            if can_stop_down and (self._q_car[idx] or self._q_down[idx]):
                dn_primary = i
            if can_stop_down and self._q_up[idx] and (dn_fallback == 0):
                dn_fallback = i

        up_target = up_primary if up_primary != 0 else up_fallback
        dn_target = dn_primary if dn_primary != 0 else dn_fallback

        out_dir = self._fsm_dir
        out_target = self._fsm_target
        if lock_target:
            out_dir = self._fsm_dir
            out_target = self._fsm_target
        elif self._fsm_dir == 1:
            if up_target != 0:
                out_dir, out_target = 1, up_target
            elif not is_moving:
                if dn_target != 0:
                    out_dir, out_target = -1, dn_target
                elif has_current:
                    out_dir, out_target = 0, floor_idx
                else:
                    out_dir, out_target = 0, 0
        elif self._fsm_dir == -1:
            if dn_target != 0:
                out_dir, out_target = -1, dn_target
            elif not is_moving:
                if up_target != 0:
                    out_dir, out_target = 1, up_target
                elif has_current:
                    out_dir, out_target = 0, floor_idx
                else:
                    out_dir, out_target = 0, 0
        else:
            if best_floor > floor_idx:
                out_dir, out_target = 1, up_target
            elif (best_floor < floor_idx) and (best_floor != 0):
                out_dir, out_target = -1, dn_target
            elif has_current:
                out_dir, out_target = 0, floor_idx
            else:
                out_dir, out_target = 0, 0

        # ------------------------------------------------------------------
        # 4. FB_ElevatorFSM
        # ------------------------------------------------------------------
        cmd_up = False
        cmd_dn = False
        cmd_high = False
        cmd_low = False
        cmd_brake = False
        cmd_d_open = False
        cmd_d_close = False
        cmd_buzzer = False
        clr_floor = 0
        clr_car = False
        clr_up = False
        clr_down = False

        fault_active = cmd.emergency_stop or upper_limit or lower_limit
        at_floor_overload = cmd.overload and at_lvl

        if reset_pulse:
            self._fsm_state = STATE_IDLE
            self._fsm_dir = 0
            self._fsm_target = 0
            self._fsm_timer_ms = 0
            self._fsm_fire_sub = _FIRE_STOP_STABILIZE

        elif fault_active or (self._fsm_state == STATE_FAULT_ESTOP):
            if fault_active:
                self._fsm_state = STATE_FAULT_ESTOP
                self._fsm_dir = 0
                self._fsm_target = 0
                self._fsm_timer_ms = 0
                self._fsm_fire_sub = _FIRE_STOP_STABILIZE
                cmd_buzzer = True
            elif fault_reset_pulse:
                self._fsm_state = STATE_IDLE
                self._fsm_dir = 0
                self._fsm_target = 0
                self._fsm_timer_ms = 0
                self._fsm_fire_sub = _FIRE_STOP_STABILIZE
                cmd_buzzer = False
            else:
                cmd_buzzer = True

        elif cmd.inspection_mode:
            if self._fsm_state != STATE_INSPECTION:
                self._fsm_state = STATE_INSPECTION
                self._fsm_dir = 0
                self._fsm_target = 0
                self._fsm_timer_ms = 0
                self._fsm_fire_sub = _FIRE_STOP_STABILIZE
            self._fsm_target = 0
            if not door_closed_limit:
                self._fsm_dir = 0
                if cmd.door_close_btn:
                    cmd_d_close = True
            elif cmd.inspection_up and (not cmd.inspection_down) and (cur_pos < _TRAVEL_MAX_MM):
                self._fsm_dir = 1
                cmd_brake = True
                cmd_up = True
                cmd_low = True
            elif cmd.inspection_down and (not cmd.inspection_up) and (cur_pos > _TRAVEL_MIN_MM):
                self._fsm_dir = -1
                cmd_brake = True
                cmd_dn = True
                cmd_low = True
            else:
                self._fsm_dir = 0

        elif cmd.fire_recall:
            if self._fsm_state != STATE_FIRE_RECALL:
                self._fsm_timer_ms = 0
                if self._fsm_state in (STATE_RUN_HIGH, STATE_RUN_LOW, STATE_PREPARE_RUN):
                    self._fsm_dir = 0
                    self._fsm_target = 1
                    self._fsm_fire_sub = _FIRE_STOP_STABILIZE
                elif (floor_idx == 1) and at_lvl:
                    self._fsm_dir = 0
                    self._fsm_target = 0
                    self._fsm_fire_sub = _FIRE_OPEN_HOLD_1F
                elif not door_closed_limit:
                    self._fsm_dir = 0
                    self._fsm_target = 1
                    self._fsm_fire_sub = _FIRE_DOOR_CLOSING
                else:
                    self._fsm_dir = -1
                    self._fsm_target = 1
                    self._fsm_fire_sub = _FIRE_PREPARE_DOWN
                self._fsm_state = STATE_FIRE_RECALL

            if self._fsm_fire_sub == _FIRE_STOP_STABILIZE:
                self._fsm_dir = 0
                self._fsm_timer_ms += delta_sim_ms
                if self._fsm_timer_ms >= _BRAKE_DELAY_MS:
                    self._fsm_timer_ms = 0
                    if (floor_idx == 1) and at_lvl:
                        self._fsm_target = 0
                        self._fsm_fire_sub = _FIRE_OPEN_HOLD_1F
                    elif not door_closed_limit:
                        self._fsm_target = 1
                        self._fsm_fire_sub = _FIRE_DOOR_CLOSING
                    else:
                        self._fsm_dir = -1
                        self._fsm_target = 1
                        self._fsm_fire_sub = _FIRE_PREPARE_DOWN

            elif self._fsm_fire_sub == _FIRE_DOOR_CLOSING:
                self._fsm_dir = 0
                if door_closed_limit:
                    self._fsm_timer_ms = 0
                    if (floor_idx == 1) and at_lvl:
                        self._fsm_target = 0
                        self._fsm_fire_sub = _FIRE_OPEN_HOLD_1F
                    else:
                        self._fsm_dir = -1
                        self._fsm_target = 1
                        self._fsm_fire_sub = _FIRE_PREPARE_DOWN
                else:
                    cmd_d_close = True

            elif self._fsm_fire_sub == _FIRE_PREPARE_DOWN:
                if not door_closed_limit:
                    self._fsm_timer_ms = 0
                    self._fsm_fire_sub = _FIRE_DOOR_CLOSING
                elif (floor_idx == 1) and at_lvl:
                    self._fsm_timer_ms = 0
                    self._fsm_dir = 0
                    self._fsm_target = 0
                    self._fsm_fire_sub = _FIRE_OPEN_HOLD_1F
                else:
                    self._fsm_dir = -1
                    self._fsm_target = 1
                    cmd_brake = True
                    cmd_dn = True
                    self._fsm_timer_ms += delta_sim_ms
                    if self._fsm_timer_ms >= _BRAKE_DELAY_MS:
                        self._fsm_timer_ms = 0
                        self._fsm_fire_sub = _FIRE_RUN_HIGH if cur_pos > _DECEL_DIST_MM else _FIRE_RUN_LOW

            elif self._fsm_fire_sub == _FIRE_RUN_HIGH:
                self._fsm_dir = -1
                self._fsm_target = 1
                cmd_brake = True
                cmd_dn = True
                if cur_pos <= _DECEL_DIST_MM:
                    self._fsm_fire_sub = _FIRE_RUN_LOW
                    cmd_low = True
                else:
                    cmd_high = True

            elif self._fsm_fire_sub == _FIRE_RUN_LOW:
                self._fsm_dir = -1
                self._fsm_target = 1
                if cur_pos <= _LEVEL_TOL_MM:
                    self._fsm_timer_ms = 0
                    self._fsm_fire_sub = _FIRE_LEVEL_STOP_1F
                else:
                    cmd_brake = True
                    cmd_dn = True
                    cmd_low = True

            elif self._fsm_fire_sub == _FIRE_LEVEL_STOP_1F:
                self._fsm_dir = 0
                self._fsm_target = 0
                self._fsm_timer_ms += delta_sim_ms
                if self._fsm_timer_ms >= _BRAKE_DELAY_MS:
                    self._fsm_timer_ms = 0
                    self._fsm_fire_sub = _FIRE_OPEN_HOLD_1F

            elif self._fsm_fire_sub == _FIRE_OPEN_HOLD_1F:
                self._fsm_dir = 0
                self._fsm_target = 0
                if not door_opened_limit:
                    cmd_d_open = True
            else:
                self._fsm_fire_sub = _FIRE_STOP_STABILIZE

        else:
            st = self._fsm_state
            if st == STATE_IDLE:
                self._fsm_timer_ms = 0
                if at_floor_overload:
                    cmd_buzzer = True
                    self._fsm_state = STATE_DOOR_OPENING if (not door_opened_limit) else STATE_DOOR_HOLD
                elif cmd.system_enable:
                    if (cmd.door_open_btn or same_floor_pulse or (out_target == floor_idx)) and at_lvl:
                        if (out_target == floor_idx) and (1 <= floor_idx <= 5):
                            clr_floor = floor_idx
                            clr_car = True
                            clr_up = True
                            clr_down = True
                        self._fsm_state = STATE_DOOR_OPENING
                    elif (1 <= out_target <= 5) and (out_target != floor_idx):
                        self._fsm_target = out_target
                        self._fsm_dir = out_dir
                        if door_closed_limit:
                            self._fsm_timer_ms = 0
                            self._fsm_state = STATE_PREPARE_RUN
                        else:
                            self._fsm_state = STATE_DOOR_CLOSING
                    else:
                        self._fsm_dir = 0
                        self._fsm_target = 0

            elif st == STATE_PREPARE_RUN:
                if at_floor_overload:
                    cmd_buzzer = True
                    self._fsm_timer_ms = 0
                    self._fsm_state = STATE_DOOR_OPENING
                elif not door_closed_limit:
                    self._fsm_timer_ms = 0
                    self._fsm_state = STATE_DOOR_CLOSING
                elif (not (1 <= self._fsm_target <= 5)) or (self._fsm_dir == 0):
                    self._fsm_timer_ms = 0
                    self._fsm_state = STATE_IDLE
                else:
                    cmd_brake = True
                    cmd_up = self._fsm_dir == 1
                    cmd_dn = self._fsm_dir == -1
                    self._fsm_timer_ms += delta_sim_ms
                    if self._fsm_timer_ms >= _BRAKE_DELAY_MS:
                        target_pos = (self._fsm_target - 1) * _FLOOR_HEIGHT_MM
                        dist_to_target = abs(target_pos - cur_pos)
                        self._fsm_timer_ms = 0
                        self._fsm_state = STATE_RUN_HIGH if dist_to_target > _DECEL_DIST_MM else STATE_RUN_LOW

            elif st == STATE_RUN_HIGH:
                if (out_dir == self._fsm_dir) and (1 <= out_target <= 5):
                    if ((self._fsm_dir == 1) and (out_target < self._fsm_target)) or (
                        (self._fsm_dir == -1) and (out_target > self._fsm_target)
                    ):
                        self._fsm_target = out_target
                target_pos = (self._fsm_target - 1) * _FLOOR_HEIGHT_MM
                dist_to_target = abs(target_pos - cur_pos)
                cmd_brake = True
                cmd_up = self._fsm_dir == 1
                cmd_dn = self._fsm_dir == -1
                if dist_to_target <= _DECEL_DIST_MM:
                    self._fsm_state = STATE_RUN_LOW
                    cmd_low = True
                else:
                    cmd_high = True

            elif st == STATE_RUN_LOW:
                target_pos = (self._fsm_target - 1) * _FLOOR_HEIGHT_MM
                dist_to_target = abs(target_pos - cur_pos)
                reached = (
                    (dist_to_target <= _LEVEL_TOL_MM)
                    or ((self._fsm_dir == 1) and (cur_pos >= target_pos - _LEVEL_TOL_MM))
                    or ((self._fsm_dir == -1) and (cur_pos <= target_pos + _LEVEL_TOL_MM))
                )
                if reached:
                    self._fsm_timer_ms = 0
                    self._fsm_state = STATE_LEVEL_STOP
                else:
                    cmd_brake = True
                    cmd_up = self._fsm_dir == 1
                    cmd_dn = self._fsm_dir == -1
                    cmd_low = True

            elif st == STATE_LEVEL_STOP:
                self._fsm_timer_ms += delta_sim_ms
                if self._fsm_timer_ms >= _BRAKE_DELAY_MS:
                    clr_floor = floor_idx
                    clr_car = True
                    if self._fsm_dir == 1:
                        clr_up = True
                        if not has_above:
                            clr_down = True
                    elif self._fsm_dir == -1:
                        clr_down = True
                        if not has_below:
                            clr_up = True
                    else:
                        clr_up = True
                        clr_down = True
                    self._fsm_target = 0
                    self._fsm_timer_ms = 0
                    self._fsm_state = STATE_DOOR_OPENING

            elif st == STATE_DOOR_OPENING:
                if at_floor_overload:
                    cmd_buzzer = True
                cmd_d_open = True
                if door_opened_limit:
                    cmd_d_open = False
                    self._fsm_timer_ms = 0
                    self._fsm_state = STATE_DOOR_HOLD

            elif st == STATE_DOOR_HOLD:
                if at_floor_overload:
                    cmd_buzzer = True
                    self._fsm_timer_ms = 0
                elif cmd.door_open_btn or same_floor_pulse or cmd.door_safety_edge:
                    self._fsm_timer_ms = 0
                elif cmd.door_close_btn:
                    self._fsm_timer_ms = 0
                    self._fsm_state = STATE_DOOR_CLOSING
                else:
                    self._fsm_timer_ms += delta_sim_ms
                    if self._fsm_timer_ms >= _DOOR_HOLD_MS:
                        self._fsm_timer_ms = 0
                        self._fsm_state = STATE_DOOR_CLOSING

            elif st == STATE_DOOR_CLOSING:
                if at_floor_overload:
                    cmd_buzzer = True
                    self._fsm_timer_ms = 0
                    self._fsm_state = STATE_DOOR_OPENING
                    cmd_d_open = True
                elif cmd.door_open_btn or same_floor_pulse or cmd.door_safety_edge:
                    self._fsm_timer_ms = 0
                    self._fsm_state = STATE_DOOR_OPENING
                    cmd_d_open = True
                elif door_closed_limit:
                    if cmd.system_enable and (1 <= out_target <= 5) and (out_target != floor_idx):
                        self._fsm_target = out_target
                        self._fsm_dir = out_dir
                        self._fsm_timer_ms = 0
                        self._fsm_state = STATE_PREPARE_RUN
                    else:
                        self._fsm_dir = 0
                        self._fsm_target = 0
                        self._fsm_timer_ms = 0
                        self._fsm_state = STATE_IDLE
                else:
                    cmd_d_close = True

            elif st == STATE_INSPECTION:
                self._fsm_state = STATE_IDLE
                self._fsm_dir = 0
                self._fsm_target = 0
                self._fsm_timer_ms = 0

            elif st == STATE_FIRE_RECALL:
                self._fsm_timer_ms = 0
                self._fsm_fire_sub = _FIRE_STOP_STABILIZE
                self._fsm_dir = 0
                self._fsm_target = 0
                self._fsm_state = STATE_DOOR_HOLD if (at_lvl and (not door_closed_limit)) else STATE_IDLE

            else:
                self._fsm_state = STATE_IDLE
                self._fsm_dir = 0
                self._fsm_target = 0
                self._fsm_timer_ms = 0

        # ------------------------------------------------------------------
        # 5. Mandatory Hard Safety Interlocks (exact mirror of FB_ElevatorFSM)
        # ------------------------------------------------------------------
        if cmd_up and cmd_dn:
            cmd_up = cmd_dn = cmd_high = cmd_low = cmd_brake = False
        if cur_pos <= _TRAVEL_MIN_MM:
            cmd_dn = False
        if cur_pos >= _TRAVEL_MAX_MM:
            cmd_up = False
        if not door_closed_limit:
            cmd_up = cmd_dn = cmd_high = cmd_low = cmd_brake = False
        if cmd_d_open and cmd_d_close:
            cmd_d_close = False
        if cmd_up or cmd_dn or cmd_brake or (not at_lvl):
            cmd_d_open = False

        self._act_motor_up = cmd_up
        self._act_motor_down = cmd_dn
        self._act_speed_high = cmd_high
        self._act_speed_low = cmd_low
        self._act_brake_release = cmd_brake
        self._act_door_open = cmd_d_open
        self._act_door_close = cmd_d_close
        self._act_alarm_buzzer = cmd_buzzer
        self._clear_floor = clr_floor
        self._clear_car = clr_car
        self._clear_hall_up = clr_up
        self._clear_hall_down = clr_down

        self._heartbeat += 1

        return ElevatorSnapshot(
            car_call_cmd=list(cmd.car_call),
            hall_up_cmd=list(cmd.hall_up),
            hall_down_cmd=list(cmd.hall_down),
            door_open_btn=cmd.door_open_btn,
            door_close_btn=cmd.door_close_btn,
            system_enable=cmd.system_enable,
            sim_reset=cmd.sim_reset,
            sim_time_scale=time_scale,
            use_external_sensor=cmd.use_external_sensor,
            door_safety_edge=cmd.door_safety_edge,
            overload=cmd.overload,
            fire_recall=cmd.fire_recall,
            emergency_stop=cmd.emergency_stop,
            inspection_mode=cmd.inspection_mode,
            inspection_up=cmd.inspection_up,
            inspection_down=cmd.inspection_down,
            fault_reset=cmd.fault_reset,
            sensor_car_pos_mm=cur_pos,
            sensor_door_open_mm=cur_door,
            sensor_current_floor=floor_idx,
            at_level=at_lvl,
            door_closed_limit=door_closed_limit,
            door_opened_limit=door_opened_limit,
            upper_limit=upper_limit,
            lower_limit=lower_limit,
            motor_up=self._act_motor_up,
            motor_down=self._act_motor_down,
            speed_high=self._act_speed_high,
            speed_low=self._act_speed_low,
            brake_release=self._act_brake_release,
            door_open_cmd=self._act_door_open,
            door_close_cmd=self._act_door_close,
            car_call_lamp=list(self._act_car_lamp),
            hall_up_lamp=list(self._act_up_lamp),
            hall_down_lamp=list(self._act_down_lamp),
            alarm_buzzer=self._act_alarm_buzzer,
            car_pos_mm=cur_pos,
            cwt_pos_mm=cwt_pos_mm,
            car_door_open_mm=cur_door,
            hall_door_open_mm=hall_door_open,
            sheave_angle_deg=mod_deg,
            current_floor=floor_idx,
            target_floor=self._fsm_target,
            direction=self._fsm_dir,
            state_code=self._fsm_state,
            heartbeat=self._heartbeat,
        )
