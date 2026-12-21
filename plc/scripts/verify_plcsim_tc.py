"""Automated S7-1500 PLCSIM Advanced acceptance suite (TC-01 ~ TC-10) & L2 latency benchmark.

Connects to S7-PLCSIM Advanced V9.0 via python-snap7 over DB100 (ElevatorIO_DB, Standard layout,
84 bytes total) and verifies:
  - DB100 byte/bit alignment sanity check against initial values & live Heartbeat
  - 20-sample external round-trip read/write latency benchmark (for Eval-01 Section 3 backfill)
  - All 10 Tier 1 acceptance test cases (TC-01 ~ TC-10) from specs/state-machine.md

Usage:
  .venv\\Scripts\\python.exe plc\\scripts\\verify_plcsim_tc.py --host 192.168.0.1 --scale 2.0
  .venv\\Scripts\\python.exe plc\\scripts\\verify_plcsim_tc.py --offline-check
"""

from __future__ import annotations

import argparse
import math
import statistics
import struct
import time
from dataclasses import dataclass
from typing import Any, Callable

DB_NUM = 100
DB_SIZE = 84

# State codes (specs/state-machine.md)
STATE_IDLE = 0
STATE_PREPARE_RUN = 10
STATE_RUN_HIGH = 20
STATE_RUN_LOW = 30
STATE_LEVEL_STOP = 40
STATE_DOOR_OPENING = 50
STATE_DOOR_HOLD = 60
STATE_DOOR_CLOSING = 70


@dataclass
class ElevatorSnapshot:
    # Cmd
    car_call_cmd: list[bool]
    hall_up_cmd: list[bool]
    hall_down_cmd: list[bool]
    door_open_btn: bool
    door_close_btn: bool
    system_enable: bool
    sim_reset: bool
    sim_time_scale: float
    use_external_sensor: bool
    # SimSensor
    sensor_car_pos_mm: float
    sensor_door_open_mm: float
    sensor_current_floor: int
    at_level: bool
    door_closed_limit: bool
    door_opened_limit: bool
    upper_limit: bool
    lower_limit: bool
    # Actuator
    motor_up: bool
    motor_down: bool
    speed_high: bool
    speed_low: bool
    brake_release: bool
    door_open_cmd: bool
    door_close_cmd: bool
    car_call_lamp: list[bool]
    hall_up_lamp: list[bool]
    hall_down_lamp: list[bool]
    alarm_buzzer: bool
    # Telemetry
    car_pos_mm: float
    cwt_pos_mm: float
    car_door_open_mm: float
    hall_door_open_mm: list[float]
    sheave_angle_deg: float
    current_floor: int
    target_floor: int
    direction: int
    state_code: int
    heartbeat: int


def _bit(buf: bytes | bytearray, byte_idx: int, bit_idx: int) -> bool:
    return bool((buf[byte_idx] >> bit_idx) & 1)


def _set_bit(buf: bytearray, byte_idx: int, bit_idx: int, val: bool) -> None:
    if val:
        buf[byte_idx] |= 1 << bit_idx
    else:
        buf[byte_idx] &= ~(1 << bit_idx)


