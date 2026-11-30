"""Gate C actions A-1, A-4, A-5, A-6 and E-5 (prelim/gatec_actions.py): closed-form tests of the new functions, and
the records as recorded. Nothing here asks a row to pass: a verdict is checked only against its own numbers."""
import json
import math

import numpy as np
import pytest

from geometry3d import aircraft as ac
from geometry3d.surfaces import Ellipsoid
from prelim import gatec_actions as ga
from prelim import p4_methods as m
from prelim import p9r1_report

REPO = ga.REPO
A1, A4, A5 = REPO / ga.A1_RECORD, REPO / ga.A4_RECORD, REPO / ga.A5_RECORD
GATEA = REPO / ga.P9B / "gatea/gateA.json"


def cube(s):
    return ac.box(-s, s, -s, s, -s, s)


# ---- A-1: the inside test at a stated clearance ------------------------------------------------------------------------
def test_inside_at_and_the_bracket_on_a_sphere_with_a_known_clearance():
    """A cube of half-side s in a unit sphere: its corners are s sqrt(3) from the centre, and the sphere moved in by
    c has the radius 1 - c, so the largest clearance is 1 - s sqrt(3)."""
    ball, s = Ellipsoid((0.0, 0.0, 0.0), 1.0, 1.0, 1.0), 0.4
    exact = 1.0 - s * math.sqrt(3.0)
    assert ac.inside_at(ball, cube(s), exact - 1e-9) and not ac.inside_at(ball, cube(s), exact + 1e-9)
    lo, hi = ac.clearance_bracket(ball, cube(s), 1e-9)
    assert lo < exact < hi and hi - lo <= 1e-9


def test_the_gate_s_own_value_is_unchanged_and_is_the_lower_end_of_its_bracket():
    ball = Ellipsoid((0.0, 0.0, 0.0), 1.0, 1.0, 1.0)
    lo, hi = ac.clearance_bracket(ball, cube(0.4), 1e-3)
    assert ac.clearance_margin(ball, cube(0.4)) == lo
    assert hi - lo == 2.0 / 2 ** 11                       # the step the review found: 1/1024 ft


def test_a_box_with_exactly_the_required_clearance_can_lie_inside_the_gate_s_bracket():
    """The case of review N-1: the gate's value is below the true clearance by up to one step."""
    ball, s = Ellipsoid((0.0, 0.0, 0.0), 1.0, 1.0, 1.0), 0.4
    exact = 1.0 - s * math.sqrt(3.0)
    need = exact - 1e-4                                   # the box has a little more than `need`
    assert ac.inside_at(ball, cube(s), need)
    assert ac.clearance_margin(ball, cube(s)) < need      # and the gate's value still reads less than `need`


# ---- A-6: Multhopp's terms for a body beside the fuselage ------------------------------------------------------------
def test_sponson_width_is_the_ellipse_and_zero_outside_it():
    sp = Ellipsoid((10.0, 4.0, -1.0), 5.0, 0.8, 1.2)
    w = ga.sponson_width(sp)
    assert w(10.0) == pytest.approx(1.6) and w(13.0) == pytest.approx(1.6 * 0.8)
    assert w(4.0) == 0.0 and w(16.0) == 0.0


def test_the_pure_term_of_a_body_of_revolution_in_a_uniform_flow_is_twice_its_volume():
    """TM 1036, Fig. 2: with d(beta)/d(alpha) = 1, (3.7) gives 2 Vol for a body of revolution. The sponson is put
    wholly ahead of the leading edge and the upwash integral is G(xi) = xi."""
    sp = Ellipsoid((5.0, 4.0, -1.0), 3.0, 0.7, 0.7)

    class Wing:
        chord = staticmethod(lambda y: 6.0)
    t = ga.sponson_terms(sp, Wing, 20.0, 40.0, 0.5, lambda xi: np.asarray(xi, dtype=float))
    volume = 4.0 / 3.0 * math.pi * 3.0 * 0.7 * 0.7
    assert t["pure_3_7"]["total_ft3"] == pytest.approx(2.0 * volume, rel=1e-4)
    assert t["pure_3_7"]["behind_wing_ft3"] == 0.0 and t["widths_at_le_mid_te_ft"] == [0.0, 0.0, 0.0] and t["wing_3_10_ft3"] == 0.0


def test_the_wing_term_reproduces_the_report_s_own_example():
    """TM 1036, printed p. 13: a nacelle not beyond the trailing edge whose width at the wing centre is 3/4 of that at
    the leading edge gives 'about 0.5 b t^2'."""
    b, t = 1.3, 7.0
    assert ga.wing_moment_3_10(b, 0.75 * b, 0.0, t) / (b * t * t) == pytest.approx(0.5, abs=0.01)
    assert ga.wing_moment_3_10(b, b, b, t) == pytest.approx(0.0)        # a body of constant width adds nothing


