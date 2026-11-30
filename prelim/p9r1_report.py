"""Preliminary design P9 run again with P9b's main-gear stowage (PD-28, PD-29): Gate A's values on r1, the summary
record and the report revision. P9's own report (docs/validation/2026-11-28_task12_pd_p9.md) is kept as it was.

Not yet Fable-reviewed (rulings PD-22, PD-25 and PD-28).

    python -m prelim.p9r1_report gatea   --out runs/task12/pd/2026-11-29/p9b/gatea
    python -m prelim.p9r1_report summary --out runs/task12/pd/2026-11-29/p9b/summary
    python -m prelim.p9r1_report report  --out runs/task12/pd/2026-11-29/p9b/summary --report docs/validation/2026-11-29_task12_pd_p9_r1.md

`gatea` reads Gate A's items A1 to A12 on r1 with the code of the Gate A re-check (postprocess/task12_gateA_recheck.py,
its paths pointed at r1's records); the verdicts of that file are a reviewer's and are not carried over. `summary`
reads every record of the re-run, judges P9's four acceptance rows by the spec's rules and writes summary.json;
`report` writes the report from it. Every number in the report is read from the records.
"""
import argparse
import json
import time
from pathlib import Path

from prelim import p9_r1 as p9
from prelim import p9_report as p9r
from prelim import p9b_gear as gb

REPO = p9.REPO
REVIEW = gb.REVIEW
P9B = REPO / "runs/task12/pd/2026-11-29/p9b"
CHECKS = P9B / "checks"
RECORDS = {"study": gb.STUDY, "pass0": P9B / "pass0/inputs.json", "reruns": P9B / "reruns/reruns.json",
           "robustness": P9B / "robustness/robustness.json", "built": P9B / "built/built.json",
           "cd0": P9B / "cd0/cd0.json", "p8": P9B / "p8_r1/p8.json", "compliance": CHECKS / "compliance.json",
           "vn": CHECKS / "vn.json", "stage3": CHECKS / "perf.json", "gatea": P9B / "gatea/gateA.json"}


def rel(path):
    return str(Path(path).relative_to(REPO))


def passes():
    """The sizing passes in order and the last one, which holds r1."""
    ps = sorted(P9B.glob("pass[1-9]/pass.json"))
    return ps, ps[-1]


def r1_design():
    return REPO / p9.load(passes()[1])["sizing"]["record"]


# ---- Gate A's values on r1 ----------------------------------------------------------------------------------------
def note_on_r1(item_id, note, d):
    """The note of a Gate A item as it stands on r1 (Gate C review, N-8 and E-5). The notes of the Gate A re-check
    were written at Gate B about the W/S 13, A 8 baseline of 2026-11-27. A6's is not true of r1 (its ceiling is read
    on the 35,000 ft table, not above a 30,000 ft top), so it is written again from r1's record d; any other note is
    kept and labelled as Gate B's."""
    if item_id == "A6":
        p = d["performance"]
        return (f"On r1 the ceiling row value {p['service_ceiling_ft']:,.0f} ft is Stage 1's, read on the engine table that "
                f"reaches {p['engine_table_top_ft']:,.0f} ft (P0); service_ceiling_above_table_top is "
                f"{json.dumps(p['service_ceiling_above_table_top'])}. Gate B's note on this item (a ceiling read above a "
                "30,000 ft table top, ruling B-9c) was about the baseline of 2026-11-27 and does not apply to r1.")
    return f"Gate B's note, about the baseline of 2026-11-27 and not judged again on r1: {note}" if note else note


def gate_a(design):
    """Items A1 to A12 read on r1 by the Gate A re-check's own code. Its status and review verdicts belong to the
    Gate B review of r0 and are replaced by 'values on r1; verdict for the reviewer'; A8 reads no pytest record."""
    from postprocess import task12_gateA_recheck as ga
    base = rel(design.parent) + "/"
    old = {k: getattr(ga, k) for k in ("BASE", "DESIGN", "INFO", "LEDGER", "CELL", "COMPLIANCE", "PYTEST")}
    ga.BASE = base
    ga.DESIGN, ga.LEDGER = base + "design_pusher.json", base + "ledger.yaml"
    ga.INFO, ga.CELL = rel(RECORDS["robustness"].parent / "info_gap.json"), base + "robust_candidate.json"
    ga.COMPLIANCE, ga.PYTEST = rel(RECORDS["compliance"]), "runs/none/pytest_summary.json"
    try:
        items = []
        for i, item, _, _, records, f, note in ga.ITEMS:
            try:
                values, error = f(), None
            except (AssertionError, KeyError, IndexError, StopIteration) as e:
                values, error = [], f"{type(e).__name__}: {e}"
            items.append({"id": i, "item": item, "status": "values on r1; verdict for the reviewer", "values": values,
                          "read_error": error, "note": note_on_r1(i, note, p9.load(design))})
    finally:
        for k, v in old.items():
            setattr(ga, k, v)
    return {"design": base, "items": items}


