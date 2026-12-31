"""Unit and recorded-artifact tests for prelim/r2_shaft_detail.py and Task 12 r2 detailed
pusher drive-shaft mechanical design (PD-33)."""
from __future__ import annotations

import itertools
import json
import subprocess
from pathlib import Path

import pytest

from prelim import r2_shaft_detail as sd

REPO = sd.REPO
RECORD_PATH = sd.DEFAULT_OUT / "shaft_detail.json"
REPORT_PATH = sd.DEFAULT_REPORT
FIG_DIR = sd.DEFAULT_FIGS


# ==================================================================================================
# 1. Pure-Python physics & solver unit tests
# ==================================================================================================


def test_solve_torsional_modes_monotonicity_and_crossings():
    base = sd.solve_torsional_modes(
        j_eng=4.0,
        j_shaft=0.012,
        j_prop=20.0,
        k_coupling=4.0e5,
        k_shaft=1.0e5,
        rpm_op=2030.0,
    )
    # Rigid-body 0 Hz mode excluded; f_t2 > f_t1 > 0
    assert base["f_t1_hz"] > 0.0
    assert base["f_t2_hz"] > base["f_t1_hz"]

    # Exact 1P and 3P crossing RPM formulas
    assert base["rpm_cross_1p"] == pytest.approx(base["f_t1_hz"] * 60.0, rel=1e-12, abs=1e-12)
    assert base["rpm_cross_3p"] == pytest.approx(base["f_t1_hz"] * 60.0 / 3.0, rel=1e-12, abs=1e-12)

    # Higher k_coupling strictly increases f_t1_hz across a sweep
    kc_vals = [1.0e5, 2.0e5, 4.0e5, 8.0e5]
    ft1_kc = [
        sd.solve_torsional_modes(4.0, 0.012, 20.0, kc, 1.0e5, 2030.0)["f_t1_hz"]
        for kc in kc_vals
    ]
    assert all(b > a for a, b in itertools.pairwise(ft1_kc))

    # Higher k_shaft strictly increases f_t1_hz across a sweep
    ks_vals = [0.5e5, 1.0e5, 2.0e5, 4.0e5]
    ft1_ks = [
        sd.solve_torsional_modes(4.0, 0.012, 20.0, 4.0e5, ks, 2030.0)["f_t1_hz"]
        for ks in ks_vals
    ]
    assert all(b > a for a, b in itertools.pairwise(ft1_ks))


def test_solve_lateral_whirl_fem_gyroscopic_splitting_and_stiffness():
    kwargs = {
        "length_brg_in": 35.4,
        "overhang_in": 4.0,
        "E_psi": 10.4e6,
        "I_in4": 0.52,
        "rho_A_lb_in": 0.072,
        "k_fwd_lb_in": 2.0e5,
        "k_aft_lb_in": 5.0e5,
        "m_prop_lb": 60.0,
        "i_diam_prop": 10.2,
        "j_prop": 20.4,
        "rpm_op": 2030.0,
    }
    res = sd.solve_lateral_whirl_fem(**kwargs)
    static_1st_rpm = res["static_modes_hz"][0] * 60.0

    # Gyroscopic stiffening raises forward whirl above static and lowers backward whirl below static
    assert res["first_forward_whirl_rpm"] > static_1st_rpm > res["first_backward_whirl_rpm"]

    # Doubling shaft Young's modulus raises first_forward_whirl_rpm
    stiffer = sd.solve_lateral_whirl_fem(**{**kwargs, "E_psi": 2.0 * kwargs["E_psi"]})
    assert stiffer["first_forward_whirl_rpm"] > res["first_forward_whirl_rpm"]


