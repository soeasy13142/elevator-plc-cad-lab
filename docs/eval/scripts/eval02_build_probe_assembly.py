"""Eval-02 SolidWorks 1:1 minimal elevator probe part & assembly builder.

Generates 4 simplified 1:1 millimeter-scale probe parts (16.5 m shaft, car,
left/right center-opening doors) and assembles them with verified Plane-to-Plane
mates (Car_Y_Dist, DoorLeft_Dist, DoorRight_Dist) into an external probe folder.

Usage:
  1) Inside solidworks MCP execute_python:
       exec(open(r"docs/eval/scripts/eval02_build_probe_assembly.py", encoding="utf-8").read())
  2) Standalone with pywin32 installed:
       python docs/eval/scripts/eval02_build_probe_assembly.py
"""

from __future__ import annotations

import os
import time
from typing import Any

import pythoncom
import win32com.client

OUT_DIR = os.environ.get(
    "ELEVATOR_SW_PROBE_DIR",
    os.path.abspath(
        os.path.join(
            os.path.dirname(__file__) if "__file__" in globals() else os.getcwd(),
            "..",
            "..",
            "..",
            "..",
            "elevator-phase0-probes",
            "sw-probe",
        )
    ),
)
PART_TPL = r"C:\ProgramData\SOLIDWORKS\SOLIDWORKS 2026\templates\gb_part.prtdot"
ASM_TPL = r"C:\ProgramData\SOLIDWORKS\SOLIDWORKS 2026\templates\gb_assembly.asmdot"
NULL_DISPATCH = win32com.client.VARIANT(pythoncom.VT_DISPATCH, None)


def _get_ref_planes(model: Any) -> list[str]:
    """Return [Front, Top, Right] reference plane names regardless of UI locale."""
    planes: list[str] = []
    feat = model.FirstFeature
    while feat is not None:
        ftype = feat.GetTypeName2
        if callable(ftype):
            ftype = ftype()
        if ftype == "RefPlane":
            planes.append(feat.Name)
            if len(planes) == 3:
                break
        feat = feat.GetNextFeature
    return planes


def _verify_and_save_part(sw_app: Any, model: Any, path: str) -> tuple[int, list[float], int]:
    model.ForceRebuild3(False)
    bodies = model.GetBodies2(0, True)
    body_count = len(bodies) if bodies else 0
    dims_mm: list[float] = []
    if body_count > 0:
        b = bodies[0].GetBodyBox
        if callable(b):
            b = b()
        dims_mm = [
            round((b[3] - b[0]) * 1000.0, 2),
            round((b[4] - b[1]) * 1000.0, 2),
            round((b[5] - b[2]) * 1000.0, 2),
        ]
    err = model.SaveAs3(path, 0, 1)
    sw_app.CloseDoc(model.GetTitle)
    return body_count, dims_mm, err


def _create_rect_part(
    sw_app: Any, filename: str, x1_mm: float, z1_mm: float, x2_mm: float, z2_mm: float, height_mm: float
) -> None:
    model = sw_app.NewDocument(PART_TPL, 0, 0, 0)
    planes = _get_ref_planes(model)
    model.Extension.SelectByID2(planes[1], "PLANE", 0.0, 0.0, 0.0, False, 0, NULL_DISPATCH, 0)
    sm = model.SketchManager
    sm.InsertSketch(True)
    # On SolidWorks Top Plane, sketch Y = -model Z
    sm.CreateCornerRectangle(
        x1_mm / 1000.0, -z2_mm / 1000.0, 0.0,
        x2_mm / 1000.0, -z1_mm / 1000.0, 0.0,
    )
    sm.InsertSketch(True)
    model.FeatureManager.FeatureExtrusion2(
        True, False, False, 0, 0, height_mm / 1000.0, 0.0,
        False, False, False, False, 0.0, 0.0,
        False, False, False, False, True, True, True, 0, 0.0, False,
    )
    bc, dims, err = _verify_and_save_part(sw_app, model, os.path.join(OUT_DIR, filename))
    print(f"[PART] {filename}: bodies={bc}, dims_mm={dims}, save_err={err}")


def _create_shaft_part(sw_app: Any, filename: str) -> None:
    model = sw_app.NewDocument(PART_TPL, 0, 0, 0)
    planes = _get_ref_planes(model)
    model.Extension.SelectByID2(planes[1], "PLANE", 0.0, 0.0, 0.0, False, 0, NULL_DISPATCH, 0)
    sm = model.SketchManager
    sm.InsertSketch(True)
    pts_xz = [
        (-1000, 1000), (-1000, -1000), (1000, -1000), (1000, 1000),
        (920, 1000), (920, -920), (-920, -920), (-920, 1000),
    ]
    for i in range(len(pts_xz)):
        x1, z1 = pts_xz[i]
        x2, z2 = pts_xz[(i + 1) % len(pts_xz)]
        sm.CreateLine(x1 / 1000.0, -z1 / 1000.0, 0.0, x2 / 1000.0, -z2 / 1000.0, 0.0)
    sm.InsertSketch(True)
    model.FeatureManager.FeatureExtrusion2(
        True, False, False, 0, 0, 16500.0 / 1000.0, 0.0,
        False, False, False, False, 0.0, 0.0,
        False, False, False, False, True, True, True, 0, 0.0, False,
    )
    bc, dims, err = _verify_and_save_part(sw_app, model, os.path.join(OUT_DIR, filename))
    print(f"[PART] {filename}: bodies={bc}, dims_mm={dims}, save_err={err}")


