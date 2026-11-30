"""Gate C actions on r1: the recorded runs the independent review asked for (A-1, A-4, A-5, A-6) and E-5's text.

Review: docs/reviews/2026-11-30_task12_gateC_independent_review.md. The owner approved the actions on 2026-11-30.
Nothing here changes r1, a gate's verdict or an earlier record; each command writes its own record.

    python -m prelim.gatec_actions clearance  --out runs/task12/pd/2026-11-30/gatec/a1_clearance
    python -m prelim.gatec_actions stability  --out runs/task12/pd/2026-11-30/gatec/a4_a6_stability
    python -m prelim.gatec_actions compliance --out runs/task12/pd/2026-11-30/gatec/a5_compliance
    python -m prelim.gatec_actions requirement

`clearance` (A-1): P3 gate 4's own inside test at exactly the required clearance on r1's loft, and the clearance of
every box to 1e-9 ft (the gate records the lower end of a bracket up to 0.001 ft wide).
`stability` (A-4, A-6): the static margin by P4's fuselage-inclusive neutral point with the wing where r1's record and
loft have it (P4's route re-places the wing), and the same with the forward sponsons' term added by Multhopp's method.
`compliance` (A-5): the compliance matrix on r1 with a margin and an evidence class in every row.
`requirement` (A-8, E-5): the envelope-protection requirement of r1 written again from its unchanged record.
The first three start from a clean committed tree. Units: ft, lb, rad unless a name says otherwise.
"""
import argparse
import copy
import json
import math
import platform
import sys
import time
from pathlib import Path

import numpy as np
import scipy
import yaml

from conceptual import uav
from geometry3d import aircraft as ac
from geometry3d.surfaces import Ellipsoid
from prelim import p1_package as p1
from prelim import p4_balance as p4
from prelim import p4_methods as m
from prelim import p4b_trade as p4b
from prelim import p8_report
from prelim import p9_r1 as p9
from prelim.record import tree_state

REPO = p9.REPO
P9B = "runs/task12/pd/2026-11-29/p9b/"
R1 = P9B + "pass3/r1/design_pusher.json"
RERUNS = P9B + "reruns/reruns.json"
COMPLIANCE = P9B + "checks/compliance.json"
INFO_GAP = P9B + "robustness/info_gap.json"
P8_R1 = P9B + "p8_r1"
P1_RECORD = "runs/task12/pd/2026-11-27/p1/p1.json"
OUT = "runs/task12/pd/2026-11-30/gatec/"
A1_RECORD, A4_RECORD, A5_RECORD = OUT + "a1_clearance/clearance.json", OUT + "a4_a6_stability/stability.json", OUT + "a5_compliance/compliance_matrix.json"
REVIEW = "docs/reviews/2026-11-30_task12_gateC_independent_review.md"
FABLE_REVIEW = "docs/reviews/2026-11-30_task12_pd_p5_p9b_review.md"
TOL_FT = 1e-9                 # A-1: the bracket of the refined clearance (the gate's own is 1e-3 ft)
TOL_SAME = 1e-9               # coding checks against the re-run record of 2026-11-29
# A-6: what was read in the source of P4's fuselage term for a body beside the fuselage (opened again on 2026-11-30)
MULTHOPP = {
    "report": "NACA TM 1036, H. Multhopp, 'Aerodynamics of the Fuselage' (data/task12/pd_p4_sources.yaml `reports.tm1036`)",
    "opened": "2026-11-30 from the url of that record; the file's sha256 equals the recorded one "
              "(b0c558a61cb53485e3893f56e69ee429ee69f94a03c0d0667da7a1abab33637f); the PDF is not committed",
    "pure_moment": "printed p. 12: for engine nacelles 'the pure nacelle moment ... is readily computable from equation "
                   "(3.7)'. (3.7) is the strip integral P4 uses for the fuselage (prelim/p4_methods.fuselage_moment)",
    "wing_moment_3_10": "printed p. 12-13: besides the pure moment there is 'a wing moment due to the effect of the nacelle', "
                        "'a further unstable contribution', 'of the order of magnitude of' (3.10): "
                        "M/q = -(pi/16) alpha_G [b_Gv + 2 b_Gm - 3 b_Gh] t_G^2, with the nacelle widths at the wing's leading "
                        "edge, centre and trailing edge and t_G the wing chord in the nacelle region. The report's own example "
                        "(b_Gh = 0, b_Gm = 3/4 b_Gv) is printed as about 0.5 b_G t_G^2, which the formula gives (0.49)",
    "not_quantified": "printed p. 13: 'the transverse flow to the engine nacelle is already under the influence of the "
                      "fuselage, so that the nacelle moments must be often increased in proportion'. The report gives no "
                      "factor, so none is applied",
    "wing_height": "printed p. 15: the formulas 'are not restricted to the midwing monoplane; the dependence ... on the "
                   "location of the wing relative to the fuselage is very slight'",
}
NOT_RUN = {
    "sensor_turret_masking": "not run. It is not a simple check: it needs the turret's line of sight against both sponson "
                             "surfaces over azimuth and depression, and R1 to R19 state no field of regard to judge it by",
    "directional_stability": "not run. It is not a simple check: PD-11 excludes lateral-directional analysis, and no yawing-moment "
                             "build-up (fin, fuselage, sponsons) exists in this repository to add the sponsons to",
}
STAGE1_CLASS = "Stage 1's own value on r1 (the sizing model on its own design, not an independent check)"
ROBUST_CLASS = "robustness study of the same model (r1's info-gap study)"


