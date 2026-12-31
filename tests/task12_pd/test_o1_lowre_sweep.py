"""Unit and recorded-artifact tests for analysis/task12_o1_lowre_sweep.py and Task 12 O-1
low-Reynolds relative Re-scaling SU2 SST sweep (PD-39)."""
from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

import pytest

from analysis import task12_o1_lowre_sweep as lr

ROOT = lr.ROOT
SUMMARY_PATH = lr.DEFAULT_OUT / "summary.json"
REPORT_PATH = lr.DEFAULT_REPORT
FIG_DIR = lr.DEFAULT_FIGS


# ==================================================================================================
# 1. Pure-Python / schema & physics unit tests (no SU2 required)
# ==================================================================================================


def test_build_lowre_batch_schema_valid():
    batch = lr.build_lowre_batch()
    assert batch["n_jobs"] == 14
    assert batch["n_valid"] == 14
    assert len(batch["jobs"]) == 14

    reynolds_seen = {j["reynolds"] for j in batch["jobs"]}
    alphas_seen = {j["alpha_deg"] for j in batch["jobs"]}
    assert reynolds_seen == {1_800_000.0, 3_000_000.0}
    assert alphas_seen == {0.0, 4.0, 8.0, 12.0, 14.0, 16.0, 18.0}

    for job in batch["jobs"]:
        assert job["schema_valid"] is True
        assert job["schema_errors"] == []
        p = job["params"]
        assert p["turb_model"] == "SST"
        assert p["muscl_turb"] is True
        assert p["mesh_level"] == "medium"
        assert p["transition"] == "NONE"


def test_summarize_polar_and_turnover():
    # Exact linear slope = 0.10 /deg, intercept = 0.40 on 0..8 deg, peaking at alpha=14 (turnover at 16)
    def _row(alpha: float, cl: float, cd: float = 0.01, cm: float = -0.08, exit_code: int = 0) -> dict:
        return {
            "case_id": f"synth-{alpha:g}",
            "reynolds": 3_000_000.0,
            "alpha_deg": alpha,
            "mesh_level": "medium",
            "o1_state": "kept",
            "exit_code": exit_code,
            "cl": cl,
            "cd": cd,
            "cm_nose_up": cm,
            "y_plus_max": 0.9,
        }

    rows = [
        _row(0.0, 0.40, cd=0.009, cm=-0.084),
        _row(4.0, 0.80, cd=0.012, cm=-0.080),
        _row(8.0, 1.20, cd=0.016, cm=-0.072),
        _row(12.0, 1.50, cd=0.025, cm=-0.060),
        _row(14.0, 1.62, cd=0.033, cm=-0.052),
        _row(16.0, 1.55, cd=0.055, cm=-0.045),
        # Failed row should be excluded from valid calculations
        _row(18.0, 9.99, cd=0.999, cm=0.99, exit_code=1),
    ]

    summary = lr.summarize_polar(rows)
    assert summary["n_cases"] == 7
    assert summary["n_exit0"] == 6
    assert summary["fit_0_4"]["n_points"] == 2
    assert summary["fit_0_4"]["slope_per_deg"] == pytest.approx(0.10, rel=1e-12, abs=1e-12)
    assert summary["fit_0_4"]["cl_at_zero"] == pytest.approx(0.40, rel=1e-12, abs=1e-12)
    assert summary["fit_0_8"]["n_points"] == 3
    assert summary["fit_0_8"]["slope_per_deg"] == pytest.approx(0.10, rel=1e-12, abs=1e-12)
    assert summary["fit_0_8"]["cl_at_zero"] == pytest.approx(0.40, rel=1e-12, abs=1e-12)
    assert summary["cm_c4_0_4_mean"] == pytest.approx(-0.082, rel=1e-12, abs=1e-12)
    assert summary["cd_alpha0"] == pytest.approx(0.009, rel=1e-12)
    assert summary["cl_max"] == pytest.approx(1.62, rel=1e-12)
    assert summary["alpha_cl_max_deg"] == pytest.approx(14.0, rel=1e-12)
    assert summary["turned_over"] is True

    # Monotonic polar (peak at last valid row) has turned_over=False
    mono_rows = [r for r in rows if r["alpha_deg"] <= 14.0]
    mono = lr.summarize_polar(mono_rows)
    assert mono["cl_max"] == pytest.approx(1.62, rel=1e-12)
    assert mono["alpha_cl_max_deg"] == pytest.approx(14.0, rel=1e-12)
    assert mono["turned_over"] is False

    with pytest.raises(ValueError):
        lr.summarize_polar([_row(0.0, 0.40, exit_code=1)])


