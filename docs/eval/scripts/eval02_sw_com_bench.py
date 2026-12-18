"""Eval-02 SolidWorks COM 50-step position & door-motion benchmark.

Measures single-step latency (mean / P95 / max) and effective FPS when driving
1:1 elevator probe mates (Car_Y_Dist, DoorLeft_Dist, DoorRight_Dist) via COM,
comparing EditRebuild3 vs ForceRebuild3(False).

Usage:
  1) Inside solidworks MCP execute_python:
       exec(open(r"docs/eval/scripts/eval02_sw_com_bench.py", encoding="utf-8").read())
  2) Standalone with pywin32 installed (while Elevator_Probe.SLDASM is open):
       python docs/eval/scripts/eval02_sw_com_bench.py
"""

from __future__ import annotations

import statistics
import time
from typing import Any


def _get_mate_dim(asm: Any, mate_name: str) -> Any:
    feat = asm.FeatureByName(mate_name)
    if feat is None:
        raise RuntimeError(f"Mate feature not found: {mate_name}")
    dd = feat.GetFirstDisplayDimension
    if dd is None:
        raise RuntimeError(f"No DisplayDimension on mate: {mate_name}")
    return dd.GetDimension2(0)


def _build_50_step_trajectory() -> list[tuple[float, float]]:
    """Return 50 (car_y_m, door_open_m) waypoints.

    - Steps 0..29  (30 steps): Car lifts from 1F (0.001 m) to 5F (12.000 m), doors closed (0.002 m)
    - Steps 30..39 (10 steps): Doors open from 0.002 m to 0.450 m at 5F
    - Steps 40..49 (10 steps): Doors close from 0.450 m back to 0.002 m at 5F
    """
    traj: list[tuple[float, float]] = []
    # 30 steps: 1F -> 5F
    y_start, y_end = 0.001, 12.000
    for i in range(30):
        y = y_start + (y_end - y_start) * (i / 29.0)
        traj.append((y, 0.002))
    # 10 steps: open doors
    d_closed, d_open = 0.002, 0.450
    for i in range(1, 11):
        d = d_closed + (d_open - d_closed) * (i / 10.0)
        traj.append((y_end, d))
    # 10 steps: close doors
    for i in range(1, 11):
        d = d_open - (d_open - d_closed) * (i / 10.0)
        traj.append((y_end, d))
    assert len(traj) == 50
    return traj


def _read_key_bboxes(asm: Any) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {}
    for cname in ["Car_Probe-1", "DoorLeft_Probe-1", "DoorRight_Probe-1"]:
        comp = asm.GetComponentByName(cname)
        if comp is not None:
            b = comp.GetBox(False, False)
            out[cname] = [round(v * 1000.0, 2) for v in b]
    return out


def _edit_rebuild(asm: Any) -> bool:
    """Invoke EditRebuild3 safely under pywin32 late-binding (property-style zero-arg COM method)."""
    res = asm.EditRebuild3
    return res() if callable(res) else bool(res)


def run_benchmark(sw_app: Any, mode: str) -> dict[str, Any]:
    asm = sw_app.ActiveDoc
    if asm is None:
        raise RuntimeError("No active SolidWorks assembly document.")

    dim_car = _get_mate_dim(asm, "Car_Y_Dist")
    dim_dl = _get_mate_dim(asm, "DoorLeft_Dist")
    dim_dr = _get_mate_dim(asm, "DoorRight_Dist")
    traj = _build_50_step_trajectory()

    # Reset to start before timing
    dim_car.SystemValue = traj[0][0]
    dim_dl.SystemValue = traj[0][1]
    dim_dr.SystemValue = traj[0][1]
    _edit_rebuild(asm)

    step_times_ms: list[float] = []
    checkpoints: dict[str, dict[str, list[float]]] = {}
    t_total_0 = time.perf_counter()

    for idx, (car_y, door_d) in enumerate(traj):
        t0 = time.perf_counter()
        dim_car.SystemValue = car_y
        dim_dl.SystemValue = door_d
        dim_dr.SystemValue = door_d
        if mode == "EditRebuild3":
            _edit_rebuild(asm)
        elif mode == "ForceRebuild3":
            asm.ForceRebuild3(False)
        else:
            raise ValueError(f"Unknown rebuild mode: {mode}")
        dt_ms = (time.perf_counter() - t0) * 1000.0
        step_times_ms.append(dt_ms)

        if idx in (0, 29, 39, 49):
            checkpoints[f"step_{idx}"] = _read_key_bboxes(asm)

    total_s = time.perf_counter() - t_total_0
    sorted_ms = sorted(step_times_ms)
    mean_ms = statistics.mean(step_times_ms)
    median_ms = statistics.median(step_times_ms)
    p95_ms = sorted_ms[int(len(sorted_ms) * 0.95) - 1]
    max_ms = sorted_ms[-1]
    min_ms = sorted_ms[0]
    fps = len(traj) / total_s if total_s > 0 else 0.0

    summary = {
        "mode": mode,
        "steps": len(traj),
        "total_s": round(total_s, 3),
        "mean_ms": round(mean_ms, 2),
        "median_ms": round(median_ms, 2),
        "p95_ms": round(p95_ms, 2),
        "min_ms": round(min_ms, 2),
        "max_ms": round(max_ms, 2),
        "effective_fps": round(fps, 2),
        "checkpoints": checkpoints,
    }
    print(
        f"[BENCH {mode}] steps={summary['steps']} total={summary['total_s']}s "
        f"mean={summary['mean_ms']}ms median={summary['median_ms']}ms "
        f"p95={summary['p95_ms']}ms min={summary['min_ms']}ms max={summary['max_ms']}ms "
        f"FPS={summary['effective_fps']}"
    )
    for k, v in checkpoints.items():
        car_y_range = (v["Car_Probe-1"][1], v["Car_Probe-1"][4])
        dl_x_range = (v["DoorLeft_Probe-1"][0], v["DoorLeft_Probe-1"][3])
        dr_x_range = (v["DoorRight_Probe-1"][0], v["DoorRight_Probe-1"][3])
        print(f"  {k}: Car_Y={car_y_range}mm, DoorL_X={dl_x_range}mm, DoorR_X={dr_x_range}mm")
    return summary


def main(sw_app: Any | None = None) -> None:
    if sw_app is None:
        import win32com.client  # type: ignore

        sw_app = win32com.client.Dispatch("SldWorks.Application")

    # Test zero-distance mate stability first (informational check)
    asm = sw_app.ActiveDoc
    dim_car = _get_mate_dim(asm, "Car_Y_Dist")
    dim_car.SystemValue = 0.0
    _edit_rebuild(asm)
    car_box_zero = _read_key_bboxes(asm)["Car_Probe-1"]
    dim_car.SystemValue = 0.500
    _edit_rebuild(asm)
    car_box_after_zero = _read_key_bboxes(asm)["Car_Probe-1"]
    print(
        f"[ZERO-CHECK] at 0.0mm -> Car_Y=({car_box_zero[1]}, {car_box_zero[4]})mm; "
        f"return to 500mm -> Car_Y=({car_box_after_zero[1]}, {car_box_after_zero[4]})mm"
    )

    run_benchmark(sw_app, "EditRebuild3")
    run_benchmark(sw_app, "ForceRebuild3")


if __name__ == "__main__":
    main(globals().get("sw"))