def load(path):
    return json.loads((REPO / path).read_text())


def sha256(path):
    return p9.sha256(REPO / path)


def r1():
    """r1's record, its ledger, the arrangement choices and the aft-fuselage extension, as the re-runs read them."""
    d = load(R1)
    L = uav.load_ledger((REPO / R1).parent / "ledger.yaml")[0]
    A = yaml.safe_load(p9.ARRANGEMENT.read_text())
    return d, L, A, d["fuselage"].get("extension_ft", 0.0)


def start(out, command, files):
    """The record's `inputs` block; stops unless the tree is clean."""
    own = str(out.relative_to(REPO))
    tree = tree_state(own)
    if tree["git_dirty"]:
        raise SystemExit(f"{command} starts from a clean committed tree; uncommitted: " + "; ".join(tree["git_dirty_files"]))
    out.mkdir(parents=True, exist_ok=True)
    return own, dict(tree, command="python -m prelim.gatec_actions " + " ".join(sys.argv[1:]), seed=None,
                     seed_note="no random numbers are drawn", python=platform.python_version(), numpy=np.__version__,
                     scipy=scipy.__version__, pyyaml=yaml.__version__, files=files, sha256={k: sha256(v) for k, v in files.items()})


def finish(out, own, res, name, t0, lines):
    end = tree_state(own)
    res["tree_at_end"] = end
    res["inputs"]["tree_unchanged_during_run"] = (not end["git_dirty"]) and end["commit"] == res["inputs"]["commit"]
    res["runtime_s"] = time.time() - t0
    (out / name).write_text(json.dumps(p9.plain(res), indent=1))
    (out / (Path(name).stem + ".log")).write_text("\n".join(lines) + "\n")


# ---- A-1: the gate's inside test at exactly the required clearance ---------------------------------------------------
def clearance_rows(model, d, L, A, tol_ft=TOL_FT):
    """Every box of P3's gate 4 that must lie inside a skin: is it inside with exactly the required clearance, the
    value the gate records (clearance_margin), the bracket that value is the lower end of, and the bracket to tol_ft."""
    need = ac.val(A["arrangement"]["box_clearance_in"]) / 12.0
    boxes, _ = ac.arrangement(model, p9.loft_record(d, L), L, A)
    rows = {}
    for name, b in boxes.items():
        if b["in"] is None:
            continue
        body = model[b["in"]]
        rows[name] = {"inside": b["in"], "required_in": 12.0 * need,
                      "inside_at_required": ac.inside_at(body, b, need),
                      "gate_value_in": 12.0 * ac.clearance_margin(body, b),
                      "gate_bracket_in": [12.0 * v for v in ac.clearance_bracket(body, b, 1e-3)],
                      "refined_bracket_in": [12.0 * v for v in ac.clearance_bracket(body, b, tol_ft)]}
    return rows


