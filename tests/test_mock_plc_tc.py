"""Complete TC-01 ~ TC-16 regression test suite against MockPLCBackend.

Verifies that MockPLCBackend mirrors all 5 TIA Portal S7-1500 SCL blocks with 100% behavioral
fidelity and zero hard safety interlock violations across every scan tick.
"""

from __future__ import annotations

import math
from typing import Callable

import pytest

from bridge.plc_client import MockPLCBackend
from bridge.protocol import (
    STATE_DOOR_CLOSING,
    STATE_DOOR_HOLD,
    STATE_DOOR_OPENING,
    STATE_FAULT_ESTOP,
    STATE_FIRE_RECALL,
    STATE_IDLE,
    STATE_INSPECTION,
    STATE_LEVEL_STOP,
    STATE_RUN_HIGH,
    STATE_RUN_LOW,
    CmdState,
    ElevatorSnapshot,
    check_hard_interlocks,
)


class DeterministicHarness:
    def __init__(self, scale: float = 1.0) -> None:
        self.plc = MockPLCBackend(realtime=False, initial_scale=scale)
        self.plc.connect()
        self.cmd = CmdState(sim_time_scale=scale)
        self.plc.write_cmd(self.cmd)
        self.reset_1f()

    def write(self) -> ElevatorSnapshot:
        self.plc.write_cmd(self.cmd)
        snap = self.plc.step_ticks(0)
        assert check_hard_interlocks(snap) == []
        return snap

    def step(self, ticks: int = 1) -> ElevatorSnapshot:
        snap = self.plc.step_ticks(0)
        for _ in range(ticks):
            snap = self.plc.step_ticks(1)
            assert check_hard_interlocks(snap) == []
        return snap

    def wait_until(
        self,
        pred: Callable[[ElevatorSnapshot], bool],
        *,
        max_ticks: int = 400,
        desc: str = "",
        on_tick: Callable[[ElevatorSnapshot], None] | None = None,
    ) -> ElevatorSnapshot:
        for _ in range(max_ticks):
            snap = self.step(1)
            if on_tick is not None:
                on_tick(snap)
            if pred(snap):
                return snap
        snap = self.plc.step_ticks(0)
        raise AssertionError(
            f"Condition '{desc}' not met within {max_ticks} ticks: "
            f"state={snap.state_code}, floor={snap.current_floor}, pos={snap.car_pos_mm:.1f}, door={snap.car_door_open_mm:.1f}"
        )

    def reset_1f(self) -> ElevatorSnapshot:
        self.cmd = CmdState(sim_time_scale=self.cmd.sim_time_scale)
        self.write()
        self.cmd.sim_reset = True
        self.write()
        self.step(1)
        self.cmd.sim_reset = False
        self.write()
        return self.wait_until(
            lambda s: s.state_code == STATE_IDLE and abs(s.car_pos_mm) <= 1.0 and s.door_closed_limit,
            desc="reset_1f",
        )

    def pulse_calls(
        self,
        *,
        car: list[int] | None = None,
        up: list[int] | None = None,
        down: list[int] | None = None,
    ) -> None:
        for f in car or []:
            self.cmd.car_call[f - 1] = True
        for f in up or []:
            self.cmd.hall_up[f - 1] = True
        for f in down or []:
            self.cmd.hall_down[f - 1] = True
        self.write()
        self.step(1)
        self.cmd.car_call = [False] * 5
        self.cmd.hall_up = [False] * 5
        self.cmd.hall_down = [False] * 5
        self.write()


def test_tc01_single_up_trip_and_door_cycle() -> None:
    h = DeterministicHarness()
    h.pulse_calls(up=[3])
    seen_states: set[int] = set()
    s = h.wait_until(
        lambda x: x.state_code == STATE_DOOR_HOLD and x.current_floor == 3,
        desc="TC-01 arrive 3F DOOR_HOLD",
        on_tick=lambda x: seen_states.add(x.state_code),
    )
    assert {STATE_RUN_HIGH, STATE_RUN_LOW, STATE_LEVEL_STOP, STATE_DOOR_OPENING, STATE_DOOR_HOLD} <= seen_states
    assert abs(s.car_pos_mm - 6000.0) <= 10.0
    assert s.hall_door_open_mm[2] >= 445.0
    for idx in (0, 1, 3, 4):
        assert s.hall_door_open_mm[idx] <= 2.5
    h.wait_until(lambda x: x.state_code == STATE_IDLE and x.door_closed_limit, desc="TC-01 return IDLE")


