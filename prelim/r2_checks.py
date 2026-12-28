"""NOT YET RUN: A DRAFT. Written on 2026-11-30 before the re-size after Gate C, for the checks and the documents on r2.
The re-size found no design (docs/validation/2026-11-30_task12_pd_p9_r2.md), so no command of this file has run on a
record and no test covers it. It is kept for a re-size that succeeds; expect to debug it on the first real records.

Preliminary design, the re-size after Gate C: the checks on r2 that are not P9's own commands, the summary record
and the report (owner rulings PD-31 to PD-36; spec P9's acceptance rows judged on r2).

    python -m prelim.r2_checks clearance  --out runs/task12/pd/2026-11-30/r2/clearance
    python -m prelim.r2_checks stability  --out runs/task12/pd/2026-11-30/r2/stability
    python -m prelim.r2_checks built      --out runs/task12/pd/2026-11-30/r2/built
    python -m prelim.r2_checks gatea      --out runs/task12/pd/2026-11-30/r2/gatea
    python -m prelim.r2_checks compliance --out runs/task12/pd/2026-11-30/r2/compliance_matrix
    python -m prelim.r2_checks summary    --out runs/task12/pd/2026-11-30/r2/summary
    python -m prelim.r2_checks report     --out runs/task12/pd/2026-11-30/r2/summary --report docs/validation/2026-11-30_task12_pd_p9_r2.md

P9's own commands are run on r2 with prelim/p9_study.py (`reruns`, `robustness`, `p8`, each with
`--ledger data/task12/ledger_r2.yaml`), and Gate B's checks with measurement/stage1_compliance.py, vn_check.py and
stage3_perf.py. Here: `clearance` is gate 4's inside test at exactly the required clearance (Gate C action A-1's
code) on r2's loft. `stability` is P4's neutral point on r2 without the sponsons, with their (3.7) term (the one r2 is
sized and judged with, PD-34) and with (3.7) and (3.10) (a sensitivity), by action A-6's code. `built` is r1 as built
with r2's ledger entries (no re-size), each group alone, r2 as built, and the two ends of the CD0 band on r2 as
built. `gatea` reads Gate A's items on r2. `compliance` is the matrix of action A-5 on r2. `summary` judges P9's four
acceptance rows; `report` writes the report. Each command but `report` starts from a clean committed tree.
"""
import argparse
import time
from pathlib import Path

import yaml

from conceptual import uav
from measurement import info_gap
from measurement import robust_sizing as rs
from prelim import gatec_actions as ga
from prelim import p1_package as p1
from prelim import p4_methods as m
from prelim import p9_r1 as p9
from prelim import p9_report as p9r
from prelim import p9_study as st
from prelim import p9b_gear as gb
from prelim import p9r1_report as p9r1
from prelim import r2_resize as r2

REPO = p9.REPO
REVIEW = r2.REVIEW
OUT = REPO / "runs/task12/pd/2026-11-30/r2"
P9B = REPO / "runs/task12/pd/2026-11-29/p9b"


def records_for(root):
    """Map of r2 check record paths under a run root directory."""
    root = Path(root)
    return {
        "pass0": root / "pass0/inputs.json",
        "reruns": root / "reruns/reruns.json",
        "robustness": root / "robustness/robustness.json",
        "info_gap": root / "robustness/info_gap.json",
        "built": root / "built/built.json",
        "p8": root / "p8_r2/p8.json",
        "compliance": root / "checks/compliance.json",
        "vn": root / "checks/vn.json",
        "stage3": root / "checks/perf.json",
        "gatea": root / "gatea/gateA.json",
        "clearance": root / "clearance/clearance.json",
        "stability": root / "stability/stability.json",
        "matrix": root / "compliance_matrix/compliance_matrix.json",
    }


RECORDS = records_for(OUT)
ALLOW_DIRTY = False
OWN_ROOT = None


def set_root(root, allow_dirty=False, own_root=None):
    """Point OUT and RECORDS to a new r2 run directory (non-destructive runs)."""
    global OUT, ALLOW_DIRTY, OWN_ROOT
    OUT = Path(root).resolve()
    RECORDS.clear()
    RECORDS.update(records_for(OUT))
    ALLOW_DIRTY = bool(allow_dirty)
    OWN_ROOT = Path(own_root).resolve() if own_root is not None else None


