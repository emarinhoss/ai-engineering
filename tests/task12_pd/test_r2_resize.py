"""The re-size after Gate C (r2): the code that carries the owner's rulings PD-31 to PD-36 into the ledger and the
neutral point. Written before the recorded runs. The record tests are in test_r2_record.py."""
import json

import pytest
import yaml

from conceptual import uav
from measurement import info_gap
from prelim import gatec_actions as ga
from prelim import p4_methods as m
from prelim import p7_spar as p7
from prelim import p9_r1 as p9
from prelim import p9b_gear as gb
from prelim import r2_resize as r2

REPO = p9.REPO
R = r2.rulings()


def test_cd0_factor_is_one_without_the_entry_and_equals_p1s_route():
    """PD-32: no entry, no change; a factor of 1.1 is P1's +10 % through leakage_fraction (1.10 x 1.05 - 1)."""
    d = p9.load(r2.R1)
    cd0 = lambda **o: info_gap.Built(r2.R1, overrides=o).build({}, mission=False, W0=d["W0_lb"])[0]
    base, factor, leak = cd0(), cd0(cd0_factor=1.1), cd0(leakage_fraction=1.1 * 1.05 - 1.0)
    assert base["CD0_alt"] == d["CD0"]["mission_altitude"]
    for k in ("CD0_alt", "CD0_sl", "CD0_takeoff", "CD0_landing"):
        assert factor[k] == pytest.approx(leak[k], rel=1e-12)
    assert factor["CD0_alt"] == pytest.approx(1.1 * base["CD0_alt"], rel=1e-12)
    assert factor["CD0_takeoff"] < 1.1 * base["CD0_takeoff"]          # the gear and flap drag are not multiplied


def test_cd0_band_and_target_are_the_ruling():
    assert R["cd0_factor"] == {"value": 1.0, "band": [0.9, 1.1]}
    assert R["target_h"] == p9.H_T == 1.05


def test_five_bands_are_p1s_proposals_and_the_shaft_band_is_pd21s():
    rows = {r["name"]: r for r in p9.load(REPO / "runs/task12/pd/2026-11-27/p1/p1.json")["ledger"]["audit"]["rows"] if r.get("proposed_band")}
    five = {k: v["band"] for k, v in R["bands"].items() if k != "shaft_lb_per_ft"}
    assert five == {k: [float(x) for x in r["proposed_band"]] for k, r in rows.items()} and len(five) == 5
    assert five == {"tail_interference_q": [1.04, 1.05], "cl_ground": [0.0, 0.1], "tyre_drag_per_area": [0.13, 0.25],
                    "gear_interference": [1.2, 1.284], "flap_cp_fraction": [0.44, 0.45]}
    assert R["bands"]["shaft_lb_per_ft"]["band"] == p9.load(p9.P4B_RECORD)["shaft_lb_per_ft"]["band"] == [2.0, 10.0]


def test_cl_max_band_keeps_the_old_relative_width():
    """F-8 (PD-33): the ends are the measured value times 1.3/1.5 and 1.7/1.5, i.e. -2/15 and +2/15."""
    lo, hi = r2.cl_max_band()
    assert lo == pytest.approx(1.41777 * 13.0 / 15.0, rel=1e-14) and hi == pytest.approx(1.41777 * 17.0 / 15.0, rel=1e-14)
    assert (round(lo, 6), round(hi, 6)) == (1.228734, 1.606806)
    assert 1.0 - lo / 1.41777 == pytest.approx(2.0 / 15.0, rel=1e-12) and hi / 1.41777 - 1.0 == pytest.approx(2.0 / 15.0, rel=1e-12)
    assert r2.recentred_band(3.0, 2.0, [1.0, 4.0]) == [1.5, 6.0]


def test_set_band_adds_and_replaces():
    text = ('assumptions:\n  a_b:   {value: 1.05, units: "-", confidence: published, source: "x, y"}\n'
            '  c:     {value: 2.0, units: lb/ft, confidence: assumed, band: [1.0, 3.0], source: "z"}\n')
    out = r2.set_band(r2.set_band(text, "a_b", [1.04, 1.05], "n1"), "c", [1.5, 2.5], "n2")
    e = yaml.safe_load(out)["assumptions"]
    assert e["a_b"] == {"value": 1.05, "units": "-", "confidence": "published", "band": [1.04, 1.05], "source": "x, y; n1"}
    assert e["c"]["band"] == [1.5, 2.5] and e["c"]["source"] == "z; n2"
    with pytest.raises(ValueError):
        r2.set_band(text, "missing", [0, 1], "n")


def test_padding_is_pd26s_ratio_tolerance():
    assert r2.PAD == 1.005 and R["padded"] == ["sponson_length_factor", "main_gear_half_track_factor"]
    assert r2.padded({"a": 2.0, "b": 1.0}, ["a"]) == {"a": 2.0 * 1.005, "b": 1.0}