def test_tc02_upward_collective_intercept() -> None:
    h = DeterministicHarness()
    h.pulse_calls(car=[5], up=[3])
    stops: list[int] = []
    prev_state = STATE_IDLE

    def track(s: ElevatorSnapshot) -> None:
        nonlocal prev_state
        if s.state_code == STATE_DOOR_OPENING and prev_state != STATE_DOOR_OPENING:
            stops.append(s.current_floor)
        prev_state = s.state_code

    h.wait_until(lambda x: len(stops) == 2 and x.state_code == STATE_IDLE, max_ticks=600, desc="TC-02 stops", on_tick=track)
    assert stops == [3, 5]


def test_tc03_upward_ignores_reverse_hall_down() -> None:
    h = DeterministicHarness()
    h.pulse_calls(car=[5], down=[3])
    stops: list[int] = []
    prev_state = STATE_IDLE

    def track(s: ElevatorSnapshot) -> None:
        nonlocal prev_state
        if s.state_code == STATE_DOOR_OPENING and prev_state != STATE_DOOR_OPENING:
            stops.append(s.current_floor)
        prev_state = s.state_code

    h.wait_until(lambda x: len(stops) == 2 and x.state_code == STATE_IDLE, max_ticks=600, desc="TC-03 stops", on_tick=track)
    assert stops == [5, 3]


def test_tc04_downward_collective_and_bottom_clear() -> None:
    h = DeterministicHarness()
    # First move to 5F
    h.pulse_calls(car=[5])
    h.wait_until(lambda x: x.current_floor == 5 and x.state_code == STATE_IDLE, max_ticks=400, desc="goto 5F")
    # Trigger HallDown[4], CarCall[2], HallUp[1]
    h.pulse_calls(down=[4], car=[2], up=[1])
    stops: list[int] = []
    prev_state = STATE_IDLE

    def track(s: ElevatorSnapshot) -> None:
        nonlocal prev_state
        if s.state_code == STATE_DOOR_OPENING and prev_state != STATE_DOOR_OPENING:
            stops.append(s.current_floor)
        prev_state = s.state_code

    s = h.wait_until(lambda x: len(stops) == 3 and x.state_code == STATE_IDLE, max_ticks=800, desc="TC-04 stops", on_tick=track)
    assert stops == [4, 2, 1]
    assert not any(s.hall_up_lamp) and not any(s.hall_down_lamp) and not any(s.car_call_lamp)


def test_tc05_dynamic_insert_stoppable_call() -> None:
    h = DeterministicHarness()
    h.pulse_calls(car=[5])
    h.wait_until(lambda x: x.state_code == STATE_RUN_HIGH and x.car_pos_mm >= 2000.0, desc="pass 2000mm")
    h.pulse_calls(up=[3])
    stops: list[int] = []
    prev_state = STATE_RUN_HIGH

    def track(s: ElevatorSnapshot) -> None:
        nonlocal prev_state
        if s.state_code == STATE_DOOR_OPENING and prev_state != STATE_DOOR_OPENING:
            stops.append(s.current_floor)
        prev_state = s.state_code

    h.wait_until(lambda x: len(stops) == 2 and x.state_code == STATE_IDLE, max_ticks=600, desc="TC-05 stops", on_tick=track)
    assert stops == [3, 5]


def test_tc06_dynamic_insert_too_close_skips_then_returns() -> None:
    h = DeterministicHarness()
    h.pulse_calls(car=[5])
    h.wait_until(lambda x: x.state_code == STATE_RUN_HIGH and x.car_pos_mm >= 5750.0, desc="pass 5750mm")
    h.pulse_calls(up=[3])
    stops: list[int] = []
    prev_state = STATE_RUN_HIGH

    def track(s: ElevatorSnapshot) -> None:
        nonlocal prev_state
        if s.state_code == STATE_DOOR_OPENING and prev_state != STATE_DOOR_OPENING:
            stops.append(s.current_floor)
        prev_state = s.state_code

    h.wait_until(lambda x: len(stops) == 2 and x.state_code == STATE_IDLE, max_ticks=700, desc="TC-06 stops", on_tick=track)
    assert stops == [5, 3]


