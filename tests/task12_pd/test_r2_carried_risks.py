"""Unit and recorded-artifact tests for prelim/r2_carried_risks.py and Task 12 r2 carried risks
(PD-35, PD-14, PD-32, O-3)."""
from __future__ import annotations

import itertools
import json
import subprocess
from pathlib import Path

import pytest

from conceptual import uav
from prelim import r2_carried_risks as cr

REPO = cr.REPO
RECORD_PATH = cr.DEFAULT_OUT / "carried_risks.json"
REPORT_PATH = cr.DEFAULT_REPORT
FIG_DIR = cr.DEFAULT_FIGS
FIG_PNG = FIG_DIR / "carried_risks_summary.png"
FIG_JSON = FIG_DIR / "carried_risks_summary.json"
OPEN_VSP_DIAG = cr.DEFAULT_OUT / "openvsp" / "openvsp_r2_diag.json"


# ==================================================================================================
# 1. Pure-Python helper unit tests (no OpenVSP required)
# ==================================================================================================


def test_independent_hoerner_torenbeek_cd0_identity_and_nonzero():
    design = json.loads(cr.R2_DESIGN.read_text(encoding="utf-8"))
    L_r2, _ = uav.load_ledger(cr.R2_LEDGER)
    wetted = {k: float(design["s_wet_drag_ft2"][k]) for k in cr.FIVE_COMPONENTS}

    res = cr._independent_hoerner_torenbeek_cd0(design, L_r2, wetted, 20000.0, 250.0)

    assert set(res["components_CD0"]) == set(cr.FIVE_COMPONENTS)
    for comp, val in res["components_CD0"].items():
        assert val > 0.0, comp

    assert res["geom_CD0"] > 0.0
    assert res["misc_CD0"] > 0.0
    assert res["leakage_CD0"] > 0.0
    assert res["total_CD0"] > 0.0
    assert res["geom_CD0"] == pytest.approx(sum(res["components_CD0"].values()), rel=1e-12)

    leak = float(L_r2["leakage_fraction"])
    assert leak == pytest.approx(0.05, rel=1e-12)
    assert res["leakage_CD0"] == pytest.approx(
        leak * (res["geom_CD0"] + res["misc_CD0"]),
        rel=1e-12,
    )
    assert res["total_CD0"] == pytest.approx(
        1.05 * (res["geom_CD0"] + res["misc_CD0"]),
        rel=1e-12,
    )
    assert res["total_CD0"] == pytest.approx(
        res["geom_CD0"] + res["misc_CD0"] + res["leakage_CD0"],
        rel=1e-12,
    )


def test_independent_hoerner_torenbeek_cd0_monotonicity_with_altitude_speed_and_laminar():
    design = json.loads(cr.R2_DESIGN.read_text(encoding="utf-8"))
    L_r2, _ = uav.load_ledger(cr.R2_LEDGER)
    wetted = {k: float(design["s_wet_drag_ft2"][k]) for k in cr.FIVE_COMPONENTS}

    # Higher altitude at fixed V_fps -> lower Re -> higher Cf -> higher component and total CD0
    cd_sl = cr._independent_hoerner_torenbeek_cd0(design, L_r2, wetted, 0.0, 250.0)
    cd_20k = cr._independent_hoerner_torenbeek_cd0(design, L_r2, wetted, 20000.0, 250.0)
    for k in cr.FIVE_COMPONENTS:
        assert cd_20k["components_CD0"][k] > cd_sl["components_CD0"][k], k
    assert cd_20k["geom_CD0"] > cd_sl["geom_CD0"]
    assert cd_20k["total_CD0"] > cd_sl["total_CD0"]

    # Lower speed at fixed altitude -> lower Re -> higher Cf -> higher component and total CD0
    cd_slow = cr._independent_hoerner_torenbeek_cd0(design, L_r2, wetted, 20000.0, 150.0)
    for k in cr.FIVE_COMPONENTS:
        assert cd_slow["components_CD0"][k] > cd_20k["components_CD0"][k], k
    assert cd_slow["total_CD0"] > cd_20k["total_CD0"]

    # All-turbulent (0% laminar) raises wing & tail CD0 while leaving bodies unchanged
    L_turb = dict(L_r2)
    L_turb["laminar_fraction_wing"] = 0.0
    cd_turb = cr._independent_hoerner_torenbeek_cd0(design, L_turb, wetted, 20000.0, 250.0)
    for k in ("wing", "horizontal_tail", "vertical_tail"):
        assert cd_turb["components_CD0"][k] > cd_20k["components_CD0"][k], k
    for k in ("fuselage", "sponsons"):
        assert cd_turb["components_CD0"][k] == pytest.approx(cd_20k["components_CD0"][k], rel=1e-12)
    assert cd_turb["total_CD0"] > cd_20k["total_CD0"]


