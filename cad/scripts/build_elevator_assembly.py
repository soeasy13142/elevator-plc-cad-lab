"""Contract-driven SolidWorks 2026 1:1 five-floor elevator assembly builder.

Reads all geometry, floor elevations, clearances, and mate driver names directly
from specs/dimensions.yaml (v1.0.1), generates 13 parametric 1:1 parts under
cad/parts/ at medium industrial engineering fidelity with industrial color coding
and transparent vision glass, and assembles the 21-component flat top-level
movable assembly cad/assemblies/FiveFloorElevator.SLDASM using Plane-to-Plane /
Axis mates (zero flexible subassemblies).

Parts generated (13 unique .SLDPRT -> 21 assembly instances):
  1. ShaftFrame.SLDPRT       : Open steel shaft, 5 floor ring beams/jambs/transoms,
                               landing sills, hall-door header boxes, 2 machine-room
                               rope pass-through slots, 1F-5F embossed floor plaques,
                               and static Landing_Center_X plane.
  2. PitBuffers.SLDPRT       : Car & counterweight pit spring buffers (Y=-1500..-200).
  3. GuideRails.SLDPRT       : 4 full-height T-profile guide rails (2 car + 2 cwt)
                               with floor mounting brackets on shaft-adjacent rails.
  4. TractionBase.SLDPRT     : PM gearless cylindrical motor with cooling fins, brake
                               caliper drum, slotted cast-iron bedframe, ribbed
                               pedestals, 4-groove Ø400 deflector sheave, and static
                               upper rope wrap ribbon segments.
  5. TractionSheave.SLDPRT   : 4-groove Ø600 rotating traction sheave with recessed
                               web, 6 lightening holes, central bore & keyway.
  6. CarFrame.SLDPRT         : Hollow 1350x1400x2300 cabin, interior back handrail,
                               top crosshead sling + rope hitch + door operator box
                               (within 2480 mm), and 4 U-shaped guide shoes.
  7. Counterweight.SLDPRT    : Steel C-channel frame, 12 stacked cast-iron filler
                               blocks, top rope hitch, and 4 U-shaped guide shoes.
  8-9. CarDoorLeft/Right     : Brushed stainless car doors with tall semi-transparent
                               glass vision panes and center rubber bumper strips.
  10-11. HallDoorLeft/Right  : Powder-coated grey hall doors (5 floors = 10 instances)
                               with narrow vertical glass vision panes & kickplates.
  12-13. CarRopes / CwtRopes : 4-strand Ø10 mm dynamic telescoping wire ropes driven
                               by explicit extrusion depth dimensions (zero In-Context
                               external references; suppressible if L2 > 500 ms).

Usage:
  .venv\\Scripts\\python.exe cad\\scripts\\build_elevator_assembly.py
"""

from __future__ import annotations

import math
import os
import sys
import time
from typing import Any

_DEFAULT_REPO_ROOT = os.environ.get("ELEVATOR_REPO_ROOT", os.path.abspath(os.getcwd()))
if "__file__" in globals():
    REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
else:
    REPO_ROOT = _DEFAULT_REPO_ROOT

SPEC_PATH = os.path.join(REPO_ROOT, "specs", "dimensions.yaml")
PARTS_DIR = os.path.join(REPO_ROOT, "cad", "parts")
ASM_DIR = os.path.join(REPO_ROOT, "cad", "assemblies")
PART_TPL = r"C:\ProgramData\SOLIDWORKS\SOLIDWORKS 2026\templates\gb_part.prtdot"
ASM_TPL = r"C:\ProgramData\SOLIDWORKS\SOLIDWORKS 2026\templates\gb_assembly.asmdot"

# SolidWorks swRefPlaneReferenceConstraints_e bitmask constants
SW_REFPLANE_DISTANCE = 8
SW_REFPLANE_OPTION_FLIP = 256

# Industrial appearance palette: (R, G, B, Ambient, Diffuse, Specular, Shininess, Transparency, Emission)
MAT_SHAFT_STEEL = (0.28, 0.31, 0.35, 0.35, 0.70, 0.35, 0.30, 0.0, 0.0)
MAT_PLAQUE_BG = (0.10, 0.13, 0.18, 0.35, 0.65, 0.25, 0.25, 0.0, 0.0)
MAT_PLAQUE_DIGIT = (0.98, 0.78, 0.16, 0.45, 0.85, 0.30, 0.30, 0.0, 0.15)
MAT_GUIDE_RAIL = (0.80, 0.83, 0.87, 0.40, 0.75, 0.70, 0.60, 0.0, 0.0)
MAT_SAFETY_YELLOW = (0.94, 0.67, 0.08, 0.35, 0.80, 0.35, 0.35, 0.0, 0.0)
MAT_RUBBER_DARK = (0.14, 0.15, 0.17, 0.30, 0.60, 0.15, 0.15, 0.0, 0.0)
MAT_MOTOR_BLUE = (0.13, 0.36, 0.64, 0.35, 0.75, 0.45, 0.45, 0.0, 0.0)
MAT_CAST_IRON = (0.24, 0.26, 0.29, 0.35, 0.68, 0.30, 0.28, 0.0, 0.0)
MAT_SHEAVE_STEEL = (0.38, 0.42, 0.47, 0.35, 0.72, 0.55, 0.48, 0.0, 0.0)
MAT_WIRE_ROPE = (0.20, 0.22, 0.25, 0.35, 0.65, 0.40, 0.35, 0.0, 0.0)
MAT_CAR_STAINLESS = (0.78, 0.81, 0.85, 0.42, 0.75, 0.65, 0.55, 0.0, 0.0)
MAT_CAR_FRAME_DARK = (0.26, 0.29, 0.33, 0.35, 0.70, 0.35, 0.30, 0.0, 0.0)
MAT_HALL_DOOR_GREY = (0.64, 0.67, 0.71, 0.38, 0.75, 0.35, 0.35, 0.0, 0.0)
MAT_GLASS_BLUE = (0.52, 0.78, 0.94, 0.30, 0.50, 0.85, 0.80, 0.68, 0.0)
MAT_FIRE_RED = (0.84, 0.12, 0.12, 0.35, 0.80, 0.45, 0.45, 0.0, 0.05)
MAT_SIEMENS_TEAL = (0.00, 0.58, 0.58, 0.35, 0.75, 0.40, 0.40, 0.0, 0.0)
MAT_CABINET_GREY = (0.74, 0.76, 0.78, 0.40, 0.75, 0.30, 0.30, 0.0, 0.0)
MAT_BTN_GREEN = (0.12, 0.68, 0.28, 0.40, 0.80, 0.35, 0.35, 0.0, 0.08)
MAT_SENSOR_BLUE = (0.12, 0.46, 0.82, 0.35, 0.75, 0.45, 0.45, 0.0, 0.0)

# 4-strand rope groove offsets relative to traction plane_z (-50 mm)
ROPE_GROOVE_LOCAL_ZS = (-33.0, -11.0, 11.0, 33.0)
ROPE_DIAMETER_MM = 10.0
ROPE_RADIUS_MM = ROPE_DIAMETER_MM / 2.0
SHEAVE_GROOVE_ROOT_OFFSET_MM = 16.0  # Groove root = R_outer - 16 mm
ROPE_PITCH_OFFSET_MM = 9.0  # Rope center sits at R_outer - 9 mm (2 mm above root, 4 mm inside rim)
ROPE_END_CLEARANCE_MM = 2.0  # 2 mm vertical gap at top & bottom for zero contact interference
CAR_SHOE_LEFT_EXT_MM = 115.0  # Left U-shoe extends 115 mm outside Car left wall (-850 -> -965)
CAR_SHOE_RIGHT_EXT_MM = 80.0  # Right U-shoe extends 80 mm outside Car right wall (+500 -> +580)
CWT_SHOE_Z_EXT_MM = 90.0  # CWT U-shoes extend 90 mm beyond CWT front/back (+/-500 -> +/-590)
PLAQUE_PROTRUSION_Z_MM = 34.0  # Floor plaque (22 mm) + raised digits (12 mm) on ShaftFrame front
FIRE_BOX_PROTRUSION_Z_MM = 44.0  # 1F Fire Recall Box + protective glass cover on ShaftFrame front
CAR_DOOR_VANE_EXT_Z_MM = 52.0  # CarDoorLeft front door coupler vane extends +52 mm (Z: 710 -> 762)
HALL_DOOR_LOCK_EXT_Z_MM = 52.0  # HallDoorLeft rear mechanical interlock rollers extend -52 mm (Z: 820 -> 768)


def _import_yaml() -> Any:
    """Import PyYAML, falling back to project .venv site-packages if run via MCP."""
    try:
        import yaml  # type: ignore

        return yaml
    except ImportError:
        venv_site = os.path.join(REPO_ROOT, ".venv", "Lib", "site-packages")
        if os.path.isdir(venv_site) and venv_site not in sys.path:
            sys.path.insert(0, venv_site)
        import yaml  # type: ignore

        return yaml


def _import_com() -> tuple[Any, Any]:
    """Lazy-import pythoncom and win32com.client so contract helpers stay importable offline."""
    import pythoncom  # type: ignore
    import win32com.client  # type: ignore

    return pythoncom, win32com.client


def load_dimensions(spec_path: str = SPEC_PATH) -> dict[str, Any]:
    """Load and validate specs/dimensions.yaml."""
    yaml = _import_yaml()
    with open(spec_path, "r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    required_sections = (
        "building",
        "shaft",
        "car",
        "doors",
        "counterweight",
        "guide_rails",
        "traction_machine",
        "cad_mate_drivers",
    )
    missing = [s for s in required_sections if s not in data]
    if missing:
        raise ValueError(f"specs/dimensions.yaml missing sections: {missing}")
    return data


def derive_geometry(spec: dict[str, Any]) -> dict[str, Any]:
    """Derive exact millimeter envelopes for all parts, mates, and ropes from specs/dimensions.yaml."""
    bldg = spec["building"]
    shaft = spec["shaft"]
    car = spec["car"]
    doors = spec["doors"]
    cwt = spec["counterweight"]
    rails = spec["guide_rails"]
    tm = spec["traction_machine"]
    drivers = spec["cad_mate_drivers"]

    floors_count = int(bldg["floors_count"])
    floor_elevs = {int(k): float(v) for k, v in bldg["floor_elevations_mm"].items()}
    travel_mm = float(bldg["travel_mm"])
    pit_top_y = -float(bldg["pit_depth_mm"])
    pit_bot_y = pit_top_y - float(bldg["pit_slab_thickness_mm"])
    overhead_y = travel_mm + float(bldg["overhead_height_mm"])
    deck_top_y = overhead_y + float(bldg["machine_slab_thickness_mm"])

    clear_w = float(shaft["clear_width_mm"])
    clear_d = float(shaft["clear_depth_mm"])
    col_s = float(shaft["column_section_mm"])
    inner_x1, inner_x2 = -clear_w / 2.0, clear_w / 2.0
    inner_z1, inner_z2 = -clear_d / 2.0, clear_d / 2.0
    outer_x1, outer_x2 = inner_x1 - col_s, inner_x2 + col_s
    outer_z1, outer_z2 = inner_z1 - col_s, inner_z2 + col_s

    ldw = shaft["landing_doorway"]
    ldw_cx = float(ldw["center_x_mm"])
    ldw_w = float(ldw["clear_width_mm"])
    ldw_h = float(ldw["clear_height_mm"])
    ldw_x1, ldw_x2 = ldw_cx - ldw_w / 2.0, ldw_cx + ldw_w / 2.0
    jamb_w = 80.0
    jamb_top_offset = ldw_h + 50.0
    ring_h = float(shaft["ring_beam_height_mm"])
    transom_h = float(shaft["transom_height_mm"])

    car_cx = float(car["center_x_mm"])
    car_cz = float(car["center_z_mm"])
    car_w = float(car["width_mm"])
    car_d = float(car["depth_mm"])
    car_h = float(car["height_mm"])
    car_wall = float(car["wall_thickness_mm"])
    car_sling_h = float(car["roof_sling_height_mm"])

    cwt_cx = float(cwt["center_x_mm"])
    cwt_cz = float(cwt["center_z_mm"])
    cwt_w = float(cwt["width_mm"])
    cwt_d = float(cwt["depth_mm"])
    cwt_h = float(cwt["height_mm"])

    leaf_w = float(doors["leaf_width_mm"])
    leaf_h = float(doors["leaf_height_mm"])
    leaf_t = float(doors["leaf_thickness_mm"])
    door_clear_w = float(doors["clear_opening_width_mm"])
    door_closed_gap = float(doors["closed_half_gap_mm"])
    door_max_stroke = float(doors["max_leaf_stroke_mm"])
    car_door_z1, car_door_z2 = [float(v) for v in doors["car_door"]["z_range_mm"]]
    hall_door_z1, hall_door_z2 = [float(v) for v in doors["hall_doors"]["z_range_mm"]]
    hall_floors = [int(f) for f in doors["hall_doors"]["floors"]]
    hall_door_cx = float(doors["hall_doors"]["center_x_mm"])

    car_rails = rails["car_rails"]
    cwt_rails = rails["counterweight_rails"]
    car_rail_z1 = car_cz - float(car_rails["depth_z_mm"]) / 2.0
    car_rail_z2 = car_cz + float(car_rails["depth_z_mm"]) / 2.0
    cwt_rail_x1 = cwt_cx - float(cwt_rails["width_x_mm"]) / 2.0
    cwt_rail_x2 = cwt_cx + float(cwt_rails["width_x_mm"]) / 2.0

    tm_plane_z = float(tm["plane_z_mm"])
    ts = tm["traction_sheave"]
    ds = tm["deflector_sheave"]
    mh = tm["motor_housing"]
    ts_r = float(ts["radius_mm"])
    ts_t = float(ts["thickness_z_mm"])
    ts_ax_x = float(ts["axle_x_mm"])
    ts_ax_y = float(ts["axle_y_mm"])
    ts_z1, ts_z2 = tm_plane_z - ts_t / 2.0, tm_plane_z + ts_t / 2.0

    ds_r = float(ds["radius_mm"])
    ds_t = float(ds["thickness_z_mm"])
    ds_ax_x = float(ds["axle_x_mm"])
    ds_ax_y = float(ds["axle_y_mm"])
    ds_z1, ds_z2 = tm_plane_z - ds_t / 2.0, tm_plane_z + ds_t / 2.0

    ts_pitch_r = ts_r - ROPE_PITCH_OFFSET_MM
    ds_pitch_r = ds_r - ROPE_PITCH_OFFSET_MM
    car_rope_x = ts_ax_x - ts_pitch_r  # -166 mm (9 mm inside car centerline -175)
    cwt_rope_x = ds_ax_x + ds_pitch_r  # +841 mm (9 mm inside cwt centerline +850)
    car_rope_top_y = ts_ax_y - ROPE_END_CLEARANCE_MM  # 17048 mm
    cwt_rope_top_y = ds_ax_y - ROPE_END_CLEARANCE_MM  # 16648 mm

    return {
        "floors_count": floors_count,
        "floor_elevations_mm": floor_elevs,
        "travel_mm": travel_mm,
        "pit_top_y": pit_top_y,
        "pit_bot_y": pit_bot_y,
        "overhead_y": overhead_y,
        "deck_top_y": deck_top_y,
        "shaft": {
            "inner_x": (inner_x1, inner_x2),
            "inner_z": (inner_z1, inner_z2),
            "outer_x": (outer_x1, outer_x2),
            "outer_z": (outer_z1, outer_z2),
            "col_s": col_s,
            "ring_h": ring_h,
            "transom_h": transom_h,
            "ldw_cx": ldw_cx,
            "ldw_x": (ldw_x1, ldw_x2),
            "jamb_w": jamb_w,
            "jamb_top_offset": jamb_top_offset,
            "plaque_max_z": outer_z2 + max(PLAQUE_PROTRUSION_Z_MM, FIRE_BOX_PROTRUSION_Z_MM),
            "car_rope_slot_x": (car_cx - 80.0, car_cx + 80.0),
            "cwt_rope_slot_x": (cwt_cx - 80.0, cwt_cx + 80.0),
            "rope_slot_z": (tm_plane_z - 80.0, tm_plane_z + 80.0),
            "gov_rope_slot_x": (-1010.0, -910.0),
            "gov_rope_slot_z": (180.0, 500.0),
        },
        "car": {
            "cx": car_cx,
            "cz": car_cz,
            "w": car_w,
            "d": car_d,
            "h": car_h,
            "wall": car_wall,
            "floor_t": 60.0,
            "roof_t": 60.0,
            "sling_h": car_sling_h,
            "doorway_w": door_clear_w,
            "doorway_h": leaf_h,
            "shoe_left_ext": CAR_SHOE_LEFT_EXT_MM,
            "shoe_right_ext": CAR_SHOE_RIGHT_EXT_MM,
        },
        "counterweight": {
            "cx": cwt_cx,
            "cz": cwt_cz,
            "w": cwt_w,
            "d": cwt_d,
            "h": cwt_h,
            "shoe_z_ext": CWT_SHOE_Z_EXT_MM,
        },
        "doors": {
            "leaf_w": leaf_w,
            "leaf_h": leaf_h,
            "leaf_t": leaf_t,
            "closed_gap": door_closed_gap,
            "max_stroke": door_max_stroke,
            "car_z": (car_door_z1, car_door_z2),
            "car_rel_z": car_door_z1 - car_cz,
            "hall_z": (hall_door_z1, hall_door_z2),
            "hall_cx": hall_door_cx,
            "hall_floors": hall_floors,
        },
        "guide_rails": {
            "car_left_x": tuple(float(v) for v in car_rails["left_x_range_mm"]),
            "car_right_x": tuple(float(v) for v in car_rails["right_x_range_mm"]),
            "car_z": (car_rail_z1, car_rail_z2),
            "car_y": tuple(float(v) for v in car_rails["y_range_mm"]),
            "cwt_x": (cwt_rail_x1, cwt_rail_x2),
            "cwt_back_z": tuple(float(v) for v in cwt_rails["back_z_range_mm"]),
            "cwt_front_z": tuple(float(v) for v in cwt_rails["front_z_range_mm"]),
            "cwt_y": tuple(float(v) for v in cwt_rails["y_range_mm"]),
        },
        "traction": {
            "deck_top_y": float(tm["deck_top_y_mm"]),
            "plane_z": tm_plane_z,
            "sheave_r": ts_r,
            "sheave_root_r": ts_r - SHEAVE_GROOVE_ROOT_OFFSET_MM,
            "sheave_pitch_r": ts_pitch_r,
            "sheave_t": ts_t,
            "sheave_axle_x": ts_ax_x,
            "sheave_axle_y": ts_ax_y,
            "sheave_z": (ts_z1, ts_z2),
            "defl_r": ds_r,
            "defl_root_r": ds_r - SHEAVE_GROOVE_ROOT_OFFSET_MM,
            "defl_pitch_r": ds_pitch_r,
            "defl_t": ds_t,
            "defl_axle_x": ds_ax_x,
            "defl_axle_y": ds_ax_y,
            "defl_z": (ds_z1, ds_z2),
            "motor_x": tuple(float(v) for v in mh["x_range_mm"]),
            "motor_y": tuple(float(v) for v in mh["y_range_mm"]),
            "motor_z": tuple(float(v) for v in mh["z_range_mm"]),
        },
        "ropes": {
            "groove_local_zs": ROPE_GROOVE_LOCAL_ZS,
            "diameter_mm": ROPE_DIAMETER_MM,
            "radius_mm": ROPE_RADIUS_MM,
            "car_x": car_rope_x,
            "car_top_y": car_rope_top_y,
            "cwt_x": cwt_rope_x,
            "cwt_top_y": cwt_rope_top_y,
            "z_center": tm_plane_z,
            "end_clearance_mm": ROPE_END_CLEARANCE_MM,
        },
        "drivers": drivers,
    }


