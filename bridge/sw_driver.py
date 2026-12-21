"""SolidWorks 2026 STA COM real-time driver for FiveFloorElevator.SLDASM.

Follows .agents/skills/solidworks-elevator-com/SKILL.md and ADR-0003:
  - Dedicated COM STA thread (pythoncom.CoInitialize / CoUninitialize)
  - Drives all 15 contract mates + 2 optional dynamic rope extrusions from specs/dimensions.yaml
  - Latest-frame-only sync (no backlog) + deadband dirty-check (zero CPU/rebuild when idle)
  - Safe clamping of [0, 12000] mm travel & [2, 450] mm door bounds so overtravel fault
    injection (TC-15) never flips SolidWorks distance mates
  - Resilient RPC_E_CALL_REJECTED retry when user interactively orbits SolidWorks viewport
  - Thread-safe world AABB probe for automated L2 closed-loop coordinate verification
"""

from __future__ import annotations

import collections
import math
import os
import statistics
import threading
import time
from dataclasses import dataclass
from typing import Any

import yaml

from bridge.protocol import ElevatorSnapshot

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_SPEC_PATH = os.path.join(REPO_ROOT, "specs", "dimensions.yaml")
DEFAULT_ASM_PATH = os.path.join(REPO_ROOT, "cad", "assemblies", "FiveFloorElevator.SLDASM")


def _com_get(obj: Any, attr: str) -> Any:
    v = getattr(obj, attr)
    return v() if callable(v) else v


def _get_feature_first_dim(feat: Any) -> Any:
    import pythoncom
    import win32com.client

    dispid = feat._oleobj_.GetIDsOfNames("GetFirstDisplayDimension")
    disp = win32com.client.Dispatch(feat._oleobj_.Invoke(dispid, 0, pythoncom.DISPATCH_METHOD, True))
    return disp.GetDimension2(0)


def _find_component_by_prefix(asm: Any, prefix: str) -> Any:
    for comp in asm.GetComponents(True) or []:
        if comp.Name2.startswith(prefix):
            return comp
    raise RuntimeError(f"Component starting with {prefix!r} not found in SolidWorks assembly")


def _get_rope_length_dim(comp: Any, feat_name: str) -> Any:
    feat = comp.FeatureByName(feat_name)
    if feat is None:
        raise RuntimeError(f"Rope feature {feat_name!r} not found on {comp.Name2}")
    return _get_feature_first_dim(feat)


@dataclass
class SWPose:
    car_pos_mm: float
    cwt_pos_mm: float
    car_door_mm: float
    hall_doors_mm: tuple[float, float, float, float, float]
    sheave_deg: float
    clamped: bool = False


