"""Full 5-floor elevator SolidWorks assembly verification, dual-mode 50-step COM FPS benchmark,
and native .glb export check.

Reads contract parameters and mate/rope driver names from specs/dimensions.yaml (v1.0.1) and verifies:
  1) Exact world AABBs against specs/dimensions.yaml at 1F Closed, 3F Open, 5F Open
     (including CarRopes, CwtRopes, CarFrame + U-shoes, Counterweight + U-shoes, split doors)
  2) Zero geometric interference across all key poses (InterferenceDetectionManager)
  3) 50-step full-assembly COM update latency & FPS:
       - Mode A: All 21 components WITH live telescoping CarRopes & CwtRopes (EditRebuild3 & ForceRebuild3)
       - Mode B: L2 Fast comparison with CarRopes & CwtRopes suppressed (EditRebuild3)
     evaluated against ADR-0003 gate (<= 500 ms / >= 2 FPS)
  4) Native SolidWorks 2026 .glb export check (for ADR-0003 L2 fallback verification)

Usage:
  .venv\\Scripts\\python.exe cad\\scripts\\verify_and_bench_elevator.py
"""

from __future__ import annotations

import math
import os
import statistics
import sys
import time
from typing import Any

_DEFAULT_REPO_ROOT = os.environ.get("ELEVATOR_REPO_ROOT", os.path.abspath(os.getcwd()))
if "__file__" in globals():
    REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
else:
    REPO_ROOT = _DEFAULT_REPO_ROOT

_SCRIPTS_DIR = os.path.join(REPO_ROOT, "cad", "scripts")
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from build_elevator_assembly import (  # noqa: E402
    ASM_DIR,
    SPEC_PATH,
    com_get,
    compute_rope_lengths_mm,
    derive_geometry,
    expected_world_bboxes,
    get_feature_first_dim,
    get_rope_length_dim,
    load_dimensions,
)


def edit_rebuild(doc: Any) -> bool:
    return bool(com_get(doc, "EditRebuild3"))


def get_dim(asm: Any, mate_name: str) -> Any:
    feat = asm.FeatureByName(mate_name)
    if feat is None:
        raise RuntimeError(f"Mate not found: {mate_name}")
    return get_feature_first_dim(feat)


def find_component_by_prefix(asm: Any, prefix: str) -> Any:
    for comp in asm.GetComponents(True) or []:
        if comp.Name2.startswith(prefix):
            return comp
    raise RuntimeError(f"Component with prefix {prefix!r} not found in assembly")


def set_pose(
    dims: dict[str, Any],
    rope_dims: dict[str, Any] | None,
    geom: dict[str, Any],
    car_y_mm: float,
    car_door_mm: float,
    active_hall_floor: int | None = None,
    hall_door_mm: float | None = None,
) -> None:
    drv = geom["drivers"]
    closed_mm = geom["doors"]["closed_gap"]
    h_mm = closed_mm if hall_door_mm is None else hall_door_mm
    cwt_y_mm = geom["travel_mm"] - car_y_mm
    sheave_rad = (car_y_mm / geom["traction"]["sheave_r"]) % (2.0 * math.pi)

    dims[drv["car_vertical_mate"]].SystemValue = car_y_mm / 1000.0
    dims[drv["counterweight_vertical_mate"]].SystemValue = cwt_y_mm / 1000.0
    dims[drv["car_door_left_mate"]].SystemValue = car_door_mm / 1000.0
    dims[drv["car_door_right_mate"]].SystemValue = car_door_mm / 1000.0
    dims[drv["traction_sheave_angle_mate"]].SystemValue = sheave_rad

    for f in geom["doors"]["hall_floors"]:
        val = (h_mm if active_hall_floor == f else closed_mm) / 1000.0
        dims[drv["hall_door_left_pattern"].format(n=f)].SystemValue = val
        dims[drv["hall_door_right_pattern"].format(n=f)].SystemValue = val

    if rope_dims is not None:
        car_rope_mm, cwt_rope_mm = compute_rope_lengths_mm(geom, car_y_mm)
        rope_dims["car"].SystemValue = car_rope_mm / 1000.0
        rope_dims["cwt"].SystemValue = cwt_rope_mm / 1000.0


