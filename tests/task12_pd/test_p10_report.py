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
        assert "are recorded as failed and are reported as failed" in text
        assert "GC-1" in text


def test_every_pd_record_starts_clean_and_has_a_log():
    for r in rep.records_state():
        assert r["git_dirty"] is False and r["unchanged"] is not False and r["has_log"], r


# ---- the independent Gate C review's actions and corrections (2026-11-30) ---------------------------------------------
def test_the_actions_facts_are_the_records_values():
    F = rep.facts()
    a1, a4 = (json.loads((REPO / rep.REC[k]).read_text()) for k in ("a1", "a4a6"))
    assert F["a1"] == a1["main_wheel_boxes"] and F["a1"]["gate_value_in"] == F["clearance_in"]
    assert F["held"] == a4["cases"]["recorded_position"]["variants"] and F["route"] == a4["cases"]["p4_route"]["variants"]
    assert F["wing_le_loft_ft"] == F["d1"]["layout"]["x_le"]
    assert F["route"]["fuselage_only"]["static_margin"]["full"] == pytest.approx(F["sm"]["full"], abs=1e-9)


def test_e1_the_clearance_is_stated_as_a_bracket_with_a1_s_result_and_no_shortfall_is_claimed():
    F = rep.facts()
    text = rep.report_text()
    words = rep.clearance_words(F)
    assert text.count(words) == 2 and words in rep.gatec_text()                      # "In short" and section 4; GC-1
    assert f"{F['a1']['gate_bracket_in'][0]:.4f} to {F['a1']['gate_bracket_in'][1]:.4f} in" in words
    assert ("every edge point of both main-wheel boxes is inside" in words) == F["a1"]["all_inside_at_required"]
    assert "recorded verdict is not rewritten" in words and "the owner's ruling" in words
    assert "main-wheel boxes, by " not in text                                       # the old sentence stated a shortfall


def test_e2_the_report_says_where_the_wing_is_for_each_static_margin_and_that_the_mean_is_by_placement():
    F = rep.facts()
    text = rep.report_text()
    rr = json.loads((REPO / rep.REC["reruns"]).read_text())["p4"]
    assert "That route re-places the wing" in text and "the mean is fixed by placement" in text
    assert f"{rr['x_le_p4_ft']:.3f} ft" in text and f"{F['wing_le_loft_ft']:.3f} ft" in text
    v = F["held"]["fuselage_only"]["static_margin"]
    assert f"{v['full']:.4f} / {v['empty']:.4f}" in text and F["held"]["fuselage_only"]["R13_verdict"] in ("pass", "fail")
    for k in ("with_sponsons_3_7", "with_sponsons_3_7_and_3_10"):                   # A-6: both readings, each with its verdict
        x = F["held"][k]
        assert f"| {x['static_margin']['full']:.4f} / {x['static_margin']['empty']:.4f} | {x['R13_verdict']} |" in text


def test_e3_e4_the_reach_is_from_the_loft_s_wing_and_the_lofted_sponson_is_given():
    F = rep.facts()
    text = rep.report_text()
    assert f"on the loft the sponsons reach {F['wing_le_loft_ft'] - F['sponson_nose_ft']:.2f} ft ahead of it" in text
    sp = json.loads((REPO / rep.REC["reruns"]).read_text())["p3"]["loft"]["sponson"]
    assert "sponson as lofted, an ellipsoid" in text and " x ".join(f"{2 * sp[k]:.2f}" for k in ("a", "b", "c")) in text
    assert "sponson in Stage 1's sizing, a box" in text


def test_e6_in_short_says_what_r1_is_not():
    text = rep.report_text()
    short = text[text.index("## In short"):text.index("## 1. The aircraft of r1")]
    for words in ("no three-dimensional flow solution", "no structure beyond the wing spar", "no control law", "no maker's engine or propeller data"):
        assert words in short, words


def test_the_matrix_in_the_report_is_the_a5_record_row_for_row():
    a5 = json.loads((REPO / rep.REC["a5"]).read_text())
    lines = rep.matrix_lines()
    rows = [ln for ln in lines if ln.startswith("| R") and not ln.startswith("| Req.") or ln.startswith("| layout")]
    assert len(rows) == len(a5["rows"])
    for ln, r in zip(rows, a5["rows"]):
        assert ln.startswith(f"| {r['requirement_id']} | {r['requirement']} |") and f"| {r['verdict']} | {r['evidence_class']} |" in ln