R1 = {"design": r2.R1, "cell": r2.R1.parent / "robust_candidate.json", "robustness": P9B / "robustness/robustness.json",
      "reruns": P9B / "reruns/reruns.json", "stability": REPO / ga.A4_RECORD, "clearance": REPO / ga.A1_RECORD,
      "compliance": P9B / "checks/compliance.json", "cd0": P9B / "cd0/cd0.json", "p8": P9B / "p8_r1/p8.json"}
# r2's ledger entries whose value differs from r1's, by what moved them (the bands move no nominal value)
GROUPS = {"GC-1 (PD-31): sponson length and track, measured again and sized with the tolerance added":
              ("sponson_length_factor", "main_gear_half_track_factor"),
          "GC-9 (PD-34): the sponsons' (3.7) term in the bodies' moment slope": ("fuselage_cm_alpha_factor", "sponson_pitch_term"),
          "loft wetted areas and tank volume, measured again": tuple("loft_wetted_factor_" + k for k in p9.COMPONENTS) + ("tank_volume_factor",),
          "aft-fuselage extension and its skin, measured again": ("fuselage_extension_ft", "fuselage_added_skin_ft2")}
P1_RECORD = "runs/task12/pd/2026-11-27/p1/p1.json"
STAGE1_CLASS = "Stage 1's own value on r2 (the sizing model on its own design, not an independent check)"
ROBUST_CLASS = "robustness study of the same model (r2's info-gap study, with the bands of PD-32 and PD-33 acting)"


def rel(path):
    return str(Path(path).relative_to(REPO))


def passes():
    """The sizing passes in order and the last one, which holds r2."""
    ps = sorted(OUT.glob("pass[1-9]/pass.json"))
    return ps, ps[-1]


def design():
    return REPO / p9.load(passes()[1])["sizing"]["record"]


def r2_record():
    """r2's record, its ledger values, the arrangement choices and the aft-fuselage extension."""
    path = design()
    d = p9.load(path)
    return path, d, uav.load_ledger(path.parent / "ledger.yaml")[0], yaml.safe_load(p9.ARRANGEMENT.read_text()), d["fuselage"].get("extension_ft", 0.0)


def start(out, what, files):
    own = str(OWN_ROOT.relative_to(REPO)) if OWN_ROOT is not None else str(out.relative_to(REPO))
    if ALLOW_DIRTY or OWN_ROOT is not None:
        import platform

        import numpy as np
        import scipy
        tree = p9.tree_state(own)
        if tree["git_dirty"] and not ALLOW_DIRTY:
            raise SystemExit(f"P9 {what} starts from a clean committed tree; uncommitted: " + "; ".join(tree["git_dirty_files"]))
        out.mkdir(parents=True, exist_ok=True)
        inputs = dict(tree, python=platform.python_version(), numpy=np.__version__,
                      scipy=scipy.__version__, pyyaml=yaml.__version__, review=REVIEW)
    else:
        own, inputs = p9.start(out, what)
    files = {k: rel(v) for k, v in files.items()}
    return own, dict(inputs, command=f"python -m prelim.r2_checks {what} --out {own}", review=REVIEW, seed=None,
                     seed_note="no random numbers are drawn", files=files, sha256={k: p9.sha256(REPO / v) for k, v in files.items()})


def logger(out, name):
    t0, lines = time.time(), []

    def log(msg, **_):
        lines.append(f"[{time.time() - t0:7.0f} s] {msg}")
        print(lines[-1], flush=True)
        if out.exists():
            (out / f"{name}.log").write_text("\n".join(lines) + "\n")
    return log