def verify_pose_bboxes(
    asm: Any,
    geom: dict[str, Any],
    label: str,
    car_y_mm: float,
    car_door_mm: float,
    active_hall_floor: int | None,
    hall_door_mm: float,
    tol_mm: float = 0.6,
) -> bool:
    """Verify actual SolidWorks world AABBs of key components against specs/dimensions.yaml."""
    exp = expected_world_bboxes(geom, car_y_mm, car_door_mm, active_hall_floor, hall_door_mm)
    comps = asm.GetComponents(True) or []
    all_ok = True
    checked = 0

    for comp in comps:
        name = comp.Name2
        box = [v * 1000.0 for v in comp.GetBox(False, False)]
        key: str | None = None
        if name.startswith("ShaftFrame"):
            key = "ShaftFrame"
        elif name.startswith("TractionSheave"):
            key = "TractionSheave"
        elif name.startswith("CarFrame"):
            key = "CarFrame"
        elif name.startswith("Counterweight"):
            key = "Counterweight"
        elif name.startswith("CarDoorLeft"):
            key = "CarDoorLeft"
        elif name.startswith("CarDoorRight"):
            key = "CarDoorRight"
        elif name.startswith("CarRopes"):
            key = "CarRopes"
        elif name.startswith("CwtRopes"):
            key = "CwtRopes"
        elif name.startswith("HallDoorLeft") or name.startswith("HallDoorRight"):
            side = "Left" if name.startswith("HallDoorLeft") else "Right"
            nearest_f = min(
                geom["doors"]["hall_floors"],
                key=lambda fl: abs(box[1] - geom["floor_elevations_mm"][fl]),
            )
            if active_hall_floor is None and nearest_f == 1:
                key = f"HallDoor{side}_F{nearest_f}"
            elif active_hall_floor == nearest_f:
                key = f"HallDoor{side}_F{nearest_f}"

        if key is None:
            continue
        checked += 1
        if key == "TractionSheave":
            # SolidWorks rotates a component's local AABB, so XY half-extent grows to R*(|cos θ| + |sin θ|)
            t = geom["traction"]
            theta = (car_y_mm / t["sheave_r"]) % (2.0 * math.pi)
            cx = (box[0] + box[3]) / 2.0
            cy = (box[1] + box[4]) / 2.0
            hx = (box[3] - box[0]) / 2.0
            hy = (box[4] - box[1]) / 2.0
            exp_h = t["sheave_r"] * (abs(math.cos(theta)) + abs(math.sin(theta)))
            max_err = max(
                abs(cx - t["sheave_axle_x"]),
                abs(cy - t["sheave_axle_y"]),
                abs(box[2] - t["sheave_z"][0]),
                abs(box[5] - t["sheave_z"][1]),
                abs(hx - exp_h),
                abs(hy - exp_h),
            )
        else:
            max_err = max(abs(box[i] - exp[key][i]) for i in range(6))
        if max_err > tol_mm:
            all_ok = False
            print(
                f"  [BBOX FAIL {label}] {key} ({name}): max_err={max_err:.2f}mm "
                f"actual={[round(v, 1) for v in box]} exp={[round(v, 1) for v in exp[key]]}"
            )
    print(f"[BBOX {label}] {'PASS' if all_ok else 'FAIL'} (checked={checked}, tol={tol_mm}mm)")
    return all_ok


def check_interference(asm: Any, label: str) -> int:
    t0 = time.perf_counter()
    idm = asm.InterferenceDetectionManager
    idm.TreatCoincidenceAsInterference = False
    idm.TreatSubAssembliesAsComponents = False
    idm.IncludeMultibodyPartInterferences = False
    idm.MakeInterferingPartsTransparent = False
    idm.CreateFastenersFolder = False
    idm.IgnoreHiddenBodies = True
    idm.ShowIgnoredInterferences = False
    idm.UseTransform = True
    cnt = com_get(idm, "GetInterferenceCount")
    interfs = com_get(idm, "GetInterferences")
    details = []
    if interfs:
        for itf in interfs:
            vol_mm3 = round(com_get(itf, "Volume") * 1e9, 2)
            comps = com_get(itf, "Components")
            cnames = [c.Name2 for c in comps] if comps else []
            details.append((cnames, vol_mm3))
    idm.Done()
    dt = (time.perf_counter() - t0) * 1000.0
    print(f"[INTERF {label}] count={cnt}, details={details}, time={dt:.1f}ms")
    return int(cnt)


