"""Multi-angle HD screenshots, SolidWorks Motion study verification, and COM-stepped
H.264 MP4 demonstration video generator for FiveFloorElevator.SLDASM.

Outputs:
  - cad/renders/01_full_isometric_3F_open.png            (full 5-floor isometric, car at 3F open)
  - cad/renders/02_landing_3F_closeup.png                (3F open doors, COP, 3F LOP, Inspection box, interlocks)
  - cad/renders/03_machine_room_closeup.png              (Siemens PLC cabinet, Overspeed governor, PM motor, sheaves)
  - cad/renders/04_pit_and_1F_closeup.png                (1F LOP + Fire Recall box, pit buffers, tension sheave, E-stop)
  - cad/renders/05_cop_lop_interlock_closeup.png         (tight closeup of COP buttons/E-Stop, 3F LOP & door coupler)
  - cad/renders/06_safety_governor_sensors_closeup.png   (left-side closeup of safety gear, limit switch & leveling sensor)
  - cad/renders/elevator_l1_demo.mp4                     (1F -> 3F open/close -> 5F open/close -> 1F; gitignored)

Usage:
  .venv\\Scripts\\python.exe cad\\scripts\\render_and_demo_elevator.py
"""

from __future__ import annotations

import math
import os
import subprocess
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
    derive_geometry,
    get_rope_length_dim,
    load_dimensions,
)
from verify_and_bench_elevator import (  # noqa: E402
    edit_rebuild,
    find_component_by_prefix,
    get_dim,
    set_pose,
)

RENDERS_DIR = os.path.join(REPO_ROOT, "cad", "renders")
FRAMES_DIR = os.path.join(REPO_ROOT, ".scratch", "cad_demo", "frames")


def _import_com() -> tuple[Any, Any]:
    import pythoncom  # type: ignore
    import win32com.client  # type: ignore

    return pythoncom, win32com.client


def convert_bmp_to_png(bmp_path: str, png_path: str) -> None:
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", bmp_path, png_path],
        check=True,
    )


def save_viewport_png(asm: Any, png_path: str, width: int = 1600, height: int = 1000) -> None:
    """Capture SolidWorks viewport as BMP and convert losslessly to PNG via ffmpeg."""
    bmp_path = png_path[:-4] + ".bmp"
    asm.GraphicsRedraw2()
    ok = asm.SaveBMP(bmp_path, width, height)
    if not ok or not os.path.exists(bmp_path):
        # Fallback to native PNG SaveAs3
        asm.SaveAs3(png_path, 0, 2)
        return
    convert_bmp_to_png(bmp_path, png_path)
    try:
        os.remove(bmp_path)
    except OSError:
        pass


def set_camera_look_at(
    sw_app: Any,
    asm: Any,
    target_mm: tuple[float, float, float],
    yaw_deg: float,
    pitch_deg: float,
    view_span_m: float,
) -> None:
    """Position SolidWorks ModelView camera with exact orientation, center, and zoom scale.

    Creates a clean right-handed view rotation matrix (yaw around +Y, then pitch down)
    looking at target_mm (in mm), with vertical world span roughly view_span_m (in meters).
    """
    pythoncom, win32 = _import_com()
    view = asm.ActiveView
    if view is None:
        return

    # Ensure Shaded With Edges (swViewDisplayMode_ShadedWithEdges = 5) for crisp industrial color & edges
    try:
        view.DisplayMode = 5
    except Exception:
        pass

    # Mutate existing Orientation3 & Translation3 Math objects directly via ArrayData (zero GetMathUtility quirks)
    y_rad = math.radians(yaw_deg)
    p_rad = math.radians(pitch_deg)
    # Camera right vector in world coords (yaw=0 -> front +Z looking toward -Z; yaw>0 -> front-right)
    rx, ry, rz = math.cos(y_rad), 0.0, -math.sin(y_rad)
    # Camera backward (out of screen) vector
    bx = math.sin(y_rad) * math.cos(p_rad)
    by = math.sin(p_rad)
    bz = math.cos(y_rad) * math.cos(p_rad)
    # Camera up = b x r
    ux = by * rz - bz * ry
    uy = bz * rx - bx * rz
    uz = bx * ry - by * rx

    # SolidWorks MathTransform 16-element array (column-major basis [right, up, back])
    xform_arr = [
        rx, ux, bx,
        ry, uy, by,
        rz, uz, bz,
        0.0, 0.0, 0.0,
        1.0,
        0.0, 0.0, 0.0,
    ]
    rot = view.Orientation3
    rot.ArrayData = win32.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, xform_arr)
    view.Orientation3 = rot

    # Calibrate scale from viewport pixel height (approx 0.24 m / view_span_m)
    scale = 0.24 / max(view_span_m, 0.5)
    view.Scale2 = scale

    # SolidWorks ModelView Translation3 places world origin at screen coords (tx_s, ty_s, tz_s)
    # relative to viewport center, shifted right slightly by FeatureManager tree (~0.030 m).
    # First measure viewport center offset using FrameWidth/FrameHeight (or pure -R*target*scale):
    tx, ty, tz = target_mm[0] / 1000.0, target_mm[1] / 1000.0, target_mm[2] / 1000.0
    vx = -(rx * tx + ry * ty + rz * tz) * scale
    vy = -(ux * tx + uy * ty + uz * tz) * scale
    vz = -(bx * tx + by * ty + bz * tz) * scale
    vec = view.Translation3
    vec.ArrayData = win32.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, [vx, vy, vz])
    view.Translation3 = vec
    asm.GraphicsRedraw2()


