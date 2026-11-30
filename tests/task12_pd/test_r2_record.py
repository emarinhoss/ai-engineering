"""The re-size after Gate C (r2): the committed records, the diagnosis and the report. The re-size found no design;
these tests hold the records to that, and the report to its records."""
import json

import pytest

from conceptual import uav
from measurement import info_gap
from prelim import p9_r1 as p9
from prelim import r2_diagnose as dg
from prelim import r2_resize as r2

REPO = p9.REPO
REPORT = REPO / "docs/validation/2026-11-30_task12_pd_p9_r2.md"
SUMMARY = dg.OUT / "summary/summary.json"
pytestmark = pytest.mark.skipif(not SUMMARY.exists(), reason="the re-size has not been run")


@pytest.fixture(scope="module")
def R():
    return {k: p9.load(v) for k, v in (("pass0", dg.PASS0), ("pass1", dg.PASS1), ("diagnose", dg.OUT / "diagnose/diagnose.json"), ("summary", SUMMARY))}


def test_every_record_started_clean_and_stayed_clean(R):
    for name, r in R.items():
        i = r["inputs"]
        assert i["git_dirty"] is False and i["tree_unchanged_during_run"] is True and len(i["commit"]) == 40, name
    assert R["pass1"]["inputs"]["seed"] == info_gap.SEED == 20261122 and R["pass1"]["inputs"]["n_samples"] == 200


def test_pass0_was_measured_on_r1_with_the_sponsons_term(R):
    p0 = R["pass0"]
    assert p0["inputs"]["reference"] == str(r2.R1.relative_to(REPO)) and p0["inputs"]["reference_sha256"] == p9.sha256(r2.R1)
    # the record's p4_route.sponsons_moment is null: P4's evaluation did not yet hand the term on when pass 0 ran
    # (prelim/p4_balance.evaluate does now); the term's presence shows in the ratio
    L1 = uav.load_ledger(r2.R1.parent / "ledger.yaml")[0]
    assert p0["values"]["fuselage_cm_alpha_factor"] > L1["fuselage_cm_alpha_factor"]          # the bodies' slope now holds the sponsons


def test_pass1_was_sized_with_the_committed_r2_ledger_and_found_no_design(R):
    p1 = R["pass1"]
    assert p1["inputs"]["ledger_sha256"] == p9.sha256(r2.LEDGER_R2) and p1["inputs"]["rulings_sha256"] == p9.sha256(r2.RULINGS)
    s = p1["sizing"]
    assert s["design"] is None and s["h_T"] == 1.05 and s["cell"] == {"P_hp": 450.0, "W_S": 13.0, "A": 8.0}
    it1, it2 = s["iterations"]
    assert it1["winner"] is not None and sorted(it1["corners_added"]) == ["cliff", "endurance"]
    assert it1["worst_at_target"]["endurance"]["hours"] < s["need_h"] and it1["worst_at_target"]["cliff"]["transit_ratio"] > 1.0
    assert it2["winner"] is None and "no L satisfies both" in it2["candidates"][0]["status"]
    for point in it1["worst_at_target"].values():                    # the rulings' harmful bands act at the worst points
        assert point["moved"]["cd0_factor"] == pytest.approx(1.0 + 1.05 * 0.1) and point["moved"]["shaft_lb_per_ft"] == pytest.approx(5.0 + 1.05 * 5.0)
        assert point["moved"]["airfoil_cl_max"] == pytest.approx(1.41777 - 1.05 * (1.41777 - r2.cl_max_band()[0]))
    assert not (dg.OUT / "pass1/r2").exists() and not (dg.OUT / "pass2").exists()          # nothing after the stop


def test_the_trace_has_no_loiter_that_meets_both_corner_sets(R):
    """The record's own trace: every sized loiter tried is either short at an endurance corner or not flyable at a
    cliff corner, and every loiter above the largest short one is not flyable."""
    s = R["pass1"]["sizing"]
    trace = s["iterations"][1]["candidates"][0]["trace"]
    short = [t for t in trace if t["class"] == "small"]
    heavy = [t for t in trace if t["class"] == "heavy"]
    assert len(short) + len(heavy) == len(trace) and short and heavy
    assert all(min(t["hours_E"]) < s["need_h"] and max(t["ratio_C"]) <= 1.0 for t in short)
    assert max(t["L_h"] for t in short) < min(t["L_h"] for t in heavy)


