"""Task 12, the return to Stage 1: the summary record and the report (spec P9, "If 1 or 2 fails").

    python -m prelim.stage1_return_report summary --out runs/task12/pd/2026-12-01/stage1_return/summary
    python -m prelim.stage1_return_report report

`summary` reads the records of prelim/stage1_return.py (the screens, the sized cells, the full study) and writes one
row per cell; `report` writes docs/validation/2026-12-01_task12_stage1_return.md from that summary alone. No number is
typed here, no cell is chosen, and a cell that fails is listed as failed.
"""
# ruff: noqa: ISC004  (the report text is a list of adjacent string pieces, as in measurement/bands_cells.py)
import argparse
import json
import time
from pathlib import Path

from measurement import robust_sizing as rs
from prelim import p9_r1 as p9
from prelim import stage1_return as s1

REPO = p9.REPO
BASE = REPO / "runs/task12/pd/2026-11-30/stage1_return"            # the screens (run on 2026-11-30)
LATER = REPO / "runs/task12/pd/2026-12-01/stage1_return"           # the sized cells, the full study, the summary
SCREENS = (("grid", BASE / "screen/screen.json"), ("ws", BASE / "screen_ws9_12/screen.json"),
           ("power", BASE / "screen_power/screen.json"))
SUMMARY = LATER / "summary/summary.json"
REPORT = REPO / "docs/validation/2026-12-01_task12_stage1_return.md"
R1 = REPO / "runs/task12/pd/2026-11-29/p9b/pass3/r1/robust_candidate.json"
R1_ROB = REPO / "runs/task12/pd/2026-11-29/p9b/robustness/robustness.json"
B2C = REPO / "runs/task12/stage3/2026-11-26/m250_bands_cells/summary.json"


def rel(path):
    return str(Path(path).relative_to(REPO))


def key(P, ws, a):
    return f"{P:g}/{ws:g}/{a:g}"


def record_head(path):
    """Where a record came from: its path, commit, and whether the tree was clean and stayed so."""
    i = p9.load(path)["inputs"]
    return {"record": rel(path), "commit": i["commit"], "clean_tree": not i["git_dirty"],
            "tree_unchanged_during_run": i["tree_unchanged_during_run"], "command": i["command"]}


def screen_row(row):
    """One cell of a screen: whether a sized loiter holds every start corner, and if not, how far it is from it."""
    out = dict({k: row[k] for k in ("P_hp", "W_S", "A", "ok", "failed", "status")}, unresolved=bool(row.get("unresolved")))
    small = [t for t in row["trace"] if t["class"] == "small"]
    at8 = next((t for t in row["trace"] if t["L_h"] == rs.L_LO), None)
    if at8 is not None and at8["class"] == "heavy":
        out["at_8h"] = {"why": at8["why"], "ratio": at8.get("ratio")}
    if small:
        t = max(small, key=lambda t: t["L_h"])
        out["largest_loiter_flown"] = {"L_h": t["L_h"], "least_hours": min(t["hours_E"]), "largest_ratio": max(t["ratio_C"])}
    if row["ok"]:
        out["design"] = dict({k: row[k] for k in ("L_sized_h", "W0_lb", "fuel_lb", "We_lb", "span_ft", "power_margin", "engine_weight_lb")},
                             least_corner_hours=min(row["corner_hours"]), largest_corner_ratio=max(row["corner_ratio"]))
    return out


def cell_row(path):
    """One sized cell (prelim/stage1_return.run_cell): every iteration, and the design with its margins if it has one."""
    c = p9.load(path)
    s = c["sizing"]
    out = dict(s["cell"], file=rel(path), has_design=s["design"] is not None, n_iterations=len(s["iterations"]), iterations=[])
    for it in s["iterations"]:
        w, win = it.get("worst_at_target"), it["winner"]
        out["iterations"].append({
            "iteration": it["iteration"], "n_endurance_corners": it["n_endurance_corners"], "n_cliff_corners": it["n_cliff_corners"],
            "L_sized_h": win and win["L_sized_h"], "W0_lb": win and win["W0_lb"],
            "status": None if win else it["candidates"][0]["status"] or str(it["candidates"][0]["failed"]),
            "worst_endurance_h": w and w["endurance"]["hours"], "worst_cliff_ratio": w and w["cliff"]["transit_ratio"],
            "worst_cliff_reason": w and w["cliff"]["reason"], "corners_added": it.get("corners_added")})
    if s["design"] is None:
        return out
    d, last, h = s["design"], out["iterations"][-1], c["horizons"]
    rec = p9.load(REPO / s["record"])
    out.update(record=s["record"], converged=s["converged"], final_iteration=s["final_iteration"],
               **{k: d[k] for k in ("L_sized_h", "W0_lb", "fuel_lb", "We_lb", "span_ft", "power_margin", "engine_weight_lb", "failed")},
               wing_area_ft2=d["W0_lb"] / d["W_S"], vc_kt=rec["V_c_eas_kt"]["sea_level"],
               worst_endurance_h=last["worst_endurance_h"], worst_cliff_ratio=last["worst_cliff_ratio"],
               cliff_margin_at_target=1.0 - last["worst_cliff_ratio"],
               TO_h=h["TO"]["h_hat"], LD_h=h["LD"]["h_hat"], R7_h=h["R7"]["h_hat"],
               R7_binding="take-off" if h["TO"]["h_hat"] <= h["LD"]["h_hat"] else "landing", nominal=h["nominal"],
               holds_target=bool(s["converged"]) and not d["failed"], R7_at_least_1=h["R7"]["h_hat"] >= 1.0)
    return out