def compute_rope_lengths_mm(geom: dict[str, Any], car_y_mm: float) -> tuple[float, float]:
    """Compute exact (car_rope_len_mm, cwt_rope_len_mm) stopping 2 mm above hitch plates."""
    r = geom["ropes"]
    c = geom["car"]
    cwt = geom["counterweight"]
    cwt_y_mm = geom["travel_mm"] - car_y_mm
    car_top = car_y_mm + c["h"] + c["sling_h"]
    cwt_top = cwt_y_mm + cwt["h"]
    car_len = r["car_top_y"] - car_top - r["end_clearance_mm"]
    cwt_len = r["cwt_top_y"] - cwt_top - r["end_clearance_mm"]
    return (car_len, cwt_len)


def expected_world_bboxes(
    geom: dict[str, Any],
    car_y_mm: float,
    car_door_mm: float,
    active_hall_floor: int | None = None,
    hall_door_mm: float | None = None,
) -> dict[str, tuple[float, float, float, float, float, float]]:
    """Compute exact expected world AABBs [x1, y1, z1, x2, y2, z2] (mm) for pose auditing."""
    s = geom["shaft"]
    c = geom["car"]
    cwt = geom["counterweight"]
    d = geom["doors"]
    t = geom["traction"]
    r = geom["ropes"]

    cwt_y_mm = geom["travel_mm"] - car_y_mm
    closed = d["closed_gap"]
    h_open = closed if hall_door_mm is None else hall_door_mm
    car_rope_len, cwt_rope_len = compute_rope_lengths_mm(geom, car_y_mm)
    rope_z_min = r["z_center"] + min(r["groove_local_zs"]) - r["radius_mm"]
    rope_z_max = r["z_center"] + max(r["groove_local_zs"]) + r["radius_mm"]

    boxes: dict[str, tuple[float, float, float, float, float, float]] = {
        "ShaftFrame": (
            s["outer_x"][0], geom["pit_bot_y"], s["outer_z"][0],
            s["outer_x"][1], geom["deck_top_y"], s["plaque_max_z"],
        ),
        "TractionSheave": (
            t["sheave_axle_x"] - t["sheave_r"], t["sheave_axle_y"] - t["sheave_r"], t["sheave_z"][0],
            t["sheave_axle_x"] + t["sheave_r"], t["sheave_axle_y"] + t["sheave_r"], t["sheave_z"][1],
        ),
        "CarFrame": (
            c["cx"] - c["w"] / 2.0 - c["shoe_left_ext"], car_y_mm, c["cz"] - c["d"] / 2.0,
            c["cx"] + c["w"] / 2.0 + c["shoe_right_ext"], car_y_mm + c["h"] + c["sling_h"], c["cz"] + c["d"] / 2.0,
        ),
        "Counterweight": (
            cwt["cx"] - cwt["w"] / 2.0, cwt_y_mm, cwt["cz"] - cwt["d"] / 2.0 - cwt["shoe_z_ext"],
            cwt["cx"] + cwt["w"] / 2.0, cwt_y_mm + cwt["h"], cwt["cz"] + cwt["d"] / 2.0 + cwt["shoe_z_ext"],
        ),
        "CarDoorLeft": (
            c["cx"] - car_door_mm - d["leaf_w"], car_y_mm, d["car_z"][0],
            c["cx"] - car_door_mm, car_y_mm + d["leaf_h"], d["car_z"][1] + CAR_DOOR_VANE_EXT_Z_MM,
        ),
        "CarDoorRight": (
            c["cx"] + car_door_mm, car_y_mm, d["car_z"][0],
            c["cx"] + car_door_mm + d["leaf_w"], car_y_mm + d["leaf_h"], d["car_z"][1],
        ),
        "CarRopes": (
            r["car_x"] - r["radius_mm"], r["car_top_y"] - car_rope_len, rope_z_min,
            r["car_x"] + r["radius_mm"], r["car_top_y"], rope_z_max,
        ),
        "CwtRopes": (
            r["cwt_x"] - r["radius_mm"], r["cwt_top_y"] - cwt_rope_len, rope_z_min,
            r["cwt_x"] + r["radius_mm"], r["cwt_top_y"], rope_z_max,
        ),
    }
    for f in d["hall_floors"]:
        yf = geom["floor_elevations_mm"][f]
        gap = h_open if active_hall_floor == f else closed
        boxes[f"HallDoorLeft_F{f}"] = (
            d["hall_cx"] - gap - d["leaf_w"], yf, d["hall_z"][0] - HALL_DOOR_LOCK_EXT_Z_MM,
            d["hall_cx"] - gap, yf + d["leaf_h"], d["hall_z"][1],
        )
        boxes[f"HallDoorRight_F{f}"] = (
            d["hall_cx"] + gap, yf, d["hall_z"][0],
            d["hall_cx"] + gap + d["leaf_w"], yf + d["leaf_h"], d["hall_z"][1],
        )
    return boxes


# ---------------------------------------------------------------------------
# SolidWorks COM Helpers (ADR-0003 & solidworks-elevator-com skill)
# ---------------------------------------------------------------------------

def com_get(obj: Any, attr: str) -> Any:
    val = getattr(obj, attr)
    return val() if callable(val) else val


def get_feature_first_dim(feat: Any) -> Any:
    """Resolve the primary Dimension object of a Mate or Extrude feature safely under pywin32."""
    pythoncom, win32 = _import_com()
    disp_dim = None
    try:
        dispid = feat._oleobj_.GetIDsOfNames("GetFirstDisplayDimension")
        raw = feat._oleobj_.Invoke(dispid, 0, pythoncom.DISPATCH_METHOD, True)
        if raw is not None:
            disp_dim = win32.Dispatch(raw)
    except Exception:
        disp_dim = getattr(feat, "GetFirstDisplayDimension", None)
        if callable(disp_dim):
            disp_dim = disp_dim()
    if disp_dim is None:
        raise RuntimeError(f"GetFirstDisplayDimension returned None for feature {feat.Name}")
    dim = disp_dim.GetDimension2(0)
    if dim is None:
        raise RuntimeError(f"GetDimension2(0) returned None for feature {feat.Name}")
    return dim


def new_part_doc(sw_app: Any) -> Any:
    """Create a new GB part document with SketchManager.AddToDB=True to disable GUI auto-snapping."""
    m = sw_app.NewDocument(PART_TPL, 0, 0, 0)
    sm = m.SketchManager
    sm.AddToDB = True
    sm.DisplayWhenAdded = False
    return m


def make_null_dispatch() -> Any:
    pythoncom, win32 = _import_com()
    return win32.VARIANT(pythoncom.VT_DISPATCH, None)


def make_mat_variant(mat: tuple[float, ...]) -> Any:
    pythoncom, win32 = _import_com()
    return win32.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, [float(v) for v in mat])


def apply_part_color(model: Any, mat: tuple[float, ...]) -> None:
    """Apply RGB + transparency appearance to entire part document."""
    try:
        model.MaterialPropertyValues = make_mat_variant(mat)
    except Exception:
        try:
            model.MaterialPropertyValues = mat
        except Exception as exc:
            print(f"  [WARN] apply_part_color failed: {exc}")


def apply_body_color(body: Any, mat: tuple[float, ...]) -> None:
    """Apply RGB + transparency appearance to a specific SolidWorks Body2."""
    if body is None:
        return
    try:
        body.MaterialPropertyValues2 = make_mat_variant(mat)
    except Exception:
        try:
            body.MaterialPropertyValues2 = mat
        except Exception as exc:
            print(f"  [WARN] apply_body_color failed: {exc}")


def apply_color_to_new_bodies(model: Any, prev_names: set[str], mat: tuple[float, ...]) -> set[str]:
    """Color any newly created solid bodies since prev_names snapshot and return updated names."""
    bodies = model.GetBodies2(0, True) or []
    cur_names: set[str] = set()
    for b in bodies:
        bname = com_get(b, "Name")
        cur_names.add(bname)
        if bname not in prev_names:
            apply_body_color(b, mat)
    return cur_names


def snapshot_body_names(model: Any) -> set[str]:
    bodies = model.GetBodies2(0, True) or []
    return {com_get(b, "Name") for b in bodies}


def close_all_docs(sw_app: Any) -> None:
    while com_get(sw_app, "GetDocumentCount") > 0:
        d = sw_app.ActiveDoc
        if d is None:
            break
        sw_app.CloseDoc(com_get(d, "GetTitle"))


def get_ref_planes(model: Any) -> list[str]:
    """Return [Front, Top, Right] reference plane names regardless of UI locale."""
    planes: list[str] = []
    feat = model.FirstFeature
    while feat is not None:
        if com_get(feat, "GetTypeName2") == "RefPlane":
            planes.append(feat.Name)
            if len(planes) == 3:
                break
        feat = feat.GetNextFeature
    if len(planes) != 3:
        raise RuntimeError(f"Expected 3 RefPlanes, found {planes}")
    return planes


def select_plane(model: Any, plane_name: str, append: bool = False, mark: int = 0) -> bool:
    return bool(
        model.Extension.SelectByID2(
            plane_name, "PLANE", 0.0, 0.0, 0.0, append, mark, make_null_dispatch(), 0
        )
    )


def create_offset_ref_plane(model: Any, base_plane: str, offset_mm: float, name: str) -> Any:
    """Create a named reference plane offset from base_plane (supports negative offset via OptionFlip)."""
    model.ClearSelection2(True)
    if not select_plane(model, base_plane, False, 0):
        raise RuntimeError(f"Failed to select base plane {base_plane} for {name}")
    constraint = SW_REFPLANE_DISTANCE if offset_mm >= 0.0 else (SW_REFPLANE_DISTANCE | SW_REFPLANE_OPTION_FLIP)
    plane = model.FeatureManager.InsertRefPlane(constraint, abs(offset_mm) / 1000.0, 0, 0.0, 0, 0.0)
    if plane is None:
        raise RuntimeError(f"InsertRefPlane failed for {name} (offset={offset_mm} mm)")
    plane.Name = name
    return plane


def extrude_box_on_top_plane(
    model: Any,
    top_plane: str,
    x1_mm: float,
    z1_mm: float,
    x2_mm: float,
    z2_mm: float,
    y_start_mm: float,
    y_end_mm: float,
    merge: bool = True,
) -> Any:
    """Extrude axis-aligned box in mm coords using Top Plane (Y=0) with start offset."""
    height_mm = y_end_mm - y_start_mm
    if height_mm <= 0:
        raise ValueError(f"Invalid Y range: [{y_start_mm}, {y_end_mm}]")
    model.ClearSelection2(True)
    select_plane(model, top_plane, False, 0)
    sm = model.SketchManager
    sm.InsertSketch(True)
    sm.CreateCornerRectangle(
        x1_mm / 1000.0, -z2_mm / 1000.0, 0.0,
        x2_mm / 1000.0, -z1_mm / 1000.0, 0.0,
    )
    sm.InsertSketch(True)

    if abs(y_start_mm) < 1e-6:
        start_cond, start_off, flip_start = 0, 0.0, False
    else:
        start_cond = 3
        start_off = abs(y_start_mm) / 1000.0
        flip_start = y_start_mm < 0.0

    return model.FeatureManager.FeatureExtrusion3(
        True, False, False, 0, 0, height_mm / 1000.0, 0.0,
        False, False, False, False, 0.0, 0.0,
        False, False, False, False,
        merge, True, True,
        start_cond, start_off, flip_start,
    )


def extrude_cut_box_on_top_plane(
    model: Any,
    top_plane: str,
    x1_mm: float,
    z1_mm: float,
    x2_mm: float,
    z2_mm: float,
    y_start_mm: float,
    y_end_mm: float,
) -> Any:
    """Cut rectangular vertical opening spanning [y_start_mm, y_end_mm] via MidPlane from Top Plane."""
    height_mm = y_end_mm - y_start_mm
    y_mid_mm = (y_start_mm + y_end_mm) / 2.0
    model.ClearSelection2(True)
    select_plane(model, top_plane, False, 0)
    sm = model.SketchManager
    sm.InsertSketch(True)
    sm.CreateCornerRectangle(
        x1_mm / 1000.0, -z2_mm / 1000.0, 0.0,
        x2_mm / 1000.0, -z1_mm / 1000.0, 0.0,
    )
    sm.InsertSketch(True)
    start_cond = 3 if abs(y_mid_mm) > 1e-6 else 0
    start_off = abs(y_mid_mm) / 1000.0
    flip_start = y_mid_mm < 0.0
    # T1=6 (swEndCondMidPlane) cuts symmetrically +/-height/2 from y_mid_mm regardless of normal sign
    return model.FeatureManager.FeatureCut4(
        True, False, False,
        6, 0, height_mm / 1000.0, 0.0,
        False, False, False, False, 0.0, 0.0,
        False, False, False, False,
        False, True, True, True, True, False,
        start_cond, start_off, flip_start, False,
    )