# ---- gate 4's inside test at exactly the required clearance (action A-1's code) -------------------------------------
def cmd_clearance(out, log):
    t0 = time.time()
    path, d, L, A, ext = r2_record()
    own, inputs = start(out, "clearance", {"design": path, "ledger": path.parent / "ledger.yaml", "arrangement": p9.ARRANGEMENT,
                                           "reruns": RECORDS["reruns"]})
    rows = ga.clearance_rows(p9.loft(d, L, A, ext), d, L, A)
    g4 = p9.load(RECORDS["reruns"])["p3"]["gates"]["4"]
    for name, r in rows.items():
        r["reruns_record_in"], r["reruns_verdict"] = g4["boxes"][name]["clearance_in"], g4["boxes"][name]["verdict"]
    same = max(abs(r["gate_value_in"] - r["reruns_record_in"]) for r in rows.values())
    main = {k: r for k, r in rows.items() if k.startswith("main_gear_")}
    need = g4["clearance_required_in"]
    res = {"inputs": inputs, "what": "P3 gate 4's inside test (geometry3d/aircraft.inside_at) at exactly the required clearance on r2's "
                                     "loft, and every box's clearance refined to tolerance_ft (the gate records a bracket's lower end)",
           "evidence_class": "geometry: on r2's loft built with the re-run's code", "required_in": need, "tolerance_ft": ga.TOL_FT, "boxes": rows,
           "same_loft_check": {"largest_difference_in": same, "tolerance": ga.TOL_SAME, "verdict": "pass" if same <= ga.TOL_SAME else "fail",
                               "what": "the gate's value computed here against the re-run record's, every box"},
           "main_gear_boxes": {"all_inside_at_required": all(r["inside_at_required"] for r in main.values()),
                               "gate_value_in": min(r["gate_value_in"] for r in main.values()),
                               "gate_verdicts": sorted({r["reruns_verdict"] for r in main.values()}),
                               "refined_clearance_in": min(r["refined_bracket_in"][0] for r in main.values()),
                               "refined_minus_required_in": min(r["refined_bracket_in"][0] for r in main.values()) - need},
           "every_box_inside_at_required": all(r["inside_at_required"] for r in rows.values())}
    mg = res["main_gear_boxes"]
    log(f"main-gear boxes: all inside at {need} in: {mg['all_inside_at_required']}; gate value {mg['gate_value_in']:.5f} in "
        f"({', '.join(mg['gate_verdicts'])}); refined clearance {mg['refined_clearance_in']:.6f} in; same loft as the re-run: {res['same_loft_check']['verdict']}")
    p9.finish(out, own, res, "clearance.json", t0)


# ---- the neutral point without the sponsons, with (3.7), and with (3.7) and (3.10) -----------------------------------
def cmd_stability(out, log):
    """Action A-6's code (prelim/gatec_actions.stability_case) on r2. That code starts from P4's fuselage-only
    neutral point and adds the sponsons' terms, so it is given r2's ledger without `sponson_pitch_term`; the layouts
    are r2's own: the wing where r2's record and loft have it, and where P4's route puts it with the (3.7) term."""
    t0 = time.time()
    path, d, L, A, ext = r2_record()
    own, inputs = start(out, "stability", {"design": path, "ledger": path.parent / "ledger.yaml", "arrangement": p9.ARRANGEMENT,
                                           "reruns": RECORDS["reruns"], "p4_sources": m.SOURCES, "p4_choices": m.CHOICES})
    model = p9.loft(d, L, A, ext)
    c = p9.p4_context(d, L, A, ext, model)                                # r2's ledger: the route with the (3.7) term
    lay_route, _ = p9.place_wing(c, p9.p4_base_layout(c))
    L0 = {k: v for k, v in L.items() if k != "sponson_pitch_term"}
    c0 = p9.p4_context(d, L0, A, ext, model)
    lay0 = p9.p4_base_layout(c0)                                         # no "sponsons" entry: fuselage only
    route = {k: v for k, v in lay_route.items() if k != "sponsons"}
    x_main = d["layout"]["x_main"]
    cases = {"recorded_position": ga.stability_case(c0, lay0, model, x_main, "wing at r2's recorded position", log),
             "p4_route": ga.stability_case(c0, route, model, x_main, "wing placed by P4's rule with the (3.7) term", log)}
    rr = p9.load(RECORDS["reruns"])["p4"]
    v = cases["p4_route"]["variants"]["with_sponsons_3_7"]
    same = max(max(abs(v["static_margin"][k] - rr["static_margin"][k]) for k in ("full", "empty")),
               abs(v["ballast"]["ballast_every_loading_lb"] - rr["ballast"]["ballast_every_loading_lb"]))
    sp, w = model["sponson_left"], model["wing"]
    res = {"inputs": inputs, "what": "PD-34: r2's neutral point by P4's route. `with_sponsons_3_7` on `p4_route` is the case r2 is sized and "
                                     "judged with (the re-run record's); `fuselage_only` and `with_sponsons_3_7_and_3_10` are sensitivities",
           "evidence_class": "P4's route (Multhopp's strip integral on the loft, partly independent of Stage 1) on r2; the "
                             "sponsons' terms are estimates by the same report's method for nacelles, not a measurement",
           "R13_band": [m.SM_MIN, m.SM_MAX], "mac_ft": d["wing"]["mac"],
           "wing_le_ft": {"r2_record_and_loft": d["layout"]["x_le"], "p4_route": lay_route["x_le"], "p4_route_as_recorded": rr["x_le_p4_ft"]},
           "cases": cases,
           "same_route_check": {"largest_difference": same, "tolerance": ga.TOL_SAME, "verdict": "pass" if same <= ga.TOL_SAME else "fail",
                                "what": "static margins and ballast with the (3.7) term on P4's route, computed here by action A-6's code, "
                                        "against the re-run record's (computed by prelim/p4_methods.stability with the ledger entry)"},
           "sponson_on_the_loft": {"semi_axes_ft": [sp.a, sp.b, sp.c], "centre_ft": sp.centre.tolist(), "wing_chord_plane_z_ft": w.z0,
                                   "widest_section_below_wing_chord_plane_ft": float(w.z0 - sp.centre[2])},
           "method": ga.MULTHOPP, "not_run": ga.NOT_RUN}
    log(f"same as the re-run on P4's route: largest difference {same:.3g} ({res['same_route_check']['verdict']})")
    p9.finish(out, own, res, "stability.json", t0)