def test_compute_relative_re_scaling_math():
    polars = {
        "re_6m": {"cl_max": 1.80},
        "re_3m": {"cl_max": 1.70},
        "re_1p8m": {"cl_max": 1.62},
    }
    naca824 = {
        "re_6m": {"cl_max": 1.57},
        "re_3m": {"cl_max": 1.42},
    }
    ledger_clmax = 1.42
    ledger_band = (1.25, 1.55)

    sc = lr.compute_relative_re_scaling(polars, naca824, ledger_clmax, ledger_band)
    a63 = sc["anchor_6m_to_3m"]
    t18 = sc["target_3m_to_1p8m"]

    dcl_su2_6_3 = 1.70 - 1.80
    dcl_exp_6_3 = 1.42 - 1.57
    dcl_su2_3_1p8 = 1.62 - 1.70
    ratio_3_1p8 = 1.62 / 1.70
    cal_factor = dcl_exp_6_3 / dcl_su2_6_3
    expected_add = 1.42 + dcl_su2_3_1p8
    expected_ratio = 1.42 * ratio_3_1p8
    expected_cal = 1.42 + cal_factor * dcl_su2_3_1p8
    slope_log_exp = (1.42 - 1.57) / math.log(3.0 / 6.0)
    expected_log = 1.42 + slope_log_exp * math.log(1.8 / 3.0)

    assert a63["su2_delta_cl_max"] == pytest.approx(dcl_su2_6_3, rel=1e-12)
    assert a63["naca824_delta_cl_max"] == pytest.approx(dcl_exp_6_3, rel=1e-12)
    assert a63["su2_ratio"] == pytest.approx(1.70 / 1.80, rel=1e-12)
    assert a63["naca824_ratio"] == pytest.approx(1.42 / 1.57, rel=1e-12)
    assert a63["delta_agreement_error"] == pytest.approx(dcl_su2_6_3 - dcl_exp_6_3, rel=1e-12)

    assert t18["anchored_cl_max_1p8m_additive"] == pytest.approx(expected_add, rel=1e-12)
    assert t18["anchored_cl_max_1p8m_ratio"] == pytest.approx(expected_ratio, rel=1e-12)
    assert t18["anchored_cl_max_1p8m_calibrated"] == pytest.approx(expected_cal, rel=1e-12)
    assert t18["naca824_log_extrap_1p8m"] == pytest.approx(expected_log, rel=1e-12)
    assert t18["additive_inside_ledger_band"] is True
    assert t18["ratio_inside_ledger_band"] is True
    assert t18["calibrated_inside_ledger_band"] is True

    # Verify band check flips to False when band excludes predictions
    sc_narrow = lr.compute_relative_re_scaling(polars, naca824, ledger_clmax, (1.40, 1.50))
    t18_narrow = sc_narrow["target_3m_to_1p8m"]
    assert t18_narrow["additive_inside_ledger_band"] is False
    assert t18_narrow["ratio_inside_ledger_band"] is False
    assert t18_narrow["calibrated_inside_ledger_band"] is False


# ==================================================================================================
# 2. Recorded runs/t12_o1_lowre/summary.json schema & physical invariants
# ==================================================================================================


