"""Preliminary design P10: the report and the Gate C brief are the text the code writes from the records, every carried
item has a disposition, and the documents say what a reader must not miss (what failed, what was not run, who built
and who reviewed). Nothing here asks a row to pass."""
import json
import re

import pytest

from prelim import p10_report as rep

REPO = rep.REPO
REPORT, GATEC, LOFT = REPO / rep.REPORT, REPO / rep.GATEC, REPO / rep.REC["loft"]
CLASSES = ("closed", "closed in part", "carried", "out of scope")


@pytest.fixture(scope="module")
def D():
    return rep.dispositions()


# ---- the dispositions (Gate C item C11) -----------------------------------------------------------------------------
def test_every_item_1_to_34_and_nr_1_to_23_has_one_disposition(D):
    assert [x["id"] for x in D["items"]] == list(range(1, 35))
    assert [x["id"] for x in D["not_run"]] == list(range(1, 24))


def test_each_disposition_is_one_of_the_gate_s_classes_with_what_the_class_needs(D):
    for x in D["items"] + D["not_run"]:
        assert x["class"] in CLASSES, x
        assert x["what"] and x["under"], x
        if x["class"] in ("closed", "closed in part"):
            assert x["records"], ("a closed item names its record", x["id"])
        if x["class"] == "out of scope":
            assert "PD-" in x["under"], x


def test_every_record_a_disposition_names_exists(D):
    for x in D["items"] + D["not_run"]:
        for path in x["records"]:
            assert (REPO / path).exists(), (x["id"], path)


def test_the_decisions_are_pd_1_to_pd_30_each_with_a_cost(D):
    assert [x["id"] for x in D["decisions"]] == [f"PD-{k}" for k in range(1, 31)]
    for x in D["decisions"]:
        assert x["kind"] in ("assumption", "owner ruling") and x["what"] and x["cost"], x
    assert [x["id"] for x in D["decisions"] if x["kind"] == "owner ruling"] == ["PD-22", "PD-25", "PD-28", "PD-30"]


def test_the_words_file_carries_no_number_of_the_aircraft(D):
    """Notes and costs are words: a decimal number there would be a result typed by hand (a table's number is a name)."""
    def words(text):
        return re.sub(r"Table \d+\.\d+", "Table", text or "")
    for x in D["items"] + D["not_run"]:
        assert not re.search(r"\d\.\d", words(x["note"])), x
    for x in D["decisions"]:
        assert not re.search(r"\d\.\d", words(x["cost"])), x


# ---- what the records say ---------------------------------------------------------------------------------------------
def test_every_package_row_has_a_text_and_a_verdict():
    for pid, _, key, report, _ in rep.PACKAGES:
        rows = rep.acceptance(key)
        assert rows, pid
        for label, what, verdict in rows:
            assert what and verdict, (pid, label)
        assert (REPO / report).exists(), report


def test_the_facts_are_the_records_values():
    F = rep.facts()
    rr = json.loads((REPO / rep.REC["reruns"]).read_text())
    assert F["clearance_in"] == min(rr["p3"]["gates"]["4"]["boxes"][f"main_gear_{s}_wheel"]["clearance_in"] for s in ("left", "right"))
    assert F["overturn_deg"] == rr["p4"]["envelope"]["payload_on"]["overturn_max_deg"]
    assert F["hh"] == json.loads((REPO / rep.REC["robustness"]).read_text())["info_gap"]["h_hat"]
    assert F["cd0_plus"] == json.loads((REPO / rep.REC["cd0"]).read_text())["cases"]["plus_10_percent"]["h_hat"]
    assert F["ballast_r1"] == rr["p4"]["ballast"]["ballast_every_loading_lb"]


def test_ep3_on_r1_is_quoted_from_r1_s_requirement_not_from_p8_s_forecast():
    """Review F-11."""
    F = rep.facts()
    assert f"at most {F['ep3_kt']:.1f} kt EAS" in (REPO / rep.REQUIREMENT_R1).read_text()
    assert F["ep3_kt"] != round(F["ep3_forecast_kt"], 1)
    text = rep.report_text()
    assert f"is {F['ep3_kt']:.1f} kt on r1" in text and rep.REQUIREMENT_R1 in text


