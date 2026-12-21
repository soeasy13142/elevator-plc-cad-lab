"""Unified CLI launcher for the Phase 2 L2 Co-Simulation Bridge & Industrial Web HMI.

Examples:
  # Full live closed-loop: S7-PLCSIM Advanced <-> SolidWorks 2026 COM + Web HMI
  .venv\\Scripts\\python.exe bridge\\run_l2.py --host 192.168.0.1 --port 8765 --open-browser

  # Live PLC + Web HMI only (skip SolidWorks COM)
  .venv\\Scripts\\python.exe bridge\\run_l2.py --host 192.168.0.1 --no-sw --open-browser

  # Offline experience without Siemens PLCSIM (Mock S7-1500 SCL mirror + Web HMI)
  .venv\\Scripts\\python.exe bridge\\run_l2.py --mock-plc --no-sw --open-browser

  # Offline Mock PLC driving live SolidWorks 2026 3D assembly
  .venv\\Scripts\\python.exe bridge\\run_l2.py --mock-plc --open-browser
"""

from __future__ import annotations

import argparse
import os
import sys
import time
import webbrowser

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from bridge.engine import CoSimEngine  # noqa: E402
from bridge.plc_client import MockPLCBackend, PLCBackend, Snap7PLCBackend  # noqa: E402
from bridge.sw_driver import SolidWorksDriver  # noqa: E402
from bridge.web_server import create_web_server  # noqa: E402


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Five-Floor Elevator L2 Co-Simulation Bridge & Web HMI")
    p.add_argument("--host", default="192.168.0.1", help="S7-PLCSIM Advanced IP (default: 192.168.0.1)")
    p.add_argument("--rack", type=int, default=0, help="S7 rack (default: 0)")
    p.add_argument("--slot", type=int, default=1, help="S7 slot (default: 1)")
    p.add_argument("--mock-plc", action="store_true", help="Use offline isomorphic Python S7-1500 mirror")
    p.add_argument("--no-sw", action="store_true", help="Disable SolidWorks COM 3D driving")
    p.add_argument("--no-ropes", action="store_true", help="Suppress dynamic wire ropes in SolidWorks for max FPS")
    p.add_argument("--scale", type=float, default=None, help="Initial SimTimeScale [0.5 .. 3.0]")
    p.add_argument("--bind", default="127.0.0.1", help="HTTP bind address (default: 127.0.0.1)")
    p.add_argument("--port", type=int, default=8765, help="HTTP port (default: 8765)")
    p.add_argument("--poll-hz", type=float, default=25.0, help="PLC polling frequency in Hz (default: 25)")
    p.add_argument("--open-browser", action="store_true", help="Automatically open Web HMI in default browser")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    plc: PLCBackend
    if args.mock_plc:
        plc = MockPLCBackend(realtime=True, initial_scale=args.scale if args.scale is not None else 1.0)
    else:
        plc = Snap7PLCBackend(host=args.host, rack=args.rack, slot=args.slot)

    sw_driver = None if args.no_sw else SolidWorksDriver(ropes_enabled=not args.no_ropes)
    engine = CoSimEngine(plc, sw_driver, poll_hz=args.poll_hz, initial_scale=args.scale)

    print("===================================================================")
    print(" elevator-plc-cad-lab | Phase 2 L2 Co-Simulation Bridge & Web HMI")
    print("===================================================================")
    print(f"  PLC Backend : {plc.endpoint_label}")
    print(f"  SolidWorks  : {'DISABLED (--no-sw)' if args.no_sw else ('ACTIVE (Ropes ON)' if not args.no_ropes else 'ACTIVE (Ropes Suppressed)')}")

    engine.start()
    server = create_web_server(engine, host=args.bind, port=args.port)
    url = f"http://{args.bind}:{args.port}/"
    print(f"  Web HMI URL : {url}")
    print("  Press Ctrl+C to stop safely.")
    print("===================================================================")

    if args.open_browser:
        webbrowser.open(url)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down L2 bridge cleanly...")
    finally:
        server.shutdown()
        server.server_close()
        engine.stop()
        time.sleep(0.05)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