# ---- A-5: the matrix ---------------------------------------------------------------------------------------------------
def test_number_row_takes_p1_s_margin_and_keeps_a_recorded_verdict():
    r = ga.number_row("R8", "x", "in", 0.99, 1.0, ">=", "e", "s")
    assert r["margin"] == pytest.approx(-0.01) and r["verdict"] == "fail"
    assert ga.number_row("R8", "x", "in", 1.01, 1.0, ">=", "e", "s")["verdict"] == "pass"
    assert ga.number_row("R8", "x", "in", 1.01, 1.0, ">=", "e", "s", verdict="fail")["verdict"] == "fail"
    band = ga.number_row("R13", "x", "MAC", 0.11, "0.05-0.15", "in band", "e", "s", L={"static_margin_min": 0.05, "static_margin_max": 0.15})
    assert band["margin"] == pytest.approx(0.04) and band["verdict"] == "pass"


# ---- E-5: the labels -------------------------------------------------------------------------------------------------------
def test_r1_s_requirement_is_the_text_its_unchanged_record_generates_and_says_r1():
    text = (REPO / ga.P8_R1 / "requirement_r1.md").read_text()
    assert text == ga.requirement_r1_text()
    head = "\n".join(text.splitlines()[:8])
    assert f"from `{ga.P8_R1}/p8.json`" in head and "runs/task12/pd/2026-11-28/p8/p8.json" not in text
    assert "r0's" not in text and "Fable reviews it before P9" not in text and "Reviewed by Fable on 2026-11-30" in head
    r = json.loads((REPO / ga.P8_R1 / "p8.json").read_text())
    for row in r["rows"]:                                 # every number of the record is still printed in its row
        line = next(ln for ln in text.splitlines() if ln.startswith(f"| {row['id']} |") and ln.count("|") == 5)
        for x in row["numbers"]:
            assert format(x["value"], x["fmt"]) in line, (row["id"], x["name"])


def test_gate_a_s_note_on_the_ceiling_is_written_from_r1_s_record():
    d = {"performance": {"service_ceiling_ft": 30183.7, "engine_table_top_ft": 35000.0, "service_ceiling_above_table_top": False}}
    note = p9r1_report.note_on_r1("A6", "The ceiling row value 31,738 ft is Stage 1's, read above the 30,000 ft engine-table top", d)
    assert "30,184 ft" in note and "35,000 ft" in note and "31,738" not in note
    assert p9r1_report.note_on_r1("A1", "", d) == ""
    assert p9r1_report.note_on_r1("A7", "as before", d).startswith("Gate B's note") and "as before" in p9r1_report.note_on_r1("A7", "as before", d)


def gatea_made_again():
    return "31,738" not in json.dumps(json.loads(GATEA.read_text())["items"])


@pytest.mark.skipif(not gatea_made_again(), reason="the Gate A record on r1 has not been made again with the corrected notes")
def test_the_gate_a_record_on_r1_carries_the_notes_the_code_writes_and_the_same_values():
    rec = json.loads(GATEA.read_text())
    now = json.loads(json.dumps(p9r1_report.p9.plain(p9r1_report.gate_a(p9r1_report.r1_design()))))
    assert rec["items"] == now["items"]
    assert rec["inputs"]["git_dirty"] is False and rec["inputs"]["tree_unchanged_during_run"] is True


# ---- the records -------------------------------------------------------------------------------------------------------
def clean(rec):
    return rec["inputs"]["git_dirty"] is False and rec["inputs"]["tree_unchanged_during_run"] is True


@pytest.mark.skipif(not A1.exists(), reason="no A-1 record yet")
def test_a1_record_is_the_gate_s_test_on_the_re_run_s_loft():
    r = json.loads(A1.read_text())
    assert clean(r) and r["same_loft_check"]["verdict"] == "pass" and r["same_loft_check"]["largest_difference_in"] <= ga.TOL_SAME
    g4 = ga.load(ga.RERUNS)["p3"]["gates"]["4"]
    assert r["required_in"] == g4["clearance_required_in"] and set(r["boxes"]) == {k for k, b in g4["boxes"].items() if b["inside"]}
    for name, b in r["boxes"].items():
        lo, hi = b["refined_bracket_in"]
        assert b["gate_value_in"] == b["gate_bracket_in"][0] == g4["boxes"][name]["clearance_in"]
        assert b["gate_bracket_in"][0] <= lo < hi <= b["gate_bracket_in"][1] and hi - lo <= 12.0 * ga.TOL_FT * 1.0001
        assert b["inside_at_required"] == (lo >= b["required_in"])     # the one test agrees with the refined bracket
    mw = r["main_wheel_boxes"]
    assert mw["all_inside_at_required"] == all(mw["inside_at_required"].values())
    assert mw["refined_minus_required_in"] == pytest.approx(mw["refined_clearance_in"] - r["required_in"])
    assert "not rewritten" in r["what_this_does_not_change"]


