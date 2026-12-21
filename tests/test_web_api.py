"""Offline integration tests for CoSimEngine + Web HMI HTTP/SSE API."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

import pytest

from bridge.engine import CoSimEngine
from bridge.plc_client import MockPLCBackend
from bridge.protocol import STATE_FAULT_ESTOP, STATE_IDLE, STATE_INSPECTION
from bridge.web_server import start_web_server_background


def _http_json(url: str, body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"} if data is not None else {},
        method="POST" if data is not None else "GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=3.0) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


@pytest.fixture()
def running_bridge():
    plc = MockPLCBackend(realtime=True, initial_scale=3.0)
    engine = CoSimEngine(plc, sw_driver=None, poll_hz=30.0, initial_scale=3.0, jog_watchdog_s=0.45)
    engine.start()
    server, _ = start_web_server_background(engine, host="127.0.0.1", port=0)
    port = server.server_address[1]
    base_url = f"http://127.0.0.1:{port}"
    yield base_url, engine
    server.shutdown()
    server.server_close()
    engine.stop()


def test_static_assets_and_initial_state_and_sse(running_bridge) -> None:
    base_url, _ = running_bridge
    for asset in ("/", "/style.css", "/app.js"):
        with urllib.request.urlopen(base_url + asset, timeout=3.0) as resp:
            assert resp.status == 200
            assert len(resp.read()) > 100

    code, st = _http_json(base_url + "/api/state")
    assert code == 200
    assert st["plc"]["mode"] == "mock"
    assert st["plc"]["connected"] is True
    assert st["data"]["telemetry"]["current_floor"] == 1
    assert st["data"]["telemetry"]["state_code"] == STATE_IDLE

    # Verify SSE stream yields an initial `data: {...}` frame immediately
    with urllib.request.urlopen(base_url + "/api/events", timeout=3.0) as resp:
        assert "text/event-stream" in resp.headers.get("Content-Type", "")
        line = resp.readline().decode("utf-8").strip()
        assert line.startswith("data: ")
        payload = json.loads(line[6:])
        assert payload["data"]["telemetry"]["current_floor"] == 1


def test_web_call_estop_fault_reset_and_deadman_jog(running_bridge) -> None:
    base_url, engine = running_bridge

    # Boundary validation: 5F HallUp and 1F HallDown rejected with 400
    code, _ = _http_json(base_url + "/api/cmd/call", {"kind": "hall_up", "floor": 5})
    assert code == 400
    code, _ = _http_json(base_url + "/api/cmd/call", {"kind": "hall_down", "floor": 1})
    assert code == 400

    # Valid call 3F moves elevator
    code, _ = _http_json(base_url + "/api/cmd/call", {"kind": "car", "floor": 3})
    assert code == 200
    deadline = time.monotonic() + 2.5
    while time.monotonic() < deadline and engine.get_snapshot().car_pos_mm < 300.0:
        time.sleep(0.05)
    assert engine.get_snapshot().car_pos_mm >= 300.0

    # E-Stop latches 99, releasing keeps 99, FaultReset restores IDLE
    assert _http_json(base_url + "/api/cmd/toggle", {"name": "emergency_stop", "value": True})[0] == 200
    time.sleep(0.15)
    assert engine.get_snapshot().state_code == STATE_FAULT_ESTOP
    assert _http_json(base_url + "/api/cmd/toggle", {"name": "emergency_stop", "value": False})[0] == 200
    time.sleep(0.15)
    assert engine.get_snapshot().state_code == STATE_FAULT_ESTOP
    assert _http_json(base_url + "/api/cmd/pulse", {"name": "fault_reset", "duration_ms": 200})[0] == 200
    time.sleep(0.25)
    assert engine.get_snapshot().state_code == STATE_IDLE

    # Dead-man jog safety watchdog auto-releases even without explicit release call
    assert _http_json(base_url + "/api/cmd/toggle", {"name": "inspection_mode", "value": True})[0] == 200
    time.sleep(0.12)
    assert engine.get_snapshot().state_code == STATE_INSPECTION
    assert _http_json(base_url + "/api/cmd/jog", {"direction": "up", "active": True})[0] == 200
    time.sleep(0.15)
    assert engine.get_snapshot().inspection_up is True
    # Wait past jog_watchdog_s (0.45s) without sending keepalive -> must auto-release!
    time.sleep(0.55)
    assert engine.get_snapshot().inspection_up is False
    assert engine.get_snapshot().motor_up is False

    # Overtravel upper limit injection + clear + reset
    assert _http_json(base_url + "/api/cmd/toggle", {"name": "inspection_mode", "value": False})[0] == 200
    assert _http_json(base_url + "/api/cmd/overtravel", {"mode": "upper"})[0] == 200
    time.sleep(0.2)
    assert engine.get_snapshot().state_code == STATE_FAULT_ESTOP
    assert engine.get_snapshot().upper_limit is True
    assert _http_json(base_url + "/api/cmd/overtravel", {"mode": "clear"})[0] == 200
    time.sleep(0.2)
    assert engine.get_snapshot().upper_limit is False
    assert _http_json(base_url + "/api/cmd/pulse", {"name": "fault_reset", "duration_ms": 200})[0] == 200
    time.sleep(0.25)
    assert engine.get_snapshot().state_code == STATE_IDLE
