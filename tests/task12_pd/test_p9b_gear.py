"""Preliminary design P9b (main-gear stowage, owner ruling PD-28): tests written before the study record. They check
that the new Stage 1 terms leave every earlier record unchanged, that each candidate's route is the one its docstring
names (Raymer Table 12.5 for the fixed gear, (7.12) for an elliptic sponson, P4's clearance rule for shorter legs),
that each geometric search returns a shape that just fits, and that the choice follows CRITERION. No test asks a
candidate to pass a row."""
import json
import math

import pytest

from conceptual import geometry_sizing as geo
from conceptual import uav
from geometry3d import aircraft as ac
from measurement import info_gap
from prelim import p9_r1 as p9
from prelim import p9b_gear as gb

R0_DESIGN = p9.R0 / "design_pusher.json"
PASS0 = json.loads((p9.REPO / "runs/task12/pd/2026-11-28/p9/pass0/inputs.json").read_text())


@pytest.fixture(scope="module")
def built():
    return info_gap.Built(R0_DESIGN)


@pytest.fixture(scope="module")
def ref():
    return gb.reference()


# ---- Stage 1 ------------------------------------------------------------------------------------------------------
def test_three_equal_sponson_factors_are_pd27_s_one_factor(built):
    k = 1.4716796875
    one = built.build({"sponson_size_factor": k}, 11.0, W0=3600.0)[0]
    three = built.build({"sponson_length_factor": k, "sponson_width_factor": k, "sponson_depth_factor": k}, 11.0, W0=3600.0)[0]
    assert three["We"] == one["We"] and three["CD0_alt"] == one["CD0_alt"] and three["fuel"] == one["fuel"]


def test_an_elliptic_sponson_takes_7_12_on_the_mean_of_width_and_depth_and_the_equivalent_diameter(built):
    b, L = built.build({"sponson_length_factor": 1.3, "sponson_width_factor": 0.8, "sponson_depth_factor": 1.5}, 11.0, W0=3500.0)
    g = b["geom"]
    tyre = geo.main_tyre_in(L["main_wheel_load_fraction"] * 3500.0)["diameter"] / 12.0
    l, w, dd = (f * L[k] * tyre for f, k in ((1.3, "sponson_length_per_tyre"), (0.8, "sponson_depth_per_tyre"), (1.5, "sponson_depth_per_tyre")))
    assert (g["sponson_length"], g["sponson_width"], g["sponson_depth"]) == pytest.approx((l, w, dd), rel=1e-12)
    assert g["s_wet_sponsons"] == pytest.approx(2 * 3.4 * L["fuselage_fill"] * l * 0.5 * (w + dd), rel=1e-12)
    from conceptual import raymer_aero as aero
    b2, _ = built.build({"sponson_length_factor": 1.3, "sponson_width_factor": 1.5, "sponson_depth_factor": 1.5}, 11.0, W0=3500.0)
    atm = uav.isa(20000.0)
    cd = uav._polar(g, L, 250.0, atm, b["bhp"])[1]["sponsons"]
    cd_round = uav._polar(b2["geom"], L, 250.0, atm, b2["bhp"])[1]["sponsons"]
    ff = aero.form_factor_fuselage
    assert cd / cd_round == pytest.approx(ff(l / math.sqrt(w * dd)) * 0.5 * (w + dd) / (ff(l / dd) * dd), rel=1e-12)


def test_no_sponson_when_the_gear_stows_in_the_fuselage(built):
    b, _ = built.build({"main_gear_stowage": "fuselage"}, 11.0, W0=3500.0)
    assert b["geom"]["s_wet_sponsons"] == 0.0 and b["components"]["sponsons"] == 0.0
    b0, _ = built.build({}, 11.0, W0=3500.0)
    assert b["gear_drag_area"] == b0["gear_drag_area"]