@pytest.fixture(scope="module")
def lowre_summary():
    assert SUMMARY_PATH.exists(), SUMMARY_PATH
    return json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))


def test_recorded_summary_hashes_and_pd39_governance(lowre_summary):
    expected_keys = {
        "generated_at",
        "pd39_absolute_o1_gate_status",
        "inputs",
        "naca824_reference",
        "polars",
        "re_scaling",
        "figure",
    }
    assert expected_keys.issubset(lowre_summary.keys())

    inp = lowre_summary["inputs"]
    assert inp["p2_json_sha256"] == lr._sha256(lr.P2_JSON)
    assert inp["r2_ledger_sha256"] == lr._sha256(lr.R2_LEDGER)
    assert inp["o1_spec_sha256"] == lr._sha256(lr.SPEC_PATH)

    status = lowre_summary["pd39_absolute_o1_gate_status"]
    assert "FAIL" in status
    assert "o1_su2_polar_validation.yaml" in status
    assert "untouched" in status.lower()


def test_all_14_cases_exit0_with_yplus_and_turnover(lowre_summary):
    pols = lowre_summary["polars"]
    assert pols["re_6m"]["n_cases"] == 8
    assert pols["re_6m"]["n_exit0"] == 8
    assert pols["re_3m"]["n_cases"] == 7
    assert pols["re_3m"]["n_exit0"] == 7
    assert pols["re_1p8m"]["n_cases"] == 7
    assert pols["re_1p8m"]["n_exit0"] == 7

    for key in ("re_6m", "re_3m", "re_1p8m"):
        p = pols[key]
        assert p["turned_over"] is True, key
        assert p["y_plus_max_worst"] is not None
        assert p["y_plus_max_worst"] < 2.0, (key, p["y_plus_max_worst"])
        for row in p["rows"]:
            assert row["exit_code"] == 0
            assert row["y_plus_max"] is not None
            assert row["y_plus_max"] < 2.0, (key, row["case_id"], row["y_plus_max"])

    # Monotonic Reynolds scaling: higher Re -> higher CL_max and lower CD(0 deg)
    assert pols["re_6m"]["cl_max"] > pols["re_3m"]["cl_max"] > pols["re_1p8m"]["cl_max"]
    assert pols["re_1p8m"]["cd_alpha0"] > pols["re_3m"]["cd_alpha0"] > pols["re_6m"]["cd_alpha0"]


def test_attached_linear_polars_and_moments_agree_with_naca824(lowre_summary):
    pols = lowre_summary["polars"]
    for key in ("re_6m", "re_3m", "re_1p8m"):
        p = pols[key]
        slope_0_8 = p["fit_0_8"]["slope_per_deg"]
        cm_mean = p["cm_c4_0_4_mean"]
        assert 0.095 <= slope_0_8 <= 0.106, (key, slope_0_8)
        assert -0.095 <= cm_mean <= -0.075, (key, cm_mean)


def test_anchored_1p8m_predictions_inside_r2_ledger_band(lowre_summary):
    naca_3m = lowre_summary["naca824_reference"]["re_3m"]["cl_max"]
    t18 = lowre_summary["re_scaling"]["target_3m_to_1p8m"]
    band_low, band_high = t18["r2_ledger_band"]

    pred_add = t18["anchored_cl_max_1p8m_additive"]
    pred_rat = t18["anchored_cl_max_1p8m_ratio"]
    pred_cal = t18["anchored_cl_max_1p8m_calibrated"]
    pred_log = t18["naca824_log_extrap_1p8m"]

    for name, val in (
        ("additive", pred_add),
        ("ratio", pred_rat),
        ("calibrated", pred_cal),
        ("naca_log_extrap", pred_log),
    ):
        assert band_low <= val <= band_high, (name, val, band_low, band_high)

    assert t18["additive_inside_ledger_band"] is True
    assert t18["ratio_inside_ledger_band"] is True
    assert t18["calibrated_inside_ledger_band"] is True

    assert naca_3m > pred_add > pred_cal
    assert naca_3m > pred_rat > pred_cal


