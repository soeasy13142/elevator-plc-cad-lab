"""End-to-end Phase 2 L2 Co-Simulation Acceptance Suite (S7-PLCSIM Advanced <-> SolidWorks 2026 COM).

Runs 6 comprehensive closed-loop scenarios through CoSimEngine:
  L2-01: Full-collective multi-stop round trip (1F -> 3F -> 5F -> 2F) + multi-turn sheave & AABB audit
  L2-02: Door safety edge (light curtain) mid-close reopen & hold
  L2-03: Overload alarm hold, departure inhibition, and recovery to 4F
  L2-04: Mid-ascent Fire Recall safe reversal to 1F open standby
  L2-05: Mid-flight Emergency Stop latch + Overtravel (+12200 mm) SW safe-clamping + FaultReset
  L2-06: Car-top Inspection low-speed jog + live dynamic-ropes ON/OFF FPS benchmark

At every stop/checkpoint, probes actual SolidWorks component world AABBs (`comp.GetBox`) via the
COM STA thread and asserts <= 1.0 mm tracking accuracy against live PLC DB100 Telemetry.

Usage:
  .venv\\Scripts\\python.exe sim\\verify_l2_cosim.py --host 192.168.0.1 --scale 2.5
  .venv\\Scripts\\python.exe sim\\verify_l2_cosim.py --mock-plc --no-sw --scale 3.0
"""

from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import sys
import time
from typing import Any, Callable

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
_CAD_SCRIPTS = os.path.join(REPO_ROOT, "cad", "scripts")
if _CAD_SCRIPTS not in sys.path:
    sys.path.insert(0, _CAD_SCRIPTS)

from build_elevator_assembly import derive_geometry, expected_world_bboxes, load_dimensions  # noqa: E402
from bridge.engine import CoSimEngine  # noqa: E402
from bridge.plc_client import MockPLCBackend, PLCBackend, Snap7PLCBackend  # noqa: E402
from bridge.protocol import (  # noqa: E402
    STATE_DOOR_CLOSING,
    STATE_DOOR_HOLD,
    STATE_DOOR_OPENING,
    STATE_FAULT_ESTOP,
    STATE_FIRE_RECALL,
    STATE_IDLE,
    STATE_INSPECTION,
    STATE_RUN_HIGH,
    ElevatorSnapshot,
)
from bridge.sw_driver import SolidWorksDriver  # noqa: E402


def wait_until(
    engine: CoSimEngine,
    pred: Callable[[ElevatorSnapshot], bool],
    *,
    timeout_s: float = 25.0,
    desc: str = "",
    on_sample: Callable[[ElevatorSnapshot], None] | None = None,
) -> ElevatorSnapshot:
    deadline = time.monotonic() + timeout_s
    last = engine.get_snapshot()
    while time.monotonic() < deadline:
        snap = engine.get_snapshot()
        last = snap
        if on_sample is not None:
            on_sample(snap)
        if pred(snap):
            return snap
        time.sleep(0.04)
    raise AssertionError(
        f"Timeout ({timeout_s:.1f}s) waiting for '{desc}': "
        f"state={last.state_code}, floor={last.current_floor}, target={last.target_floor}, "
        f"pos={last.car_pos_mm:.1f}mm, door={last.car_door_open_mm:.1f}mm"
    )


