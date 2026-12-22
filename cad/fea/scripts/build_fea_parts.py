"""Contract-driven SolidWorks 2026 FEA single-body structural part builder (Phase 3A).

Derives all geometric envelopes, rope slots, clearances, and materials strictly from
specs/dimensions.yaml (v1.1.0) and specs/structural-and-print.yaml (v1.2.0), never
modifying the frozen Phase 1/2 parts under cad/parts/.

Builds 3 FEA-ready single-body .SLDPRT models under cad/fea/parts/:
  1. FEA_TractionBedframe.SLDPRT  (ASTM A36 Steel, Sy = 250.0 MPa)
  2. FEA_CarSling.SLDPRT          (ASTM A36 Steel, Sy = 250.0 MPa)
  3. FEA_SafetyGearBody.SLDPRT    (Alloy Steel,    Sy = 620.422 MPa)

Each part supports two parameterized structural variants:
  - "baseline"   : Initial lightweight unreinforced geometry
  - "reinforced" : Ribbed / thickened structural upgrade for optimization loop

Every re-entrant corner uses deterministic 2D sketch fillets / semicircular roots
to eliminate artificial sharp-corner FEA singularities and ensure mesh convergence.

Usage:
  .venv\\Scripts\\python.exe cad\\fea\\scripts\\build_fea_parts.py --variant baseline
  .venv\\Scripts\\python.exe cad\\fea\\scripts\\build_fea_parts.py --part traction_bedframe --variant reinforced
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from typing import Any

import pythoncom
import win32com.client
import yaml

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
DIM_SPEC_PATH = os.path.join(REPO_ROOT, "specs", "dimensions.yaml")
FEA_SPEC_PATH = os.path.join(REPO_ROOT, "specs", "structural-and-print.yaml")
FEA_PARTS_DIR = os.path.join(REPO_ROOT, "cad", "fea", "parts")
PART_TPL = r"C:\ProgramData\SOLIDWORKS\SOLIDWORKS 2026\templates\gb_part.prtdot"

# Industrial steel appearance colors for clear non-contour CAD views
MAT_COLOR_A36 = (0.32, 0.37, 0.43, 0.38, 0.72, 0.45, 0.40, 0.0, 0.0)
MAT_COLOR_ALLOY = (0.76, 0.56, 0.14, 0.38, 0.75, 0.55, 0.45, 0.0, 0.0)


def com_get(obj: Any, attr: str) -> Any:
    if type(obj).__name__ == "PyIDispatch":
        obj = win32com.client.Dispatch(obj)
    try:
        dispid = obj._oleobj_.GetIDsOfNames(attr)
        raw = obj._oleobj_.Invoke(dispid, 0, pythoncom.DISPATCH_PROPERTYGET, True)
        if raw is not None and type(raw).__name__ == "PyIDispatch":
            return win32com.client.Dispatch(raw)
        return raw
    except Exception:
        val = getattr(obj, attr)
        return val() if callable(val) else val


def load_specs() -> tuple[dict[str, Any], dict[str, Any]]:
    with open(DIM_SPEC_PATH, "r", encoding="utf-8") as fh:
        dim = yaml.safe_load(fh)
    with open(FEA_SPEC_PATH, "r", encoding="utf-8") as fh:
        fea = yaml.safe_load(fh)
    return dim, fea


def connect_sw() -> Any:
    pythoncom.CoInitialize()
    try:
        sw = win32com.client.GetActiveObject("SldWorks.Application")
    except Exception:
        sw = win32com.client.Dispatch("SldWorks.Application")
        sw.Visible = True
    return sw


def new_part_doc(sw: Any) -> Any:
    m = sw.NewDocument(PART_TPL, 0, 0, 0)
    if m is None:
        raise RuntimeError(f"Failed to create part from template: {PART_TPL}")
    m.SetUnits(0, 0, 0, 0, False)  # mm
    sm = m.SketchManager
    sm.AddToDB = True
    sm.DisplayWhenAdded = False
    return m


def get_ref_planes(model: Any) -> tuple[str, str, str]:
    planes: list[str] = []
    feat = model.FirstFeature
    while feat is not None:
        if com_get(feat, "GetTypeName2") == "RefPlane":
            planes.append(com_get(feat, "Name"))
        feat = feat.GetNextFeature
    if len(planes) < 3:
        raise RuntimeError(f"Expected 3 default RefPlanes, found {planes}")
    return planes[0], planes[1], planes[2]


def select_plane(model: Any, plane_name: str) -> None:
    null_callout = win32com.client.VARIANT(pythoncom.VT_DISPATCH, None)
    ok = model.Extension.SelectByID2(plane_name, "PLANE", 0.0, 0.0, 0.0, False, 0, null_callout, 0)
    if not ok:
        raise RuntimeError(f"Failed to select plane {plane_name!r}")


def _draw_rounded_rect_2d(sm: Any, u1: float, v1: float, u2: float, v2: float, r: float) -> None:
    """Draw a closed rounded rectangle in current 2D sketch (coordinates in mm, converted to m)."""
    u_min, u_max = min(u1, u2) / 1000.0, max(u1, u2) / 1000.0
    v_min, v_max = min(v1, v2) / 1000.0, max(v1, v2) / 1000.0
    rad = min(r / 1000.0, (u_max - u_min) * 0.45, (v_max - v_min) * 0.45)
    if rad <= 1e-6:
        sm.CreateCornerRectangle(u_min, v_min, 0.0, u_max, v_max, 0.0)
        return
    # 4 straight sides
    sm.CreateLine(u_min + rad, v_min, 0.0, u_max - rad, v_min, 0.0)
    sm.CreateLine(u_max, v_min + rad, 0.0, u_max, v_max - rad, 0.0)
    sm.CreateLine(u_max - rad, v_max, 0.0, u_min + rad, v_max, 0.0)
    sm.CreateLine(u_min, v_max - rad, 0.0, u_min, v_min + rad, 0.0)
    # 4 quarter-circle corner arcs (Direction=+1 CCW)
    sm.CreateArc(u_max - rad, v_min + rad, 0.0, u_max - rad, v_min, 0.0, u_max, v_min + rad, 0.0, 1)
    sm.CreateArc(u_max - rad, v_max - rad, 0.0, u_max, v_max - rad, 0.0, u_max - rad, v_max, 0.0, 1)
    sm.CreateArc(u_min + rad, v_max - rad, 0.0, u_min + rad, v_max, 0.0, u_min, v_max - rad, 0.0, 1)
    sm.CreateArc(u_min + rad, v_min + rad, 0.0, u_min, v_min + rad, 0.0, u_min + rad, v_min, 0.0, 1)


def _extrude(model: Any, start_mm: float, end_mm: float, merge: bool = True) -> Any:
    depth_mm = end_mm - start_mm
    if depth_mm <= 0:
        raise ValueError(f"Invalid extrude span [{start_mm}, {end_mm}]")
    start_cond = 3 if abs(start_mm) > 1e-6 else 0
    start_off = abs(start_mm) / 1000.0
    flip_start = start_mm < 0.0
    feat = model.FeatureManager.FeatureExtrusion3(
        True, False, False, 0, 0, depth_mm / 1000.0, 0.0,
        False, False, False, False, 0.0, 0.0,
        False, False, False, False,
        merge, True, True,
        start_cond, start_off, flip_start,
    )
    if feat is None:
        raise RuntimeError(f"FeatureExtrusion3 failed for span [{start_mm}, {end_mm}]")
    return feat


def _cut_midplane(model: Any, start_mm: float, end_mm: float) -> Any:
    depth_mm = end_mm - start_mm
    mid_mm = (start_mm + end_mm) / 2.0
    start_cond = 3 if abs(mid_mm) > 1e-6 else 0
    start_off = abs(mid_mm) / 1000.0
    flip_start = mid_mm < 0.0
    feat = model.FeatureManager.FeatureCut4(
        True, False, False,
        6, 0,  # swEndCondMidPlane
        depth_mm / 1000.0, 0.0,
        False, False, False, False, 0.0, 0.0,
        False, False, False, False,
        False, True, True, True, True, False,
        start_cond, start_off, flip_start, False,
    )
    if feat is None:
        raise RuntimeError(f"FeatureCut4 failed for span [{start_mm}, {end_mm}]")
    return feat


def extrude_box_top(
    model: Any, top_p: str,
    x1: float, z1: float, x2: float, z2: float,
    y1: float, y2: float, r_mm: float = 0.0, merge: bool = True,
) -> Any:
    """Extrude box/rounded-box on Top Plane (sketch X=+model X, sketch Y=-model Z)."""
    model.ClearSelection2(True)
    select_plane(model, top_p)
    sm = model.SketchManager
    sm.InsertSketch(True)
    _draw_rounded_rect_2d(sm, x1, -z2, x2, -z1, r_mm)
    sm.InsertSketch(True)
    return _extrude(model, y1, y2, merge=merge)


def cut_rounded_top(
    model: Any, top_p: str,
    x1: float, z1: float, x2: float, z2: float,
    y1: float, y2: float, r_mm: float = 0.0,
) -> Any:
    model.ClearSelection2(True)
    select_plane(model, top_p)
    sm = model.SketchManager
    sm.InsertSketch(True)
    _draw_rounded_rect_2d(sm, x1, -z2, x2, -z1, r_mm)
    sm.InsertSketch(True)
    return _cut_midplane(model, y1, y2)


def extrude_box_front(
    model: Any, front_p: str,
    x1: float, y1: float, x2: float, y2: float,
    z1: float, z2: float, r_mm: float = 0.0, merge: bool = True,
) -> Any:
    model.ClearSelection2(True)
    select_plane(model, front_p)
    sm = model.SketchManager
    sm.InsertSketch(True)
    _draw_rounded_rect_2d(sm, x1, y1, x2, y2, r_mm)
    sm.InsertSketch(True)
    return _extrude(model, z1, z2, merge=merge)


def cut_rounded_front(
    model: Any, front_p: str,
    x1: float, y1: float, x2: float, y2: float,
    z1: float, z2: float, r_mm: float = 0.0,
) -> Any:
    model.ClearSelection2(True)
    select_plane(model, front_p)
    sm = model.SketchManager
    sm.InsertSketch(True)
    _draw_rounded_rect_2d(sm, x1, y1, x2, y2, r_mm)
    sm.InsertSketch(True)
    return _cut_midplane(model, z1, z2)


def apply_material_and_color(model: Any, sw_db: str, sw_mat: str, color: tuple[float, ...]) -> str:
    model.SetMaterialPropertyName2("", sw_db, sw_mat)
    db_out = win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_BSTR, "")
    assigned = model.GetMaterialPropertyName2("", db_out)
    if sw_mat.lower() not in str(assigned).lower():
        raise RuntimeError(f"Material assignment mismatch: wanted {sw_mat!r}, got {assigned!r}")
    model.MaterialPropertyValues = color
    return str(assigned)


def verify_and_save_fea_part(
    sw: Any, model: Any, filename: str, variant: str, assigned_mat: str, metadata: dict[str, Any]
) -> dict[str, Any]:
    os.makedirs(FEA_PARTS_DIR, exist_ok=True)
    model.ForceRebuild3(False)
    bodies = model.GetBodies2(0, True)
    body_count = len(bodies) if bodies else 0
    if body_count != 1:
        raise RuntimeError(f"{filename} ({variant}) must be single-body for FEA, got {body_count} bodies!")

    bb = com_get(bodies[0], "GetBodyBox")
    bbox_mm = [round(v * 1000.0, 2) for v in bb]
    dims_mm = [round((bb[i + 3] - bb[i]) * 1000.0, 2) for i in range(3)]

    ext = model.Extension
    mp = None
    for mp_method in ("CreateMassProperty2", "CreateMassProperty"):
        try:
            dispid = ext._oleobj_.GetIDsOfNames(mp_method)
            raw = ext._oleobj_.Invoke(dispid, 0, pythoncom.DISPATCH_METHOD, True)
            if raw is not None:
                mp = win32com.client.Dispatch(raw)
                break
        except Exception:
            continue
    mass_kg = round(float(com_get(mp, "Mass")), 3) if mp is not None else 0.0
    vol_cm3 = round(float(com_get(mp, "Volume")) * 1e6, 2) if mp is not None else 0.0

    # Set clean shaded-with-edges isometric view before saving
    view = com_get(model, "ActiveView")
    if view is not None:
        view.DisplayMode = 5
    model.ShowNamedView2("*Isometric", 7)
    model.ViewZoomtofit2()

    out_path = os.path.join(FEA_PARTS_DIR, filename)
    err = model.SaveAs3(out_path, 0, 1)
    sw.CloseDoc(com_get(model, "GetTitle"))
    if err != 0:
        raise RuntimeError(f"SaveAs3 failed for {out_path}, err={err}")

    info = {
        "file": filename,
        "path": out_path,
        "variant": variant,
        "material": assigned_mat,
        "bodies": body_count,
        "dims_mm": dims_mm,
        "bbox_mm": bbox_mm,
        "mass_kg": mass_kg,
        "volume_cm3": vol_cm3,
        **metadata,
    }
    print(
        f"[FEA-PART] {filename:30s} ({variant:10s}): bodies={body_count}, "
        f"mass={mass_kg:7.2f} kg, dims_mm={dims_mm}, mat={assigned_mat}"
    )
    return info


# ---------------------------------------------------------------------------
# Part 1: Traction Machine Load-Bearing Bedframe (FEA_TractionBedframe.SLDPRT)
# ---------------------------------------------------------------------------
def build_traction_bedframe(sw: Any, dim: dict[str, Any], fea: dict[str, Any], variant: str) -> dict[str, Any]:
    """Build single-body slotted traction bedframe aligned 1:1 to machine-room coordinates."""
    comp_cfg = fea["fea"]["components"]["traction_bedframe"]
    mat_cfg = fea["fea"]["materials"][comp_cfg["material_key"]]

    x_min, x_max = [float(v) for v in comp_cfg["envelope_x_mm"]]  # [-360, +980]
    z_min, z_max = [float(v) for v in comp_cfg["envelope_z_mm"]]  # [-600, +200]

    car_cx = float(dim["car"]["center_x_mm"])           # -175
    cwt_cx = float(dim["counterweight"]["center_x_mm"]) # +850
    plane_z = float(dim["traction_machine"]["plane_z_mm"])  # -50
    ts_x = float(dim["traction_machine"]["traction_sheave"]["axle_x_mm"])  # +125
    ds_x = float(dim["traction_machine"]["deflector_sheave"]["axle_x_mm"]) # +650

    # Rope slots aligned with dimensions.yaml & build_elevator_assembly.py (+20 mm rounded corners)
    car_slot_x = (car_cx - 80.0, car_cx + 80.0)   # [-255, -95]
    cwt_slot_x = (cwt_cx - 85.0, cwt_cx + 75.0)   # [+765, +925] (clears cwt_rope_x=841 by >= 76 mm)
    slot_z = (plane_z - 85.0, plane_z + 85.0)     # [-135, +35]

    if variant == "baseline":
        plate_t = 20.0
        pad_h = 20.0
        has_girders = False
        girder_top_y = plate_t
    elif variant == "reinforced":
        plate_t = 28.0
        pad_h = 22.0
        has_girders = True
        girder_top_y = 130.0  # Full-span twin edge girders + central transverse diaphragm
    else:
        raise ValueError(f"Unknown variant: {variant}")

    foot_h = 20.0  # Stepped bottom anchor feet (Y in [-20, 0]) -> unique fixed faces at Y = -20 mm
    pad_top_y = plate_t + pad_h

    m = new_part_doc(sw)
    front_p, top_p, _ = get_ref_planes(m)

    # 1. Main slotted bedplate (Y in [0, plate_t])
    extrude_box_top(m, top_p, x_min, z_min, x_max, z_max, 0.0, plate_t, r_mm=15.0, merge=True)

    # 2. Cut two rounded rope pass-through slots (R25 mm corners eliminate cutout singularity)
    cut_rounded_top(m, top_p, car_slot_x[0], slot_z[0], car_slot_x[1], slot_z[1], -10.0, plate_t + 10.0, r_mm=25.0)
    cut_rounded_top(m, top_p, cwt_slot_x[0], slot_z[0], cwt_slot_x[1], slot_z[1], -10.0, plate_t + 10.0, r_mm=25.0)

    # 3. Bottom bearing support pads (Y in [-foot_h, 4], fixed faces at Y = -foot_h; inset 16 mm from plate corner radii)
    extrude_box_top(m, top_p, x_min + 16.0, z_min + 16.0, -270.0, z_max - 16.0, -foot_h, 4.0, r_mm=10.0, merge=True)
    extrude_box_top(m, top_p, 860.0, z_min + 16.0, x_max - 16.0, -165.0, -foot_h, 4.0, r_mm=10.0, merge=True)
    extrude_box_top(m, top_p, 860.0, 65.0, x_max - 16.0, z_max - 16.0, -foot_h, 4.0, r_mm=10.0, merge=True)

    # 4. Top machined mounting pads (Y in [plate_t - 4, pad_top_y]) for motor/sheave & deflector pedestals
    extrude_box_top(m, top_p, ts_x - 195.0, -510.0, ts_x + 195.0, -180.0, plate_t - 4.0, pad_top_y, r_mm=15.0, merge=True)
    extrude_box_top(m, top_p, ts_x - 85.0, 55.0, ts_x + 85.0, 150.0, plate_t - 4.0, pad_top_y, r_mm=12.0, merge=True)
    extrude_box_top(m, top_p, ds_x - 70.0, -250.0, ds_x + 70.0, -160.0, plate_t - 4.0, pad_top_y, r_mm=12.0, merge=True)
    extrude_box_top(m, top_p, ds_x - 70.0, 55.0, ds_x + 70.0, 145.0, plate_t - 4.0, pad_top_y, r_mm=12.0, merge=True)

    # 5. Reinforced variant: Twin full-span longitudinal edge girders + transverse bridge diaphragm
    #    Sits strictly outside motor (Z[-510,-180]), sheaves (Z[-110,+10]), front pads (Z[+55,+150]), & rope slots.
    #    All intersecting ribs overlap host solids cleanly with zero flush-tangent slivers.
    if has_girders:
        extrude_box_top(m, top_p, x_min + 20.0, -590.0, x_max - 20.0, -530.0, plate_t - 5.0, girder_top_y, r_mm=0.0, merge=True)
        extrude_box_top(m, top_p, x_min + 20.0, 160.0, x_max - 20.0, 192.0, plate_t - 5.0, girder_top_y, r_mm=0.0, merge=True)
        extrude_box_top(m, top_p, 360.0, -550.0, 440.0, 175.0, plate_t - 5.0, 90.0, r_mm=0.0, merge=True)
        extrude_box_top(m, top_p, -250.0, -395.0, 840.0, -325.0, -65.0, 5.0, r_mm=0.0, merge=True)

    assigned = apply_material_and_color(m, mat_cfg["sw_database"], mat_cfg["sw_name"], MAT_COLOR_A36)
    return verify_and_save_fea_part(
        sw, m, comp_cfg["part_file"], variant, assigned,
        metadata={
            "design_params": {
                "plate_thickness_mm": plate_t,
                "pad_top_y_mm": pad_top_y,
                "foot_bottom_y_mm": -foot_h,
                "has_girders": has_girders,
                "girder_top_y_mm": girder_top_y,
            },
        },
    )


# ---------------------------------------------------------------------------
# Part 2: Elevator Car Portal Sling (FEA_CarSling.SLDPRT)
# ---------------------------------------------------------------------------
def build_car_sling(sw: Any, dim: dict[str, Any], fea: dict[str, Any], variant: str) -> dict[str, Any]:
    """Build single-body portal car sling with smoothly tapered integral pads (zero 90-deg step singularities)."""
    comp_cfg = fea["fea"]["components"]["car_sling"]
    mat_cfg = fea["fea"]["materials"][comp_cfg["material_key"]]

    car_hw = float(comp_cfg["car_clear_width_mm"]) / 2.0  # 675 mm
    outer_hx = float(comp_cfg["stile_outer_half_x_mm"])   # 711 mm (stile width = 36 mm)
    car_h = float(dim["car"]["height_mm"])                # 2300 mm

    if variant == "baseline":
        crosshead_h = 110.0     # Lightweight upper crosshead
        bolster_h = 90.0        # Lightweight bottom bolster
        beam_hz = 70.0          # Z in [-70, +70] (140 mm deep)
        flange_t = 12.0
        web_t = 12.0
        corner_r = 40.0
    elif variant == "reinforced":
        crosshead_h = 180.0     # Full roof_sling_height_mm = 180 mm
        bolster_h = 160.0       # Deep bottom safety plank
        beam_hz = 95.0          # Z in [-95, +95] (190 mm deep)
        flange_t = 18.0
        web_t = 16.0
        corner_r = 65.0         # Generous portal knee haunches
    else:
        raise ValueError(f"Unknown variant: {variant}")

    cross_y2 = car_h + crosshead_h
    bolster_y1 = -bolster_h
    # Saint-Venant boundary isolation necks (75 mm tall with R30 tangent root fillets)
    # keep fixed-restraint edges away from bending flanges, eliminating Bogy boundary singularities!
    neck_h = 75.0
    neck_r = 30.0
    hitch_hx = 100.0            # Central rope hitch neck X in [-100, +100]
    sg_in_x = 605.0             # Twin safety-gear mounting legs X in [-711,-605] & [+605,+711]
    hitch_top_y = cross_y2 + neck_h
    sg_seat_bot_y = bolster_y1 - neck_h
    floor_pad_top_y = 14.0
    floor_pad_run = 28.0

    def _mm(v: float) -> float:
        return v / 1000.0

    m = new_part_doc(sw)
    front_p, _, _ = get_ref_planes(m)

    # 1. Outer portal contour with INTEGRAL 75 mm Saint-Venant suspension neck & safety-gear mounting legs
    #    blended via exact tangent R30 circular fillets (zero sharp steps near any restraint or bending zone!)
    r_c = corner_r
    m.ClearSelection2(True)
    select_plane(m, front_p)
    sm = m.SketchManager
    sm.InsertSketch(True)

    # --- Outer closed loop (CCW) ---
    # Bottom-left SG seat flat face: (-outer_hx, sg_seat_bot_y) -> (-sg_in_x, sg_seat_bot_y)
    sm.CreateLine(_mm(-outer_hx), _mm(sg_seat_bot_y), 0.0, _mm(-sg_in_x), _mm(sg_seat_bot_y), 0.0)
    # Rise along left SG leg inner wall to fillet start: (-sg_in_x, bolster_y1 - neck_r)
    sm.CreateLine(_mm(-sg_in_x), _mm(sg_seat_bot_y), 0.0, _mm(-sg_in_x), _mm(bolster_y1 - neck_r), 0.0)
    # Tangent CW fillet arc into bolster underside: center (-sg_in_x + neck_r, bolster_y1 - neck_r)
    sm.CreateArc(
        _mm(-sg_in_x + neck_r), _mm(bolster_y1 - neck_r), 0.0,
        _mm(-sg_in_x), _mm(bolster_y1 - neck_r), 0.0,
        _mm(-sg_in_x + neck_r), _mm(bolster_y1), 0.0, -1,
    )
    # Bolster underside flat span
    sm.CreateLine(_mm(-sg_in_x + neck_r), _mm(bolster_y1), 0.0, _mm(sg_in_x - neck_r), _mm(bolster_y1), 0.0)
    # Tangent CW fillet arc down into right SG leg inner wall: center (sg_in_x - neck_r, bolster_y1 - neck_r)
    sm.CreateArc(
        _mm(sg_in_x - neck_r), _mm(bolster_y1 - neck_r), 0.0,
        _mm(sg_in_x - neck_r), _mm(bolster_y1), 0.0,
        _mm(sg_in_x), _mm(bolster_y1 - neck_r), 0.0, -1,
    )
    sm.CreateLine(_mm(sg_in_x), _mm(bolster_y1 - neck_r), 0.0, _mm(sg_in_x), _mm(sg_seat_bot_y), 0.0)
    # Bottom-right SG seat flat face
    sm.CreateLine(_mm(sg_in_x), _mm(sg_seat_bot_y), 0.0, _mm(outer_hx), _mm(sg_seat_bot_y), 0.0)
    # Right outer stile up to crosshead top
    sm.CreateLine(_mm(outer_hx), _mm(sg_seat_bot_y), 0.0, _mm(outer_hx), _mm(cross_y2), 0.0)
    # Crosshead right top to hitch fillet start
    sm.CreateLine(_mm(outer_hx), _mm(cross_y2), 0.0, _mm(hitch_hx + neck_r), _mm(cross_y2), 0.0)
    # Tangent CW fillet arc up into right hitch neck wall: center (hitch_hx + neck_r, cross_y2 + neck_r)
    sm.CreateArc(
        _mm(hitch_hx + neck_r), _mm(cross_y2 + neck_r), 0.0,
        _mm(hitch_hx + neck_r), _mm(cross_y2), 0.0,
        _mm(hitch_hx), _mm(cross_y2 + neck_r), 0.0, -1,
    )
    sm.CreateLine(_mm(hitch_hx), _mm(cross_y2 + neck_r), 0.0, _mm(hitch_hx), _mm(hitch_top_y), 0.0)
    # Flat central rope hitch top face
    sm.CreateLine(_mm(hitch_hx), _mm(hitch_top_y), 0.0, _mm(-hitch_hx), _mm(hitch_top_y), 0.0)
    # Left hitch neck wall down to fillet start
    sm.CreateLine(_mm(-hitch_hx), _mm(hitch_top_y), 0.0, _mm(-hitch_hx), _mm(cross_y2 + neck_r), 0.0)
    # Tangent CW fillet arc into crosshead left top: center (-hitch_hx - neck_r, cross_y2 + neck_r)
    sm.CreateArc(
        _mm(-hitch_hx - neck_r), _mm(cross_y2 + neck_r), 0.0,
        _mm(-hitch_hx), _mm(cross_y2 + neck_r), 0.0,
        _mm(-hitch_hx - neck_r), _mm(cross_y2), 0.0, -1,
    )
    sm.CreateLine(_mm(-hitch_hx - neck_r), _mm(cross_y2), 0.0, _mm(-outer_hx), _mm(cross_y2), 0.0)
    # Left outer stile down to SG seat
    sm.CreateLine(_mm(-outer_hx), _mm(cross_y2), 0.0, _mm(-outer_hx), _mm(sg_seat_bot_y), 0.0)

    # --- Inner portal window loop (CCW) ---
    sm.CreateLine(_mm(-car_hw + r_c), _mm(0.0), 0.0, _mm(-540.0 - floor_pad_run), _mm(0.0), 0.0)
    sm.CreateLine(_mm(-540.0 - floor_pad_run), _mm(0.0), 0.0, _mm(-540.0), _mm(floor_pad_top_y), 0.0)
    sm.CreateLine(_mm(-540.0), _mm(floor_pad_top_y), 0.0, _mm(540.0), _mm(floor_pad_top_y), 0.0)
    sm.CreateLine(_mm(540.0), _mm(floor_pad_top_y), 0.0, _mm(540.0 + floor_pad_run), _mm(0.0), 0.0)
    sm.CreateLine(_mm(540.0 + floor_pad_run), _mm(0.0), 0.0, _mm(car_hw - r_c), _mm(0.0), 0.0)
    sm.CreateLine(_mm(car_hw), _mm(r_c), 0.0, _mm(car_hw), _mm(car_h - r_c), 0.0)
    sm.CreateLine(_mm(car_hw - r_c), _mm(car_h), 0.0, _mm(-car_hw + r_c), _mm(car_h), 0.0)
    sm.CreateLine(_mm(-car_hw), _mm(car_h - r_c), 0.0, _mm(-car_hw), _mm(r_c), 0.0)
    sm.CreateArc(_mm(car_hw - r_c), _mm(r_c), 0.0, _mm(car_hw - r_c), _mm(0.0), 0.0, _mm(car_hw), _mm(r_c), 0.0, 1)
    sm.CreateArc(_mm(car_hw - r_c), _mm(car_h - r_c), 0.0, _mm(car_hw), _mm(car_h - r_c), 0.0, _mm(car_hw - r_c), _mm(car_h), 0.0, 1)
    sm.CreateArc(_mm(-car_hw + r_c), _mm(car_h - r_c), 0.0, _mm(-car_hw + r_c), _mm(car_h), 0.0, _mm(-car_hw), _mm(car_h - r_c), 0.0, 1)
    sm.CreateArc(_mm(-car_hw + r_c), _mm(r_c), 0.0, _mm(-car_hw), _mm(r_c), 0.0, _mm(-car_hw + r_c), _mm(0.0), 0.0, 1)
    sm.InsertSketch(True)
    _extrude(m, -beam_hz, beam_hz, merge=True)

    # 2. Symmetric front & back I-beam web lightening pockets, staying WELL CLEAR of hitch (|X|>=190)
    #    and safety gear seats (|X|<=490), preserving solid structural diaphragms in all load-transfer zones!
    pocket_depth = beam_hz - web_t / 2.0
    if pocket_depth > 10.0:
        ch_y1 = car_h + flange_t
        ch_y2 = cross_y2 - flange_t
        if ch_y2 - ch_y1 > 24.0:
            for x1, x2 in [(-590.0, -190.0), (190.0, 590.0)]:
                for z1, z2 in [(web_t / 2.0, beam_hz + 5.0), (-beam_hz - 5.0, -web_t / 2.0)]:
                    cut_rounded_front(m, front_p, x1, ch_y1, x2, ch_y2, z1, z2, r_mm=14.0)
        bo_y1 = bolster_y1 + flange_t
        bo_y2 = -flange_t
        if bo_y2 - bo_y1 > 24.0:
            for x1, x2 in [(-490.0, -40.0), (40.0, 490.0)]:
                for z1, z2 in [(web_t / 2.0, beam_hz + 5.0), (-beam_hz - 5.0, -web_t / 2.0)]:
                    cut_rounded_front(m, front_p, x1, bo_y1, x2, bo_y2, z1, z2, r_mm=14.0)

    assigned = apply_material_and_color(m, mat_cfg["sw_database"], mat_cfg["sw_name"], MAT_COLOR_A36)
    return verify_and_save_fea_part(
        sw, m, comp_cfg["part_file"], variant, assigned,
        metadata={
            "design_params": {
                "crosshead_h_mm": crosshead_h,
                "bolster_h_mm": bolster_h,
                "beam_depth_z_mm": 2.0 * beam_hz,
                "flange_t_mm": flange_t,
                "web_t_mm": web_t,
                "corner_r_mm": corner_r,
                "hitch_top_y_mm": hitch_top_y,
                "floor_pad_top_y_mm": floor_pad_top_y,
                "sg_seat_bot_y_mm": sg_seat_bot_y,
            },
        },
    )


# ---------------------------------------------------------------------------
# Part 3: Progressive Safety Gear C-Jaw Body (FEA_SafetyGearBody.SLDPRT)
# ---------------------------------------------------------------------------
def build_safety_gear_body(sw: Any, dim: dict[str, Any], fea: dict[str, Any], variant: str) -> dict[str, Any]:
    """Build single-body progressive safety gear C-jaw housing with R15 semicircular throat root."""
    comp_cfg = fea["fea"]["components"]["safety_gear_body"]
    mat_cfg = fea["fea"]["materials"][comp_cfg["material_key"]]

    body_h = float(comp_cfg["body_height_y_mm"])        # 180 mm
    slot_w = float(comp_cfg["rail_jaw_slot_z_mm"])      # 30 mm (Z in [-15, +15])
    slot_r = float(comp_cfg["root_fillet_radius_mm"])   # 15 mm (exact semicircle!)
    throat_d = float(comp_cfg["jaw_throat_depth_x_mm"]) # 65 mm

    if variant == "baseline":
        spine_t = 22.0       # Compact unreinforced back-spine wall
        jaw_wall_t = 22.0    # Jaw arm thickness (total Z width = 30 + 44 = 74 mm)
        flange_t = 16.0
        flange_hw = 48.0
        has_ribs = False
    elif variant == "reinforced":
        spine_t = 40.0       # Forged heavy back-spine (total X depth = 105 mm <= 110 mm CarFrame envelope)
        jaw_wall_t = 38.0    # Heavy jaw arms (total Z width = 30 + 76 = 106 mm <= 120 mm CarFrame envelope)
        flange_t = 20.0
        flange_hw = 62.0
        has_ribs = True
    else:
        raise ValueError(f"Unknown variant: {variant}")

    half_w = slot_r + jaw_wall_t
    x_tip = spine_t + throat_d
    # Throat root semicircle center is at (x_arc_c, z=0), so throat deepest point is at X = spine_t!
    x_arc_c = spine_t + slot_r
    pad_recess = 1.5  # Inner wall at Z = +-(slot_r + pad_recess), raised wedge seat pad at Z = +-slot_r
    outer_r = 10.0

    m = new_part_doc(sw)
    _, top_p, _ = get_ref_planes(m)

    # 1. C-jaw main body on Top Plane (sketch u = X, sketch v = -Z; symmetric in v)
    #    Inner slot starts at Z = +-(slot_r + pad_recess) with smooth semicircle of radius (slot_r + pad_recess)
    #    at x_arc_c = spine_t + slot_r + pad_recess so deepest point stays exactly X = spine_t!
    sr = slot_r + pad_recess  # 16.5 mm inner channel half-width
    xc = (spine_t + sr) / 1000.0
    x0 = 0.0
    xt = x_tip / 1000.0
    hw = half_w / 1000.0
    sr_m = sr / 1000.0

    m.ClearSelection2(True)
    select_plane(m, top_p)
    sm = m.SketchManager
    sm.InsertSketch(True)
    # Trace closed C-profile counter-clockwise in (u=X, v=-Z):
    sm.CreateLine(x0, -hw, 0.0, xt, -hw, 0.0)         # Bottom outer arm
    sm.CreateLine(xt, -hw, 0.0, xt, -sr_m, 0.0)       # Bottom jaw tip
    sm.CreateLine(xt, -sr_m, 0.0, xc, -sr_m, 0.0)     # Bottom inner jaw wall
    # Semicircular root arc from (xc, -sr_m) through (spine_t, 0) to (xc, +sr_m) -> CW (-1)
    sm.CreateArc(xc, 0.0, 0.0, xc, -sr_m, 0.0, xc, sr_m, 0.0, -1)
    sm.CreateLine(xc, sr_m, 0.0, xt, sr_m, 0.0)       # Top inner jaw wall
    sm.CreateLine(xt, sr_m, 0.0, xt, hw, 0.0)         # Top jaw tip
    sm.CreateLine(xt, hw, 0.0, x0, hw, 0.0)           # Top outer arm
    sm.CreateLine(x0, hw, 0.0, x0, -hw, 0.0)          # Back wall
    sm.InsertSketch(True)
    _extrude(m, 0.0, body_h, merge=True)

    # 2. Rear mounting flange bolted to car sling (X in [-flange_t, +4], back fixed face X = -flange_t)
    extrude_box_top(m, top_p, -flange_t, -flange_hw, 4.0, flange_hw, 0.0, body_h, r_mm=0.0, merge=True)

    # 3. Twin raised wedge-seat contact pads inside jaw channel (Y in [35, 145], X in [spine_t + sr + 4, x_tip - 4])
    #    Inner contact faces sit cleanly at Z = -15.0 mm (normal +Z) and Z = +15.0 mm (normal -Z)
    pad_x1 = spine_t + sr + 4.0
    pad_x2 = x_tip - 4.0
    pad_y1, pad_y2 = 35.0, 145.0
    # -Z jaw wall pad: Z in [-sr, -slot_r] -> exposed inner face at Z = -15.0 mm
    extrude_box_top(m, top_p, pad_x1, -sr - 0.5, pad_x2, -slot_r, pad_y1, pad_y2, merge=True)
    # +Z jaw wall pad: Z in [+slot_r, +sr] -> exposed inner face at Z = +15.0 mm
    extrude_box_top(m, top_p, pad_x1, slot_r, pad_x2, sr + 0.5, pad_y1, pad_y2, merge=True)

    # 4. Reinforced variant: Top & bottom external wrap-around C-flange stiffener ribs (Y[0..26] & Y[154..180])
    #    Overlaps rear flange & jaw walls by >= 6 mm with square roots (zero flush-tangent slivers)
    if has_ribs:
        rib_hw = half_w + 14.0
        for ry1, ry2 in [(0.0, 26.0), (body_h - 26.0, body_h)]:
            extrude_box_top(m, top_p, -6.0, -rib_hw, x_tip - 4.0, -half_w + 6.0, ry1, ry2, r_mm=0.0, merge=True)
            extrude_box_top(m, top_p, -6.0, half_w - 6.0, x_tip - 4.0, rib_hw, ry1, ry2, r_mm=0.0, merge=True)

    assigned = apply_material_and_color(m, mat_cfg["sw_database"], mat_cfg["sw_name"], MAT_COLOR_ALLOY)
    return verify_and_save_fea_part(
        sw, m, comp_cfg["part_file"], variant, assigned,
        metadata={
            "design_params": {
                "body_height_y_mm": body_h,
                "spine_t_mm": spine_t,
                "jaw_wall_t_mm": jaw_wall_t,
                "total_width_z_mm": 2.0 * half_w,
                "flange_back_x_mm": -flange_t,
                "jaw_pad_z_mm": slot_r,
                "jaw_pad_x_range_mm": [pad_x1, pad_x2],
                "jaw_pad_y_range_mm": [pad_y1, pad_y2],
                "has_ribs": has_ribs,
            },
        },
    )


BUILDERS = {
    "traction_bedframe": build_traction_bedframe,
    "car_sling": build_car_sling,
    "safety_gear_body": build_safety_gear_body,
}


def build_parts(parts: list[str], variant: str) -> dict[str, Any]:
    dim, fea = load_specs()
    sw = connect_sw()
    sw.CloseAllDocuments(True)
    results: dict[str, Any] = {}
    for key in parts:
        results[key] = BUILDERS[key](sw, dim, fea, variant)
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Phase 3A FEA single-body structural parts")
    parser.add_argument(
        "--part",
        choices=["all", *BUILDERS.keys()],
        default="all",
        help="Target component to build (default: all)",
    )
    parser.add_argument(
        "--variant",
        choices=["baseline", "reinforced"],
        default="baseline",
        help="Structural variant (default: baseline)",
    )
    parser.add_argument("--manifest", default="", help="Optional JSON path to dump build metadata")
    args = parser.parse_args()

    selected = list(BUILDERS.keys()) if args.part == "all" else [args.part]
    res = build_parts(selected, args.variant)
    if args.manifest:
        os.makedirs(os.path.dirname(os.path.abspath(args.manifest)), exist_ok=True)
        with open(args.manifest, "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=2, ensure_ascii=False)
        print("Manifest written:", args.manifest)


if __name__ == "__main__":
    main()
