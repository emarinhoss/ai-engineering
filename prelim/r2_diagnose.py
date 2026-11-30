"""Preliminary design, the re-size after Gate C: r2 has no design. What fails, by how much, and which ruling's band
does it (spec P9 "if 1 or 2 fails"; decision PD-36 item g: stop and report, loosen nothing).

    python -m prelim.r2_diagnose diagnose --out runs/task12/pd/2026-11-30/r2/diagnose
    python -m prelim.r2_diagnose summary  --out runs/task12/pd/2026-11-30/r2/summary
    python -m prelim.r2_diagnose report   --out runs/task12/pd/2026-11-30/r2/summary --report docs/validation/2026-11-30_task12_pd_p9_r2.md

`diagnose` reads the sizing pass that found no design (runs/task12/pd/2026-11-30/r2/pass1/pass.json) and computes,
on two built aircraft, what the pass's own worst points do: the last design the pass found (its first iteration,
sized against the start corner sets only) and the lightest design of the cell (Stage 1 at the bisection's lower end,
8 h, with r2's ledger). For each: the hours on station at the worst endurance point and the transit power ratio at
the worst cliff point, as found and with each entry that the rulings banded put back, alone, to what r1's study
could reach; and the largest h along each worst point's directions at which the requirement still holds. Nothing
is sized again and no ruling is changed: these are evaluations of built aircraft, labelled as a diagnosis.
`summary` judges P9's four acceptance rows as the records allow; `report` writes the report.
"""
import argparse
import time
from pathlib import Path

from conceptual import stage1
from conceptual import uav
from measurement import info_gap
from measurement import robust_sizing as rs
from prelim import p9_r1 as p9
from prelim import p9b_gear as gb
from prelim import r2_resize as r2

REPO = p9.REPO
OUT = REPO / "runs/task12/pd/2026-11-30/r2"
PASS0, PASS1 = OUT / "pass0/inputs.json", OUT / "pass1/pass.json"
R1_ROB = REPO / "runs/task12/pd/2026-11-29/p9b/robustness/robustness.json"
R1_PASS = REPO / "runs/task12/pd/2026-11-29/p9b/pass3/pass.json"
R1_CD0 = REPO / "runs/task12/pd/2026-11-29/p9b/cd0/cd0.json"
RULED = ("cd0_factor", "shaft_lb_per_ft", "airfoil_cl_max")     # the banded entries of PD-32 and PD-33 that can harm
H_TOL = 1e-3


def rel(path):
    return str(Path(path).relative_to(REPO))


def r1_reach(h):
    """What r1's study could reach at horizon h for each entry the rulings banded: its nominal where r1's ledger has
    no band (cd0_factor, the shaft), and the end of r1's band at h for the section maximum lift (DMDU (10.7))."""
    L1, E1 = uav.load_ledger(gb.LEDGER_R1B)
    lo = float(E1["airfoil_cl_max"]["band"][0])
    return {"cd0_factor": 1.0, "shaft_lb_per_ft": L1["shaft_lb_per_ft"], "airfoil_cl_max": L1["airfoil_cl_max"] - h * (L1["airfoil_cl_max"] - lo)}


def theta_at(built, moved):
    """Every banded entry of the built aircraft's ledger at its nominal value, with a worst point's moved ones."""
    _, entries = uav.load_ledger(built.ledger_path)
    return dict(info_gap.nominal_theta(info_gap.uncertain_variables(entries)), **moved)


def scaled(built, moved, h):
    """The member of U(h) along a worst point's directions (each moved entry at its harmful end of U(h))."""
    _, entries = uav.load_ledger(built.ledger_path)
    variables = info_gap.uncertain_variables(entries)
    nom = info_gap.nominal_theta(variables)
    dirs = {v["name"]: (0 if moved.get(v["name"], nom[v["name"]]) == nom[v["name"]] else 1 if moved[v["name"]] > nom[v["name"]] else -1)
            for v in variables}
    return info_gap.corner_theta(variables, h, dirs)


def largest_h(ok, h_hi=1.5):
    """Largest h (to H_TOL) at which ok(h) holds, by bisection from 0; h_hi if it holds there, 0 if not even at 0."""
    if ok(h_hi):
        return h_hi
    if not ok(0.0):
        return 0.0
    lo, hi = 0.0, h_hi
    while hi - lo > H_TOL:
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if ok(mid) else (lo, mid)
    return lo