def test_analyze_bearings_cubic_axial_scaling_and_static_sf():
    # Construct synthetic prop_loads with F_a / F_r > e_limit (1.14)
    def _make_loads(f_a_mission: float, *, m_prop: float = 60.0, aero_1p: float = 650.0, imbal: float = 3.25) -> dict:
        return {
            "rpm": 2030.0,
            "prop_assembly_mass_lb": m_prop,
            "thrust_lb": {
                "mission_cubic_mean": f_a_mission,
                "climb_sea_level": 2.0 * f_a_mission,
                "static_momentum_limit": 2200.0,
            },
            "imbalance_g25_lb": imbal,
            "gyro_moment_peak_inlb": 4335.0,
            "aero_1p_moment_inlb": aero_1p,
            "prop_shear_ultimate_lb": 342.0,
        }

    # Case A: realistic radial load where F_a / F_r > e_limit = 1.14; exact cubic scaling in P_eq
    b1 = sd.analyze_bearings(_make_loads(500.0))
    b2 = sd.analyze_bearings(_make_loads(1000.0))
    m1 = b1["aft_thrust_pair"]["mission_profile"]
    m2 = b2["aft_thrust_pair"]["mission_profile"]
    assert m1["F_a_lbf"] / m1["F_r_lbf"] > sd.BRG_7211B["e_limit"]
    assert m2["F_a_lbf"] / m2["F_r_lbf"] > sd.BRG_7211B["e_limit"]
    assert m2["L10h_hours"] < m1["L10h_hours"]
    expected_p1 = sd.BRG_7211B["X_gt_e"] * m1["F_r_lbf"] + sd.BRG_7211B["Y_gt_e"] * m1["F_a_lbf"]
    expected_p2 = sd.BRG_7211B["X_gt_e"] * m2["F_r_lbf"] + sd.BRG_7211B["Y_gt_e"] * m2["F_a_lbf"]
    assert m1["L10h_hours"] / m2["L10h_hours"] == pytest.approx((expected_p2 / expected_p1) ** 3, rel=1e-12)

    # Case B: negligible radial load -> doubling F_a reduces L10h_hours by exact 2^3 = 8x
    pure1 = sd.analyze_bearings(_make_loads(500.0, m_prop=0.0, aero_1p=0.0, imbal=0.0))
    pure2 = sd.analyze_bearings(_make_loads(1000.0, m_prop=0.0, aero_1p=0.0, imbal=0.0))
    assert (
        pure1["aft_thrust_pair"]["mission_profile"]["L10h_hours"]
        / pure2["aft_thrust_pair"]["mission_profile"]["L10h_hours"]
        == pytest.approx(8.0, rel=1e-12)
    )

    # Static safety factor s_0 > 2.0 on both aft DB pair and forward support bearing
    assert b1["aft_thrust_pair"]["ultimate_static"]["static_sf_s0"] > 2.0
    assert b1["forward_support"]["static_sf_s0"] > 2.0


def test_build_detailed_bom_sum_and_bare_tube_sensitivity():
    for mat_key in sd.MATERIAL_PROPS:
        bom_low = sd.build_detailed_bom(mat_key, bare_tube_lb=2.5)
        bom_high = sd.build_detailed_bom(mat_key, bare_tube_lb=4.0)

        assert bom_low["total_installed_lb"] == pytest.approx(sum(bom_low["items_lb"].values()), rel=1e-12)
        assert bom_high["total_installed_lb"] == pytest.approx(sum(bom_high["items_lb"].values()), rel=1e-12)
        assert bom_high["total_installed_lb"] > bom_low["total_installed_lb"]
        assert bom_high["total_installed_lb"] - bom_low["total_installed_lb"] == pytest.approx(1.5, rel=1e-12)


# ==================================================================================================
# 2. Recorded shaft_detail.json schema & physical invariants
# ==================================================================================================


@pytest.fixture(scope="module")
def shaft_record():
    assert RECORD_PATH.exists(), RECORD_PATH
    return json.loads(RECORD_PATH.read_text(encoding="utf-8"))


def test_shaft_detail_schema_and_input_hashes(shaft_record):
    expected_keys = {
        "generated_at",
        "inputs",
        "operating_point",
        "pd21_nominal_lb",
        "pd21_band_lb",
        "coupling",
        "propeller_loads",
        "bearings",
        "materials",
        "coupling_stiffness_sweep",
        "tail_cone",
        "recommendation",
        "figures",
    }
    assert expected_keys.issubset(shaft_record.keys())

    inp = shaft_record["inputs"]
    assert inp["design_sha256"] == sd._sha256(sd.R2_DESIGN)
    assert inp["ledger_sha256"] == sd._sha256(sd.R2_LEDGER)
    assert inp["loft_json_sha256"] == sd._sha256(sd.R2_LOFT_JSON)
    assert inp["spec006_risks_sha256"] == sd._sha256(sd.SPEC006_RISKS)


def test_all_materials_inside_pd21_band(shaft_record):
    expected_mats = ("7075_t6_aluminum", "cfrp_hybrid_table14_4", "4130_chromoly_steel")
    assert set(shaft_record["materials"]) == set(expected_mats)

    band_low, band_high = shaft_record["pd21_band_lb"]
    for mk in expected_mats:
        mv = shaft_record["materials"][mk]
        tot = mv["bom"]["total_installed_lb"]
        assert 4.21 <= tot <= 21.04, (mk, tot)
        assert band_low <= tot <= band_high, (mk, tot)
        assert mv["inside_pd21_band"] is True, mk