def run_benchmark(
    asm: Any,
    dims: dict[str, Any],
    rope_dims: dict[str, Any] | None,
    geom: dict[str, Any],
    traj: list[tuple[float, float, int | None, float]],
    mode_label: str,
    use_force_rebuild: bool = False,
) -> dict[str, Any]:
    set_pose(dims, rope_dims, geom, *traj[0])
    edit_rebuild(asm)
    times_ms: list[float] = []
    t_tot0 = time.perf_counter()
    for step in traj:
        t0 = time.perf_counter()
        set_pose(dims, rope_dims, geom, *step)
        if use_force_rebuild:
            asm.ForceRebuild3(False)
        else:
            edit_rebuild(asm)
        times_ms.append((time.perf_counter() - t0) * 1000.0)
    tot_s = time.perf_counter() - t_tot0
    s_ms = sorted(times_ms)
    mean_ms = statistics.mean(times_ms)
    med_ms = statistics.median(times_ms)
    p95_ms = s_ms[int(len(s_ms) * 0.95) - 1]
    fps = len(traj) / tot_s
    gate = "PASS (<=500ms)" if mean_ms <= 500.0 else "EXCEEDS 500ms -> TRIGGER GLB VIEWER"
    print(
        f"[BENCH {mode_label}] total={tot_s:.3f}s mean={mean_ms:.2f}ms "
        f"median={med_ms:.2f}ms p95={p95_ms:.2f}ms max={s_ms[-1]:.2f}ms "
        f"FPS={fps:.2f} -> {gate}"
    )
    return {
        "mode": mode_label,
        "total_s": tot_s,
        "mean_ms": mean_ms,
        "median_ms": med_ms,
        "p95_ms": p95_ms,
        "max_ms": s_ms[-1],
        "fps": fps,
        "pass": mean_ms <= 500.0,
    }


def verify_glb_export(asm: Any) -> tuple[int, float, int]:
    """Verify native SolidWorks 2026 .glb export (ADR-0003 L2 fallback check)."""
    out_dir = os.path.join(REPO_ROOT, ".scratch", "cad_demo")
    os.makedirs(out_dir, exist_ok=True)
    glb_path = os.path.join(out_dir, "FiveFloorElevator.glb")
    if os.path.exists(glb_path):
        os.remove(glb_path)
    t0 = time.perf_counter()
    err = asm.SaveAs3(glb_path, 0, 2)  # 2 = SaveAsCopy
    dt_ms = (time.perf_counter() - t0) * 1000.0
    size_bytes = os.path.getsize(glb_path) if os.path.exists(glb_path) else 0
    print(f"[GLB EXPORT] err={err}, size={size_bytes / 1024.0:.1f} KB, time={dt_ms:.1f}ms, path={glb_path}")
    return int(err), dt_ms, size_bytes


