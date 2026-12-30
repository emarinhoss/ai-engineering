"""Unit and recorded-artifact tests for prelim/r2_cnbeta.py and Task 12 r2 directional-stability
(C_n_beta) sizing study (PD-34, PD-40)."""
from __future__ import annotations

import itertools
import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

from prelim import r2_cnbeta as cb

REPO = cb.REPO
RECORD_PATH = cb.DEFAULT_OUT / "cnbeta_vspaero.json"
VSPAERO_RAW_PATH = cb.DEFAULT_OUT / "vspaero_cnbeta.json"
REPORT_PATH = cb.DEFAULT_REPORT
FIG_DIR = cb.DEFAULT_FIGS


# ==================================================================================================
# 1. Pure-Python sign convention & math unit tests (no OpenVSP required)
# ==================================================================================================


def test_extract_derivatives_sign_conventions_zero_residual_and_errors():
    # Construct exact linear VSPAERO-axis rows (+X aft, +Y right, +Z up) across two alphas
    # Target stability derivatives at alpha=2.0 deg:
    #   Cn_beta = +0.075 /rad => dCMztot/dBeta_rad = -0.075
    #   Cl_beta = -0.018 /rad => dCMxtot/dBeta_rad = +0.018
    #   CY_beta = -0.410 /rad => dCStot/dBeta_rad  = -0.410
    cn_b_true = 0.075
    cl_b_true = -0.018
    cy_b_true = -0.410
    cn_0_true = -0.0008
    cl_0_true = 0.0004
    cy_0_true = 0.0012

    rows = []
    for beta in (4.0, -4.0, 0.0):  # intentionally unsorted to verify sorting
        b_rad = math.radians(beta)
        rows.append(
            {
                "AoA": 2.0,
                "Beta": beta,
                "CMztot": -(cn_0_true + cn_b_true * b_rad),
                "CMxtot": -(cl_0_true + cl_b_true * b_rad),
                "CStot": cy_0_true + cy_b_true * b_rad,
                "CLtot": 0.365,
                "CDtot": 0.032,
            },
        )
    # Distractor rows at another AoA that must be filtered out when alpha_deg=2.0
    for beta in (-4.0, 4.0):
        rows.append(
            {
                "AoA": 10.0,
                "Beta": beta,
                "CMztot": 99.0,
                "CMxtot": 99.0,
                "CStot": 99.0,
                "CLtot": 1.15,
                "CDtot": 0.089,
            },
        )

    der = cb.extract_derivatives(rows, alpha_deg=2.0)
    assert der["alpha_deg"] == pytest.approx(2.0)
    assert der["betas_deg"] == [-4.0, 0.0, 4.0]
    assert der["Cn_beta_per_rad"] == pytest.approx(cn_b_true, rel=1e-12, abs=1e-12)
    assert der["Cl_beta_per_rad"] == pytest.approx(cl_b_true, rel=1e-12, abs=1e-12)
    assert der["CY_beta_per_rad"] == pytest.approx(cy_b_true, rel=1e-12, abs=1e-12)
    assert der["Cn_0"] == pytest.approx(cn_0_true, abs=1e-12)
    assert der["Cl_0"] == pytest.approx(cl_0_true, abs=1e-12)
    assert der["CY_0"] == pytest.approx(cy_0_true, abs=1e-12)
    assert der["Cn_fit_max_resid"] == pytest.approx(0.0, abs=1e-14)
    assert der["Cl_fit_max_resid"] == pytest.approx(0.0, abs=1e-14)
    assert der["CY_fit_max_resid"] == pytest.approx(0.0, abs=1e-14)
    assert der["CL_beta0"] == pytest.approx(0.365)
    assert der["CD_beta0"] == pytest.approx(0.032)

    with pytest.raises(ValueError):
        cb.extract_derivatives([], alpha_deg=2.0)
    with pytest.raises(ValueError):
        cb.extract_derivatives([rows[0]], alpha_deg=2.0)


def test_shift_cn_beta_cg_direction_and_exact_inverse():
    cn_ref = 0.075
    cy_beta = -0.41
    x_ref = 12.90
    x_aft = 13.10
    b_ref = 42.68

    cn_aft = cb.shift_cn_beta_cg(cn_ref, cy_beta, x_ref, x_aft, b_ref)
    assert cn_aft < cn_ref
    assert cn_aft == pytest.approx(cn_ref + cy_beta * (x_aft - x_ref) / b_ref, rel=1e-12)

    cn_restored = cb.shift_cn_beta_cg(cn_aft, cy_beta, x_aft, x_ref, b_ref)
    assert cn_restored == pytest.approx(cn_ref, rel=1e-12, abs=1e-14)


