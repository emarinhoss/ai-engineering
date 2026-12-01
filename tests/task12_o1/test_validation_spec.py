"""Owner item O-1: the validation spec (tolerances fixed before any run), the job specs and the gate on batch 2.

The tolerances are written out again here on purpose: changing one in the spec file fails this test, so it cannot
happen quietly after a result exists.
"""
import csv
import json

import pytest
import yaml

from designs import make_task12_polars as mk
from mcp_server import queue
from mcp_server.schemas import to_params, validate
from worker.make_case import case_id

SPEC = mk.spec()
DOC = (mk.ROOT / "docs/specs/task12_o1_su2_polars.md").read_text()


def test_the_tolerances_are_the_ones_fixed_on_2026_11_30():
    assert SPEC["tolerances"] == {
        "slope_rel": 0.05, "cl_at_zero_abs": 0.05, "cl_max_abs": 0.10, "cm_abs": 0.010,
        "cd_rough_mean_abs_rel": 0.20, "cd_lift_band": [0.0, 0.7], "cd_smooth": "report",
        "y_plus_mean_max": 1.0, "y_plus_max_max": 5.0, "kept_alpha_range_deg": [-8.0, 8.0],
        "mesh": {"gated_alpha_deg": [0.0, 8.0], "reported_alpha_deg": [12.0], "cl_abs": 0.02, "cd_rel": 0.05, "cm_abs": 0.005}}
    assert SPEC["measured"]["smooth_set"] == {3.0e6: 1, 6.0e6: 2} and SPEC["measured"]["rough_set"] == {6.0e6: 4}
    assert SPEC["measured"]["linear_fit_set"] == 1 and SPEC["measured"]["linear_range_deg"] == [-6.0, 6.0]
    assert SPEC["solver"] == {"transition": "NONE", "max_iter": {"medium": 6000, "fine": 12000}}


def test_the_three_lift_tolerances_are_spec_p2s_row_5():
    p2 = (mk.ROOT / "docs/specs/task12_preliminary_design.md").read_text()
    assert "lift-curve slope within ±5 %, lift at zero angle within ±0.05" in p2
    assert "maximum lift within ±0.10 of the measured smooth value" in p2


def test_the_words_carry_the_same_numbers_and_the_caveats():
    for words in ("before any case of the new range was staged or run", "| 1 | lift-curve slope |", "| ±5 % | yes |", "| ±0.05 | yes |",
                  "| ±0.10 | yes |", "| ±0.010 | yes |", "| 20 % | yes |", "\\|Δcl\\| 0.02; cd 5 %; \\|Δcm\\| 0.005",
                  "Maximum lift from steady RANS is the weakest row", "y+ = 0.5", "Cf = 0.074 Re^(-1/5)", "Eq. (12.27), p. 282",
                  "No fully turbulent (`transition: NONE`) airfoil2d\n  case has ever been run in this repository",
                  "refuse to run unless the verdict record says \"pass\""):
        assert words in DOC, words


def test_the_references_the_spec_quotes_are_the_measured_records():
    measured = {s["set"]: s["summary"] for s in json.loads((mk.ROOT / SPEC["measured"]["record"]).read_text())["measured"]}
    assert f"{measured[1]['fit']['slope_per_deg']:.4f} per deg" in DOC and f"{measured[1]['fit']['cl_at_zero']:.3f}" in DOC
    assert f"{measured[1]['cl_max']:.3f} at 3e6" in DOC and f"{measured[2]['cl_max']:.3f} at 6e6" in DOC
    assert f"{measured[1]['cm_c4_linear_range']:.4f}".replace("-", "−") + " at 3e6" in DOC
    assert f"{measured[2]['cm_c4_linear_range']:.4f}".replace("-", "−") + " at 6e6" in DOC
    rough = sorted(json.loads((mk.ROOT / SPEC["measured"]["record"]).read_text())["measured"][3]["drag"])
    low = min(cd for _, cd in rough)
    inside = [cl for cl, cd in rough if cd <= 1.1 * low]
    assert -0.01 < min(inside) < 0.21 and 0.6 < max(inside) < 0.7          # the drag band is the rough set's low-drag range