def test_each_action_a1_to_a8_has_a_state_and_a_record_or_a_reason():
    acts = rep.actions()
    assert [a[0] for a in acts] == [f"A-{k}" for k in range(1, 9)] + ["after"]
    for aid, what, state, where in acts:
        assert what and state and where, aid
        assert ("closed" in state or "open" in state or "made" in state), (aid, state)
    by = {a[0]: a for a in acts}
    # A-2, A-3 and A-7 were the owner's: open until he ruled at Gate C (PD-32, PD-35) and checked Table 14.4 (PD-35)
    for aid, words in (("A-2", "PD-35"), ("A-3", "PD-32")):
        assert ("closed by the owner's ruling" in by[aid][2] and words in by[aid][3]) if rep.outcome() else "open" in by[aid][2]
    assert ("closed" in by["A-7"][2] and "all nine values match" in by["A-7"][3] and rep.PAGE_CHECK in by["A-7"][3]) if rep.page_check() else "open" in by["A-7"][2]
    for aid, key in (("A-1", "a1"), ("A-4", "a4a6"), ("A-5", "a5"), ("A-6", "a4a6")):
        assert rep.REC[key] in by[aid][3] and (REPO / rep.REC[key]).exists()
    assert ("the owner's" in by["A-1"][2] or "owner's ruling PD-31" in by["A-1"][2]) and "not run" in by["A-6"][2]
    table = "\n".join(rep.action_lines())
    assert table in rep.report_text() and table in rep.gatec_text()


def test_the_sponson_checks_that_were_not_run_are_listed_as_not_run():
    whats = " | ".join(x[0] for x in rep.not_run())
    assert "masking of the sensor turret" in whats and "Directional stability" in whats


# ---- the committed documents ----------------------------------------------------------------------------------------
@pytest.mark.skipif(not REPORT.exists(), reason="no P10 report yet")
def test_the_report_is_generated_and_says_who_built_and_who_reviewed():
    text = REPORT.read_text()
    assert text == rep.report_text()
    head = text.split("## 1. The aircraft of r1")[0]            # everything before section 1 (the outcome section was added after the rulings)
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
    pt = rep.pytest_record(rep.PYTEST_ACTIONS) or rep.pytest_record()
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


# ---- after the owner's rulings at Gate C (PD-31 to PD-36) -----------------------------------------------------------------
def test_the_outcome_section_is_in_both_documents_with_every_ruling_and_the_result_of_the_action():
    o = rep.outcome()
    lines = rep.outcome_lines()
    block = "\n".join(lines)
    assert o["outcome"] == "pass with actions" and block in rep.report_text() and block in rep.gatec_text()
    assert [r["item"] for r in o["rulings"]] == [f"GC-{k}" for k in range(1, 11)] + ["F-8"]
    for r in o["rulings"]:
        assert f"| {r['item']} | {r['ruling']} | {r['decision']} |" in block
        assert re.fullmatch(r"PD-3[1-6]", r["decision"]) and r["decision"] in (REPO / rep.DECISIONS).read_text()
    r2s = rep.load(rep.R2_SUMMARY)
    assert r2s["r2"] is None and r2s["acceptance"][0]["verdict"] == "fail"
    assert "the re-size found no design" in block and "r1 stays the design on record" in block and rep.R2_REPORT_P9 in block
    assert "r2 is the design of record" not in rep.report_text() + rep.gatec_text()


def test_table_14_4_is_stated_as_closed_by_the_owner_s_check_everywhere_it_was_open():
    pc = rep.page_check()
    assert pc["closure"] == ("owner's check against the printed page, and the main session's comparison with the owner's photographs of "
                             "pp. 368–369, 2026-11-30: all nine values match")
    for text in (rep.report_text(), rep.gatec_text()):
        assert pc["closure"] in text and "**open: GC-8**" not in text and "values not checked against their page" not in text
    assert not any(p.suffix.lower() in (".jpg", ".jpeg", ".png", ".heic") and "14" in p.name and "table" in p.name.lower() for p in REPO.rglob("*aymer*"))