def test_the_checklist_has_c1_to_c14_and_the_owner_items_cover_what_the_gate_must_put():
    assert [c[0] for c in rep.checklist()] == [f"C{k}" for k in range(1, 15)]
    items = rep.owner_items()
    assert [g[0] for g in items] == [f"GC-{k}" for k in range(1, 11)]
    titles = " | ".join(g[1] for g in items)
    for word in ("F-1", "CD0", "five band proposals", "O-2", "ballast", "shaft", "R8 and PD-3", "F-2", "F-3"):
        assert word in titles, word
    assert all(any("Option" in ln or "Asked of the owner" in ln or "O-1" in ln for ln in g[2]) for g in items)


def test_the_not_run_list_names_what_the_brief_asked_for():
    whats = " | ".join(x[0] for x in rep.not_run())
    for word in ("weight cost of P5's row 4", "gate 7", "row 10", "validation of the blade-element propeller"):
        assert word in whats, word
    v5 = rep.facts()["p6"][5]
    assert v5["verdict"] == "fail" and f"{v5['n_inside']} of {v5['n_judged']} points" in rep.report_text()


def test_a_failed_row_on_r1_is_reported_as_failed():
    F = rep.facts()
    text = rep.report_text()
    if F["clearance_in"] < F["clearance_required_in"] or F["overturn_deg"] > F["overturn_limit_deg"]:
        assert "fail by the convergence tolerance and are reported as failed" in text
        assert "GC-1" in text


def test_every_pd_record_starts_clean_and_has_a_log():
    for r in rep.records_state():
        assert r["git_dirty"] is False and r["unchanged"] is not False and r["has_log"], r


# ---- the committed documents ----------------------------------------------------------------------------------------
@pytest.mark.skipif(not REPORT.exists(), reason="no P10 report yet")
def test_the_report_is_generated_and_says_who_built_and_who_reviewed():
    text = REPORT.read_text()
    assert text == rep.report_text()
    head = "\n".join(text.splitlines()[:16])
    assert "This report does not decide Gate C" in head
    assert "P5, P7, P8, P9 and P9b were built on Opus 5.5" in head and rep.REVIEW in head
    for section in ("## 1. The aircraft of r1", "## 3. The packages", "## 7. Disposition of items 1 to 34",
                    "## 8. Disposition of NR-1 to NR-23", "## 9. Decisions PD-1 to PD-30", "## 10. Not run, failed, and still not known"):
        assert section in text, section


@pytest.mark.skipif(not GATEC.exists(), reason="no Gate C brief yet")
def test_the_gate_c_brief_is_generated_and_does_not_decide():
    text = GATEC.read_text()
    assert text == rep.gatec_text()
    assert "it does not decide the gate: Éder does" in text and "It is not the independent review the spec asks for" in text
    pt = rep.pytest_record()
    if pt:
        assert f"{pt['passed']} passed, {pt['xfailed']} xfailed, {pt['failures']} failed" in text


@pytest.mark.skipif(not LOFT.exists(), reason="no P10 loft record yet")
def test_the_loft_record_is_r1_s_loft_from_a_clean_tree_and_the_renders_name_it():
    lo = json.loads(LOFT.read_text())
    assert lo["inputs"]["git_dirty"] is False and lo["inputs"]["tree_unchanged_during_run"] is True
    assert lo["inputs"]["design"] == rep.REC["r1"] and lo["inputs"]["design_sha256"] == rep.sha256(rep.REC["r1"])
    assert lo["stl"]["sha256"] == rep.sha256(rep.OUT + "loft/loft.stl")
    assert lo["wetted_check"]["verdict"] == ("pass" if lo["wetted_check"]["worst_relative_difference"] <= lo["wetted_check"]["tolerance"] else "fail")
    figures = REPO / rep.FIGURES
    if figures.exists():
        for name in ("top", "side", "front", "perspective", "arrangement"):
            side = json.loads((figures / f"{name}.json").read_text())
            assert (figures / f"{name}.png").exists()
            assert side["stl_sha256"] == lo["stl"]["sha256"] and side["label"] == rep.RENDER_LABEL