# ---- r1 as built with r2's entries, r2 as built, the CD0 band's ends --------------------------------------------------
def changed_entries(ledger_path=None):
    """{entry: r2's value} of every ledger entry whose value differs from r1's (excluding sizing outputs)."""
    L1 = uav.load_ledger(gb.LEDGER_R1B)[0]
    L2 = uav.load_ledger(ledger_path or r2.LEDGER_R2)[0]
    ignore = {"loiter_h", "vc_placard_kt_eas", "vc_placard_rule"}
    return {
        k: v for k, v in L2.items()
        if k not in ignore and L1.get(k) != v and not (k == "cd0_factor" and v == 1.0)
    }


def worst_point_theta(design_path, moved):
    """Every banded entry of the design's ledger at its nominal value, with the moved ones of a worst point."""
    _, entries = uav.load_ledger(Path(design_path).parent / "ledger.yaml")
    return dict(info_gap.nominal_theta(info_gap.uncertain_variables(entries)), **moved)


def cmd_built(out, log):
    t0 = time.time()
    path = design()
    ledger_r2 = path.parent / "ledger.yaml"
    own, inputs = start(out, "built", {"design": path, "r1": R1["design"], "ledger_r2": ledger_r2, "ledger_r1": gb.LEDGER_R1B,
                                       "robustness": RECORDS["robustness"]})
    rs.use_engine_as_is(True)
    entries = changed_entries(ledger_r2)
    grouped = {k for keys in GROUPS.values() for k in keys}
    if set(entries) - grouped:
        raise SystemExit(f"r2 ledger entries that differ from r1's and have no group: {sorted(set(entries) - grouped)}")
    res = {"inputs": inputs, "r2_entries": entries, "note": "the bands of PD-32 and PD-33 move no nominal value: on a built aircraft they "
                                                             "change nothing, and act through the re-size and the robustness study"}
    b1 = info_gap.Built(R1["design"])
    res["r1_built"] = st.built_values(b1, {})
    res["r1_built_with_r2_entries"] = st.built_values(b1, entries)
    res["one_at_a_time"] = {}
    for name, keys in GROUPS.items():
        res["one_at_a_time"][name] = st.built_values(b1, {k: entries[k] for k in keys if k in entries})
        v = res["one_at_a_time"][name]
        log(f"{name}: W0 {v['W0_lb'] - res['r1_built']['W0_lb']:+.2f} lb, hours {v['hours_on_station'] - res['r1_built']['hours_on_station']:+.3f} h")
    b2 = info_gap.Built(path)
    res["r2_built"] = st.built_values(b2, {})
    band = uav.load_ledger(path.parent / "ledger.yaml")[1]["cd0_factor"]["band"]
    worst = p9.load(RECORDS["robustness"])["modes"]["endurance"]["worst_at_h1"]
    th = worst_point_theta(path, worst["moved"])
    res["cd0_band"] = {
        "what": "PD-36 (e): CD0 +-10 % is now a band inside the horizon, so the two held info-gap studies of PD-26 item 9 are not "
                "repeated. Here: r2 as built with the factor held at each band end and every other entry nominal; and r2's worst "
                "endurance point at h = 1 (the mode scan's) as found and with the factor alone put back to 1",
        "band": band,
        "nominal_ends": {"low": dict(st.built_values(b2, {"cd0_factor": band[0]}), cd0_factor=band[0]),
                         "high": dict(st.built_values(b2, {"cd0_factor": band[1]}), cd0_factor=band[1])},
        "worst_endurance_point_h1": {"cd0_factor_at_the_point": th["cd0_factor"], "record_hours": worst["hours"],
                                     "hours_as_found": b2.hours_detail(th)[0],
                                     "hours_with_cd0_factor_1": b2.hours_detail(dict(th, cd0_factor=1.0))[0]}}
    res["faired_peak"] = {"section_cl_max": p9.FAIRED_SECTION_CL_MAX,
                          "built": st.built_values(b2, {"airfoil_cl_max": p9.FAIRED_SECTION_CL_MAX})}
    w = res["cd0_band"]["worst_endurance_point_h1"]
    log(f"r2 as built: W0 {res['r2_built']['W0_lb']:.1f} lb, hours {res['r2_built']['hours_on_station']:.3f}; CD0 band ends: hours "
        f"{res['cd0_band']['nominal_ends']['low']['hours_on_station']:.3f} and {res['cd0_band']['nominal_ends']['high']['hours_on_station']:.3f}; "
        f"worst endurance point at h = 1: {w['hours_as_found']:.3f} h, with cd0_factor 1: {w['hours_with_cd0_factor_1']:.3f} h")
    p9.finish(out, own, res, "built.json", t0)