def test_compare_judges_convergence_on_the_measured_values_and_reports_the_padding():
    kinds = {"sponson_length_factor": "ratio", "x": "ratio"}
    L = {"sponson_length_factor": 2.0 * r2.PAD, "x": 1.0}
    rows, ok = r2.compare(L, {"sponson_length_factor": 2.0 * 1.004, "x": 1.0}, kinds, ["sponson_length_factor"])
    assert ok and rows["sponson_length_factor"]["used"] == pytest.approx(2.0) and rows["sponson_length_factor"]["sized_with_at_least_measured"]
    rows, ok = r2.compare(L, {"sponson_length_factor": 2.0 * 1.006, "x": 1.0}, kinds, ["sponson_length_factor"])
    assert not ok and not rows["sponson_length_factor"]["sized_with_at_least_measured"]


@pytest.fixture(scope="module")
def r1_layout():
    d, L, A, ext = ga.r1()
    out = {}
    for name, LL in (("r1", L), ("r2_rule", dict(L, sponson_pitch_term=R["sponson_pitch_term"]))):
        c = p9.p4_context(d, LL, A, ext, p9.loft(d, LL, A, ext))
        out[name] = (c, p9.p4_base_layout(c))
    return d, out


def test_no_sponson_term_without_the_ledger_entry(r1_layout):
    d, lays = r1_layout
    c, lay = lays["r1"]
    assert "sponsons" not in lay
    assert "sponsons_moment" not in m.stability(c["d"], c["L"], lay, c["body"], c["src"])


def test_sponson_term_reproduces_action_a6_on_r1(r1_layout):
    """PD-34: with the entry, P4's neutral point on r1 at its recorded wing position gives A-6's recorded margins
    with the (3.7) term, and the term itself is A-6's."""
    d, lays = r1_layout
    c, lay = lays["r2_rule"]
    a6 = ga.load(ga.A4_RECORD)["cases"]["recorded_position"]
    st = m.stability(c["d"], c["L"], lay, c["body"], c["src"])
    assert st["sponsons_moment"]["both_ft3"] == pytest.approx(a6["sponsons_both"]["pure_3_7_ft3"], rel=1e-12)
    assert st["sponsons_moment"]["local_chord_ft"] == pytest.approx(a6["sponson_one"]["local_chord_ft"], rel=1e-12)
    full, empty = m.cg_ends(c["d"], c["L"], lay, c["tanks"], c["choices"])
    v = a6["variants"]["with_sponsons_3_7"]["static_margin"]
    mac = d["wing"]["mac"]
    assert (st["x_np_power_off_ft"] - full) / mac == pytest.approx(v["full"], abs=1e-9)
    assert (st["x_np_power_off_ft"] - empty) / mac == pytest.approx(v["empty"], abs=1e-9)
    c0, lay0 = lays["r1"]
    st0 = m.stability(c0["d"], c0["L"], lay0, c0["body"], c0["src"])
    assert st["x_np_power_off_ft"] < st0["x_np_power_off_ft"]             # a body ahead of the wing is destabilising


def test_owner_page_check_equals_the_values_p7_used():
    """PD-35 item 4: the rows the owner read on the printed page are the ones in pd_p7_choices.yaml."""
    check = yaml.safe_load((REPO / "data/task12/pd_p7_page_check.yaml").read_text())
    mat = p7.load_choices()["material"]
    for lam, row in check["rows"].items():
        assert {k: float(v) for k, v in row.items()} == {k: float(v) for k, v in mat[lam].items()}
    assert check["date"] == "2026-11-30" and check["result"] == "the values match" and "all nine values match" in check["closure"]
    assert sum(len(r) for r in check["rows"].values()) == 10          # nine distinct values; the density is printed for both laminates


def test_ledger_r2_is_written_again_from_its_measurement_record():
    if not r2.LEDGER_R2.exists():
        pytest.skip("data/task12/ledger_r2.yaml is not written yet")
    text = r2.LEDGER_R2.read_text()
    where = text.split("the loft measurement ")[1].split(".json")[0] + ".json"
    assert text == r2.ledger_r2_text(REPO / where)
    L, E = uav.load_ledger(r2.LEDGER_R2)
    rec = p9.load(REPO / where)
    for k in R["padded"]:
        assert L[k] == pytest.approx(rec["values"][k] * r2.PAD, rel=1e-15)
    for k, b in R["bands"].items():
        assert E[k]["band"] == b["band"] and b["band"][0] <= L[k] <= b["band"][1]
    assert E["cd0_factor"]["band"] == [0.9, 1.1] and L["cd0_factor"] == 1.0
    assert E["airfoil_cl_max"]["band"] == pytest.approx(r2.cl_max_band(), rel=1e-15) and L["sponson_pitch_term"] == "multhopp_3_7"
    # every other entry is r1's (the measured ones aside)
    L1, E1 = uav.load_ledger(gb.LEDGER_R1B)
    measured = set(gb.measured_kinds(gb.chosen()[1]))
    for k, v in L1.items():
        if k not in measured:
            assert L[k] == v, k
    assert set(L) - set(L1) == {"cd0_factor", "sponson_pitch_term"}
    new_bands = {k for k in E if "band" in E[k] and "band" not in E1.get(k, {})}
    assert new_bands == set(R["bands"]) | {"cd0_factor"}