def test_bearings_pass_fatigue_and_static_gates(shaft_record):
    aft = shaft_record["bearings"]["aft_thrust_pair"]
    assert aft["mission_profile"]["L10h_hours"] >= 5000.0
    assert aft["continuous_climb_100pct"]["L10h_hours"] >= 5000.0
    assert aft["ultimate_static"]["static_sf_s0"] >= 2.0
    assert aft["passes_l10h_5000h"] is True
    assert aft["passes_static_s0_2"] is True

    fwd = shaft_record["bearings"]["forward_support"]
    assert fwd["L10h_hours"] >= 5000.0
    assert fwd["static_sf_s0"] >= 2.0
    assert fwd["passes_l10h_5000h"] is True
    assert fwd["passes_static_s0_2"] is True


def test_recommended_material_and_dynamic_margins(shaft_record):
    rec = shaft_record["recommendation"]
    assert rec["material"] == "7075_t6_aluminum"

    m_rec = shaft_record["materials"][rec["material"]]
    tors = m_rec["torsional"]
    assert tors["sep_1p_pct"] >= 20.0
    assert tors["sep_3p_pct"] >= 20.0
    assert tors["sep_6p_pct"] >= 20.0
    assert tors["clears_20pct_1p_3p_6p"] is True

    lw = m_rec["lateral_whirl"]
    assert lw["forward_whirl_margin_ratio"] >= 2.0
    assert lw["clears_2x_forward_whirl"] is True


def test_tail_cone_skin_safety_factors(shaft_record):
    stresses = shaft_record["tail_cone"]["tail_cone_stresses"]
    assert stresses["sf_skin_shear"] > 5.0
    assert stresses["sf_skin_axial"] > 5.0


def test_coupling_stiffness_sweep_strictly_monotonic(shaft_record):
    sweep = shaft_record["coupling_stiffness_sweep"]
    assert len(sweep) >= 2
    assert all(b["k_coupling_inlb_rad"] > a["k_coupling_inlb_rad"] for a, b in itertools.pairwise(sweep))

    for mk in ("7075_t6_aluminum", "cfrp_hybrid_table14_4", "4130_chromoly_steel"):
        f_vals = [row["f_t1_hz"][mk] for row in sweep]
        assert all(b > a for a, b in itertools.pairwise(f_vals)), (mk, f_vals)


# ==================================================================================================
# 3. Report, figures, standalone run_all(), and protected-path invariants
# ==================================================================================================


def test_report_reproducible_byte_for_byte(shaft_record):
    assert REPORT_PATH.exists(), REPORT_PATH
    fig_dir_rel = str(Path("figures") / FIG_DIR.name)
    rendered = sd.render_report(shaft_record, fig_dir_rel)
    assert REPORT_PATH.read_text(encoding="utf-8") == rendered


def test_figures_and_sidecars_exist_and_nonempty():
    for stem in ("campbell_and_whirl", "assembly_and_loads"):
        png = FIG_DIR / f"{stem}.png"
        side = FIG_DIR / f"{stem}.json"
        assert png.exists() and side.exists(), stem
        assert png.stat().st_size > 10 * 1024, (stem, png.stat().st_size)
        assert side.stat().st_size > 0, stem
        meta = json.loads(side.read_text(encoding="utf-8"))
        assert meta["figure"] == f"{stem}.png"


def test_run_all_standalone_matches_recommendation(shaft_record, tmp_path):
    out_dir = tmp_path / "shaft_out"
    fig_dir = tmp_path / "shaft_figs"
    rep_path = tmp_path / "shaft_report.md"

    rebuilt = sd.run_all(out_dir=out_dir, fig_dir=fig_dir, report_path=rep_path)

    assert (out_dir / "shaft_detail.json").exists()
    assert rep_path.exists()
    for stem in ("campbell_and_whirl", "assembly_and_loads"):
        p_png = fig_dir / f"{stem}.png"
        p_json = fig_dir / f"{stem}.json"
        assert p_png.exists() and p_png.stat().st_size > 10 * 1024
        assert p_json.exists() and p_json.stat().st_size > 0

    assert rebuilt["recommendation"] == shaft_record["recommendation"]
    assert rebuilt["bearings"] == shaft_record["bearings"]
    assert rebuilt["tail_cone"] == shaft_record["tail_cone"]
    assert rebuilt["coupling_stiffness_sweep"] == shaft_record["coupling_stiffness_sweep"]


def test_no_files_modified_under_runs_task12_pd():
    res = subprocess.run(
        ["git", "status", "--porcelain", "--", "runs/task12/pd/"],
        cwd=REPO,
        check=True,
        capture_output=True,
        text=True,
    )
    assert res.stdout.strip() == "", res.stdout