def test_aggregate_vsp_compgeom_maps_sponsons_and_components():
    cg = {
        "wetted_ft2": {
            "wing": 488.2,
            "fuselage": 271.3,
            "horizontal_tail": 268.5,
            "vertical_tail": 60.3,
            "sponson_left": 48.95,
            "sponson_right": 48.95,
            "turret": 2.0,
            "spinner": 4.0,
        },
        "whole_ft2": {
            "wing": 540.5,
            "fuselage": 302.3,
            "horizontal_tail": 284.8,
            "vertical_tail": 71.5,
            "sponson_left": 54.5,
            "sponson_right": 54.5,
            "turret": 2.5,
            "spinner": 7.9,
        },
    }

    agg = cr._aggregate_vsp_compgeom(cg)
    assert set(agg) == set(cr.FIVE_COMPONENTS)
    assert agg["wing"] == {"wetted_ft2": 488.2, "whole_ft2": 540.5}
    assert agg["fuselage"] == {"wetted_ft2": 271.3, "whole_ft2": 302.3}
    assert agg["horizontal_tail"] == {"wetted_ft2": 268.5, "whole_ft2": 284.8}
    assert agg["vertical_tail"] == {"wetted_ft2": 60.3, "whole_ft2": 71.5}
    assert agg["sponsons"]["wetted_ft2"] == pytest.approx(97.90, rel=1e-12)
    assert agg["sponsons"]["whole_ft2"] == pytest.approx(109.00, rel=1e-12)

    # Missing sponson_right defaults to 0.0 cleanly
    partial = {
        "wetted_ft2": {"wing": 100.0, "sponson_left": 12.5},
        "whole_ft2": {"wing": 120.0, "sponson_left": 15.0},
    }
    agg_partial = cr._aggregate_vsp_compgeom(partial)
    assert agg_partial["sponsons"] == {"wetted_ft2": 12.5, "whole_ft2": 15.0}
    assert agg_partial["fuselage"] == {"wetted_ft2": 0.0, "whole_ft2": 0.0}


# ==================================================================================================
# 2. Recorded JSON schema & physical invariants
# ==================================================================================================


@pytest.fixture(scope="module")
def carried_record():
    assert RECORD_PATH.exists(), RECORD_PATH
    return json.loads(RECORD_PATH.read_text(encoding="utf-8"))


def test_carried_risks_schema_and_input_hashes(carried_record):
    expected_top = {
        "generated_at",
        "inputs",
        "cs23_gust_r2",
        "p3_gate8_r2",
        "cd0_second_route_r2",
        "propeller_r2",
        "figure",
    }
    assert expected_top.issubset(carried_record.keys())

    inp = carried_record["inputs"]
    assert inp["design"] == str(cr.R2_DESIGN.relative_to(REPO))
    assert inp["ledger"] == str(cr.R2_LEDGER.relative_to(REPO))
    assert inp["arrangement"] == str(cr.ARRANGEMENT.relative_to(REPO))
    assert inp["design_sha256"] == cr._sha256(cr.R2_DESIGN)
    assert inp["ledger_sha256"] == cr._sha256(cr.R2_LEDGER)
    assert inp["arrangement_sha256"] == cr._sha256(cr.ARRANGEMENT)