def test_a_fixed_main_gear_is_table_12_5_in_the_clean_polar_and_only_the_nose_gear_goes_down(built):
    th = {"main_gear_stowage": "fixed", "fixed_gear_tyre_drag_per_area": 0.13, "fixed_gear_interference": 1.2}
    b, L = built.build(th, 11.0, W0=3500.0)
    b0, _ = built.build({}, 11.0, W0=3500.0)
    tyre = geo.main_tyre_in(L["main_wheel_load_fraction"] * 3500.0)
    a = tyre["diameter"] * tyre["width"] / 144.0
    struts = 2 * b["gear_length_in"] * L["strut_width_in"] / 144.0
    fixed = 1.2 * (0.13 * 2 * a + L["strut_drag_per_area"] * struts)
    assert b["geom"]["fixed_gear_dq"] == pytest.approx(fixed, rel=1e-12)
    nose = L["gear_interference"] * (L["tyre_drag_per_area"] * L["nose_tyre_scale"] ** 2 * a
                                     + L["strut_drag_per_area"] * b["gear_length_in"] * L["strut_width_in"] / 144.0)
    assert b["gear_drag_area"] == pytest.approx(nose, rel=1e-12)
    S = built.S_record
    # the fairings carry weight but no wetted-area drag: CD0 is r0's less its sponsons plus the fixed gear
    g0 = dict(b0["geom"], s_wet_sponsons=0.0)
    cd0_no_sponson = uav._polar(g0, L, 250.0, uav.isa(20000.0), b0["bhp"])[0]
    assert b["CD0_alt"] == pytest.approx(cd0_no_sponson + (1 + L["leakage_fraction"]) * fixed / S, rel=1e-9)
    assert b["components"]["sponsons"] == b0["components"]["sponsons"]


def test_the_gear_length_factor_multiplies_stage1_s_rule(built):
    b0, _ = built.build({}, 11.0, W0=3500.0)
    b, _ = built.build({"main_gear_length_factor": 0.95}, 11.0, W0=3500.0)
    assert b["gear_length_in"] == pytest.approx(0.95 * b0["gear_length_in"], rel=1e-15)


# ---- the loft -----------------------------------------------------------------------------------------------------
def test_the_loft_reads_a_sponson_width_and_a_placement_and_folds_aft_on_request(ref):
    d, L, A, ext, _ = ref
    s = {"kL": 1.6, "kW": 0.8, "kD": 1.4, "ahead": 0.45, "fold": "forward"}
    d1, L1 = gb.shaped(d, L, s["kL"], s["kW"], s["kD"]), gb.with_placement(L, s)
    m = p9.loft(d1, L1, A, ext)
    sl0, sd0 = gb.stage1_sponson(d, L)
    fa, fb, fc = A["loft"]["sponson_semi_axes_over_size"]
    sp = m["sponson_left"]
    assert (sp.a, sp.b, sp.c) == pytest.approx((fa * 1.6 * sl0, fb * 0.8 * sd0, fc * 1.4 * sd0), rel=1e-12)
    assert sp.centre[0] == pytest.approx(d["layout"]["x_main"] - 0.45 * 1.6 * sl0, rel=1e-12)
    fwd, _ = ac.arrangement(m, p9.loft_record(d1, L1), L1, A)
    aft, _ = ac.arrangement(m, p9.loft_record(d1, L1), dict(L1, main_gear_fold="aft"), A)
    x = d["layout"]["x_main"]
    assert fwd["main_gear_left_wheel"]["hi"][0] < x < aft["main_gear_left_wheel"]["lo"][0]
    assert x - fwd["main_gear_left_wheel"]["lo"][0] == pytest.approx(aft["main_gear_left_wheel"]["hi"][0] - x, rel=1e-12)


def test_pd27_s_rule_here_is_p9_s_recorded_scale(ref):
    d, L, A, ext, _ = ref
    assert gb.uniform(d, L, A, ext, 0.3)["kL"] == PASS0["values"]["sponson_size_factor"]
    assert gb.uniform(d, L, A, ext, 0.4)["kL"] == PASS0["detail"]["sponson_position_sensitivity"]["0.4"]
    assert gb.uniform(d, L, A, ext, 0.2)["kL"] == PASS0["detail"]["sponson_position_sensitivity"]["0.2"]


def test_the_least_length_just_holds_the_gear(ref):
    d, L, A, ext, _ = ref
    need = A["arrangement"]["box_clearance_in"]["value"]
    k = gb.least_length(d, L, A, ext, 0.9, 1.4, 0.45, "forward")
    s = {"kL": k, "kW": 0.9, "kD": 1.4, "ahead": 0.45, "fold": "forward"}
    assert gb.clearance(d, L, A, ext, s) >= need - 1e-9
    assert gb.clearance(d, L, A, ext, dict(s, kL=k - p9.SPONSON_TOL)) < need
    assert gb.least_length(d, L, A, ext, 0.2, 0.2, 0.45, "forward") is None


def test_the_indices_are_stage1_s_areas_over_r0_s():
    s = {"kL": 2.0, "kW": 0.5, "kD": 1.5}
    assert gb.wetted_index(s) == 2.0 and gb.frontal_index(s) == 0.75
    assert gb.wetted_index({"kL": 1.4717, "kW": 1.4717, "kD": 1.4717}) == pytest.approx(1.4717 ** 2, rel=1e-15)