def cmd_clearance(out):
    t0 = time.time()
    own, inputs = start(out, "A-1", {"design": R1, "ledger": str(Path(R1).parent / "ledger.yaml"),
                                     "arrangement": str(p9.ARRANGEMENT.relative_to(REPO)), "reruns": RERUNS})
    d, L, A, ext = r1()
    rows = clearance_rows(p9.loft(d, L, A, ext), d, L, A)
    g4 = load(RERUNS)["p3"]["gates"]["4"]
    for name, r in rows.items():
        r["reruns_record_in"] = g4["boxes"][name]["clearance_in"]
        r["reruns_verdict"] = g4["boxes"][name]["verdict"]
    same = max(abs(r["gate_value_in"] - r["reruns_record_in"]) for r in rows.values())
    main = {k: r for k, r in rows.items() if k.startswith("main_gear_") and k.endswith("_wheel")}
    need = g4["clearance_required_in"]
    res = {"inputs": inputs, "action": "A-1 of " + REVIEW,
           "evidence_class": "geometry: the inside test of P3's gate 4 (geometry3d/aircraft.inside_at, the test clearance_margin "
                             "bisects on) at the required clearance, on r1's loft built with the re-run's code",
           "required_in": need, "tolerance_ft": TOL_FT, "boxes": rows,
           "same_loft_check": {"largest_difference_in": same, "tolerance": TOL_SAME, "verdict": "pass" if same <= TOL_SAME else "fail",
                               "what": "the gate's value computed here against the re-run record's, every box"},
           "main_wheel_boxes": {"inside_at_required": {k: r["inside_at_required"] for k, r in main.items()},
                                "all_inside_at_required": all(r["inside_at_required"] for r in main.values()),
                                "gate_value_in": min(r["gate_value_in"] for r in main.values()),
                                "gate_bracket_in": min(r["gate_bracket_in"] for r in main.values()),
                                "refined_clearance_in": min(r["refined_bracket_in"][0] for r in main.values()),
                                "refined_bracket_in": min(r["refined_bracket_in"] for r in main.values()),
                                "refined_minus_required_in": min(r["refined_bracket_in"][0] for r in main.values()) - need},
           "every_box_inside_at_required": all(r["inside_at_required"] for r in rows.values()),
           "what_this_does_not_change": "Gate 4's recorded verdict on r1 (fail, " + RERUNS + ") is not rewritten, and its verdict "
                                        "logic is unchanged. Whether this run closes the fit row is the owner's ruling (GC-1). "
                                        "P4's overturn row (a computed angle over its limit) is not touched by this run."}
    mw = res["main_wheel_boxes"]
    lines = [f"commit {inputs['commit']}, clean tree", f"required clearance {need} in; boxes tested: {len(rows)}",
             f"same loft as the re-run: largest difference of the gate's value {same:.3g} in ({res['same_loft_check']['verdict']})"]
    lines += [f"{k}: inside at exactly the required clearance: {r['inside_at_required']}; gate value {r['gate_value_in']:.8f} in "
              f"(bracket {r['gate_bracket_in'][0]:.8f} to {r['gate_bracket_in'][1]:.8f}); refined {r['refined_bracket_in'][0]:.8f} to "
              f"{r['refined_bracket_in'][1]:.8f} in" for k, r in rows.items()]
    lines.append(f"main-wheel boxes: all inside at {need} in: {mw['all_inside_at_required']}; refined clearance {mw['refined_clearance_in']:.6f} in")
    finish(out, own, res, "clearance.json", t0, lines)
    print("\n".join(lines))


# ---- A-4 and A-6: the neutral point with the wing held, and with the sponsons' term ----------------------------------
def sponson_width(sp):
    """Width (ft) of an ellipsoid at the stations x: 2 b sqrt(1 - ((x - x_centre)/a)^2), zero ahead of and behind it."""
    return lambda x: 2.0 * sp.b * np.sqrt(np.clip(1.0 - ((np.asarray(x, dtype=float) - sp.centre[0]) / sp.a) ** 2, 0.0, None))


def wing_moment_3_10(b_le, b_mid, b_te, chord):
    """Size of Multhopp's (3.10) per radian (TM 1036, printed p. 13): (pi/16) (b_v + 2 b_m - 3 b_h) t^2, in ft^3,
    nose-up: the wing moment a nacelle adds, from its widths at the wing's leading edge, centre and trailing edge."""
    return math.pi / 16.0 * (b_le + 2.0 * b_mid - 3.0 * b_te) * chord ** 2