def extrude_polygon_on_top_plane(
    model: Any,
    top_plane: str,
    pts_xz_mm: list[tuple[float, float]],
    y_start_mm: float,
    y_end_mm: float,
    merge: bool = False,
) -> Any:
    """Extrude closed polygon in (X, Z) mm coordinates along +Y from Top Plane."""
    height_mm = y_end_mm - y_start_mm
    model.ClearSelection2(True)
    select_plane(model, top_plane, False, 0)
    sm = model.SketchManager
    sm.InsertSketch(True)
    n = len(pts_xz_mm)
    for i in range(n):
        x1, z1 = pts_xz_mm[i]
        x2, z2 = pts_xz_mm[(i + 1) % n]
        sm.CreateLine(x1 / 1000.0, -z1 / 1000.0, 0.0, x2 / 1000.0, -z2 / 1000.0, 0.0)
    sm.InsertSketch(True)

    start_cond = 3 if abs(y_start_mm) > 1e-6 else 0
    start_off = abs(y_start_mm) / 1000.0
    flip_start = y_start_mm < 0.0
    return model.FeatureManager.FeatureExtrusion3(
        True, False, False, 0, 0, height_mm / 1000.0, 0.0,
        False, False, False, False, 0.0, 0.0,
        False, False, False, False,
        merge, True, True,
        start_cond, start_off, flip_start,
    )


def extrude_cylinder_on_top_plane(
    model: Any,
    top_plane: str,
    cx_mm: float,
    cz_mm: float,
    radius_mm: float,
    y_start_mm: float,
    y_end_mm: float,
    merge: bool = True,
) -> Any:
    """Extrude vertical cylinder along +Y from Top Plane."""
    height_mm = y_end_mm - y_start_mm
    model.ClearSelection2(True)
    select_plane(model, top_plane, False, 0)
    sm = model.SketchManager
    sm.InsertSketch(True)
    sm.CreateCircleByRadius(cx_mm / 1000.0, -cz_mm / 1000.0, 0.0, radius_mm / 1000.0)
    sm.InsertSketch(True)
    start_cond = 3 if abs(y_start_mm) > 1e-6 else 0
    start_off = abs(y_start_mm) / 1000.0
    flip_start = y_start_mm < 0.0
    return model.FeatureManager.FeatureExtrusion3(
        True, False, False, 0, 0, height_mm / 1000.0, 0.0,
        False, False, False, False, 0.0, 0.0,
        False, False, False, False,
        merge, True, True,
        start_cond, start_off, flip_start,
    )


def extrude_box_on_front_plane(
    model: Any,
    front_plane: str,
    x1_mm: float,
    y1_mm: float,
    x2_mm: float,
    y2_mm: float,
    z_start_mm: float,
    z_end_mm: float,
    merge: bool = True,
) -> Any:
    """Extrude axis-aligned box along +Z from Front Plane (Z=0)."""
    depth_mm = z_end_mm - z_start_mm
    if depth_mm <= 0:
        raise ValueError(f"Invalid Z range: [{z_start_mm}, {z_end_mm}]")
    model.ClearSelection2(True)
    select_plane(model, front_plane, False, 0)
    sm = model.SketchManager
    sm.InsertSketch(True)
    sm.CreateCornerRectangle(
        x1_mm / 1000.0, y1_mm / 1000.0, 0.0,
        x2_mm / 1000.0, y2_mm / 1000.0, 0.0,
    )
    sm.InsertSketch(True)
    start_cond = 3 if abs(z_start_mm) > 1e-6 else 0
    start_off = abs(z_start_mm) / 1000.0
    flip_start = z_start_mm < 0.0
    return model.FeatureManager.FeatureExtrusion3(
        True, False, False, 0, 0, depth_mm / 1000.0, 0.0,
        False, False, False, False, 0.0, 0.0,
        False, False, False, False,
        merge, True, True,
        start_cond, start_off, flip_start,
    )


def extrude_polygon_on_front_plane(
    model: Any,
    front_plane: str,
    pts_xy_mm: list[tuple[float, float]],
    z_start_mm: float,
    z_end_mm: float,
    merge: bool = False,
) -> Any:
    """Extrude closed polygon in (X, Y) mm coordinates along +Z from Front Plane."""
    depth_mm = z_end_mm - z_start_mm
    model.ClearSelection2(True)
    select_plane(model, front_plane, False, 0)
    sm = model.SketchManager
    sm.InsertSketch(True)
    n = len(pts_xy_mm)
    for i in range(n):
        x1, y1 = pts_xy_mm[i]
        x2, y2 = pts_xy_mm[(i + 1) % n]
        sm.CreateLine(x1 / 1000.0, y1 / 1000.0, 0.0, x2 / 1000.0, y2 / 1000.0, 0.0)
    sm.InsertSketch(True)
    start_cond = 3 if abs(z_start_mm) > 1e-6 else 0
    start_off = abs(z_start_mm) / 1000.0
    flip_start = z_start_mm < 0.0
    return model.FeatureManager.FeatureExtrusion3(
        True, False, False, 0, 0, depth_mm / 1000.0, 0.0,
        False, False, False, False, 0.0, 0.0,
        False, False, False, False,
        merge, True, True,
        start_cond, start_off, flip_start,
    )


def extrude_cylinder_on_right_plane(
    model: Any,
    right_plane: str,
    cy_mm: float,
    cz_mm: float,
    radius_mm: float,
    x_start_mm: float,
    x_end_mm: float,
    merge: bool = False,
) -> Any:
    """Extrude cylinder along +X from Right Plane (X=0; sketch X = -model Z, sketch Y = +model Y)."""
    length_mm = x_end_mm - x_start_mm
    if length_mm <= 0:
        raise ValueError(f"Invalid X range: [{x_start_mm}, {x_end_mm}]")
    model.ClearSelection2(True)
    select_plane(model, right_plane, False, 0)
    sm = model.SketchManager
    sm.InsertSketch(True)
    sm.CreateCircleByRadius(-cz_mm / 1000.0, cy_mm / 1000.0, 0.0, radius_mm / 1000.0)
    sm.InsertSketch(True)
    start_cond = 3 if abs(x_start_mm) > 1e-6 else 0
    start_off = abs(x_start_mm) / 1000.0
    flip_start = x_start_mm < 0.0
    return model.FeatureManager.FeatureExtrusion3(
        True, False, False, 0, 0, length_mm / 1000.0, 0.0,
        False, False, False, False, 0.0, 0.0,
        False, False, False, False,
        merge, True, True,
        start_cond, start_off, flip_start,
    )


def extrude_cut_rect_on_front_plane(
    model: Any,
    front_plane: str,
    x1_mm: float,
    y1_mm: float,
    x2_mm: float,
    y2_mm: float,
    z_start_mm: float,
    z_end_mm: float,
) -> Any:
    """Cut rectangular opening spanning [z_start_mm, z_end_mm] via MidPlane from Front Plane."""
    depth_mm = z_end_mm - z_start_mm
    z_mid_mm = (z_start_mm + z_end_mm) / 2.0
    model.ClearSelection2(True)
    select_plane(model, front_plane, False, 0)
    sm = model.SketchManager
    sm.InsertSketch(True)
    sm.CreateCornerRectangle(
        x1_mm / 1000.0, y1_mm / 1000.0, 0.0,
        x2_mm / 1000.0, y2_mm / 1000.0, 0.0,
    )
    sm.InsertSketch(True)
    start_cond = 3 if abs(z_mid_mm) > 1e-6 else 0
    start_off = abs(z_mid_mm) / 1000.0
    flip_start = z_mid_mm < 0.0
    # T1=6 (swEndCondMidPlane) cuts symmetrically +/-depth/2 from z_mid_mm regardless of normal sign
    return model.FeatureManager.FeatureCut4(
        True, False, False,
        6, 0,
        depth_mm / 1000.0, 0.0,
        False, False, False, False, 0.0, 0.0,
        False, False, False, False,
        False, True, True, True, True, False,
        start_cond, start_off, flip_start, False,
    )


def extrude_cylinder_on_front_plane(
    model: Any,
    front_plane: str,
    cx_mm: float,
    cy_mm: float,
    radius_mm: float,
    z_start_mm: float,
    z_end_mm: float,
    merge: bool = False,
) -> Any:
    """Extrude cylinder along +Z from Front Plane (Z=0) spanning [z_start_mm, z_end_mm]."""
    depth_mm = z_end_mm - z_start_mm
    if depth_mm <= 0:
        raise ValueError(f"Invalid Z range: [{z_start_mm}, {z_end_mm}]")
    model.ClearSelection2(True)
    select_plane(model, front_plane, False, 0)
    sm = model.SketchManager
    sm.InsertSketch(True)
    sm.CreateCircleByRadius(cx_mm / 1000.0, cy_mm / 1000.0, 0.0, radius_mm / 1000.0)
    sm.InsertSketch(True)
    start_cond = 3 if abs(z_start_mm) > 1e-6 else 0
    start_off = abs(z_start_mm) / 1000.0
    flip_start = z_start_mm < 0.0
    return model.FeatureManager.FeatureExtrusion3(
        True, False, False, 0, 0, depth_mm / 1000.0, 0.0,
        False, False, False, False, 0.0, 0.0,
        False, False, False, False,
        merge, True, True,
        start_cond, start_off, flip_start,
    )


def extrude_polygon_on_front_plane(
    model: Any,
    front_plane: str,
    pts_xy_mm: list[tuple[float, float]],
    z_start_mm: float,
    z_end_mm: float,
    merge: bool = False,
) -> Any:
    """Extrude closed polygon in (X, Y) mm coordinates along +Z from Front Plane."""
    depth_mm = z_end_mm - z_start_mm
    model.ClearSelection2(True)
    select_plane(model, front_plane, False, 0)
    sm = model.SketchManager
    sm.InsertSketch(True)
    n = len(pts_xy_mm)
    for i in range(n):
        x1, y1 = pts_xy_mm[i]
        x2, y2 = pts_xy_mm[(i + 1) % n]
        sm.CreateLine(x1 / 1000.0, y1 / 1000.0, 0.0, x2 / 1000.0, y2 / 1000.0, 0.0)
    sm.InsertSketch(True)
    start_cond = 3 if abs(z_start_mm) > 1e-6 else 0
    start_off = abs(z_start_mm) / 1000.0
    flip_start = z_start_mm < 0.0
    return model.FeatureManager.FeatureExtrusion3(
        True, False, False, 0, 0, depth_mm / 1000.0, 0.0,
        False, False, False, False, 0.0, 0.0,
        False, False, False, False,
        merge, True, True,
        start_cond, start_off, flip_start,
    )


def extrude_cylinder_on_right_plane(
    model: Any,
    right_plane: str,
    cy_mm: float,
    cz_mm: float,
    radius_mm: float,
    x_start_mm: float,
    x_end_mm: float,
    merge: bool = False,
) -> Any:
    """Extrude cylinder along +X from Right Plane (X=0; sketch X = -model Z, sketch Y = +model Y)."""
    length_mm = x_end_mm - x_start_mm
    if length_mm <= 0:
        raise ValueError(f"Invalid X range: [{x_start_mm}, {x_end_mm}]")
    model.ClearSelection2(True)
    select_plane(model, right_plane, False, 0)
    sm = model.SketchManager
    sm.InsertSketch(True)
    sm.CreateCircleByRadius(-cz_mm / 1000.0, cy_mm / 1000.0, 0.0, radius_mm / 1000.0)
    sm.InsertSketch(True)
    start_cond = 3 if abs(x_start_mm) > 1e-6 else 0
    start_off = abs(x_start_mm) / 1000.0
    flip_start = x_start_mm < 0.0
    return model.FeatureManager.FeatureExtrusion3(
        True, False, False, 0, 0, length_mm / 1000.0, 0.0,
        False, False, False, False, 0.0, 0.0,
        False, False, False, False,
        merge, True, True,
        start_cond, start_off, flip_start,
    )


def extrude_hollow_ring_on_top_plane(
    model: Any,
    top_plane: str,
    ox1: float, oz1: float, ox2: float, oz2: float,
    ix1: float, iz1: float, ix2: float, iz2: float,
    y_start_mm: float,
    y_end_mm: float,
    merge: bool = True,
) -> Any:
    """Extrude hollow rectangular ring on Top Plane."""
    height_mm = y_end_mm - y_start_mm
    model.ClearSelection2(True)
    select_plane(model, top_plane, False, 0)
    sm = model.SketchManager
    sm.InsertSketch(True)
    sm.CreateCornerRectangle(ox1 / 1000.0, -oz2 / 1000.0, 0.0, ox2 / 1000.0, -oz1 / 1000.0, 0.0)
    sm.CreateCornerRectangle(ix1 / 1000.0, -iz2 / 1000.0, 0.0, ix2 / 1000.0, -iz1 / 1000.0, 0.0)
    sm.InsertSketch(True)
    start_cond = 3 if abs(y_start_mm) > 1e-6 else 0
    start_off = abs(y_start_mm) / 1000.0
    flip_start = y_start_mm < 0.0
    return model.FeatureManager.FeatureExtrusion3(
        True, False, False, 0, 0, height_mm / 1000.0, 0.0,
        False, False, False, False, 0.0, 0.0,
        False, False, False, False, merge, True, True,
        start_cond, start_off, flip_start,
    )


def extrude_rects_on_front_plane(
    model: Any,
    front_plane: str,
    rects_xy_mm: list[tuple[float, float, float, float]],
    z_start_mm: float,
    z_end_mm: float,
    merge: bool = False,
) -> Any:
    """Extrude multiple non-overlapping rectangles in one sketch along +Z from Front Plane."""
    depth_mm = z_end_mm - z_start_mm
    model.ClearSelection2(True)
    select_plane(model, front_plane, False, 0)
    sm = model.SketchManager
    sm.InsertSketch(True)
    for x1, y1, x2, y2 in rects_xy_mm:
        sm.CreateCornerRectangle(x1 / 1000.0, y1 / 1000.0, 0.0, x2 / 1000.0, y2 / 1000.0, 0.0)
    sm.InsertSketch(True)
    start_cond = 3 if abs(z_start_mm) > 1e-6 else 0
    start_off = abs(z_start_mm) / 1000.0
    flip_start = z_start_mm < 0.0
    return model.FeatureManager.FeatureExtrusion3(
        True, False, False, 0, 0, depth_mm / 1000.0, 0.0,
        False, False, False, False, 0.0, 0.0,
        False, False, False, False,
        merge, True, True,
        start_cond, start_off, flip_start,
    )


def extrude_polygon_on_front_plane(
    model: Any,
    front_plane: str,
    pts_xy_mm: list[tuple[float, float]],
    z_start_mm: float,
    z_end_mm: float,
    merge: bool = False,
) -> Any:
    """Extrude closed polygon in (X, Y) mm coordinates along +Z from Front Plane."""
    depth_mm = z_end_mm - z_start_mm
    model.ClearSelection2(True)
    select_plane(model, front_plane, False, 0)
    sm = model.SketchManager
    sm.InsertSketch(True)
    n = len(pts_xy_mm)
    for i in range(n):
        x1, y1 = pts_xy_mm[i]
        x2, y2 = pts_xy_mm[(i + 1) % n]
        sm.CreateLine(x1 / 1000.0, y1 / 1000.0, 0.0, x2 / 1000.0, y2 / 1000.0, 0.0)
    sm.InsertSketch(True)
    start_cond = 3 if abs(z_start_mm) > 1e-6 else 0
    start_off = abs(z_start_mm) / 1000.0
    flip_start = z_start_mm < 0.0
    return model.FeatureManager.FeatureExtrusion3(
        True, False, False, 0, 0, depth_mm / 1000.0, 0.0,
        False, False, False, False, 0.0, 0.0,
        False, False, False, False,
        merge, True, True,
        start_cond, start_off, flip_start,
    )


def extrude_cylinder_on_right_plane(
    model: Any,
    right_plane: str,
    cy_mm: float,
    cz_mm: float,
    radius_mm: float,
    x_start_mm: float,
    x_end_mm: float,
    merge: bool = False,
) -> Any:
    """Extrude cylinder along +X from Right Plane (X=0; sketch X = -model Z, sketch Y = +model Y)."""
    length_mm = x_end_mm - x_start_mm
    if length_mm <= 0:
        raise ValueError(f"Invalid X range: [{x_start_mm}, {x_end_mm}]")
    model.ClearSelection2(True)
    select_plane(model, right_plane, False, 0)
    sm = model.SketchManager
    sm.InsertSketch(True)
    sm.CreateCircleByRadius(-cz_mm / 1000.0, cy_mm / 1000.0, 0.0, radius_mm / 1000.0)
    sm.InsertSketch(True)
    start_cond = 3 if abs(x_start_mm) > 1e-6 else 0
    start_off = abs(x_start_mm) / 1000.0
    flip_start = x_start_mm < 0.0
    return model.FeatureManager.FeatureExtrusion3(
        True, False, False, 0, 0, length_mm / 1000.0, 0.0,
        False, False, False, False, 0.0, 0.0,
        False, False, False, False,
        merge, True, True,
        start_cond, start_off, flip_start,
    )