# ---- Gate A's values on r2 ---------------------------------------------------------------------------------------------
def cmd_gatea(out, log):
    t0 = time.time()
    path = design()
    own, inputs = start(out, "gatea", {"design": path, "info_gap": RECORDS["info_gap"], "compliance": RECORDS["compliance"]})
    old = dict(p9r1.RECORDS)
    p9r1.RECORDS.update(robustness=RECORDS["robustness"], compliance=RECORDS["compliance"])
    try:
        ga_ = p9r1.gate_a(path)
    finally:
        p9r1.RECORDS.clear()
        p9r1.RECORDS.update(old)
    for item in ga_["items"]:                                   # the code's words name r1; this record is r2's
        item["status"] = "values on r2; verdict for the reviewer"
        item["note"] = item["note"].replace("On r1 ", "On r2 ").replace("apply to r1", "apply to r2").replace("again on r1", "again on r2") if item["note"] else item["note"]
    p9.finish(out, own, dict(inputs=inputs, **ga_), "gateA.json", t0)
    log("gate A values on r2 written; read errors: " + (", ".join(x["id"] for x in ga_["items"] if x["read_error"]) or "none"))


# ---- the compliance matrix on r2 (action A-5's layout) ----------------------------------------------------------------
def matrix_r2(stage1_rows, d, L, ig, r3_r0, rr, cl, stab, ep3_kt):
    """As prelim/gatec_actions.matrix_r1, on r2: Stage 1's table (P1's stage1_matrix_rows), the rows P1 adds (R3, the
    robust halves of R5 and R7, R11) and the rows preliminary design has a second number for. Gate 4 and the
    overturn row are judged as their records have them; no row is accepted by a tolerance (PD-31)."""
    row = ga.number_row
    out = p1.stage1_matrix_rows(stage1_rows, L, STAGE1_CLASS)
    floor = {s["segment"]: s["speed_floor_fraction"] for s in d["mission"] if s["segment"].startswith("cruise")}
    hh = {k: ig["h_hat"][k]["h_hat"] for k in ("R5_guarantee", "R7")}
    out.append({"requirement_id": "R3", "requirement": "R3 rubber-engine sizing first, then a production turboprop and a fixed-engine re-size",
                "units": "hp",
                "value": ("not run on r2: r2's ledger takes the integrated climb (finding P1-1), which needs an engine table "
                          "(conceptual/uav.integrated_climb raises without one), and a rubber engine has none. "
                          f"On r0 (P1): {r3_r0['value']}. Installed on r2: {d['bhp_sl']:.0f} shp ({d['engine']['fixed']})"),
                "limit": "none: a procedure", "margin": "none: a procedure", "rule": "recorded",
                "verdict": "not run on r2; not tested: a procedure; the engine was fixed by ruling R-a",
                "evidence_class": p1.EVIDENCE_CLASS + " (P1's row on r0, read)", "step": "steps 5 and 8; P1's rubber-engine design on r0"})
    out.append(row("R5", "R5 hours on station at nominal values", "h", ig["nominal"]["R5_hours"], p1.R5_NOMINAL_HOURS, ">=", ROBUST_CLASS,
                   "robust sizing (ruling R-d): the sized loiter"))
    out.append(row("R5", f"R5 at least {L['r5_robust_hours']:g} h for every combination inside the bands: guarantee horizon", "-",
                   hh["R5_guarantee"], p1.HORIZON_GATE, ">=", ROBUST_CLASS, "info-gap study of r2"))
    out.append(row("R7", "R7 field length for every combination inside the bands: horizon", "-", hh["R7"], p1.HORIZON_GATE, ">=",
                   ROBUST_CLASS, "info-gap study of r2"))
    out.append({"requirement_id": "R11", "requirement": "R11 cruise legs at the best-range speed, no minimum speed", "units": "-",
                "value": ("best-range speed unless the R17 floor is higher; the floor sets the speed on "
                          f"{floor['cruise_out']:.0%} of the cruise-out and {floor['cruise_back']:.0%} of the cruise-back sub-steps"),
                "limit": "none: no minimum speed", "margin": "none: by construction", "rule": "by construction",
                "verdict": "not tested: by construction", "evidence_class": STAGE1_CLASS, "step": "step 1: speed choice"})
    g4 = rr["p3"]["gates"]["4"]
    _name, box = min(((k, r) for k, r in g4["boxes"].items() if k.startswith("main_gear_")), key=lambda kr: kr[1]["clearance_in"])
    out.append(row("R8", "R8 retracted main gear inside its sponson with the box clearance: P3's gate 4 on r2 (the box with the least clearance)",
                   "in", box["clearance_in"], g4["clearance_required_in"], ">=",
                   "P3's gate 4 on r2's loft; the value is the lower end of a bisection bracket (Gate C review N-1)",
                   "P3's gates on r2", verdict=box["verdict"]))
    mg = cl["main_gear_boxes"]
    out.append(row("R8", "R8 the same boxes by the gate's own inside test at exactly the required clearance, refined", "in",
                   mg["refined_clearance_in"], cl["required_in"], ">=", "geometry on r2's loft (action A-1's code)",
                   "r2 checks: clearance", verdict="pass" if mg["all_inside_at_required"] else "fail"))
    on, ground = rr["p4"]["envelope"]["payload_on"], rr["p4"]["ground"]
    p4_words = "P4's route on r2 (the wing and wheels placed by P4's rules, the neutral point with the sponsons' (3.7) term)"
    out.append(row("layout", "overturn angle over the payload-on loadings, P4's route (PD-29's rule, sized with PD-31's tolerance added)", "deg",
                   on["overturn_max_deg"], ground["overturn_limit_deg"], "<=", p4_words, "P4's route on r2", verdict=rr["p4"]["rows"]["overturn"]))
    tip = rr["p4"]["envelope"]["payload_on_by_empty_weight_factor"]["1"]["tipback_min_deg"]
    out.append(row("layout", "tipback angle, least over the payload-on loadings at nominal empty weight, P4's route", "deg",
                   tip, L["tipback_angle_deg"], ">=", p4_words + "; the main wheels are placed by this rule", "P4's route on r2",
                   verdict="pass" if tip >= L["tipback_angle_deg"] - 1e-6 else "fail"))
    r3 = rr["p5"]["row3"]
    out.append(row("R9", "R9 largest gust load factor under the ruled rule, take-off and zero-fuel weight (P5 row 3)", "-",
                   r3["worst_up"]["n_up"], r3["limits"]["positive"], "<=", r3["evidence_class"], "P5's rows on r2"))
    out.append(row("R9", "R9 lowest gust load factor under the ruled rule (P5 row 3)", "-", r3["worst_down"]["n_down"],
                   r3["limits"]["negative_gust"], ">=", r3["evidence_class"], "P5's rows on r2"))
    p4_class = "P4's fuselage-inclusive neutral point (Multhopp on the loft), partly independent of Stage 1"
    est = "; the sponsons' term is an estimate by the same report's method for nacelles"
    cases = (("p4_route", "with_sponsons_3_7", "the wing placed by P4's rule, with the sponsons' (3.7) term (PD-34; the mean is 0.10 by placement)", p4_class + est),
             ("recorded_position", "with_sponsons_3_7", "the wing at r2's recorded position, with the sponsons' (3.7) term", p4_class + est),
             ("p4_route", "with_sponsons_3_7_and_3_10", "the wing placed by P4's rule, with (3.7) and (3.10): a sensitivity, an upper estimate",
              p4_class + "; (3.10) is the report's order-of-magnitude term, read as an upper estimate"),
             ("p4_route", "fuselage_only", "the wing placed by P4's rule with the (3.7) term, the neutral point without the sponsons: a sensitivity", p4_class))
    for case, variant, words, cls in cases:
        v = stab["cases"][case]["variants"][variant]
        for end in ("full", "empty"):
            out.append(row("R13", f"R13 static margin, {end} fuel, independent neutral point: {words}", "MAC", v["static_margin"][end],
                           f"{L['static_margin_min']:g}-{L['static_margin_max']:g}", "in band", cls, "r2 checks: stability", L=L))
    out.append({"requirement_id": "R18", "requirement": "R18 V_C held by envelope protection: the requirement stated on r2 (EP-3, allowed overspeed)",
                "units": "kt EAS", "value": ep3_kt, "limit": "none: a requirement on a system not designed here (PD-11)",
                "margin": "none: a requirement, not a verification", "rule": "recorded", "verdict": "not tested: a requirement, not a verification",
                "evidence_class": "a stated requirement (P8 on r2), not a verification", "step": "P8's requirement on r2"})
    return out