def test_diagnosis_reproduces_the_pass_and_its_values(R):
    d, p1 = R["diagnose"], R["pass1"]
    w = p1["sizing"]["iterations"][0]["worst_at_target"]
    D1, D8 = d["designs"]["iteration1"], d["designs"]["lightest_8h"]
    assert D1["endurance_point"]["hours"] == pytest.approx(w["endurance"]["hours"], abs=1e-6)
    assert D1["cliff_point"]["transit_ratio"] == pytest.approx(w["cliff"]["transit_ratio"], rel=1e-9) and D1["cliff_point"]["flyable"] is False
    t8 = next(t for t in p1["sizing"]["iterations"][1]["candidates"][0]["trace"] if t["L_h"] == 8.0)
    assert D8["endurance_point"]["hours"] == pytest.approx(t8["hours_E"][-1], abs=1e-3) and D8["cliff_point"]["transit_ratio"] == pytest.approx(t8["ratio_C"][-1], rel=1e-6)
    assert d["put_back_to"] == pytest.approx(dg.r1_reach(1.05))
    for D in (D1, D8):
        e, c = D["endurance_point"], D["cliff_point"]
        for k in dg.RULED:                                            # putting a harmful band back can only help
            assert e["put_back_alone"][k]["hours"] > e["hours"] and c["put_back_alone"][k]["transit_ratio"] < c["transit_ratio"]
        assert e["all_three_put_back"]["hours"] > max(v["hours"] for v in e["put_back_alone"].values())
        assert D["largest_h_along_the_endurance_point"] < 1.0                # short of R5's guarantee before h = 1 along that point


def test_summary_judges_the_rows_as_the_records_allow(R):
    s = R["summary"]
    assert s["r2"] is None and s["stopped"] is True
    assert [(a["row"], a["verdict"]) for a in s["acceptance"]] == [(1, "fail"), (2, "not judged (no r2)"), (3, "not tabulated (no r2)"), (4, "not run (no r2)")]
    for k, v in s["inputs"]["records"].items():
        assert p9.sha256(REPO / v) == s["inputs"]["sha256"][k], k


def test_report_is_generated_and_says_there_is_no_r2():
    text = REPORT.read_text()
    assert text == dg.report_text(SUMMARY)
    assert "**There is no r2.**" in text and "**P9's acceptance row 1 fails**" in text and "no ruling, band, tolerance or target was changed" in text
    assert "r1 stays as recorded" in text


def test_r1_is_untouched():
    """r1's design record is the one the earlier records hashed (the Gate C actions' record holds its sha256)."""
    a1 = p9.load(REPO / "runs/task12/pd/2026-11-30/gatec/a1_clearance/clearance.json")
    assert p9.sha256(r2.R1) == a1["inputs"]["sha256"]["design"]


def test_su2_job_specs_are_written_from_p2s_record_and_pass_the_schema_after_the_owner_ruling():
    """Owner ruling of 2026-11-30 on O-1 ("widen + validate first"): the schema has a high-Reynolds range, so the job
    specs pass it; none is run, and the low-Reynolds batch waits for the validation (tests/task12_o1/)."""
    from designs import make_task12_polars as mk
    j = json.loads(mk.OUT.read_text())
    assert j["n_jobs"] == len(j["jobs"]) == j["n_valid"] == sum(x["schema_valid"] for x in j["jobs"])
    assert j["fields_refused"] == []
    for x in j["jobs"]:
        assert x["params"]["family"] == "airfoil2d" and (x["params"]["camber_pct"], x["params"]["thickness_pct"]) == (4.0, 15.0)
        assert x["schema_errors"] == [] and x["params"]["transition"] == "NONE"
    assert min(x["params"]["reynolds"] for x in j["jobs"]) < 3.0e6            # the low-Reynolds points are among them


def test_the_draft_generators_for_r2_say_they_never_ran():
    for name in ("r2_checks.py", "r2_report.py"):
        assert (REPO / "prelim" / name).read_text().startswith('"""NOT YET RUN: A DRAFT.')
    from prelim import r2_checks, r2_report                                     # they import; nothing more is claimed
    assert r2_checks.OUT == dg.OUT and r2_report.REPORT_P9 == str(REPORT.relative_to(REPO))