def _seven_seg_glyph_rects(char: str, x0: float, y0: float, w: float, h: float, t: float) -> list[tuple[float, float, float, float]]:
    """Return disjoint 7-segment rectangular bars for crisp relief digits '1'..'5' and 'F'."""
    g = 2.0  # tiny gap so rectangles stay cleanly disjoint inside one sketch
    ym = y0 + (h - t) / 2.0
    segs = {
        "a": (x0 + t + g, y0 + h - t, x0 + w - t - g, y0 + h),         # top
        "d": (x0 + t + g, y0, x0 + w - t - g, y0 + t),                 # bottom
        "g": (x0 + t + g, ym, x0 + w - t - g, ym + t),                 # middle
        "f": (x0, ym + t + g, x0 + t, y0 + h),                         # top-left
        "e": (x0, y0, x0 + t, ym - g),                                 # bottom-left
        "b": (x0 + w - t, ym + t + g, x0 + w, y0 + h),                 # top-right
        "c": (x0 + w - t, y0, x0 + w, ym - g),                         # bottom-right
    }
    glyph_map = {
        "1": ["b", "c"],
        "2": ["a", "b", "g", "e", "d"],
        "3": ["a", "b", "g", "c", "d"],
        "4": ["f", "g", "b", "c"],
        "5": ["a", "f", "g", "c", "d"],
        "F": ["a", "f", "g", "e"],
    }
    return [segs[k] for k in glyph_map[char]]


def verify_and_save_part(sw_app: Any, model: Any, filename: str) -> dict[str, Any]:
    model.ForceRebuild3(False)
    bodies = model.GetBodies2(0, True)
    body_count = len(bodies) if bodies else 0
    overall = [1e9, 1e9, 1e9, -1e9, -1e9, -1e9]
    if bodies:
        for b in bodies:
            bb = com_get(b, "GetBodyBox")
            for i in range(3):
                overall[i] = min(overall[i], bb[i] * 1000.0)
                overall[i + 3] = max(overall[i + 3], bb[i + 3] * 1000.0)
        bbox_mm = [round(v, 2) for v in overall]
        dims_mm = [round(overall[i + 3] - overall[i], 2) for i in range(3)]
    else:
        bbox_mm, dims_mm = [], []
    path = os.path.join(PARTS_DIR, filename)
    err = model.SaveAs3(path, 0, 1)
    sw_app.CloseDoc(com_get(model, "GetTitle"))
    print(f"[PART] {filename:24s}: bodies={body_count:2d}, dims_mm={dims_mm}, bbox_mm={bbox_mm}, save_err={err}")
    return {"file": filename, "bodies": body_count, "dims_mm": dims_mm, "bbox_mm": bbox_mm, "save_err": err}


# ---------------------------------------------------------------------------
# 13 Parametric 1:1 Part Builders (derived from specs/dimensions.yaml)
# ---------------------------------------------------------------------------

def build_shaft_frame(sw_app: Any, geom: dict[str, Any]) -> dict[str, Any]:
    """Open steel shaft skeleton + rope slots + landing sills/headers + 1F-5F plaques."""
    s = geom["shaft"]
    ox1, ox2 = s["outer_x"]
    oz1, oz2 = s["outer_z"]
    ix1, ix2 = s["inner_x"]
    iz1, iz2 = s["inner_z"]
    pit_bot, pit_top = geom["pit_bot_y"], geom["pit_top_y"]
    oh_y, deck_top = geom["overhead_y"], geom["deck_top_y"]

    m = new_part_doc(sw_app)
    front_p, top_p, right_p = get_ref_planes(m)
    apply_part_color(m, MAT_SHAFT_STEEL)

    # 1. Pit floor slab & machine-room deck slab
    extrude_box_on_top_plane(m, top_p, ox1, oz1, ox2, oz2, pit_bot, pit_top, merge=True)
    extrude_box_on_top_plane(m, top_p, ox1, oz1, ox2, oz2, oh_y, deck_top, merge=True)

    # 1b. Machine-room deck rope pass-through slots (CarRopes, CwtRopes & Overspeed Governor ropes)
    rz1, rz2 = s["rope_slot_z"]
    cx1, cx2 = s["car_rope_slot_x"]
    wx1, wx2 = s["cwt_rope_slot_x"]
    gx1, gx2 = s["gov_rope_slot_x"]
    gz1, gz2 = s["gov_rope_slot_z"]
    extrude_cut_box_on_top_plane(m, top_p, cx1, rz1, cx2, rz2, oh_y - 10.0, deck_top + 10.0)
    extrude_cut_box_on_top_plane(m, top_p, wx1, rz1, wx2, rz2, oh_y - 10.0, deck_top + 10.0)
    extrude_cut_box_on_top_plane(m, top_p, gx1, gz1, gx2, gz2, oh_y - 10.0, deck_top + 10.0)

    # 2. Four corner steel columns spanning pit to machine-room slab
    for x1, x2 in [(ox1, ix1), (ix2, ox2)]:
        for z1, z2 in [(oz1, iz1), (iz2, oz2)]:
            extrude_box_on_top_plane(m, top_p, x1, z1, x2, z2, pit_top, oh_y, merge=True)

    # 3. Five floor perimeter ring beams, door frames, landing sills & hall-door header boxes
    ldw_x1, ldw_x2 = s["ldw_x"]
    jamb_w = s["jamb_w"]
    jamb_top = s["jamb_top_offset"]
    ring_h = s["ring_h"]
    transom_h = s["transom_h"]
    d = geom["doors"]
    # Sill & header span clear door travel [-1095, +735], clear of car door (Z<=710) by 95 mm
    sill_x1 = max(ix1 + 5.0, d["hall_cx"] - d["max_stroke"] - d["leaf_w"] - 20.0)
    sill_x2 = min(ix2 - 5.0, d["hall_cx"] + d["max_stroke"] + d["leaf_w"] + 10.0)
    sill_z1 = d["hall_z"][0] - 15.0  # 805 mm

    for f in range(1, geom["floors_count"] + 1):
        yf = geom["floor_elevations_mm"][f]
        extrude_hollow_ring_on_top_plane(
            m, top_p,
            ox1, oz1, ox2, oz2,
            ix1, iz1, ix2, iz2,
            yf - ring_h, yf, merge=True,
        )
        # Transom & jambs
        extrude_box_on_top_plane(m, top_p, ix1, iz2, ix2, oz2, yf + jamb_top, yf + jamb_top + transom_h, merge=True)
        extrude_box_on_top_plane(m, top_p, ldw_x1 - jamb_w, iz2, ldw_x1, oz2, yf, yf + jamb_top, merge=True)
        extrude_box_on_top_plane(m, top_p, ldw_x2, iz2, ldw_x2 + jamb_w, oz2, yf, yf + jamb_top, merge=True)
        # Landing sill (2 mm below hall door bottom Y=yf) & hall-door header rail box (5 mm above Y=yf+2100)
        extrude_box_on_top_plane(m, top_p, sill_x1, sill_z1, sill_x2, iz2 + 5.0, yf - 45.0, yf - 2.0, merge=True)
        extrude_box_on_top_plane(
            m, top_p,
            sill_x1, sill_z1 + 5.0, sill_x2, iz2 + 5.0,
            yf + d["leaf_h"] + 5.0, yf + jamb_top + 110.0,
            merge=True,
        )

    # 4. 1F-5F embossed floor indicator plaques on front of each transom (distinct dark & amber bodies)
    plaque_cx = s["ldw_cx"]
    prev = snapshot_body_names(m)
    plaque_rects = []
    digit_rects = []
    for f in range(1, geom["floors_count"] + 1):
        yf = geom["floor_elevations_mm"][f]
        py1 = yf + jamb_top + 15.0
        py2 = yf + jamb_top + transom_h - 15.0  # 120 mm tall
        plaque_rects.append((plaque_cx - 160.0, py1, plaque_cx + 160.0, py2))
        digit_rects.extend(_seven_seg_glyph_rects(str(f), plaque_cx - 72.0, py1 + 16.0, 56.0, 88.0, 12.0))
        digit_rects.extend(_seven_seg_glyph_rects("F", plaque_cx + 16.0, py1 + 16.0, 56.0, 88.0, 12.0))

    extrude_rects_on_front_plane(m, front_p, plaque_rects, oz2, oz2 + 22.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_PLAQUE_BG)
    extrude_rects_on_front_plane(m, front_p, digit_rects, oz2 + 22.0, oz2 + PLAQUE_PROTRUSION_Z_MM, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_PLAQUE_DIGIT)

    # 4b. 5-Floor Landing Operating Panels (LOP) on right door jamb front (Z >= 1000)
    #     Strictly matches PLC boundary rules: 1F UP only, 2F-4F UP+DOWN, 5F DOWN only
    lop_x1, lop_x2 = ldw_x2 + 2.0, ldw_x2 + jamb_w - 2.0  # [277, 353] (76 mm wide on 80 mm jamb)
    lop_cx = (lop_x1 + lop_x2) / 2.0  # 315 mm
    lop_plates = []
    lop_lens = []
    btn_centers: list[tuple[float, float, str]] = []
    for f in range(1, geom["floors_count"] + 1):
        yf = geom["floor_elevations_mm"][f]
        lop_plates.append((lop_x1, yf + 1020.0, lop_x2, yf + 1340.0))
        lop_lens.append((lop_x1 + 10.0, yf + 1265.0, lop_x2 - 10.0, yf + 1322.0))
        if f == 1:
            btn_centers.append((lop_cx, yf + 1150.0, "UP"))
        elif f == geom["floors_count"]:
            btn_centers.append((lop_cx, yf + 1150.0, "DOWN"))
        else:
            btn_centers.append((lop_cx, yf + 1195.0, "UP"))
            btn_centers.append((lop_cx, yf + 1105.0, "DOWN"))

    extrude_rects_on_front_plane(m, front_p, lop_plates, oz2, oz2 + 16.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_CAR_STAINLESS)
    extrude_rects_on_front_plane(m, front_p, lop_lens, oz2 + 16.0, oz2 + 20.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_PLAQUE_BG)
    for bx, by, _ in btn_centers:
        extrude_cylinder_on_front_plane(m, front_p, bx, by, 21.0, oz2 + 16.0, oz2 + 22.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_PLAQUE_DIGIT)
    for bx, by, direction in btn_centers:
        if direction == "UP":
            tri = [(bx, by + 13.0), (bx - 12.0, by - 9.0), (bx + 12.0, by - 9.0)]
        else:
            tri = [(bx, by - 13.0), (bx - 12.0, by + 9.0), (bx + 12.0, by + 9.0)]
        extrude_polygon_on_front_plane(m, front_p, tri, oz2 + 22.0, oz2 + 28.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_CAR_STAINLESS)

    # 4c. 1F Fire Recall Switch Box (Cmd.FireRecall) above 1F LOP with protective glass cover
    f1_y = geom["floor_elevations_mm"][1]
    extrude_box_on_front_plane(m, front_p, ldw_x2, f1_y + 1420.0, ldw_x2 + 90.0, f1_y + 1570.0, oz2, oz2 + 36.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_FIRE_RED)
    extrude_cylinder_on_front_plane(m, front_p, ldw_x2 + 45.0, f1_y + 1495.0, 16.0, oz2 + 30.0, oz2 + 39.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_RUBBER_DARK)
    extrude_box_on_front_plane(
        m, front_p,
        ldw_x2 + 8.0, f1_y + 1428.0, ldw_x2 + 82.0, f1_y + 1562.0,
        oz2 + 39.0, oz2 + FIRE_BOX_PROTRUSION_Z_MM, merge=False,
    )
    prev = apply_color_to_new_bodies(m, prev, MAT_GLASS_BLUE)

    # 4d. Pit Emergency Stop Station on inner face of front-left column (clear of car/doors/buffers)
    extrude_box_on_top_plane(m, top_p, ix1, 790.0, ix1 + 38.0, 885.0, -650.0, -490.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_SAFETY_YELLOW)
    extrude_cylinder_on_right_plane(m, right_p, -570.0, 837.5, 22.0, ix1 + 38.0, ix1 + 60.0, merge=False)
    apply_color_to_new_bodies(m, prev, MAT_FIRE_RED)

    # 5. Static Landing_Center_X plane (X = landing_doorway.center_x_mm) for decoupled hall door mates
    create_offset_ref_plane(m, right_p, s["ldw_cx"], "Landing_Center_X")

    return verify_and_save_part(sw_app, m, "ShaftFrame.SLDPRT")


def build_pit_buffers(sw_app: Any, geom: dict[str, Any]) -> dict[str, Any]:
    """Car & counterweight pit spring buffers on pit slab (Y=-1500..-200, 200 mm runby clearance)."""
    pit_y = geom["pit_top_y"]  # -1500
    car_cx, car_cz = geom["car"]["cx"], geom["car"]["cz"]
    cwt_cx, cwt_cz = geom["counterweight"]["cx"], geom["counterweight"]["cz"]

    m = new_part_doc(sw_app)
    _, top_p, right_p = get_ref_planes(m)
    apply_part_color(m, MAT_SAFETY_YELLOW)

    # Car pit buffer: pedestal + stacked spring coils + dark rubber impact cap
    extrude_box_on_top_plane(m, top_p, car_cx - 150.0, car_cz - 150.0, car_cx + 150.0, car_cz + 150.0, pit_y, pit_y + 40.0, merge=True)
    extrude_cylinder_on_top_plane(m, top_p, car_cx, car_cz, 85.0, pit_y + 40.0, pit_y + 620.0, merge=True)
    extrude_cylinder_on_top_plane(m, top_p, car_cx, car_cz, 60.0, pit_y + 620.0, pit_y + 1250.0, merge=True)
    for k in range(5):
        y0 = pit_y + 660.0 + k * 115.0
        extrude_cylinder_on_top_plane(m, top_p, car_cx, car_cz, 110.0, y0, y0 + 55.0, merge=True)

    # Counterweight pit buffer: compact spring buffer
    extrude_box_on_top_plane(m, top_p, cwt_cx - 105.0, cwt_cz - 110.0, cwt_cx + 105.0, cwt_cz + 110.0, pit_y, pit_y + 40.0, merge=False)
    extrude_cylinder_on_top_plane(m, top_p, cwt_cx, cwt_cz, 65.0, pit_y + 40.0, pit_y + 640.0, merge=True)
    extrude_cylinder_on_top_plane(m, top_p, cwt_cx, cwt_cz, 48.0, pit_y + 640.0, pit_y + 1250.0, merge=True)
    for k in range(5):
        y0 = pit_y + 680.0 + k * 110.0
        extrude_cylinder_on_top_plane(m, top_p, cwt_cx, cwt_cz, 85.0, y0, y0 + 50.0, merge=True)

    # Dark rubber striker caps on both buffers (top at Y = -200 mm -> 200 mm below 1F Car / 5F CWT)
    prev = snapshot_body_names(m)
    extrude_cylinder_on_top_plane(m, top_p, car_cx, car_cz, 120.0, pit_y + 1250.0, -200.0, merge=False)
    extrude_cylinder_on_top_plane(m, top_p, cwt_cx, cwt_cz, 92.0, pit_y + 1250.0, -200.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_RUBBER_DARK)

    # Pit Overspeed Governor Tension Sheave & Weight (aligned beneath machine-room governor at X=-960, Z=+340)
    gov_x, gov_z, tens_y = -960.0, 340.0, -1120.0
    extrude_box_on_top_plane(m, top_p, gov_x - 100.0, gov_z - 130.0, gov_x + 100.0, gov_z + 130.0, pit_y, pit_y + 40.0, merge=False)
    extrude_box_on_top_plane(m, top_p, gov_x - 45.0, gov_z - 65.0, gov_x + 45.0, gov_z + 65.0, pit_y + 80.0, pit_y + 240.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_CAST_IRON)

    extrude_box_on_top_plane(m, top_p, gov_x - 90.0, gov_z - 40.0, gov_x - 50.0, gov_z + 40.0, pit_y + 40.0, tens_y + 60.0, merge=False)
    extrude_box_on_top_plane(m, top_p, gov_x + 50.0, gov_z - 40.0, gov_x + 90.0, gov_z + 40.0, pit_y + 40.0, tens_y + 60.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_CAR_FRAME_DARK)

    extrude_cylinder_on_right_plane(m, right_p, tens_y, gov_z, 108.0, gov_x - 22.0, gov_x + 22.0, merge=False)
    extrude_cylinder_on_right_plane(m, right_p, tens_y, gov_z, 120.0, gov_x - 32.0, gov_x - 20.0, merge=True)
    extrude_cylinder_on_right_plane(m, right_p, tens_y, gov_z, 120.0, gov_x + 20.0, gov_x + 32.0, merge=True)
    prev = apply_color_to_new_bodies(m, prev, MAT_SAFETY_YELLOW)

    extrude_cylinder_on_right_plane(m, right_p, tens_y, gov_z, 20.0, gov_x - 80.0, gov_x + 80.0, merge=False)
    apply_color_to_new_bodies(m, prev, MAT_GUIDE_RAIL)

    return verify_and_save_part(sw_app, m, "PitBuffers.SLDPRT")