# ---- the batches -------------------------------------------------------------------------------------------------
def test_the_validation_batch_is_two_measured_reynolds_numbers_and_a_mesh_check():
    cases = mk.batch_cases("validation")
    assert len(cases) == 31 and [c["part"] for c in cases].count("mesh_check") == 3
    polars = [c["params"] for c in cases if c["part"] == "validation"]
    assert sorted({p["reynolds"] for p in polars}) == [3.0e6, 6.0e6] and len(polars) == 28
    p2 = json.loads(mk.P2.read_text())
    assert {p["reynolds"] for p in polars} == {float(q["reynolds"]) for q in p2["su2"]["queue"]}            # P2's own queue
    angles = sorted({p["alpha_deg"] for p in polars})
    assert {float(q["alpha_deg"]) for q in p2["su2"]["queue"]} < set(angles) and (angles[0], angles[-1]) == (-12.0, 20.0)
    for p in (c["params"] for c in cases):
        assert (p["camber_pct"], p["thickness_pct"], p["transition"], p["tag"]) == (4.0, 15.0, "NONE", "t12_o1_val")
        assert (p["mesh_level"], p["max_iter"]) in (("medium", 6000), ("fine", 12000))
    fine = [c["params"] for c in cases if c["part"] == "mesh_check"]
    assert {p["reynolds"] for p in fine} == {6.0e6} and [p["alpha_deg"] for p in fine] == [0.0, 8.0, 12.0]
    assert {p["alpha_deg"] for p in fine} <= set(angles)                                                    # each has its medium twin


def test_the_low_reynolds_batch_is_the_stall_points_below_the_lowest_measured_set():
    cases = mk.batch_cases("low_re")
    res = sorted({c["params"]["reynolds"] for c in cases})
    assert len(cases) == 36 and len(res) == 3 and res[0] == pytest.approx(1.6396e6, rel=1e-4) and res[-1] < 3.0e6
    assert all(c["params"]["tag"] == "t12_o1_polars" and "stall" in c["why"] for c in cases)


def test_every_job_spec_passes_the_schema_and_the_file_is_current():
    j = json.loads(mk.OUT.read_text())
    assert j["n_jobs"] == len(j["jobs"]) == 67 and j["n_valid"] == 67 and j["fields_refused"] == []
    assert j["n_by_batch"] == {"validation": 31, "low_re": 36}
    assert j["low_re_may_be_staged"] is mk.validation_passed()[0]
    assert [x["params"] for x in j["jobs"]] == [to_params(validate(c["params"])[0]) for b in mk.BATCHES for c in mk.batch_cases(b)]


def test_the_committed_case_table_is_the_validation_batch():
    with open(mk.table("validation"), newline="") as f:
        rows = list(csv.DictReader(f))
    cases = mk.batch_cases("validation")
    assert [r["case_id"] for r in rows] == [case_id(to_params(validate(c["params"])[0])) for c in cases]
    assert len({r["case_id"] for r in rows}) == 31
    for r in rows:
        assert float(r["min_angle_deg"]) >= 40.0 and float(r["max_aspect_ratio"]) <= 5000.0 and float(r["max_growth"]) <= 1.25
    assert {r["timeout_s"] for r in rows if r["mesh_level"] == "fine"} == {"12197"}


# ---- the gate on batch 2 -----------------------------------------------------------------------------------------
@pytest.fixture
def scratch(tmp_path, monkeypatch):
    monkeypatch.setenv("SU2_QUEUE_DIR", str(tmp_path / "queue"))
    monkeypatch.setattr(mk, "VERDICT", tmp_path / "verdict.json")
    monkeypatch.setattr(mk, "table", lambda batch: tmp_path / f"{batch}.csv")
    one = mk.cases                                                      # one case per part keeps the test fast
    monkeypatch.setattr(mk, "cases", lambda part: one(part)[:1])
    return tmp_path


@pytest.mark.parametrize("verdict", [None, "fail", "incomplete"])
def test_the_low_reynolds_batch_is_not_staged_without_a_passing_validation(scratch, verdict):
    if verdict:
        (scratch / "verdict.json").write_text(json.dumps({"verdict": verdict}))
    assert mk.validation_passed()[0] is False
    with pytest.raises(SystemExit, match="low_re is not staged"):
        mk.stage("low_re")
    assert not (scratch / "queue" / "jobs").exists()


def test_stage_creates_and_submit_only_flags_and_writes_the_batch_file(scratch, capsys):
    rows = mk.stage("validation")
    assert len(rows) == 2 and all(queue.status(r["case_id"])[0]["status"] == "created" for r in rows)
    assert mk.stage("validation") == rows                               # staging again changes nothing
    mk.submit("validation")
    assert all(queue.status(r["case_id"])[0]["status"] == "pending" for r in rows)
    batch = json.loads((scratch / "queue/batches/t12_o1_validation.batch.json").read_text())
    assert [j["case_id"] for j in batch["jobs"]] == [r["case_id"] for r in rows]
    assert "NOT uploaded" in capsys.readouterr().out


def test_a_pass_releases_the_low_reynolds_batch(scratch):
    (scratch / "verdict.json").write_text(json.dumps({"verdict": "pass"}))
    rows = mk.stage("low_re")
    assert len(rows) == 1 and rows[0]["tag"] == "t12_o1_polars" and float(rows[0]["reynolds"]) < 3.0e6
    (scratch / "verdict.json").write_text(json.dumps({"verdict": "fail"}))
    with pytest.raises(SystemExit, match="low_re is not submitted"):
        mk.submit("low_re")