# ==================================================================================================
# 3. Report, figure, standalone rendering, and protected-path invariants
# ==================================================================================================


def test_report_reproducible_byte_for_byte(lowre_summary):
    assert REPORT_PATH.exists(), REPORT_PATH
    fig_dir_rel = str(Path("figures") / FIG_DIR.name)
    rendered = lr.render_report(lowre_summary, fig_dir_rel)
    assert REPORT_PATH.read_text(encoding="utf-8") == rendered


def test_figure_and_sidecar_exist_and_match_summary(lowre_summary):
    png = FIG_DIR / "lowre_scaling.png"
    side = FIG_DIR / "lowre_scaling.json"
    assert png.exists() and side.exists()
    assert png.stat().st_size > 10 * 1024, png.stat().st_size
    assert side.stat().st_size > 0

    meta = json.loads(side.read_text(encoding="utf-8"))
    pols = lowre_summary["polars"]
    naca = lowre_summary["naca824_reference"]
    t18 = lowre_summary["re_scaling"]["target_3m_to_1p8m"]

    assert meta["figure"] == "lowre_scaling.png"
    assert meta["su2_cl_max"]["1.8M"] == pytest.approx(pols["re_1p8m"]["cl_max"], rel=1e-12)
    assert meta["su2_cl_max"]["3.0M"] == pytest.approx(pols["re_3m"]["cl_max"], rel=1e-12)
    assert meta["su2_cl_max"]["6.0M"] == pytest.approx(pols["re_6m"]["cl_max"], rel=1e-12)
    assert meta["naca824_cl_max"]["3.0M"] == pytest.approx(naca["re_3m"]["cl_max"], rel=1e-12)
    assert meta["naca824_cl_max"]["6.0M"] == pytest.approx(naca["re_6m"]["cl_max"], rel=1e-12)
    assert meta["anchored_1p8m"]["additive"] == pytest.approx(t18["anchored_cl_max_1p8m_additive"], rel=1e-12)
    assert meta["anchored_1p8m"]["ratio"] == pytest.approx(t18["anchored_cl_max_1p8m_ratio"], rel=1e-12)
    assert meta["anchored_1p8m"]["calibrated"] == pytest.approx(t18["anchored_cl_max_1p8m_calibrated"], rel=1e-12)
    assert meta["anchored_1p8m"]["naca_log_extrap"] == pytest.approx(t18["naca824_log_extrap_1p8m"], rel=1e-12)


def test_render_figure_and_report_standalone_tmp_path(lowre_summary, tmp_path):
    fig_out = tmp_path / "figs"
    png_str = lr.render_figure(lowre_summary, fig_out)
    png_path = Path(png_str)
    side_path = fig_out / "lowre_scaling.json"
    assert png_path.exists() and png_path.stat().st_size > 10 * 1024
    assert side_path.exists()
    assert json.loads(side_path.read_text(encoding="utf-8")) == json.loads(
        (FIG_DIR / "lowre_scaling.json").read_text(encoding="utf-8")
    )

    rep_path = tmp_path / "rep.md"
    rep_path.write_text(lr.render_report(lowre_summary, "figures/2026-12-30_task12_o1_lowre"), encoding="utf-8")
    assert rep_path.read_text(encoding="utf-8") == REPORT_PATH.read_text(encoding="utf-8")


def test_o1_spec_and_runs_pd_untouched():
    res = subprocess.run(
        [
            "git",
            "status",
            "--porcelain",
            "--",
            "data/task12/o1_su2_polar_validation.yaml",
            "runs/t12_o1_val/",
            "runs/task12/pd/",
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    assert res.stdout.strip() == "", res.stdout