def build_guide_rails(sw_app: Any, geom: dict[str, Any]) -> dict[str, Any]:
    """4 full-height T-profile guide rails (2 car + 2 cwt) + shaft-adjacent floor brackets."""
    r = geom["guide_rails"]
    s = geom["shaft"]
    car_cz = geom["car"]["cz"]
    cwt_cx = geom["counterweight"]["cx"]

    m = new_part_doc(sw_app)
    _, top_p, _ = get_ref_planes(m)
    apply_part_color(m, MAT_GUIDE_RAIL)

    flange_t = 16.0
    car_blade_half = 10.0  # 20 mm thick blade centered at Z = car_cz (-50)
    cwt_blade_half = 8.0   # 16 mm thick blade centered at X = cwt_cx (+850)

    # 1. Left Car T-rail (base on outer X=x1, blade points +X to x2)
    lx1, lx2 = r["car_left_x"]
    cz1, cz2 = r["car_z"]
    cy1, cy2 = r["car_y"]
    left_t = [
        (lx1, cz1), (lx1 + flange_t, cz1),
        (lx1 + flange_t, car_cz - car_blade_half), (lx2, car_cz - car_blade_half),
        (lx2, car_cz + car_blade_half), (lx1 + flange_t, car_cz + car_blade_half),
        (lx1 + flange_t, cz2), (lx1, cz2),
    ]
    extrude_polygon_on_top_plane(m, top_p, left_t, cy1, cy2, merge=False)

    # 2. Right Car T-rail (base on outer X=x2, blade points -X to x1)
    rx1, rx2 = r["car_right_x"]
    right_t = [
        (rx2, cz1), (rx2, cz2),
        (rx2 - flange_t, cz2), (rx2 - flange_t, car_cz + car_blade_half),
        (rx1, car_cz + car_blade_half), (rx1, car_cz - car_blade_half),
        (rx2 - flange_t, car_cz - car_blade_half), (rx2 - flange_t, cz1),
    ]
    extrude_polygon_on_top_plane(m, top_p, right_t, cy1, cy2, merge=False)

    # 3. Back CWT T-rail (base on outer Z=bz1, blade points +Z to bz2)
    wx1, wx2 = r["cwt_x"]
    bz1, bz2 = r["cwt_back_z"]
    wy1, wy2 = r["cwt_y"]
    back_t = [
        (wx1, bz1), (wx2, bz1),
        (wx2, bz1 + flange_t), (cwt_cx + cwt_blade_half, bz1 + flange_t),
        (cwt_cx + cwt_blade_half, bz2), (cwt_cx - cwt_blade_half, bz2),
        (cwt_cx - cwt_blade_half, bz1 + flange_t), (wx1, bz1 + flange_t),
    ]
    extrude_polygon_on_top_plane(m, top_p, back_t, wy1, wy2, merge=False)

    # 4. Front CWT T-rail (base on outer Z=fz2, blade points -Z to fz1)
    fz1, fz2 = r["cwt_front_z"]
    front_t = [
        (wx1, fz2), (wx1, fz2 - flange_t),
        (cwt_cx - cwt_blade_half, fz2 - flange_t), (cwt_cx - cwt_blade_half, fz1),
        (cwt_cx + cwt_blade_half, fz1), (cwt_cx + cwt_blade_half, fz2 - flange_t),
        (wx2, fz2 - flange_t), (wx2, fz2),
    ]
    extrude_polygon_on_top_plane(m, top_p, front_t, wy1, wy2, merge=False)

    # 5. Floor-level mounting brackets on shaft-adjacent rails (Left Car rail & Back CWT rail)
    prev = snapshot_body_names(m)
    ix1 = s["inner_x"][0]
    iz1 = s["inner_z"][0]
    for f in range(1, geom["floors_count"] + 1):
        yf = geom["floor_elevations_mm"][f]
        extrude_box_on_top_plane(m, top_p, ix1 + 2.0, cz1 + 10.0, lx1, cz2 - 10.0, yf - 110.0, yf - 40.0, merge=False)
        extrude_box_on_top_plane(m, top_p, wx1 + 10.0, iz1 + 2.0, wx2 - 10.0, bz1, yf - 110.0, yf - 40.0, merge=False)
        # Leveling vane mounting arm forward of left car guide rail (Z=+20..+90)
        extrude_box_on_top_plane(m, top_p, lx1, cz2, lx1 + 60.0, 90.0, yf + 2320.0, yf + 2380.0, merge=False)
    # Upper & Lower Overtravel Limit Switch brackets behind left car guide rail (Z=-180..-120)
    for lim_y1, lim_y2 in [(14580.0, 14650.0), (-200.0, -130.0)]:
        extrude_box_on_top_plane(m, top_p, lx1, -180.0, lx1 + 60.0, cz1, lim_y1, lim_y2, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_SHAFT_STEEL)

    # 6. 5-Floor Magnetic/Optical Leveling Vanes (SimSensor.AtLevel) cleanly straddled by Car sensor
    for f in range(1, geom["floors_count"] + 1):
        yf = geom["floor_elevations_mm"][f]
        extrude_box_on_top_plane(m, top_p, -960.0, 80.0, -885.0, 90.0, yf + 2250.0, yf + 2450.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_SENSOR_BLUE)

    # 7. Upper & Lower Overtravel Limit Switches (SimSensor.UpperLimit / LowerLimit)
    for lim_y1, lim_y2 in [(14550.0, 14680.0), (-230.0, -100.0)]:
        extrude_box_on_top_plane(m, top_p, -995.0, -210.0, -915.0, -145.0, lim_y1, lim_y2, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_SAFETY_YELLOW)
    for lim_y1, lim_y2 in [(14585.0, 14645.0), (-195.0, -135.0)]:
        extrude_box_on_top_plane(m, top_p, -915.0, -185.0, -898.0, -165.0, lim_y1, lim_y2, merge=False)
    apply_color_to_new_bodies(m, prev, MAT_FIRE_RED)

    return verify_and_save_part(sw_app, m, "GuideRails.SLDPRT")


def _extrude_upper_rope_wrap(
    model: Any,
    front_plane: str,
    x1: float,
    y1: float,
    r1: float,
    x2: float,
    y2: float,
    r2: float,
    rope_r: float,
    z_centers: tuple[float, ...],
) -> None:
    """Extrude 4 static rope wrap bands bridging traction sheave top to deflector sheave right tangent.

    Uses pure 2D arcs + outer/inner common tangent segments on Front Plane so it is
    100% immune to Sweep COM quirks and clears TractionSheave grooves cleanly.
    """
    dx = x2 - x1
    dy = y2 - y1
    dist = math.hypot(dx, dy)
    # Angle of center line (1 -> 2), and angle of outward normal for upper common tangent
    base_ang = math.atan2(dy, dx)
    # For upper external tangent: normal angle alpha satisfies cos(alpha - base_ang) = (r1 - r2) / dist
    delta = math.acos((r1 - r2) / dist)
    alpha = base_ang + delta  # upper normal direction (in upper-right quadrant)

    def pt(cx: float, cy: float, rad: float, ang: float) -> tuple[float, float]:
        return (cx + rad * math.cos(ang), cy + rad * math.sin(ang))

    r1_out, r1_in = r1 + rope_r, r1 - rope_r
    r2_out, r2_in = r2 + rope_r, r2 - rope_r

    # Key points around closed ribbon loop (clockwise along outer boundary, CCW along inner boundary):
    # Start left tangent of sheave 1 (pi) -> top arc -> upper tangent point alpha -> straight to sheave 2 alpha
    # -> right arc of sheave 2 to right tangent (0) -> radial end -> inner boundary back to sheave 1 left tangent
    p1_l_out = pt(x1, y1, r1_out, math.pi)
    p1_t_out = pt(x1, y1, r1_out, alpha)
    p2_t_out = pt(x2, y2, r2_out, alpha)
    p2_r_out = pt(x2, y2, r2_out, 0.0)

    p2_r_in = pt(x2, y2, r2_in, 0.0)
    p2_t_in = pt(x2, y2, r2_in, alpha)
    p1_t_in = pt(x1, y1, r1_in, alpha)
    p1_l_in = pt(x1, y1, r1_in, math.pi)

    def mpt(p: tuple[float, float]) -> tuple[float, float]:
        return (p[0] / 1000.0, p[1] / 1000.0)

    for zc in z_centers:
        model.ClearSelection2(True)
        select_plane(model, front_plane, False, 0)
        sm = model.SketchManager
        sm.InsertSketch(True)
        # Outer arc 1 (clockwise from pi to alpha -> direction = -1)
        sm.CreateArc(x1 / 1000.0, y1 / 1000.0, 0.0, *mpt(p1_l_out), 0.0, *mpt(p1_t_out), 0.0, -1)
        # Outer tangent span
        sm.CreateLine(*mpt(p1_t_out), 0.0, *mpt(p2_t_out), 0.0)
        # Outer arc 2 (clockwise from alpha to 0 -> direction = -1)
        sm.CreateArc(x2 / 1000.0, y2 / 1000.0, 0.0, *mpt(p2_t_out), 0.0, *mpt(p2_r_out), 0.0, -1)
        # Right end cap at Y = y2 (CwtRopes starts 2 mm below)
        sm.CreateLine(*mpt(p2_r_out), 0.0, *mpt(p2_r_in), 0.0)
        # Inner arc 2 (CCW from 0 to alpha -> direction = +1)
        sm.CreateArc(x2 / 1000.0, y2 / 1000.0, 0.0, *mpt(p2_r_in), 0.0, *mpt(p2_t_in), 0.0, 1)
        # Inner tangent span
        sm.CreateLine(*mpt(p2_t_in), 0.0, *mpt(p1_t_in), 0.0)
        # Inner arc 1 (CCW from alpha to pi -> direction = +1)
        sm.CreateArc(x1 / 1000.0, y1 / 1000.0, 0.0, *mpt(p1_t_in), 0.0, *mpt(p1_l_in), 0.0, 1)
        # Left end cap at Y = y1 (CarRopes starts 2 mm below)
        sm.CreateLine(*mpt(p1_l_in), 0.0, *mpt(p1_l_out), 0.0)
        sm.InsertSketch(True)

        z_start = zc - rope_r
        depth = 2.0 * rope_r
        start_cond = 3 if abs(z_start) > 1e-6 else 0
        model.FeatureManager.FeatureExtrusion3(
            True, False, False, 0, 0, depth / 1000.0, 0.0,
            False, False, False, False, 0.0, 0.0,
            False, False, False, False,
            False, True, True,
            start_cond, abs(z_start) / 1000.0, z_start < 0.0,
        )