def test_cs23_gust_r2_invariants(carried_record):
    g = carried_record["cs23_gust_r2"]
    limits = g["r2_limits"]
    assert limits["positive_limit"] == pytest.approx(3.8, abs=1e-9)
    assert limits["positive_ultimate"] == pytest.approx(5.7, abs=1e-9)

    base = g["baseline_rebuild_check"]
    assert abs(base["recorded_W0_lb"] - 3382.45) < 0.01
    assert abs(base["rebuilt_W0_lb"] - 3382.45) < 0.01
    assert base["abs_diff_lb"] < 0.01
    assert base["power_ok"] is True
    assert base["power_margin_hp"] > 0.0

    cases = g["cases"]
    assert set(cases) == {"ruled", "cs23", "ruled_held_30"}
    for name, c in cases.items():
        assert len(c["points"]) == 12, name

    ruled = cases["ruled"]
    cs23 = cases["cs23"]
    held30 = cases["ruled_held_30"]
    r0_comp = g["r0_comparison"]

    assert 4.5 < cs23["largest_up_V_C_V_D"] < 5.5
    assert cs23["largest_up_V_C_V_D"] > 3.8
    assert cs23["largest_up_V_C_V_D"] < 5.7
    assert cs23["exceeds_pos_limit"] is True
    assert cs23["exceeds_pos_ultimate"] is False

    assert cs23["W0_change_lb"] > 200.0
    assert cs23["W0_change_lb"] < r0_comp["r0_cs23_W0_change_lb"]
    assert cs23["stage1_raised"]["power_ok"] is True
    assert cs23["stage1_raised"]["power_margin_hp"] > 0.0

    assert ruled["exceeds_pos_limit"] is False
    assert ruled["W0_change_lb"] == pytest.approx(0.0, abs=1e-9)
    assert ruled["W0_change_lb"] < held30["W0_change_lb"] < cs23["W0_change_lb"]


def test_p3_gate8_r2_invariants(carried_record):
    g8 = carried_record["p3_gate8_r2"]
    comps = g8["components"]
    assert set(comps) == set(cr.FIVE_COMPONENTS)

    for k in cr.FIVE_COMPONENTS:
        row = comps[k]
        assert abs(row["whole_rel_fine"]) <= 0.02, (k, row["whole_rel_fine"])
        expected_verdict = "pass" if abs(row["wetted_rel_fine"]) <= 0.02 else "fail"
        assert row["verdict_2pct"] == expected_verdict, k

    expected_failing = [k for k in cr.FIVE_COMPONENTS if comps[k]["verdict_2pct"] == "fail"]
    assert g8["failing_2pct"] == expected_failing

    assert g8["total_loft_wetted_ft2"] == pytest.approx(
        sum(comps[k]["loft_wetted_ft2"] for k in cr.FIVE_COMPONENTS),
        rel=1e-12,
    )
    assert g8["total_openvsp_fine_wetted_ft2"] == pytest.approx(
        sum(comps[k]["openvsp_fine_wetted_ft2"] for k in cr.FIVE_COMPONENTS),
        rel=1e-12,
    )
    assert abs(g8["total_wetted_rel_diff"]) <= 0.03

    imp = g8["r2_drag_and_mission_impact"]
    assert abs(imp["delta_CD0_alt_pct"]) <= 2.0
    assert abs(imp["delta_loiter_h"]) < 0.1


def test_cd0_second_route_r2_invariants(carried_record):
    cd = carried_record["cd0_second_route_r2"]
    conds = cd["conditions"]
    expected_conds = {"mission_alt_ref_250fps", "loiter_actual", "sea_level_ref_180fps"}
    assert set(conds) == expected_conds

    matched_routes = (
        "openvsp_hoerner_15lam",
        "openvsp_torenbeek_15lam",
        "hoerner_torenbeek_loft_areas",
        "hoerner_torenbeek_vsp_areas",
    )
    for cname in expected_conds:
        c = conds[cname]
        assert c["inside_pd32_10pct_band_matched_laminar"] is True, cname
        assert c["max_matched_laminar_spread_pct"] <= 10.0, cname
        for rname in matched_routes:
            assert abs(c[rname]["rel_vs_stage1_pct"]) <= 10.0, (cname, rname)

    # Lower Re at loiter (153 ft/s) than 250 ft/s at 20,000 ft raises CD0 across every route
    ref = conds["mission_alt_ref_250fps"]
    loit = conds["loiter_actual"]
    for route in ("stage1_raymer", *matched_routes, "openvsp_hoerner_all_turb"):
        assert loit[route]["total_CD0"] > ref[route]["total_CD0"], route