@pytest.mark.skipif(not A4.exists(), reason="no A-4/A-6 record yet")
def test_a4_a6_record_holds_the_wing_where_r1_has_it_and_judges_r13_on_its_own_numbers():
    r = json.loads(A4.read_text())
    d = ga.load(ga.R1)
    assert clean(r) and r["same_route_check"]["verdict"] == "pass"
    rec, route = r["cases"]["recorded_position"], r["cases"]["p4_route"]
    assert rec["layout"]["x_le"] == d["layout"]["x_le"] and rec["layout"]["x_main"] == d["layout"]["x_main"]
    assert route["layout"]["x_le"] == pytest.approx(ga.load(ga.RERUNS)["p4"]["x_le_p4_ft"], abs=1e-9)
    v = route["variants"]["fuselage_only"]["static_margin"]
    assert 0.5 * (v["full"] + v["empty"]) == pytest.approx(0.10, abs=1e-6)             # by placement
    for case in (rec, route):
        base = case["variants"]["fuselage_only"]
        assert base["neutral_point_shift_mac"] == pytest.approx(0.0, abs=1e-12)
        for name, x in case["variants"].items():
            sm = x["static_margin"]
            assert x["R13_verdict"] == ("pass" if all(m.SM_MIN <= sm[k] <= m.SM_MAX for k in sm) else "fail")
            assert sm["full"] == x["row1"]["gear_up/empty_weight_x1"]["sm_full"]
            assert sm["full"] - base["static_margin"]["full"] == pytest.approx(x["neutral_point_shift_mac"], abs=1e-12)
            assert x["payload_on"]["static_margin_min"] <= min(sm.values()) and x["payload_on"]["static_margin_max"] >= max(sm.values())
        # a body ahead of the wing is destabilising: each term moves the neutral point forward
        assert 0.0 > case["variants"]["with_sponsons_3_7"]["neutral_point_shift_mac"] > case["variants"]["with_sponsons_3_7_and_3_10"]["neutral_point_shift_mac"]
        assert case["sponsons_both"]["pure_3_7_ft3"] == pytest.approx(2.0 * case["sponson_one"]["pure_3_7"]["total_ft3"])
    assert set(r["not_run"]) == {"sensor_turret_masking", "directional_stability"}
    assert "TM 1036" in r["method"]["report"] and "(3.7)" in r["method"]["pure_moment"]


@pytest.mark.skipif(not A5.exists(), reason="no A-5 record yet")
def test_a5_matrix_has_every_requirement_no_blank_cell_and_the_stage_1_rows_as_recorded():
    r = json.loads(A5.read_text())
    assert clean(r) and r["blank_cells"] == [] and r["requirements_missing"] == []
    named = {q for row in r["rows"] for q in row["requirement_id"].split("/")}
    assert {f"R{i}" for i in range(1, 20)} <= named
    stage1 = ga.load(ga.COMPLIANCE)["rows"]
    for a, b in zip(stage1, r["rows"]):                   # Stage 1's rows come first, with their recorded values and verdicts
        assert b["requirement"] == a["requirement"] and b["verdict"].split(":")[0] == a["verdict"]
        assert a["value"] in ("", b["value"])
    for row in r["rows"]:
        assert row["evidence_class"] and row["margin"] is not None
        if isinstance(row["margin"], float) and "as recorded" not in row["requirement"] and "action A-1" not in row["requirement"] and row["requirement_id"] != "layout":
            assert row["verdict"] == ("pass" if row["margin"] >= 0.0 else "fail"), row["requirement"]
    r3 = next(row for row in r["rows"] if row["requirement_id"] == "R3")
    assert r3["verdict"].startswith("not run on r1") and "integrated climb" in r3["value"]
    assert (REPO / ga.OUT / "a5_compliance/compliance_matrix.md").read_text() == ga.matrix_text(r)


def test_a_rubber_engine_cannot_be_sized_with_r1_s_ledger():
    """The reason R3's procedure is 'not run' on r1: the integrated climb needs an engine table."""
    from conceptual import stage1
    d, L, _, _ = ga.r1()
    with pytest.raises(ValueError, match="integrated climb needs an engine table"):
        stage1.analyse("pusher", d["W_S"], d["A"], L, None, W0_guess=d["W0_lb"])