def cmd_compliance(out, log):
    t0 = time.time()
    path, d, L, _, _ = r2_record()
    files = {"design": path, "ledger": path.parent / "ledger.yaml", "stage1_compliance": RECORDS["compliance"], "info_gap": RECORDS["info_gap"],
             "reruns": RECORDS["reruns"], "p1": REPO / P1_RECORD, "p8_r2": RECORDS["p8"], "clearance": RECORDS["clearance"],
             "stability": RECORDS["stability"]}
    own, inputs = start(out, "compliance", files)
    r3_r0 = next(r for r in p9.load(REPO / P1_RECORD)["compliance"]["rows"] if r["requirement_id"] == "R3")
    rows = matrix_r2(p9.load(RECORDS["compliance"])["rows"], d, L, p9.load(RECORDS["info_gap"]), r3_r0, p9.load(RECORDS["reruns"]),
                     p9.load(RECORDS["clearance"]), p9.load(RECORDS["stability"]), p9.load(RECORDS["p8"])["ep3"]["stated_excursion_floor_kt"])
    named = {q for r in rows for q in r["requirement_id"].split("/")}
    counts = {}
    for r in rows:
        k = r["verdict"].split(":")[0].split(";")[0]
        counts[k] = counts.get(k, 0) + 1
    res = {"inputs": inputs, "evidence_class": "a table of read values: each row names its own evidence class; no row is a new computation",
           "columns": list(p1.COMPLIANCE_COLUMNS), "rows": rows, "blank_cells": p1.blank_cells(rows),
           "requirements_missing": sorted({f"R{i}" for i in range(1, 20)} - named, key=lambda s: int(s[1:])), "counts": counts,
           "failed": [r["requirement"] for r in rows if r["verdict"] == "fail"],
           "not_run": [r["requirement"] for r in rows if r["verdict"].startswith("not run")]}
    log(f"{len(rows)} rows: " + ", ".join(f"{v} {k}" for k, v in counts.items()))
    log("failed: " + ("; ".join(res["failed"]) or "none") + ". not run: " + ("; ".join(res["not_run"]) or "none"))
    p9.finish(out, own, res, "compliance_matrix.json", t0)
    text = ga.matrix_text(p9.load(out / "compliance_matrix.json")).replace("# Compliance matrix on r1 (Gate C action A-5)", "# Compliance matrix on r2")
    (out / "compliance_matrix.md").write_text(text.replace(f"`{ga.A5_RECORD}`", f"`{rel(out / 'compliance_matrix.json')}`").replace("| r1 value |", "| r2 value |"))