def test_propeller_r2_invariants(carried_record):
    pr = carried_record["propeller_r2"]
    audit = pr["p6_validation_audit"]
    assert audit["row3_verdict"] == "fail"
    assert audit["row5_verdict"] == "fail"
    assert len(audit["row3_cp_ratios"]) == 4
    assert audit["row5_max_eta_error"] > 0.10
    assert pr["o3_status"].startswith("open")

    bemt = pr["r2_bemt_diagnostic"]
    for pname in ("climb_sea_level", "cruise_out", "loiter", "cruise_back"):
        assert bemt[pname]["status"] == "computed", pname
        assert 0.0 < bemt[pname]["eta_bemt"] < 1.0, pname
    for pname in ("takeoff_0707_VTO", "static"):
        assert bemt[pname]["status"] == "no_pitch_absorbs_power", pname

    sweep = pr["r2_prop_f_sensitivity"]
    assert len(sweep) >= 2
    assert all(b["prop_f"] > a["prop_f"] for a, b in itertools.pairwise(sweep))
    assert all(
        b["hours_on_station"] > a["hours_on_station"] for a, b in itertools.pairwise(sweep)
    )
    assert all(
        b["takeoff_ground_roll_ft"] < a["takeoff_ground_roll_ft"]
        for a, b in itertools.pairwise(sweep)
    )

    by_f = {round(row["prop_f"], 2): row for row in sweep}
    assert by_f[0.80]["hours_on_station"] >= 8.0
    assert by_f[0.80]["passes_r5_8h"] is True
    assert by_f[0.75]["hours_on_station"] < 8.0
    assert by_f[0.75]["passes_r5_8h"] is False

    for row in sweep:
        assert row["passes_r5_8h"] is (row["hours_on_station"] >= 8.0)
        assert row["passes_r2_1500ft"] is (row["takeoff_ground_roll_ft"] <= 1500.0)


# ==================================================================================================
# 3. Report, figure sidecar, and reuse-openvsp consistency
# ==================================================================================================


def test_report_reproducible_byte_for_byte(carried_record):
    assert REPORT_PATH.exists(), REPORT_PATH
    fig_dir_rel = str(Path("figures") / FIG_DIR.name)
    rendered = cr.render_report(carried_record, fig_dir_rel)
    assert REPORT_PATH.read_text(encoding="utf-8") == rendered


def test_report_contains_key_json_values(carried_record):
    text = REPORT_PATH.read_text(encoding="utf-8")
    g = carried_record["cs23_gust_r2"]
    g8 = carried_record["p3_gate8_r2"]
    cd = carried_record["cd0_second_route_r2"]
    pr = carried_record["propeller_r2"]

    assert carried_record["generated_at"] in text
    assert g8["openvsp_version"] in text

    # PD-35 CS-23 tokens
    cs23 = g["cases"]["cs23"]
    held30 = g["cases"]["ruled_held_30"]
    for tok in (
        f"{cs23['largest_up_V_C_V_D']:.3f}",
        f"{cs23['W0_change_lb']:+.1f}",
        f"{cs23['wing_change_lb']:+.1f}",
        f"{cs23['structure_change_lb']:+.1f}",
        f"{cs23['stage1_raised']['power_margin_hp']:+.1f}",
        f"{g['r0_comparison']['r0_cs23_W0_change_lb']:.1f}",
        f"{held30['W0_change_lb']:+.1f}",
    ):
        assert tok in text, tok

    # PD-14 P3 Gate 8 tokens
    imp = g8["r2_drag_and_mission_impact"]
    for tok in (
        f"{100.0 * g8['total_wetted_rel_diff']:+.2f}%",
        f"{imp['delta_CD0_alt_pct']:+.2f}%",
        f"{imp['delta_loiter_h']:+.3f} h",
    ):
        assert tok in text, tok
    for k in cr.FIVE_COMPONENTS:
        r = g8["components"][k]
        for tok in (
            f"{r['loft_wetted_ft2']:.2f}",
            f"{r['openvsp_fine_wetted_ft2']:.2f}",
            f"{100.0 * r['wetted_rel_fine']:+.2f}%",
        ):
            assert tok in text, (k, tok)

    # PD-32 CD0 tokens
    for cname in ("mission_alt_ref_250fps", "loiter_actual", "sea_level_ref_180fps"):
        c = cd["conditions"][cname]
        for tok in (
            f"{c['stage1_raymer']['total_CD0']:.5f}",
            f"{c['openvsp_hoerner_15lam']['total_CD0']:.5f}",
            f"{c['openvsp_torenbeek_15lam']['total_CD0']:.5f}",
            f"{c['hoerner_torenbeek_loft_areas']['total_CD0']:.5f}",
            f"{c['hoerner_torenbeek_vsp_areas']['total_CD0']:.5f}",
            f"{c['openvsp_hoerner_all_turb']['total_CD0']:.5f}",
            f"{c['max_matched_laminar_spread_pct']:.1f}%",
        ):
            assert tok in text, (cname, tok)

    # O-3 / P6 tokens
    audit = pr["p6_validation_audit"]
    assert f"{audit['row5_max_eta_error']:.3f}" in text
    assert str(audit["row3_cp_ratios"]) in text
    for row in pr["r2_prop_f_sensitivity"]:
        assert f"{row['hours_on_station']:.3f}" in text
        assert f"{row['takeoff_ground_roll_ft']:.1f}" in text