def on_design(built, worst, need, h_T):
    """One built aircraft against the pass's two worst points (found at h_T on the pass's first design)."""
    E, C = worst["endurance"]["moved"], worst["cliff"]["moved"]
    hours = lambda th: built.hours_detail(th)[0]
    ratio = lambda th: info_gap.transit_power_ratio(built, th)
    back = r1_reach(h_T)
    thE, thC = theta_at(built, E), theta_at(built, C)
    rC, whyC = ratio(thC)
    out = {"nominal": {"hours": hours(theta_at(built, {})), "transit_ratio": ratio(theta_at(built, {}))[0]},
           "endurance_point": {"hours": hours(thE), "need_h": need, "put_back_alone": {}},
           "cliff_point": {"transit_ratio": rC, "reason": whyC, "flyable": whyC is None, "put_back_alone": {}}}
    for k in RULED:
        out["endurance_point"]["put_back_alone"][k] = {"value_at_the_point": thE[k], "put_back_to": back[k], "hours": hours(dict(thE, **{k: back[k]}))}
        r, why = ratio(dict(thC, **{k: back[k]}))
        out["cliff_point"]["put_back_alone"][k] = {"value_at_the_point": thC[k], "put_back_to": back[k], "transit_ratio": r, "reason": why}
    out["endurance_point"]["all_three_put_back"] = {"hours": hours(dict(thE, **back))}
    r, why = ratio(dict(thC, **back))
    out["cliff_point"]["all_three_put_back"] = {"transit_ratio": r, "reason": why}
    out["largest_h_along_the_endurance_point"] = largest_h(lambda h: hours(scaled(built, E, h)) >= need)
    out["largest_h_along_the_cliff_point"] = largest_h(lambda h: ratio(scaled(built, C, h))[1] is None)
    return out


def cmd_diagnose(out, log):
    t0 = time.time()
    own, inputs = p9.start(out, "diagnose")
    rs.use_engine_as_is(True)
    pas = p9.load(PASS1)
    it1 = pas["sizing"]["iterations"][0]
    worst, need, h_T = it1["worst_at_target"], pas["sizing"]["need_h"], pas["sizing"]["h_T"]
    files = {"pass1": PASS1, "ledger_r2": r2.LEDGER_R2, "ledger_r1": gb.LEDGER_R1B, "iteration1_design": PASS1.parent / "iteration1/design_pusher.json"}
    res = {"inputs": dict(inputs, command="python -m prelim.r2_diagnose diagnose", review=r2.REVIEW, seed=None, seed_note="no random numbers are drawn",
                          files={k: rel(v) for k, v in files.items()}, sha256={k: p9.sha256(v) for k, v in files.items()}),
           "label": "a diagnosis of why the re-size found no design: evaluations of built aircraft at the pass's own worst points. "
                    "Nothing is sized again and no ruling is changed.",
           "need_h": need, "h_T": h_T, "worst_points": {k: {"moved": worst[k]["moved"]} for k in ("endurance", "cliff")},
           "put_back_to": r1_reach(h_T), "designs": {}}
    b1 = info_gap.Built(files["iteration1_design"])
    res["designs"]["iteration1"] = dict(on_design(b1, worst, need, h_T), what="the pass's first design: sized against the start corner sets only",
                                        L_sized_h=it1["winner"]["L_sized_h"], W0_lb=b1.d["W0_lb"], fuel_lb=b1.d["fuel_lb"], record=rel(files["iteration1_design"]))
    v = res["designs"]["iteration1"]
    log(f"iteration 1's design: endurance point {v['endurance_point']['hours']:.3f} h, cliff point ratio {v['cliff_point']['transit_ratio']:.4f}; "
        f"largest h along them {v['largest_h_along_the_endurance_point']:.3f} and {v['largest_h_along_the_cliff_point']:.3f}")
    with p9.ledger_in_use(r2.LEDGER_R2):
        a, _, rec = rs.sized_aircraft_guess(p9.POWER, p9.W_S, p9.ASPECT, rs.L_LO, rs.first_guess(p9.POWER, rs.L_LO), rs.VC_RULE)
        row = dict(rs.candidate_row(p9.POWER, p9.W_S, p9.ASPECT), L_sized_h=rs.L_LO, W0_lb=rec["W0_lb"], fuel_lb=rec["fuel_lb"])
        path = rs.write_record_rec(row, out / "lightest_8h", rec)
        dd = a["design"]
        comp = stage1.compliance(dd, dd["ledger_used"], a["layout"], a["performance"], *a["fuel_volume"], rs._raw())
    b8 = info_gap.Built(path)
    res["designs"]["lightest_8h"] = dict(on_design(b8, worst, need, h_T), what="the lightest design of the cell: Stage 1 at the bisection's lower end with r2's ledger",
                                         L_sized_h=rs.L_LO, W0_lb=rec["W0_lb"], fuel_lb=rec["fuel_lb"], record=rel(path),
                                         stage1_rows_failed=[r["requirement"] for r in comp if r["met"] is False])
    v = res["designs"]["lightest_8h"]
    log(f"lightest design (8 h, W0 {rec['W0_lb']:.1f} lb): endurance point {v['endurance_point']['hours']:.3f} h, cliff point ratio {v['cliff_point']['transit_ratio']:.4f}; "
        f"largest h along them {v['largest_h_along_the_endurance_point']:.3f} and {v['largest_h_along_the_cliff_point']:.3f}")
    p9.finish(out, own, res, "diagnose.json", t0)
    log(f"done ({time.time() - t0:.0f} s)")