def build_all(sw_app: Any) -> str:
    os.makedirs(OUT_DIR, exist_ok=True)
    while sw_app.GetDocumentCount > 0:
        d = sw_app.ActiveDoc
        if d is None:
            break
        sw_app.CloseDoc(d.GetTitle)

    t0 = time.perf_counter()
    _create_shaft_part(sw_app, "Shaft_Probe.SLDPRT")
    _create_rect_part(sw_app, "Car_Probe.SLDPRT", -700, -700, 700, 700, 2300)
    _create_rect_part(sw_app, "DoorLeft_Probe.SLDPRT", -450, 0, 0, 40, 2100)
    _create_rect_part(sw_app, "DoorRight_Probe.SLDPRT", 0, 0, 450, 40, 2100)

    part_files = [
        "Shaft_Probe.SLDPRT",
        "Car_Probe.SLDPRT",
        "DoorLeft_Probe.SLDPRT",
        "DoorRight_Probe.SLDPRT",
    ]
    opened_titles = [sw_app.OpenDoc(os.path.join(OUT_DIR, pf), 1).GetTitle for pf in part_files]
    ref_planes = _get_ref_planes(sw_app.ActiveDoc)
    front_p, top_p, right_p = ref_planes[0], ref_planes[1], ref_planes[2]

    asm = sw_app.NewDocument(ASM_TPL, 0, 0, 0)
    # Place Shaft bbox center at Y=8.25 m so shaft bottom (1F floor) aligns with World Y=0
    c_shaft = asm.AddComponent5(os.path.join(OUT_DIR, "Shaft_Probe.SLDPRT"), 0, "", False, "", 0.0, 8.25, 0.0)
    c_car = asm.AddComponent5(os.path.join(OUT_DIR, "Car_Probe.SLDPRT"), 0, "", False, "", 0.0, 1.5, 0.0)
    c_dl = asm.AddComponent5(os.path.join(OUT_DIR, "DoorLeft_Probe.SLDPRT"), 0, "", False, "", -0.25, 1.5, 0.74)
    c_dr = asm.AddComponent5(os.path.join(OUT_DIR, "DoorRight_Probe.SLDPRT"), 0, "", False, "", 0.25, 1.5, 0.74)

    for title in opened_titles:
        sw_app.CloseDoc(title)

    def add_mate(c1: Any, p1: str, c2: Any, p2: str, mtype: int, dist_m: float, flip: bool, name: str) -> None:
        asm.ClearSelection2(True)
        c1.FeatureByName(p1).Select2(False, 1)
        c2.FeatureByName(p2).Select2(True, 1)
        err = win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
        mate = asm.AddMate5(
            mtype, 0, flip, dist_m, dist_m, dist_m, 1.0, 1.0, 0.0, 0.0, 0.0, False, False, 0, err
        )
        if mate is not None:
            mate.Name = name

    add_mate(c_car, right_p, c_shaft, right_p, 0, 0.0, False, "Car_X_Center")
    add_mate(c_car, front_p, c_shaft, front_p, 0, 0.0, False, "Car_Z_Center")
    add_mate(c_car, top_p, c_shaft, top_p, 5, 0.0, True, "Car_Y_Dist")

    add_mate(c_dl, top_p, c_car, top_p, 0, 0.0, False, "DoorLeft_Y_Align")
    add_mate(c_dl, front_p, c_car, front_p, 5, 0.720, True, "DoorLeft_Z_Offset")
    add_mate(c_dl, right_p, c_car, right_p, 5, 0.002, False, "DoorLeft_Dist")

    add_mate(c_dr, top_p, c_car, top_p, 0, 0.0, False, "DoorRight_Y_Align")
    add_mate(c_dr, front_p, c_car, front_p, 5, 0.720, True, "DoorRight_Z_Offset")
    add_mate(c_dr, right_p, c_car, right_p, 5, 0.002, True, "DoorRight_Dist")

    asm.ForceRebuild3(False)
    asm.ViewZoomtofit2()
    asm_path = os.path.join(OUT_DIR, "Elevator_Probe.SLDASM")
    err = asm.SaveAs3(asm_path, 0, 1)
    print(f"[ASM] Saved {asm_path}: err={err}, elapsed={(time.perf_counter()-t0)*1000.0:.1f}ms")
    return asm_path


if __name__ == "__main__":
    sw_obj = globals().get("sw")
    if sw_obj is None:
        sw_obj = win32com.client.Dispatch("SldWorks.Application")
    build_all(sw_obj)