def test_ventral_ground_clearance_monotonicity():
    x_te = 28.77
    x_main = 14.30
    h_cg = 7.64
    z_tip = -2.27

    clr = cb.ventral_ground_clearance(x_te, z_tip, x_main, h_cg, rot_deg=10.0, tipback_deg=15.0)
    assert clr["clearance_static_in"] > clr["clearance_at_rotation_deg_in"]
    assert clr["clearance_at_rotation_deg_in"] > clr["clearance_at_tipback_deg_in"]

    # Monotonically decreasing with angle across [0, 5, 10, 15, 20] deg
    angles = [0.0, 5.0, 10.0, 15.0, 20.0]
    rot_clrs = [
        cb.ventral_ground_clearance(x_te, z_tip, x_main, h_cg, rot_deg=a, tipback_deg=25.0)[
            "clearance_at_rotation_deg_in"
        ]
        for a in angles
    ]
    assert all(b < a for a, b in itertools.pairwise(rot_clrs))

    # Deeper (more negative) z_tip reduces static, rotation, and tipback clearances
    clr_deeper = cb.ventral_ground_clearance(x_te, z_tip - 0.50, x_main, h_cg, 10.0, 15.0)
    assert clr_deeper["clearance_static_in"] < clr["clearance_static_in"]
    assert clr_deeper["clearance_at_rotation_deg_in"] < clr["clearance_at_rotation_deg_in"]
    assert clr_deeper["clearance_at_tipback_deg_in"] < clr["clearance_at_tipback_deg_in"]


def test_make_ventral_spec_preserves_straight_te_and_areas():
    vt_surf = {"x_le": 22.5, "c_root": 6.25, "z0": 0.62}
    spec = cb.make_ventral_spec(vt_surf, fus_bot_at_vt_ft=1.27, exposed_depth_ft=1.0, c_tip_ft=4.25)

    assert spec["x_te"] == pytest.approx(spec["x_le"] + spec["c_root"], rel=1e-12)
    assert spec["z0"] == pytest.approx(-0.62, rel=1e-12)
    assert spec["z_belly"] == pytest.approx(-1.27, rel=1e-12)
    assert spec["z_tip"] == pytest.approx(-2.27, rel=1e-12)
    assert 0.0 < spec["exposed_area_ft2"] < spec["total_area_ft2"]


# ==================================================================================================
# 2. Recorded cnbeta_vspaero.json schema & physical invariants
# ==================================================================================================


@pytest.fixture(scope="module")
def cnbeta_record():
    assert RECORD_PATH.exists(), RECORD_PATH
    return json.loads(RECORD_PATH.read_text(encoding="utf-8"))


def test_cnbeta_schema_and_input_hashes(cnbeta_record):
    expected_keys = {
        "generated_at",
        "inputs",
        "vspaero_meta",
        "reference",
        "spec006_reference",
        "buildup_summary",
        "alpha_sweep",
        "sizing_candidates",
        "recommendation",
        "figures",
    }
    assert expected_keys.issubset(cnbeta_record.keys())

    inp = cnbeta_record["inputs"]
    assert inp["design_sha256"] == cb._sha256(cb.R2_DESIGN)
    assert inp["ledger_sha256"] == cb._sha256(cb.R2_LEDGER)
    assert inp["loft_json_sha256"] == cb._sha256(cb.R2_LOFT_JSON)
    assert inp["spec006_risks_sha256"] == cb._sha256(cb.SPEC006_RISKS)