def sponson_terms(sp, wing, x_le, x_tail, dah_da, upwash):
    """Multhopp's two terms for ONE sponson, (1/q) dM/d(alpha) in ft^3 per radian, nose-up. `pure`: (3.7) on the
    sponson's width with P4's own function, the upwash of Fig. 8 in chords of the wing at the sponson's span station
    (the leading edge is unswept, so it is at x_le there too). `wing`: (3.10) with the sponson's widths at that
    chord's leading edge, middle and trailing edge."""
    chord = float(wing.chord(abs(sp.centre[1])))
    width = sponson_width(sp)
    pure = m.fuselage_moment(width, sp.centre[0] + sp.a, x_le, chord, x_tail, dah_da, upwash)
    widths = [float(width(x_le + k * chord)) for k in (0.0, 0.5, 1.0)]
    return {"span_station_ft": abs(float(sp.centre[1])), "local_chord_ft": chord, "nose_ft": float(sp.centre[0] - sp.a),
            "tail_ft": float(sp.centre[0] + sp.a), "ahead_of_leading_edge_ft": x_le - float(sp.centre[0] - sp.a),
            "ahead_of_leading_edge_chords": (x_le - float(sp.centre[0] - sp.a)) / chord, "pure_3_7": pure,
            "widths_at_le_mid_te_ft": widths, "wing_3_10_ft3": wing_moment_3_10(*widths, chord)}


def margins(c, lay, e, x_np, cm_w):
    """Static margins and the envelope of every loading of P4 (e: prelim/p4_balance.evaluate) about the neutral point
    x_np: row 1 as P4 writes it (full and empty fuel, gear up and down, the empty-weight band), R13's verdict as P4
    judges it (gear up, nominal empty weight, both ends inside 0.05 to 0.15), P4's envelope over the loadings and
    P4b's payload-off ballast."""
    d, L, ch = c["d"], c["L"], c["choices"]
    rows = copy.deepcopy(e["loadings"])
    env = m.envelope(d, L, lay, rows, x_np, cm_w)
    row1 = {}
    for gear in ("up", "down"):
        for f in ch["balance"]["empty_weight_factors"]:
            r = m.pick(rows, gear=gear, empty_weight_factor=f, payload_on=True, tank_order=ch["balance"]["tank_orders"][0])
            row1[f"gear_{gear}/empty_weight_x{f:g}"] = {"sm_full": r[0]["static_margin"], "sm_empty": r[-1]["static_margin"]}
    base = row1["gear_up/empty_weight_x1"]
    ok = m.inside(base["sm_full"], m.SM_MIN, m.SM_MAX) == m.inside(base["sm_empty"], m.SM_MIN, m.SM_MAX) == "pass"
    return {"x_np_ft": x_np, "static_margin": {"full": base["sm_full"], "empty": base["sm_empty"]},
            "R13_verdict": "pass" if ok else "fail", "row1": row1, "payload_on": env["payload_on"], "payload_off": env["payload_off"],
            "aft_limit_ft": env["aft_limit_ft"], "row3_envelope_payload_on": env["row3_payload_on_only"],
            "ballast": p4b.ballast_for_payload_off(c, lay, {"envelope": env, "loadings": rows}, cm_w)}


def stability_case(c, lay, model, x_main_record, label, log):
    """One layout: P4's evaluation (fuselage only), then the neutral point with the two sponsons' (3.7) term and
    with (3.7) and (3.10). The sponsons ride with the main wheels, so on a layout whose wheels are not the record's
    they are moved by the same distance."""
    d, L = c["d"], c["L"]
    S, mac = d["wing"]["area"], d["wing"]["mac"]
    e = p4.evaluate(c, copy.deepcopy(lay), label, log)
    np0 = e["neutral_point"]
    cm_w = m.wing_moment(c["cm0_p2"], d["A"])
    s0 = model["sponson_left"]
    sp = Ellipsoid((s0.centre[0] + lay["x_main"] - x_main_record, s0.centre[1], s0.centre[2]), s0.a, s0.b, s0.c)
    t = sponson_terms(sp, model["wing"], lay["x_le"], np0["x_ach_ft"], np0["dah_da"], m.figure8_integral(c["src"]))
    both = {"pure_3_7_ft3": 2.0 * t["pure_3_7"]["total_ft3"], "wing_3_10_ft3": 2.0 * t["wing_3_10_ft3"]}
    extra = {"fuselage_only": 0.0, "with_sponsons_3_7": both["pure_3_7_ft3"],
             "with_sponsons_3_7_and_3_10": both["pure_3_7_ft3"] + both["wing_3_10_ft3"]}
    out = {"layout": {k: lay[k] for k in ("x_le", "x_main", "arm", "ht_area")}, "sponson_one": t, "sponsons_both": both,
           "fuselage_moment_ft3": np0["fuselage_moment"]["total_ft3"],
           "sponsons_3_7_over_fuselage": both["pure_3_7_ft3"] / np0["fuselage_moment"]["total_ft3"],
           "ground_payload_on": {k: e["envelope"]["payload_on"][k] for k in ("tipback_min_deg", "overturn_max_deg", "nose_load_min", "nose_load_max")},
           "variants": {}}
    for name, ft3 in extra.items():
        Cma = np0["Cma_fus_multhopp_per_rad"] + ft3 / (S * mac)
        x_np = m.stability(d, L, lay, c["body"], c["src"], Cma_fus=Cma)["x_np_power_off_ft"]
        out["variants"][name] = dict(margins(c, lay, e, x_np, cm_w), Cma_bodies_per_rad=Cma,
                                     neutral_point_shift_mac=(x_np - np0["independent_power_off_ft"]) / mac)
        v = out["variants"][name]
        log(f"{label}, {name}: static margin full {v['static_margin']['full']:.5f}, empty {v['static_margin']['empty']:.5f} "
            f"(R13 {v['R13_verdict']}); over the payload-on loadings {v['payload_on']['static_margin_min']:.5f} to "
            f"{v['payload_on']['static_margin_max']:.5f}, {v['payload_on']['outside_envelope']} outside the envelope; "
            f"payload-off ballast {v['ballast']['ballast_every_loading_lb']:.0f} lb")
    return out