def decode_db100(buf: bytes | bytearray) -> ElevatorSnapshot:
    if len(buf) != DB_SIZE:
        raise ValueError(f"Expected {DB_SIZE} bytes for DB100, got {len(buf)}")
    return ElevatorSnapshot(
        car_call_cmd=[_bit(buf, 0, i) for i in range(5)],
        hall_up_cmd=[_bit(buf, 2, i) for i in range(5)],
        hall_down_cmd=[_bit(buf, 4, i) for i in range(5)],
        door_open_btn=_bit(buf, 6, 0),
        door_close_btn=_bit(buf, 6, 1),
        system_enable=_bit(buf, 6, 2),
        sim_reset=_bit(buf, 6, 3),
        sim_time_scale=struct.unpack_from(">f", buf, 8)[0],
        use_external_sensor=_bit(buf, 12, 0),
        sensor_car_pos_mm=struct.unpack_from(">f", buf, 14)[0],
        sensor_door_open_mm=struct.unpack_from(">f", buf, 18)[0],
        sensor_current_floor=struct.unpack_from(">h", buf, 22)[0],
        at_level=_bit(buf, 24, 0),
        door_closed_limit=_bit(buf, 24, 1),
        door_opened_limit=_bit(buf, 24, 2),
        upper_limit=_bit(buf, 24, 3),
        lower_limit=_bit(buf, 24, 4),
        motor_up=_bit(buf, 26, 0),
        motor_down=_bit(buf, 26, 1),
        speed_high=_bit(buf, 26, 2),
        speed_low=_bit(buf, 26, 3),
        brake_release=_bit(buf, 26, 4),
        door_open_cmd=_bit(buf, 26, 5),
        door_close_cmd=_bit(buf, 26, 6),
        car_call_lamp=[_bit(buf, 28, i) for i in range(5)],
        hall_up_lamp=[_bit(buf, 30, i) for i in range(5)],
        hall_down_lamp=[_bit(buf, 32, i) for i in range(5)],
        alarm_buzzer=_bit(buf, 34, 0),
        car_pos_mm=struct.unpack_from(">f", buf, 36)[0],
        cwt_pos_mm=struct.unpack_from(">f", buf, 40)[0],
        car_door_open_mm=struct.unpack_from(">f", buf, 44)[0],
        hall_door_open_mm=list(struct.unpack_from(">5f", buf, 48)),
        sheave_angle_deg=struct.unpack_from(">f", buf, 68)[0],
        current_floor=struct.unpack_from(">h", buf, 72)[0],
        target_floor=struct.unpack_from(">h", buf, 74)[0],
        direction=struct.unpack_from(">h", buf, 76)[0],
        state_code=struct.unpack_from(">h", buf, 78)[0],
        heartbeat=struct.unpack_from(">i", buf, 80)[0],
    )


class ElevatorS7Client:
    def __init__(self, host: str, rack: int = 0, slot: int = 1) -> None:
        import snap7

        self.host = host
        self.client = snap7.client.Client()
        self.client.connect(host, rack, slot)
        if not self.client.get_connected():
            raise RuntimeError(f"Failed to connect to S7 PLC at {host} (rack={rack}, slot={slot})")

    def close(self) -> None:
        if self.client.get_connected():
            self.client.disconnect()

    def read_all(self) -> ElevatorSnapshot:
        raw = self.client.db_read(DB_NUM, 0, DB_SIZE)
        return decode_db100(raw)

    def _write_cmd_area(
        self,
        *,
        car_calls: list[int] | None = None,
        hall_ups: list[int] | None = None,
        hall_downs: list[int] | None = None,
        door_open_btn: bool = False,
        door_close_btn: bool = False,
        system_enable: bool = True,
        sim_reset: bool = False,
        sim_time_scale: float = 1.0,
        use_external_sensor: bool = False,
    ) -> None:
        buf = bytearray(14)
        for f in car_calls or []:
            _set_bit(buf, 0, f - 1, True)
        for f in hall_ups or []:
            _set_bit(buf, 2, f - 1, True)
        for f in hall_downs or []:
            _set_bit(buf, 4, f - 1, True)
        _set_bit(buf, 6, 0, door_open_btn)
        _set_bit(buf, 6, 1, door_close_btn)
        _set_bit(buf, 6, 2, system_enable)
        _set_bit(buf, 6, 3, sim_reset)
        struct.pack_into(">f", buf, 8, float(sim_time_scale))
        _set_bit(buf, 12, 0, use_external_sensor)
        self.client.db_write(DB_NUM, 0, buf)

    def reset_to_1f(self, scale: float) -> ElevatorSnapshot:
        self._write_cmd_area(sim_reset=False, sim_time_scale=scale)
        time.sleep(0.08)
        self._write_cmd_area(sim_reset=True, sim_time_scale=scale)
        time.sleep(0.15)
        self._write_cmd_area(sim_reset=False, sim_time_scale=scale)
        snap = self.wait_until(
            lambda s: s.state_code == STATE_IDLE and abs(s.car_pos_mm) <= 1.0 and s.door_closed_limit,
            timeout_s=3.0,
            desc="reset_to_1f",
        )
        return snap

    def pulse_calls(
        self,
        scale: float,
        *,
        car_calls: list[int] | None = None,
        hall_ups: list[int] | None = None,
        hall_downs: list[int] | None = None,
        door_open_btn: bool = False,
        door_close_btn: bool = False,
        on_sample: Callable[[ElevatorSnapshot], None] | None = None,
    ) -> None:
        self._write_cmd_area(
            car_calls=car_calls,
            hall_ups=hall_ups,
            hall_downs=hall_downs,
            door_open_btn=door_open_btn,
            door_close_btn=door_close_btn,
            sim_time_scale=scale,
        )
        time.sleep(0.025)
        if on_sample:
            snap = self.read_all()
            assert_hard_interlocks(snap)
            on_sample(snap)
        self._write_cmd_area(sim_time_scale=scale)

    def wait_until(
        self,
        pred: Callable[[ElevatorSnapshot], bool],
        timeout_s: float,
        desc: str,
        on_sample: Callable[[ElevatorSnapshot], None] | None = None,
        poll_s: float = 0.02,
    ) -> ElevatorSnapshot:
        deadline = time.perf_counter() + timeout_s
        last: ElevatorSnapshot | None = None
        while time.perf_counter() < deadline:
            snap = self.read_all()
            assert_hard_interlocks(snap)
            if on_sample:
                on_sample(snap)
            last = snap
            if pred(snap):
                return snap
            time.sleep(poll_s)
        raise AssertionError(f"Timeout ({timeout_s}s) waiting for {desc}; last={last}")