def test_buildup_physical_invariants(cnbeta_record):
    b = cnbeta_record["buildup_summary"]
    s06 = cnbeta_record["spec006_reference"]

    # Open aft fuselage base causes spurious yaw destabilization vs closed fuselage
    fus_open_cnb = b["fus_open_diag"]["L1"]["Cn_beta_per_rad"]
    fus_closed_l1 = b["fus_closed"]["L1"]["Cn_beta_per_rad"]
    fus_closed_l2 = b["fus_closed"]["L2"]["Cn_beta_per_rad"]
    assert fus_open_cnb < fus_closed_l1
    assert fus_open_cnb < fus_closed_l2

    # Closed fuselage L2 agrees within 0.005 /rad of Spec 006 Munk (-0.0393) & DATCOM (-0.0413)
    assert abs(fus_closed_l2 - s06["cn_beta_fuselage_munk_per_rad"]) < 0.005
    assert abs(fus_closed_l2 - s06["cn_beta_fuselage_datcom_per_rad"]) < 0.005
    assert abs(fus_closed_l2 - (-0.0393)) < 0.005
    assert abs(fus_closed_l2 - (-0.0413)) < 0.005

    # Isolated thick sponsons match Spec 006 Lamb/Munk (-0.00926 /rad) within 3% and have ~0 sideforce
    sp_iso = b["sp_thick_isolated"]["L1"]
    rel_err_sp = abs(sp_iso["Cn_beta_per_rad"] / s06["cn_beta_sponsons_munk_elliptic_per_rad"] - 1.0)
    assert rel_err_sp < 0.03
    assert abs(sp_iso["Cn_beta_per_rad"] / (-0.00926) - 1.0) < 0.03
    assert abs(sp_iso["CY_beta_per_rad"]) < 0.001

    # Sponson vertical-clearance offset dz = -0.50 vs -0.25 ft agrees within 0.001 /rad
    base_l1 = b["baseline_spthick"]["L1"]["Cn_beta_per_rad"]
    dz050_l1 = b["baseline_spthick_dz050"]["L1"]["Cn_beta_per_rad"]
    assert abs(dz050_l1 - base_l1) < 0.001

    # Sponsons destabilize in full 3D solution
    assert b["baseline_spthick"]["L2"]["Cn_beta_per_rad"] < b["nosp"]["L2"]["Cn_beta_per_rad"]


def test_alpha_sweep_monotonic_and_alpha0_below_floor(cnbeta_record):
    asw = cnbeta_record["alpha_sweep"]
    assert len(asw) == 4
    assert all(b["alpha_deg"] > a["alpha_deg"] for a, b in itertools.pairwise(asw))
    assert all(b["CL_beta0"] > a["CL_beta0"] for a, b in itertools.pairwise(asw))
    assert all(b["Cn_beta_per_rad"] > a["Cn_beta_per_rad"] for a, b in itertools.pairwise(asw))
    assert asw[0]["alpha_deg"] == pytest.approx(0.0, abs=1e-6)
    assert asw[0]["Cn_beta_per_rad"] < cb.TARGET_CNB_PER_RAD


def test_sizing_candidates_and_recommendation_invariants(cnbeta_record):
    ref = cnbeta_record["reference"]
    by_name = {c["name"]: c for c in cnbeta_record["sizing_candidates"]}
    assert set(by_name) == {
        "baseline_spthick",
        "vt_span_p10",
        "vt_span_p20",
        "vt_chord_p15",
        "ventral_fin_10",
        "ventral_fin_15",
    }

    def l2_cnb(name: str) -> float:
        return by_name[name]["vspaero_L2_aft_cg_with_dw"]["Cn_beta_per_rad"]

    # Dorsal span growth monotonically increases Cn_beta
    assert l2_cnb("vt_span_p20") > l2_cnb("vt_span_p10") > l2_cnb("baseline_spthick")
    # Ventral fin depth growth monotonically increases Cn_beta
    assert l2_cnb("ventral_fin_15") > l2_cnb("ventral_fin_10") > l2_cnb("baseline_spthick")
    # Chord growth (lower aspect ratio, shorter moment arm) gains less than +10% span growth
    assert l2_cnb("vt_chord_p15") < l2_cnb("vt_span_p10")

    # Both ventral fins clear 10 deg rotation (>20 in), 15 deg tipback (>10 in), and prop arc
    for vname in ("ventral_fin_10", "ventral_fin_15"):
        cand = by_name[vname]
        gc = cand["engineering"]["ground_clearance"]
        assert gc is not None
        assert gc["clearance_at_rotation_deg_in"] > 20.0, vname
        assert gc["clearance_at_tipback_deg_in"] > 10.0, vname
        assert cand["ventral"]["z_tip"] > -ref["prop_radius_ft"], vname

    # Primary recommendation check
    rec = cnbeta_record["recommendation"]
    assert rec["name"] == "vt_span_p10"
    assert rec["vspaero_L2_cnb"] >= cb.DESIGN_MARGIN_TARGET_PER_RAD
    assert rec["datcom_nom_cnb"] >= cb.TARGET_CNB_PER_RAD
    assert rec["delta_weight_lb"] < 5.0