def verify_motion_study(sw_app: Any, asm: Any) -> dict[str, Any]:
    """Verify SolidWorks Motion add-in load & MotionStudyManager on the full 21-component assembly."""
    pythoncom, win32 = _import_com()
    motion_dll = r"C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\cmotionsw.dll"
    load_rc = sw_app.LoadAddIn(motion_dll) if os.path.exists(motion_dll) else -1
    info: dict[str, Any] = {"dll_exists": os.path.exists(motion_dll), "load_rc": int(load_rc)}
    try:
        ext = asm.Extension
        dispid = ext._oleobj_.GetIDsOfNames("GetMotionStudyManager")
        msm = win32.Dispatch(ext._oleobj_.Invoke(dispid, 0, pythoncom.DISPATCH_METHOD, True))
        cnt = com_get(msm, "GetMotionStudyCount")
        names = com_get(msm, "GetMotionStudyNames")
        info["study_count"] = cnt
        info["study_names"] = list(names) if names else []
        if names:
            ms = msm.GetMotionStudy(names[0])
            ms.StudyType = 1  # 1 = Animation
            com_get(ms, "Activate")
            info["active_study"] = names[0]
            info["study_type_animation_ok"] = int(ms.StudyType) == 1
    except Exception as exc:
        info["error"] = str(exc)
    print(f"[MOTION VERIFY] {info}")
    return info


def build_demo_trajectory(geom: dict[str, Any]) -> list[tuple[float, float, int | None, float]]:
    """Build smooth 1F -> 3F open/hold/close -> 5F open/hold/close -> 1F trajectory (~125 frames)."""
    elevs = geom["floor_elevations_mm"]
    closed = geom["doors"]["closed_gap"]
    max_open = geom["doors"]["max_stroke"]
    traj: list[tuple[float, float, int | None, float]] = []

    def linspace(a: float, b: float, n: int) -> list[float]:
        if n <= 1:
            return [b]
        return [a + (b - a) * (i / (n - 1)) for i in range(n)]

    # 1. Start at 1F closed (brief hold)
    for _ in range(5):
        traj.append((elevs[1], closed, None, closed))
    # 2. Ascend 1F -> 3F (24 frames)
    for y in linspace(elevs[1], elevs[3], 24)[1:]:
        traj.append((y, closed, None, closed))
    # 3. 3F doors open (10), hold (8), close (10)
    for d in linspace(closed, max_open, 10)[1:]:
        traj.append((elevs[3], d, 3, d))
    for _ in range(8):
        traj.append((elevs[3], max_open, 3, max_open))
    for d in linspace(max_open, closed, 10)[1:]:
        traj.append((elevs[3], d, 3, d))
    # 4. Ascend 3F -> 5F (24 frames)
    for y in linspace(elevs[3], elevs[5], 24)[1:]:
        traj.append((y, closed, None, closed))
    # 5. 5F doors open (10), hold (8), close (10)
    for d in linspace(closed, max_open, 10)[1:]:
        traj.append((elevs[5], d, 5, d))
    for _ in range(8):
        traj.append((elevs[5], max_open, 5, max_open))
    for d in linspace(max_open, closed, 10)[1:]:
        traj.append((elevs[5], d, 5, d))
    # 6. Return 5F -> 1F (28 frames) + hold (5)
    for y in linspace(elevs[5], elevs[1], 28)[1:]:
        traj.append((y, closed, None, closed))
    for _ in range(5):
        traj.append((elevs[1], closed, None, closed))
    return traj