# ---- acceptance, as far as the records allow -------------------------------------------------------------------------
def acceptance(pas, diag):
    last = pas["sizing"]["iterations"][-1]
    cand = last["candidates"][0]
    d1, d8 = diag["designs"]["iteration1"], diag["designs"]["lightest_8h"]
    return [{"row": 1, "what": "R5 guarantee horizon and R7 horizon each at least 1 on r2 (spec 7.4)", "verdict": "fail", "threshold": 1.0,
             "value": {"r2": "no design: " + cand["status"],
                       "largest_h_along_the_worst_endurance_point": {"iteration1": d1["largest_h_along_the_endurance_point"], "lightest_8h": d8["largest_h_along_the_endurance_point"]},
                       "largest_h_along_the_worst_cliff_point": {"iteration1": d1["largest_h_along_the_cliff_point"], "lightest_8h": d8["largest_h_along_the_cliff_point"]},
                       "note": "the h along one worst point's directions is an upper bound of a horizon, not a horizon: no info-gap study was run, because there is no r2"}},
            {"row": 2, "what": "no compliance row fails", "verdict": "not judged (no r2)", "value": {"lightest_8h_stage1_rows_failed": d8["stage1_rows_failed"]}},
            {"row": 3, "what": "r2 minus r1 field by field with the ruling or measurement that caused each change", "verdict": "not tabulated (no r2)", "value": None},
            {"row": 4, "what": "step doubling changes W0 by less than 0.5 %", "verdict": "not run (no r2)", "value": None, "threshold": p9.TOL_STEP_W0}]


def cmd_summary(out, log):
    t0 = time.time()
    own, inputs = p9.start(out, "summary")
    records = {"pass0": PASS0, "pass1": PASS1, "diagnose": OUT / "diagnose/diagnose.json"}
    pas, diag = p9.load(PASS1), p9.load(records["diagnose"])
    if pas["sizing"]["design"] is not None:
        raise SystemExit("pass 1 has a design: this summary is for the re-size that found none")
    res = {"inputs": dict(inputs, command="python -m prelim.r2_diagnose summary", review=r2.REVIEW, seed=None, seed_note="no random numbers are drawn",
                          records={k: rel(v) for k, v in records.items()}, sha256={k: p9.sha256(v) for k, v in records.items()}),
           "r2": None, "acceptance": acceptance(pas, diag), "stopped": True,
           "stopped_why": "acceptance 1 fails: the re-size finds no design of the cell W/S 13, A 8 at 450 shp that meets the target h_T with the rulings' bands "
                          "(decision PD-36 item g: stop and report; nothing is loosened)",
           "not_run_because_there_is_no_r2": ["P3's gates", "P4's route (R13, overturn, tipback, ballast)", "P5 rows 1 to 3", "P7 rows 1 to 4", "P8 rows 1 to 8",
                                             "the compliance matrix", "the full info-gap study", "step doubling", "the CD0 band's sensitivity on r2",
                                             "gate 4's inside test and the (3.10) sensitivity on r2", "further sizing passes"]}
    p9.finish(out, own, res, "summary.json", t0)
    log("acceptance: " + "; ".join(f"{a['row']} {a['verdict']}" for a in res["acceptance"]))