# ==================================================================================================
# 3. Report, figures, and --reuse-vspaero consistency
# ==================================================================================================


def test_report_reproducible_byte_for_byte(cnbeta_record):
    assert REPORT_PATH.exists(), REPORT_PATH
    fig_dir_rel = str(Path("figures") / FIG_DIR.name)
    rendered = cb.render_report(cnbeta_record, fig_dir_rel)
    assert REPORT_PATH.read_text(encoding="utf-8") == rendered


def test_figures_and_sidecars_exist_and_render_standalone(cnbeta_record, tmp_path):
    for stem in ("buildup_and_mesh", "sizing_trade"):
        png = FIG_DIR / f"{stem}.png"
        side = FIG_DIR / f"{stem}.json"
        assert png.exists() and side.exists(), stem
        assert png.stat().st_size > 10 * 1024, (stem, png.stat().st_size)
        meta = json.loads(side.read_text(encoding="utf-8"))
        assert meta["figure"] == f"{stem}.png"

    # Standalone render_figures() in tmp_path without OpenVSP
    out_figs = cb.render_figures(cnbeta_record, tmp_path / "figs")
    assert set(out_figs) == {"buildup_and_mesh", "sizing_trade"}
    for stem in ("buildup_and_mesh", "sizing_trade"):
        p_png = tmp_path / "figs" / f"{stem}.png"
        p_json = tmp_path / "figs" / f"{stem}.json"
        assert p_png.exists() and p_png.stat().st_size > 10 * 1024
        assert p_json.exists()


def test_run_study_reuse_vspaero_reproduces_recommendation(cnbeta_record, tmp_path):
    assert VSPAERO_RAW_PATH.exists(), VSPAERO_RAW_PATH
    out_dir = tmp_path / "cnbeta_out"
    fig_dir = tmp_path / "cnbeta_figs"
    rep_path = tmp_path / "cnbeta_report.md"
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(VSPAERO_RAW_PATH, out_dir / "vspaero_cnbeta.json")

    rebuilt = cb.run_study(
        reuse_vspaero=True,
        out_dir=out_dir,
        fig_dir=fig_dir,
        report_path=rep_path,
    )

    assert (out_dir / "cnbeta_vspaero.json").exists()
    assert rep_path.exists()
    assert (fig_dir / "buildup_and_mesh.png").exists()
    assert (fig_dir / "sizing_trade.png").exists()
    assert rebuilt["recommendation"] == cnbeta_record["recommendation"]
    assert rebuilt["alpha_sweep"] == cnbeta_record["alpha_sweep"]
    assert rebuilt["sizing_candidates"] == cnbeta_record["sizing_candidates"]


def test_no_files_written_under_runs_task12_pd():
    res = subprocess.run(
        ["git", "status", "--porcelain", "--", "runs/task12/pd/"],
        cwd=REPO,
        check=True,
        capture_output=True,
        text=True,
    )
    assert res.stdout.strip() == "", res.stdout


def test_pd41_owner_ruling_matches_record(cnbeta_record):
    import yaml

    dec_text = (REPO / "docs/specs/00_decisions.md").read_text(encoding="utf-8")
    assert "**PD-41" in dec_text and "vt_span_p10" in dec_text

    rulings_path = REPO / "data/task12/pd_r2_detailed_design_rulings.yaml"
    assert rulings_path.exists()
    data = yaml.safe_load(rulings_path.read_text(encoding="utf-8"))
    vt = data["adopted_vertical_tail"]
    cand = next(c for c in cnbeta_record["sizing_candidates"] if c["name"] == "vt_span_p10")
    assert vt["decision"] == "PD-41"
    assert vt["candidate"] == "vt_span_p10"
    assert math.isclose(vt["vt_height_ft"], cand["engineering"]["vt_height_ft"], rel_tol=1e-9)
    assert math.isclose(vt["vt_area_ft2"], cand["engineering"]["vt_area_ft2"], rel_tol=1e-9)
    assert math.isclose(vt["vspaero_L2_cn_beta_per_rad"], cand["vspaero_L2_aft_cg_with_dw"]["Cn_beta_per_rad"], rel_tol=1e-9)
    assert math.isclose(vt["delta_weight_lb"], cand["engineering"]["delta_weight_lb"], rel_tol=1e-9)

