"""Preliminary design P9b: the study record and its report. The choice is made again from the record by the
criterion, PD-27's candidate reproduces P9's numbers, the record comes from a clean tree, and the report is the one
the code writes from the record. Nothing here asks a candidate to pass."""
import json

import pytest

from prelim import p9_r1 as p9
from prelim import p9b_gear as gb

STUDY = gb.STUDY
REPORT = p9.REPO / "docs/validation/2026-11-29_task12_pd_p9b.md"
P9 = p9.REPO / "runs/task12/pd/2026-11-28/p9"
pytestmark = pytest.mark.skipif(not STUDY.exists(), reason="no P9b study record yet")


@pytest.fixture(scope="module")
def s():
    return json.loads(STUDY.read_text())


def test_the_study_is_from_a_clean_tree_that_did_not_change_and_used_the_committed_r1_ledger(s):
    assert s["inputs"]["git_dirty"] is False and s["inputs"]["tree_unchanged_during_run"] is True
    assert s["inputs"]["ledger_r1_sha256"] == p9.sha256(p9.LEDGER_R1)


def test_the_choice_follows_from_the_record_by_the_criterion(s):
    assert s["criterion"] == gb.CRITERION
    assert gb.choose(s["candidates"], s["results"]) == s["choice"]


def test_pd27_s_candidate_is_p9_s_sponson_and_its_r0_with_findings(s):
    pass0 = json.loads((P9 / "pass0/inputs.json").read_text())
    diag = json.loads((P9 / "diagnose/diagnose.json").read_text())
    e = s["results"]["PD-27"]["entries_reference"]
    assert e["sponson_length_factor"] == e["sponson_width_factor"] == e["sponson_depth_factor"] == pass0["values"]["sponson_size_factor"]
    for k in gb.LOFT_ENTRIES:
        assert e[k] == pytest.approx(pass0["values"][k], rel=1e-12), k
    r0f = s["results"]["PD-27"]["r0_with_findings"]
    assert r0f["W0_lb"] == pytest.approx(diag["r0_built_with_findings"]["W0_lb"], rel=1e-9)
    assert r0f["hours_on_station"] == pytest.approx(diag["r0_built_with_findings"]["hours_on_station"], rel=1e-9)
    assert s["results"]["PD-27"]["r0_with_findings_climb_limit_h"] == pytest.approx(
        min(r["climb_limit_h"] for r in diag["corners"]["r0_with_every_finding"] if "climb_limit_h" in r), abs=1e-9)


def test_every_lightest_design_is_stage1_at_8_h_with_its_candidate_s_ledger(s):
    from conceptual import uav
    for name, r in s["results"].items():
        for p in r["passes"]:
            L = uav.load_ledger((p9.REPO / p["record"]).parent / "ledger.yaml")[0]
            assert L["loiter_h"] == 8.0 and L["main_gear_stowage"] == p["entries"]["main_gear_stowage"], name
            assert "sponson_size_factor" not in L
            assert p9.sha256(p9.REPO / p["ledger"]) == p["ledger_sha256"]


def test_the_report_is_generated_from_the_record_and_marked_not_reviewed():
    from prelim import p9b_report
    text = REPORT.read_text()
    assert text == p9b_report.report_text(STUDY)
    assert gb.REVIEW in "\n".join(text.splitlines()[:4])


def test_the_committed_r1b_ledger_is_what_the_code_writes_from_its_inputs_record():
    if not gb.LEDGER_R1B.exists():
        pytest.skip("no r1b ledger committed yet")
    head = gb.LEDGER_R1B.read_text().splitlines()[2]
    src = head.split("measurement ")[1].split(".json")[0] + ".json"
    assert gb.LEDGER_R1B.read_text() == gb.ledger_r1b_text(p9.REPO / src)
    from conceptual import uav
    L, e = uav.load_ledger(gb.LEDGER_R1B)
    _L1, e1 = uav.load_ledger(p9.LEDGER_R1)
    banded = lambda x: {k: (q["value"], tuple(q["band"])) for k, q in x.items() if "band" in q}
    assert banded(e) == banded(e1)
    assert "sponson_size_factor" not in L and L["main_gear_stowage"] == "sponsons"