def verify_sw_alignment(
    engine: CoSimEngine,
    geom: dict[str, Any],
    label: str,
    *,
    tol_mm: float = 1.0,
    expect_ropes: bool = True,
) -> dict[str, Any]:
    """Compare live SolidWorks component world AABBs against live PLC DB100 Telemetry."""
    snap = engine.get_snapshot()
    if engine.sw_driver is None:
        return {"label": label, "skipped": True, "car_pos_mm": round(snap.car_pos_mm, 2)}

    # Ensure SolidWorks STA thread has synced the latest settled snapshot
    time.sleep(0.22)
    snap = engine.get_snapshot()
    engine.sw_driver.submit_snapshot(snap)
    boxes = engine.sw_driver.request_world_bboxes(timeout_s=10.0)

    car_y = max(0.0, min(geom["travel_mm"], snap.car_pos_mm))
    car_d = max(geom["doors"]["closed_gap"], min(geom["doors"]["max_stroke"], snap.car_door_open_mm))
    active_floor = snap.current_floor if snap.at_level else None
    hall_d = (
        max(geom["doors"]["closed_gap"], min(geom["doors"]["max_stroke"], snap.hall_door_open_mm[active_floor - 1]))
        if active_floor is not None
        else geom["doors"]["closed_gap"]
    )
    exp = expected_world_bboxes(geom, car_y, car_d, active_floor, hall_d)

    keys_to_check = [
        "CarFrame",
        "Counterweight",
        "CarDoorLeft",
        "CarDoorRight",
        "TractionSheave",
    ]
    if expect_ropes:
        keys_to_check.extend(["CarRopes", "CwtRopes"])
    for f in geom["doors"]["hall_floors"]:
        keys_to_check.append(f"HallDoorLeft_F{f}")
        keys_to_check.append(f"HallDoorRight_F{f}")

    max_err_overall = 0.0
    worst_part = ""
    details: dict[str, float] = {}

    for key in keys_to_check:
        if key not in boxes:
            raise AssertionError(f"[{label}] Missing SolidWorks component AABB for {key}")
        box = boxes[key]
        if key == "TractionSheave":
            t = geom["traction"]
            theta = math.radians(snap.sheave_angle_deg % 360.0)
            cx = (box[0] + box[3]) / 2.0
            cy = (box[1] + box[4]) / 2.0
            hx = (box[3] - box[0]) / 2.0
            hy = (box[4] - box[1]) / 2.0
            exp_h = t["sheave_r"] * (abs(math.cos(theta)) + abs(math.sin(theta)))
            err = max(
                abs(cx - t["sheave_axle_x"]),
                abs(cy - t["sheave_axle_y"]),
                abs(box[2] - t["sheave_z"][0]),
                abs(box[5] - t["sheave_z"][1]),
                abs(hx - exp_h),
                abs(hy - exp_h),
            )
        else:
            err = max(abs(box[i] - exp[key][i]) for i in range(6))
        details[key] = round(err, 3)
        if err > max_err_overall:
            max_err_overall = err
            worst_part = key
        if err > tol_mm:
            raise AssertionError(
                f"[{label}] SW/PLC mismatch on {key}: err={err:.2f}mm > {tol_mm}mm "
                f"(actual={box}, expected={[round(v, 2) for v in exp.get(key, [])]})"
            )

    print(
        f"  [SW-AABB {label}] PASS: checked={len(keys_to_check)} parts, "
        f"max_err={max_err_overall:.2f}mm ({worst_part}), "
        f"PLC=(Y={snap.car_pos_mm:.1f}mm, D={snap.car_door_open_mm:.1f}mm, θ={snap.sheave_angle_deg:.1f}°)"
    )
    return {
        "label": label,
        "checked_parts": len(keys_to_check),
        "max_err_mm": round(max_err_overall, 3),
        "worst_part": worst_part,
        "plc_car_pos_mm": round(snap.car_pos_mm, 2),
        "plc_door_mm": round(snap.car_door_open_mm, 2),
        "plc_sheave_deg": round(snap.sheave_angle_deg, 2),
    }


def reset_1f(engine: CoSimEngine, scale: float) -> ElevatorSnapshot:
    engine.set_time_scale(scale)
    engine.pulse_button("sim_reset", duration_s=0.22)
    time.sleep(0.28)
    return wait_until(
        engine,
        lambda s: s.state_code == STATE_IDLE and abs(s.car_pos_mm) <= 1.0 and s.door_closed_limit,
        timeout_s=5.0,
        desc="reset_1f",
    )


