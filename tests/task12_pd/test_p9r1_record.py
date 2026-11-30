"""Preliminary design P9 run again with P9b's stowage (PD-29): the records of r1 and the report revision. The
acceptance verdicts are judged again from the records by the spec's rules, the last pass sized with the committed
r1b ledger, every record comes from a clean tree, and the report is the one the code writes. Nothing asks a row to
pass."""
import json

import pytest

from prelim import p9_r1 as p9
from prelim import p9b_gear as gb
from prelim import p9r1_report as rep

SUMMARY = rep.P9B / "summary/summary.json"
REPORT = p9.REPO / "docs/validation/2026-11-29_task12_pd_p9_r1.md"
pytestmark = pytest.mark.skipif(not SUMMARY.exists(), reason="no P9 re-run summary yet")


@pytest.fixture(scope="module")
def s():
    return json.loads(SUMMARY.read_text())


def test_every_record_is_from_a_clean_tree(s):
    for k, v in s["inputs"]["records"].items():
        for path in (v if isinstance(v, list) else [v]):
            r = json.loads((p9.REPO / path).read_text())["inputs"]
            assert r["git_dirty"] is False, (k, path)
            if "tree_unchanged_during_run" in r:
                assert r["tree_unchanged_during_run"] is True, (k, path)


def test_the_last_pass_sized_with_the_committed_r1b_ledger_and_the_gate_b_seed(s):
    last = json.loads((p9.REPO / s["inputs"]["records"]["passes"][-1]).read_text())
    assert last["inputs"]["ledger_sha256"] == p9.sha256(gb.LEDGER_R1B)
    assert last["inputs"]["seed"] == 20261122 and last["inputs"]["n_samples"] == 200
    assert last["sizing"]["cell"] == {"P_hp": 450.0, "W_S": 13.0, "A": 8.0} and last["sizing"]["h_T"] == 1.05


def test_the_acceptance_rows_follow_from_the_records(s):
    R = {k: json.loads((p9.REPO / v).read_text()) for k, v in s["inputs"]["records"].items() if k != "passes"}
    assert s["acceptance"] == json.loads(json.dumps(rep.acceptance(R["robustness"], R["compliance"], s["table"])))
    hh = R["robustness"]["info_gap"]["h_hat"]
    assert s["acceptance"][0]["verdict"] == ("pass" if min(hh["R5_guarantee"], hh["R7"]) >= 1.0 else "fail")


def test_the_studies_ran_on_the_last_pass_s_r1(s):
    design = s["inputs"]["records"]["passes"][-1].replace("pass.json", "r1/design_pusher.json")
    for k in ("reruns", "robustness", "built", "cd0"):
        r = json.loads((p9.REPO / s["inputs"]["records"][k]).read_text())
        assert r["inputs"]["design"] == design, k


def test_the_report_is_generated_from_the_summary_and_marked_not_reviewed():
    text = REPORT.read_text()
    assert text == rep.report_text(SUMMARY)
    assert rep.REVIEW in "\n".join(text.splitlines()[:4])


def test_the_report_names_both_comparisons_of_gate_3(s):
    """Review 2026-11-30, F-4: the pass printed for gate 3 is against r1's own build-up; the record's verdict against
    Stage 1's areas is printed beside it, with the components that fail it."""
    g3 = json.loads((p9.REPO / s["inputs"]["records"]["reruns"]).read_text())["p3"]["gates"]["3"]
    line = next(x for x in REPORT.read_text().splitlines() if x.startswith("- **P3's gates on r1's loft:**"))
    assert f"gate 3 {g3['verdict_against_r1_build_up']}" in line
    assert f"the loft against Stage 1's (7.11)/(7.12) areas, is {g3['verdict']} on r1" in line
    for name in g3["failing"]:
        assert name in line