def assert_hard_interlocks(s: ElevatorSnapshot) -> None:
    """TC-08 invariant: assert all Tier 1 hard safety interlocks on every sampled snapshot."""
    assert not (s.motor_up and s.motor_down), f"Interlock violation: MotorUp & MotorDown both TRUE! {s}"
    assert not (s.door_open_cmd and s.door_close_cmd), f"Interlock violation: DoorOpen & DoorClose both TRUE! {s}"
    if not s.door_closed_limit:
        assert not (s.motor_up or s.motor_down or s.brake_release), (
            f"Interlock violation: traction/brake active while door not closed! {s}"
        )
    if s.motor_up or s.motor_down or s.brake_release or (not s.at_level):
        assert not s.door_open_cmd, f"Interlock violation: DoorOpenCmd while moving/unlevel! {s}"
    # TC-09 kinematic consistency invariant
    assert abs((s.car_pos_mm + s.cwt_pos_mm) - 12000.0) <= 0.5, (
        f"Kinematics violation: Car({s.car_pos_mm}) + Cwt({s.cwt_pos_mm}) != 12000"
    )
    exp_deg = ((s.car_pos_mm / 300.0) * (180.0 / math.pi)) % 360.0
    ang_diff = min(abs(s.sheave_angle_deg - exp_deg), 360.0 - abs(s.sheave_angle_deg - exp_deg))
    assert ang_diff <= 0.5, f"Sheave angle mismatch: got {s.sheave_angle_deg}, exp {exp_deg}"


def run_latency_bench(plc: ElevatorS7Client, scale: float, samples: int = 20) -> None:
    """Eval-01 Section 3 backfill: 20 round-trip write+read samples."""
    plc.reset_to_1f(scale)
    rtts_ms: list[float] = []
    for i in range(samples):
        t0 = time.perf_counter()
        # Write Cmd.SimTimeScale (keep value valid) and read full 84-byte DB100 snapshot
        plc.client.db_write(DB_NUM, 8, struct.pack(">f", float(scale)))
        snap = plc.read_all()
        dt_ms = (time.perf_counter() - t0) * 1000.0
        assert snap.heartbeat > 0
        rtts_ms.append(dt_ms)
    s = sorted(rtts_ms)
    print(
        f"[BENCH L2 S7-1500 DB100] samples={samples} mean={statistics.mean(rtts_ms):.2f}ms "
        f"median={statistics.median(rtts_ms):.2f}ms p95={s[int(len(s) * 0.95) - 1]:.2f}ms "
        f"max={s[-1]:.2f}ms loss=0/{samples}"
    )