def run_suite(args: argparse.Namespace) -> dict[str, Any]:
    spec = load_dimensions(os.path.join(REPO_ROOT, "specs", "dimensions.yaml"))
    geom = derive_geometry(spec)

    plc: PLCBackend = (
        MockPLCBackend(realtime=True, initial_scale=args.scale)
        if args.mock_plc
        else Snap7PLCBackend(host=args.host, rack=args.rack, slot=args.slot)
    )
    sw_driver = None if args.no_sw else SolidWorksDriver(ropes_enabled=True)
    engine = CoSimEngine(plc, sw_driver, poll_hz=25.0, initial_scale=args.scale)

    report: dict[str, Any] = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "plc_mode": plc.mode_name,
        "plc_endpoint": plc.endpoint_label,
        "sw_enabled": not args.no_sw,
        "sim_time_scale": args.scale,
        "scenarios": [],
        "aabb_checks": [],
    }

    t_suite0 = time.perf_counter()
    engine.start()
    try:
        if sw_driver is not None and not sw_driver.get_metrics()["connected"]:
            raise RuntimeError(f"SolidWorks COM driver failed to connect: {sw_driver.get_metrics()['last_error']}")

        def record_scenario(name: str, ok: bool, detail: str, elapsed_s: float) -> None:
            print(f"[{'PASS' if ok else 'FAIL'}] {name} ({elapsed_s:.2f}s) - {detail}")
            report["scenarios"].append(
                {"name": name, "pass": ok, "elapsed_s": round(elapsed_s, 2), "detail": detail}
            )

        # ------------------------------------------------------------------
        # L2-01: Full-collective multi-stop round trip (1F -> 3F -> 5F -> 2F)
        # ------------------------------------------------------------------
        t0 = time.perf_counter()
        reset_1f(engine, args.scale)
        report["aabb_checks"].append(verify_sw_alignment(engine, geom, "L2-01_1F_Closed"))

        engine.pulse_call("car", 5)
        engine.pulse_call("hall_up", 3)
        engine.pulse_call("hall_down", 2)

        stops: list[int] = []
        prev_st = STATE_IDLE

        def track_stops(s: ElevatorSnapshot) -> None:
            nonlocal prev_st
            if s.state_code == STATE_DOOR_OPENING and prev_st != STATE_DOOR_OPENING:
                stops.append(s.current_floor)
            prev_st = s.state_code

        wait_until(
            engine,
            lambda s: s.current_floor == 3 and s.state_code == STATE_DOOR_HOLD and s.door_opened_limit,
            timeout_s=20.0,
            desc="L2-01 stop at 3F Open",
            on_sample=track_stops,
        )
        report["aabb_checks"].append(verify_sw_alignment(engine, geom, "L2-01_3F_Open"))

        wait_until(
            engine,
            lambda s: s.current_floor == 5 and s.state_code == STATE_DOOR_HOLD and s.door_opened_limit,
            timeout_s=20.0,
            desc="L2-01 stop at 5F Open",
            on_sample=track_stops,
        )
        report["aabb_checks"].append(verify_sw_alignment(engine, geom, "L2-01_5F_Open"))

        wait_until(
            engine,
            lambda s: s.current_floor == 2 and s.state_code == STATE_DOOR_HOLD and s.door_opened_limit,
            timeout_s=25.0,
            desc="L2-01 stop at 2F Open",
            on_sample=track_stops,
        )
        report["aabb_checks"].append(verify_sw_alignment(engine, geom, "L2-01_2F_Open"))

        assert stops == [3, 5, 2], f"Expected full-collective stops [3, 5, 2], got {stops}"
        record_scenario(
            "L2-01_FullCollective_1F_3F_5F_2F",
            True,
            f"stops={stops}, multi-turn sheave & all 15+2 CAD drivers aligned",
            time.perf_counter() - t0,
        )

        # ------------------------------------------------------------------
        # L2-02: Door Safety Edge (light curtain) mid-close reopen
        # ------------------------------------------------------------------
        t0 = time.perf_counter()
        wait_until(
            engine,
            lambda s: s.state_code == STATE_DOOR_CLOSING and s.car_door_open_mm <= 320.0,
            timeout_s=10.0,
            desc="L2-02 2F DOOR_CLOSING",
        )
        engine.pulse_button("door_safety_edge", duration_s=1.0)
        wait_until(
            engine,
            lambda s: s.state_code == STATE_DOOR_HOLD and s.door_opened_limit,
            timeout_s=8.0,
            desc="L2-02 reopened to 450mm",
        )
        report["aabb_checks"].append(verify_sw_alignment(engine, geom, "L2-02_SafetyEdge_Reopened"))
        wait_until(
            engine,
            lambda s: s.state_code == STATE_IDLE and s.door_closed_limit,
            timeout_s=12.0,
            desc="L2-02 closed back to IDLE",
        )
        record_scenario(
            "L2-02_DoorSafetyEdge_Reopen",
            True,
            "Mid-close safety edge reopened to 450mm then returned cleanly to IDLE",
            time.perf_counter() - t0,
        )

        # ------------------------------------------------------------------
        # L2-03: Overload alarm hold, departure block, and recovery to 4F
        # ------------------------------------------------------------------
        t0 = time.perf_counter()
        engine.set_toggle("overload", True)
        engine.pulse_call("car", 4)
        s = wait_until(
            engine,
            lambda x: x.state_code == STATE_DOOR_HOLD and x.door_opened_limit and x.alarm_buzzer,
            timeout_s=8.0,
            desc="L2-03 overload DOOR_HOLD + AlarmBuzzer",
        )
        assert not s.brake_release and s.current_floor == 2
        time.sleep(0.5)
        assert engine.get_snapshot().state_code == STATE_DOOR_HOLD and engine.get_snapshot().alarm_buzzer
        engine.set_toggle("overload", False)
        wait_until(
            engine,
            lambda x: x.current_floor == 4 and x.state_code == STATE_DOOR_HOLD and x.door_opened_limit,
            timeout_s=18.0,
            desc="L2-03 depart to 4F Open after overload cleared",
        )
        assert not engine.get_snapshot().alarm_buzzer
        report["aabb_checks"].append(verify_sw_alignment(engine, geom, "L2-03_4F_Open_AfterOverload"))
        record_scenario(
            "L2-03_Overload_Alarm_Recovery",
            True,
            "Held open with AlarmBuzzer, blocked departure, then auto-dispatched to 4F",
            time.perf_counter() - t0,
        )

        # ------------------------------------------------------------------
        # L2-04: Mid-ascent Fire Recall safe reversal to 1F open standby
        # ------------------------------------------------------------------
        t0 = time.perf_counter()
        reset_1f(engine, args.scale)
        engine.pulse_call("car", 5)
        wait_until(
            engine,
            lambda x: x.state_code == STATE_RUN_HIGH and x.car_pos_mm >= 4000.0,
            timeout_s=12.0,
            desc="L2-04 ascend past 4000mm",
        )
        engine.set_toggle("fire_recall", True)
        s = wait_until(
            engine,
            lambda x: x.state_code == STATE_FIRE_RECALL and x.current_floor == 1 and x.door_opened_limit,
            timeout_s=20.0,
            desc="L2-04 FireRecall express to 1F Open",
        )
        assert not any(s.car_call_lamp)
        report["aabb_checks"].append(verify_sw_alignment(engine, geom, "L2-04_FireRecall_1F_Open"))
        engine.set_toggle("fire_recall", False)
        wait_until(
            engine,
            lambda x: x.state_code == STATE_IDLE and x.door_closed_limit,
            timeout_s=12.0,
            desc="L2-04 FireRecall exit to IDLE",
        )
        record_scenario(
            "L2-04_FireRecall_Express1F",
            True,
            "Safely reversed mid-ascent, returned to 1F open standby, exited cleanly",
            time.perf_counter() - t0,
        )

        # ------------------------------------------------------------------
        # L2-05: Mid-flight E-Stop latch + Overtravel (+12200) SW clamping + FaultReset
        # ------------------------------------------------------------------
        t0 = time.perf_counter()
        engine.pulse_call("car", 5)
        wait_until(
            engine,
            lambda x: x.state_code == STATE_RUN_HIGH and x.car_pos_mm >= 3500.0,
            timeout_s=12.0,
            desc="L2-05 ascend past 3500mm",
        )
        engine.set_toggle("emergency_stop", True)
        s = wait_until(
            engine,
            lambda x: x.state_code == STATE_FAULT_ESTOP and x.alarm_buzzer and (not x.brake_release),
            timeout_s=3.0,
            desc="L2-05 FAULT_ESTOP latched",
        )
        report["aabb_checks"].append(verify_sw_alignment(engine, geom, "L2-05_MidShaft_EStop"))
        engine.set_toggle("emergency_stop", False)
        time.sleep(0.25)
        assert engine.get_snapshot().state_code == STATE_FAULT_ESTOP, "FAULT_ESTOP must stay latched"
        engine.pulse_button("fault_reset", duration_s=0.22)
        wait_until(
            engine,
            lambda x: x.state_code == STATE_IDLE and (not x.alarm_buzzer),
            timeout_s=4.0,
            desc="L2-05 FaultReset -> IDLE",
        )

        # Overtravel upper limit injection (+12200mm) -> verify PLC trips & SW clamps safely at 12000mm
        engine.inject_overtravel("upper")
        wait_until(
            engine,
            lambda x: x.state_code == STATE_FAULT_ESTOP and x.upper_limit,
            timeout_s=4.0,
            desc="L2-05 UpperLimit FAULT_ESTOP",
        )
        report["aabb_checks"].append(verify_sw_alignment(engine, geom, "L2-05_Overtravel_Clamped12000"))
        if sw_driver is not None:
            assert sw_driver.get_metrics()["clamped"] is True, "SW driver should report clamped=True at +12200mm"
        engine.inject_overtravel("clear")
        wait_until(engine, lambda x: not x.upper_limit, timeout_s=3.0, desc="L2-05 UpperLimit cleared")
        engine.pulse_button("fault_reset", duration_s=0.22)
        wait_until(engine, lambda x: x.state_code == STATE_IDLE, timeout_s=4.0, desc="L2-05 Overtravel reset")
        record_scenario(
            "L2-05_EStop_Overtravel_FaultReset",
            True,
            "Mid-shaft E-Stop tracked <=1mm; +12200mm overtravel tripped PLC & safely clamped SW at 12000mm",
            time.perf_counter() - t0,
        )

        # Capture WITH_ROPES live co-sim FPS stats before switching to NO_ROPES in L2-06
        sw_with_ropes_metrics = sw_driver.get_metrics() if sw_driver is not None else None

        # ------------------------------------------------------------------
        # L2-06: Inspection low-speed jog + NO_ROPES live mode comparison
        # ------------------------------------------------------------------
        t0 = time.perf_counter()
        reset_1f(engine, args.scale)
        if sw_driver is not None:
            engine.set_sw_config(ropes_enabled=False)
            time.sleep(0.35)
        engine.set_toggle("inspection_mode", True)
        wait_until(engine, lambda x: x.state_code == STATE_INSPECTION, timeout_s=3.0, desc="L2-06 INSPECTION")

        # Jog UP for ~1.8s (at scale=2.5x -> ~900mm)
        for _ in range(9):
            engine.set_jog("up", True)
            time.sleep(0.2)
        engine.set_jog("up", False)
        time.sleep(0.25)
        s_up = engine.get_snapshot()
        assert s_up.car_pos_mm >= 400.0 and (not s_up.speed_high)
        report["aabb_checks"].append(
            verify_sw_alignment(engine, geom, "L2-06_Inspection_MidJog_NoRopes", expect_ropes=False)
        )

        # Jog DOWN back toward 1F
        for _ in range(6):
            engine.set_jog("down", True)
            time.sleep(0.2)
        engine.set_jog("down", False)
        time.sleep(0.2)
        assert engine.get_snapshot().car_pos_mm < s_up.car_pos_mm - 200.0

        engine.set_toggle("inspection_mode", False)
        wait_until(engine, lambda x: x.state_code == STATE_IDLE, timeout_s=3.0, desc="L2-06 exit INSPECTION")
        sw_no_ropes_metrics = sw_driver.get_metrics() if sw_driver is not None else None

        # Restore ropes & clean 1F closed pose
        if sw_driver is not None:
            engine.set_sw_config(ropes_enabled=True)
            time.sleep(0.35)
        reset_1f(engine, 1.0)
        report["aabb_checks"].append(verify_sw_alignment(engine, geom, "L2-06_Final_1F_Restored"))
        record_scenario(
            "L2-06_Inspection_Jog_And_RopeToggle",
            True,
            f"Jogged UP to {s_up.car_pos_mm:.1f}mm & back DOWN cleanly; live rope toggle verified",
            time.perf_counter() - t0,
        )

        state_summary = engine.get_state_payload()
        max_aabb_err = max((c.get("max_err_mm", 0.0) for c in report["aabb_checks"]), default=0.0)
        report["summary"] = {
            "total_elapsed_s": round(time.perf_counter() - t_suite0, 2),
            "scenarios_passed": sum(1 for sc in report["scenarios"] if sc["pass"]),
            "scenarios_total": len(report["scenarios"]),
            "max_aabb_err_mm": round(max_aabb_err, 3),
            "plc": state_summary["plc"],
            "sw_with_ropes": sw_with_ropes_metrics,
            "sw_after_no_ropes": sw_no_ropes_metrics,
            "sw_final": state_summary["sw"],
            "all_pass": (
                all(sc["pass"] for sc in report["scenarios"])
                and state_summary["plc"]["interlock_violations"] == 0
                and max_aabb_err <= 1.0
                and (
                    sw_with_ropes_metrics is None
                    or (sw_with_ropes_metrics["mean_rebuild_ms"] <= 500.0 and sw_with_ropes_metrics["connected"])
                )
            ),
        }
    finally:
        engine.stop()

    out_dir = os.path.dirname(os.path.abspath(args.output))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)

    s = report["summary"]
    print("===================================================================")
    print(
        f"L2 SUMMARY: {s['scenarios_passed']}/{s['scenarios_total']} PASS | "
        f"max_aabb_err={s['max_aabb_err_mm']:.2f}mm | "
        f"PLC RTT={s['plc']['rtt_mean_ms']:.2f}ms (P95 {s['plc']['rtt_p95_ms']:.2f}ms) | "
        f"interlocks={s['plc']['interlock_violations']}"
    )
    if s["sw_with_ropes"]:
        wr = s["sw_with_ropes"]
        print(
            f"SW WITH ROPES: frames={wr['rebuilds_count']} mean={wr['mean_rebuild_ms']:.1f}ms "
            f"p95={wr['p95_rebuild_ms']:.1f}ms est_fps={wr['est_fps']:.2f} "
            f"com_retries={wr['com_retry_count']}"
        )
    print(f"Report saved -> {args.output}")
    print("===================================================================")
    return report


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="End-to-end Phase 2 L2 Co-Simulation Acceptance Suite")
    p.add_argument("--host", default="192.168.0.1")
    p.add_argument("--rack", type=int, default=0)
    p.add_argument("--slot", type=int, default=1)
    p.add_argument("--mock-plc", action="store_true")
    p.add_argument("--no-sw", action="store_true")
    p.add_argument("--scale", type=float, default=2.5)
    p.add_argument("--output", default=os.path.join(REPO_ROOT, ".scratch", "l2_cosim_report.json"))
    args = p.parse_args(argv)
    report = run_suite(args)
    return 0 if report["summary"]["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
