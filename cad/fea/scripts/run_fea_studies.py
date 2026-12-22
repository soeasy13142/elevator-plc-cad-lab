"""Automated SolidWorks 2026 Simulation FEA solver, mesh-convergence verifier & optimization loop.

Reads all load cases, materials, mesh sizes, and acceptance gates from
specs/structural-and-print.yaml (v1.2.0), solves all 5 load cases across the 3 core
elevator structural components:
  - FEA_TractionBedframe.SLDPRT : LC-1A (Full Load), LC-1B (125% Overload)
  - FEA_CarSling.SLDPRT         : LC-2A (125% Overload Suspended), LC-2B (2.5g Braking Impact)
  - FEA_SafetyGearBody.SLDPRT   : LC-3A (Single-Side 2.5g Clamping & Braking Impact)

For each load case, executes BOTH coarse and fine (h/2) parabolic tetrahedral meshes,
asserts static reaction-force equilibrium, checks Von Mises stress mesh convergence
(<= 5.0%), FOS gates (>= 3.0 static/overload, >= 1.5 impact), and deflection gates
(<= L/1000). Any component failing gates on its "baseline" geometry is automatically
rebuilt as "reinforced" via build_fea_parts.py and re-solved to record a full
before/after structural optimization comparison.

Exports publication-grade Von Mises Stress & URES Displacement contour PNG renders
under cad/fea/renders/ and writes full JSON telemetry to .scratch/fea_probe/ or
a user-specified path.

Usage:
  .venv\\Scripts\\python.exe cad\\fea\\scripts\\run_fea_studies.py
  .venv\\Scripts\\python.exe cad\\fea\\scripts\\run_fea_studies.py --part safety_gear_body --no-optimize
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from typing import Any

import pythoncom
import win32com.client

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import build_fea_parts as builder  # noqa: E402

REPO_ROOT = builder.REPO_ROOT
FEA_PARTS_DIR = builder.FEA_PARTS_DIR
FEA_RENDERS_DIR = os.path.join(REPO_ROOT, "cad", "fea", "renders")
COSWORKS_DLL = r"C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\Simulation\cosworks.dll"


# ---------------------------------------------------------------------------
# SOLIDWORKS Simulation (cosworks) late-binding COM wrappers
# ---------------------------------------------------------------------------
def _wrap(res: Any) -> Any:
    if res is not None and type(res).__name__ == "PyIDispatch":
        return win32com.client.Dispatch(res)
    return res


def cw_get(obj: Any, name: str) -> Any:
    dispid = obj._oleobj_.GetIDsOfNames(name)
    return _wrap(obj._oleobj_.Invoke(dispid, 0, pythoncom.DISPATCH_PROPERTYGET, True))


def cw_set(obj: Any, name: str, val: Any) -> Any:
    dispid = obj._oleobj_.GetIDsOfNames(name)
    return obj._oleobj_.Invoke(dispid, 0, pythoncom.DISPATCH_PROPERTYPUT, True, val)


def cw_call(obj: Any, name: str, *args: Any) -> Any:
    dispid = obj._oleobj_.GetIDsOfNames(name)
    return _wrap(obj._oleobj_.Invoke(dispid, 0, pythoncom.DISPATCH_METHOD, True, *args))


def get_cosmosworks(sw: Any) -> Any:
    """Safely acquire ICosmosWorks without triggering double-LoadAddIn unload pitfall."""
    addin = sw.GetAddInObject("SldWorks.Simulation")
    if addin is None:
        rc = sw.LoadAddIn(COSWORKS_DLL)
        if rc not in (0, 2):
            raise RuntimeError(f"Failed to load SOLIDWORKS Simulation add-in: rc={rc}")
        addin = sw.GetAddInObject("SldWorks.Simulation")
    if addin is None:
        raise RuntimeError("Could not obtain SldWorks.Simulation add-in object")
    return cw_get(addin, "CosmosWorks")


def get_plane_features(model: Any) -> tuple[Any, Any, Any]:
    planes: list[Any] = []
    feat = model.FirstFeature
    while feat is not None:
        if builder.com_get(feat, "GetTypeName2") == "RefPlane":
            planes.append(feat)
        feat = feat.GetNextFeature
    if len(planes) < 3:
        raise RuntimeError("Expected 3 default reference planes")
    return planes[0], planes[1], planes[2]


def get_all_faces_mm(model: Any) -> list[tuple[Any, tuple[float, float, float, float, float, float]]]:
    bodies = model.GetBodies2(0, True)
    if not bodies or len(bodies) != 1:
        raise RuntimeError(f"FEA part must have exactly 1 solid body, found {len(bodies) if bodies else 0}")
    raw_faces = builder.com_get(bodies[0], "GetFaces")
    out = []
    for f in raw_faces:
        fw = _wrap(f)
        bb = builder.com_get(fw, "GetBox")
        box_mm = tuple(round(v * 1000.0, 3) for v in bb)
        out.append((fw, box_mm))
    return out


def find_planar_faces(
    faces_mm: list[tuple[Any, tuple[float, float, float, float, float, float]]],
    axis: str,
    coord_mm: float,
    tol_mm: float = 0.6,
    x_center_range: tuple[float, float] | None = None,
    y_center_range: tuple[float, float] | None = None,
    z_center_range: tuple[float, float] | None = None,
) -> list[Any]:
    """Select planar faces lying at a fixed coordinate on axis ('x', 'y', or 'z')."""
    idx = {"x": 0, "y": 1, "z": 2}[axis.lower()]
    matched = []
    for f, b in faces_mm:
        if abs(b[idx] - coord_mm) <= tol_mm and abs(b[idx + 3] - coord_mm) <= tol_mm:
            cx = 0.5 * (b[0] + b[3])
            cy = 0.5 * (b[1] + b[4])
            cz = 0.5 * (b[2] + b[5])
            if x_center_range and not (x_center_range[0] <= cx <= x_center_range[1]):
                continue
            if y_center_range and not (y_center_range[0] <= cy <= y_center_range[1]):
                continue
            if z_center_range and not (z_center_range[0] <= cz <= z_center_range[1]):
                continue
            matched.append(f)
    return matched


def _var_faces(faces: list[Any]) -> Any:
    return win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_VARIANT, faces)


def _null_disp() -> Any:
    return win32com.client.VARIANT(pythoncom.VT_DISPATCH, None)


def _null_var() -> Any:
    return win32com.client.VARIANT(pythoncom.VT_VARIANT, None)


def add_fixed_restraint(lrm: Any, faces: list[Any]) -> None:
    if not faces:
        raise RuntimeError("Cannot add fixed restraint: empty face list")
    err = win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
    r = cw_call(lrm, "AddRestraint", 0, _var_faces(faces), _null_disp(), err)
    if r is None or err.value != 0:
        raise RuntimeError(f"AddRestraint failed: err={err.value}")


def add_normal_force(lrm: Any, face: Any, value_n: float) -> None:
    """Apply force normal to face (+value pushes into face). Uses single face for unambiguous total load."""
    err = win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
    fobj = cw_call(lrm, "AddForce", 1, _var_faces([face]), _null_disp(), err)
    if fobj is None or err.value != 0:
        raise RuntimeError(f"AddForce(Normal) failed: err={err.value}")
    cw_call(fobj, "ForceBeginEdit")
    cw_set(fobj, "Unit", 0)  # SI (N)
    cw_set(fobj, "NormalForceOrTorqueValue", float(value_n))
    rc = cw_call(fobj, "ForceEndEdit")
    if rc != 0:
        raise RuntimeError(f"ForceEndEdit(Normal) failed: rc={rc}")


def add_plane_normal_force(lrm: Any, face: Any, plane_feat: Any, value_n: float) -> None:
    """Apply directional force along plane normal (Dir3 of Top=+Y, Right=+X, Front=+Z)."""
    err = win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
    fobj = cw_call(lrm, "AddForce", 0, _var_faces([face]), plane_feat, err)
    if fobj is None or err.value != 0:
        raise RuntimeError(f"AddForce(Directional) failed: err={err.value}")
    cw_call(fobj, "ForceBeginEdit")
    cw_set(fobj, "Unit", 0)  # SI (N)
    cw_call(fobj, "SetForceComponentValues", 0, 0, 1, 0.0, 0.0, float(value_n))
    rc = cw_call(fobj, "ForceEndEdit")
    if rc != 0:
        raise RuntimeError(f"ForceEndEdit(Directional) failed: rc={rc}")


def solve_single_mesh(
    model: Any,
    smgr: Any,
    study_name: str,
    setup_bc_fn: Any,
    elem_size_mm: float,
    render_prefix: str | None = None,
    view_mode: str = "iso",
) -> dict[str, Any]:
    """Create study, apply BCs, mesh at elem_size_mm, solve, read metrics & optionally export PNGs."""
    # Delete same-name study if present
    scount = cw_get(smgr, "StudyCount")
    for idx in range(scount - 1, -1, -1):
        st = cw_call(smgr, "GetStudy", idx)
        if st is not None and cw_get(st, "Name") == study_name:
            cw_call(smgr, "DeleteStudy", study_name)

    err_c = win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
    study = cw_call(smgr, "CreateNewStudy3", study_name, 0, 0, err_c)
    if study is None or err_c.value != 0:
        raise RuntimeError(f"CreateNewStudy3({study_name}) failed: err={err_c.value}")

    # Explicitly activate the newly created study so Results & ActivatePlot never read a previous study!
    new_count = cw_get(smgr, "StudyCount")
    for idx in range(new_count):
        st_i = cw_call(smgr, "GetStudy", idx)
        if st_i is not None and cw_get(st_i, "Name") == study_name:
            cw_set(smgr, "ActiveStudy", idx)
            study = st_i
            break

    lrm = cw_get(study, "LoadsAndRestraintsManager")
    bc_ret = setup_bc_fn(lrm)
    if isinstance(bc_ret, tuple) and len(bc_ret) == 2 and isinstance(bc_ret[1], list):
        expected_force_n, fixed_faces_for_rxn = bc_ret
    else:
        expected_force_n, fixed_faces_for_rxn = bc_ret, []

    t0 = time.perf_counter()
    tol_mm = round(elem_size_mm / 20.0, 3)
    mesh_rc = cw_call(study, "CreateMesh", 0, float(elem_size_mm), float(tol_mm))
    mesh = cw_get(study, "Mesh")
    mesh_failed = bool(cw_get(mesh, "IsMeshFailed"))
    nodes = int(cw_get(mesh, "NodeCount"))
    elems = int(cw_get(mesh, "ElementCount"))
    t_mesh = time.perf_counter() - t0
    if mesh_rc != 0 or mesh_failed or elems <= 0:
        raise RuntimeError(f"Meshing failed on {study_name}: rc={mesh_rc}, failed={mesh_failed}, elems={elems}")

    t1 = time.perf_counter()
    run_rc = cw_call(study, "RunAnalysis")
    t_solve = time.perf_counter() - t1
    if run_rc != 0:
        raise RuntimeError(f"RunAnalysis failed on {study_name}: rc={run_rc}")

    res = cw_get(study, "Results")
    nd = _null_disp()
    nv = _null_var()
    e1 = win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
    stress_mm = cw_call(res, "GetMinMaxStress", 9, 0, 1, nd, 3, e1)  # (min_node, min_val, max_node, max_val) MPa
    e2 = win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
    disp_mm = cw_call(res, "GetMinMaxDisplacement", 3, 1, nd, 0, e2)  # (min_node, min_val, max_node, max_val) mm
    e3 = win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
    fos_mm = cw_call(res, "GetMinMaxFactorOfSafety", True, nv, 0, 0, e3)

    # Fast reaction-force query via GetReactionForcesAndMomentsWithSelections called ONE face at a time.
    # Passing >= 2 faces in a single WithSelections call triggers a cosworks.dll RPC crash in SW 2026,
    # whereas calling per-face ([f]) is crash-proof, ~0.01 s fast, and exact to <0.01%!
    rx = ry = rz = 0.0
    got_fast_rxn = False
    if fixed_faces_for_rxn:
        try:
            sum_rx = sum_ry = sum_rz = 0.0
            ok_all = True
            for face_i in fixed_faces_for_rxn:
                e4 = win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
                sel_and_all = win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_VARIANT, None)
                each_sel = win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_VARIANT, None)
                ret = cw_call(
                    res, "GetReactionForcesAndMomentsWithSelections",
                    1, nd, 0, _var_faces([face_i]), sel_and_all, each_sel, e4,
                )
                arr = sel_and_all.value if sel_and_all.value is not None else ret
                if e4.value == 0 and arr is not None and len(arr) >= 3:
                    sum_rx += float(arr[0])
                    sum_ry += float(arr[1])
                    sum_rz += float(arr[2])
                else:
                    ok_all = False
                    break
            if ok_all:
                rx, ry, rz = sum_rx, sum_ry, sum_rz
                got_fast_rxn = True
        except Exception as exc:
            print(f"    [INFO] Per-face WithSelections exc={exc}, fallback...")
            got_fast_rxn = False
    if not got_fast_rxn:
        e4 = win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
        rxn = cw_call(res, "GetReactionForcesAndMoments", 1, nd, 0, e4)
        rx = sum(rxn[i + 1] for i in range(0, len(rxn), 9)) if rxn else 0.0
        ry = sum(rxn[i + 2] for i in range(0, len(rxn), 9)) if rxn else 0.0
        rz = sum(rxn[i + 3] for i in range(0, len(rxn), 9)) if rxn else 0.0
    exp_fx, exp_fy, exp_fz = expected_force_n
    # Reaction must equal -Applied
    eq_err_n = math.sqrt((rx + exp_fx) ** 2 + (ry + exp_fy) ** 2 + (rz + exp_fz) ** 2)
    applied_mag = max(1.0, math.sqrt(exp_fx ** 2 + exp_fy ** 2 + exp_fz ** 2))
    eq_err_pct = round(eq_err_n / applied_mag * 100.0, 4)

    rendered_files: dict[str, str] = {}
    if render_prefix:
        os.makedirs(FEA_RENDERS_DIR, exist_ok=True)
        for plot_name, suffix in [("Stress1", "stress"), ("Displacement1", "disp")]:
            try:
                cw_call(res, "ActivatePlot", plot_name)
                if view_mode == "front_iso":
                    model.ShowNamedView2("*Trimetric", 8)
                else:
                    model.ShowNamedView2("*Isometric", 7)
                model.ViewZoomtofit2()
                try:
                    model.ViewZoomBy(0.84)
                except Exception:
                    pass
                out_png = os.path.join(FEA_RENDERS_DIR, f"{render_prefix}_{suffix}.png")
                save_err = model.SaveAs3(out_png, 0, 1)
                if save_err == 0 and os.path.exists(out_png):
                    rendered_files[suffix] = os.path.relpath(out_png, REPO_ROOT).replace("\\", "/")
            except Exception as exc:
                print(f"  [WARN] Plot export {plot_name} failed: {exc}")

    return {
        "study_name": study_name,
        "element_size_mm": elem_size_mm,
        "nodes": nodes,
        "elements": elems,
        "mesh_time_s": round(t_mesh, 2),
        "solve_time_s": round(t_solve, 2),
        "min_stress_mpa": round(float(stress_mm[1]), 3),
        "max_stress_mpa": round(float(stress_mm[3]), 3),
        "max_stress_node": int(stress_mm[2]),
        "max_disp_mm": round(float(disp_mm[3]), 4),
        "max_disp_node": int(disp_mm[2]),
        "min_fos": round(float(fos_mm[0]), 3),
        "reaction_force_N": [round(rx, 2), round(ry, 2), round(rz, 2)],
        "expected_applied_N": [round(exp_fx, 2), round(exp_fy, 2), round(exp_fz, 2)],
        "equilibrium_error_pct": eq_err_pct,
        "renders": rendered_files,
    }


# ---------------------------------------------------------------------------
# Component-specific boundary-condition builders (derived from specs v1.2.0)
# ---------------------------------------------------------------------------
def build_bedframe_load_cases(
    model: Any, meta: dict[str, Any], fea: dict[str, Any]
) -> list[dict[str, Any]]:
    front_feat, top_feat, right_feat = get_plane_features(model)
    faces_mm = get_all_faces_mm(model)
    dp = meta["design_params"]
    foot_y = float(dp["foot_bottom_y_mm"])
    pad_y = float(dp["pad_top_y_mm"])
    forces = fea["elevator_mass_and_loads"]["derived_forces_N"]
    comp_cfg = fea["fea"]["components"]["traction_bedframe"]

    fixed_faces = find_planar_faces(faces_mm, "y", foot_y)
    if len(fixed_faces) != 3:
        raise RuntimeError(f"Expected 3 bedframe support foot faces at Y={foot_y}, got {len(fixed_faces)}")

    motor_pad = find_planar_faces(faces_mm, "y", pad_y, x_center_range=(-100, 350), z_center_range=(-550, -150))
    front_sheave_pad = find_planar_faces(faces_mm, "y", pad_y, x_center_range=(-100, 350), z_center_range=(20, 180))
    defl_rear_pad = find_planar_faces(faces_mm, "y", pad_y, x_center_range=(500, 800), z_center_range=(-300, -100))
    defl_front_pad = find_planar_faces(faces_mm, "y", pad_y, x_center_range=(500, 800), z_center_range=(20, 180))
    for lbl, fl in [
        ("motor_pad", motor_pad), ("front_sheave_pad", front_sheave_pad),
        ("defl_rear_pad", defl_rear_pad), ("defl_front_pad", defl_front_pad),
    ]:
        if len(fl) != 1:
            raise RuntimeError(f"Expected 1 {lbl} face at Y={pad_y}, got {len(fl)}")

    horiz_n = float(forces["rope_wrap_horizontal_N"])  # 9538.2 N internal opposing wrap force

    def _make_bc(trac_down: float, defl_down: float):
        def _apply(lrm: Any) -> tuple[float, float, float]:
            add_fixed_restraint(lrm, fixed_faces)
            # Traction machine downward vertical load (75% motor pedestal, 25% front bearing pedestal)
            add_plane_normal_force(lrm, motor_pad[0], top_feat, -0.75 * trac_down)
            add_plane_normal_force(lrm, front_sheave_pad[0], top_feat, -0.25 * trac_down)
            # Deflector downward vertical load (50% rear, 50% front)
            add_plane_normal_force(lrm, defl_rear_pad[0], top_feat, -0.50 * defl_down)
            add_plane_normal_force(lrm, defl_front_pad[0], top_feat, -0.50 * defl_down)
            # Opposing horizontal rope wrap tension (+X on traction, -X on deflector; self-equilibrating)
            add_plane_normal_force(lrm, motor_pad[0], right_feat, +0.75 * horiz_n)
            add_plane_normal_force(lrm, front_sheave_pad[0], right_feat, +0.25 * horiz_n)
            add_plane_normal_force(lrm, defl_rear_pad[0], right_feat, -0.50 * horiz_n)
            add_plane_normal_force(lrm, defl_front_pad[0], right_feat, -0.50 * horiz_n)
            return ((0.0, -(trac_down + defl_down), 0.0), fixed_faces)
        return _apply

    return [
        {
            "lc_id": "LC-1A",
            "cfg": comp_cfg["load_cases"]["LC-1A"],
            "setup_bc": _make_bc(
                float(forces["bedframe_lc1a_traction_down_N"]),
                float(forces["bedframe_lc1a_deflector_down_N"]),
            ),
            "view_mode": "iso",
        },
        {
            "lc_id": "LC-1B",
            "cfg": comp_cfg["load_cases"]["LC-1B"],
            "setup_bc": _make_bc(
                float(forces["bedframe_lc1b_traction_down_N"]),
                float(forces["bedframe_lc1b_deflector_down_N"]),
            ),
            "view_mode": "iso",
        },
    ]


def build_car_sling_load_cases(
    model: Any, meta: dict[str, Any], fea: dict[str, Any]
) -> list[dict[str, Any]]:
    _, top_feat, _ = get_plane_features(model)
    faces_mm = get_all_faces_mm(model)
    dp = meta["design_params"]
    forces = fea["elevator_mass_and_loads"]["derived_forces_N"]
    comp_cfg = fea["fea"]["components"]["car_sling"]

    hitch_faces = find_planar_faces(faces_mm, "y", float(dp["hitch_top_y_mm"]))
    floor_faces = find_planar_faces(faces_mm, "y", float(dp["floor_pad_top_y_mm"]))
    sg_faces = find_planar_faces(faces_mm, "y", float(dp["sg_seat_bot_y_mm"]))
    if len(hitch_faces) != 1 or len(floor_faces) != 1 or len(sg_faces) != 2:
        raise RuntimeError(
            f"CarSling face count mismatch: hitch={len(hitch_faces)}, floor={len(floor_faces)}, sg={len(sg_faces)}"
        )

    f_lc2a = float(forces["car_sling_lc2a_overload_N"])
    f_lc2b = float(forces["car_sling_lc2b_impact_2_5g_N"])

    def _bc_lc2a(lrm: Any) -> tuple[tuple[float, float, float], list[Any]]:
        add_fixed_restraint(lrm, hitch_faces)
        add_plane_normal_force(lrm, floor_faces[0], top_feat, -f_lc2a)
        return ((0.0, -f_lc2a, 0.0), hitch_faces)

    def _bc_lc2b(lrm: Any) -> tuple[tuple[float, float, float], list[Any]]:
        add_fixed_restraint(lrm, sg_faces)
        add_plane_normal_force(lrm, floor_faces[0], top_feat, -f_lc2b)
        return ((0.0, -f_lc2b, 0.0), sg_faces)

    return [
        {"lc_id": "LC-2A", "cfg": comp_cfg["load_cases"]["LC-2A"], "setup_bc": _bc_lc2a, "view_mode": "front_iso"},
        {"lc_id": "LC-2B", "cfg": comp_cfg["load_cases"]["LC-2B"], "setup_bc": _bc_lc2b, "view_mode": "front_iso"},
    ]


def build_safety_gear_load_cases(
    model: Any, meta: dict[str, Any], fea: dict[str, Any]
) -> list[dict[str, Any]]:
    _, top_feat, _ = get_plane_features(model)
    faces_mm = get_all_faces_mm(model)
    dp = meta["design_params"]
    forces = fea["elevator_mass_and_loads"]["derived_forces_N"]
    comp_cfg = fea["fea"]["components"]["safety_gear_body"]

    back_faces = find_planar_faces(faces_mm, "x", float(dp["flange_back_x_mm"]))
    pad_z = float(dp["jaw_pad_z_mm"])
    pad_x_rng = tuple(float(v) for v in dp["jaw_pad_x_range_mm"])
    pad_y_rng = tuple(float(v) for v in dp["jaw_pad_y_range_mm"])
    pad_neg_z = find_planar_faces(faces_mm, "z", -pad_z, x_center_range=pad_x_rng, y_center_range=pad_y_rng)
    pad_pos_z = find_planar_faces(faces_mm, "z", +pad_z, x_center_range=pad_x_rng, y_center_range=pad_y_rng)

    if len(back_faces) != 1 or len(pad_neg_z) != 1 or len(pad_pos_z) != 1:
        raise RuntimeError(
            f"SafetyGear face mismatch: back={len(back_faces)}, neg_z={len(pad_neg_z)}, pos_z={len(pad_pos_z)}"
        )

    f_clamp = float(forces["safety_gear_lc3a_per_side_clamping_N"])       # 44145.0 N per side pushing jaw OPEN
    f_vert_each = float(forces["safety_gear_lc3a_per_side_vertical_N"]) / 2.0  # 11036.25 N upward per jaw face

    def _bc_lc3a(lrm: Any) -> tuple[float, float, float]:
        add_fixed_restraint(lrm, back_faces)
        # Normal clamping force (+value pushes into each inner jaw face -> pries C-jaw open symmetrically!)
        add_normal_force(lrm, pad_neg_z[0], f_clamp)
        add_normal_force(lrm, pad_pos_z[0], f_clamp)
        # Upward (+Y) braking friction reaction on both wedge pads
        add_plane_normal_force(lrm, pad_neg_z[0], top_feat, +f_vert_each)
        add_plane_normal_force(lrm, pad_pos_z[0], top_feat, +f_vert_each)
        return ((0.0, +2.0 * f_vert_each, 0.0), back_faces)

    return [
        {"lc_id": "LC-3A", "cfg": comp_cfg["load_cases"]["LC-3A"], "setup_bc": _bc_lc3a, "view_mode": "iso"},
    ]


LC_BUILDERS = {
    "traction_bedframe": build_bedframe_load_cases,
    "car_sling": build_car_sling_load_cases,
    "safety_gear_body": build_safety_gear_load_cases,
}


def evaluate_component(
    sw: Any,
    dim: dict[str, Any],
    fea: dict[str, Any],
    part_key: str,
    variant: str,
    export_renders: bool = True,
) -> dict[str, Any]:
    """Build specified variant of part_key, solve all load cases (coarse + fine), check all gates."""
    print(f"\n==================== {part_key.upper()} ({variant}) ====================")
    meta = builder.BUILDERS[part_key](sw, dim, fea, variant)
    comp_cfg = fea["fea"]["components"][part_key]
    gates = fea["fea"]["acceptance_gates"]
    coarse_mm = float(comp_cfg["mesh_coarse_mm"])
    fine_mm = float(comp_cfg["mesh_fine_mm"])
    conv_gate_pct = float(gates["mesh_convergence_max_stress_diff_pct"])

    err = win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
    warn = win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
    m = sw.OpenDoc6(meta["path"], 1, 0, "", err, warn)
    if m is None:
        raise RuntimeError(f"Failed to open {meta['path']}, err={err.value}")

    cw = get_cosmosworks(sw)
    cw_doc = cw_get(cw, "ActiveDoc")
    smgr = cw_get(cw_doc, "StudyManager")
    lc_list = LC_BUILDERS[part_key](m, meta, fea)

    lc_results: dict[str, Any] = {}
    all_passed = True

    for lc in lc_list:
        lc_id = lc["lc_id"]
        lc_cfg = lc["cfg"]
        base_name = lc_cfg["name"]
        min_fos_gate = float(lc_cfg["min_fos"])
        max_disp_gate = lc_cfg.get("max_deflection_mm")

        print(f"  -> Solving {lc_id} ({base_name}) coarse={coarse_mm} mm & fine={fine_mm} mm ...")
        coarse_res = solve_single_mesh(
            m, smgr, f"{base_name}_Coarse", lc["setup_bc"], coarse_mm, render_prefix=None
        )
        # Delete coarse study BEFORE creating fine study so ActiveStudy/Results can NEVER alias coarse!
        cw_call(smgr, "DeleteStudy", f"{base_name}_Coarse")

        render_prefix = f"{part_key}_{lc_id.lower().replace('-', '')}_{variant}" if export_renders else None
        fine_res = solve_single_mesh(
            m, smgr, f"{base_name}_Fine", lc["setup_bc"], fine_mm,
            render_prefix=render_prefix, view_mode=lc["view_mode"],
        )
        if fine_res["nodes"] <= coarse_res["nodes"]:
            raise RuntimeError(
                f"Fine mesh node count ({fine_res['nodes']}) did not exceed coarse ({coarse_res['nodes']})"
            )

        conv_pct = round(
            abs(fine_res["max_stress_mpa"] - coarse_res["max_stress_mpa"])
            / max(1e-6, fine_res["max_stress_mpa"]) * 100.0,
            2,
        )
        disp_conv_pct = round(
            abs(fine_res["max_disp_mm"] - coarse_res["max_disp_mm"])
            / max(1e-6, fine_res["max_disp_mm"]) * 100.0,
            2,
        )
        fos_ok = fine_res["min_fos"] >= min_fos_gate
        disp_ok = True if max_disp_gate is None else (fine_res["max_disp_mm"] <= float(max_disp_gate))
        conv_ok = conv_pct <= conv_gate_pct
        eq_ok = fine_res["equilibrium_error_pct"] <= 0.5
        lc_pass = fos_ok and disp_ok and conv_ok and eq_ok
        if not lc_pass:
            all_passed = False

        status = "PASS" if lc_pass else "FAIL"
        print(
            f"     [{status}] {lc_id} ({variant}): "
            f"stress={fine_res['max_stress_mpa']:.2f} MPa (coarse={coarse_res['max_stress_mpa']:.2f}, conv={conv_pct:.2f}%), "
            f"disp={fine_res['max_disp_mm']:.4f} mm (limit={max_disp_gate}), "
            f"FOS={fine_res['min_fos']:.2f} (gate>={min_fos_gate}), "
            f"eq_err={fine_res['equilibrium_error_pct']:.4f}%, "
            f"elems={fine_res['elements']}"
        )

        lc_results[lc_id] = {
            "name": base_name,
            "coarse": coarse_res,
            "fine": fine_res,
            "stress_convergence_pct": conv_pct,
            "disp_convergence_pct": disp_conv_pct,
            "gates": {
                "min_fos_required": min_fos_gate,
                "max_disp_mm_required": max_disp_gate,
                "max_conv_pct_required": conv_gate_pct,
                "fos_pass": fos_ok,
                "disp_pass": disp_ok,
                "conv_pass": conv_ok,
                "eq_pass": eq_ok,
                "passed": lc_pass,
            },
        }

    # Save .SLDPRT with final fine studies attached
    m.SaveAs3(meta["path"], 0, 1)
    sw.CloseDoc(builder.com_get(m, "GetTitle"))

    return {
        "part_key": part_key,
        "variant": variant,
        "geometry": meta,
        "load_cases": lc_results,
        "all_passed": all_passed,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Phase 3A SolidWorks Simulation FEA suite")
    parser.add_argument(
        "--part",
        choices=["all", *LC_BUILDERS.keys()],
        default="all",
        help="Component(s) to solve (default: all)",
    )
    parser.add_argument(
        "--no-optimize",
        action="store_true",
        help="Run baseline only without automatic reinforced iteration on failure",
    )
    parser.add_argument(
        "--force-reinforced",
        action="store_true",
        help="Always run reinforced variant even if baseline passes",
    )
    parser.add_argument(
        "--out-json",
        default=os.path.join(REPO_ROOT, ".scratch", "fea_probe", "phase3a_results.json"),
        help="Output JSON results summary path",
    )
    args = parser.parse_args()

    dim, fea = builder.load_specs()
    sw = builder.connect_sw()
    sw.CloseAllDocuments(True)

    selected = list(LC_BUILDERS.keys()) if args.part == "all" else [args.part]
    summary: dict[str, Any] = {
        "schema_version": fea["schema_version"],
        "sw_revision": str(builder.com_get(sw, "RevisionNumber")),
        "components": {},
    }

    for key in selected:
        base_eval = evaluate_component(sw, dim, fea, key, variant="baseline", export_renders=True)
        entry: dict[str, Any] = {"baseline": base_eval, "final_variant": "baseline"}

        need_opt = (not base_eval["all_passed"] and not args.no_optimize) or args.force_reinforced
        if need_opt:
            print(f"  >>> Triggering structural reinforcement loop for {key} ...")
            reinf_eval = evaluate_component(sw, dim, fea, key, variant="reinforced", export_renders=True)
            entry["reinforced"] = reinf_eval
            entry["final_variant"] = "reinforced"

        summary["components"][key] = entry

    os.makedirs(os.path.dirname(os.path.abspath(args.out_json)), exist_ok=True)
    with open(args.out_json, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2, ensure_ascii=False)
    print(f"\n[DONE] Full FEA telemetry written to: {args.out_json}")

    # Final gate check
    overall_pass = all(
        c[c["final_variant"]]["all_passed"] for c in summary["components"].values()
    )
    print(f"[OVERALL PHASE 3A GATE]: {'ALL PASS' if overall_pass else 'NEEDS ATTENTION'}")
    if not overall_pass:
        sys.exit(2)


if __name__ == "__main__":
    main()