class SolidWorksDriver:
    """Background STA COM worker driving FiveFloorElevator.SLDASM from latest PLC Telemetry."""

    def __init__(
        self,
        *,
        spec_path: str = DEFAULT_SPEC_PATH,
        asm_path: str = DEFAULT_ASM_PATH,
        ropes_enabled: bool = True,
        deadband_mm: float = 0.25,
    ) -> None:
        self.spec_path = spec_path
        self.asm_path = asm_path
        self.deadband_mm = deadband_mm

        with open(spec_path, "r", encoding="utf-8") as fh:
            self._spec = yaml.safe_load(fh)
        self._drv = self._spec["cad_mate_drivers"]
        self._travel_mm = float(self._spec["building"]["travel_mm"])
        self._closed_gap_mm = float(self._spec["doors"]["closed_half_gap_mm"])
        self._max_stroke_mm = float(self._spec["doors"]["max_leaf_stroke_mm"])
        self._hall_floors = [int(f) for f in self._spec["doors"]["hall_doors"]["floors"]]
        self._floor_elevs = {
            int(k): float(v) for k, v in self._spec["building"]["floor_elevations_mm"].items()
        }
        car_h = float(self._spec["car"]["height_mm"])
        sling_h = float(self._spec["car"]["roof_sling_height_mm"])
        cwt_h = float(self._spec["counterweight"]["height_mm"])
        t = self._spec["traction_machine"]
        self._car_rope_top_y = float(t["traction_sheave"]["axle_y_mm"]) - 2.0
        self._cwt_rope_top_y = float(t["deflector_sheave"]["axle_y_mm"]) - 2.0
        self._car_total_h = car_h + sling_h
        self._cwt_h = cwt_h

        self._lock = threading.Lock()
        self._wakeup = threading.Event()
        self._stop_evt = threading.Event()
        self._ready_evt = threading.Event()
        self._thread: threading.Thread | None = None

        self._desired_ropes = bool(ropes_enabled)
        self._applied_ropes: bool | None = None
        self._paused = False
        self._latest_pose: SWPose | None = None
        self._applied_pose: SWPose | None = None
        self._force_rebuild_once = False

        # BBox inspection request (fulfilled synchronously on STA thread)
        self._bbox_req_evt = threading.Event()
        self._bbox_done_evt = threading.Event()
        self._bbox_result: dict[str, list[float]] | None = None
        self._bbox_error: str | None = None

        # Runtime status & performance metrics
        self._connected = False
        self._sw_version = ""
        self._last_error = ""
        self._rebuilds_count = 0
        self._skipped_idle_count = 0
        self._com_retry_count = 0
        self._last_rebuild_ms = 0.0
        self._rebuild_window_ms: collections.deque[float] = collections.deque(maxlen=60)
        self._last_sync_ts = 0.0

    def start(self, wait_ready_s: float = 20.0) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_evt.clear()
        self._ready_evt.clear()
        self._thread = threading.Thread(target=self._run, name="SolidWorksCOM-STA", daemon=True)
        self._thread.start()
        self._ready_evt.wait(timeout=wait_ready_s)

    def stop(self, timeout_s: float = 5.0) -> None:
        self._stop_evt.set()
        self._wakeup.set()
        if self._thread is not None:
            self._thread.join(timeout=timeout_s)
            self._thread = None

    def submit_snapshot(self, snap: ElevatorSnapshot) -> None:
        car_clamped = max(0.0, min(self._travel_mm, float(snap.car_pos_mm)))
        cwt_clamped = max(0.0, min(self._travel_mm, float(snap.cwt_pos_mm)))
        was_clamped = (
            abs(car_clamped - snap.car_pos_mm) > 0.01 or abs(cwt_clamped - snap.cwt_pos_mm) > 0.01
        )
        car_door = max(self._closed_gap_mm, min(self._max_stroke_mm, float(snap.car_door_open_mm)))
        hall_doors = tuple(
            max(self._closed_gap_mm, min(self._max_stroke_mm, float(v)))
            for v in snap.hall_door_open_mm[:5]
        )
        pose = SWPose(
            car_pos_mm=car_clamped,
            cwt_pos_mm=cwt_clamped,
            car_door_mm=car_door,
            hall_doors_mm=hall_doors,  # type: ignore[arg-type]
            sheave_deg=float(snap.sheave_angle_deg) % 360.0,
            clamped=was_clamped,
        )
        with self._lock:
            self._latest_pose = pose
        self._wakeup.set()

    def set_ropes_enabled(self, enabled: bool) -> None:
        with self._lock:
            self._desired_ropes = bool(enabled)
            self._force_rebuild_once = True
        self._wakeup.set()

    def set_paused(self, paused: bool) -> None:
        with self._lock:
            self._paused = bool(paused)
            if not self._paused:
                self._force_rebuild_once = True
        self._wakeup.set()

    def request_world_bboxes(self, timeout_s: float = 8.0) -> dict[str, list[float]]:
        """Force-sync latest pose on STA thread and return component world AABBs in mm."""
        with self._lock:
            if not self._connected:
                raise RuntimeError(f"SolidWorks driver not connected: {self._last_error}")
            self._force_rebuild_once = True
            self._bbox_result = None
            self._bbox_error = None
            self._bbox_done_evt.clear()
            self._bbox_req_evt.set()
        self._wakeup.set()
        if not self._bbox_done_evt.wait(timeout=timeout_s):
            raise TimeoutError("Timed out waiting for SolidWorks world AABB probe")
        if self._bbox_error:
            raise RuntimeError(self._bbox_error)
        return dict(self._bbox_result or {})

    def get_metrics(self) -> dict[str, Any]:
        with self._lock:
            win = list(self._rebuild_window_ms)
            mean_ms = statistics.mean(win) if win else 0.0
            p95_ms = sorted(win)[max(0, int(len(win) * 0.95) - 1)] if win else 0.0
            est_fps = (1000.0 / mean_ms) if mean_ms > 0.0 else 0.0
            return {
                "enabled": True,
                "connected": self._connected,
                "version": self._sw_version,
                "ropes_enabled": self._desired_ropes,
                "paused": self._paused,
                "clamped": bool(self._applied_pose.clamped) if self._applied_pose else False,
                "rebuilds_count": self._rebuilds_count,
                "skipped_idle_count": self._skipped_idle_count,
                "com_retry_count": self._com_retry_count,
                "last_rebuild_ms": round(self._last_rebuild_ms, 2),
                "mean_rebuild_ms": round(mean_ms, 2),
                "p95_rebuild_ms": round(p95_ms, 2),
                "est_fps": round(est_fps, 2),
                "last_error": self._last_error,
                "applied_car_pos_mm": round(self._applied_pose.car_pos_mm, 2) if self._applied_pose else None,
                "applied_car_door_mm": round(self._applied_pose.car_door_mm, 2) if self._applied_pose else None,
            }

    def _pose_changed(self, prev: SWPose | None, curr: SWPose) -> bool:
        if prev is None:
            return True
        if abs(curr.car_pos_mm - prev.car_pos_mm) >= self.deadband_mm:
            return True
        if abs(curr.cwt_pos_mm - prev.cwt_pos_mm) >= self.deadband_mm:
            return True
        if abs(curr.car_door_mm - prev.car_door_mm) >= self.deadband_mm:
            return True
        for a, b in zip(prev.hall_doors_mm, curr.hall_doors_mm):
            if abs(a - b) >= self.deadband_mm:
                return True
        ang_diff = abs(curr.sheave_deg - prev.sheave_deg)
        ang_diff = min(ang_diff, 360.0 - ang_diff)
        if ang_diff >= 0.2:
            return True
        return False

    def _compute_rope_lengths_mm(self, car_y_mm: float, cwt_y_mm: float) -> tuple[float, float]:
        car_len = max(50.0, self._car_rope_top_y - (car_y_mm + self._car_total_h) - 2.0)
        cwt_len = max(50.0, self._cwt_rope_top_y - (cwt_y_mm + self._cwt_h) - 2.0)
        return car_len, cwt_len

    def _ensure_model_tab(self, asm: Any) -> None:
        """Switch away from Motion Study tab (which locks viewport at t=0) back to Model tab."""
        import pythoncom

        try:
            mvm = asm.ModelViewManager
            if mvm is not None:
                dispid = mvm._oleobj_.GetIDsOfNames("ActivateModelTab")
                mvm._oleobj_.Invoke(dispid, 0, pythoncom.DISPATCH_METHOD, True)
        except Exception:
            pass

    def _open_or_attach_assembly(self, sw_app: Any) -> Any:
        asm = sw_app.ActiveDoc
        target_base = os.path.basename(self.asm_path).lower()
        if asm is not None:
            title = str(_com_get(asm, "GetTitle")).lower()
            path_name = str(_com_get(asm, "GetPathName")).lower()
            if target_base in title or target_base in path_name:
                self._ensure_model_tab(asm)
                return asm
        # Try GetOpenDocumentByName before OpenDoc
        opened = sw_app.GetOpenDocumentByName(self.asm_path)
        if opened is not None:
            sw_app.ActivateDoc(_com_get(opened, "GetTitle"))
            self._ensure_model_tab(opened)
            return opened
        if not os.path.exists(self.asm_path):
            raise FileNotFoundError(f"Assembly not found: {self.asm_path}")
        asm = sw_app.OpenDoc(self.asm_path, 2)  # 2 = swDocASSEMBLY
        if asm is None:
            raise RuntimeError(f"SolidWorks failed to open assembly: {self.asm_path}")
        self._ensure_model_tab(asm)
        return asm

    def _resolve_drivers(self, asm: Any) -> tuple[dict[str, Any], Any, Any]:
        mate_names = [
            self._drv["car_vertical_mate"],
            self._drv["counterweight_vertical_mate"],
            self._drv["car_door_left_mate"],
            self._drv["car_door_right_mate"],
            self._drv["traction_sheave_angle_mate"],
        ]
        for f in self._hall_floors:
            mate_names.append(self._drv["hall_door_left_pattern"].format(n=f))
            mate_names.append(self._drv["hall_door_right_pattern"].format(n=f))

        dims: dict[str, Any] = {}
        for mn in mate_names:
            feat = asm.FeatureByName(mn)
            if feat is None:
                raise RuntimeError(f"Driving mate {mn!r} not found in {self.asm_path}")
            dims[mn] = _get_feature_first_dim(feat)

        c_car_ropes = _find_component_by_prefix(asm, "CarRopes")
        c_cwt_ropes = _find_component_by_prefix(asm, "CwtRopes")
        return dims, c_car_ropes, c_cwt_ropes

    def _read_bboxes_locked_sta(self, asm: Any) -> dict[str, list[float]]:
        result: dict[str, list[float]] = {}
        for comp in asm.GetComponents(True) or []:
            name = comp.Name2
            raw_box = comp.GetBox(False, False)
            if not raw_box:
                continue
            box = [round(v * 1000.0, 2) for v in raw_box]
            if name.startswith("CarFrame"):
                result["CarFrame"] = box
            elif name.startswith("Counterweight"):
                result["Counterweight"] = box
            elif name.startswith("CarDoorLeft"):
                result["CarDoorLeft"] = box
            elif name.startswith("CarDoorRight"):
                result["CarDoorRight"] = box
            elif name.startswith("TractionSheave"):
                result["TractionSheave"] = box
            elif name.startswith("CarRopes"):
                result["CarRopes"] = box
            elif name.startswith("CwtRopes"):
                result["CwtRopes"] = box
            elif name.startswith("HallDoorLeft") or name.startswith("HallDoorRight"):
                side = "Left" if name.startswith("HallDoorLeft") else "Right"
                nearest_f = min(
                    self._hall_floors,
                    key=lambda fl: abs(box[1] - self._floor_elevs[fl]),
                )
                result[f"HallDoor{side}_F{nearest_f}"] = box
        return result

    def _run(self) -> None:
        import pythoncom
        import pywintypes
        import win32com.client

        pythoncom.CoInitialize()
        try:
            sw_app = win32com.client.Dispatch("SldWorks.Application")
            sw_app.Visible = True
            version = str(_com_get(sw_app, "RevisionNumber"))
            asm = self._open_or_attach_assembly(sw_app)
            dims, c_car_ropes, c_cwt_ropes = self._resolve_drivers(asm)
            rope_dims: dict[str, Any] | None = None

            def sync_rope_suppression(want_ropes: bool) -> dict[str, Any] | None:
                if want_ropes:
                    c_car_ropes.SetSuppression2(2)  # swComponentFullyResolved
                    c_cwt_ropes.SetSuppression2(2)
                    _com_get(asm, "EditRebuild3")
                    return {
                        "car": _get_rope_length_dim(
                            c_car_ropes, self._drv.get("car_ropes_length_feature", "CarRope_Extrude")
                        ),
                        "cwt": _get_rope_length_dim(
                            c_cwt_ropes, self._drv.get("cwt_ropes_length_feature", "CwtRope_Extrude")
                        ),
                    }
                c_car_ropes.SetSuppression2(0)  # swComponentSuppressed
                c_cwt_ropes.SetSuppression2(0)
                _com_get(asm, "EditRebuild3")
                return None

            with self._lock:
                want_init_ropes = self._desired_ropes
            rope_dims = sync_rope_suppression(want_init_ropes)
            with self._lock:
                self._applied_ropes = want_init_ropes
                self._connected = True
                self._sw_version = version
                self._last_error = ""
            self._ready_evt.set()

            while not self._stop_evt.is_set():
                self._wakeup.wait(timeout=0.05)
                self._wakeup.clear()
                if self._stop_evt.is_set():
                    break

                with self._lock:
                    paused = self._paused
                    pose = self._latest_pose
                    want_ropes = self._desired_ropes
                    force = self._force_rebuild_once
                    bbox_requested = self._bbox_req_evt.is_set()
                    self._force_rebuild_once = False

                try:
                    # Handle dynamic rope suppression switch
                    if want_ropes != self._applied_ropes:
                        rope_dims = sync_rope_suppression(want_ropes)
                        with self._lock:
                            self._applied_ropes = want_ropes
                        force = True

                    if (not paused) and (pose is not None):
                        if force or self._pose_changed(self._applied_pose, pose):
                            t0 = time.perf_counter()
                            dims[self._drv["car_vertical_mate"]].SystemValue = pose.car_pos_mm / 1000.0
                            dims[self._drv["counterweight_vertical_mate"]].SystemValue = (
                                pose.cwt_pos_mm / 1000.0
                            )
                            dims[self._drv["car_door_left_mate"]].SystemValue = pose.car_door_mm / 1000.0
                            dims[self._drv["car_door_right_mate"]].SystemValue = pose.car_door_mm / 1000.0
                            dims[self._drv["traction_sheave_angle_mate"]].SystemValue = math.radians(
                                pose.sheave_deg
                            )
                            for idx, f in enumerate(self._hall_floors):
                                val_m = pose.hall_doors_mm[idx] / 1000.0
                                dims[self._drv["hall_door_left_pattern"].format(n=f)].SystemValue = val_m
                                dims[self._drv["hall_door_right_pattern"].format(n=f)].SystemValue = val_m
                            if rope_dims is not None:
                                car_r_mm, cwt_r_mm = self._compute_rope_lengths_mm(
                                    pose.car_pos_mm, pose.cwt_pos_mm
                                )
                                rope_dims["car"].SystemValue = car_r_mm / 1000.0
                                rope_dims["cwt"].SystemValue = cwt_r_mm / 1000.0
                            _com_get(asm, "EditRebuild3")
                            dt_ms = (time.perf_counter() - t0) * 1000.0
                            with self._lock:
                                self._applied_pose = pose
                                self._rebuilds_count += 1
                                self._last_rebuild_ms = dt_ms
                                self._rebuild_window_ms.append(dt_ms)
                                self._last_sync_ts = time.time()
                                self._last_error = ""
                        else:
                            with self._lock:
                                self._skipped_idle_count += 1

                    if bbox_requested:
                        try:
                            boxes = self._read_bboxes_locked_sta(asm)
                            with self._lock:
                                self._bbox_result = boxes
                                self._bbox_error = None
                        except Exception as exc:  # noqa: BLE001
                            with self._lock:
                                self._bbox_result = None
                                self._bbox_error = str(exc)
                        finally:
                            self._bbox_req_evt.clear()
                            self._bbox_done_evt.set()

                except pywintypes.com_error as exc:
                    with self._lock:
                        self._com_retry_count += 1
                        self._last_error = f"COM busy/retry ({exc.hresult}): {exc.strerror}"
                    time.sleep(0.1)
                except Exception as exc:  # noqa: BLE001
                    with self._lock:
                        self._last_error = str(exc)
                    if bbox_requested:
                        with self._lock:
                            self._bbox_error = str(exc)
                        self._bbox_req_evt.clear()
                        self._bbox_done_evt.set()
                    time.sleep(0.15)
        except Exception as exc:  # noqa: BLE001
            with self._lock:
                self._connected = False
                self._last_error = str(exc)
            self._ready_evt.set()
        finally:
            with self._lock:
                self._connected = False
            pythoncom.CoUninitialize()