def test_the_fairing_just_holds_the_wheel(ref):
    d, L, A, _, _ = ref
    f = gb.fairing_factor(d, L, A)
    sl0, sd0 = gb.stage1_sponson(d, L)
    fa, fb, fc = A["loft"]["sponson_semi_axes_over_size"]
    r, hw, _ = f["wheel_box_half_ft"]
    pts = ac.box_points(ac.box(-r, r, -hw, hw, -r, r))
    need = A["arrangement"]["box_clearance_in"]["value"] / 12.0
    from geometry3d.surfaces import Ellipsoid
    held = lambda k: Ellipsoid((0, 0, 0), fa * k * sl0, fb * k * sd0, fc * k * sd0).inside(pts, need).all()
    assert held(f["scale"]) and not held(f["scale"] - p9.SPONSON_TOL)


def test_shorter_legs_give_p4_s_nine_inches(ref):
    d, L, A, ext, mult = ref
    g = gb.gear_length_factor(d, L, A, ext, mult)
    assert g["clearance_in"] == pytest.approx(L["prop_clearance_in"], abs=0.01)
    assert g["factor"] < 1.0 and g["clearance_at_1_in"] > L["prop_clearance_in"]
    s = gb.shorter(d, 0.9)
    assert s["layout"]["h_cg"] == pytest.approx(0.9 * d["gear_length_in"] / 12 + 0.5 * d["fuselage"]["diameter"], rel=1e-15)


def test_the_fuselage_and_wing_checks_report_their_numbers(ref):
    d, L, A, ext, _ = ref
    fz = gb.fuselage_fit(d, L, A, ext)
    assert fz["n_pivots"] == 2 * len(gb.FUSELAGE_PIVOT_Y) * len(gb.FUSELAGE_PIVOT_Z)
    assert fz["fits"] == (fz["n_fit"] > 0)
    assert fz["inward_fold"]["leg_from_body_side_ft"] > fz["inward_fold"]["body_half_width_ft"] and not fz["inward_fold"]["fits"]
    w = gb.wing_fit(d, L, A, ext)
    assert w["stage1_fits_wing"] is False and w["fits"] == (w["wing_depth_at_half_track_in"] >= w["needed_in"]
                                                             and w["leg_from_wing_ft"] <= w["half_track_to_body_side_ft"])


# ---- the candidate ledgers and the choice ---------------------------------------------------------------------------
def test_a_candidate_ledger_changes_only_unbanded_entries(tmp_path):
    _L1, e1 = uav.load_ledger(p9.LEDGER_R1)
    entries = dict({k: 1.0 for k in gb.LOFT_ENTRIES}, **gb.sponson_entries({"kL": 1.2, "kW": 0.9, "kD": 1.3, "ahead": 0.45, "fold": "forward"}))
    path = tmp_path / "c.yaml"
    path.write_text(gb.candidate_ledger_text(entries, "test"))
    L, e = uav.load_ledger(path)
    assert "sponson_size_factor" not in L
    assert all(L[k] == 1.0 for k in gb.LOFT_ENTRIES) and L["main_gear_fold"] == "forward" and L["sponson_width_factor"] == 0.9
    banded = lambda x: {k: (q["value"], tuple(q["band"])) for k, q in x.items() if "band" in q}
    assert banded(e) == banded(e1)
    assert all("band" not in e[k] for k in gb.STOWAGE_ENTRIES if k in e)


def _res(h, W0, ground="pass", fits=True, converged=True, entries=()):
    g = {k: ground for k in ("overturn", "tipback", "propeller_clearance")}
    return {"fit_reference": {"fits": fits}, "lightest_8h": {"climb_limit_h": h, "W0_lb": W0, "ground": g, "fit": {"fits": fits},
                                                             "converged": converged, "entries": {k: 1.0 for k in entries}}}


def test_a_row_a_converged_rule_sets_is_at_its_limit_and_any_other_failing_row_fails():
    c = {"rule": {"stowage": "sponsons"}}
    v = gb.verdicts(c, _res(1.2, 3000, "fail", entries=("main_gear_half_track_factor",)))
    assert v["overturn"] == "at its limit" and v["tipback"] == "fail" and v["propeller_clearance"] == "fail"
    v = gb.verdicts(c, _res(1.2, 3000, "fail", converged=False, entries=("main_gear_half_track_factor",)))
    assert v["overturn"] == "fail"
    r = _res(1.2, 3000, entries=("sponson_length_factor",))
    r["lightest_8h"]["fit"]["fits"] = False
    assert gb.verdicts(c, r)["fit"] == "at its limit"
    r["fit_reference"]["fits"] = False
    assert gb.verdicts(c, r)["fit"] == "fail"