def build_traction_base(sw_app: Any, geom: dict[str, Any]) -> dict[str, Any]:
    """PM gearless motor + brake + slotted bedframe + pedestals + 4-groove deflector + rope wrap."""
    t = geom["traction"]
    s = geom["shaft"]
    r = geom["ropes"]
    deck_y = t["deck_top_y"]
    ts_x, ts_y = t["sheave_axle_x"], t["sheave_axle_y"]
    ts_z1, ts_z2 = t["sheave_z"]
    ds_x, ds_y = t["defl_axle_x"], t["defl_axle_y"]
    ds_z1, ds_z2 = t["defl_z"]
    plane_z = t["plane_z"]

    m = new_part_doc(sw_app)
    front_p, top_p, right_p = get_ref_planes(m)
    apply_part_color(m, MAT_CAST_IRON)

    # 1. Slotted cast-iron machine bedframe (40 mm thick: clears Ø400 deflector bottom Y=16450 by 10 mm)
    bed_top = deck_y + 40.0
    rz1, rz2 = s["rope_slot_z"]
    cx1, cx2 = s["car_rope_slot_x"]
    wx1, wx2 = s["cwt_rope_slot_x"]
    extrude_box_on_top_plane(m, top_p, -360.0, rz2 + 10.0, 980.0, 200.0, deck_y, bed_top, merge=True)
    extrude_box_on_top_plane(m, top_p, -360.0, -600.0, 980.0, rz1 - 10.0, deck_y, bed_top, merge=True)
    extrude_box_on_top_plane(m, top_p, -360.0, -600.0, cx1 - 10.0, 200.0, deck_y, bed_top, merge=True)
    extrude_box_on_top_plane(m, top_p, cx2 + 10.0, -600.0, wx1 - 10.0, 200.0, deck_y, bed_top, merge=True)
    extrude_box_on_top_plane(m, top_p, wx2 + 10.0, -600.0, 980.0, 200.0, deck_y, bed_top, merge=True)

    # 2. Motor mounting pedestal (0.5 mm hairline seam below motor R=288 fins to preserve distinct colors)
    #    + Front TractionSheave bearing pedestal + Deflector pedestals
    extrude_box_on_top_plane(m, top_p, ts_x - 210.0, -510.0, ts_x + 210.0, -180.0, bed_top, ts_y - 290.0, merge=True)
    extrude_box_on_top_plane(m, top_p, ts_x - 85.0, ts_z2 + 25.0, ts_x + 85.0, ts_z2 + 135.0, bed_top, ts_y + 95.0, merge=True)
    extrude_box_on_top_plane(m, top_p, ts_x - 135.0, ts_z2 + 55.0, ts_x + 135.0, ts_z2 + 105.0, bed_top, ts_y - 40.0, merge=True)
    extrude_box_on_top_plane(m, top_p, ds_x - 70.0, ds_z1 - 110.0, ds_x + 70.0, ds_z1 - 25.0, bed_top, ds_y + 70.0, merge=True)
    extrude_box_on_top_plane(m, top_p, ds_x - 70.0, ds_z2 + 25.0, ds_x + 70.0, ds_z2 + 110.0, bed_top, ds_y + 70.0, merge=True)

    # 3. PM gearless cylindrical motor stator with cooling fins & terminal box (Industrial Blue body)
    prev = snapshot_body_names(m)
    extrude_cylinder_on_front_plane(m, front_p, ts_x, ts_y, 265.0, -520.0, -166.0, merge=False)
    for k in range(7):
        z0 = -500.0 + k * 48.0
        extrude_cylinder_on_front_plane(m, front_p, ts_x, ts_y, 288.0, z0, z0 + 18.0, merge=True)
    extrude_cylinder_on_front_plane(m, front_p, ts_x, ts_y, 195.0, -565.0, -520.0, merge=True)
    extrude_box_on_top_plane(m, top_p, ts_x - 90.0, -430.0, ts_x + 90.0, -250.0, ts_y + 255.0, ts_y + 365.0, merge=True)
    prev = apply_color_to_new_bodies(m, prev, MAT_MOTOR_BLUE)

    # 4. Electromagnetic brake drum & dual calipers (Dark body, 1 mm seam from blue motor)
    extrude_cylinder_on_front_plane(m, front_p, ts_x, ts_y, 235.0, -165.0, -130.0, merge=False)
    extrude_box_on_top_plane(m, top_p, ts_x - 260.0, -164.0, ts_x - 190.0, -130.0, ts_y - 115.0, ts_y + 115.0, merge=True)
    extrude_box_on_top_plane(m, top_p, ts_x + 190.0, -164.0, ts_x + 260.0, -130.0, ts_y - 115.0, ts_y + 115.0, merge=True)
    prev = apply_color_to_new_bodies(m, prev, MAT_RUBBER_DARK)

    # Steel drive shaft (R=55 mm, passes through TractionSheave R=57 mm bore with 2 mm radial clearance)
    extrude_cylinder_on_front_plane(m, front_p, ts_x, ts_y, 55.0, -129.0, ts_z2 + 24.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_GUIDE_RAIL)

    # 5. Grooved Ø400 Deflector Sheave (4 grooves matching ROPE_GROOVE_LOCAL_ZS) + axle stub
    ds_root_r = t["defl_root_r"]
    ds_r = t["defl_r"]
    extrude_cylinder_on_front_plane(m, front_p, ds_x, ds_y, ds_root_r, ds_z1, ds_z2, merge=False)
    flange_spans = [
        (ds_z1, plane_z - 41.0),
        (plane_z - 25.0, plane_z - 19.0),
        (plane_z - 3.0, plane_z + 3.0),
        (plane_z + 19.0, plane_z + 25.0),
        (plane_z + 41.0, ds_z2),
    ]
    for z1, z2 in flange_spans:
        extrude_cylinder_on_front_plane(m, front_p, ds_x, ds_y, ds_r, z1, z2, merge=True)
    extrude_cylinder_on_front_plane(m, front_p, ds_x, ds_y, 35.0, ds_z1 - 24.0, ds_z2 + 24.0, merge=True)
    prev = apply_color_to_new_bodies(m, prev, MAT_SHEAVE_STEEL)

    # 6. Static upper 4-strand rope wrap segments bridging TractionSheave to DeflectorSheave
    world_rope_zs = tuple(plane_z + dz for dz in r["groove_local_zs"])
    _extrude_upper_rope_wrap(
        m, front_p,
        ts_x, ts_y, t["sheave_pitch_r"],
        ds_x, ds_y, t["defl_pitch_r"],
        r["radius_mm"],
        world_rope_zs,
    )
    prev = apply_color_to_new_bodies(m, prev, MAT_WIRE_ROPE)

    # 6b. Machine-Room Siemens S7-1500 PLC Control Cabinet (X[-1080,-540], Z[-860,-420], Y[16400,17900])
    extrude_box_on_top_plane(m, top_p, -1080.0, -860.0, -540.0, -420.0, deck_y, deck_y + 100.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_RUBBER_DARK)
    extrude_box_on_top_plane(m, top_p, -1080.0, -860.0, -540.0, -420.0, deck_y + 100.0, deck_y + 1500.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_CABINET_GREY)
    extrude_box_on_front_plane(m, front_p, -1070.0, deck_y + 1340.0, -550.0, deck_y + 1460.0, -420.0, -408.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_SIEMENS_TEAL)
    extrude_box_on_front_plane(m, front_p, -1010.0, deck_y + 920.0, -710.0, deck_y + 1160.0, -420.0, -405.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_PLAQUE_BG)
    # Cabinet status LEDs (Green Run, Amber Standby, Red Fault)
    extrude_cylinder_on_front_plane(m, front_p, -960.0, deck_y + 840.0, 16.0, -420.0, -404.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_BTN_GREEN)
    extrude_cylinder_on_front_plane(m, front_p, -880.0, deck_y + 840.0, 16.0, -420.0, -404.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_PLAQUE_DIGIT)
    extrude_cylinder_on_front_plane(m, front_p, -800.0, deck_y + 840.0, 16.0, -420.0, -404.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_FIRE_RED)
    # Cabinet E-Stop mushroom & main disconnect rotary switch & ventilation louvers
    extrude_box_on_front_plane(m, front_p, -675.0, deck_y + 980.0, -595.0, deck_y + 1060.0, -420.0, -410.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_SAFETY_YELLOW)
    extrude_cylinder_on_front_plane(m, front_p, -635.0, deck_y + 1020.0, 22.0, -410.0, -388.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_FIRE_RED)
    extrude_box_on_front_plane(m, front_p, -660.0, deck_y + 755.0, -610.0, deck_y + 805.0, -420.0, -396.0, merge=False)
    for k in range(4):
        ly = deck_y + 220.0 + k * 55.0
        extrude_box_on_front_plane(m, front_p, -1020.0, ly, -600.0, ly + 22.0, -420.0, -410.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_CAR_FRAME_DARK)

    # 6c. Machine-Room Overspeed Governor (X=-960, Z=+340, Y_axle=16660, Ø240) + Twin Ø8 Governor Ropes
    gov_x, gov_z, gov_y, tens_y = -960.0, 340.0, deck_y + 260.0, -1120.0
    extrude_box_on_top_plane(m, top_p, gov_x - 115.0, gov_z - 170.0, gov_x - 55.0, gov_z + 170.0, deck_y, deck_y + 40.0, merge=False)
    extrude_box_on_top_plane(m, top_p, gov_x + 55.0, gov_z - 170.0, gov_x + 115.0, gov_z + 170.0, deck_y, deck_y + 40.0, merge=False)
    extrude_box_on_top_plane(m, top_p, gov_x - 105.0, gov_z - 45.0, gov_x - 55.0, gov_z + 45.0, deck_y + 40.0, gov_y + 60.0, merge=False)
    extrude_box_on_top_plane(m, top_p, gov_x + 55.0, gov_z - 45.0, gov_x + 105.0, gov_z + 45.0, deck_y + 40.0, gov_y + 60.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_CAST_IRON)

    extrude_cylinder_on_right_plane(m, right_p, gov_y, gov_z, 108.0, gov_x - 22.0, gov_x + 22.0, merge=False)
    extrude_cylinder_on_right_plane(m, right_p, gov_y, gov_z, 120.0, gov_x - 32.0, gov_x - 20.0, merge=True)
    extrude_cylinder_on_right_plane(m, right_p, gov_y, gov_z, 120.0, gov_x + 20.0, gov_x + 32.0, merge=True)
    prev = apply_color_to_new_bodies(m, prev, MAT_SAFETY_YELLOW)

    extrude_cylinder_on_right_plane(m, right_p, gov_y, gov_z, 22.0, gov_x - 95.0, gov_x + 95.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_GUIDE_RAIL)

    # Overspeed electrical trip switch box on governor right pedestal
    extrude_box_on_top_plane(m, top_p, gov_x + 55.0, gov_z + 55.0, gov_x + 130.0, gov_z + 140.0, deck_y + 160.0, deck_y + 280.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_FIRE_RED)

    # Twin Ø8 mm full-shaft governor wire ropes running from Pit Tension Sheave (Y=-1120) to Governor (Y=16660)
    extrude_cylinder_on_top_plane(m, top_p, gov_x, gov_z - 116.0, 4.0, tens_y, gov_y, merge=False)
    extrude_cylinder_on_top_plane(m, top_p, gov_x, gov_z + 116.0, 4.0, tens_y, gov_y, merge=False)
    apply_color_to_new_bodies(m, prev, MAT_WIRE_ROPE)

    # 7. Reference planes & axis for TractionSheave axle
    create_offset_ref_plane(m, right_p, ts_x, "Sheave_Axle_X")
    create_offset_ref_plane(m, top_p, ts_y, "Sheave_Axle_Y")

    m.ClearSelection2(True)
    select_plane(m, "Sheave_Axle_X", False, 0)
    select_plane(m, "Sheave_Axle_Y", True, 0)
    ok_axis = m.InsertAxis2(True)
    feat = m.FirstFeature
    last_axis = None
    while feat is not None:
        if com_get(feat, "GetTypeName2") == "RefAxis":
            last_axis = feat
        feat = feat.GetNextFeature
    if last_axis is not None:
        last_axis.Name = "Sheave_Axle_Axis"
    print(f"  [TractionBase] RefAxis created={ok_axis}, name={last_axis.Name if last_axis else None}")

    return verify_and_save_part(sw_app, m, "TractionBase.SLDPRT")


def build_traction_sheave(sw_app: Any, geom: dict[str, Any]) -> dict[str, Any]:
    """4-groove Ø600 rotating traction sheave with recessed web, 6 lightening holes & keyway bore."""
    t = geom["traction"]
    r_outer = t["sheave_r"]
    r_root = t["sheave_root_r"]
    half_t = t["sheave_t"] / 2.0  # 60 mm

    m = new_part_doc(sw_app)
    front_p, top_p, right_p = get_ref_planes(m)
    apply_part_color(m, MAT_SHEAVE_STEEL)

    # 1. Core rim cylinder at groove root radius + 5 outer flanges forming 4 clean 16 mm grooves
    extrude_cylinder_on_front_plane(m, front_p, 0.0, 0.0, r_root, -half_t, half_t, merge=True)
    flanges = [(-half_t, -41.0), (-25.0, -19.0), (-3.0, 3.0), (19.0, 25.0), (41.0, half_t)]
    for z1, z2 in flanges:
        extrude_cylinder_on_front_plane(m, front_p, 0.0, 0.0, r_outer, z1, z2, merge=True)

    # 2. Recessed front & back web pockets (R = 105..238 mm, leaving 40 mm central web Z[-20,+20])
    sm = m.SketchManager
    for z_mid, z_depth in [(45.0, 50.0), (-45.0, 50.0)]:
        m.ClearSelection2(True)
        select_plane(m, front_p, False, 0)
        sm.InsertSketch(True)
        sm.CreateCircleByRadius(0.0, 0.0, 0.0, 238.0 / 1000.0)
        sm.CreateCircleByRadius(0.0, 0.0, 0.0, 105.0 / 1000.0)
        sm.InsertSketch(True)
        m.FeatureManager.FeatureCut4(
            True, False, False, 6, 0, z_depth / 1000.0, 0.0,
            False, False, False, False, 0.0, 0.0,
            False, False, False, False, False, True, True, True, True, False,
            3, abs(z_mid) / 1000.0, z_mid < 0.0, False,
        )

    # 3. Cut 6 lightening holes (60 deg apart) + central shaft bore (R=57 mm clears R=55 mm shaft)
    m.ClearSelection2(True)
    select_plane(m, front_p, False, 0)
    sm.InsertSketch(True)
    sm.CreateCircleByRadius(0.0, 0.0, 0.0, 57.0 / 1000.0)
    orbit = 172.0
    for k in range(6):
        ang = math.radians(k * 60.0)
        sm.CreateCircleByRadius((orbit * math.cos(ang)) / 1000.0, (orbit * math.sin(ang)) / 1000.0, 0.0, 38.0 / 1000.0)
    sm.InsertSketch(True)
    m.FeatureManager.FeatureCut4(
        True, False, False, 6, 0, (t["sheave_t"] + 20.0) / 1000.0, 0.0,
        False, False, False, False, 0.0, 0.0,
        False, False, False, False, False, True, True, True, True, False,
        0, 0.0, False, False,
    )

    # 4. Asymmetric top keyway slot (12 o'clock) + painted spoke marker so wheel spin is unmistakable
    extrude_cut_rect_on_front_plane(m, front_p, -10.0, 52.0, 10.0, 74.0, -half_t - 10.0, half_t + 10.0)
    prev = snapshot_body_names(m)
    extrude_box_on_front_plane(m, front_p, -14.0, 105.0, 14.0, 236.0, 20.0, 32.0, merge=False)
    apply_color_to_new_bodies(m, prev, MAT_SAFETY_YELLOW)

    # 5. Local Z rotation axis = intersection of Top Plane & Right Plane
    m.ClearSelection2(True)
    select_plane(m, top_p, False, 0)
    select_plane(m, right_p, True, 0)
    m.InsertAxis2(True)
    feat = m.FirstFeature
    last_axis = None
    while feat is not None:
        if com_get(feat, "GetTypeName2") == "RefAxis":
            last_axis = feat
        feat = feat.GetNextFeature
    if last_axis is not None:
        last_axis.Name = "Wheel_Axis"

    return verify_and_save_part(sw_app, m, "TractionSheave.SLDPRT")


def build_car_frame(sw_app: Any, geom: dict[str, Any]) -> dict[str, Any]:
    """Hollow cabin + interior handrail + crosshead/door-operator box (<=2480 mm) + 4 U-guide shoes."""
    c = geom["car"]
    hw, hd = c["w"] / 2.0, c["d"] / 2.0  # 675, 700
    wall = c["wall"]
    fl_t, rf_t = c["floor_t"], c["roof_t"]
    dw_hw = c["doorway_w"] / 2.0

    m = new_part_doc(sw_app)
    front_p, top_p, right_p = get_ref_planes(m)
    apply_part_color(m, MAT_CAR_STAINLESS)

    # 1. Hollow stainless cabin with front doorway opening
    extrude_box_on_top_plane(m, top_p, -hw, -hd, hw, hd, 0.0, c["h"], merge=True)
    extrude_cut_rect_on_front_plane(
        m, front_p,
        -(hw - wall), fl_t, hw - wall, c["h"] - rf_t,
        -(hd - wall), hd - wall,
    )
    extrude_cut_rect_on_front_plane(
        m, front_p,
        -dw_hw, fl_t, dw_hw, c["doorway_h"],
        hd - wall - 10.0, hd + 10.0,
    )
    # Interior rear handrail (visible through door glass panes)
    extrude_box_on_top_plane(m, top_p, -520.0, -(hd - wall) + 35.0, 520.0, -(hd - wall) + 65.0, 940.0, 985.0, merge=True)

    # 2. Structural dark-steel crosshead sling, door operator box & 4 single-polygon U-guide shoes
    prev = snapshot_body_names(m)
    sling_top = c["h"] + c["sling_h"]  # 2480 mm
    extrude_box_on_top_plane(m, top_p, -hw, -110.0, hw, 110.0, c["h"], sling_top, merge=False)
    extrude_box_on_top_plane(m, top_p, -540.0, 470.0, 540.0, hd - 5.0, c["h"], sling_top - 5.0, merge=False)

    # 4 single-polygon U-shaped guide shoes hugging Car T-rail blades (Z_local[-10,+10]) with 5 mm clearance
    lx_out = -hw - c["shoe_left_ext"]   # -790
    rx_out = hw + c["shoe_right_ext"]   # +755
    left_shoe_poly = [
        (-hw, -45.0), (lx_out, -45.0), (lx_out, -15.0), (-740.0, -15.0),
        (-740.0, 15.0), (lx_out, 15.0), (lx_out, 45.0), (-hw, 45.0),
    ]
    right_shoe_poly = [
        (hw, -45.0), (hw, 45.0), (rx_out, 45.0), (rx_out, 15.0),
        (710.0, 15.0), (710.0, -15.0), (rx_out, -15.0), (rx_out, -45.0),
    ]
    for y1, y2 in [(60.0, 240.0), (c["h"] - 40.0, sling_top - 40.0)]:
        extrude_polygon_on_top_plane(m, top_p, left_shoe_poly, y1, y2, merge=False)
        extrude_polygon_on_top_plane(m, top_p, right_shoe_poly, y1, y2, merge=False)
    # Car-side vertical overtravel limit cam (Z_world[-195,-160] -> Z_local[-145,-110], clears switches by 8 mm)
    extrude_box_on_top_plane(m, top_p, -hw - 40.0, -145.0, -hw, -110.0, 80.0, 2400.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_CAR_FRAME_DARK)

    # 3. Car Operating Panel (COP) on left inner wall (X_local=-635 facing +X, Z_local[120,380] fully unobstructed)
    cop_x = -(hw - wall)  # -635 mm
    extrude_box_on_top_plane(m, top_p, cop_x, 120.0, cop_x + 18.0, 380.0, 840.0, 1920.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_HALL_DOOR_GREY)
    # Top CPI floor/direction display window & amber segment accents
    extrude_box_on_top_plane(m, top_p, cop_x + 18.0, 145.0, cop_x + 23.0, 355.0, 1725.0, 1890.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_PLAQUE_BG)
    extrude_box_on_top_plane(m, top_p, cop_x + 23.0, 205.0, cop_x + 26.0, 295.0, 1775.0, 1840.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_PLAQUE_DIGIT)
    # Overload warning red lamp & alarm buzzer speaker grille
    extrude_cylinder_on_right_plane(m, right_p, 1655.0, 305.0, 20.0, cop_x + 18.0, cop_x + 28.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_FIRE_RED)
    for by in (1635.0, 1655.0, 1675.0):
        extrude_box_on_top_plane(m, top_p, cop_x + 18.0, 155.0, cop_x + 24.0, 255.0, by - 4.0, by + 4.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_RUBBER_DARK)
    # 1F-5F Floor Call Buttons (5 tactile round buttons: amber bezel + stainless cap)
    cop_floor_btns = [(1330.0, 305.0), (1330.0, 195.0), (1435.0, 305.0), (1435.0, 195.0), (1540.0, 250.0)]
    for by, bz in cop_floor_btns:
        extrude_cylinder_on_right_plane(m, right_p, by, bz, 24.0, cop_x + 18.0, cop_x + 24.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_PLAQUE_DIGIT)
    for by, bz in cop_floor_btns:
        extrude_cylinder_on_right_plane(m, right_p, by, bz, 17.0, cop_x + 24.0, cop_x + 29.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_CAR_STAINLESS)
    # Door Open & Door Close buttons
    extrude_cylinder_on_right_plane(m, right_p, 1190.0, 305.0, 24.0, cop_x + 18.0, cop_x + 24.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_BTN_GREEN)
    extrude_cylinder_on_right_plane(m, right_p, 1190.0, 195.0, 24.0, cop_x + 18.0, cop_x + 24.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_SENSOR_BLUE)
    for bz in (305.0, 195.0):
        extrude_cylinder_on_right_plane(m, right_p, 1190.0, bz, 17.0, cop_x + 24.0, cop_x + 29.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_CAR_STAINLESS)
    # Emergency Stop Mushroom Button (yellow shroud + red stem & mushroom cap)
    extrude_box_on_top_plane(m, top_p, cop_x + 18.0, 200.0, cop_x + 26.0, 300.0, 925.0, 1025.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_SAFETY_YELLOW)
    extrude_cylinder_on_right_plane(m, right_p, 975.0, 250.0, 14.0, cop_x + 26.0, cop_x + 39.0, merge=False)
    extrude_cylinder_on_right_plane(m, right_p, 975.0, 250.0, 28.0, cop_x + 39.0, cop_x + 53.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_FIRE_RED)

    # 4. Car-Top Inspection Control Box (Cmd.InspectionMode / InspectionUp / InspectionDown / E-Stop)
    extrude_box_on_top_plane(m, top_p, -520.0, 150.0, -260.0, 390.0, c["h"], c["h"] + 125.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_SAFETY_YELLOW)
    extrude_cylinder_on_top_plane(m, top_p, -465.0, 270.0, 20.0, c["h"] + 125.0, c["h"] + 150.0, merge=False)
    extrude_box_on_top_plane(m, top_p, -482.0, 263.0, -448.0, 277.0, c["h"] + 150.0, c["h"] + 164.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_RUBBER_DARK)
    extrude_cylinder_on_top_plane(m, top_p, -395.0, 330.0, 18.0, c["h"] + 125.0, c["h"] + 152.0, merge=False)
    extrude_cylinder_on_top_plane(m, top_p, -395.0, 210.0, 18.0, c["h"] + 125.0, c["h"] + 152.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_BTN_GREEN)
    extrude_cylinder_on_top_plane(m, top_p, -315.0, 270.0, 24.0, c["h"] + 125.0, c["h"] + 162.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_FIRE_RED)

    # 5. Car-Top U-Shaped Leveling Optical Sensor (straddles 5-floor leveling vanes with 5 mm Z clearance)
    #    Z_local[115..160] = Z_world[65..110]; slot Z_local[125..145] = Z_world[75..95] around vane Z_world[80..90]
    lvl_sensor_poly = [
        (-hw, 115.0), (-hw - 60.0, 115.0), (-hw - 60.0, 125.0), (-hw - 20.0, 125.0),
        (-hw - 20.0, 145.0), (-hw - 60.0, 145.0), (-hw - 60.0, 160.0), (-hw, 160.0),
    ]
    extrude_polygon_on_top_plane(m, top_p, lvl_sensor_poly, c["h"] + 10.0, c["h"] + 90.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_SENSOR_BLUE)

    # 6. Car-Bottom Dual Safety Gear Wedge Blocks (Y_local[260,440], 5 mm clearance on T-rails) + Governor Linkage
    left_sg_poly = [
        (-hw, -60.0), (-785.0, -60.0), (-785.0, -15.0), (-740.0, -15.0),
        (-740.0, 15.0), (-785.0, 15.0), (-785.0, 60.0), (-hw, 60.0),
    ]
    right_sg_poly = [
        (hw, -60.0), (hw, 60.0), (750.0, 60.0), (750.0, 15.0),
        (710.0, 15.0), (710.0, -15.0), (750.0, -15.0), (750.0, -60.0),
    ]
    extrude_polygon_on_top_plane(m, top_p, left_sg_poly, 260.0, 440.0, merge=False)
    extrude_polygon_on_top_plane(m, top_p, right_sg_poly, 260.0, 440.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_SAFETY_YELLOW)
    # Trigger linkage arm reaching toward governor rope #1 (stops 10 mm clear at Z_world=+210 vs rope Z=+224)
    extrude_box_on_top_plane(m, top_p, -775.0, 60.0, -755.0, 260.0, 325.0, 365.0, merge=False)
    apply_color_to_new_bodies(m, prev, MAT_FIRE_RED)

    return verify_and_save_part(sw_app, m, "CarFrame.SLDPRT")


