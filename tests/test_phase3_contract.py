"""Offline contract consistency & deliverable verification tests for Phase 3 (v1.2.0)."""

from __future__ import annotations

import math
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
DIM_PATH = REPO_ROOT / "specs" / "dimensions.yaml"
P3_PATH = REPO_ROOT / "specs" / "structural-and-print.yaml"


@pytest.fixture(scope="module")
def specs() -> tuple[dict, dict]:
    with DIM_PATH.open("r", encoding="utf-8") as fh:
        dim = yaml.safe_load(fh)
    with P3_PATH.open("r", encoding="utf-8") as fh:
        p3 = yaml.safe_load(fh)
    return dim, p3


def test_phase3_loads_and_pulley_equilibrium_match_dimensions(specs: tuple[dict, dict]) -> None:
    dim, p3 = specs
    assert p3["schema_version"] == "1.2.0"

    car = dim["car"]
    inner_w = (car["width_mm"] - 2 * car["wall_thickness_mm"]) / 1000.0
    inner_d = (car["depth_mm"] - 2 * car["wall_thickness_mm"]) / 1000.0
    loads = p3["elevator_mass_and_loads"]
    assert loads["car_net_floor_area_m2"] == pytest.approx(inner_w * inner_d, abs=1e-4)

    q = loads["rated_load_kg"]
    p = loads["car_deadweight_kg"]
    k = loads["balance_factor"]
    w = loads["counterweight_mass_kg"]
    g = loads["gravity_m_s2"]
    assert w == pytest.approx(p + k * q, abs=1e-6)

    # Pulley wrap geometry verification from dimensions.yaml
    ts = dim["traction_machine"]["traction_sheave"]
    ds = dim["traction_machine"]["deflector_sheave"]
    dx = ds["axle_x_mm"] - ts["axle_x_mm"]
    dy = ds["axle_y_mm"] - ts["axle_y_mm"]
    dist = math.hypot(dx, dy)
    r1 = ts["radius_mm"] - 9.0
    r2 = ds["radius_mm"] - 9.0
    theta = math.atan2(dy, dx) - math.asin((r1 - r2) / dist)

    f = loads["derived_forces_N"]
    assert f["rope_wrap_sin_abs"] == pytest.approx(abs(math.sin(theta)), abs=1e-3)
    assert f["rope_wrap_cos_abs"] == pytest.approx(abs(math.cos(theta)), abs=1e-3)

    # Exact vertical force equilibrium on traction bedframe
    total_lc1a = (p + q + w + loads["traction_machine_assembly_kg"]) * g
    total_lc1b = (p + loads["overload_test_factor"] * q + w + loads["traction_machine_assembly_kg"]) * g
    assert f["bedframe_lc1a_traction_down_N"] + f["bedframe_lc1a_deflector_down_N"] == pytest.approx(total_lc1a, rel=1e-3)
    assert f["bedframe_lc1b_traction_down_N"] + f["bedframe_lc1b_deflector_down_N"] == pytest.approx(total_lc1b, rel=1e-3)

    # Car sling & safety gear 2.5g impact consistency
    impact_total = loads["safety_gear_impact_factor"] * (p + q) * g
    assert f["car_sling_lc2b_impact_2_5g_N"] == pytest.approx(impact_total, rel=1e-4)
    assert f["safety_gear_lc3a_per_side_vertical_N"] == pytest.approx(impact_total / 2.0, rel=1e-4)
    mu = loads["safety_gear_friction_coeff"]
    assert f["safety_gear_lc3a_per_side_clamping_N"] == pytest.approx(
        f["safety_gear_lc3a_per_side_vertical_N"] / (2.0 * mu), rel=1e-4
    )


def test_phase3_fea_gates_and_deliverables_present(specs: tuple[dict, dict]) -> None:
    _, p3 = specs
    fea = p3["fea"]
    gates = fea["acceptance_gates"]
    assert gates["static_and_overload_min_fos"] >= 3.0
    assert gates["impact_2_5g_min_fos"] >= 1.5
    assert gates["mesh_convergence_max_stress_diff_pct"] <= 5.0

    # Verify L/1000 deflection limits match clear span
    bf = fea["components"]["traction_bedframe"]
    assert bf["max_deflection_mm"] == pytest.approx(
        bf["support_clear_span_mm"] * gates["static_and_overload_deflection_ratio"], abs=1e-3
    )
    cs = fea["components"]["car_sling"]
    assert cs["max_deflection_mm"] == pytest.approx(
        cs["support_clear_span_mm"] * gates["static_and_overload_deflection_ratio"], abs=1e-3
    )

    # Verify all 3 final FEA .SLDPRT parts and 14 contour renders exist
    parts_dir = REPO_ROOT / "cad" / "fea" / "parts"
    for comp in fea["components"].values():
        pfile = parts_dir / comp["part_file"]
        assert pfile.is_file() and pfile.stat().st_size > 10_000, f"Missing FEA part: {pfile}"

    renders_dir = REPO_ROOT / "cad" / "fea" / "renders"
    expected_renders = [
        "traction_bedframe_lc1a_baseline_stress.png",
        "traction_bedframe_lc1a_baseline_disp.png",
        "traction_bedframe_lc1b_baseline_stress.png",
        "traction_bedframe_lc1b_baseline_disp.png",
        "traction_bedframe_lc1a_reinforced_stress.png",
        "traction_bedframe_lc1a_reinforced_disp.png",
        "traction_bedframe_lc1b_reinforced_stress.png",
        "traction_bedframe_lc1b_reinforced_disp.png",
        "car_sling_lc2a_baseline_stress.png",
        "car_sling_lc2a_baseline_disp.png",
        "car_sling_lc2b_baseline_stress.png",
        "car_sling_lc2b_baseline_disp.png",
        "safety_gear_body_lc3a_baseline_stress.png",
        "safety_gear_body_lc3a_baseline_disp.png",
    ]
    for fname in expected_renders:
        rfile = renders_dir / fname
        assert rfile.is_file() and rfile.stat().st_size > 20_000, f"Missing FEA render: {rfile}"


def test_phase3b_print3d_envelope_scales_consistently(specs: tuple[dict, dict]) -> None:
    dim, p3 = specs
    pr = p3["print3d"]
    scale = pr["scale_ratio"]
    assert scale == 25
    outer_w = dim["shaft"]["clear_width_mm"] + 2 * dim["shaft"]["column_section_mm"]
    outer_d = dim["shaft"]["clear_depth_mm"] + 2 * dim["shaft"]["column_section_mm"]
    assert pr["overall_envelope_mm"]["width_x_mm"] == pytest.approx(outer_w / scale, abs=0.5)
    assert pr["overall_envelope_mm"]["depth_z_mm"] == pytest.approx(outer_d / scale, abs=0.5)
    assert pr["overall_envelope_mm"]["floor_module_height_mm"] == pytest.approx(
        dim["building"]["floor_height_mm"] / scale, abs=0.5
    )
    # Single floor module must fit comfortably inside 256 mm FDM build volume
    assert pr["overall_envelope_mm"]["floor_module_height_mm"] < pr["build_volume_mm"][2]
    assert pr["dfm_rules"]["min_wall_thickness_mm"] >= 4 * pr["nozzle_diameter_mm"]