def run_demo(sw_app: Any, spec_path: str = SPEC_PATH, shots_only: bool = False) -> None:
    os.makedirs(RENDERS_DIR, exist_ok=True)
    os.makedirs(FRAMES_DIR, exist_ok=True)

    # Reopen FiveFloorElevator.SLDASM cleanly so the Model tab (not Motion Study tab) is guaranteed active
    asm_path = os.path.join(ASM_DIR, "FiveFloorElevator.SLDASM")
    if sw_app.ActiveDoc is not None:
        sw_app.CloseDoc(com_get(sw_app.ActiveDoc, "GetTitle"))
    asm = sw_app.OpenDoc(asm_path, 2)
    if asm is None:
        raise RuntimeError(f"Failed to open assembly: {asm_path}")

    spec = load_dimensions(spec_path)
    geom = derive_geometry(spec)
    drv = geom["drivers"]
    closed_mm = geom["doors"]["closed_gap"]
    max_open_mm = geom["doors"]["max_stroke"]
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
    c_car_ropes.SetSuppression2(2)
    c_cwt_ropes.SetSuppression2(2)
    edit_rebuild(asm)
    rope_dims = {
        "car": get_rope_length_dim(c_car_ropes, drv.get("car_ropes_length_feature", "CarRope_Extrude")),
        "cwt": get_rope_length_dim(c_cwt_ropes, drv.get("cwt_ropes_length_feature", "CwtRope_Extrude")),
    }

    # Hide reference planes, axes, origins & sketches for clean industrial photography
    try:
        asm.SetUserPreferenceToggle(15, False)  # swDisplayPlanes
        asm.SetUserPreferenceToggle(13, False)  # swDisplayAxes
        asm.SetUserPreferenceToggle(14, False)  # swDisplayTemporaryAxes
        asm.SetUserPreferenceToggle(17, False)  # swDisplaySketches
        asm.SetUserPreferenceToggle(19, False)  # swDisplayOrigins
    except Exception:
        pass

    # 1. Capture 6 multi-angle HD screenshots (on Model tab with Shaded With Edges)
    print("=== Capturing 6 Multi-Angle HD Screenshots ===")
    # Shot 1: Centered full 5-floor isometric at 3F Open (shows plaques, LOPs, PLC cabinet, governor, pit buffers)
    set_pose(dims, rope_dims, geom, elevs[3], max_open_mm, 3, max_open_mm)
    edit_rebuild(asm)
    set_camera_look_at(sw_app, asm, target_mm=(0.0, 7800.0, 0.0), yaw_deg=28.0, pitch_deg=12.0, view_span_m=22.8)
    shot1 = os.path.join(RENDERS_DIR, "01_full_isometric_3F_open.png")
    save_viewport_png(asm, shot1, 1600, 1000)
    print(f"  Saved {shot1}")

    # Shot 2: 3F landing close-up (open doors, COP, 3F dual LOP, car-top inspection box, door coupler & CWT)
    set_camera_look_at(sw_app, asm, target_mm=(50.0, elevs[3] + 1250.0, 150.0), yaw_deg=24.0, pitch_deg=8.0, view_span_m=3.6)
    shot2 = os.path.join(RENDERS_DIR, "02_landing_3F_closeup.png")
    save_viewport_png(asm, shot2, 1600, 1000)
    print(f"  Saved {shot2}")

    # Shot 3: Top machine room close-up (Siemens PLC cabinet, overspeed governor, PM motor, brake, sheaves)
    set_camera_look_at(sw_app, asm, target_mm=(-120.0, 17050.0, -220.0), yaw_deg=26.0, pitch_deg=18.0, view_span_m=3.4)
    shot3 = os.path.join(RENDERS_DIR, "03_machine_room_closeup.png")
    save_viewport_png(asm, shot3, 1600, 1000)
    print(f"  Saved {shot3}")

    # Shot 5 (captured while still at 3F Open): tight closeup of complete COP inside cabin, 3F LOP & coupler/interlock
    set_camera_look_at(sw_app, asm, target_mm=(-280.0, elevs[3] + 1420.0, 460.0), yaw_deg=34.0, pitch_deg=4.0, view_span_m=2.0)
    shot5 = os.path.join(RENDERS_DIR, "05_cop_lop_interlock_closeup.png")
    save_viewport_png(asm, shot5, 1600, 1000)
    print(f"  Saved {shot5}")

    # Shot 4: Pit & 1F close-up (1F single-UP LOP, 1F Fire Recall box, pit buffers, tension sheave & pit E-stop)
    set_pose(dims, rope_dims, geom, elevs[1], max_open_mm, 1, max_open_mm)
    edit_rebuild(asm)
    set_camera_look_at(sw_app, asm, target_mm=(-80.0, 420.0, 100.0), yaw_deg=26.0, pitch_deg=10.0, view_span_m=4.6)
    shot4 = os.path.join(RENDERS_DIR, "04_pit_and_1F_closeup.png")
    save_viewport_png(asm, shot4, 1600, 1000)
    print(f"  Saved {shot4}")

    # Shot 6: Left-side technical close-up (leveling vane/sensor, car-top inspection box, safety gear, limit switch & tension sheave)
    set_camera_look_at(sw_app, asm, target_mm=(-780.0, 760.0, 80.0), yaw_deg=-58.0, pitch_deg=11.0, view_span_m=4.7)
    shot6 = os.path.join(RENDERS_DIR, "06_safety_governor_sensors_closeup.png")
    save_viewport_png(asm, shot6, 1600, 1000)
    print(f"  Saved {shot6}")

    if shots_only:
        set_pose(dims, rope_dims, geom, elevs[1], closed_mm, None, closed_mm)
        edit_rebuild(asm)
        return

    # 2. Record COM-stepped 1F -> 3F -> 5F -> 1F H.264 MP4 demonstration video
    print("=== Recording COM-Stepped L1 Demo Video (1F -> 3F -> 5F -> 1F) ===")
    traj = build_demo_trajectory(geom)
    # Clean stale frames
    for fn in os.listdir(FRAMES_DIR):
        if fn.endswith(".bmp"):
            os.remove(os.path.join(FRAMES_DIR, fn))

    # Centered full-shaft view covering pit through machine room cleanly
    set_camera_look_at(sw_app, asm, target_mm=(0.0, 7800.0, 0.0), yaw_deg=28.0, pitch_deg=12.0, view_span_m=22.8)
    t0 = time.perf_counter()
    for idx, step in enumerate(traj):
        set_pose(dims, rope_dims, geom, *step)
        edit_rebuild(asm)
        asm.GraphicsRedraw2()
        frame_bmp = os.path.join(FRAMES_DIR, f"frame_{idx:04d}.bmp")
        asm.SaveBMP(frame_bmp, 1280, 720)
    rec_s = time.perf_counter() - t0
    print(f"  Captured {len(traj)} frames in {rec_s:.2f}s ({len(traj) / rec_s:.2f} fps capture)")

    mp4_path = os.path.join(RENDERS_DIR, "elevator_l1_demo.mp4")
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-framerate", "15",
            "-i", os.path.join(FRAMES_DIR, "frame_%04d.bmp"),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
            mp4_path,
        ],
        check=True,
    )
    mp4_kb = os.path.getsize(mp4_path) / 1024.0
    print(f"[VIDEO] Saved {mp4_path} ({mp4_kb:.1f} KB, {len(traj)} frames @ 15 fps = {len(traj)/15.0:.1f}s)")

    # Restore clean 1F closed pose and isometric view, then verify SolidWorks Motion add-in last
    set_pose(dims, rope_dims, geom, elevs[1], closed_mm, None, closed_mm)
    edit_rebuild(asm)
    asm.ShowNamedView2("*Isometric", 7)
    asm.ViewZoomtofit2()
    # 3. Verify SolidWorks Motion add-in on full 21-component assembly
    verify_motion_study(sw_app, asm)


if __name__ == "__main__":
    sw_obj = globals().get("sw")
    if sw_obj is None:
        _, _win32 = _import_com()
        sw_obj = _win32.Dispatch("SldWorks.Application")
        sw_obj.Visible = True
    run_demo(sw_obj, shots_only=("--shots-only" in sys.argv))