def build_counterweight(sw_app: Any, geom: dict[str, Any]) -> dict[str, Any]:
    """Steel C-channel frame (safety yellow) + 12 stacked cast-iron filler blocks + 4 U-guide shoes."""
    cwt = geom["counterweight"]
    hw, hd = cwt["w"] / 2.0, cwt["d"] / 2.0  # 110, 500
    h = cwt["h"]  # 2600
    z_ext = cwt["shoe_z_ext"]  # 90

    m = new_part_doc(sw_app)
    _, top_p, right_p = get_ref_planes(m)
    apply_part_color(m, MAT_SAFETY_YELLOW)

    # 1. Outer steel structural frame (bottom beam, top beam with hitch, front & back side channels)
    extrude_box_on_top_plane(m, top_p, -hw, -hd, hw, hd, 0.0, 120.0, merge=True)
    extrude_box_on_top_plane(m, top_p, -hw, -hd, hw, hd, h - 140.0, h, merge=True)
    extrude_box_on_top_plane(m, top_p, -hw, -hd, hw, -hd + 60.0, 120.0, h - 140.0, merge=True)
    extrude_box_on_top_plane(m, top_p, -hw, hd - 60.0, hw, hd, 120.0, h - 140.0, merge=True)

    # 2. 12 stacked cast-iron filler blocks (recessed X[-92,+92], 10 mm visible seam between blocks)
    prev = snapshot_body_names(m)
    n_blocks = 12
    block_h = 184.0
    gap = 10.0
    for k in range(n_blocks):
        y1 = 130.0 + k * (block_h + gap)
        extrude_box_on_top_plane(m, top_p, -(hw - 18.0), -(hd - 65.0), hw - 18.0, hd - 65.0, y1, y1 + block_h, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_CAST_IRON)

    # 3. 4 single-polygon U-shaped guide shoes hugging CWT T-rail blades (X_local[-8,+8], Z +/-550..+/-654)
    back_shoe_poly = [
        (-38.0, -hd), (38.0, -hd), (38.0, -hd - z_ext), (13.0, -hd - z_ext),
        (13.0, -545.0), (-13.0, -545.0), (-13.0, -hd - z_ext), (-38.0, -hd - z_ext),
    ]
    front_shoe_poly = [
        (-38.0, hd), (-38.0, hd + z_ext), (-13.0, hd + z_ext), (-13.0, 545.0),
        (13.0, 545.0), (13.0, hd + z_ext), (38.0, hd + z_ext), (38.0, hd),
    ]
    for y1, y2 in [(40.0, 200.0), (h - 200.0, h - 40.0)]:
        extrude_polygon_on_top_plane(m, top_p, back_shoe_poly, y1, y2, merge=False)
        extrude_polygon_on_top_plane(m, top_p, front_shoe_poly, y1, y2, merge=False)
    apply_color_to_new_bodies(m, prev, MAT_CAR_FRAME_DARK)

    return verify_and_save_part(sw_app, m, "Counterweight.SLDPRT")


def build_door_leaf(
    sw_app: Any,
    geom: dict[str, Any],
    filename: str,
    is_left: bool,
    is_car_door: bool,
) -> dict[str, Any]:
    """Center-opening door leaf (Right Plane at meeting edge X=0) with semi-transparent vision window."""
    d = geom["doors"]
    w = d["leaf_w"]
    h = d["leaf_h"]
    t = d["leaf_t"]

    m = new_part_doc(sw_app)
    front_p, top_p, _ = get_ref_planes(m)
    apply_part_color(m, MAT_CAR_STAINLESS if is_car_door else MAT_HALL_DOOR_GREY)

    # Main panel body (leave 8 mm at meeting edge on CarDoor for dark rubber bumper strip)
    bumper_w = 8.0 if is_car_door else 0.0
    if is_left:
        px1, px2 = -w, -bumper_w
    else:
        px1, px2 = bumper_w, w

    extrude_box_on_top_plane(m, top_p, px1, 0.0, px2, t, 0.0, h, merge=True)

    # Distinct vision window geometry for CarDoor (tall panoramic strip) vs HallDoor (narrow viewing window)
    if is_car_door:
        win_y1, win_y2 = 420.0, 1870.0
        wx1, wx2 = (-310.0, -140.0) if is_left else (140.0, 310.0)
    else:
        win_y1, win_y2 = 650.0, 1850.0
        wx1, wx2 = (-215.0, -95.0) if is_left else (95.0, 215.0)

    extrude_cut_rect_on_front_plane(m, front_p, wx1, win_y1, wx2, win_y2, -5.0, t + 5.0)

    # Semi-transparent blue glass pane inset inside cutout
    prev = snapshot_body_names(m)
    extrude_box_on_front_plane(m, front_p, wx1 + 1.0, win_y1 + 1.0, wx2 - 1.0, win_y2 - 1.0, 13.0, t - 13.0, merge=False)
    prev = apply_color_to_new_bodies(m, prev, MAT_GLASS_BLUE)

    # Car door center-edge rubber safety bumper strip (keeps exact 450 mm leaf width)
    if is_car_door:
        bx1, bx2 = (-bumper_w, 0.0) if is_left else (0.0, bumper_w)
        extrude_box_on_top_plane(m, top_p, bx1, 2.0, bx2, t - 2.0, 0.0, h, merge=False)
        prev = apply_color_to_new_bodies(m, prev, MAT_RUBBER_DARK)

        # Car Door Coupler Vane (门刀) on front face of CarDoorLeft (Z_world 710..762, clears hall interlock by 6 mm)
        if is_left:
            extrude_box_on_front_plane(m, front_p, -295.0, 1500.0, -175.0, 1980.0, t, t + 10.0, merge=False)
            prev = apply_color_to_new_bodies(m, prev, MAT_CAR_FRAME_DARK)
            extrude_box_on_front_plane(m, front_p, -278.0, 1520.0, -262.0, 1960.0, t + 10.0, t + CAR_DOOR_VANE_EXT_Z_MM, merge=False)
            extrude_box_on_front_plane(m, front_p, -208.0, 1520.0, -192.0, 1960.0, t + 10.0, t + CAR_DOOR_VANE_EXT_Z_MM, merge=False)
            apply_color_to_new_bodies(m, prev, MAT_SAFETY_YELLOW)
    elif is_left:
        # Hall Door Mechanical Interlock Rollers & Latch Hook on back face of HallDoorLeft (Z_world 768..820)
        extrude_box_on_front_plane(m, front_p, -300.0, 1640.0, -170.0, 2060.0, -12.0, 0.0, merge=False)
        prev = apply_color_to_new_bodies(m, prev, MAT_CAR_FRAME_DARK)
        extrude_cylinder_on_front_plane(m, front_p, -255.0, 1740.0, 16.0, -HALL_DOOR_LOCK_EXT_Z_MM, -12.0, merge=False)
        extrude_cylinder_on_front_plane(m, front_p, -215.0, 1740.0, 16.0, -HALL_DOOR_LOCK_EXT_Z_MM, -12.0, merge=False)
        prev = apply_color_to_new_bodies(m, prev, MAT_SAFETY_YELLOW)
        extrude_box_on_front_plane(m, front_p, -265.0, 1900.0, -205.0, 2040.0, -36.0, -12.0, merge=False)
        apply_color_to_new_bodies(m, prev, MAT_FIRE_RED)

    return verify_and_save_part(sw_app, m, filename)


def build_dynamic_ropes(
    sw_app: Any,
    geom: dict[str, Any],
    filename: str,
    feat_name: str,
    dim_name: str,
    init_length_mm: float,
) -> dict[str, Any]:
    """4-strand Ø10 mm dynamic telescoping wire ropes extruded downward (-Y) from Top Plane."""
    r = geom["ropes"]
    m = new_part_doc(sw_app)
    _, top_p, _ = get_ref_planes(m)
    apply_part_color(m, MAT_WIRE_ROPE)

    m.ClearSelection2(True)
    select_plane(m, top_p, False, 0)
    sm = m.SketchManager
    sm.InsertSketch(True)
    for dz in r["groove_local_zs"]:
        # On Top Plane: sketch X = model X (0), sketch Y = -model Z
        sm.CreateCircleByRadius(0.0, -dz / 1000.0, 0.0, r["radius_mm"] / 1000.0)
    sm.InsertSketch(True)

    # FlipDir=True extrudes downward along -Y from Top Plane (Y_local = 0 -> -init_length_mm)
    feat = m.FeatureManager.FeatureExtrusion3(
        True, False, True, 0, 0, init_length_mm / 1000.0, 0.0,
        False, False, False, False, 0.0, 0.0,
        False, False, False, False,
        False, True, True,
        0, 0.0, False,
    )
    if feat is None:
        raise RuntimeError(f"Failed to extrude dynamic ropes feature {feat_name}")
    feat.Name = feat_name
    dim = get_feature_first_dim(feat)
    dim.Name = dim_name

    return verify_and_save_part(sw_app, m, filename)


# ---------------------------------------------------------------------------
# 21-Component Flat Top-Level Movable Assembly Builder
# ---------------------------------------------------------------------------

def get_rope_length_dim(comp: Any, feat_name: str) -> Any:
    """Resolve the explicit extrusion depth dimension on CarRopes / CwtRopes component."""
    feat = comp.FeatureByName(feat_name)
    if feat is None:
        raise RuntimeError(f"Rope extrude feature {feat_name} not found on {comp.Name2}")
    return get_feature_first_dim(feat)