def test_tc07_door_open_btn_reopens_while_closing() -> None:
    h = DeterministicHarness()
    h.cmd.door_open_btn = True
    h.write()
    h.step(1)
    h.cmd.door_open_btn = False
    h.write()
    h.wait_until(lambda x: x.state_code == STATE_DOOR_CLOSING and x.car_door_open_mm <= 250.0, desc="closing mid")
    h.cmd.door_open_btn = True
    h.write()
    s = h.wait_until(lambda x: x.state_code == STATE_DOOR_OPENING and x.door_open_cmd, desc="reopening")
    assert s.door_open_cmd is True
    h.cmd.door_open_btn = False
    h.write()
    h.wait_until(lambda x: x.state_code == STATE_DOOR_HOLD and x.door_opened_limit, desc="reopened full")


def test_tc08_and_tc09_kinematics_and_interlocks() -> None:
    h = DeterministicHarness()
    h.pulse_calls(car=[5])

    def check_kin(s: ElevatorSnapshot) -> None:
        assert abs(s.cwt_pos_mm - (12000.0 - s.car_pos_mm)) <= 0.1
        exp_ang = ((s.car_pos_mm / 300.0) * (180.0 / math.pi)) % 360.0
        diff = abs(s.sheave_angle_deg - exp_ang)
        assert min(diff, 360.0 - diff) <= 0.25

    h.wait_until(lambda x: x.state_code == STATE_RUN_HIGH and x.car_pos_mm >= 3000.0, desc="running", on_tick=check_kin)
    # Try forcing DoorOpenBtn while moving at high speed
    h.cmd.door_open_btn = True
    h.write()
    s = h.step(3)
    assert s.door_open_cmd is False
    h.cmd.door_open_btn = False
    h.write()
    h.wait_until(lambda x: x.current_floor == 5 and x.state_code == STATE_DOOR_HOLD, desc="5F hold", on_tick=check_kin)


def test_tc10_sim_reset_mid_flight() -> None:
    h = DeterministicHarness()
    h.pulse_calls(car=[5])
    h.wait_until(lambda x: x.car_pos_mm >= 4000.0, desc="mid flight")
    s = h.reset_1f()
    assert s.current_floor == 1 and s.car_pos_mm == pytest.approx(0.0) and not any(s.car_call_lamp)


def test_tc11_door_safety_edge_reopen_and_hold() -> None:
    h = DeterministicHarness()
    h.cmd.door_open_btn = True
    h.write()
    h.step(1)
    h.cmd.door_open_btn = False
    h.write()
    h.wait_until(lambda x: x.state_code == STATE_DOOR_CLOSING and x.car_door_open_mm <= 250.0, desc="closing")
    h.cmd.door_safety_edge = True
    h.write()
    h.wait_until(lambda x: x.state_code == STATE_DOOR_HOLD and x.door_opened_limit, desc="reopened by edge")
    # Pressing DoorCloseBtn while safety edge is active must be blocked
    h.cmd.door_close_btn = True
    h.write()
    s = h.step(10)
    assert s.state_code == STATE_DOOR_HOLD and not s.door_close_cmd
    h.cmd.door_close_btn = False
    h.cmd.door_safety_edge = False
    h.write()
    h.wait_until(lambda x: x.state_code == STATE_IDLE and x.door_closed_limit, desc="closed after edge clear")


def test_tc12_overload_alarm_and_departure_block() -> None:
    h = DeterministicHarness()
    h.cmd.overload = True
    h.write()
    h.pulse_calls(car=[4])
    s = h.wait_until(lambda x: x.state_code == STATE_DOOR_HOLD and x.alarm_buzzer, desc="overload hold")
    assert s.door_opened_limit and not s.brake_release
    s = h.step(20)
    assert s.state_code == STATE_DOOR_HOLD and s.alarm_buzzer and not s.brake_release
    h.cmd.overload = False
    h.write()
    s = h.wait_until(lambda x: x.current_floor == 4 and x.state_code == STATE_DOOR_HOLD, max_ticks=400, desc="depart 4F")
    assert s.alarm_buzzer is False