def run_all(sw_app: Any, spec_path: str = SPEC_PATH) -> bool:
    asm = sw_app.ActiveDoc
    if asm is None:
        asm_path = os.path.join(ASM_DIR, "FiveFloorElevator.SLDASM")
        if not os.path.exists(asm_path):
            raise RuntimeError(f"No active assembly document and {asm_path} does not exist.")
        asm = sw_app.OpenDoc(asm_path, 2)

    spec = load_dimensions(spec_path)
    geom = derive_geometry(spec)
    drv = geom["drivers"]
    closed_mm = geom["doors"]["closed_gap"]
    max_open_mm = geom["doors"]["max_stroke"]
    travel_mm = geom["travel_mm"]
    elevs = geom["floor_elevations_mm"]

    mate_names = [
        drv["car_vertical_mate"],
        drv["counterweight_vertical_mate"],
        drv["car_door_left_mate"],
        drv["car_door_right_mate"],
        drv["traction_sheave_angle_mate"],
    ]
    for f in geom["doors"]["hall_floors"]:
        mate_names.append(drv["hall_door_left_pattern"].format(n=f))
        mate_names.append(drv["hall_door_right_pattern"].format(n=f))
    dims = {mn: get_dim(asm, mn) for mn in mate_names}

    c_car_ropes = find_component_by_prefix(asm, "CarRopes")
    c_cwt_ropes = find_component_by_prefix(asm, "CwtRopes")
    c_car_ropes.SetSuppression2(2)  # 2 = swComponentFullyResolved
    c_cwt_ropes.SetSuppression2(2)
    edit_rebuild(asm)

    rope_dims = {
        "car": get_rope_length_dim(c_car_ropes, drv.get("car_ropes_length_feature", "CarRope_Extrude")),
        "cwt": get_rope_length_dim(c_cwt_ropes, drv.get("cwt_ropes_length_feature", "CwtRope_Extrude")),
    }

    # 1. World AABB + Zero-Interference verification at 3 key operational poses
    print("=== 1. Key Pose Coordinate & Zero-Interference Verification (21 components) ===")
    all_bbox_ok = True
    total_interfs = 0
    for label, y_mm, cd_mm, hf, hd_mm in [
        (f"1F_Closed (Y={elevs[1]:.0f}, D={closed_mm:.0f}mm)", elevs[1], closed_mm, None, closed_mm),
        (f"3F_Open (Y={elevs[3]:.0f}, D={max_open_mm:.0f}mm)", elevs[3], max_open_mm, 3, max_open_mm),
        (f"5F_Open (Y={elevs[5]:.0f}, D={max_open_mm:.0f}mm)", elevs[5], max_open_mm, 5, max_open_mm),
    ]:
        set_pose(dims, rope_dims, geom, y_mm, cd_mm, hf, hd_mm)
        edit_rebuild(asm)
        ok = verify_pose_bboxes(asm, geom, label, y_mm, cd_mm, hf, hd_mm)
        all_bbox_ok = all_bbox_ok and ok
        total_interfs += check_interference(asm, label)

    # 2. 50-step full-assembly COM FPS benchmark (WITH live dynamic ropes vs suppressed ropes)
    print("=== 2. 50-Step Full-Assembly COM FPS Benchmark ===")
    traj: list[tuple[float, float, int | None, float]] = []
    for i in range(30):
        y = 1.0 + (travel_mm - 1.0) * (i / 29.0)
        traj.append((y, closed_mm, None, closed_mm))
    for i in range(1, 11):
        d_val = closed_mm + (max_open_mm - closed_mm) * (i / 10.0)
        traj.append((travel_mm, d_val, 5, d_val))
    for i in range(1, 11):
        d_val = max_open_mm - (max_open_mm - closed_mm) * (i / 10.0)
        traj.append((travel_mm, d_val, 5, d_val))

    res_ropes_edit = run_benchmark(asm, dims, rope_dims, geom, traj, "21comp_WITH_ROPES_EditRebuild3", use_force_rebuild=False)
    run_benchmark(asm, dims, rope_dims, geom, traj, "21comp_WITH_ROPES_ForceRebuild3", use_force_rebuild=True)

    # Suppress dynamic ropes to benchmark L2 fast-mode headroom
    c_car_ropes.SetSuppression2(0)  # 0 = swComponentSuppressed
    c_cwt_ropes.SetSuppression2(0)
    edit_rebuild(asm)
    res_noropes_edit = run_benchmark(asm, dims, None, geom, traj, "19comp_NO_ROPES_EditRebuild3", use_force_rebuild=False)

    # Restore ropes & clean 1F closed pose
    c_car_ropes.SetSuppression2(2)
    c_cwt_ropes.SetSuppression2(2)
    rope_dims = {
        "car": get_rope_length_dim(c_car_ropes, drv.get("car_ropes_length_feature", "CarRope_Extrude")),
        "cwt": get_rope_length_dim(c_cwt_ropes, drv.get("cwt_ropes_length_feature", "CwtRope_Extrude")),
    }
    set_pose(dims, rope_dims, geom, elevs[1], closed_mm, None, closed_mm)
    edit_rebuild(asm)

    # 3. Native .glb export check
    print("=== 3. Native .glb Export Fallback Check ===")
    glb_err, _, glb_size = verify_glb_export(asm)

    overall_ok = all_bbox_ok and (total_interfs == 0) and (res_ropes_edit["pass"] or res_noropes_edit["pass"]) and (glb_err == 0 and glb_size > 0)
    print(f"=== SUMMARY: bbox_ok={all_bbox_ok}, total_interfs={total_interfs}, ropes_fps={res_ropes_edit['fps']:.2f}, noropes_fps={res_noropes_edit['fps']:.2f}, glb_ok={glb_err == 0 and glb_size > 0} -> {'ALL PASS' if overall_ok else 'NEEDS ATTENTION'} ===")
    return overall_ok


if __name__ == "__main__":
    sw_obj = globals().get("sw")
    if sw_obj is None:
        import win32com.client  # type: ignore

        sw_obj = win32com.client.Dispatch("SldWorks.Application")
        sw_obj.Visible = True
    ok = run_all(sw_obj)
    sys.exit(0 if ok else 1)