# ---- the report -----------------------------------------------------------------------------------------------------------
def f(x, fmt=".4g"):
    if x is None:
        return "-"
    if isinstance(x, str):
        return x
    return format(x, fmt)


def tick(path):
    return f"`{path if isinstance(path, str) else rel(path)}`"


def report_text(summary_path):
    s = p9.load(summary_path)
    rec = s["inputs"]["records"]
    p0, pas, dg = (p9.load(REPO / rec[k]) for k in ("pass0", "pass1", "diagnose"))
    sz = pas["sizing"]
    it1, it2 = sz["iterations"][0], sz["iterations"][-1]
    d1 = p9.load(r2.R1)
    c1 = p9.load(r2.R1.parent / "robust_candidate.json")
    rob1, cd01 = p9.load(R1_ROB), p9.load(R1_CD0)
    r1p = p9.load(R1_PASS)
    L2, E2 = uav.load_ledger(REPO / pas["inputs"]["ledger"])
    L1, E1 = uav.load_ledger(gb.LEDGER_R1B)
    W = []
    w = W.append
    w("# Task 12 preliminary design, P9 on r2: the re-size after Gate C finds no design")
    w("")
    w(f"**{r2.REVIEW}.** Generated by `python -m prelim.r2_diagnose report` from {tick(rel(summary_path))} and the records it names. Every number below is read from them. "
      "r1's records and reports are not changed.")
    w("")
    w(f"The owner's outcome at Gate C on r1 was \"pass with actions\" (2026-11-30); the action is one re-size, to r2, with the rulings in the ledger "
      f"(PD-31 to PD-36, `docs/specs/00_decisions.md` section 9). The re-size was run by the route of the P9 re-run (`prelim/r2_resize.py` calls `prelim/p9_r1.size_cell`: "
      f"W/S {p9.W_S:g}, A {p9.ASPECT:g}, {p9.POWER:g} shp, per-design V_C, h_T {sz['h_T']:g}, seed {pas['inputs']['seed']}, {pas['inputs']['n_samples']} samples) with the ledger "
      f"{tick(pas['inputs']['ledger'])} (sha256 `{pas['inputs']['ledger_sha256'][:12]}`), which carries the rulings ({tick(pas['inputs']['rulings'])}).")
    w("")
    w("## In short")
    w("")
    cand = it2["candidates"][0]
    w(f"- **There is no r2.** With the rulings' bands acting at the target h_T {sz['h_T']:g}, the cell W/S {p9.W_S:g}, A {p9.ASPECT:g} at {p9.POWER:g} shp has no design: "
      f"\"{cand['status']}\" ({tick(rec['pass1'])}, iteration {it2['iteration']}).")
    w("- **P9's acceptance row 1 fails**; rows 2 to 4 cannot be judged without a design. By decision PD-36 item (g) the work stopped here: no ruling, band, tolerance or "
      "target was changed, and no other cell or engine was sized.")
    we, wc = it1["worst_at_target"]["endurance"], it1["worst_at_target"]["cliff"]
    w(f"- **Why.** The first iteration sized a design against the start corner sets alone: L_sized {f(it1['winner']['L_sized_h'], '.4f')} h, W0 {f(it1['winner']['W0_lb'], ',.1f')} lb. "
      f"The search for its worst points at h_T, which now moves the rulings' entries too, found {f(we['hours'], '.3f')} h on station against the {f(sz['need_h'], 'g')} h of R5's guarantee, "
      f"and a transit power ratio of {f(wc['transit_ratio'], '.4f')} (above 1: \"{wc['reason']}\"). Both points were added to the corner sets. The two then pull opposite ways: "
      "more fuel for the endurance point makes the aircraft too heavy to fly the transit at the cliff point (section 3).")
    D1 = dg["designs"]["iteration1"]
    w(f"- **Which ruling.** On that design, at its worst endurance point: {f(D1['endurance_point']['hours'], '.3f')} h; with `cd0_factor` alone put back to 1: "
      f"{f(D1['endurance_point']['put_back_alone']['cd0_factor']['hours'], '.3f')} h; with the section maximum lift alone put back to the end of r1's band: "
      f"{f(D1['endurance_point']['put_back_alone']['airfoil_cl_max']['hours'], '.3f')} h; with the shaft alone put back: "
      f"{f(D1['endurance_point']['put_back_alone']['shaft_lb_per_ft']['hours'], '.3f')} h; with all three: {f(D1['endurance_point']['all_three_put_back']['hours'], '.3f')} h "
      f"({tick(rec['diagnose'])}; a diagnosis on a built aircraft, section 4). The CD0 band (GC-2) has the largest share, then the lower end of the re-centred section band (F-8). "
      f"With all three put back the design is still short, because it was sized against the start corners only: r1's first iteration was short in the same way "
      f"({f(r1p['sizing']['iterations'][0]['worst_at_target']['endurance']['hours'], '.3f')} h at {f(r1p['sizing']['iterations'][0]['winner']['L_sized_h'], '.4f')} h of sized loiter) "
      f"and its second reached {f(r1p['sizing']['design']['L_sized_h'], '.4f')} h ({tick(R1_PASS)}). r2's second iteration has no such way out, because the cliff point closes it.")
    w("- **Not run**, because there is no r2: " + "; ".join(s["not_run_because_there_is_no_r2"]) + ".")
    w("- **r1 stays as recorded.** Whether it remains the design of record, and what is done next, is the owner's (section 6).")
    w("")
    w("## 1. Acceptance rows (spec P9), on r2")
    w("")
    w("| # | Row | Result | Verdict |")
    w("|---|---|---|---|")
    acc = {a["row"]: a for a in s["acceptance"]}
    v1 = acc[1]["value"]
    w(f"| 1 | {acc[1]['what']} | {v1['r2']}. No info-gap study was run. Along the directions of the worst points found (an upper bound of a horizon, not a horizon): "
      f"the endurance point holds {f(sz['need_h'], 'g')} h up to h {f(v1['largest_h_along_the_worst_endurance_point']['iteration1'], '.3f')} on the first iteration's design and "
      f"{f(v1['largest_h_along_the_worst_endurance_point']['lightest_8h'], '.3f')} on the lightest design; the cliff point stays flyable up to h "
      f"{f(v1['largest_h_along_the_worst_cliff_point']['iteration1'], '.3f')} and {f(v1['largest_h_along_the_worst_cliff_point']['lightest_8h'], '.3f')} | **{acc[1]['verdict']}** |")
    w(f"| 2 | {acc[2]['what']} | Stage 1 rows failed on the lightest design (8 h): {', '.join(acc[2]['value']['lightest_8h_stage1_rows_failed']) or 'none'} | **{acc[2]['verdict']}** |")
    w(f"| 3 | {acc[3]['what']} | - | **{acc[3]['verdict']}** |")
    w(f"| 4 | {acc[4]['what']} | - | **{acc[4]['verdict']}** |")
    w("")
    w("## 2. What was run")
    w("")
    v = p0["values"]
    w(f"**Pass 0** ({tick(rec['pass0'])}, commit `{p0['inputs']['commit'][:7]}`, clean tree: {not p0['inputs']['git_dirty']}): r2's loft inputs measured on r1 itself, with the two "
      f"sponsons' Multhopp (3.7) term in P4's neutral point (PD-34). Bodies' moment slope over (16.22) {f(v['fuselage_cm_alpha_factor'], '.4f')} (r1's ledger, fuselage only: "
      f"{f(L1['fuselage_cm_alpha_factor'], '.4f')}); on P4's route the wing's root leading edge at {f(p0['p4_route']['x_le_ft'], '.4f')} ft (r1's record: {f(d1['layout']['x_le'], '.4f')} ft); "
      f"extension the tails need {f(v['fuselage_extension_ft'], '.4f')} ft (r1 used {f(L1['fuselage_extension_ft'], '.4f')}); sponson length factor {f(v['sponson_length_factor'], '.5f')}, "
      f"track factor {f(v['main_gear_half_track_factor'], '.5f')}.")
    w("")
    w(f"**The ledger** ({tick(pas['inputs']['ledger'])}), written by code from that record and the rulings. Entries the rulings banded or changed:")
    w("")
    w("| Entry | value | band in r2's ledger | in r1's ledger | ruling |")
    w("|---|---|---|---|---|")
    R = r2.rulings()
    names = [("cd0_factor", "GC-2 (PD-32)"), ("airfoil_cl_max", "F-8 (PD-33)")] + [(k, b["ruling"]) for k, b in R["bands"].items()]
    for k, why in names:
        old = E1.get(k)
        w(f"| `{k}` | {f(L2[k], '.6g')} | {f(float(E2[k]['band'][0]), '.6f')} to {f(float(E2[k]['band'][1]), '.6f')} | "
          + ("no entry (the factor is 1)" if old is None else (f"band {f(float(old['band'][0]), '.6g')} to {f(float(old['band'][1]), '.6g')}" if "band" in old else "no band")) + f" | {why} |")
    for k in R["padded"]:
        w(f"| `{k}` | {f(L2[k], '.6f')} | no band: the measured {f(v[k], '.6f')} times {f(r2.PAD, 'g')} | {f(L1[k], '.6f')} | GC-1 (PD-31) |")
    w(f"| `sponson_pitch_term` | {L2['sponson_pitch_term']} | no band: a definition | no entry | GC-9 (PD-34) |")
    w("")
    w(f"**Pass 1** ({tick(rec['pass1'])}, commit `{pas['inputs']['commit'][:7]}`, clean tree: {not pas['inputs']['git_dirty']}, unchanged during the run: "
      f"{pas['inputs']['tree_unchanged_during_run']}; {f(pas['runtime_s'], '.0f')} s):")
    w("")
    w("| Iteration | endurance corners | cliff corners | result | worst endurance point at h_T (h) | worst cliff point at h_T (transit power ratio) | corners added |")
    w("|---|---|---|---|---|---|---|")
    for it in sz["iterations"]:
        win = it.get("winner")
        res_ = f"L_sized {f(win['L_sized_h'], '.4f')} h, W0 {f(win['W0_lb'], ',.1f')} lb" if win else "**no design**: " + it["candidates"][0]["status"]
        wt = it.get("worst_at_target")
        w(f"| {it['iteration']} | {it['n_endurance_corners']} | {it['n_cliff_corners']} | {res_} | " + (f"{f(wt['endurance']['hours'], '.3f')} | {f(wt['cliff']['transit_ratio'], '.4f')} ({wt['cliff']['reason']}) | "
                                                                                                  f"{', '.join(it['corners_added'])}" if wt else "- | - | -") + " |")
    w("")
    w(f"For comparison, r1 ({tick(r2.R1)}): L_sized {f(c1['L_sized_h'], '.4f')} h, W0 {f(d1['W0_lb'], ',.1f')} lb, R5 guarantee horizon {f(rob1['info_gap']['h_hat']['R5_guarantee'], '.4f')} "
      f"without these bands, and {f(cd01['cases']['plus_10_percent']['h_hat']['R5_guarantee'], '.4f')} with the parasite drag held 10 % higher ({tick(R1_CD0)}), "
      "which is what the Gate C brief put to the owner under GC-2.")
    w("")
    w("## 3. The second iteration: every sized loiter tried")
    w("")
    w(f"`{rec['pass1']}` `sizing.iterations.1.candidates.0.trace`. Each row is Stage 1 sized at that loiter with r2's ledger, then flown at every corner of the two sets. "
      f"The endurance corners must each give at least {f(sz['need_h'], 'g')} h; the cliff corners must each be flyable (transit power ratio at most 1, and a climb to the mission altitude). "
      "The last endurance corner and the last cliff corner are the two the first iteration added.")
    w("")
    w("| Sized loiter (h) | hours at the endurance corners | transit power ratio at the cliff corners | class |")
    w("|---|---|---|---|")
    for t in sorted(cand["trace"], key=lambda t: t["L_h"]):
        if "hours_E" in t:
            w(f"| {f(t['L_h'], '.5g')} | {', '.join(f(x, '.3f') for x in t['hours_E'])} | {', '.join(f(x, '.4f') for x in t['ratio_C'])} | too little fuel: an endurance corner is short |")
        else:
            w(f"| {f(t['L_h'], '.5g')} | not flown | {f(t['ratio'], '.4f') if not isinstance(t['ratio'], str) else t['ratio']} | too heavy: {t['why']} |")
    w("")
    short = [t for t in cand["trace"] if "hours_E" in t]
    top = max(short, key=lambda t: t["L_h"])
    w(f"At the largest loiter that still flies the cliff corners, {f(top['L_h'], '.5g')} h, the new endurance corner gives {f(top['hours_E'][-1], '.3f')} h of the {f(sz['need_h'], 'g')} h "
      f"needed, and the new cliff corner is at {f(top['ratio_C'][-1], '.4f')} of the power available. At 8 h, the lightest design, the same corners give {f(min(short, key=lambda t: t['L_h'])['hours_E'][-1], '.3f')} h "
      f"and {f(min(short, key=lambda t: t['L_h'])['ratio_C'][-1], '.4f')}. So the window is not narrow: it does not exist. The endurance corner asks for much more fuel than the cliff corner lets the aircraft carry.")
    w("")
    w("## 4. Diagnosis: the two worst points, and each ruling put back alone")
    w("")
    w(f"Record {tick(rec['diagnose'])} (commit `{dg['inputs']['commit'][:7]}`, clean tree: {not dg['inputs']['git_dirty']}). {dg['label']} "
      "\"Put back\" sets one entry to what r1's study could reach at h_T (its nominal, where r1's ledger gives it no band; the end of r1's band for the section maximum lift) "
      "and leaves every other entry of the point as found. P1's five bands are not in the table: each has the ledger value at its harmful end, so no worst point moves them.")
    w("")
    w("The two worst points found at h_T on the first iteration's design (the entries moved from nominal):")
    w("")
    nom = info_gap.nominal_theta(info_gap.uncertain_variables(E2))
    w("| Entry | nominal | at the worst endurance point | at the worst cliff point |")
    w("|---|---|---|---|")
    pe, pc = dg["worst_points"]["endurance"]["moved"], dg["worst_points"]["cliff"]["moved"]
    for k in sorted(set(pe) | set(pc)):
        w(f"| `{k}` | {f(nom[k], '.6g')} | {f(pe.get(k, nom[k]), '.6g')} | {f(pc.get(k, nom[k]), '.6g')} |")
    w("")
    w(f"| Built aircraft | W0 (lb) | fuel (lb) | nominal hours on station | hours at the worst endurance point (need {f(dg['need_h'], 'g')}) | `cd0_factor` back to "
      f"{f(dg['put_back_to']['cd0_factor'], 'g')} | `airfoil_cl_max` back to {f(dg['put_back_to']['airfoil_cl_max'], '.5f')} | `shaft_lb_per_ft` back to {f(dg['put_back_to']['shaft_lb_per_ft'], 'g')} | all three back | "
      "largest h along the point that still gives the hours |")
    w("|---|---|---|---|---|---|---|---|---|---|")
    for name, D in dg["designs"].items():
        e = D["endurance_point"]
        w(f"| {D['what']} (L_sized {f(D['L_sized_h'], '.4f')} h) | {f(D['W0_lb'], ',.1f')} | {f(D['fuel_lb'], ',.1f')} | {f(D['nominal']['hours'], '.3f')} | **{f(e['hours'], '.3f')}** | "
          + " | ".join(f(e["put_back_alone"][k]["hours"], ".3f") for k in ("cd0_factor", "airfoil_cl_max", "shaft_lb_per_ft")) + f" | {f(e['all_three_put_back']['hours'], '.3f')} | "
          f"{f(D['largest_h_along_the_endurance_point'], '.3f')} |")
    w("")
    w("| Built aircraft | nominal transit power ratio | ratio at the worst cliff point (flyable at most 1) | `cd0_factor` back | `airfoil_cl_max` back | `shaft_lb_per_ft` back | all three back | "
      "largest h along the point that is still flyable |")
    w("|---|---|---|---|---|---|---|---|")
    for name, D in dg["designs"].items():
        c = D["cliff_point"]
        w(f"| {D['what']} | {f(D['nominal']['transit_ratio'], '.4f')} | **{f(c['transit_ratio'], '.4f')}**" + ("" if c["flyable"] else f" ({c['reason']})") + " | "
          + " | ".join(f(c["put_back_alone"][k]["transit_ratio"], ".4f") for k in ("cd0_factor", "airfoil_cl_max", "shaft_lb_per_ft")) + f" | {f(c['all_three_put_back']['transit_ratio'], '.4f')} | "
          f"{f(D['largest_h_along_the_cliff_point'], '.3f')} |")
    w("")
    w("How to read it. The \"largest h\" columns follow one worst point's directions only, so each is an upper bound of the horizon a full study would find, not the horizon. "
      "\"All three back\" is the same point as r1's study could have reached it, on an aircraft that is not r1. The numbers show the size of each ruling's share at these points; "
      "they are not a re-size and prove nothing about another cell.")
    w("")
    w("## 5. What this does and does not show")
    w("")
    w(f"- It shows that W/S {p9.W_S:g}, A {p9.ASPECT:g} with the {p9.POWER:g} shp engine cannot hold R5's guarantee at h_T {sz['h_T']:g} with the +-10 % CD0 band, the re-centred "
      "section band and the shaft's band acting together, by this model and this route.")
    w("- It does not show what horizon the cell can reach with those bands: no design was sized at a lower target, because the target is a ruling (B-2b, PD-32).")
    w("- It does not show whether another cell, more power or the fixed faired gear would hold it: none was sized (PD-28's and PD-36's stop rule; PD-4 names W/S 13, A 7 as the fallback, "
      "with a full study; GC-7 kept the retractable gear).")
    w("- The sponsons' (3.7) term (PD-34) and the padded sponson length and track (PD-31) are in the ledger of the failed pass. Their effect on r2 could not be measured, "
      "because there is no r2; pass 0 gives their values on r1.")
    w("- The owner's page check of Raymer Table 14.4 (PD-35) and the SU2 job specs (O-1) do not depend on r2 and are done.")
    w("")
    w("## 6. For the owner")
    w("")
    w("The spec's rule for this case (P9, \"If 1 or 2 fails\"): the design returns to Stage 1 with the measured values in place of the estimates; the re-size runs the grid again "
      "with the full study of W/S 13, A 7 (PD-4), and the owner chooses the cell as at B-2c. It is \"the one foreseeable point at which the owner must be asked\". "
      "The choices in sight, none taken here:")
    w("")
    w("1. Return to Stage 1's grid with r2's ledger (other wing loadings and aspect ratios at 450 shp, the full study of W/S 13, A 7 among them), as the spec says.")
    w("2. Change a ruling: a narrower CD0 band, another carrier or width for the section band, or a lower sizing target than h_T 1.05. Each is the owner's, and each is a re-size with the same code.")
    w("3. Change the configuration: more power, or the fixed faired gear that GC-7 set aside (it climbed best in the P9b study). Each is a return to Stage 1.")
    w("4. Keep r1 as the design of record, with the CD0 band as a named risk that r1 does not cover (its guarantee with CD0 10 % higher is "
      f"{f(cd01['cases']['plus_10_percent']['h_hat']['R5_guarantee'], '.4f')}), and the other rulings recorded but not applied to a design.")
    return "\n".join(W) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=("diagnose", "summary", "report"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--report")
    a = ap.parse_args(argv)
    out = (REPO / a.out).resolve()
    if a.command == "report":
        (REPO / a.report).write_text(report_text(out / "summary.json"))
        return
    t0, lines = time.time(), []

    def log(msg, **_):
        lines.append(f"[{time.time() - t0:7.0f} s] {msg}")
        print(lines[-1], flush=True)
        if out.exists():
            (out / f"{a.command}.log").write_text("\n".join(lines) + "\n")
    {"diagnose": cmd_diagnose, "summary": cmd_summary}[a.command](out, log)


if __name__ == "__main__":
    main()