# ---- acceptance and the summary -----------------------------------------------------------------------------------------
FIELDS_R2 = (("L_sized_h", "sized loiter", "h"),)


def table(built):
    """r2 minus r1 field by field (P9's table, prelim/p9_report.table): r1 as built, r1 as built with r2's ledger
    entries (no re-size), r2 as built. The cause of a change at r1's sizes is every group of entries that alone moves
    the field; the rest is the re-size, which the bands of PD-32 and PD-33 and the target h_T drive."""
    rows = p9r.table({"r0_built": built["r1_built"], "r0_built_with_findings": built["r1_built_with_r2_entries"],
                      "lightest_8h": {"nominal": built["r2_built"]}}, built["one_at_a_time"])
    return [{"field": r["field"], "label": r["label"], "unit": r["unit"], "r1": r["r0"], "r1_with_r2_entries": r["r0_with_findings"],
             "entries_change": r["findings_change"], "r2": r["lightest_8h"], "resize_change": r["resize_change"],
             "r2_minus_r1": r["lightest_8h"] - r["r0"], "caused_by": r["caused_by"]} for r in rows]


def acceptance(rob, comp, tbl):
    rows = p9r1.acceptance(rob, comp, tbl)
    for a in rows:
        a["what"] = a["what"].replace("on r1 ", "on r2 ").replace("r1 minus r0 field by field with the finding that",
                                                               "r2 minus r1 field by field with the ruling or measurement that")
    return rows