def test_figure_and_sidecar_exist_and_match_record(carried_record, tmp_path):
    assert FIG_PNG.exists(), FIG_PNG
    assert FIG_JSON.exists(), FIG_JSON
    assert FIG_PNG.stat().st_size > 10 * 1024

    side = json.loads(FIG_JSON.read_text(encoding="utf-8"))
    assert side["figure"] == "carried_risks_summary.png"
    assert side["cs23_n_up"]["cs23"] == pytest.approx(
        carried_record["cs23_gust_r2"]["cases"]["cs23"]["largest_up_V_C_V_D"],
    )
    assert side["cs23_dW0_lb"]["cs23"] == pytest.approx(
        carried_record["cs23_gust_r2"]["cases"]["cs23"]["W0_change_lb"],
    )
    assert side["gate8_wet_rel_pct"]["wing"] == pytest.approx(
        100.0 * carried_record["p3_gate8_r2"]["components"]["wing"]["wetted_rel_fine"],
    )
    assert side["cd0_ref_routes"]["stage1"] == pytest.approx(
        carried_record["cd0_second_route_r2"]["conditions"]["mission_alt_ref_250fps"][
            "stage1_raymer"
        ]["total_CD0"],
    )
    assert side["prop_f_sweep"] == carried_record["propeller_r2"]["r2_prop_f_sensitivity"]

    # Confirm render_figure works standalone without OpenVSP
    out_fig = Path(cr.render_figure(carried_record, tmp_path / "figs"))
    assert out_fig.exists() and out_fig.stat().st_size > 10 * 1024
    assert (tmp_path / "figs" / "carried_risks_summary.json").exists()


def _assert_tree_approx(actual, expected, rel: float = 1e-12, abs_tol: float = 1e-12) -> None:
    if isinstance(expected, dict):
        assert isinstance(actual, dict)
        assert set(actual) == set(expected)
        for key in expected:
            _assert_tree_approx(actual[key], expected[key], rel=rel, abs_tol=abs_tol)
    elif isinstance(expected, list):
        assert isinstance(actual, list)
        assert len(actual) == len(expected)
        for a, b in zip(actual, expected):
            _assert_tree_approx(a, b, rel=rel, abs_tol=abs_tol)
    elif isinstance(expected, bool):
        assert actual is expected
    elif isinstance(expected, (int, float)):
        assert actual == pytest.approx(expected, rel=rel, abs=abs_tol)
    else:
        assert actual == expected


def test_cd0_second_route_recomputable_with_cached_openvsp_diag(carried_record):
    assert OPEN_VSP_DIAG.exists(), OPEN_VSP_DIAG
    design = json.loads(cr.R2_DESIGN.read_text(encoding="utf-8"))
    L_r2, _ = uav.load_ledger(cr.R2_LEDGER)
    vsp_diag = json.loads(OPEN_VSP_DIAG.read_text(encoding="utf-8"))

    recomputed = cr.analyze_cd0_second_route_r2(
        design,
        L_r2,
        vsp_diag,
        carried_record["p3_gate8_r2"],
    )
    _assert_tree_approx(recomputed, carried_record["cd0_second_route_r2"])


# ==================================================================================================
# 4. Protected-path check
# ==================================================================================================


def test_no_files_written_under_runs_task12_pd():
    res = subprocess.run(
        ["git", "status", "--porcelain", "--", "runs/task12/pd/"],
        cwd=REPO,
        check=True,
        capture_output=True,
        text=True,
    )
    assert res.stdout.strip() == "", res.stdout