def run_acceptance_suite(plc: ElevatorS7Client, scale: float) -> None:
    # Sanity check Heartbeat advancing
    s0 = plc.read_all()
    time.sleep(0.15)
    s1 = plc.read_all()
    assert s1.heartbeat > s0.heartbeat, f"PLC Heartbeat not advancing: {s0.heartbeat} -> {s1.heartbeat}"
    print(f"[SANITY] Connected to {plc.host}, Heartbeat advancing ({s0.heartbeat} -> {s1.heartbeat})")

    run_latency_bench(plc, scale, samples=20)

    # TC-01: 1F -> 3F single trip + auto door cycle + non-active hall doors remain 2.0 mm
    plc.reset_to_1f(scale)
    seen_states: list[int] = []
    def track(s: ElevatorSnapshot) -> None:
        if not seen_states or seen_states[-1] != s.state_code:
            seen_states.append(s.state_code)
    plc.pulse_calls(scale, hall_ups=[3], on_sample=track)
    s_open = plc.wait_until(
        lambda s: s.current_floor == 3 and s.state_code == STATE_DOOR_HOLD and s.door_opened_limit,
        timeout_s=20.0 / scale + 6.0,
        desc="TC-01 3F DOOR_HOLD",
        on_sample=track,
    )
    assert abs(s_open.car_pos_mm - 6000.0) <= 10.0
    assert s_open.hall_door_open_mm[2] >= 445.0
    for idx in (0, 1, 3, 4):
        assert abs(s_open.hall_door_open_mm[idx] - 2.0) <= 0.5, f"Non-active hall door {idx + 1} moved!"
    assert not s_open.hall_up_lamp[2], "TC-01 3F hall up lamp not cleared!"
    plc.wait_until(lambda s: s.state_code == STATE_IDLE, timeout_s=12.0 / scale + 4.0, desc="TC-01 IDLE", on_sample=track)
    for req in (STATE_PREPARE_RUN, STATE_RUN_HIGH, STATE_RUN_LOW, STATE_LEVEL_STOP, STATE_DOOR_OPENING, STATE_DOOR_HOLD, STATE_DOOR_CLOSING, STATE_IDLE):
        assert req in seen_states, f"TC-01 missing state {req} in {seen_states}"
    print(f"[PASS] TC-01 Single trip 1F->3F (states={seen_states})")

    # TC-02: Upward collective intercept (CarCall[5] + HallUp[3] -> 3F then 5F)
    plc.reset_to_1f(scale)
    stops: list[int] = []
    def rec_stops(s: ElevatorSnapshot) -> None:
        if s.state_code == STATE_DOOR_OPENING and (not stops or stops[-1] != s.current_floor):
            stops.append(s.current_floor)
    plc.pulse_calls(scale, car_calls=[5], hall_ups=[3])
    plc.wait_until(
        lambda s: s.state_code == STATE_IDLE and s.current_floor == 5 and not any(s.car_call_lamp) and not any(s.hall_up_lamp),
        timeout_s=40.0 / scale + 8.0,
        desc="TC-02 finish at 5F",
        on_sample=rec_stops,
    )
    assert stops == [3, 5], f"TC-02 expected stops [3, 5], got {stops}"
    print(f"[PASS] TC-02 Upward collective intercept (stops={stops})")

    # TC-03: Upward bypass opposite hall call (CarCall[5] + HallDown[3] -> 5F then 3F)
    plc.reset_to_1f(scale)
    stops = []
    plc.pulse_calls(scale, car_calls=[5], hall_downs=[3])
    plc.wait_until(
        lambda s: s.state_code == STATE_IDLE and s.current_floor == 3 and not any(s.car_call_lamp) and not any(s.hall_down_lamp),
        timeout_s=45.0 / scale + 8.0,
        desc="TC-03 finish at 3F",
        on_sample=rec_stops,
    )
    assert stops == [5, 3], f"TC-03 expected stops [5, 3], got {stops}"
    print(f"[PASS] TC-03 Upward bypass opposite HallDown (stops={stops})")

    # TC-04: Downward collective intercept from 5F (HallDown[4], CarCall[2], HallUp[1] -> 4F, 2F, 1F)
    plc.reset_to_1f(scale)
    plc.pulse_calls(scale, car_calls=[5])
    plc.wait_until(lambda s: s.state_code == STATE_IDLE and s.current_floor == 5, timeout_s=30.0 / scale + 6.0, desc="TC-04 prep at 5F")
    stops = []
    plc.pulse_calls(scale, hall_downs=[4], car_calls=[2], hall_ups=[1])
    plc.wait_until(
        lambda s: s.state_code == STATE_IDLE and s.current_floor == 1 and not any(s.hall_up_lamp) and not any(s.hall_down_lamp) and not any(s.car_call_lamp),
        timeout_s=55.0 / scale + 10.0,
        desc="TC-04 finish at 1F",
        on_sample=rec_stops,
    )
    assert stops == [4, 2, 1], f"TC-04 expected stops [4, 2, 1], got {stops}"
    print(f"[PASS] TC-04 Downward collective intercept & bottom reverse clear (stops={stops})")

    # TC-05: Dynamic stoppable mid-flight insertion (1F->5F, insert HallUp[3] around 2000 mm -> stops [3, 5])
    plc.reset_to_1f(scale)
    stops = []
    plc.pulse_calls(scale, car_calls=[5])
    plc.wait_until(lambda s: s.car_pos_mm >= 1800.0, timeout_s=10.0 / scale + 3.0, desc="TC-05 reach 1800mm")
    plc.pulse_calls(scale, hall_ups=[3], on_sample=track)
    plc.wait_until(
        lambda s: s.state_code == STATE_IDLE and s.current_floor == 5 and not any(s.hall_up_lamp),
        timeout_s=40.0 / scale + 8.0,
        desc="TC-05 finish at 5F",
        on_sample=rec_stops,
    )
    assert stops == [3, 5], f"TC-05 expected stops [3, 5], got {stops}"
    print(f"[PASS] TC-05 Dynamic stoppable insertion (stops={stops})")

    # TC-06: Dynamic non-stoppable close insertion (1F->5F, insert HallUp[3] around 5700 mm -> stops [5, 3])
    plc.reset_to_1f(scale)
    stops = []
    plc.pulse_calls(scale, car_calls=[5])
    plc.wait_until(lambda s: s.car_pos_mm >= 5650.0, timeout_s=15.0 / scale + 4.0, desc="TC-06 reach 5650mm")
    plc.pulse_calls(scale, hall_ups=[3], on_sample=track)
    plc.wait_until(
        lambda s: s.state_code == STATE_IDLE and s.current_floor == 3 and not any(s.hall_up_lamp),
        timeout_s=45.0 / scale + 8.0,
        desc="TC-06 finish at 3F",
        on_sample=rec_stops,
    )
    assert stops == [5, 3], f"TC-06 expected stops [5, 3], got {stops}"
    print(f"[PASS] TC-06 Dynamic too-close insertion skipped then served (stops={stops})")

    # TC-07: Reopen during DOOR_CLOSING via DoorOpenBtn
    plc.reset_to_1f(scale)
    plc.pulse_calls(scale, door_open_btn=True)
    plc.wait_until(lambda s: s.state_code == STATE_DOOR_CLOSING and s.car_door_open_mm <= 350.0, timeout_s=12.0 / scale + 4.0, desc="TC-07 enter DOOR_CLOSING")
    plc.pulse_calls(scale, door_open_btn=True)
    s_reopen = plc.wait_until(lambda s: s.state_code == STATE_DOOR_OPENING, timeout_s=3.0, desc="TC-07 reopen triggered")
    assert s_reopen.door_open_cmd
    plc.wait_until(lambda s: s.state_code == STATE_DOOR_HOLD and s.door_opened_limit, timeout_s=6.0 / scale + 3.0, desc="TC-07 reopened fully")
    print("[PASS] TC-07 Door reopen on DoorOpenBtn during DOOR_CLOSING")

    # TC-08: Explicit hard interlock stress (press DoorOpenBtn during RUN_HIGH; call while door open)
    plc.reset_to_1f(scale)
    plc.pulse_calls(scale, car_calls=[5])
    plc.wait_until(lambda s: s.state_code == STATE_RUN_HIGH, timeout_s=5.0, desc="TC-08 RUN_HIGH")
    plc._write_cmd_area(door_open_btn=True, sim_time_scale=scale)
    for _ in range(10):
        s_mid = plc.read_all()
        assert_hard_interlocks(s_mid)
        assert not s_mid.door_open_cmd
        time.sleep(0.05)
    plc._write_cmd_area(sim_time_scale=scale)
    print("[PASS] TC-08 Hard safety interlocks verified continuously & under DoorOpenBtn stress")

    # TC-09: Kinematics consistency already verified on every single sample in assert_hard_interlocks!
    print("[PASS] TC-09 Counterweight & sheave angle kinematics verified across all trips")

    # TC-10: Mid-flight SimReset returns immediately to 1F (0 mm, door 2 mm, IDLE, lamps cleared)
    s_rst = plc.reset_to_1f(scale)
    assert s_rst.current_floor == 1 and abs(s_rst.car_pos_mm) <= 0.1 and abs(s_rst.car_door_open_mm - 2.0) <= 0.1
    assert not any(s_rst.car_call_lamp) and not any(s_rst.hall_up_lamp) and not any(s_rst.hall_down_lamp)
    print("[PASS] TC-10 SimReset mid-flight cleanly reset to 1F IDLE")
    print("=== ALL 10 TIER 1 ACCEPTANCE TESTS (TC-01 ~ TC-10) PASSED ===")