def cmd_stability(out):
    t0 = time.time()
    own, inputs = start(out, "A-4 and A-6", {"design": R1, "ledger": str(Path(R1).parent / "ledger.yaml"),
                                             "arrangement": str(p9.ARRANGEMENT.relative_to(REPO)), "reruns": RERUNS,
                                             "p4_sources": str(m.SOURCES.relative_to(REPO)), "p4_choices": str(m.CHOICES.relative_to(REPO))})
    lines = [f"commit {inputs['commit']}, clean tree"]
    log = lines.append
    d, L, A, ext = r1()
    model = p9.loft(d, L, A, ext)
    c = p9.p4_context(d, L, A, ext, model)
    lay0 = p9.p4_base_layout(c)
    lay_p4, _ = p9.place_wing(c, lay0)
    x_main = d["layout"]["x_main"]
    cases = {"recorded_position": stability_case(c, lay0, model, x_main, "wing at r1's recorded position", log),
             "p4_route": stability_case(c, lay_p4, model, x_main, "wing re-placed by P4's rule", log)}
    rr = load(RERUNS)["p4"]
    v = cases["p4_route"]["variants"]["fuselage_only"]["static_margin"]
    same = max(abs(v[k] - rr["static_margin"][k]) for k in ("full", "empty"))
    sp, w = model["sponson_left"], model["wing"]
    res = {"inputs": inputs, "action": "A-4 and A-6 of " + REVIEW,
           "evidence_class": "P4's route (Multhopp's strip integral on the loft, partly independent of Stage 1) on r1; the "
                             "sponsons' terms are estimates by the same report's method for nacelles, not a measurement",
           "R13_band": [m.SM_MIN, m.SM_MAX], "mac_ft": d["wing"]["mac"],
           "wing_le_ft": {"r1_record_and_loft": d["layout"]["x_le"], "p4_route": lay_p4["x_le"], "p4_route_as_recorded": rr["x_le_p4_ft"]},
           "placement_note": "P4's route (prelim/p9_r1.place_wing) moves the wing until the mean of the full-fuel and empty-fuel "
                             "static margins is 0.10, so on that route the mean is 0.10 by placement. `recorded_position` holds "
                             "the wing and the main wheels where r1's record and loft have them.",
           "cases": cases,
           "same_route_check": {"largest_difference": same, "tolerance": TOL_SAME, "verdict": "pass" if same <= TOL_SAME else "fail",
                                "what": "the static margins on P4's route computed here (fuselage only) against the re-run record's"},
           "sponson_on_the_loft": {"semi_axes_ft": [sp.a, sp.b, sp.c], "centre_ft": sp.centre.tolist(), "wing_chord_plane_z_ft": w.z0,
                                   "top_of_sponson_z_ft": float(sp.centre[2] + sp.c),
                                   "widest_section_below_wing_chord_plane_ft": float(w.z0 - sp.centre[2])},
           "method": MULTHOPP,
           "limits": ["(3.7) is applied to the sponson as the report applies it to a nacelle: a slender body's width, squared, "
                      "strip by strip, in the wing's upwash. Fig. 8 is drawn for the fuselage station of a wing of aspect ratio 8; "
                      "it is used unchanged at the sponson's span station, in local chords.",
                      "(3.10) is the report's order-of-magnitude estimate for a nacelle that sits on the wing. The sponson hangs "
                      "below the wing: its widest section is below the chord plane (see sponson_on_the_loft) and only its upper "
                      "part meets the wing. The full planform width is used, so this term is read as an upper estimate.",
                      "The increase of a nacelle's moment by the fuselage's cross-flow, which the report names without a "
                      "factor, is not applied.",
                      "Power off, as P4's row 1. The sponsons' weight and the centre of gravity are P4's and are not changed."],
           "not_run": NOT_RUN}
    log(f"same route as the re-run: largest difference of the static margins {same:.3g} ({res['same_route_check']['verdict']})")
    finish(out, own, res, "stability.json", t0, lines)
    print("\n".join(lines))


