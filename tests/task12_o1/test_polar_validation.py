"""Owner item O-1: the comparison of the validation batch with NACA Report 824, on SYNTHETIC results.

No SU2 result exists yet. The synthetic polar below is built from the measured references themselves (so a
perfect one passes) and then bent, one quantity at a time, to see each row fail or be left unjudged.
"""
import copy
import csv
import json

import pytest
import yaml

from analysis import task12_polar_validation as pv

SPEC = yaml.safe_load(pv.SPEC.read_text())
MEASURED = json.loads((pv.ROOT / SPEC["measured"]["record"]).read_text())["measured"]
SETS = {s["set"]: s for s in MEASURED}
with open(pv.TABLE, newline="") as _f:
    EXPECTED = list(csv.DictReader(_f))
FIT = SETS[SPEC["measured"]["linear_fit_set"]]["summary"]["fit"]
AFTER_PEAK = {10.0: -0.06, 12.0: 0.0, 14.0: -0.02, 16.0: -0.08, 18.0: -0.14, 20.0: -0.20}     # lift minus the peak


def synthetic(slope=1.0, cl_shift=0.0, peak_shift=0.0, cm_factor=1.0, cd_factor=1.0, fine=(1.0, 1.0, 1.0), y_plus=(0.5, 2.0),
              turns_over=True):
    """{case_id: result.json} for every case of the batch: the reference line up to 8 deg, then a peak at 12 deg
    equal to the measured maximum; drag on the rough set's polar; moment equal to the measured one."""
    out = {}
    for e in EXPECTED:
        re, alpha, level = float(e["reynolds"]), float(e["alpha_deg"]), e["mesh_level"]
        smooth = SETS[SPEC["measured"]["smooth_set"][re]]["summary"]
        if alpha <= 8.0:
            cl = FIT["cl_at_zero"] + cl_shift + slope * FIT["slope_per_deg"] * alpha
        elif turns_over:
            cl = smooth["cl_max"] + peak_shift + AFTER_PEAK[alpha]
        else:
            cl = smooth["cl_max"] + peak_shift + 0.01 * (alpha - 12.0)
        cd = cd_factor * (pv.interpolate(cl, SETS[4]["drag"]) or 0.02)
        cm = -cm_factor * smooth["cm_c4_linear_range"]                  # the record holds SU2's CMz: nose-down positive
        if level == "fine":
            cl, cd, cm = cl * fine[0], cd * fine[1], cm * fine[2]
        budget = int(e["max_iter"])
        out[e["case_id"]] = {
            "case_id": e["case_id"],
            "params": {"family": "airfoil2d", "camber_pct": 4.0, "thickness_pct": 15.0, "reynolds": re, "alpha_deg": alpha,
                       "transition": "NONE", "mesh_level": level, "max_iter": budget, "tag": e["tag"]},
            "metrics": {"cl": cl, "cd": cd, "cm": cm, "cl_drift_pct": 0.1, "cd_drift_pct": 0.2, "y_plus_mean": y_plus[0], "y_plus_max": y_plus[1]},
            "convergence": {"status": "not_converged", "iterations": budget // 2, "drift_pct": {"cl": 0.1, "cd": 0.2}},
            "run": {"exit_code": 0, "timeout": False, "iterations": budget // 2, "wall_time_s": 1000.0}}
    return out


def judge(records, errors=None):
    return pv.judge(SPEC, MEASURED, EXPECTED, records, errors)


def rows(result, name, reynolds=None):
    return [r for r in result["rows"] if r["row"].startswith(name) and reynolds in (None, r["reynolds"])]


def cid(reynolds, alpha, level="medium"):
    return next(e["case_id"] for e in EXPECTED if (float(e["reynolds"]), float(e["alpha_deg"]), e["mesh_level"]) == (reynolds, alpha, level))


# ---- the small pieces ----------------------------------------------------------------------------------------------
def test_line_fit_interpolate_and_peak():
    slope, cl0 = pv.line_fit([(-4.0, 0.0), (0.0, 0.4), (4.0, 0.8)])
    assert slope == pytest.approx(0.1) and cl0 == pytest.approx(0.4)
    assert pv.interpolate(0.5, [(1.0, 20.0), (0.0, 10.0)]) == pytest.approx(15.0)
    assert pv.interpolate(1.5, [(0.0, 10.0), (1.0, 20.0)]) is None                 # nothing is extrapolated
    assert pv.peak([(8.0, 1.2), (12.0, 1.5), (14.0, 1.4)]) == (12.0, 1.5)
    assert pv.peak([(8.0, 1.2), (12.0, 1.5)]) is None                              # still rising at the last angle
    assert pv.peak([]) is None


def test_row_verdicts():
    assert pv.row("x", 3e6, 1.0, 1.0, 0.04, 0.05, "")["verdict"] == "pass"
    assert pv.row("x", 3e6, 1.0, 1.0, -0.051, 0.05, "")["verdict"] == "fail"
    assert pv.row("x", 3e6, None, 1.0, None, 0.05, "")["verdict"] == "not judged"
    assert pv.row("x", 3e6, 1.0, 1.0, 9.9, None, "")["verdict"] == "report"
    assert pv.row("x", 3e6, None, None, None, None, "")["verdict"] == "report"     # a row without a verdict never blocks
    r = lambda v: {"verdict": v}                                                    # noqa: E731
    assert pv.overall([r("pass"), r("report")]) == "pass"
    assert pv.overall([r("pass"), r("fail"), r("not judged")]) == "fail"
    assert pv.overall([r("pass"), r("not judged")]) == "incomplete"
    assert pv.overall([r("report")]) == "incomplete" and pv.overall([]) == "incomplete"     # nothing judged is never a pass


# ---- the whole comparison ---------------------------------------------------------------------------------------
def test_a_polar_that_reproduces_the_references_passes_every_gated_row():
    res = judge(synthetic())
    assert res["verdict"] == "pass"
    assert {r["verdict"] for r in res["rows"]} == {"pass", "report"}
    assert len(rows(res, "lift-curve slope")) == 2 and len(rows(res, "drag against the rough set")) == 1
    assert rows(res, "drag against the rough set")[0]["reynolds"] == 6.0e6
    assert rows(res, "lift-curve slope", 6.0e6)[0]["reference"] == FIT["slope_per_deg"]     # set 1's fit at both Reynolds numbers
    assert rows(res, "maximum lift", 6.0e6)[0]["reference"] == SETS[2]["summary"]["cl_max"]
    assert all(c["state"] == "kept" for c in res["cases"]) and len(res["cases"]) == 31


def test_no_results_is_incomplete_never_a_pass():
    res = judge({})
    assert res["verdict"] == "incomplete"
    assert {r["verdict"] for r in res["rows"]} == {"not judged", "report"}
    assert all(c["state"] == "no record" for c in res["cases"])


@pytest.mark.parametrize("change, name, verdict", [
    (dict(slope=1.06), "lift-curve slope", "fail"), (dict(slope=1.04), "lift-curve slope", "pass"),
    (dict(cl_shift=0.06), "lift at zero angle", "fail"), (dict(cl_shift=-0.04), "lift at zero angle", "pass"),
    (dict(peak_shift=0.11), "maximum lift", "fail"), (dict(peak_shift=0.09), "maximum lift", "pass"),
    (dict(turns_over=False), "maximum lift", "not judged"),
    (dict(cm_factor=1.15), "moment about the quarter chord", "fail"), (dict(cm_factor=-1.0), "moment about the quarter chord", "fail"),
    (dict(cd_factor=1.25), "drag against the rough set", "fail"), (dict(cd_factor=0.85), "drag against the rough set", "pass"),
    (dict(y_plus=(1.1, 2.0)), "wall y+, largest node mean", "fail"), (dict(y_plus=(0.5, 5.5)), "wall y+, largest value", "fail"),
    (dict(y_plus=(None, None)), "wall y+, largest node mean", "not judged"),
    (dict(fine=(1.0, 1 / 1.06, 1.0)), "mesh, cd at 8 deg", "fail"), (dict(fine=(1.03, 1.0, 1.0)), "mesh, cl at 8 deg", "fail"),
    (dict(fine=(1.0, 1.0, 1.1)), "mesh, cm at 0 deg", "fail"), (dict(fine=(1.0, 1 / 1.04, 1.0)), "mesh, cd at 0 deg", "pass")])
def test_each_row_answers_to_its_own_quantity(change, name, verdict):
    res = judge(synthetic(**change))
    assert {r["verdict"] for r in rows(res, name)} == {verdict}
    assert res["verdict"] == {"fail": "fail", "not judged": "incomplete", "pass": "pass"}[verdict]


def test_the_moment_row_uses_minus_cmz():
    r = rows(judge(synthetic()), "moment about the quarter chord", 3.0e6)[0]
    assert r["su2"] == pytest.approx(SETS[1]["summary"]["cm_c4_linear_range"]) and r["su2"] < 0
    wrong = rows(judge(synthetic(cm_factor=-1.0)), "moment about the quarter chord", 3.0e6)[0]
    assert wrong["deviation"] == pytest.approx(-2 * SETS[1]["summary"]["cm_c4_linear_range"])        # a sign error is a miss of about 0.18


def test_drag_against_the_smooth_set_and_the_near_stall_mesh_rows_carry_no_verdict():
    res = judge(synthetic(cd_factor=3.0, fine=(1.5, 1.0, 1.0)))
    assert {r["verdict"] for r in rows(res, "drag against the smooth set")} == {"report"}
    assert {r["verdict"] for r in rows(res, "mesh, cl at 12 deg")} == {"report"}
    assert rows(res, "mesh, cl at 8 deg")[0]["verdict"] == "fail"


def test_a_run_that_used_its_whole_budget_is_dropped_and_the_kept_row_fails():
    recs = synthetic()
    c = cid(3.0e6, 4.0)
    recs[c]["convergence"]["iterations"] = recs[c]["run"]["iterations"] = recs[c]["params"]["max_iter"]
    res = judge(recs)
    kept = rows(res, "kept runs", 3.0e6)[0]
    assert kept["verdict"] == "fail" and kept["su2"] == 6 and "4.0" in kept["note"]
    assert next(x for x in res["cases"] if x["case_id"] == c)["state"] == "dropped"
    assert rows(res, "lift-curve slope", 3.0e6)[0]["how"].startswith("least squares over the 4 kept angles")
    assert rows(res, "kept runs", 6.0e6)[0]["verdict"] == "pass" and res["verdict"] == "fail"


def test_a_dropped_stall_point_can_leave_the_maximum_unjudged():
    recs = synthetic()
    for alpha in (14.0, 16.0, 18.0, 20.0):                               # every angle above the peak times out
        recs[cid(6.0e6, alpha)]["run"]["timeout"] = True
    res = judge(recs)
    r = rows(res, "maximum lift", 6.0e6)[0]
    assert r["verdict"] == "not judged" and "does not turn over" in r["note"]
    assert res["verdict"] == "incomplete"


def test_missing_and_failed_cases_are_listed_and_hold_the_verdict_back():
    recs = synthetic()
    gone, failed = cid(6.0e6, 0.0, "fine"), cid(3.0e6, 0.0)
    del recs[gone], recs[failed]
    res = judge(recs, {failed: {"reason": "timeout", "detail": "SU2 killed"}})
    states = {c["case_id"]: c for c in res["cases"]}
    assert states[gone]["state"] == "no record" and states[failed]["status"] == "failed: timeout"
    assert rows(res, "mesh, cd at 0 deg")[0]["verdict"] == "not judged"
    assert rows(res, "kept runs", 3.0e6)[0]["verdict"] == "not judged"
    assert res["verdict"] == "incomplete"


def test_a_record_that_is_not_of_the_batch_is_refused():
    recs = synthetic()
    other = copy.deepcopy(recs[cid(3.0e6, 0.0)])
    with pytest.raises(ValueError, match="not a case of the validation batch"):
        judge({**recs, "airfoil2d-0000000000": other})
    recs[cid(3.0e6, 0.0)]["params"]["transition"] = "BCM"
    with pytest.raises(ValueError, match="params are not the case table's"):
        judge(recs)


# ---- the files it writes -----------------------------------------------------------------------------------------
def write_runs(folder, records):
    for c, r in records.items():
        (folder / c).mkdir(parents=True)
        (folder / c / "result.json").write_text(json.dumps(r))


@pytest.mark.parametrize("change, verdict", [({}, "pass"), (dict(slope=1.08), "fail")])
def test_main_writes_the_verdict_record_and_the_report(tmp_path, change, verdict):
    write_runs(tmp_path / "runs", synthetic(**change))
    report = tmp_path / "report.md"
    pv.main(["--date", "2099-01-01", "--runs", str(tmp_path / "runs"), "--out", str(tmp_path / "out"), "--report", str(report)])
    rec = json.loads((tmp_path / "out/verdict.json").read_text())
    assert rec["verdict"] == verdict and len(rec["cases"]) == 31
    assert rec["inputs"]["spec_sha256"] == pv.sha256(pv.SPEC) and rec["inputs"]["case_table_sha256"] == pv.sha256(pv.TABLE)
    text = report.read_text()
    assert f"**Verdict: {verdict.upper()}.**" in text
    assert ("is not staged" in text) == (verdict != "pass")
    assert text.count("| `airfoil2d-") == 31
    if verdict == "fail":
        line = next(ln for ln in text.splitlines() if ln.startswith("| lift-curve slope") and "3 million" in ln)
        assert "**fail**" in line and "no tolerance and no setting was changed" in text


def test_the_report_of_an_empty_run_folder_says_incomplete(tmp_path):
    (tmp_path / "runs").mkdir()
    pv.main(["--date", "2099-01-01", "--runs", str(tmp_path / "runs"), "--out", str(tmp_path / "out"), "--report", str(tmp_path / "r.md")])
    assert "**Verdict: INCOMPLETE.**" in (tmp_path / "r.md").read_text()
    assert "31 without a record" in (tmp_path / "r.md").read_text()