def study_row(folder):
    """The full study of one cell (prelim/stage1_return.cmd_study): the horizons, the modes and step doubling."""
    rob, st = p9.load(folder / "robustness.json"), p9.load(folder / "study.json")
    hh, m, sd = rob["info_gap"]["h_hat"], rob["modes"], rob["step_doubling"]
    return dict(st["cell"], **record_head(folder / "robustness.json"), design=st["design"], engine=st["engine"],
                h_hat=hh, R5_guarantee_h=hh["R5_guarantee"], R7_h=hh["R7"], TO_h=hh["TO"], LD_h=hh["LD"],
                endurance_h=m["endurance"]["h_hat"], cliff_h=m["cliff"]["h_hat"], binding_mode=m["binding_mode"],
                worst_endurance_at_h1=m["endurance"]["worst_at_h1"]["hours"], worst_cliff_ratio_at_h1=m["cliff"]["worst_at_h1"]["transit_ratio"],
                nominal=rob["info_gap"]["nominal"], w0_check_lb=rob["info_gap"]["w0_check"]["difference_lb"],
                step_doubling={k: {x: v[x] for x in ("closed", "W0_as_run_lb", "W0_x2_lb", "W0_change_relative", "within_tolerance") if x in v}
                               for k, v in sd.items() if isinstance(v, dict)},
                step_tolerance=sd["tolerance"], step_verdict_depends=rob["step_refinement"]["any_verdict_depends_on_refinement"],
                gate_b_threshold_met=hh["R5_guarantee"] >= 1.0 and hh["R7"] >= 1.0, target_met=hh["R5_guarantee"] >= s1.H_T,
                runtime_s=rob["runtime_s"])


def reference():
    """r1 and the B-2c cell as recorded, for comparison only (neither carries the rulings' bands)."""
    r1, rob = p9.load(R1), p9.load(R1_ROB)
    b = next(c for c in p9.load(B2C)["cells"].values() if c["W_S"] == 13.0 and c["A"] == 8.0)
    return {"r1": {"record": rel(R1), **{k: r1[k] for k in ("W_S", "A", "L_sized_h", "W0_lb", "fuel_lb", "We_lb", "span_ft", "power_margin")},
                   "R5_guarantee_h": rob["info_gap"]["h_hat"]["R5_guarantee"], "R7_h": rob["info_gap"]["h_hat"]["R7"],
                   "cliff_h": rob["modes"]["cliff"]["h_hat"], "robustness": rel(R1_ROB)},
            "b2c": {"record": rel(B2C), **{k: b[k] for k in ("W_S", "A", "L_sized_h", "W0_lb", "fuel_lb", "span_ft", "power_margin")},
                    "R5_guarantee_h": b["h_hat"]["R5_guarantee"], "R7_h": b["h_hat"]["R7"], "cliff_h": b["mode_cliff"]}}


def build():
    """The summary: every screen, every sized cell, every full study, from the committed records."""
    screens = []
    for name, path in SCREENS:
        r = p9.load(path)
        engine = r.get("engine") or {"rated_hp": r["cells"][0][0], "photo_scaled_to_hp": [],     # the first two screens
                                     "note": "the chosen engine as is (the record predates the engine key; every cell is at the rating)"}
        screens.append({"name": name, **record_head(path), "engine": engine, "need_h": r["need_h"],
                        "n_endurance_corners": len(r["corner_sets"]["endurance"]), "n_cliff_corners": len(r["corner_sets"]["cliff"]),
                        "runtime_s": r["runtime_s"], "rows": [screen_row(x) for x in r["rows"]]})
    runs = [dict(record_head(p), engine=p9.load(p)["engine"], runtime_s=p9.load(p)["runtime_s"]) for p in sorted(LATER.glob("cells*/cells.json"))]
    cells = sorted((cell_row(p) for p in LATER.glob("cells*/*/cell.json")), key=lambda c: (c["P_hp"], c["W_S"], c["A"]))
    studies = [study_row(p.parent) for p in sorted(LATER.glob("study*/study.json"))]
    powers, ws, a = s1.gate_b_axes()
    return {"h_T": s1.H_T, "gate_b_axes": {"P_hp": list(powers), "W_S": list(ws), "A": list(a)}, "screens": screens,
            "cell_runs": runs, "cells": cells, "studies": studies, "reference": reference(),
            "ledger": rel(s1.LEDGER), "ledger_sha256": p9.sha256(s1.LEDGER), "start_sets": rel(s1.PASS1)}