def test_choose_follows_the_criterion():
    c = lambda stowage="sponsons": {"rule": {"stowage": stowage}}
    cands = {"a": c("fuselage"), "b": c("fixed"), "x": c(), "y": c(), "z": c()}
    res = {"a": _res(2.0, 3000, fits=False), "b": _res(2.0, 3000), "x": _res(1.2, 3500), "y": _res(1.2005, 3400),
           "z": _res(1.3, 3600, "fail")}
    ch = gb.choose(cands, res)
    assert ch["chosen"] == "y" and set(ch["eligible"]) == {"x", "y"}
    assert ch["excluded"]["a"] == ["does not fit"] and ch["excluded"]["b"] == ["not retractable (R8)"]
    assert "overturn fails" in ch["excluded"]["z"]
    res2 = dict(res, x=_res(1.0, 3500), y=_res(1.04, 3400))
    assert gb.choose(cands, res2)["chosen"] is None


def test_the_track_factor_puts_p4_s_worst_loading_at_63_deg(ref):
    import copy
    d, L, A, ext, mult = ref
    route = p9.p4_route(d, dict(L, fuselage_cm_alpha_factor=mult), A, ext, gb.log_none)
    ov = route["evaluation"]["envelope"]["payload_on"]["overturn_max_deg"]
    k = gb.track_factor(d, L, route["layout"], ov)
    d2 = copy.deepcopy(d)
    d2["layout"]["gear_track"]["half_track_ft"] *= k
    from prelim import p4_methods as m
    lay = route["layout"]
    t, h = d["layout"]["gear_track"]["half_track_ft"], d["layout"]["h_cg"]
    arm = h / (math.tan(math.radians(ov)) * math.sin(math.atan(t / (lay["x_main"] - lay["x_nose"]))))
    assert m.overturn_deg(d, lay, lay["x_nose"] + arm) == pytest.approx(ov, abs=1e-9)
    assert m.overturn_deg(d2, lay, lay["x_nose"] + arm) == pytest.approx(L["overturn_max_deg"], abs=1e-9)


def test_the_track_factor_scales_stage1_s_track(built):
    b, _ = built.build({}, 11.0, W0=3500.0)
    d = dict(b, W0=3500.0, W_S=3500.0 / built.S_record, concept=built.d["concept"], A=built.d["A"])
    L = dict(built.L)
    t1 = uav.layout(d, L)["gear_track"]["half_track_ft"]
    t2 = uav.layout(d, dict(L, main_gear_half_track_factor=1.01))["gear_track"]["half_track_ft"]
    assert t2 == pytest.approx(1.01 * t1, rel=1e-12)


def test_pareto_keeps_the_shapes_no_other_beats_on_both():
    rows = [{"wetted_index": 1.0, "drag_index": 3.0}, {"wetted_index": 2.0, "drag_index": 2.0},
            {"wetted_index": 2.5, "drag_index": 2.5}, {"wetted_index": 3.0, "drag_index": 1.0}]
    assert gb.pareto(rows) == [rows[0], rows[1], rows[3]]


def test_measure_of_a_shape_rule_gives_the_least_length_and_the_loft_factors(ref):
    d, L, A, ext, mult = ref
    rule = {"stowage": "sponsons", "shape": {"kW": 1.0, "kD": 1.4, "ahead": 0.45, "fold": "forward"}}
    e, det = gb.measure(d, L, A, ext, mult, rule)
    assert e["sponson_length_factor"] == gb.least_length(d, L, A, ext, 1.0, 1.4, 0.45, "forward")
    f = gb.loft_factors(d, L, A, ext, e)
    assert all(e[k] == f[k] for k in gb.LOFT_ENTRIES)
    assert det["clearance_in"] >= A["arrangement"]["box_clearance_in"]["value"] - 1e-9
    e0, _ = gb.measure(d, L, A, ext, mult, {"stowage": "sponsons", "uniform": 0.3})
    assert e0["sponson_length_factor"] == e0["sponson_depth_factor"] == PASS0["values"]["sponson_size_factor"]
    assert e0["loft_wetted_factor_sponsons"] == pytest.approx(PASS0["values"]["loft_wetted_factor_sponsons"], rel=1e-12)


def test_the_least_length_steps_before_it_bisects_so_a_window_of_fit_is_found(monkeypatch, ref):
    d, L, A, ext, _ = ref
    fits = lambda k: 1.23 <= k <= 1.4 or k >= 2.6          # not monotonic, as a sponson whose centre moves with it
    monkeypatch.setattr(gb, "clearance", lambda d_, L_, A_, e_, s: 2.0 if fits(s["kL"]) else 0.0)
    k = gb.least_length(d, L, A, ext, 1.0, 1.0, 0.3, "forward")
    assert k == pytest.approx(1.23, abs=p9.SPONSON_TOL) and k >= 1.23