def cmd_gatea(out, log):
    t0 = time.time()
    own, inputs = p9.start(out, "gatea")
    res = {"inputs": dict(inputs, command="python -m prelim.p9r1_report gatea", review=REVIEW), **gate_a(r1_design())}
    p9.finish(out, own, res, "gateA.json", t0)
    log(f"gate A values on r1 written ({time.time() - t0:.0f} s)")


# ---- acceptance -----------------------------------------------------------------------------------------------------
def acceptance(rob, comp, tbl):
    hh = rob["info_gap"]["h_hat"]
    rows = [{"row": 1, "what": "R5 guarantee horizon and R7 horizon each at least 1 on r1 (spec 7.4)",
             "value": {"R5_guarantee": hh["R5_guarantee"], "R7": hh["R7"]}, "threshold": 1.0,
             "verdict": "pass" if min(hh["R5_guarantee"], hh["R7"]) >= 1.0 else "fail"}]
    failed = [r["requirement"] for r in comp["rows"] if r["verdict"] == "fail"]
    rows.append({"row": 2, "what": "no compliance row fails", "value": {"failed": failed, "rows": len(comp["rows"]),
                 "not_tested": sum(r["verdict"] == "not tested" for r in comp["rows"])},
                 "verdict": "pass" if not failed else "fail"})
    rows.append({"row": 3, "what": "r1 minus r0 field by field with the finding that caused each change",
                 "value": {"fields": len(tbl)}, "verdict": "tabulated"})
    sd = rob["step_doubling"]
    changes = {k: v.get("W0_change_relative") for k, v in sd.items() if isinstance(v, dict)}
    ok = all(v is not None and abs(v) < p9.TOL_STEP_W0 for v in changes.values())
    rows.append({"row": 4, "what": "step doubling changes W0 by less than 0.5 %", "value": changes,
                 "threshold": p9.TOL_STEP_W0, "verdict": "pass" if ok else "fail"})
    return rows


def cmd_summary(out, log):
    t0 = time.time()
    own, inputs = p9.start(out, "summary")
    ps, last = passes()
    R = {k: p9.load(v) for k, v in RECORDS.items()}
    built = R["built"]
    diaglike = {"r0_built": built["r0_built"], "r0_built_with_findings": built["r0_built_with_findings"],
                "lightest_8h": {"nominal": built["r1_built"]}}
    tbl = p9r.table(diaglike, built["one_at_a_time"])
    res = {"inputs": dict(inputs, command="python -m prelim.p9r1_report summary", review=REVIEW,
                          records=dict({k: rel(v) for k, v in RECORDS.items()}, passes=[rel(p) for p in ps])),
           "table": tbl, "acceptance": acceptance(R["robustness"], R["compliance"], tbl)}
    res["stopped"] = any(a["row"] in (1, 2) and a["verdict"] == "fail" for a in res["acceptance"])
    p9.finish(out, own, res, "summary.json", t0)
    log("acceptance: " + "; ".join(f"{a['row']} {a['verdict']}" for a in res["acceptance"]))


# ---- the report ---------------------------------------------------------------------------------------------------
f = p9r.f