def cmd_summary(out):
    t0 = time.time()
    own, inputs = p9.start(out, "summary")
    res = {"inputs": dict(inputs, command="python -m prelim.stage1_return_report summary", review=s1.REVIEW, seed=None,
                          seed_note="no random numbers are drawn"), **build()}
    p9.finish(out, own, res, "summary.json", t0)
    line = (f"summary of {len(res['screens'])} screens, {len(res['cells'])} sized cells and {len(res['studies'])} full studies "
            f"written to {rel(out / 'summary.json')} ({time.time() - t0:.1f} s)")
    (out / "summary.log").write_text(line + "\n")
    print(line)


# ---- the report ---------------------------------------------------------------------------------------------------
def n(x, fmt=",.0f"):
    return "-" if x is None else format(x, fmt)


def cell_label(r):
    return f"W/S {r['W_S']:g}, A {r['A']:g}"


def screen_table(rows, P):
    """The cells of one power: what the screen found."""
    out = ["| W/S | A | result | largest sized loiter that still flies the cliff corners (h) | least hours at an endurance corner there (need 3.5) "
           "| largest transit power ratio there | L_sized (h) | W0 (lb) | fuel (lb) | span (ft) | power margin |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        if r["P_hp"] != P:
            continue
        b, d = r.get("largest_loiter_flown"), r.get("design")
        if r["unresolved"]:
            res = "**unresolved** (neither a design nor shown to have none): " + r["status"]
        elif r["ok"]:
            res = "holds the start sets" + (f"; fails Stage 1 rows {r['failed']}" if r["failed"] else "")
        elif "at_8h" in r:
            ratio = r["at_8h"]["ratio"]
            res = "**no design**: too heavy at 8 h, " + r["at_8h"]["why"] + (f" (ratio {ratio:.4f})" if isinstance(ratio, float) else "")
        else:
            res = "**no design**: " + r["status"].split(" (last heavy")[0].split(": ", 1)[-1]
        out.append(f"| {r['W_S']:g} | {r['A']:g} | {res} | {n(b and b['L_h'], '.4f') if not r['ok'] else '-'} | "
                   f"{n(b and b['least_hours'], '.3f') if not r['ok'] else n(d['least_corner_hours'], '.3f')} | "
                   f"{n(b and b['largest_ratio'], '.4f') if not r['ok'] else n(d['largest_corner_ratio'], '.4f')} | "
                   f"{n(d and d['L_sized_h'], '.4f')} | {n(d and d['W0_lb'], ',.1f')} | {n(d and d['fuel_lb'], ',.1f')} | "
                   f"{n(d and d['span_ft'], '.2f')} | {n(d and 100 * d['power_margin'], '.1f')}{' %' if d else ''} |")
    return out


def verdicts(S):
    """One line per (power, W/S, A) over every screen and cell run: the furthest step the cell reached and what it found."""
    out = {}
    for sc in S["screens"]:
        for r in sc["rows"]:
            out[key(r["P_hp"], r["W_S"], r["A"])] = {"P_hp": r["P_hp"], "W_S": r["W_S"], "A": r["A"], "step": "screen",
                                                      "feasible": False if not r["ok"] and not r["unresolved"] else None, "screen": r}
    for c in S["cells"]:
        v = out.setdefault(key(c["P_hp"], c["W_S"], c["A"]), {"P_hp": c["P_hp"], "W_S": c["W_S"], "A": c["A"]})
        v.update(step="sized", cell=c, feasible=bool(c["has_design"] and c["holds_target"] and c["R7_at_least_1"]))
    for st in S["studies"]:
        v = out[key(st["P_hp"], st["W_S"], st["A"])]
        v.update(step="full study", study=st, feasible=bool(st["target_met"] and st["R7_h"] >= 1.0))
    return out


def ranked(S):
    """The cells with a design that holds the target and R7, by B-2c's order: cliff margin (here the worst transit
    power ratio at h_T, smallest first), then R7 horizon."""
    rows = [v for v in verdicts(S).values() if v["feasible"]]
    return sorted(rows, key=lambda v: (v["cell"]["worst_cliff_ratio"], -v["cell"]["R7_h"], v["cell"]["W0_lb"]))


def report_text(S):
    V = verdicts(S)
    by = {sc["name"]: sc for sc in S["screens"]}
    ref = S["reference"]
    rated = by["grid"]["engine"]["rated_hp"]
    powers = sorted({r["P_hp"] for r in by["power"]["rows"]})
    feas = ranked(S)
    all_rows = [r for sc in S["screens"] for r in sc["rows"]]
    at_rated = [r for r in all_rows if r["P_hp"] == rated]
    best = max((r for r in at_rated if "largest_loiter_flown" in r), key=lambda r: r["largest_loiter_flown"]["least_hours"])
    holds = {P: [r for r in by["power"]["rows"] if r["P_hp"] == P and r["ok"]] for P in powers}
    L = []
    w = L.append
    w("# Task 12: the return to Stage 1 after the re-size to r2 found no design")
    w("")
    w(f"**{s1.REVIEW}.** Generated by `python -m prelim.stage1_return_report report` from `{rel(SUMMARY)}`, which "
      "`summary` extracts from the records named below. Every number is read from them. No cell is chosen here: the owner chooses, as at B-2c. "
      "r1's records are not changed; P10's report and the Gate C brief were generated again only because they count the records under `runs/task12/pd/`.")
    w("")
    w("## In short")
    w("")
    w(f"- **At the engine's {rated:g} shp no cell has a design.** Stage 1 was run again with r2's ledger (`{S['ledger']}`: every "
      f"preliminary-design finding and the rulings' bands, PD-31 to PD-36) at h_T {S['h_T']:g}. All {len(by['grid']['rows'])} cells of the Gate B "
      f"re-size grid (W/S {', '.join(f'{x:g}' for x in S['gate_b_axes']['W_S'])}; A {', '.join(f'{x:g}' for x in S['gate_b_axes']['A'])}) fail, and so do the "
      f"{len(by['ws']['rows'])} cells of the extended W/S axis ({', '.join(f'{x:g}' for x in sorted({r['W_S'] for r in by['ws']['rows']}))}). "
      f"The least short is {cell_label(best)}: {best['largest_loiter_flown']['least_hours']:.3f} h of the {by['grid']['need_h']:g} h at the largest sized "
      f"loiter that still flies the cliff corners ({best['largest_loiter_flown']['L_h']:.4f} h).")
    w("- **The power axis was then extended with a hypothetical engine**: the M250-B17F photo-scaled (table scaled in power, weight by Raymer's "
      "rubber-engine law). No such engine is known to exist and no ruling names one; it shows the power class the rulings ask for, as the "
      "photo-scaled TP100 sweep did on 2026-11-22. Of the Gate B grid's cells, " +
      "; ".join(f"at {P:g} shp {len(holds[P])} of {sum(1 for r in by['power']['rows'] if r['P_hp'] == P)} cells hold the start corner sets" for P in powers) + ".")
    sized = [c for c in S["cells"]]
    w(f"- **Cells sized with their own worst points** (the r2 pass's procedure): {len(sized)}; with a design that holds h_T {S['h_T']:g} by the mode "
      f"searches and R7 of at least 1: {len(feas)}" + (" (" + "; ".join(f"{v['P_hp']:g} shp {cell_label(v)}" for v in feas) + ")" if feas else "") + ".")
    for st in S["studies"]:
        w(f"- **Full study of {cell_label(st)}** (PD-4) at {st['P_hp']:g} shp: R5 guarantee horizon {st['R5_guarantee_h']:.4f}, R7 horizon {st['R7_h']:.4f}, "
          f"cliff horizon {st['cliff_h']:.4f}; Gate B threshold (both at least 1) {'met' if st['gate_b_threshold_met'] else '**not met**'}, "
          f"target h_T {S['h_T']:g} {'met' if st['target_met'] else '**not met**'}.")
    a7 = V.get(key(rated, 13.0, 7.0))
    w(f"- **W/S 13, A 7 at {rated:g} shp** (the fallback PD-4 names): {('no design: ' + a7['screen']['status'].split(' (last heavy')[0]) if a7 and not a7['screen']['ok'] else 'see section 2'}. "
      "A full info-gap study needs a design, so at the ruled engine there is none to study.")
    w("- **What the owner is asked** is in section 7. With the ruled engine, the ruled bands and the ruled target together there is no cell to choose.")
    w("")
    w("## 1. What was run")
    w("")
    w(f"- **Ledger:** `{S['ledger']}` (sha256 `{S['ledger_sha256'][:12]}`), r2's, unchanged. Its loft-measured entries (wetted-area factors, tank volume, "
      "sponson, extension, the bodies' moment slope) are those measured on r1 (pass 0 of the r2 re-size); they are not measured again on the cells here. "
      "PD-26's measuring passes belong to the re-size of the cell the owner chooses.")
    w(f"- **Axes:** the Gate B re-size grid's, read from its record (`{rel(s1.GATE_B)}`): {rated:g} shp; W/S {', '.join(f'{x:g}' for x in S['gate_b_axes']['W_S'])}; "
      f"A {', '.join(f'{x:g}' for x in S['gate_b_axes']['A'])}. Extended twice, each time because every cell before had failed: W/S down to "
      f"{min(r['W_S'] for r in by['ws']['rows']):g}, then the power to {', '.join(f'{P:g}' for P in powers)} shp.")
    w(f"- **Screen** (`prelim/stage1_return.py screen`): every cell is bisected on the sized loiter (8 to 16 h, 1/32 h lattice) against the corner sets "
      f"the failed r2 pass ended with (`{S['start_sets']}`: {by['grid']['n_endurance_corners']} endurance corners, {by['grid']['n_cliff_corners']} cliff corners), by "
      "the Gate B re-size's own function (`measurement/robust_sizing.evaluate_candidate_sets`), per-design V_C, no pruning. Each corner is a member of "
      f"U({S['h_T']:g}) of r2's ledger whatever the cell, so a cell that cannot hold them all at any sized loiter has no design at h_T. A cell that holds "
      "them is not yet a design.")
    w("- **Cells** (`cells`): the r2 pass's procedure (`prelim/p9_r1.size_cell`: bisection, the endurance and cliff mode searches at h_T on the design, "
      "a violating worst point added, at most three iterations), then the take-off and landing horizons (R7) of the design.")
    w("- **Full study** (`study`): P9's robustness command on the cell's design (mode scans, step doubling, the full `info_gap.study`).")
    w("")
    w("| Record | commit | clean tree | unchanged during the run | command |")
    w("|---|---|---|---|---|")
    for h in [*S["screens"], *S["cell_runs"], *S["studies"]]:
        w(f"| `{h['record']}` | `{h['commit'][:7]}` | {h['clean_tree']} | {h['tree_unchanged_during_run']} | `{h['command']}` |")
    w("")
    w(f"## 2. The grid at {rated:g} shp (the engine as ruled)")
    w("")
    w(f"Gate B's axes. Record `{by['grid']['record']}`.")
    w("")
    L.extend(screen_table(by["grid"]["rows"], rated))
    w("")
    w(f"The extended W/S axis. Record `{by['ws']['record']}`.")
    w("")
    L.extend(screen_table(by["ws"]["rows"], rated))
    w("")
    w("Least hours at an endurance corner, at the largest sized loiter that still flies the cliff corners (h; need "
      f"{by['grid']['need_h']:g}). 'x': not flyable at 8 h already.")
    w("")
    ws_all = sorted({r["W_S"] for r in at_rated})
    a_all = sorted({r["A"] for r in at_rated})
    w("| A \\ W/S | " + " | ".join(f"{x:g}" for x in ws_all) + " |")
    w("|---|" + "---|" * len(ws_all))
    for a in a_all:
        cells = {r["W_S"]: r for r in at_rated if r["A"] == a}
        w(f"| {a:g} | " + " | ".join(n(cells[x]["largest_loiter_flown"]["least_hours"], ".3f") if "largest_loiter_flown" in cells[x] else "x"
                                     for x in ws_all) + " |")
    w("")
    inside = min(ws_all) < best["W_S"] < max(ws_all) and min(a_all) < best["A"] < max(a_all)
    w(f"The least short of the {len(at_rated)} cells is {cell_label(best)}. " +
      ("It is inside the extended grid, not on its edge: its neighbours on every side are shorter. So no further cell was added, and the cell axes "
       "cannot close the gap at this power." if inside else "It is on the edge of the extended grid, so a cell beyond that edge was not excluded."))
    w("")
    w("## 3. The extended power axis (a hypothetical engine)")
    w("")
    w(f"Record `{by['power']['record']}`. {by['power']['engine']['note']}. Engine weight in each row of the record (`engine_weight_lb`). "
      "Everything in this section and the next two is a statement about an engine that does not exist.")
    for P in powers:
        w("")
        w(f"**{P:g} shp**")
        w("")
        L.extend(screen_table(by["power"]["rows"], P))
    w("")
    w("## 4. Cells sized with their own worst points")
    w("")
    if not S["cells"]:
        w("None was run.")
    else:
        w("Each iteration of each cell: the design sized against the corner sets, its worst points at h_T by the two mode searches, and what was added. "
          "A cell holds the target when an iteration adds no corner.")
        w("")
        w("| P (shp) | W/S | A | iteration | corners (endurance + cliff) | L_sized (h) | W0 (lb) | worst endurance at h_T (h) | worst cliff ratio at h_T | added | result |")
        w("|---|---|---|---|---|---|---|---|---|---|---|")
        for c in S["cells"]:
            for it in c["iterations"]:
                res = ("no design: " + it["status"].split(" (last heavy")[0] if it["status"] else
                       "holds the target" if not it["corners_added"] else "worst point violates")
                w(f"| {c['P_hp']:g} | {c['W_S']:g} | {c['A']:g} | {it['iteration']} | {it['n_endurance_corners']} + {it['n_cliff_corners']} | "
                  f"{n(it['L_sized_h'], '.4f')} | {n(it['W0_lb'], ',.1f')} | {n(it['worst_endurance_h'], '.3f')} | "
                  f"{n(it['worst_cliff_ratio'], '.4f') if isinstance(it['worst_cliff_ratio'], float) else it['worst_cliff_ratio'] or '-'} | "
                  f"{', '.join(it['corners_added']) if it['corners_added'] else '-'} | {res} |")
        w("")
        w("The designs:")
        w("")
        w("| P (shp) | W/S | A | holds h_T by the mode searches | W0 (lb) | fuel (lb) | empty (lb) | engine (lb) | L_sized (h) | wing (ft^2) | span (ft) | V_C (kt EAS) | "
          "power margin | worst endurance at h_T (h) | worst cliff ratio at h_T | R7 horizon (take-off / landing) | Stage 1 rows failed |")
        w("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for c in S["cells"]:
            if not c["has_design"]:
                w(f"| {c['P_hp']:g} | {c['W_S']:g} | {c['A']:g} | **no design** (iteration {c['n_iterations']}) |" + " - |" * 13)
                continue
            w(f"| {c['P_hp']:g} | {c['W_S']:g} | {c['A']:g} | {'yes' if c['converged'] else '**no**: still adding corners after ' + str(c['n_iterations']) + ' iterations'} | "
              f"{c['W0_lb']:,.1f} | {c['fuel_lb']:,.1f} | {c['We_lb']:,.1f} | {c['engine_weight_lb']:.1f} | {c['L_sized_h']:.4f} | {c['wing_area_ft2']:.1f} | "
              f"{c['span_ft']:.2f} | {c['vc_kt']:g} | {100 * c['power_margin']:.1f} % | {c['worst_endurance_h']:.3f} | {c['worst_cliff_ratio']:.4f} | "
              f"{c['R7_h']:.4f} ({c['TO_h']:.4f} / {c['LD_h']:.4f}) | {c['failed'] or 'none'} |")
        w("")
        w("R5's guarantee at h_T here means: the two mode searches at h_T on the final design find no member short of "
          f"{by['grid']['need_h']:g} h and none that cannot fly. That is the re-size's own convergence test; only a full study gives the horizon itself.")
    w("")
    w("## 5. The full study of W/S 13, A 7 (PD-4)")
    w("")
    if a7 is not None:
        r = a7["screen"]
        b = r.get("largest_loiter_flown")
        w(f"**At {rated:g} shp, the engine as ruled: no design, so no info-gap study.** {r['status'].split(' (last heavy')[0]}. " +
          (f"At the largest sized loiter that still flies the cliff corners, {b['L_h']:.4f} h, the worst endurance corner gives {b['least_hours']:.3f} h "
           f"of {by['grid']['need_h']:g} h and the cliff corner is at {b['largest_ratio']:.4f} of the power available. " if b else "") +
          f"Its neighbour W/S 13, A 8 gives {V[key(rated, 13.0, 8.0)]['screen']['largest_loiter_flown']['least_hours']:.3f} h by the same measure, so the "
          "lower aspect ratio is further from a design, not nearer.")
    w("")
    if not S["studies"]:
        w("No full study was run.")
        w("")
    for st in S["studies"]:
        c = V[key(st["P_hp"], st["W_S"], st["A"])].get("cell")
        w(f"**At {st['P_hp']:g} shp (photo-scaled, hypothetical): the full study.** Record `{st['record']}` (commit `{st['commit'][:7]}`, clean tree: "
          f"{st['clean_tree']}), design `{st['design']}`.")
        w("")
        w("| Quantity | value |")
        w("|---|---|")
        if c:
            w(f"| W0 / fuel / empty (lb) | {c['W0_lb']:,.1f} / {c['fuel_lb']:,.1f} / {c['We_lb']:,.1f} |")
            w(f"| L_sized (h), span (ft), power margin | {c['L_sized_h']:.4f}, {c['span_ft']:.2f}, {100 * c['power_margin']:.1f} % |")
        w(f"| R5 guarantee horizon (full study) | **{st['R5_guarantee_h']:.4f}** |")
        w(f"| endurance mode / cliff mode horizon | {st['endurance_h']:.4f} / {st['cliff_h']:.4f} (binding: {st['binding_mode']}) |")
        w(f"| R7 horizon (take-off / landing) | **{st['R7_h']:.4f}** ({st['TO_h']:.4f} / {st['LD_h']:.4f}) |")
        w(f"| nominal 8 h horizon (R5) | {st['h_hat']['R5']:.4f} |")
        w(f"| worst endurance at h = 1 (h) / worst cliff ratio at h = 1 | {st['worst_endurance_at_h1']:.3f} / {st['worst_cliff_ratio_at_h1']:.4f} |")
        w(f"| nominal hours on station, take-off, landing | {st['nominal']['R5_hours']:.3f} h, {st['nominal']['takeoff_ft']:,.0f} ft, {st['nominal']['landing_ft']:,.0f} ft |")
        for k, v in st["step_doubling"].items():
            w(f"| step doubling, {k.replace('_', ' ')} | " + (f"W0 {v['W0_as_run_lb']:,.2f} to {v['W0_x2_lb']:,.2f} lb ({100 * v['W0_change_relative']:+.3f} %; "
                                                               f"tolerance {100 * st['step_tolerance']:g} %: {'within' if v['within_tolerance'] else '**outside**'})"
                                                               if v.get("closed") else "did not close") + " |")
        w(f"| a verdict depends on the step refinement | {st['step_verdict_depends']} |")
        w(f"| Gate B threshold (R5 guarantee and R7 horizons at least 1) | {'met' if st['gate_b_threshold_met'] else '**not met**'} |")
        w(f"| target h_T {S['h_T']:g} | {'met' if st['target_met'] else '**not met**'} |")
        w("")
    w("## 6. The feasible cells, in B-2c's order")
    w("")
    w(f"B-2c chose W/S 13, A 8 over the lighter W/S 14, A 8 \"for its cliff and R7 margin\". The cells below are those of section 4 whose design holds h_T "
      f"{S['h_T']:g} by the mode searches, fails no Stage 1 row, and has an R7 horizon of at least 1. They are ordered by the cliff margin, then the R7 "
      "horizon. The cliff margin is the worst transit power ratio at h_T (smaller is more margin; a row of B-2c's table); the cliff horizon B-2c also "
      "quoted was scanned only in the full study of section 5. **Every one of them needs an engine that does not exist**; none is a cell of the ruled engine. No cell is recommended.")
    w("")
    if not feas:
        w("**There is none.**")
    else:
        w("| # | P (shp) | W/S | A | worst cliff ratio at h_T | R7 horizon | binding leg | W0 (lb) | fuel (lb) | span (ft) | power margin | full study |")
        w("|---|---|---|---|---|---|---|---|---|---|---|---|")
        for i, v in enumerate(feas, 1):
            c = v["cell"]
            w(f"| {i} | {c['P_hp']:g} | {c['W_S']:g} | {c['A']:g} | {c['worst_cliff_ratio']:.4f} | {c['R7_h']:.4f} | {c['R7_binding']} | "
              f"{c['W0_lb']:,.1f} | {c['fuel_lb']:,.1f} | {c['span_ft']:.2f} | {100 * c['power_margin']:.1f} % | "
              f"{'R5 guarantee ' + format(v['study']['R5_guarantee_h'], '.4f') + ', cliff ' + format(v['study']['cliff_h'], '.4f') if 'study' in v else 'not run'} |")
        w("")
        light = min(feas, key=lambda v: v["cell"]["W0_lb"])["cell"]
        w(f"Trade-offs, each against the lightest of them ({light['P_hp']:g} shp, {cell_label(light)}, {light['W0_lb']:,.1f} lb):")
        w("")
        for v in feas:
            c = v["cell"]
            if c is light:
                continue
            w(f"- {c['P_hp']:g} shp, {cell_label(c)}: W0 {c['W0_lb'] - light['W0_lb']:+,.0f} lb, fuel {c['fuel_lb'] - light['fuel_lb']:+,.0f} lb, span "
              f"{c['span_ft'] - light['span_ft']:+.1f} ft, worst cliff ratio at h_T {c['worst_cliff_ratio'] - light['worst_cliff_ratio']:+.4f}, R7 horizon {c['R7_h'] - light['R7_h']:+.4f}, "
              f"power margin {100 * (c['power_margin'] - light['power_margin']):+.1f} points.")
    w("")
    w(f"For comparison, as recorded and without the rulings' bands: r1 (W/S {ref['r1']['W_S']:g}, A {ref['r1']['A']:g}, {rated:g} shp) W0 {ref['r1']['W0_lb']:,.1f} lb, "
      f"fuel {ref['r1']['fuel_lb']:,.1f} lb, span {ref['r1']['span_ft']:.2f} ft, R5 guarantee {ref['r1']['R5_guarantee_h']:.4f}, cliff {ref['r1']['cliff_h']:.4f}, "
      f"R7 {ref['r1']['R7_h']:.4f} (`{ref['r1']['robustness']}`); the B-2c cell at Gate B W0 {ref['b2c']['W0_lb']:,.1f} lb, R5 guarantee "
      f"{ref['b2c']['R5_guarantee_h']:.4f}, cliff {ref['b2c']['cliff_h']:.4f}, R7 {ref['b2c']['R7_h']:.4f} (`{ref['b2c']['record']}`).")
    w("")
    w("## 7. For the owner")
    w("")
    w(f"The spec's rule was followed: Stage 1 again with the measured values, the grid, the study of W/S 13, A 7, and the cells put to the owner. The grid's "
      f"answer is that the choice at B-2c's level (which cell of the {rated:g} shp engine) does not exist any more. What the records support:")
    w("")
    w(f"1. **No cell of the M250-B17F at {rated:g} shp** holds R5's guarantee at h_T {S['h_T']:g} with the rulings' bands acting, on W/S "
      f"{min(ws_all):g} to {max(ws_all):g} and A {min(a_all):g} to {max(a_all):g}, by this model and this route. The best cell is "
      f"{by['grid']['need_h'] - best['largest_loiter_flown']['least_hours']:.3f} h short.")
    lo_fail = [P for P in powers if not holds[P]]
    lo_ok = [P for P in powers if holds[P]]
    w("2. **More power closes it in the model**" + (f": no cell holds the start sets at {', '.join(f'{P:g}' for P in lo_fail)} shp; " if lo_fail else ": ") +
      (f"cells hold them from {min(lo_ok):g} shp" if lo_ok else "no cell holds them at any power tried") +
      ". That is a photo-scaled engine. A real engine of that class is not in `data/task12/engines.yaml` with a table; choosing one is a change of "
      "ruling R-a and of PD-3, and a new engine model before any cell of it can be the design of record.")
    w("3. **The other ways out are the owner's**, as the r2 report listed them: a ruling changed (the CD0 band's width, the section band, the target h_T), "
      "the fixed faired gear that GC-7 set aside, or r1 kept with the CD0 risk named. None was tried here and nothing was loosened.")
    w("")
    w("## 8. What was not run, and limits")
    w("")
    w("- **The loft was not measured on any cell here** (PD-26's passes, PD-31's padded sponson and track): every cell uses the ratios measured on r1. A cell "
      "with another wing or weight will measure differently; the re-size of the chosen cell does that.")
    w("- **No preliminary-design check** (P3, P4, P5, P7, P8, the compliance matrix) was made on any cell. Stage 1's own compliance rows were judged on each sized design.")
    w("- **A full info-gap study** was run only where section 5 says. For the other sized cells the R5 guarantee is the mode searches' result at h_T, "
      "and the R7 horizons are the study's own searches for those rows; the endurance and cliff mode horizons and the sampling of R5 were not made.")
    not_sized = [r for r in by["power"]["rows"] if r["ok"] and "cell" not in V[key(r["P_hp"], r["W_S"], r["A"])]]
    w(f"- **A cell that holds the start sets but was not sized with its own worst points is not shown to be a design.** There are {len(not_sized)}" +
      (": " + "; ".join(f"{r['P_hp']:g} shp {cell_label(r)}" for r in not_sized) if not_sized else "") +
      ". They were left out for run time (about an hour of one processor per cell); a first run of all of them, with a cliff-horizon scan per cell, "
      "was stopped and left no record.")
    w("- **The photo-scaled engine** keeps the M250's lapse, part-power SFC curve and SFC allowance at every size, and takes its weight from a statistical law. "
      "It has the M250 table's limits too: no altitude or low-power fuel-flow data behind it (review M-1).")
    w("- **'No design' is a statement about this grid, this lattice and this model**, as in the Gate B re-size report, not a proof for every aircraft.")
    w("")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=("summary", "report"))
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    if a.command == "summary":
        return cmd_summary((REPO / a.out).resolve())
    REPORT.write_text(report_text(json.loads(SUMMARY.read_text())))
    print(f"wrote {rel(REPORT)}")


if __name__ == "__main__":
    main()