def cmd_summary(out, log):
    t0 = time.time()
    ps, _last = passes()
    files = dict(RECORDS, design=design())
    own, inputs = start(out, "summary", files)
    R = {k: p9.load(v) for k, v in RECORDS.items()}
    tbl = table(R["built"])
    res = {"inputs": dict(inputs, records=dict({k: rel(v) for k, v in RECORDS.items()}, passes=[rel(p) for p in ps],
                                               r1={k: rel(v) for k, v in R1.items()})),
           "table": tbl, "acceptance": acceptance(R["robustness"], R["compliance"], tbl)}
    res["stopped"] = any(a["row"] in (1, 2) and a["verdict"] == "fail" for a in res["acceptance"])
    p9.finish(out, own, res, "summary.json", t0)
    log("acceptance: " + "; ".join(f"{a['row']} {a['verdict']}" for a in res["acceptance"]))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=("clearance", "stability", "built", "gatea", "compliance", "summary", "report"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--report")
    ap.add_argument("--root", help="r2 run root directory (default runs/task12/pd/2026-11-30/r2)")
    ap.add_argument("--allow-dirty", action="store_true", help="allow running from an uncommitted working tree")
    a = ap.parse_args(argv)
    if a.root or a.allow_dirty:
        set_root(REPO / a.root if a.root else OUT, allow_dirty=a.allow_dirty)
    out = (REPO / a.out).resolve()
    if a.command == "report":
        from prelim import r2_report
        (REPO / a.report).write_text(r2_report.p9_text(out / "summary.json"))
        return
    log = logger(out, a.command)
    {"clearance": cmd_clearance, "stability": cmd_stability, "built": cmd_built, "gatea": cmd_gatea, "compliance": cmd_compliance,
     "summary": cmd_summary}[a.command](out, log)


if __name__ == "__main__":
    main()