# ---- A-5: the compliance matrix on r1 -------------------------------------------------------------------------------
def number_row(req, text, units, value, limit, rule, evidence, step, verdict=None, L=None):
    """A matrix row whose value and limit are numbers; the margin is P1's (positive inside the limit)."""
    margin = p1._margin(rule, value, limit, L)
    return {"requirement_id": req, "requirement": text, "units": units, "value": value, "limit": limit, "margin": margin,
            "rule": rule, "verdict": verdict or ("pass" if margin >= 0.0 else "fail"), "evidence_class": evidence, "step": step}


def matrix_r1(stage1_rows, d, L, ig, r3_r0, rr, a1, a4, ep3_kt):
    """The compliance matrix on r1: the rows of Stage 1's table (P1's stage1_matrix_rows), the rows P1 adds (R3, the
    robust halves of R5 and R7, R11) and the rows preliminary design has a second number for (R8, R9, R13, R18, the
    overturn rule). stage1_rows: the committed table on r1; ig: r1's info-gap record; r3_r0: P1's R3 row on r0;
    rr: the re-run record; a1, a4: the records of actions A-1 and A-4/A-6; ep3_kt: EP-3 of r1's requirement."""
    out = p1.stage1_matrix_rows(stage1_rows, L, STAGE1_CLASS)
    floor = {s["segment"]: s["speed_floor_fraction"] for s in d["mission"] if s["segment"].startswith("cruise")}
    hh = {k: ig["h_hat"][k]["h_hat"] for k in ("R5_guarantee", "R7")}
    out.append({"requirement_id": "R3", "requirement": "R3 rubber-engine sizing first, then a production turboprop and a fixed-engine re-size",
                "units": "hp",
                "value": ("not run on r1: r1's ledger takes the integrated climb (finding P1-1), which needs an engine table "
                          "(conceptual/uav.integrated_climb raises without one), and a rubber engine has none. "
                          f"On r0 (P1): {r3_r0['value']}. Installed on r1: {d['bhp_sl']:.0f} shp ({d['engine']['fixed']})"),
                "limit": "none: a procedure", "margin": "none: a procedure", "rule": "recorded",
                "verdict": "not run on r1; not tested: a procedure; the engine was fixed by ruling R-a",
                "evidence_class": p1.EVIDENCE_CLASS + " (P1's row on r0, read)", "step": "steps 5 and 8; P1's rubber-engine design on r0"})
    hours = ig["nominal"]["R5_hours"]
    out.append(number_row("R5", "R5 hours on station at nominal values", "h", hours, p1.R5_NOMINAL_HOURS, ">=", ROBUST_CLASS,
                          "robust sizing (ruling R-d): the sized loiter"))
    out.append(number_row("R5", f"R5 at least {L['r5_robust_hours']:g} h for every combination inside the bands: guarantee horizon", "-",
                          hh["R5_guarantee"], p1.HORIZON_GATE, ">=", ROBUST_CLASS, "info-gap study of r1 (P9 re-run)"))
    out.append(number_row("R7", "R7 field length for every combination inside the bands: horizon", "-", hh["R7"], p1.HORIZON_GATE, ">=",
                          ROBUST_CLASS, "info-gap study of r1 (P9 re-run)"))
    out.append({"requirement_id": "R11", "requirement": "R11 cruise legs at the best-range speed, no minimum speed", "units": "-",
                "value": ("best-range speed unless the R17 floor is higher; the floor sets the speed on "
                          f"{floor['cruise_out']:.0%} of the cruise-out and {floor['cruise_back']:.0%} of the cruise-back sub-steps"),
                "limit": "none: no minimum speed", "margin": "none: by construction", "rule": "by construction",
                "verdict": "not tested: by construction", "evidence_class": STAGE1_CLASS, "step": "step 1: speed choice"})
    # preliminary design's own numbers on r1, each with the verdict its record carries
    g4 = rr["p3"]["gates"]["4"]
    wheel = min((r for k, r in g4["boxes"].items() if k.startswith("main_gear_")), key=lambda r: r["clearance_in"])
    out.append(number_row("R8", "R8 retracted main gear inside its sponson with the box clearance: P3's gate 4 as recorded on r1", "in",
                          wheel["clearance_in"], g4["clearance_required_in"], ">=",
                          "P3's gate 4 on r1's loft; the value is the lower end of a bisection bracket "
                          f"{a1['main_wheel_boxes']['gate_bracket_in'][0]:.4f} to {a1['main_wheel_boxes']['gate_bracket_in'][1]:.4f} in (review N-1)",
                          "P9 re-run: P3's gates on r1", verdict=wheel["verdict"]))
    mw = a1["main_wheel_boxes"]
    out.append(number_row("R8", "R8 the same boxes by the gate's own inside test at exactly the required clearance (action A-1)", "in",
                          mw["refined_clearance_in"], a1["required_in"], ">=",
                          "geometry on r1's loft, recorded run A-1; it does not rewrite gate 4's recorded verdict, which is for the owner (GC-1)",
                          "Gate C action A-1", verdict="pass" if mw["all_inside_at_required"] else "fail"))
    on, ground = rr["p4"]["envelope"]["payload_on"], rr["p4"]["ground"]
    out.append(number_row("layout", "overturn angle over the payload-on loadings, P4's route (PD-29's rule)", "deg", on["overturn_max_deg"],
                          ground["overturn_limit_deg"], "<=", "P4's route on r1 (the wing and wheels placed by P4's rules)",
                          "P9 re-run: P4's route on r1", verdict=rr["p4"]["rows"]["overturn"]))
    r3 = rr["p5"]["row3"]
    out.append(number_row("R9", "R9 largest gust load factor under the ruled rule, take-off and zero-fuel weight (P5 row 3)", "-",
                          r3["worst_up"]["n_up"], r3["limits"]["positive"], "<=", r3["evidence_class"], "P9 re-run: P5's rows on r1"))
    out.append(number_row("R9", "R9 lowest gust load factor under the ruled rule (P5 row 3)", "-", r3["worst_down"]["n_down"],
                          r3["limits"]["negative_gust"], ">=", r3["evidence_class"], "P9 re-run: P5's rows on r1"))
    p4_class = "P4's fuselage-inclusive neutral point (Multhopp on the loft), partly independent of Stage 1"
    cases = (("p4_route", "fuselage_only", "the wing re-placed by P4's rule (the mean is 0.10 by placement)", p4_class),
             ("recorded_position", "fuselage_only", "the wing at r1's recorded position (action A-4)", p4_class),
             ("recorded_position", "with_sponsons_3_7", "the wing at r1's recorded position, with the sponsons' (3.7) term (action A-6)",
              p4_class + "; the sponsons' term is an estimate by the same report's method for nacelles"),
             ("recorded_position", "with_sponsons_3_7_and_3_10", "the wing at r1's recorded position, with the sponsons' (3.7) and (3.10) terms (action A-6)",
              p4_class + "; (3.10) is the report's order-of-magnitude term, read as an upper estimate"))
    for case, variant, words, cls in cases:
        v = a4["cases"][case]["variants"][variant]
        for end in ("full", "empty"):
            out.append(number_row("R13", f"R13 static margin, {end} fuel, independent neutral point: {words}", "MAC",
                                  v["static_margin"][end], f"{L['static_margin_min']:g}-{L['static_margin_max']:g}", "in band", cls,
                                  "Gate C actions A-4 and A-6" if case == "recorded_position" else "P9 re-run: P4's route on r1", L=L))
    out.append({"requirement_id": "R18", "requirement": "R18 V_C held by envelope protection: the requirement stated on r1 (EP-3, allowed overspeed)",
                "units": "kt EAS", "value": ep3_kt, "limit": "none: a requirement on a system not designed here (PD-11)",
                "margin": "none: a requirement, not a verification", "rule": "recorded", "verdict": "not tested: a requirement, not a verification",
                "evidence_class": "a stated requirement (P8 on r1), not a verification", "step": "P9 re-run: P8's requirement on r1"})
    return out


