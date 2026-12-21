"""Phase 2 L2 co-simulation bridge (S7-PLCSIM Advanced <-> SolidWorks 2026 COM + Web HMI)."""

from bridge.protocol import (
    DB_NUM,
    DB_SIZE,
    CmdState,
    ElevatorSnapshot,
    STATE_NAMES,
    check_hard_interlocks,
    decode_db100,
    encode_cmd_area,
    encode_db100,
)

__all__ = [
    "DB_NUM",
    "DB_SIZE",
    "CmdState",
    "ElevatorSnapshot",
    "STATE_NAMES",
    "check_hard_interlocks",
    "decode_db100",
    "encode_cmd_area",
    "encode_db100",
]