def test_tc13_fire_recall_safe_reversal_to_1f() -> None:
    h = DeterministicHarness()
    h.pulse_calls(car=[5])
    h.wait_until(lambda x: x.state_code == STATE_RUN_HIGH and x.car_pos_mm >= 4500.0, desc="ascend 4500mm")
    h.cmd.fire_recall = True
    h.write()
    # Additional calls must be ignored during fire recall
    h.pulse_calls(car=[4])
    s = h.wait_until(
        lambda x: x.state_code == STATE_FIRE_RECALL and x.current_floor == 1 and x.door_opened_limit,
        max_ticks=400,
        desc="fire recall 1F open",
    )
    assert not any(s.car_call_lamp)
    h.cmd.fire_recall = False
    h.write()
    h.wait_until(lambda x: x.state_code == STATE_IDLE and x.door_closed_limit, desc="exit fire recall")


def test_tc14_estop_latch_and_manual_fault_reset() -> None:
    h = DeterministicHarness()
    h.pulse_calls(car=[5])
    h.wait_until(lambda x: x.state_code == STATE_RUN_HIGH and x.car_pos_mm >= 2000.0, desc="running")
    h.cmd.emergency_stop = True
    s = h.write()
    assert s.state_code == STATE_FAULT_ESTOP and s.alarm_buzzer and not s.brake_release and not s.motor_up
    # Release E-Stop: must stay latched in FAULT_ESTOP
    h.cmd.emergency_stop = False
    h.write()
    s = h.step(5)
    assert s.state_code == STATE_FAULT_ESTOP and s.alarm_buzzer
    # Rising edge FaultReset clears latch
    h.cmd.fault_reset = True
    s = h.write()
    assert s.state_code == STATE_IDLE and not s.alarm_buzzer
    h.cmd.fault_reset = False
    h.write()


def test_tc15_upper_and_lower_overtravel_limits() -> None:
    h = DeterministicHarness()
    for pos in (12200.0, -200.0):
        h.cmd.use_external_sensor = True
        h.write()
        h.plc.write_ext_sensor(pos, 2.0)
        s = h.step(1)
        assert s.state_code == STATE_FAULT_ESTOP and s.alarm_buzzer
        assert (s.upper_limit if pos > 0 else s.lower_limit) is True
        # Restore valid coordinate & clear external override
        h.plc.write_ext_sensor(12000.0 if pos > 0 else 0.0, 2.0)
        s = h.step(1)
        assert not s.upper_limit and not s.lower_limit
        h.cmd.use_external_sensor = False
        h.write()
        h.cmd.fault_reset = True
        s = h.write()
        assert s.state_code == STATE_IDLE and not s.alarm_buzzer
        h.cmd.fault_reset = False
        h.write()


def test_tc16_inspection_mode_and_low_speed_jog() -> None:
    h = DeterministicHarness()
    h.cmd.inspection_mode = True
    s = h.write()
    assert s.state_code == STATE_INSPECTION
    h.pulse_calls(car=[5])
    s = h.step(5)
    assert s.state_code == STATE_INSPECTION and not any(s.car_call_lamp) and s.car_pos_mm == pytest.approx(0.0)
    # Jog UP at SpeedLow (200 mm/s)
    h.cmd.inspection_up = True
    h.write()
    s = h.step(10)  # 1.0 s -> ~200 mm
    assert s.motor_up and s.speed_low and not s.speed_high and s.car_pos_mm > 150.0
    pos_after_up = s.car_pos_mm
    # Simultaneous UP+DOWN must halt immediately
    h.cmd.inspection_down = True
    h.write()
    s = h.step(5)
    assert not s.motor_up and not s.motor_down and not s.brake_release and s.car_pos_mm == pytest.approx(pos_after_up)
    # Jog DOWN only
    h.cmd.inspection_up = False
    h.write()
    s = h.step(5)
    assert s.motor_down and s.speed_low and s.car_pos_mm < pos_after_up - 50.0
    # Exit inspection
    h.cmd.inspection_down = False
    h.cmd.inspection_mode = False
    s = h.write()
    assert s.state_code == STATE_IDLE