def report_text(summary_path):
    s = p9.load(summary_path)
    R = {k: p9.load(REPO / v) for k, v in s["inputs"]["records"].items() if k != "passes"}
    ps = [p9.load(REPO / p) for p in s["inputs"]["records"]["passes"]]
    last = ps[-1]
    d1 = p9.load(REPO / last["sizing"]["record"])
    row1 = p9.load((REPO / last["sizing"]["record"]).parent / "robust_candidate.json")
    r0d = p9.load(p9.R0 / "design_pusher.json")
    r0row = p9.load(p9.R0 / "robust_candidate.json")
    r0ig = p9.load(p9r.R0_INFO)
    rob, rr, built, cd0 = R["robustness"], R["reruns"], R["built"], R["cd0"]
    hh = rob["info_gap"]["h_hat"]
    acc = {a["row"]: a for a in s["acceptance"]}
    W = []
    w = W.append
    w("# Task 12 preliminary design P9, run again with P9b's main-gear stowage: closing re-record r1 and robustness")
    w("")
    w(f"**{REVIEW}.** Run on Opus 5.5 under owner ruling PD-28 (`docs/specs/00_decisions.md` section 9). Fable reviews it "
      "with P5, P7, P8, P9 and P9b before P10 and Gate C.")
    w("")
    w(f"Generated by `python -m prelim.p9r1_report report` from `{rel(summary_path)}` and the records it names. Every number "
      "below is read from them. This is a revision of P9's report: `docs/validation/2026-11-28_task12_pd_p9.md` (P9 with "
      "PD-27's sponson, acceptance 1 failed) is kept as it was. The stowage is PD-29's "
      f"(`docs/validation/2026-11-29_task12_pd_p9b.md`); r1's ledger is `data/task12/ledger_r1b.yaml`.")
    w("")
    w("## In short")
    w("")
    w(f"- **r1 exists.** Sized as r0 was (ruling B-2b: W/S 13, A 8, 450 shp, h_T {p9.H_T:g}, seed {rob['inputs']['seed']}, "
      f"{rob['inputs']['n_samples']} samples) in {len(ps)} passes: L_sized {f(row1['L_sized_h'], '.4f')} h, W0 "
      f"{f(d1['W0_lb'], ',.1f')} lb (r0: {f(r0row['L_sized_h'], '.3f')} h, {f(r0d['W0_lb'], ',.1f')} lb).")
    w(f"- Acceptance: " + "; ".join(f"{a['row']} **{a['verdict']}**" for a in s["acceptance"]) + ".")
    w(f"- R5 guarantee horizon **{f(hh['R5_guarantee'], '.4f')}**, R7 **{f(hh['R7'], '.4f')}** (r0: "
      f"{f(r0ig['h_hat']['R5_guarantee']['h_hat'], '.4f')}, {f(r0ig['h_hat']['R7']['h_hat'], '.4f')}); the guarantee is above 1 "
      f"by {f(hh['R5_guarantee'] - 1.0, '.4f')}, R7 by {f(hh['R7'] - 1.0, '.4f')}. Labelled sensitivity (not a band): with the "
      "parasite drag held 10 % higher the R5 guarantee is " + f(cd0['cases']['plus_10_percent']['h_hat']['R5_guarantee'], '.4f')
      + ", 10 % lower " + f(cd0['cases']['minus_10_percent']['h_hat']['R5_guarantee'], '.4f') + " (section 5).")
    p4_ = rr["p4"]
    lit = [k for k in ("overturn",) if p4_["rows"].get(k) == "fail"]
    g4 = rr["p3"]["gates"]["4"]
    w(f"- Two re-run rows fail on r1 by the margin of PD-26's convergence tolerance, and are reported, not tuned: P3's gate 4 "
      f"(least clearance of the main-wheel boxes {f(min(v['clearance_in'] for k, v in g4['boxes'].items() if k.startswith('main_gear_')), '.4f')} in "
      f"against P3's 1.0 in; the sponson is the converged length, measured on r1 itself "
      f"{f(ps[-1]['values']['sponson_length_factor'], '.4f')} against {f(ps[-1]['comparison']['sponson_length_factor']['used'], '.4f')} "
      f"used) and P4's overturn row ({f(p4_['envelope']['payload_on']['overturn_max_deg'], '.4f')} deg against 63; the track factor "
      f"measured on r1 {f(ps[-1]['values']['main_gear_half_track_factor'], '.5f')} against "
      f"{f(ps[-1]['comparison']['main_gear_half_track_factor']['used'], '.5f')} used)." if lit or g4["verdict"] == "fail" else
      "- P3's gate 4 and P4's overturn row pass on r1.")
    w("")
    w("## 1. Acceptance rows (spec P9)")
    w("")
    w("| # | Row | Result | Verdict |")
    w("|---|---|---|---|")
    w(f"| 1 | {acc[1]['what']} | R5 guarantee {f(hh['R5_guarantee'], '.4f')}, R7 {f(hh['R7'], '.4f')} | **{acc[1]['verdict']}** |")
    w(f"| 2 | {acc[2]['what']} | {len(acc[2]['value']['failed'])} of {acc[2]['value']['rows']} fail"
      + (f" ({'; '.join(acc[2]['value']['failed'])})" if acc[2]['value']['failed'] else "")
      + f"; {acc[2]['value']['not_tested']} not tested | **{acc[2]['verdict']}** |")
    w(f"| 3 | {acc[3]['what']} | {acc[3]['value']['fields']} fields (section 6) | **{acc[3]['verdict']}** |")
    w(f"| 4 | {acc[4]['what']} | " + ", ".join(f"{k} {f(100 * v, '+.3f')} %" for k, v in acc[4]["value"].items() if v is not None)
      + f" | **{acc[4]['verdict']}** |")
    w("")
    # ---- headline numbers
    p4 = rr["p4"]
    b1 = built["r1_built"]
    w("## 2. r1 against r0, the main numbers")
    w("")
    p4r0 = p9.load(REPO / "runs/task12/pd/2026-11-27/p4/p4.json")["as_arranged"]["row1"]["gear_up/empty_weight_x1"]
    p4b = p9.load(p9.P4B_RECORD)
    bal0 = p4b["candidates"][p4b["selection"]["chosen"]]["measures"]["payload_off"]["ballast_every_loading_lb"]
    w("| | r0 | r1 |")
    w("|---|---|---|")
    w(f"| W0 (lb) | {f(r0d['W0_lb'], ',.1f')} | {f(d1['W0_lb'], ',.1f')} |")
    w(f"| fuel (lb) | {f(r0d['fuel_lb'], ',.1f')} | {f(d1['fuel_lb'], ',.1f')} |")
    w(f"| empty weight (lb) | {f(r0d['We_lb'], ',.1f')} | {f(d1['We_lb'], ',.1f')} |")
    w(f"| L_sized (h) | {f(r0row['L_sized_h'], '.3f')} | {f(row1['L_sized_h'], '.3f')} |")
    w(f"| span (ft) | {f(r0d['wing']['span'], '.2f')} | {f(d1['wing']['span'], '.2f')} |")
    w(f"| R5 guarantee / R7 horizon | {f(r0ig['h_hat']['R5_guarantee']['h_hat'], '.4f')} / {f(r0ig['h_hat']['R7']['h_hat'], '.4f')} | "
      f"{f(hh['R5_guarantee'], '.4f')} / {f(hh['R7'], '.4f')} |")
    w(f"| power margin | {f(1 - max(r0d['power_required_hp'].values()) / r0d['bhp_sl'], '.4f')} | "
      f"{f(1 - max(d1['power_required_hp'].values()) / d1['bhp_sl'], '.4f')} |")
    w(f"| service ceiling (ft) | {f(r0d['performance']['service_ceiling_ft'], ',.0f')} | {f(d1['performance']['service_ceiling_ft'], ',.0f')} |")
    w(f"| static margin full / empty, Stage 1's layout | {f(r0d['layout']['sm_full'], '.4f')} / {f(r0d['layout']['sm_empty'], '.4f')} | "
      f"{f(d1['layout']['sm_full'], '.4f')} / {f(d1['layout']['sm_empty'], '.4f')} |")
    w(f"| static margin full / empty, P4's route | {f(p4r0['sm_full'], '.4f')} / {f(p4r0['sm_empty'], '.4f')} (P4, r0 as arranged) | "
      f"{f(p4['static_margin']['full'], '.4f')} / {f(p4['static_margin']['empty'], '.4f')} |")
    w(f"| payload-off ballast (lb), P4b's rule | {f(bal0, '.0f')} (P4b, PD-21 layout at r0's sizes) | {f(p4['ballast']['ballast_every_loading_lb'], '.0f')} |")
    gt = d1["layout"]["gear_track"]
    w(f"| sponson length x width x depth (ft) | {f(r0d['layout']['gear_track']['sponson_length_ft'], '.2f')} x "
      f"{f(r0d['layout']['gear_track']['sponson_depth_ft'], '.2f')} x {f(r0d['layout']['gear_track']['sponson_depth_ft'], '.2f')} | "
      f"{f(gt['sponson_length_ft'], '.2f')} x {f(gt['sponson_width_ft'], '.2f')} x {f(gt['sponson_depth_ft'], '.2f')} |")
    w(f"| main gear length (in) | {f(r0d['gear_length_in'], '.2f')} | {f(d1['gear_length_in'], '.2f')} |")
    w("")
    # ---- passes
    w("## 3. The passes (PD-26 item 2)")
    w("")
    w("| Pass | L_sized (h) | W0 (lb) | corner iterations | entries measured on the design that changed beyond tolerance |")
    w("|---|---|---|---|---|")
    for i, p in enumerate(ps, 1):
        changed = [k for k, r in p.get("comparison", {}).items() if not r["within"]]
        w(f"| {i} | {f(p['sizing']['design']['L_sized_h'], '.4f')} | {f(p['sizing']['design']['W0_lb'], ',.1f')} | "
          f"{len(p['sizing']['iterations'])} | {', '.join(changed) or 'none (converged)'} |")
    w("")
    if not last.get("inputs_unchanged"):
        w(f"**The last pass did not converge** (PD-26 item 2 allows {p9.MAX_PASSES}): measured on r1, "
          + "; ".join(f"`{k}` {f(r['measured'], '.5g')} against {f(r['used'], '.5g')} used ({f(r['difference'], '+.4g')}, "
                      f"tolerance {f(r['tolerance'], 'g')})" for k, r in last["comparison"].items() if not r["within"])
          + ". r1 is the last pass's design; every check below is made on it.")
        w("")
    # ---- robustness
    w("## 4. Robustness on r1")
    w("")
    m = rob["modes"]
    w(f"Record `{s['inputs']['records']['robustness']}` (full info-gap study `{rob['info_gap']['file']}`, "
      f"{rob['inputs']['processes']} processes, seed {rob['inputs']['seed']}, {rob['inputs']['n_samples']} samples).")
    w("")
    w("| Horizon | r1 | r0 |")
    w("|---|---|---|")
    for k, v in hh.items():
        w(f"| {k} | {f(v, '.4f')} | {f(r0ig['h_hat'][k]['h_hat'], '.4f') if k in r0ig['h_hat'] else '-'} |")
    w("")
    w(f"Mode scans: endurance h_hat {f(m['endurance']['h_hat'], '.4f')}, cliff h_hat {f(m['cliff']['h_hat'], '.4f')} (binding: {m['binding_mode']}).")
    w("")
    sd = rob["step_doubling"]
    w("Step doubling (NR-13; acceptance 4):")
    w("")
    w("| Case | W0 as run (lb) | W0 doubled (lb) | change |")
    w("|---|---|---|---|")
    for k, v in sd.items():
        if isinstance(v, dict) and v.get("closed"):
            w(f"| {k} | {f(v['W0_as_run_lb'], ',.2f')} | {f(v['W0_x2_lb'], ',.2f')} | {f(100 * v['W0_change_relative'], '+.3f')} % |")
    w("")
    # ---- sensitivities
    w("## 5. Sensitivities (labelled; not bands, not applied)")
    w("")
    w("| Case | " + " | ".join(hh) + " |")
    w("|---|" + "---|" * len(hh))
    w("| r1 as recorded | " + " | ".join(f(v, '.4f') for v in hh.values()) + " |")
    for tag, c in cd0["cases"].items():
        w(f"| CD0 x {c['cd0_factor']:g} (leakage_fraction {f(c['leakage_fraction'], '.4f')}) | " + " | ".join(f(c["h_hat"][k], '.4f') for k in hh) + " |")
    w("")
    fp = built["faired_peak"]
    w(f"Faired-peak section C_L,max {fp['section_cl_max']:g} (P2, by eye) on r1 as built: W0 {f(fp['built']['W0_lb'], ',.1f')} lb "
      f"(r1 {f(b1['W0_lb'], ',.1f')}), hours on station {f(fp['built']['hours_on_station'], '.3f')} (r1 {f(b1['hours_on_station'], '.3f')}), "
      f"take-off {f(fp['built']['takeoff_ft'], ',.0f')} ft (r1 {f(b1['takeoff_ft'], ',.0f')})"
      + (f"; hours at r1's worst endurance point at h = 1: {f(fp['worst_points']['h1']['hours'], '.3f')} against "
         f"{f(fp['worst_points_as_r1']['h1']['hours'], '.3f')}" if fp.get("worst_points") else "") + ".")
    w("")
    # ---- the table
    w("## 6. r1 minus r0, field by field (acceptance 3)")
    w("")
    w("Columns: r0 as built (its record rebuilt), r0 as built with every finding and PD-29's stowage (no re-size, PD-26 item 8), "
      "and r1. 'Caused by': every finding group that alone moves the field on r0 as built by more than a part in a million "
      "(a field that follows W0 moves with every group that moves W0); the last column adds the re-size.")
    w("")
    w("| Field | Unit | r0 | r0 with findings | change by the findings | r1 | change by the re-size | caused by |")
    w("|---|---|---|---|---|---|---|---|")
    for r in s["table"]:
        w(f"| {r['label']} | {r['unit']} | {f(r['r0'], '.5g')} | {f(r['r0_with_findings'], '.5g')} | {f(r['findings_change'], '+.4g')} | "
          f"{f(r['lightest_8h'], '.5g')} | {f(r['resize_change'], '+.4g')} | {', '.join(r['caused_by']) or 'none'} |")
    w("")
    w("Each finding group alone on r0 as built:")
    w("")
    w("| Group | W0 (lb) | hours on station | CD0 at 20,000 ft | ceiling (ft) |")
    w("|---|---|---|---|---|")
    for g, o in built["one_at_a_time"].items():
        w(f"| {g} | {f(o['W0_lb'], ',.1f')} | {f(o['hours_on_station'], '.3f')} | {f(o['CD0']['mission_altitude'], '.5f')} | "
          f"{f(o['service_ceiling_ft'], ',.0f')} |")
    w("")
    # ---- checks on r1
    comp = R["compliance"]
    w("## 7. The checks of Gate B repeated on r1")
    w("")
    w(f"- **Compliance table** (`{s['inputs']['records']['compliance']}`, measurement/stage1_compliance.py): "
      f"{sum(r['verdict'] == 'pass' for r in comp['rows'])} pass, {sum(r['verdict'] == 'fail' for r in comp['rows'])} fail, "
      f"{sum(r['verdict'] == 'not tested' for r in comp['rows'])} not tested of {len(comp['rows'])}.")
    w("")
    w("| Requirement | Value | Limit | Verdict |")
    w("|---|---|---|---|")
    for r in comp["rows"]:
        w(f"| {r['requirement']} | {f(r['value'], '.5g') if not isinstance(r['value'], str) else r['value']} | "
          f"{f(r['limit'], '.5g') if not isinstance(r['limit'], (str, type(None))) else (r['limit'] or '-')} | {r['verdict']} |")
    w("")
    vn = R["vn"]
    w(f"- **V-n check** (`{s['inputs']['records']['vn']}`, measurement/vn_check.py): worst relative reproduction error "
      f"{f(vn['worst_relative_reproduction_error'], '.3g')}.")
    st3 = R["stage3"]
    w(f"- **Stage 3 rows** (`{s['inputs']['records']['stage3']}`, measurement/stage3_perf.py): "
      + ", ".join(f"{k} {v}" for k, v in st3["summary"].items()) + " (outside: "
      + ", ".join(f"{r['id']} {f(100 * r['deviation'], '+.1f')} %" for r in st3["rows"] if r["verdict"] == "outside")
      + "; Gate B's W/S 13, A 8 record `runs/task12/stage3/2026-11-27/m250_ws13a8_measure/perf.json` had take-off power, the "
      "first-estimate W0 and CD0 outside).")
    ga = R["gatea"]
    w(f"- **Gate A re-check** (`{s['inputs']['records']['gatea']}`): the values of items A1 to A12 read on r1 by "
      "postprocess/task12_gateA_recheck.py; the verdicts are a reviewer's and are left to the Gate C review. Read errors: "
      + (", ".join(f"{x['id']} ({x['read_error']})" for x in ga["items"] if x["read_error"]) or "none") + ".")
    w("")
    # ---- re-runs
    w("## 8. P3, P4, P5, P7 and P8 re-run on r1")
    w("")
    g3 = rr["p3"]["gates"]
    w(f"- **P3's gates on r1's loft:** " + ", ".join(
        f"gate {k} {g3[k].get('verdict_against_r1_build_up', g3[k]['verdict']) if k == '3' else g3[k]['verdict']}" for k in sorted(g3, key=int))
      + (f" (gate 3 against r1's build-up fails for {', '.join(g3['3']['failing_against_r1_build_up'])})" if g3["3"]["failing_against_r1_build_up"] else "") + "."
      # review 2026-11-30, F-4: the two comparisons of gate 3 are named, with the record's own verdict against Stage 1's areas
      + (" Gate 3 here is the loft against r1's drag build-up, which carries the loft's factors (a check that the passes "
         f"converged; Gate C item C2). P3's own gate 3, the loft against Stage 1's (7.11)/(7.12) areas, is {g3['3']['verdict']} on r1"
         + (" for " + ", ".join(f"{k} ({f(100 * g3['3']['components'][k]['loft_over_stage1'], '+.1f')} %)" for k in g3["3"]["failing"])
            if g3["3"]["failing"] else "") + "." if "verdict_against_r1_build_up" in g3["3"] else ""))
    w(f"- **P4's route on r1:** wing leading edge {f(p4['x_le_p4_ft'], '.3f')} ft against Stage 1's {f(p4['x_le_stage1_ft'], '.3f')} ft; "
      f"static margin full {f(p4['static_margin']['full'], '.4f')}, empty {f(p4['static_margin']['empty'], '.4f')}; extension the tails "
      f"need {f(p4['extension_needed_ft'], '.3f')} ft against {f(p4['extension_used_ft'], '.3f')} ft used; Multhopp over (16.22) "
      f"{f(p4['multhopp_over_16_22'], '.4f')}; ballast for payload off {f(p4['ballast']['ballast_every_loading_lb'], '.0f')} lb; rows: "
      + ", ".join(f"{k} {v}" for k, v in p4["rows"].items()) + ".")
    w(f"- **P5 on r1:** " + ", ".join(f"row {a['row']} {a['verdict']}" for a in rr["p5"]["acceptance"])
      + f"; row 4 (second text's gust speeds) largest load factor at V_C/V_D {f(rr['p5']['row4']['cases']['cs23_speeds']['largest_up_V_C_V_D'], '.3f')}, "
      "reported, no verdict (O-2).")
    w(f"- **P7 on r1:** spar {f(rr['p7']['row5']['spar_lb'], '.2f')} lb ({f(100 * rr['p7']['row5']['share'], '.1f')} % of r1's wing); "
      + ", ".join(f"row {a['row']} {a['verdict']}" for a in rr["p7"]["acceptance"]) + ".")
    p8 = R["p8"]
    w(f"- **P8 regenerated on r1** (`{s['inputs']['records']['p8']}`): " + ", ".join(f"row {a['row']} {a['verdict']}" for a in p8["acceptance"])
      + "; the requirement text is `" + rel(REPO / s['inputs']['records']['p8']).replace('p8.json', 'requirement_r1.md') + "`.")
    w("")
    w("## 9. Decisions and assumptions")
    w("")
    w("- PD-28 (owner ruling): rework the gear stowage first; Opus 5.5, not yet Fable-reviewed. PD-29: the re-shaped sponson "
      "(supersedes PD-27) and the half track by the overturn rule at P4's positions. PD-26: how the findings enter r1 "
      "(unchanged, with P9b's entries in place of PD-27's scale).")
    w(f"- The info-gap study uses {p9.STUDY_PROCESSES} processes; each job carries its own seed.")
    w("")
    w("## 10. What this does not show")
    w("")
    w("- No 3D flow solution, no structure beyond the spar, no control law, no maker's engine or propeller data (spec 4).")
    w("- The sponson's structure, doors and retraction mechanism are not designed; the weight is Stage 1's per-area route.")
    w(f"- {REVIEW}.")
    return "\n".join(W) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=("gatea", "summary", "report"))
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
    {"gatea": lambda: cmd_gatea(out, log), "summary": lambda: cmd_summary(out, log)}[a.command]()


if __name__ == "__main__":
    main()