def fmt(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return str(x)
    return f"{x:,.0f}" if abs(x) >= 1e4 else f"{x:.5g}"


def matrix_text(res):
    c = res["counts"]
    T = ["# Compliance matrix on r1 (Gate C action A-5)", "",
         f"Record `{A5_RECORD}`, commit {res['inputs']['commit'][:7]}, clean tree: {not res['inputs']['git_dirty']}. "
         f"{len(res['rows'])} rows: " + ", ".join(f"{v} {k}" for k, v in c.items()) + ". "
         f"Blank cells: {len(res['blank_cells'])}. Requirements R1 to R19 without a row: {', '.join(res['requirements_missing']) or 'none'}.", "",
         "| Req. | Requirement | Units | r1 value | Limit | Margin | Verdict | Evidence class |", "|---|---|---|---|---|---|---|---|"]
    T += [f"| {r['requirement_id']} | {r['requirement']} | {r['units']} | {fmt(r['value'])} | {fmt(r['limit'])} | {fmt(r['margin'])} | "
          f"{r['verdict']} | {r['evidence_class']} |" for r in res["rows"]]
    return "\n".join(T) + "\n"


def cmd_compliance(out):
    t0 = time.time()
    for path in (A1_RECORD, A4_RECORD):
        if not (REPO / path).exists():
            raise SystemExit(f"A-5 reads {path}; run that action first")
    files = {"design": R1, "ledger": str(Path(R1).parent / "ledger.yaml"), "stage1_compliance": COMPLIANCE, "info_gap": INFO_GAP,
             "reruns": RERUNS, "p1": P1_RECORD, "p8_r1": P8_R1 + "/p8.json", "a1": A1_RECORD, "a4_a6": A4_RECORD}
    own, inputs = start(out, "A-5", files)
    d, L, _, _ = r1()
    r3_r0 = next(r for r in load(P1_RECORD)["compliance"]["rows"] if r["requirement_id"] == "R3")
    rows = matrix_r1(load(COMPLIANCE)["rows"], d, L, load(INFO_GAP), r3_r0, load(RERUNS), load(A1_RECORD), load(A4_RECORD),
                     load(P8_R1 + "/p8.json")["ep3"]["stated_excursion_floor_kt"])
    named = {q for r in rows for q in r["requirement_id"].split("/")}
    counts = {}
    for r in rows:
        k = r["verdict"].split(":")[0].split(";")[0]
        counts[k] = counts.get(k, 0) + 1
    res = {"inputs": inputs, "action": "A-5 of " + REVIEW,
           "evidence_class": "a table of read values: each row names its own evidence class; no row is a new computation",
           "columns": list(p1.COMPLIANCE_COLUMNS), "rows": rows, "blank_cells": p1.blank_cells(rows),
           "requirements_missing": sorted({f"R{i}" for i in range(1, 20)} - named, key=lambda s: int(s[1:])), "counts": counts,
           "failed": [r["requirement"] for r in rows if r["verdict"] == "fail"],
           "not_run": [r["requirement"] for r in rows if r["verdict"].startswith("not run")]}
    lines = [f"commit {inputs['commit']}, clean tree", f"{len(rows)} rows: " + ", ".join(f"{v} {k}" for k, v in counts.items()),
             f"blank cells: {len(res['blank_cells'])}; requirements without a row: {res['requirements_missing'] or 'none'}",
             "failed: " + ("; ".join(res["failed"]) or "none"), "not run: " + ("; ".join(res["not_run"]) or "none")]
    finish(out, own, res, "compliance_matrix.json", t0, lines)
    (out / "compliance_matrix.md").write_text(matrix_text(json.loads((out / "compliance_matrix.json").read_text())))
    print("\n".join(lines))


# ---- A-8, E-5: r1's envelope-protection requirement from its unchanged record ----------------------------------------
def requirement_r1_text():
    status = ("**Reviewed by Fable on 2026-11-30** (`" + FABLE_REVIEW + "`). Written on Opus 5.5 under owner rulings PD-22, PD-25 "
              "and PD-28. Written again on 2026-11-30 from the unchanged record (Gate C action A-8, error E-5 of `" + REVIEW + "`): "
              "the text now says r1 where the record's statements say r0, and its header names its own record. The record's key "
              "names (`r0.V_D_kt`, `ep6.points.r0`) are P8's and still say r0; on this record they hold r1's values. P0's "
              "engine-cycle ceiling in EP-8 was computed for r0. No number changed.")
    return p8_report.requirement_text(REPO / P8_R1, baseline="r1", command="python -m prelim.gatec_actions requirement", status=status)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=("clearance", "stability", "compliance", "requirement"))
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    if a.command == "requirement":
        (REPO / P8_R1 / "requirement_r1.md").write_text(requirement_r1_text())
        return
    out = (REPO / a.out).resolve()
    {"clearance": cmd_clearance, "stability": cmd_stability, "compliance": cmd_compliance}[a.command](out)


if __name__ == "__main__":
    main()