def build_assembly(sw_app: Any, spec_path: str = SPEC_PATH, assemble_only: bool = False) -> str:
    pythoncom, win32 = _import_com()
    spec = load_dimensions(spec_path)
    geom = derive_geometry(spec)
    drv = geom["drivers"]
    c = geom["car"]
    cwt = geom["counterweight"]
    d = geom["doors"]
    t = geom["traction"]
    r = geom["ropes"]

    os.makedirs(PARTS_DIR, exist_ok=True)
    os.makedirs(ASM_DIR, exist_ok=True)
    close_all_docs(sw_app)

    t0 = time.perf_counter()
    init_car_y = 500.0
    init_cwt_y = geom["travel_mm"] - init_car_y
    init_car_rope_len, init_cwt_rope_len = compute_rope_lengths_mm(geom, init_car_y)

    # 1. Build all 13 unique 1:1 parts strictly from specs/dimensions.yaml (unless --assemble-only)
    if not assemble_only:
        build_shaft_frame(sw_app, geom)
        build_pit_buffers(sw_app, geom)
        build_guide_rails(sw_app, geom)
        build_traction_base(sw_app, geom)
        build_traction_sheave(sw_app, geom)
        build_car_frame(sw_app, geom)
        build_counterweight(sw_app, geom)
        build_door_leaf(sw_app, geom, "CarDoorLeft.SLDPRT", is_left=True, is_car_door=True)
        build_door_leaf(sw_app, geom, "CarDoorRight.SLDPRT", is_left=False, is_car_door=True)
        build_door_leaf(sw_app, geom, "HallDoorLeft.SLDPRT", is_left=True, is_car_door=False)
        build_door_leaf(sw_app, geom, "HallDoorRight.SLDPRT", is_left=False, is_car_door=False)
        build_dynamic_ropes(
            sw_app, geom, "CarRopes.SLDPRT",
            drv.get("car_ropes_length_feature", "CarRope_Extrude"), "CarRope_Len", init_car_rope_len,
        )
        build_dynamic_ropes(
            sw_app, geom, "CwtRopes.SLDPRT",
            drv.get("cwt_ropes_length_feature", "CwtRope_Extrude"), "CwtRope_Len", init_cwt_rope_len,
        )

    # 2. Read locale-aware part RefPlane names from one part without holding all 13 open at once
    probe_doc = sw_app.OpenDoc(os.path.join(PARTS_DIR, "ShaftFrame.SLDPRT"), 1)
    part_planes = get_ref_planes(probe_doc)
    front_p, top_p, right_p = part_planes[0], part_planes[1], part_planes[2]
    sw_app.CloseDoc(com_get(probe_doc, "GetTitle"))

    # 3. Create flat top-level assembly using gb_assembly.asmdot
    asm = sw_app.NewDocument(ASM_TPL, 0, 0, 0)
    asm_title = com_get(asm, "GetTitle")
    asm_planes = get_ref_planes(asm)
    asm_front, asm_top, asm_right = asm_planes[0], asm_planes[1], asm_planes[2]
    null_disp = make_null_dispatch()

    def insert(part_file: str, x_mm: float, y_mm: float, z_mm: float, keep_open: bool = False) -> Any:
        p_path = os.path.join(PARTS_DIR, part_file)
        p_doc = sw_app.OpenDoc(p_path, 1)
        p_title = com_get(p_doc, "GetTitle") if p_doc is not None else None
        sw_app.ActivateDoc(asm_title)
        comp = asm.AddComponent5(
            p_path,
            0, "", False, "",
            x_mm / 1000.0, y_mm / 1000.0, z_mm / 1000.0,
        )
        if p_title and not keep_open:
            sw_app.CloseDoc(p_title)
        if comp is None:
            raise RuntimeError(f"AddComponent5 failed for {part_file}")
        return comp

    # Insert static structure near world centers
    shaft_mid_y = (geom["pit_bot_y"] + geom["deck_top_y"]) / 2.0
    rails_mid_y = (geom["guide_rails"]["car_y"][0] + geom["guide_rails"]["car_y"][1]) / 2.0
    c_shaft = insert("ShaftFrame.SLDPRT", 0.0, shaft_mid_y, 0.0)
    c_buffers = insert("PitBuffers.SLDPRT", 300.0, -850.0, -50.0)
    c_rails = insert("GuideRails.SLDPRT", 0.0, rails_mid_y, 0.0)
    c_tbase = insert("TractionBase.SLDPRT", 250.0, t["deck_top_y"] + 450.0, -200.0)
    c_sheave = insert("TractionSheave.SLDPRT", t["sheave_axle_x"], t["sheave_axle_y"], t["plane_z"])

    # Insert moving car, counterweight, and car doors near initial 1F pose
    door_mid_z_car = sum(d["car_z"]) / 2.0
    door_mid_z_hall = sum(d["hall_z"]) / 2.0
    c_car = insert("CarFrame.SLDPRT", c["cx"], init_car_y + (c["h"] + c["sling_h"]) / 2.0, c["cz"])
    c_cwt = insert("Counterweight.SLDPRT", cwt["cx"], init_cwt_y + cwt["h"] / 2.0, cwt["cz"])
    c_cdl = insert("CarDoorLeft.SLDPRT", c["cx"] - d["leaf_w"] / 2.0, init_car_y + d["leaf_h"] / 2.0, door_mid_z_car)
    c_cdr = insert("CarDoorRight.SLDPRT", c["cx"] + d["leaf_w"] / 2.0, init_car_y + d["leaf_h"] / 2.0, door_mid_z_car)

    # Insert 5 floors of movable hall doors (10 components, opening each door template once)
    hall_lefts: dict[int, Any] = {}
    hall_rights: dict[int, Any] = {}
    last_f = d["hall_floors"][-1]
    for f in d["hall_floors"]:
        yf = geom["floor_elevations_mm"][f]
        hall_lefts[f] = insert("HallDoorLeft.SLDPRT", d["hall_cx"] - d["leaf_w"] / 2.0, yf + d["leaf_h"] / 2.0, door_mid_z_hall, keep_open=(f != last_f))
    for f in d["hall_floors"]:
        yf = geom["floor_elevations_mm"][f]
        hall_rights[f] = insert("HallDoorRight.SLDPRT", d["hall_cx"] + d["leaf_w"] / 2.0, yf + d["leaf_h"] / 2.0, door_mid_z_hall, keep_open=(f != last_f))

    # Insert dynamic telescoping wire ropes near world positions
    c_car_ropes = insert("CarRopes.SLDPRT", r["car_x"], r["car_top_y"] - init_car_rope_len / 2.0, r["z_center"])
    c_cwt_ropes = insert("CwtRopes.SLDPRT", r["cwt_x"], r["cwt_top_y"] - init_cwt_rope_len / 2.0, r["z_center"])

    # Unfix ShaftFrame so its part origin aligns identically to Assembly World Origin
    asm.ClearSelection2(True)
    c_shaft.Select4(False, null_disp, False)
    asm.UnfixComponent()

    def add_mate(
        sel1_fn: Any,
        sel2_fn: Any,
        mate_type: int,
        align: int,
        flip: bool,
        dist_m: float,
        angle_rad: float,
        name: str,
    ) -> Any:
        asm.ClearSelection2(True)
        ok1 = sel1_fn(False)
        ok2 = sel2_fn(True)
        err = win32.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
        mate = asm.AddMate5(
            mate_type, align, flip,
            dist_m, dist_m, dist_m,
            1.0, 1.0,
            angle_rad, angle_rad, angle_rad,
            False, False, 0,
            err,
        )
        if mate is None or err.value != 1:
            raise RuntimeError(f"Mate {name} failed: sel=({ok1},{ok2}), mate={mate is not None}, err={err.value}")
        mate.Name = name
        return mate

    def sel_asm_plane(pname: str):
        return lambda app: select_plane(asm, pname, app, 1)

    def sel_comp_feat(comp: Any, fname: str):
        def _sel(app: bool) -> bool:
            f_obj = comp.FeatureByName(fname)
            if f_obj is None:
                raise RuntimeError(f"Feature {fname} not found on {comp.Name2}")
            return bool(f_obj.Select2(app, 1))

        return _sel

    def mate_origin_to_world(comp: Any, prefix: str) -> None:
        add_mate(sel_comp_feat(comp, front_p), sel_asm_plane(asm_front), 0, 0, False, 0.0, 0.0, f"{prefix}_Front")
        add_mate(sel_comp_feat(comp, top_p), sel_asm_plane(asm_top), 0, 0, False, 0.0, 0.0, f"{prefix}_Top")
        add_mate(sel_comp_feat(comp, right_p), sel_asm_plane(asm_right), 0, 0, False, 0.0, 0.0, f"{prefix}_Right")

    # Align static assemblies strictly to World Origin (0, 0, 0)
    mate_origin_to_world(c_shaft, "Shaft_Origin")
    mate_origin_to_world(c_buffers, "PitBuffers_Origin")
    mate_origin_to_world(c_rails, "Rails_Origin")
    mate_origin_to_world(c_tbase, "TractionBase_Origin")

    # TractionSheave: Axis coincident to Sheave_Axle_Axis, Z=plane_z, Angle Mate
    add_mate(
        sel_comp_feat(c_sheave, "Wheel_Axis"),
        sel_comp_feat(c_tbase, "Sheave_Axle_Axis"),
        0, 0, False, 0.0, 0.0, "Sheave_Axis_Coinc",
    )
    add_mate(
        sel_comp_feat(c_sheave, front_p),
        sel_asm_plane(asm_front),
        5, 0, t["plane_z"] > 0.0, abs(t["plane_z"]) / 1000.0, 0.0, "Sheave_Z_Offset",
    )
    add_mate(
        sel_comp_feat(c_sheave, right_p),
        sel_asm_plane(asm_right),
        6, 0, False, 0.0, 0.0, drv["traction_sheave_angle_mate"],
    )

    # Car: X=car.cx, Z=car.cz, Y=car_vertical_mate
    add_mate(sel_comp_feat(c_car, right_p), sel_asm_plane(asm_right), 5, 0, c["cx"] > 0.0, abs(c["cx"]) / 1000.0, 0.0, "Car_X_Offset")
    add_mate(sel_comp_feat(c_car, front_p), sel_asm_plane(asm_front), 5, 0, c["cz"] > 0.0, abs(c["cz"]) / 1000.0, 0.0, "Car_Z_Offset")
    add_mate(sel_comp_feat(c_car, top_p), sel_asm_plane(asm_top), 5, 0, True, init_car_y / 1000.0, 0.0, drv["car_vertical_mate"])

    # Counterweight: X=cwt.cx, Z=cwt.cz, Y=counterweight_vertical_mate
    add_mate(sel_comp_feat(c_cwt, right_p), sel_asm_plane(asm_right), 5, 0, cwt["cx"] > 0.0, abs(cwt["cx"]) / 1000.0, 0.0, "Cwt_X_Offset")
    add_mate(sel_comp_feat(c_cwt, front_p), sel_asm_plane(asm_front), 5, 0, cwt["cz"] > 0.0, abs(cwt["cz"]) / 1000.0, 0.0, "Cwt_Z_Offset")
    add_mate(sel_comp_feat(c_cwt, top_p), sel_asm_plane(asm_top), 5, 0, True, init_cwt_y / 1000.0, 0.0, drv["counterweight_vertical_mate"])

    # Dynamic Ropes top-anchor mates (fixed at tangent drops; length varies via explicit part extrusion depth)
    add_mate(sel_comp_feat(c_car_ropes, right_p), sel_asm_plane(asm_right), 5, 0, r["car_x"] > 0.0, abs(r["car_x"]) / 1000.0, 0.0, "CarRopes_X")
    add_mate(sel_comp_feat(c_car_ropes, front_p), sel_asm_plane(asm_front), 5, 0, r["z_center"] > 0.0, abs(r["z_center"]) / 1000.0, 0.0, "CarRopes_Z")
    add_mate(sel_comp_feat(c_car_ropes, top_p), sel_asm_plane(asm_top), 5, 0, True, r["car_top_y"] / 1000.0, 0.0, "CarRopes_Y")

    add_mate(sel_comp_feat(c_cwt_ropes, right_p), sel_asm_plane(asm_right), 5, 0, r["cwt_x"] > 0.0, abs(r["cwt_x"]) / 1000.0, 0.0, "CwtRopes_X")
    add_mate(sel_comp_feat(c_cwt_ropes, front_p), sel_asm_plane(asm_front), 5, 0, r["z_center"] > 0.0, abs(r["z_center"]) / 1000.0, 0.0, "CwtRopes_Z")
    add_mate(sel_comp_feat(c_cwt_ropes, top_p), sel_asm_plane(asm_top), 5, 0, True, r["cwt_top_y"] / 1000.0, 0.0, "CwtRopes_Y")

    # Car Doors attached to CarFrame
    closed_m = d["closed_gap"] / 1000.0
    car_door_rel_z_m = abs(d["car_rel_z"]) / 1000.0
    add_mate(sel_comp_feat(c_cdl, top_p), sel_comp_feat(c_car, top_p), 0, 0, False, 0.0, 0.0, "CarDoorLeft_Y")
    add_mate(sel_comp_feat(c_cdl, front_p), sel_comp_feat(c_car, front_p), 5, 0, d["car_rel_z"] > 0.0, car_door_rel_z_m, 0.0, "CarDoorLeft_Z")
    add_mate(sel_comp_feat(c_cdl, right_p), sel_comp_feat(c_car, right_p), 5, 0, False, closed_m, 0.0, drv["car_door_left_mate"])

    add_mate(sel_comp_feat(c_cdr, top_p), sel_comp_feat(c_car, top_p), 0, 0, False, 0.0, 0.0, "CarDoorRight_Y")
    add_mate(sel_comp_feat(c_cdr, front_p), sel_comp_feat(c_car, front_p), 5, 0, d["car_rel_z"] > 0.0, car_door_rel_z_m, 0.0, "CarDoorRight_Z")
    add_mate(sel_comp_feat(c_cdr, right_p), sel_comp_feat(c_car, right_p), 5, 0, True, closed_m, 0.0, drv["car_door_right_mate"])

    # 5 Floors of Movable Hall Doors (decoupled from CarFrame via static ShaftFrame::Landing_Center_X)
    hall_z_m = abs(d["hall_z"][0]) / 1000.0
    for f in d["hall_floors"]:
        yf_m = geom["floor_elevations_mm"][f] / 1000.0
        dl = hall_lefts[f]
        dr = hall_rights[f]
        left_mate_name = drv["hall_door_left_pattern"].format(n=f)
        right_mate_name = drv["hall_door_right_pattern"].format(n=f)

        if abs(yf_m) < 1e-6:
            add_mate(sel_comp_feat(dl, top_p), sel_asm_plane(asm_top), 0, 0, False, 0.0, 0.0, f"HallDoorLeft_F{f}_Y")
            add_mate(sel_comp_feat(dr, top_p), sel_asm_plane(asm_top), 0, 0, False, 0.0, 0.0, f"HallDoorRight_F{f}_Y")
        else:
            add_mate(sel_comp_feat(dl, top_p), sel_asm_plane(asm_top), 5, 0, True, yf_m, 0.0, f"HallDoorLeft_F{f}_Y")
            add_mate(sel_comp_feat(dr, top_p), sel_asm_plane(asm_top), 5, 0, True, yf_m, 0.0, f"HallDoorRight_F{f}_Y")

        add_mate(sel_comp_feat(dl, front_p), sel_asm_plane(asm_front), 5, 0, d["hall_z"][0] > 0.0, hall_z_m, 0.0, f"HallDoorLeft_F{f}_Z")
        add_mate(sel_comp_feat(dr, front_p), sel_asm_plane(asm_front), 5, 0, d["hall_z"][0] > 0.0, hall_z_m, 0.0, f"HallDoorRight_F{f}_Z")

        add_mate(sel_comp_feat(dl, right_p), sel_comp_feat(c_shaft, "Landing_Center_X"), 5, 0, False, closed_m, 0.0, left_mate_name)
        add_mate(sel_comp_feat(dr, right_p), sel_comp_feat(c_shaft, "Landing_Center_X"), 5, 0, True, closed_m, 0.0, right_mate_name)

    asm.ForceRebuild3(False)
    asm.ViewZoomtofit2()

    # Audit world bounding boxes against specs/dimensions.yaml expectations
    expected = expected_world_bboxes(geom, init_car_y, d["closed_gap"], None, d["closed_gap"])
    audit_targets = [
        ("ShaftFrame", c_shaft),
        ("TractionSheave", c_sheave),
        ("CarFrame", c_car),
        ("Counterweight", c_cwt),
        ("CarDoorLeft", c_cdl),
        ("CarDoorRight", c_cdr),
        ("HallDoorLeft_F1", hall_lefts[1]),
        ("HallDoorRight_F1", hall_rights[1]),
        ("HallDoorLeft_F5", hall_lefts[5]),
        ("HallDoorRight_F5", hall_rights[5]),
        ("CarRopes", c_car_ropes),
        ("CwtRopes", c_cwt_ropes),
    ]
    print(f"=== World Bounding Boxes Audit (mm) at Car_Y={init_car_y}, Cwt_Y={init_cwt_y}, Doors={d['closed_gap']}mm ===")
    for key, comp in audit_targets:
        box = [round(v * 1000.0, 1) for v in comp.GetBox(False, False)]
        exp = expected[key]
        max_err = max(abs(box[i] - exp[i]) for i in range(6))
        status = "PASS" if max_err <= 0.6 else f"CHECK_FLIP(max_err={max_err:.1f}mm, exp={[round(v, 1) for v in exp]})"
        print(
            f"  {key:18s} ({comp.Name2:20s}): "
            f"X=[{box[0]:7.1f}, {box[3]:7.1f}], Y=[{box[1]:7.1f}, {box[4]:7.1f}], Z=[{box[2]:7.1f}, {box[5]:7.1f}] -> {status}"
        )

    # Reset to clean 1F datum (Car_Y=0, Cwt_Y=travel_mm) and sync dynamic ropes
    f1_car_len, f1_cwt_len = compute_rope_lengths_mm(geom, 0.0)
    asm.FeatureByName(drv["car_vertical_mate"]).GetFirstDisplayDimension.GetDimension2(0).SystemValue = 0.0
    asm.FeatureByName(drv["counterweight_vertical_mate"]).GetFirstDisplayDimension.GetDimension2(0).SystemValue = geom["travel_mm"] / 1000.0
    get_rope_length_dim(c_car_ropes, drv.get("car_ropes_length_feature", "CarRope_Extrude")).SystemValue = f1_car_len / 1000.0
    get_rope_length_dim(c_cwt_ropes, drv.get("cwt_ropes_length_feature", "CwtRope_Extrude")).SystemValue = f1_cwt_len / 1000.0
    asm.ForceRebuild3(False)
    asm.ShowNamedView2("*Isometric", 7)
    asm.ViewZoomtofit2()

    asm_path = os.path.join(ASM_DIR, "FiveFloorElevator.SLDASM")
    err = asm.SaveAs3(asm_path, 0, 1)
    dt = (time.perf_counter() - t0) * 1000.0
    print(f"[ASM] Saved {asm_path}: err={err}, components=21, total_build_time={dt:.1f}ms")
    return asm_path


if __name__ == "__main__":
    sw_obj = globals().get("sw")
    if sw_obj is None:
        _, _win32 = _import_com()
        sw_obj = _win32.Dispatch("SldWorks.Application")
        sw_obj.Visible = True
    build_assembly(sw_obj, assemble_only=("--assemble-only" in sys.argv))
