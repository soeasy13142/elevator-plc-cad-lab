"""Unit tests for DB100 (84-byte Standard layout) binary codec & hard safety interlocks."""

from __future__ import annotations

import struct

import pytest

from bridge.protocol import (
    CMD_SIZE,
    DB_SIZE,
    STATE_RUN_HIGH,
    CmdState,
    ElevatorSnapshot,
    check_hard_interlocks,
    decode_db100,
    encode_cmd_area,
    encode_db100,
)


def test_cmd_area_byte_and_bit_offsets_match_spec() -> None:
    cmd = CmdState(
        car_call=[True, False, True, False, True],
        hall_up=[False, True, False, True, False],
        hall_down=[False, False, True, False, True],
        door_open_btn=True,
        door_close_btn=False,
        system_enable=True,
        sim_reset=True,
        sim_time_scale=2.5,
        use_external_sensor=True,
        door_safety_edge=True,
        overload=False,
        fire_recall=True,
        emergency_stop=False,
        inspection_mode=True,
        inspection_up=True,
        inspection_down=False,
        fault_reset=True,
    )
    raw = encode_cmd_area(cmd)
    assert len(raw) == CMD_SIZE == 14
    assert raw[0] == 0b00010101  # CarCall 1,3,5
    assert raw[2] == 0b00001010  # HallUp 2,4
    assert raw[4] == 0b00010100  # HallDown 3,5
    assert raw[6] == 0b00001101  # DoorOpen(0), SystemEnable(2), SimReset(3)
    assert struct.unpack_from(">f", raw, 8)[0] == pytest.approx(2.5)
    # Byte 12: UseExt(0), SafetyEdge(1), FireRecall(3), InspectMode(5), InspectUp(6)
    assert raw[12] == 0b01101011
    # Byte 13: FaultReset(0)
    assert raw[13] == 0b00000001


def test_full_db100_roundtrip_84_bytes() -> None:
    snap = ElevatorSnapshot(
        car_call_cmd=[False, True, False, False, True],
        hall_up_cmd=[True, False, True, False, False],
        hall_down_cmd=[False, False, False, True, False],
        door_open_btn=False,
        door_close_btn=True,
        system_enable=True,
        sim_reset=False,
        sim_time_scale=1.5,
        use_external_sensor=False,
        door_safety_edge=False,
        overload=True,
        fire_recall=False,
        emergency_stop=False,
        inspection_mode=False,
        inspection_up=False,
        inspection_down=True,
        fault_reset=True,
        sensor_car_pos_mm=6000.0,
        sensor_door_open_mm=225.5,
        sensor_current_floor=3,
        at_level=True,
        door_closed_limit=False,
        door_opened_limit=False,
        upper_limit=False,
        lower_limit=False,
        motor_up=False,
        motor_down=False,
        speed_high=False,
        speed_low=False,
        brake_release=False,
        door_open_cmd=True,
        door_close_cmd=False,
        car_call_lamp=[False, False, False, False, True],
        hall_up_lamp=[False, True, False, False, False],
        hall_down_lamp=[False, False, False, True, False],
        alarm_buzzer=True,
        car_pos_mm=6000.0,
        cwt_pos_mm=6000.0,
        car_door_open_mm=225.5,
        hall_door_open_mm=[2.0, 2.0, 225.5, 2.0, 2.0],
        sheave_angle_deg=114.59,
        current_floor=3,
        target_floor=5,
        direction=1,
        state_code=STATE_RUN_HIGH,
        heartbeat=123456,
    )
    raw = encode_db100(snap)
    assert len(raw) == DB_SIZE == 84
    decoded = decode_db100(raw)

    assert decoded.car_call_cmd == snap.car_call_cmd
    assert decoded.inspection_down is True
    assert decoded.fault_reset is True
    assert decoded.sensor_car_pos_mm == pytest.approx(6000.0)
    assert decoded.sensor_current_floor == 3
    assert decoded.alarm_buzzer is True
    assert decoded.car_call_lamp == snap.car_call_lamp
    assert decoded.hall_door_open_mm == pytest.approx([2.0, 2.0, 225.5, 2.0, 2.0])
    assert decoded.sheave_angle_deg == pytest.approx(114.59, rel=1e-4)
    assert decoded.heartbeat == 123456


def test_hard_interlock_checker_detects_all_violations() -> None:
    bad = decode_db100(bytes(DB_SIZE))
    bad.motor_up = True
    bad.motor_down = True
    bad.door_open_cmd = True
    bad.door_close_cmd = True
    bad.brake_release = True
    bad.door_closed_limit = False
    bad.at_level = False
    bad.car_pos_mm = 0.0
    v = check_hard_interlocks(bad)
    codes = {msg.split(":")[0] for msg in v}
    assert {"MOTOR_MUTEX", "DOOR_MUTEX", "DOOR_INTERLOCK", "RUN_DOOR_INTERLOCK", "SOFT_LIMIT_LOW"} <= codes
