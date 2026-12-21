"""DB100 (ElevatorIO_DB) binary codec, domain state models, and hard-interlock checks.

Strictly mirrors specs/io-map.md v1.1.0 & specs/state-machine.md v1.1.0:
  - DB100 Standard (non-optimized) layout, total 84 bytes, big-endian S7 byte order:
      Cmd       : bytes  0..13 (14 B)
      SimSensor : bytes 14..25 (12 B)
      Actuator  : bytes 26..35 (10 B)
      Telemetry : bytes 36..83 (48 B)
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from typing import Any

DB_NUM = 100
DB_SIZE = 84
CMD_SIZE = 14

STATE_IDLE = 0
STATE_PREPARE_RUN = 10
STATE_RUN_HIGH = 20
STATE_RUN_LOW = 30
STATE_LEVEL_STOP = 40
STATE_DOOR_OPENING = 50
STATE_DOOR_HOLD = 60
STATE_DOOR_CLOSING = 70
STATE_INSPECTION = 90
STATE_FIRE_RECALL = 95
STATE_FAULT_ESTOP = 99

STATE_NAMES: dict[int, tuple[str, str]] = {
    STATE_IDLE: ("IDLE", "待机停层"),
    STATE_PREPARE_RUN: ("PREPARE_RUN", "松闸启车"),
    STATE_RUN_HIGH: ("RUN_HIGH", "高速运行"),
    STATE_RUN_LOW: ("RUN_LOW", "低速平层"),
    STATE_LEVEL_STOP: ("LEVEL_STOP", "平层抱闸"),
    STATE_DOOR_OPENING: ("DOOR_OPENING", "正在开门"),
    STATE_DOOR_HOLD: ("DOOR_HOLD", "开门保持"),
    STATE_DOOR_CLOSING: ("DOOR_CLOSING", "正在关门"),
    STATE_INSPECTION: ("INSPECTION", "轿顶检修"),
    STATE_FIRE_RECALL: ("FIRE_RECALL", "消防迫降"),
    STATE_FAULT_ESTOP: ("FAULT_ESTOP", "急停故障锁存"),
}

DIRECTION_NAMES: dict[int, tuple[str, str]] = {
    0: ("IDLE", "静止"),
    1: ("UP", "上行"),
    -1: ("DOWN", "下行"),
}


def _bit(buf: bytes | bytearray, byte_idx: int, bit_idx: int) -> bool:
    return bool((buf[byte_idx] >> bit_idx) & 1)


def _set_bit(buf: bytearray, byte_idx: int, bit_idx: int, val: bool) -> None:
    if val:
        buf[byte_idx] |= 1 << bit_idx
    else:
        buf[byte_idx] &= ~(1 << bit_idx)


def clamp_time_scale(scale: float) -> float:
    return max(0.5, min(3.0, float(scale)))


@dataclass
class CmdState:
    """Writable Cmd area (DB100 bytes 0..13)."""

    car_call: list[bool] = field(default_factory=lambda: [False] * 5)
    hall_up: list[bool] = field(default_factory=lambda: [False] * 5)
    hall_down: list[bool] = field(default_factory=lambda: [False] * 5)
    door_open_btn: bool = False
    door_close_btn: bool = False
    system_enable: bool = True
    sim_reset: bool = False
    sim_time_scale: float = 1.0
    use_external_sensor: bool = False
    door_safety_edge: bool = False
    overload: bool = False
    fire_recall: bool = False
    emergency_stop: bool = False
    inspection_mode: bool = False
    inspection_up: bool = False
    inspection_down: bool = False
    fault_reset: bool = False

    def copy(self) -> CmdState:
        return CmdState(
            car_call=list(self.car_call),
            hall_up=list(self.hall_up),
            hall_down=list(self.hall_down),
            door_open_btn=self.door_open_btn,
            door_close_btn=self.door_close_btn,
            system_enable=self.system_enable,
            sim_reset=self.sim_reset,
            sim_time_scale=self.sim_time_scale,
            use_external_sensor=self.use_external_sensor,
            door_safety_edge=self.door_safety_edge,
            overload=self.overload,
            fire_recall=self.fire_recall,
            emergency_stop=self.emergency_stop,
            inspection_mode=self.inspection_mode,
            inspection_up=self.inspection_up,
            inspection_down=self.inspection_down,
            fault_reset=self.fault_reset,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "car_call": list(self.car_call),
            "hall_up": list(self.hall_up),
            "hall_down": list(self.hall_down),
            "door_open_btn": self.door_open_btn,
            "door_close_btn": self.door_close_btn,
            "system_enable": self.system_enable,
            "sim_reset": self.sim_reset,
            "sim_time_scale": round(float(self.sim_time_scale), 2),
            "use_external_sensor": self.use_external_sensor,
            "door_safety_edge": self.door_safety_edge,
            "overload": self.overload,
            "fire_recall": self.fire_recall,
            "emergency_stop": self.emergency_stop,
            "inspection_mode": self.inspection_mode,
            "inspection_up": self.inspection_up,
            "inspection_down": self.inspection_down,
            "fault_reset": self.fault_reset,
        }


@dataclass
class ElevatorSnapshot:
    """Full 84-byte snapshot of DB100 (ElevatorIO_DB)."""

    # Cmd (0..13)
    car_call_cmd: list[bool]
    hall_up_cmd: list[bool]
    hall_down_cmd: list[bool]
    door_open_btn: bool
    door_close_btn: bool
    system_enable: bool
    sim_reset: bool
    sim_time_scale: float
    use_external_sensor: bool
    door_safety_edge: bool
    overload: bool
    fire_recall: bool
    emergency_stop: bool
    inspection_mode: bool
    inspection_up: bool
    inspection_down: bool
    fault_reset: bool
    # SimSensor (14..25)
    sensor_car_pos_mm: float
    sensor_door_open_mm: float
    sensor_current_floor: int
    at_level: bool
    door_closed_limit: bool
    door_opened_limit: bool
    upper_limit: bool
    lower_limit: bool
    # Actuator (26..35)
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
    # Telemetry (36..83)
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

    def cmd_state(self) -> CmdState:
        return CmdState(
            car_call=list(self.car_call_cmd),
            hall_up=list(self.hall_up_cmd),
            hall_down=list(self.hall_down_cmd),
            door_open_btn=self.door_open_btn,
            door_close_btn=self.door_close_btn,
            system_enable=self.system_enable,
            sim_reset=self.sim_reset,
            sim_time_scale=self.sim_time_scale,
            use_external_sensor=self.use_external_sensor,
            door_safety_edge=self.door_safety_edge,
            overload=self.overload,
            fire_recall=self.fire_recall,
            emergency_stop=self.emergency_stop,
            inspection_mode=self.inspection_mode,
            inspection_up=self.inspection_up,
            inspection_down=self.inspection_down,
            fault_reset=self.fault_reset,
        )

    def to_dict(self) -> dict[str, Any]:
        st_en, st_zh = STATE_NAMES.get(self.state_code, (f"STATE_{self.state_code}", "未知状态"))
        dir_en, dir_zh = DIRECTION_NAMES.get(self.direction, ("IDLE", "静止"))
        return {
            "cmd": self.cmd_state().to_dict(),
            "sensor": {
                "car_pos_mm": round(self.sensor_car_pos_mm, 2),
                "door_open_mm": round(self.sensor_door_open_mm, 2),
                "current_floor": self.sensor_current_floor,
                "at_level": self.at_level,
                "door_closed_limit": self.door_closed_limit,
                "door_opened_limit": self.door_opened_limit,
                "upper_limit": self.upper_limit,
                "lower_limit": self.lower_limit,
            },
            "actuator": {
                "motor_up": self.motor_up,
                "motor_down": self.motor_down,
                "speed_high": self.speed_high,
                "speed_low": self.speed_low,
                "brake_release": self.brake_release,
                "door_open_cmd": self.door_open_cmd,
                "door_close_cmd": self.door_close_cmd,
                "car_call_lamp": list(self.car_call_lamp),
                "hall_up_lamp": list(self.hall_up_lamp),
                "hall_down_lamp": list(self.hall_down_lamp),
                "alarm_buzzer": self.alarm_buzzer,
            },
            "telemetry": {
                "car_pos_mm": round(self.car_pos_mm, 2),
                "cwt_pos_mm": round(self.cwt_pos_mm, 2),
                "car_door_open_mm": round(self.car_door_open_mm, 2),
                "hall_door_open_mm": [round(v, 2) for v in self.hall_door_open_mm],
                "sheave_angle_deg": round(self.sheave_angle_deg, 2),
                "current_floor": self.current_floor,
                "target_floor": self.target_floor,
                "direction": self.direction,
                "direction_en": dir_en,
                "direction_zh": dir_zh,
                "state_code": self.state_code,
                "state_en": st_en,
                "state_zh": st_zh,
                "heartbeat": self.heartbeat,
            },
        }


def encode_cmd_area(cmd: CmdState) -> bytes:
    """Pack CmdState into DB100 bytes 0..13 (14 bytes)."""
    buf = bytearray(CMD_SIZE)
    for i in range(5):
        _set_bit(buf, 0, i, bool(cmd.car_call[i]))
        _set_bit(buf, 2, i, bool(cmd.hall_up[i]))
        _set_bit(buf, 4, i, bool(cmd.hall_down[i]))
    _set_bit(buf, 6, 0, cmd.door_open_btn)
    _set_bit(buf, 6, 1, cmd.door_close_btn)
    _set_bit(buf, 6, 2, cmd.system_enable)
    _set_bit(buf, 6, 3, cmd.sim_reset)
    struct.pack_into(">f", buf, 8, float(cmd.sim_time_scale))
    _set_bit(buf, 12, 0, cmd.use_external_sensor)
    _set_bit(buf, 12, 1, cmd.door_safety_edge)
    _set_bit(buf, 12, 2, cmd.overload)
    _set_bit(buf, 12, 3, cmd.fire_recall)
    _set_bit(buf, 12, 4, cmd.emergency_stop)
    _set_bit(buf, 12, 5, cmd.inspection_mode)
    _set_bit(buf, 12, 6, cmd.inspection_up)
    _set_bit(buf, 12, 7, cmd.inspection_down)
    _set_bit(buf, 13, 0, cmd.fault_reset)
    return bytes(buf)


def decode_db100(buf: bytes | bytearray) -> ElevatorSnapshot:
    """Unpack full 84-byte DB100 image into ElevatorSnapshot."""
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
        door_safety_edge=_bit(buf, 12, 1),
        overload=_bit(buf, 12, 2),
        fire_recall=_bit(buf, 12, 3),
        emergency_stop=_bit(buf, 12, 4),
        inspection_mode=_bit(buf, 12, 5),
        inspection_up=_bit(buf, 12, 6),
        inspection_down=_bit(buf, 12, 7),
        fault_reset=_bit(buf, 13, 0),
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


def encode_db100(snap: ElevatorSnapshot) -> bytes:
    """Pack full ElevatorSnapshot into 84-byte DB100 image (for testing & diagnostics)."""
    buf = bytearray(DB_SIZE)
    buf[0:CMD_SIZE] = encode_cmd_area(snap.cmd_state())

    struct.pack_into(">f", buf, 14, float(snap.sensor_car_pos_mm))
    struct.pack_into(">f", buf, 18, float(snap.sensor_door_open_mm))
    struct.pack_into(">h", buf, 22, int(snap.sensor_current_floor))
    _set_bit(buf, 24, 0, snap.at_level)
    _set_bit(buf, 24, 1, snap.door_closed_limit)
    _set_bit(buf, 24, 2, snap.door_opened_limit)
    _set_bit(buf, 24, 3, snap.upper_limit)
    _set_bit(buf, 24, 4, snap.lower_limit)

    _set_bit(buf, 26, 0, snap.motor_up)
    _set_bit(buf, 26, 1, snap.motor_down)
    _set_bit(buf, 26, 2, snap.speed_high)
    _set_bit(buf, 26, 3, snap.speed_low)
    _set_bit(buf, 26, 4, snap.brake_release)
    _set_bit(buf, 26, 5, snap.door_open_cmd)
    _set_bit(buf, 26, 6, snap.door_close_cmd)
    for i in range(5):
        _set_bit(buf, 28, i, bool(snap.car_call_lamp[i]))
        _set_bit(buf, 30, i, bool(snap.hall_up_lamp[i]))
        _set_bit(buf, 32, i, bool(snap.hall_down_lamp[i]))
    _set_bit(buf, 34, 0, snap.alarm_buzzer)

    struct.pack_into(">f", buf, 36, float(snap.car_pos_mm))
    struct.pack_into(">f", buf, 40, float(snap.cwt_pos_mm))
    struct.pack_into(">f", buf, 44, float(snap.car_door_open_mm))
    struct.pack_into(">5f", buf, 48, *(float(v) for v in snap.hall_door_open_mm))
    struct.pack_into(">f", buf, 68, float(snap.sheave_angle_deg))
    struct.pack_into(">h", buf, 72, int(snap.current_floor))
    struct.pack_into(">h", buf, 74, int(snap.target_floor))
    struct.pack_into(">h", buf, 76, int(snap.direction))
    struct.pack_into(">h", buf, 78, int(snap.state_code))
    struct.pack_into(">i", buf, 80, int(snap.heartbeat))
    return bytes(buf)


def check_hard_interlocks(snap: ElevatorSnapshot) -> list[str]:
    """Validate the 5 unconditional hard safety interlocks from specs/state-machine.md Section 3."""
    violations: list[str] = []
    if snap.motor_up and snap.motor_down:
        violations.append("MOTOR_MUTEX: MotorUp and MotorDown both TRUE")
    if snap.door_open_cmd and snap.door_close_cmd:
        violations.append("DOOR_MUTEX: DoorOpenCmd and DoorCloseCmd both TRUE")
    if (not snap.door_closed_limit) and (snap.brake_release or snap.motor_up or snap.motor_down):
        violations.append(
            f"DOOR_INTERLOCK: Traction/Brake active while door open ({snap.car_door_open_mm:.1f}mm)"
        )
    if (snap.motor_up or snap.motor_down or snap.brake_release or (not snap.at_level)) and snap.door_open_cmd:
        violations.append(
            f"RUN_DOOR_INTERLOCK: DoorOpenCmd active while moving or not AtLevel (pos={snap.car_pos_mm:.1f}mm)"
        )
    if snap.car_pos_mm <= 0.0 and snap.motor_down:
        violations.append(f"SOFT_LIMIT_LOW: MotorDown active at CarPos={snap.car_pos_mm:.1f}mm")
    if snap.car_pos_mm >= 12000.0 and snap.motor_up:
        violations.append(f"SOFT_LIMIT_HIGH: MotorUp active at CarPos={snap.car_pos_mm:.1f}mm")
    return violations
