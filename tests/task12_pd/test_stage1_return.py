"""The return to Stage 1 after the re-size to r2 found no design (spec P9, "If 1 or 2 fails"): the records of
prelim/stage1_return.py, the summary and the generated report. Record tests: nothing is sized here."""
import pytest

from conceptual import uav
from measurement import info_gap
from prelim import p9_r1 as p9
from prelim import stage1_return as s1
from prelim import stage1_return_report as rep

REPO = p9.REPO
S = p9.load(rep.SUMMARY)
SCREEN = {name: p9.load(path) for name, path in rep.SCREENS}


def test_axes_are_the_gate_b_re_size_grids():
    assert s1.gate_b_axes() == ((450.0,), (13.0, 14.0, 15.0, 16.0, 17.0), (7.0, 8.0, 9.0, 10.0))
    assert [tuple(c) for c in SCREEN["grid"]["cells"]] == [(450.0, w, a) for w in (13.0, 14.0, 15.0, 16.0, 17.0) for a in (7.0, 8.0, 9.0, 10.0)]


def test_start_corners_are_the_failed_passes_and_members_of_u_at_the_target():
    E, C = s1.start_sets()
    assert (len(E), len(C)) == (4, 3)
    assert SCREEN["grid"]["corner_sets"] == {"endurance": E, "cliff": C}
    variables = {v["name"]: v for v in info_gap.uncertain_variables(uav.load_ledger(s1.LEDGER)[1])}
    for c in E + C:
        for name, x in c["moved"].items():
            lo, hi, *_ = info_gap.bounds(variables[name], s1.H_T)
            assert lo - 1e-12 <= x <= hi + 1e-12, (c["label"], name)


def test_every_record_is_from_a_clean_tree_with_r2s_ledger():
    heads = [*S["screens"], *S["cell_runs"], *S["studies"]]
    assert len(heads) >= 4
    for h in heads:
        assert h["clean_tree"] and h["tree_unchanged_during_run"], h["record"]
    for r in SCREEN.values():
        assert r["inputs"]["ledger_sha256"] == p9.sha256(s1.LEDGER) and r["inputs"]["h_T"] == 1.05


def test_screen_of_the_r2_cell_is_the_failed_passes_second_iteration():
    """The screen is the same function on the same corners as the r2 pass's last iteration, so W/S 13, A 8 must agree."""
    row = next(r for r in SCREEN["grid"]["rows"] if (r["W_S"], r["A"]) == (13.0, 8.0))
    old = p9.load(s1.PASS1)["sizing"]["iterations"][-1]["candidates"][0]
    assert row["status"] == old["status"] and not row["ok"]
    assert [(t["L_h"], t["class"], t.get("hours_E"), t.get("ratio_C")) for t in row["trace"]] == \
           [(t["L_h"], t["class"], t.get("hours_E"), t.get("ratio_C")) for t in old["trace"]]


def test_no_cell_holds_the_corners_at_the_ruled_engine_or_at_475():
    rows = SCREEN["grid"]["rows"] + SCREEN["ws"]["rows"] + [r for r in SCREEN["power"]["rows"] if r["P_hp"] == 475.0]
    assert len(rows) == 20 + 16 + 20 and not any(r["ok"] for r in rows)
    assert SCREEN["power"]["engine"]["photo_scaled_to_hp"] == [475.0, 500.0, 550.0] and SCREEN["power"]["engine"]["rated_hp"] == 450.0


def test_a_cell_marked_feasible_holds_every_condition():
    for v in rep.ranked(S):
        c = v["cell"]
        assert c["converged"] and not c["failed"] and c["R7_h"] >= 1.0
        assert c["worst_endurance_h"] >= S["screens"][0]["need_h"] - info_gap.R5_SLACK_H and c["worst_cliff_ratio"] <= 1.0
        assert c["P_hp"] != 450.0                      # none is a cell of the ruled engine


def test_first_iteration_of_a_cell_is_its_screen_row():
    """cells starts from the corner sets of the screen, so its first bisection must give the screen's row."""
    V = rep.verdicts(S)
    n = 0
    for c in S["cells"]:
        scr, it = V[rep.key(c["P_hp"], c["W_S"], c["A"])]["screen"], c["iterations"][0]
        if scr["ok"]:
            assert (it["L_sized_h"], it["W0_lb"]) == (scr["design"]["L_sized_h"], scr["design"]["W0_lb"])
            n += 1
        else:
            assert it["L_sized_h"] is None
    assert n >= 1


def test_the_cells_horizons_are_the_full_studys():
    """Where a cell has the full study, its take-off and landing horizons from `cells` are the study's own."""
    V = rep.verdicts(S)
    if not S["studies"]:
        pytest.skip("the full study of W/S 13, A 7 is not recorded yet")
    for st in S["studies"]:
        c = V[rep.key(st["P_hp"], st["W_S"], st["A"])]["cell"]
        assert (c["TO_h"], c["LD_h"]) == (st["TO_h"], st["LD_h"])
        assert st["design"] == c["record"]


def test_summary_is_what_the_records_give():
    built = rep.build()
    assert p9.plain(built) == {k: S[k] for k in built}


def test_report_is_generated_from_the_summary():
    assert rep.REPORT.read_text() == rep.report_text(S)
    text = rep.REPORT.read_text()
    assert "No cell is chosen here" in text and "No cell is recommended" in text


@pytest.mark.parametrize("name", ["grid", "ws", "power"])
def test_every_screen_row_is_in_the_report(name):
    text = rep.REPORT.read_text()
    for r in next(s for s in S["screens"] if s["name"] == name)["rows"]:
        assert f"| {r['W_S']:g} | {r['A']:g} | " in text