def offline_offset_check() -> None:
    """Verify DB100 codec round-trip locally without a PLC connection."""
    buf = bytearray(DB_SIZE)
    _set_bit(buf, 6, 2, True)
    struct.pack_into(">f", buf, 8, 1.0)
    struct.pack_into(">f", buf, 18, 2.0)
    struct.pack_into(">h", buf, 22, 1)
    _set_bit(buf, 24, 0, True)
    _set_bit(buf, 24, 1, True)
    struct.pack_into(">f", buf, 40, 12000.0)
    struct.pack_into(">f", buf, 44, 2.0)
    struct.pack_into(">5f", buf, 48, 2.0, 2.0, 2.0, 2.0, 2.0)
    struct.pack_into(">h", buf, 72, 1)
    struct.pack_into(">i", buf, 80, 42)
    snap = decode_db100(buf)
    assert_hard_interlocks(snap)
    assert snap.system_enable and snap.sim_time_scale == 1.0 and snap.cwt_pos_mm == 12000.0
    assert snap.heartbeat == 42 and all(v == 2.0 for v in snap.hall_door_open_mm)
    print(f"[OFFLINE CHECK] DB100 ({DB_SIZE} bytes) codec & interlock checks PASSED")


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify S7-1500 Elevator PLC on PLCSIM Advanced")
    parser.add_argument("--host", default="192.168.0.1", help="PLCSIM Advanced virtual PLC IP")
    parser.add_argument("--rack", type=int, default=0)
    parser.add_argument("--slot", type=int, default=1)
    parser.add_argument("--scale", type=float, default=2.0, help="SimTimeScale in [0.5, 3.0]")
    parser.add_argument("--offline-check", action="store_true", help="Only run local DB100 codec test")
    args = parser.parse_args()

    if args.offline_check:
        offline_offset_check()
        return

    plc = ElevatorS7Client(args.host, args.rack, args.slot)
    try:
        run_acceptance_suite(plc, args.scale)
    finally:
        plc.close()


if __name__ == "__main__":
    main()
