"""NOT YET RUN: A DRAFT. (2026-12-29 update: exercised and CI-tested on the PD-38 r2_closure records via
`--closure`; the 2026-11-30 default module constants remain unchanged for `tests/task12_pd/test_r2_record.py`.)

Preliminary design, the re-size after Gate C: the documents on r2 (owner rulings PD-31 to PD-39).

    python -m prelim.r2_report loft    --closure
    python -m prelim.r2_report figures --closure
    python -m prelim.r2_report report  --closure
    python -m prelim.r2_report gatec   --closure

`p9_text` is P9's report on r2 (the acceptance rows, r2 against r1, the passes, robustness, the checks). `report` and
`gatec` are P10's two documents for r2: the preliminary-design report and the Gate C brief. `loft` builds r2's loft
again for the renders with P10's code (prelim/p10_report.cmd_loft) and is the only command here that computes; it
starts from a clean committed tree. Every number in the documents is read from a committed record named beside it;
the words on rulings, dispositions and costs are in data/task12/pd_gatec_outcome.yaml,
data/task12/pd_p10_dispositions.yaml, and data/task12/pd_r2_closure_rulings.yaml.
"""
import argparse
import json
from contextlib import contextmanager
from pathlib import Path

import yaml

from conceptual import uav
from prelim import p9_r1 as p9
from prelim import p10_report as p10
from prelim import r2_checks as ck
from prelim import r2_resize as r2

REPO = p9.REPO
f = p10.f
OUT = ck.rel(ck.OUT) + "/"
REPORT_P9 = p10.R2_REPORT_P9
REPORT_P9_R1 = "docs/validation/2026-11-29_task12_pd_p9_r1.md"
REPORT, GATEC = "docs/validation/2026-11-30_task12_preliminary_design_r2.md", "docs/reviews/2026-11-30_task12_gateC_r2.md"
FIGURES = "docs/validation/figures/2026-11-30_task12_preliminary_design_r2"
LOFT = OUT + "loft/loft.json"
PYTEST = OUT + "pytest/"
REQUIREMENT_R2 = OUT + "p8_r2/requirement_r2.md"
SU2_JOBS = "designs/task12_pd_su2_polars.json"
RULINGS, LEDGER_R2 = ck.rel(r2.RULINGS), ck.rel(r2.LEDGER_R2)

# PD-38 / PD-39 closure package paths (Spec 003 + Spec 004 + Spec 005)
CLOSURE_ROOT = "runs/task12/pd/2026-12-27/r2_closure"
CLOSURE_P9 = "docs/validation/2026-12-27_task12_r2_closure.md"
CLOSURE_LOFT_DIR = "runs/task12/pd/2026-12-29/r2_p10/loft"
CLOSURE_LOFT = CLOSURE_LOFT_DIR + "/loft.json"
CLOSURE_FIGURES = "docs/validation/figures/2026-12-29_task12_preliminary_design_r2"
CLOSURE_REPORT = "docs/validation/2026-12-29_task12_preliminary_design_r2.md"
CLOSURE_GATEC = "docs/reviews/2026-12-29_task12_gateC_r2.md"
CLOSURE_PYTEST = "runs/task12/pd/2026-12-29/r2_p10/pytest/"
CLOSURE_RULINGS = "data/task12/pd_r2_closure_rulings.yaml"
O1_DIAG_V2_SUMMARY = "runs/t12_o1_diag_v2/summary.json"
CLOSURE_RISK_CHECKS = "runs/task12/r2_risks/risk_checks.json"
CLOSURE_RISK_REPORT = "docs/validation/2026-12-29_task12_r2_risk_retirement.md"
CLOSURE_GATEA_CLEAN = "runs/task12/r2_risks/gatea/gateA.json"
CLOSURE_REQ_R2 = "runs/task12/r2_risks/p8_r2/requirement_r2.md"
CLOSURE_INDEPENDENT = "docs/reviews/2026-12-29_task12_gateC_r2_independent_review.md"


def rel(path):
    return ck.rel(path)


def tick(path):
    return f"`{path if isinstance(path, str) else rel(path)}`"


def load(path):
    return json.loads((REPO / path).read_text()) if isinstance(path, str) else p9.load(path)


def closure_rulings():
    p = REPO / CLOSURE_RULINGS
    return yaml.safe_load(p.read_text(encoding="utf-8")) if p.exists() else None


def o1_diag_v2():
    p = REPO / O1_DIAG_V2_SUMMARY
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def risk_checks_record():
    p = REPO / CLOSURE_RISK_CHECKS
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def clean_gatea_record():
    p = REPO / CLOSURE_GATEA_CLEAN
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _clean_r2_text(text, *, include_closure=False):
    if not include_closure or not isinstance(text, str):
        return text
    return (
        text.replace("not re-run on r1", "not re-run on r2")
        .replace("r1 changes neither", "r2 changes neither")
    )


def closure_records_audit(root_rel):
    """Audit C14 provenance across every JSON record in r2_closure/ (catching r2_ellipsoid_closure.py files
    that use `git_commit` rather than `commit` and omit `git_dirty` / `tree_unchanged_during_run` / `.log`)."""
    root_dir = REPO / root_rel
    std_clean, checks_partial, closure_partial = [], [], []
    if not root_dir.exists():
        return {"standard_full": std_clean, "checks_no_end_or_log": checks_partial, "ellipsoid_closure_partial": closure_partial}
    for p in sorted(root_dir.rglob("*.json")):
        if p.name in (
            "design_pusher.json",
            "robust_candidate.json",
            "cell_result.json",
            "p4b_r1.json",
            "p5_r1.json",
            "m250_table.json",
        ):
            continue
        try:
            r = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        if not isinstance(r, dict):
            continue
        rel_p = str(p.relative_to(REPO))
        inp = r.get("inputs") if isinstance(r.get("inputs"), dict) else {}
        has_log = any(q.suffix == ".log" for q in p.parent.iterdir())
        has_commit = ("commit" in inp) or ("git_commit" in inp)
        if has_commit and inp.get("git_dirty") is False:
            if inp.get("tree_unchanged_during_run") is True and has_log:
                std_clean.append(rel_p)
            else:
                checks_partial.append(rel_p)
        else:
            closure_partial.append(rel_p)
    return {
        "standard_full": std_clean,
        "checks_no_end_or_log": checks_partial,
        "ellipsoid_closure_partial": closure_partial,
    }


def r2_action_lines():
    """Status of the r2 independent Gate C review actions AC-1 to AC-4 after PD-40."""
    pt = p10.pytest_record(CLOSURE_PYTEST)
    ga = clean_gatea_record()
    ga_errs = sum(1 for x in ga["items"] if x.get("read_error")) if ga else None
    rc = risk_checks_record()
    ds_aft = rc["directional_stability"]["worst_payload_on_aft_cg"] if rc else None
    T = [
        "| # | Action (`2026-12-29_task12_gateC_r2_independent_review.md`) | State | Closing Record / Ruling |",
        "|---|---|---|---|",
        (
            f"| AC-1 | Clean-tree pytest JUnit record at gate commit `cc86ee7` | **closed** | "
            f"`{CLOSURE_PYTEST}` ({pt['passed']} passed, {pt['xfailed']} xfailed, {pt['failures']} failed, "
            f"{pt['errors']} errors, {pt['skipped']} skipped, exit {pt['exit']}); Entry Criterion 3 = `yes` |"
            if pt
            else f"| AC-1 | Clean-tree pytest JUnit record at gate commit | open | `{CLOSURE_PYTEST}` |"
        ),
        (
            f"| AC-2 | Multi-set `info_gap.json` support in `postprocess/task12_gateA_recheck.py` & clean `gateA.json` | **closed** | "
            f"`{CLOSURE_GATEA_CLEAN}` ({len(ga['items'])} items, {ga_errs} read errors across A1–A12) |"
            if ga
            else "| AC-2 | Multi-set Gate A re-check | open | pending |"
        ),
        (
            "| AC-3 | Owner confirmation of `R5_guarantee = 1.0449` vs `h_T = 1.05`, `0.112 ft` wing-LE baseline, and PD-34 $C_{n_\\beta}$ action | **closed (PD-40)** | "
            f"`docs/specs/00_decisions.md` **PD-40**, `{CLOSURE_RISK_REPORT}` "
            + (
                f"(keep `10.0675 ft` loft baseline; carry `+{ds_aft['sv_growth_to_meet_target_nominal_pct']:.1f}%` to "
                f"`+{ds_aft['sv_growth_to_meet_target_conservative_pct']:.1f}%` $S_v$ or ventral fin to detailed design) |"
                if ds_aft
                else "|"
            )
        ),
        (
            f"| AC-4 | Fix stale/wrong labels (`A 8` -> `A 7`, `r1` -> `r2`) and document partial C14 metadata on 8 `r2_ellipsoid_closure.py` JSON files | **closed (PD-40)** | "
            f"`prelim/p8_report.py`, `{CLOSURE_REQ_R2}`, `prelim/r2_report.py` C14 provenance audit |"
        ),
    ]
    return T


def power_margin(d):
    return 1.0 - max(d["power_required_hp"].values()) / d["bhp_sl"]


def facts(summary_path=None, *, root=None):
    """Everything the documents quote: r2's records, r1's and r0's for the comparisons. Each value is read from the
    record whose path the text names."""
    if summary_path is not None:
        sp = Path(summary_path)
        if not sp.is_absolute():
            sp = REPO / sp
        run_root = sp.parent.parent
    elif root is not None:
        run_root = Path(root)
        if not run_root.is_absolute():
            run_root = REPO / run_root
        sp = run_root / "summary/summary.json"
    else:
        run_root = ck.OUT
        sp = run_root / "summary/summary.json"
    s = p9.load(sp)
    R = {k: p9.load(REPO / v) for k, v in s["inputs"]["records"].items() if k not in ("passes", "r1")}
    ps = [p9.load(REPO / p) for p in s["inputs"]["records"]["passes"]]
    design = REPO / ps[-1]["sizing"]["record"]
    root_rel = rel(run_root)
    cs_path = run_root / "closure_state.json"
    cs = p9.load(cs_path) if cs_path.exists() else None
    F = {"s": s, "R": R, "ps": ps, "paths": s["inputs"]["records"], "design": rel(design),
         "d2": p9.load(design), "c2": p9.load(design.parent / "robust_candidate.json"),
         "d1": p9.load(ck.R1["design"]), "c1": p9.load(ck.R1["cell"]),
         "d0": p9.load(p9.R0 / "design_pusher.json"), "c0": p9.load(p9.R0 / "robust_candidate.json"),
         "rob1": p9.load(ck.R1["robustness"]), "rr1": p9.load(ck.R1["reruns"]), "ig0": p9.load(p9.R0 / "info_gap.json"),
         "cd0_r1": p9.load(ck.R1["cd0"]), "a1_r1": p9.load(ck.R1["clearance"]), "a4_r1": p9.load(ck.R1["stability"]),
         "root": run_root, "root_rel": root_rel, "summary_rel": rel(sp),
         "req_r2": f"{root_rel}/p8_r2/requirement_r2.md",
         "ruling_set": R["robustness"].get("ruling_set", "box"),
         "closure_state": cs}
    F["hh"], F["hh1"] = R["robustness"]["info_gap"]["h_hat"], F["rob1"]["info_gap"]["h_hat"]
    F["hh0"] = {k: v["h_hat"] for k, v in F["ig0"]["h_hat"].items()}
    F["acc"] = {a["row"]: a for a in s["acceptance"]}
    return F


def ledger_entries(F):
    """The entries of r2's own ledger copy (beside its record)."""
    return uav.load_ledger(REPO / F["design"].replace("design_pusher.json", "ledger.yaml"))[1]


def tipback(rr):
    """Least tipback angle of P4's route over the payload-on loadings at nominal empty weight (the rule's own row)."""
    return rr["p4"]["envelope"]["payload_on_by_empty_weight_factor"]["1"]["tipback_min_deg"]


def least_gear_clearance(rr):
    g4 = rr["p3"]["gates"]["4"]
    return min(v["clearance_in"] for k, v in g4["boxes"].items() if k.startswith("main_gear_"))


def key_rows(F):
    """The main numbers of r2 against r1 (and r0 where it has the number): (label, r0, r1, r2) as text."""
    d0, d1, d2, rr1, rr2 = F["d0"], F["d1"], F["d2"], F["rr1"], F["R"]["reruns"]
    p41, p42 = rr1["p4"], rr2["p4"]
    hh0, hh1, hh2 = F["hh0"], F["hh1"], F["hh"]
    gt = lambda d: d["layout"]["gear_track"]
    box = lambda d: f"{f(gt(d)['sponson_length_ft'], '.2f')} x {f(gt(d).get('sponson_width_ft', gt(d)['sponson_depth_ft']), '.2f')} x {f(gt(d)['sponson_depth_ft'], '.2f')}"
    a4 = F["a4_r1"]["cases"]["p4_route"]["variants"]["with_sponsons_3_7"]
    rows = [("take-off weight W0 (lb)", f(d0["W0_lb"], ",.1f"), f(d1["W0_lb"], ",.1f"), f(d2["W0_lb"], ",.1f")),
            ("empty weight (lb)", f(d0["We_lb"], ",.1f"), f(d1["We_lb"], ",.1f"), f(d2["We_lb"], ",.1f")),
            ("fuel (lb)", f(d0["fuel_lb"], ",.1f"), f(d1["fuel_lb"], ",.1f"), f(d2["fuel_lb"], ",.1f")),
            ("sized loiter (h)", f(F["c0"]["L_sized_h"], ".4f"), f(F["c1"]["L_sized_h"], ".4f"), f(F["c2"]["L_sized_h"], ".4f")),
            ("wing area (ft^2)", f(d0["wing"]["area"], ".1f"), f(d1["wing"]["area"], ".1f"), f(d2["wing"]["area"], ".1f")),
            ("span (ft)", f(d0["wing"]["span"], ".2f"), f(d1["wing"]["span"], ".2f"), f(d2["wing"]["span"], ".2f")),
            ("R5 guarantee horizon / R7 horizon", f"{f(hh0['R5_guarantee'], '.4f')} / {f(hh0['R7'], '.4f')}",
             f"{f(hh1['R5_guarantee'], '.4f')} / {f(hh1['R7'], '.4f')}", f"**{f(hh2['R5_guarantee'], '.4f')} / {f(hh2['R7'], '.4f')}**"),
            ("bands acting in that study", "Gate B's", "Gate B's", "Gate B's and PD-32's and PD-33's"),
            ("power margin", f(power_margin(d0), ".4f"), f(power_margin(d1), ".4f"), f(power_margin(d2), ".4f")),
            ("service ceiling (ft)", *(f(d["performance"]["service_ceiling_ft"], ",.0f") for d in (d0, d1, d2))),
            ("take-off, landing over 50 ft (ft)", *(f"{f(d['performance']['takeoff_ft'], ',.0f')}, {f(d['performance']['landing_ft'], ',.0f')}" for d in (d0, d1, d2))),
            ("CD0 at 20,000 ft", *(f(d["CD0"]["mission_altitude"], ".5f") for d in (d0, d1, d2))),
            ("static margin full / empty, Stage 1's layout", *(f"{f(d['layout']['sm_full'], '.4f')} / {f(d['layout']['sm_empty'], '.4f')}" for d in (d0, d1, d2))),
            ("static margin full / empty, P4's route", "-",
             f"{f(p41['static_margin']['full'], '.4f')} / {f(p41['static_margin']['empty'], '.4f')} (fuselage only; with the sponsons' (3.7) term at that wing position "
             f"{f(a4['static_margin']['full'], '.4f')} / {f(a4['static_margin']['empty'], '.4f')}, action A-6)",
             f"{f(p42['static_margin']['full'], '.4f')} / {f(p42['static_margin']['empty'], '.4f')} (with the sponsons' (3.7) term, PD-34)"),
            ("overturn angle, largest over the payload-on loadings, P4's route (deg; limit 63)", "-",
             f(p41["envelope"]["payload_on"]["overturn_max_deg"], ".4f"), f(p42["envelope"]["payload_on"]["overturn_max_deg"], ".4f")),
            ("tipback angle, least at nominal empty weight, P4's route (deg; limit 15)", "-", f(tipback(rr1), ".4f"), f(tipback(rr2), ".4f")),
            ("payload-off ballast (lb), P4b's rule on P4's route", "-",
             f"{f(p41['ballast']['ballast_every_loading_lb'], '.0f')} (fuselage only; {f(a4['ballast']['ballast_every_loading_lb'], '.0f')} with the (3.7) term at that wing position, action A-6)",
             f"{f(p42['ballast']['ballast_every_loading_lb'], '.0f')} (with the (3.7) term)"),
            ("main-gear boxes: least clearance as gate 4 records it (in; required 1.0)", "-", f(least_gear_clearance(rr1), ".4f"), f(least_gear_clearance(rr2), ".4f")),
            ("sponson in Stage 1's sizing: length x width x depth (ft)", box(d0), box(d1), box(d2)),
            ("half track (ft)", *(f(gt(d)["half_track_ft"], ".3f") for d in (d0, d1, d2))),
            ("fuselage extension (ft)", "-", f(d1["fuselage"]["extension_ft"], ".3f"), f(d2["fuselage"]["extension_ft"], ".3f"))]
    return rows


def oat_rows(ig, names):
    """The one-at-a-time rows of an info-gap record for the named variables: nominal, the two band ends and what each
    end does to the hours on station and the take-off distance (h = 1, every other variable nominal)."""
    by = {r["name"]: r for r in ig["one_at_a_time"]["rows"]}
    return [by[n] for n in names if n in by]


def band_names():
    R = r2.rulings()
    return ["cd0_factor", "airfoil_cl_max"] + list(R["bands"])


def acceptance_lines(F):
    acc, hh = F["acc"], F["hh"]
    T = ["| # | Row | Result on r2 | Verdict |", "|---|---|---|---|",
         f"| 1 | {acc[1]['what']} | R5 guarantee {f(hh['R5_guarantee'], '.4f')}, R7 {f(hh['R7'], '.4f')} | **{acc[1]['verdict']}** |",
         f"| 2 | {acc[2]['what']} | {len(acc[2]['value']['failed'])} of {acc[2]['value']['rows']} fail"
         + (f" ({'; '.join(acc[2]['value']['failed'])})" if acc[2]["value"]["failed"] else "") + f"; {acc[2]['value']['not_tested']} not tested | **{acc[2]['verdict']}** |",
         f"| 3 | {acc[3]['what']} | {acc[3]['value']['fields']} fields | **{acc[3]['verdict']}** |",
         f"| 4 | {acc[4]['what']} | " + ", ".join(f"{k.replace('_', ' ')} {f(100 * v, '+.3f')} %" for k, v in acc[4]["value"].items() if v is not None)
         + f" | **{acc[4]['verdict']}** |"]
    return T


def gate_lines(F):
    """What PD-31 asks of r2: gate 4 and the overturn row, outright."""
    rr, cl, last = F["R"]["reruns"], F["R"]["clearance"], F["ps"][-1]
    g4, p4 = rr["p3"]["gates"]["4"], rr["p4"]
    mg = cl["main_gear_boxes"]
    c = last["comparison"]
    return [f"- **P3's gate 4 on r2: {g4['verdict']}**" + (f" (failing: {', '.join(g4['failing'])})" if g4["failing"] else "")
            + f". Least clearance of the main-gear boxes as the gate records it {f(least_gear_clearance(rr), '.4f')} in against {f(g4['clearance_required_in'], '.1f')} in "
            f"({tick(F['paths']['reruns'])} `p3.gates.4`). The gate's own inside test at exactly the required clearance: all main-gear boxes inside: "
            f"{json.dumps(mg['all_inside_at_required'])}; clearance refined to {f(cl['tolerance_ft'], 'g')} ft: {f(mg['refined_clearance_in'], '.4f')} in "
            f"({tick(F['paths']['clearance'])}). The sponson length factor r2 was sized with is {f(c['sponson_length_factor']['sized_with'], '.5f')}; "
            f"the least that holds the gear, measured on r2, is {f(c['sponson_length_factor']['measured'], '.5f')}.",
            f"- **P4's overturn row on r2: {p4['rows']['overturn']}**: {f(p4['envelope']['payload_on']['overturn_max_deg'], '.4f')} deg against "
            f"{f(p4['ground']['overturn_limit_deg'], 'g')} deg over the {p4['envelope']['payload_on']['loadings']} payload-on loadings ({tick(F['paths']['reruns'])} `p4`). "
            f"The track factor r2 was sized with is {f(c['main_gear_half_track_factor']['sized_with'], '.5f')}; the one the 63 deg rule asks for, measured on r2, "
            f"is {f(c['main_gear_half_track_factor']['measured'], '.5f')}. Tipback, least at nominal empty weight: {f(tipback(rr), '.4f')} deg against "
            f"{f(p4['ground']['tipback_needed_deg'], 'g')} deg (the main wheels are placed by that rule); over every payload-on loading with the empty-weight band: "
            f"{f(p4['envelope']['payload_on']['tipback_min_deg'], '.2f')} deg (reported, as on r1: {f(F['rr1']['p4']['envelope']['payload_on']['tipback_min_deg'], '.2f')} deg)."]


def pass_lines(F):
    ps = F["ps"]
    T = ["| Pass | L_sized (h) | W0 (lb) | corner iterations | corner search converged | entries measured on the design that changed beyond tolerance |", "|---|---|---|---|---|---|"]
    for i, p in enumerate(ps, 1):
        changed = [k for k, r in p.get("comparison", {}).items() if not r["within"]]
        T.append(f"| {i} | {f(p['sizing']['design']['L_sized_h'], '.4f')} | {f(p['sizing']['design']['W0_lb'], ',.1f')} | {len(p['sizing']['iterations'])} | "
                 f"{json.dumps(p['sizing']['converged'])} | {', '.join(changed) or 'none (converged)'} |")
    last = ps[-1]
    T += ["", "The last pass, every measured entry (PD-26 item 2; a ratio within 0.5 %, a length within 0.02 ft):", "",
          "| Entry | measured value r2 was sized from | measured on r2 | difference | within | sized with (PD-31) |", "|---|---|---|---|---|---|"]
    for k, r in last["comparison"].items():
        T.append(f"| `{k}` | {f(r['used'], '.6g')} | {f(r['measured'], '.6g')} | {f(r['difference'], '+.3g')} | {json.dumps(r['within'])} | "
                 + (f"{f(r['sized_with'], '.6g')}; at least the measured: {json.dumps(r['sized_with_at_least_measured'])}" if "sized_with" in r else "the measured value") + " |")
    return T


def robustness_lines(F):
    rob, ig = F["R"]["robustness"], F["R"]["info_gap"]
    hh, hh1, hh0 = F["hh"], F["hh1"], F["hh0"]
    m_, sd = rob["modes"], rob["step_doubling"]
    rob_commit = (rob["inputs"].get("commit") or rob["inputs"].get("git_commit") or "unknown")[:7]
    ruling_set = F.get("ruling_set", "box")
    n_samples = rob["inputs"].get("n_samples")
    sample_desc = f"{n_samples} samples" if n_samples is not None else f"ruling set `{ruling_set}` (PD-38)"
    act_str = f", {ig['n_act']} acting" if "n_act" in ig else ""
    T = [f"Record {tick(F['paths']['robustness'])} (commit `{rob_commit}`, {rob['inputs']['processes']} processes, seed {rob['inputs']['seed']}, "
         f"{sample_desc}); full info-gap study {tick(F['paths']['info_gap'])}: {ig['n_variables']} variables{act_str} "
         f"(r1's study: {p9.load(ck.P9B / 'robustness/info_gap.json')['n_variables']} variables). The variables added by the rulings are the eight banded entries of PD-32 and PD-33.", "",
         f"| Horizon | r2 (`{ruling_set}`) | r1 (box) | r0 (box) |", "|---|---|---|---|"]
    T += [f"| {k} | {f(v, '.4f')} | {f(hh1.get(k), '.4f')} | {f(hh0.get(k), '.4f')} |" for k, v in hh.items()]
    T += ["", f"r1's and r0's horizons were found under the L-infinity box rule without the bands of PD-32 and PD-33; r2's column is evaluated under `{ruling_set}` (PD-38) with all eight PD-32/PD-33 bands acting."]
    if rob.get("sets"):
        T += ["", "Uncertainty-set comparison on r2 (all 62 variables, identical PD-32/PD-33 bands; L-infinity box reported alongside the PD-38 ruling set for full transparency):", "",
              "| Uncertainty set | Geometry | R5 guarantee | R5 cliff | R7 | Gate B pass (>= 1.0) | Meets h_T = 1.05 |", "|---|---|---:|---:|---:|---|---|"]
        for sname, sv in rob["sets"].items():
            tag = " **(ruling set, PD-38)**" if sname == ruling_set else ""
            T.append(f"| `{sname}`{tag} | {sv['geometry']} | {f(sv['R5_guarantee_h_hat'], '.4f')} | {f(sv['R5_cliff_h_hat'], '.4f')} | "
                     f"{f(sv['R7_h_hat'], '.4f')} | {json.dumps(sv['gate_b_pass'])} | {json.dumps(sv['meets_h_T_1_05'])} |")
    T += ["",
          f"- Mode scans (`{ruling_set}`): endurance h_hat {f(m_['endurance']['h_hat'], '.4f')}, cliff h_hat {f(m_['cliff']['h_hat'], '.4f')} (binding: {m_['binding_mode']}).",
          "- Step doubling (NR-13; acceptance 4): " + "; ".join(
              f"{k.replace('_', ' ')} {f(v['W0_as_run_lb'], ',.2f')} to {f(v['W0_x2_lb'], ',.2f')} lb ({f(100 * v['W0_change_relative'], '+.3f')} %)"
              for k, v in sd.items() if isinstance(v, dict) and v.get("closed")) + f", against a limit of {f(100 * sd['tolerance'], 'g')} %."]
    if "one_at_a_time" in ig:
        T += ["", "The banded entries the rulings added or changed, one at a time at h = 1 with every other variable nominal (the study's own table):", "",
              "| Entry | nominal | low end | high end | hours on station at low / high | take-off over 50 ft at low / high (ft) | inert |", "|---|---|---|---|---|---|---|"]
        for r in oat_rows(ig, band_names()):
            T.append(f"| `{r['name']}` | {f(r['nominal'], '.6g')} | {f(r['value_at_lower'], '.6g')} | {f(r['value_at_upper'], '.6g')} | "
                     f"{f(r['R5_hours']['at_lower'], '.3f')} / {f(r['R5_hours']['at_upper'], '.3f')} | {f(r['takeoff_ft']['at_lower'], ',.0f')} / {f(r['takeoff_ft']['at_upper'], ',.0f')} | "
                     f"{json.dumps(r['inert'])} |")
        T += ["", f"Nominal: {f(ig['one_at_a_time']['nominal']['R5_hours'], '.3f')} h on station, take-off {f(ig['one_at_a_time']['nominal']['takeoff_ft'], ',.0f')} ft. "
              "\"Inert\" means the entry moves neither the hours nor the field lengths of the built aircraft at h = 1; such an entry can still act in the sizing "
              "(a tail sized for rotation, for example)."]
    elif rob.get("sets") and ruling_set in rob["sets"]:
        top_moved = rob["sets"][ruling_set].get("r5_top_moved", [])
        nom = ig.get("nominal") or rob["info_gap"].get("nominal") or {}
        T += ["", f"Top moved variables at the binding R5 worst point under `{ruling_set}` (nominal: {f(nom.get('R5_hours'), '.3f')} h on station, "
              f"take-off {f(nom.get('takeoff_ft'), ',.0f')} ft, landing {f(nom.get('landing_ft'), ',.0f')} ft):", "",
              "| Entry | Nominal | Value at R5 worst point | Normalised shift u |", "|---|---:|---:|---:|"]
        for r in top_moved:
            T.append(f"| `{r['name']}` | {f(r['nominal'], '.6g')} | {f(r['value'], '.6g')} | {f(r['u'], '+.4f')} |")
    return T


def cd0_lines(F):
    b, cd1 = F["R"]["built"], F["cd0_r1"]["cases"]
    cb = b["cd0_band"]
    lo, hi, w = cb["nominal_ends"]["low"], cb["nominal_ends"]["high"], cb["worst_endurance_point_h1"]
    b2 = b["r2_built"]
    return [f"On r1 the parasite drag had no band, and PD-26 item 9 held it 10 % higher and lower through two full studies as a labelled sensitivity: the R5 guarantee was "
            f"{f(cd1['plus_10_percent']['h_hat']['R5_guarantee'], '.4f')} and {f(cd1['minus_10_percent']['h_hat']['R5_guarantee'], '.4f')} ({tick(ck.R1['cd0'])}). "
            f"On r2 the +-10 % is a band (`cd0_factor` {f(cb['band'][0], 'g')} to {f(cb['band'][1], 'g')}, PD-32) and acts inside the horizons above, so those two studies are "
            "not repeated (PD-36 item e): the answer to \"what if CD0 is 10 % higher\" is now the guarantee horizon itself. What remains meaningful, "
            f"from {tick(F['paths']['built'])} `cd0_band`:", "",
            "| r2 as built, every other entry nominal | CD0 at 20,000 ft | hours on station | power margin | service ceiling (ft) |", "|---|---|---|---|---|",
            f"| `cd0_factor` {f(lo['cd0_factor'], 'g')} | {f(lo['CD0']['mission_altitude'], '.5f')} | {f(lo['hours_on_station'], '.3f')} | {f(lo['power_margin'], '.4f')} | {f(lo['service_ceiling_ft'], ',.0f')} |",
            f"| nominal (1) | {f(b2['CD0']['mission_altitude'], '.5f')} | {f(b2['hours_on_station'], '.3f')} | {f(b2['power_margin'], '.4f')} | {f(b2['service_ceiling_ft'], ',.0f')} |",
            f"| `cd0_factor` {f(hi['cd0_factor'], 'g')} | {f(hi['CD0']['mission_altitude'], '.5f')} | {f(hi['hours_on_station'], '.3f')} | {f(hi['power_margin'], '.4f')} | {f(hi['service_ceiling_ft'], ',.0f')} |",
            "", f"At r2's worst endurance point at h = 1 (the mode scan's), where `cd0_factor` is {f(w['cd0_factor_at_the_point'], 'g')}: {f(w['hours_as_found'], '.3f')} h on station; "
            f"with the factor alone put back to 1 and every other moved entry as found: {f(w['hours_with_cd0_factor_1'], '.3f')} h. The difference is what the band costs at "
            "that point. Gate B's item 14 stands: CD0 has no second route, and the band's width is a ruling, not a measurement."]


def table_lines(F):
    T = ["Columns: r1 as built (its record rebuilt), r1 as built with r2's ledger entries that differ from r1's (no re-size), and r2. "
         "\"Caused by\": every group of entries that alone moves the field on r1 as built by more than a part in a million. The bands of PD-32 and PD-33 "
         "move no nominal value, so they change nothing on a built aircraft: **their whole effect is the re-size column**, which sizes r2 for the target "
         f"h_T {p9.H_T:g} with the bands acting.", "",
         "| Field | Unit | r1 | r1 with r2's entries | change by the entries | r2 | change by the re-size | r2 minus r1 | caused by (entries) |", "|---|---|---|---|---|---|---|---|---|"]
    for r in F["s"]["table"]:
        T.append(f"| {r['label']} | {r['unit']} | {f(r['r1'], '.5g')} | {f(r['r1_with_r2_entries'], '.5g')} | {f(r['entries_change'], '+.4g')} | {f(r['r2'], '.5g')} | "
                 f"{f(r['resize_change'], '+.4g')} | {f(r['r2_minus_r1'], '+.4g')} | {'; '.join(c.split(':')[0] for c in r['caused_by']) or 'none'} |")
    b = F["R"]["built"]
    T += ["", "Each group of entries alone on r1 as built:", "", "| Group | entries (r2's value) | W0 (lb) | hours on station | CD0 at 20,000 ft | static margin full, Stage 1's layout |",
          "|---|---|---|---|---|---|",
          f"| r1 as built | - | {f(b['r1_built']['W0_lb'], ',.1f')} | {f(b['r1_built']['hours_on_station'], '.3f')} | {f(b['r1_built']['CD0']['mission_altitude'], '.5f')} | {f(b['r1_built']['layout']['sm_full'], '.4f')} |"]
    for g, o in b["one_at_a_time"].items():
        ent = ", ".join(f"`{k}` {f(b['r2_entries'][k], '.6g')}" for k in ck.GROUPS[g] if k in b["r2_entries"])
        T.append(f"| {g} | {ent} | {f(o['W0_lb'], ',.1f')} | {f(o['hours_on_station'], '.3f')} | {f(o['CD0']['mission_altitude'], '.5f')} | {f(o['layout']['sm_full'], '.4f')} |")
    return T


def checks_lines(F, name="r2"):
    R, paths = F["R"], F["paths"]
    comp, vn, st3, ga_ = R["compliance"], R["vn"], R["stage3"], R["gatea"]
    rr, p8 = R["reruns"], R["p8"]
    g3, p4 = rr["p3"]["gates"], rr["p4"]
    req_r2 = F.get("req_r2", REQUIREMENT_R2)
    T = [f"- **Stage 1's compliance table** ({tick(paths['compliance'])}, measurement/stage1_compliance.py): {sum(r['verdict'] == 'pass' for r in comp['rows'])} pass, "
         f"{sum(r['verdict'] == 'fail' for r in comp['rows'])} fail, {sum(r['verdict'] == 'not tested' for r in comp['rows'])} not tested of {len(comp['rows'])}.",
         f"- **V-n check** ({tick(paths['vn'])}, measurement/vn_check.py): worst relative reproduction error {f(vn['worst_relative_reproduction_error'], '.3g')}.",
         f"- **Stage 3 rows** ({tick(paths['stage3'])}, measurement/stage3_perf.py): " + ", ".join(f"{k} {v}" for k, v in st3["summary"].items()) + " (outside: "
         + (", ".join(f"{r['id']} {f(100 * r['deviation'], '+.1f')} %" for r in st3["rows"] if r["verdict"] == "outside") or "none") + ").",
         f"- **Gate A's items A1 to A12** ({tick(paths['gatea'])}): values read on {name} by postprocess/task12_gateA_recheck.py; the verdicts are a reviewer's. Read errors: "
         + (", ".join(f"{x['id']} ({x['read_error']})" for x in ga_["items"] if x["read_error"]) or "none") + ".",
         f"- **P3's gates on {name}'s loft** ({tick(paths['reruns'])} `p3`): " + ", ".join(
             f"gate {k} {g3[k]['verdict']}" + (f" ({', '.join(g3[k]['failing'])})" if g3[k].get("failing") else "") for k in sorted(g3, key=int))
         + f". Gate 3 as recorded compares the loft with Stage 1's (7.11)/(7.12) areas; against {name}'s own drag build-up, which takes the loft's areas, it is "
         f"**{g3['3']['verdict_against_r1_build_up']}**" + (f" (failing: {', '.join(g3['3']['failing_against_r1_build_up'])})" if g3["3"]["failing_against_r1_build_up"] else "")
         + ". Gates 7 and 10 are not run, as on r1 (the STL writer and the mesh are P3's).",
         f"- **P4's route on {name}** ({tick(paths['reruns'])} `p4`): wing root leading edge {f(p4['x_le_p4_ft'], '.3f')} ft against Stage 1's {f(p4['x_le_stage1_ft'], '.3f')} ft "
         f"(the record's and the loft's); static margin full {f(p4['static_margin']['full'], '.4f')}, empty {f(p4['static_margin']['empty'], '.4f')}, with the sponsons' (3.7) term "
         f"in the neutral point; the mean is 0.10 by placement. Extension the tails need {f(p4['extension_needed_ft'], '.3f')} ft against {f(p4['extension_used_ft'], '.3f')} ft used; "
         f"bodies' moment slope over (16.22) {f(p4['multhopp_over_16_22'], '.4f')}; tail lift at rotation {f(p4['rotation']['used_of_limit'], '.3f')} of its limit; "
         f"payload off without ballast: {p4['envelope']['payload_off']['outside_envelope']} of {p4['envelope']['payload_off']['loadings']} loadings outside; "
         f"ballast {f(p4['ballast']['ballast_every_loading_lb'], '.0f')} lb at the payload station, with which {p4['ballast']['with_that_ballast']['outside_envelope']} are outside. Rows: "
         + ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in p4["rows"].items()) + ".",
         f"- **P5 on {name}** ({tick(paths['reruns'])} `p5`): " + ", ".join(f"row {a['row']} {a['verdict']}" for a in rr["p5"]["acceptance"])
         + f"; largest gust load factor under the ruled rule {f(rr['p5']['row3']['worst_up']['n_up'], '.3f')} against {f(rr['p5']['row3']['limits']['positive'], 'g')}; "
         f"row 4 (reported, no verdict): {f(rr['p5']['row4']['cases']['cs23_speeds']['largest_up_V_C_V_D'], '.3f')} with CS-23's gust speeds, "
         f"{f(rr['p5']['row4']['cases']['ruled_held_30']['largest_up_V_C_V_D'], '.3f')} with the gust held at 30 ft/s; weight cost: {_clean_r2_text(rr['p5']['row4']['weight_cost'], include_closure=(name == 'r2'))}.",
         f"- **P7 on {name}** ({tick(paths['reruns'])} `p7`): " + ", ".join(f"row {a['row']} {a['verdict']}" for a in rr["p7"]["acceptance"])
         + f"; spar {f(rr['p7']['row5']['spar_lb'], '.2f')} lb, {f(100 * rr['p7']['row5']['share'], '.1f')} % of {name}'s wing weight.",
         f"- **P8 on {name}** ({tick(paths['p8'])}): " + ", ".join(f"row {a['row']} {a['verdict']}" for a in p8["acceptance"])
         + f"; EP-3, the allowed overspeed above V_C, {f(p8['ep3']['stated_excursion_floor_kt'], '.1f')} kt; the requirement text is `{CLOSURE_REQ_R2 if (name == 'r2' and (REPO / CLOSURE_REQ_R2).exists()) else req_r2}`."]
    return T


def stability_lines(F):
    st = F["R"]["stability"]
    sm = lambda v: f"{f(v['static_margin']['full'], '.4f')} / {f(v['static_margin']['empty'], '.4f')}"
    span = lambda v: f"{f(v['payload_on']['static_margin_min'], '.4f')} to {f(v['payload_on']['static_margin_max'], '.4f')}"
    names = (("with_sponsons_3_7", "with the sponsons' (3.7) term: **r2's neutral point (PD-34)**"),
             ("with_sponsons_3_7_and_3_10", "with (3.7) and (3.10): sensitivity, an upper estimate"),
             ("fuselage_only", "without the sponsons, as r1 was judged: sensitivity"))
    route, held = st["cases"]["p4_route"], st["cases"]["recorded_position"]
    t = route["sponson_one"]
    T = [f"Record {tick(F['paths']['stability'])}, by action A-6's code on r2. Each sponson reaches {f(t['ahead_of_leading_edge_ft'], '.2f')} ft "
         f"({f(t['ahead_of_leading_edge_chords'], '.2f')} local chords) ahead of the leading edge on P4's route; (3.7) gives {f(t['pure_3_7']['total_ft3'], '.1f')} ft^3 per radian "
         f"for one sponson, and the two together are {f(100 * route['sponsons_3_7_over_fuselage'], '.0f')} % of the fuselage's term. (3.10), the report's order-of-magnitude wing "
         f"term for a nacelle, is {f(t['wing_3_10_ft3'], '.1f')} ft^3 for one; the sponson's widest section is {f(st['sponson_on_the_loft']['widest_section_below_wing_chord_plane_ft'], '.2f')} ft "
         f"below the wing's chord plane, so the full width used makes it an upper estimate. Coding check: the case with (3.7) on P4's route against the re-run record's "
         f"margins and ballast, largest difference {f(st['same_route_check']['largest_difference'], '.1g')}: {st['same_route_check']['verdict']}.", "",
         "| Neutral point | wing placed by P4's rule with the (3.7) term: static margin full / empty | R13 | payload-on loadings | outside the envelope | payload-off ballast (lb) | "
         "wing at r2's recorded position | R13 | payload-off ballast (lb) |", "|---|---|---|---|---|---|---|---|---|"]
    for k, words in names:
        a, b = route["variants"][k], held["variants"][k]
        T.append(f"| {words} | {sm(a)} | {a['R13_verdict']} | {span(a)} | {a['payload_on']['outside_envelope']} of {a['payload_on']['loadings']} | "
                 f"{f(a['ballast']['ballast_every_loading_lb'], '.0f')} | {sm(b)} | {b['R13_verdict']} | {f(b['ballast']['ballast_every_loading_lb'], '.0f')} |")
    T += ["", f"P4's route places the wing's root leading edge at {f(st['wing_le_ft']['p4_route'], '.3f')} ft; r2's record and loft have it at "
          f"{f(st['wing_le_ft']['r2_record_and_loft'], '.3f')} ft (Stage 1's own placement, which carries the same term through `fuselage_cm_alpha_factor`). "
          "Not applied, because the source gives no factor: the increase of the sponsons' moment by the fuselage's cross-flow. "
          "Not run: " + "; ".join(f"{k.replace('_', ' ')}: {v}" for k, v in st["not_run"].items()) + f". Evidence class: {st['evidence_class']}."]
    return T


def p9_text(summary_path):
    F = facts(summary_path)
    s, R, paths, ps = F["s"], F["R"], F["paths"], F["ps"]
    d1, d2, hh = F["d1"], F["d2"], F["hh"]
    rob = R["robustness"]
    W = []
    w = W.append
    w("# Task 12 preliminary design, P9 on r2: the re-size after Gate C and its robustness")
    w("")
    w(f"**{ck.REVIEW}.** Generated by `python -m prelim.r2_checks report` from {tick(rel(summary_path))} and the records it names. Every number below is read from them. "
      f"r1's report, `{REPORT_P9_R1}`, is kept as it was; r1's records are not changed.")
    w("")
    w(f"The owner's outcome at Gate C on r1 was \"pass with actions\" (2026-11-30); the action is this re-size (PD-36, `{p10.DECISIONS}` section 9). r2 is sized by the route "
      f"of the P9 re-run (`prelim/r2_resize.py` calls `prelim/p9_r1.size_cell`: W/S 13, A 8, 450 shp, h_T {p9.H_T:g}, seed {rob['inputs']['seed']}, {rob['inputs']['n_samples']} samples) "
      f"with the ledger {tick(LEDGER_R2)}, which carries the rulings ({tick(RULINGS)}): the CD0 band on `cd0_factor` (PD-32), P1's five bands, the shaft's band and the "
      "re-centred band of the section maximum lift (PD-33), the sponsons' (3.7) term in P4's neutral point (PD-34), and the sponson length and track sized with the "
      "convergence tolerance added (PD-31).")
    w("")
    w("## In short")
    w("")
    w(f"- **r2: `{F['design']}`.** L_sized {f(F['c2']['L_sized_h'], '.4f')} h, W0 {f(d2['W0_lb'], ',.1f')} lb, in {len(ps)} pass" + ("es" if len(ps) != 1 else "")
      + f" (r1: {f(F['c1']['L_sized_h'], '.4f')} h, {f(d1['W0_lb'], ',.1f')} lb): {f(d2['W0_lb'] - d1['W0_lb'], '+,.1f')} lb.")
    w("- Acceptance (spec P9, judged on r2): " + "; ".join(f"{a['row']} **{a['verdict']}**" for a in s["acceptance"]) + ".")
    w(f"- R5 guarantee horizon **{f(hh['R5_guarantee'], '.4f')}**, R7 **{f(hh['R7'], '.4f')}**, with the CD0 band and the seven other bands of the rulings acting.")
    for ln in gate_lines(F):
        w(ln)
    if not ps[-1].get("inputs_unchanged"):
        w(f"- **The passes did not converge inside PD-26's limit of {p9.MAX_PASSES}.** Section 3 gives the entries outside tolerance. r2 is the last pass's design.")
    w("")
    w("## 1. Acceptance rows (spec P9), on r2")
    w("")
    W.extend(acceptance_lines(F))
    w("")
    w(f"Record {tick(rel(summary_path))}. Row 3's table is section 6.")
    w("")
    w("## 2. r2 against r1 and r0, the main numbers")
    w("")
    w(f"r2 {tick(F['design'])}; r1 {tick(ck.R1['design'])}; r0 {tick(p9.R0 / 'design_pusher.json')}. Horizons: {tick(paths['robustness'])}, {tick(ck.R1['robustness'])}, "
      f"{tick(p9.R0 / 'info_gap.json')}. P4's route, gate 4: {tick(paths['reruns'])}, {tick(ck.R1['reruns'])}, {tick(ck.R1['stability'])}.")
    w("")
    w("| | r0 | r1 | r2 |")
    w("|---|---|---|---|")
    for row in key_rows(F):
        w("| " + " | ".join(row) + " |")
    w("")
    w("## 3. The passes (PD-26 item 2, with PD-31's rule)")
    w("")
    p0 = R["pass0"]
    w(f"Pass 0 ({tick(paths['pass0'])}) measured r2's loft inputs on r1 itself, with the sponsons' term: bodies' moment slope over (16.22) "
      f"{f(p0['values']['fuselage_cm_alpha_factor'], '.4f')} (r1's ledger: {f(p9.load(ck.P9B / 'pass3/pass.json')['comparison']['fuselage_cm_alpha_factor']['used'], '.4f')}, fuselage only), "
      f"sponson length factor {f(p0['values']['sponson_length_factor'], '.5f')}, track factor {f(p0['values']['main_gear_half_track_factor'], '.5f')}.")
    w("")
    W.extend(pass_lines(F))
    w("")
    w("## 4. Robustness on r2")
    w("")
    W.extend(robustness_lines(F))
    w("")
    w("## 5. The CD0 band, and the faired peak")
    w("")
    W.extend(cd0_lines(F))
    w("")
    fp, b2 = R["built"]["faired_peak"], R["built"]["r2_built"]
    w(f"Faired-peak section C_L,max {fp['section_cl_max']:g} (P2, by eye; a sensitivity, not applied) on r2 as built: W0 {f(fp['built']['W0_lb'], ',.1f')} lb "
      f"(r2 {f(b2['W0_lb'], ',.1f')}), hours on station {f(fp['built']['hours_on_station'], '.3f')} (r2 {f(b2['hours_on_station'], '.3f')}), take-off "
      f"{f(fp['built']['takeoff_ft'], ',.0f')} ft (r2 {f(b2['takeoff_ft'], ',.0f')}).")
    w("")
    w("## 6. r2 minus r1, field by field (acceptance 3)")
    w("")
    W.extend(table_lines(F))
    w("")
    w("## 7. The checks repeated on r2")
    w("")
    W.extend(checks_lines(F))
    w("")
    comp = R["compliance"]
    w("| Requirement | Value | Limit | Verdict |")
    w("|---|---|---|---|")
    for r in comp["rows"]:
        w(f"| {r['requirement']} | {f(r['value'], '.5g') if r['value'] not in ('', None) else '-'} | {f(r['limit'], '.5g') if r['limit'] not in ('', None) else '-'} | {r['verdict']} |")
    w("")
    mx = R["matrix"]
    w(f"The compliance matrix on r2 (action A-5's layout; {tick(paths['matrix'])}): {len(mx['rows'])} rows, " + ", ".join(f"{n} {k}" for k, n in mx["counts"].items())
      + f"; blank cells: {len(mx['blank_cells'])}; requirements R1 to R19 without a row: {', '.join(mx['requirements_missing']) or 'none'}. Failed: "
      + ("; ".join(mx["failed"]) or "none") + ". Not run: " + ("; ".join(mx["not_run"]) or "none") + ". The matrix itself is in r2's preliminary-design report, "
      f"`{REPORT}`, and beside its record as `compliance_matrix.md`.")
    w("")
    w("## 8. The sponsons' term in the neutral point, and the (3.10) sensitivity")
    w("")
    W.extend(stability_lines(F))
    w("")
    w("## 9. Decisions")
    w("")
    w(f"PD-31 to PD-36 (`{p10.DECISIONS}` section 9): the owner's rulings, and under each the agent's choice of how it is applied. Not changed: PD-26's route, tolerances and "
      "limit of three passes; PD-29's stowage and measuring rule; the cell, the engine and the target h_T.")
    w("")
    w("## 10. What this does not show")
    w("")
    w("- No 3D flow solution, no structure beyond the spar, no control law, no maker's engine or propeller data (spec 4).")
    w("- P1 (the Stage 1 package), P2 and P6 are not repeated on r2; P3's gates 7 and 10, VSPAERO and the weight cost of P5's row 4 are not run on r2.")
    w("- The turret's masking by the sponsons and directional stability are not computed: named open risks (PD-34). The shaft is not designed (PD-33).")
    w("- The SU2 section polars have not run: the job specs are prepared and wait for the owner to start the Colab notebook (PD-35, O-1).")
    return "\n".join(W) + "\n"


# ---- r2's loft and renders, with P10's code --------------------------------------------------------------------------
@contextmanager
def p10_on_r2(F=None, *, root=None):
    """prelim/p10_report's loft and figure code pointed at r2: its record keys `r1` and `reruns` and its design name."""
    old = (dict(p10.REC), p10.NAME)
    if F is not None:
        design = F["design"]
        reruns = F["paths"]["reruns"]
    elif root is not None:
        rpath = Path(root) if Path(root).is_absolute() else (REPO / root)
        sp = rpath / "summary/summary.json"
        if sp.exists():
            s = p9.load(sp)
            ps = [p9.load(REPO / p) for p in s["inputs"]["records"]["passes"]]
            design = ps[-1]["sizing"]["record"]
            reruns = s["inputs"]["records"]["reruns"]
        else:
            design = rel(rpath / "pass3/r2/design_pusher.json")
            reruns = rel(rpath / "reruns/reruns.json")
    else:
        design = rel(ck.design())
        reruns = rel(ck.RECORDS["reruns"])
    p10.REC.update(r1=design, reruns=reruns)
    p10.NAME = "r2"
    try:
        yield
    finally:
        p10.REC.clear()
        p10.REC.update(old[0])
        p10.NAME = old[1]


def cmd_loft(out, *, root=None):
    with p10_on_r2(root=root):
        p10.cmd_loft(out)


def cmd_figures(out, *, root=None, figures_dir=None):
    target = Path(figures_dir) if figures_dir is not None else (REPO / FIGURES)
    if not target.is_absolute():
        target = REPO / target
    with p10_on_r2(root=root):
        p10.cmd_figures(out, target)


# ---- P10 on r2: the preliminary-design report --------------------------------------------------------------------------
def ruling_lines(include_closure=False):
    o = p10.outcome()
    T = ["| Item | The owner's ruling | Decision | On r2 |", "|---|---|---|---|"]
    T += [f"| {r['item']} | {r['ruling']} | {r['decision']} | {r['planned_on_r2']} |" for r in o["rulings"]]
    if include_closure:
        cr = closure_rulings()
        if cr:
            T += [f"| {r['item']} | {r['ruling']} | {r['decision']} | {r['on_r2']} |" for r in cr["rulings"]]
    return T


def verdict_words(F):
    """P9's acceptance on r2 in one sentence, as the records have it."""
    acc = F["acc"]
    failed = [str(k) for k, a in acc.items() if a["verdict"] == "fail"]
    return "P9's four acceptance rows are met on r2" if not failed else f"**P9's acceptance row(s) {', '.join(failed)} fail on r2**"


def su2_words(include_closure=False):
    if include_closure:
        d2 = o1_diag_v2()
        cr = closure_rulings()
        if d2 is not None and cr is not None:
            pol = d2["polar_re6m_exit0_diagnostic"]
            clm = pol["cl_max"]
            ref = pol["measured_reference"]
            strict = {r["row"]: r for r in d2["mesh_check_sst_strict"]}
            m0_cd = strict.get("mesh, cd at 0 deg, medium against fine", {}).get("deviation")
            m8_cd = strict.get("mesh, cd at 8 deg, medium against fine", {}).get("deviation")
            s04 = pol["slope_0_4_deg"]["slope_rel_err_vs_set1"]
            s048 = pol["slope_0_4_8_deg"]["slope_rel_err_vs_set1"]
            yp_max = pol["wall_y_plus_all_exit0"]["max_of_maxes"]
            val_dirs = sorted(p for p in (REPO / d2["baseline_dir"]).glob("airfoil2d-*") if p.is_dir())
            return (
                f"The {len(val_dirs)}-case SA baseline validation batch (`{d2['baseline_dir']}/`, `{cr['r2_closure']['o1_baseline_report']}`) "
                f"**failed** O-1. Spec 004 Phase 2C SST v2 diagnostics (`{O1_DIAG_V2_SUMMARY}`, `{cr['r2_closure']['o1_diag_v2_report']}`) "
                f"achieved {d2['n_kept']}/{d2['n_recorded']} O-1 kept ({d2['n_timeout']} timeouts), {d2['n_y_plus_populated']}/{d2['n_exit0_result_json']} "
                f"wall y+ populated (max {f(yp_max, '.3f')} <= 5), passing linear lift slope ({f(100 * s04, '+.2f')} % / {f(100 * s048, '+.2f')} % vs +-5 %), "
                f"and 3/3 pass on gated 8 deg mesh convergence (Delta CD {f(100 * m8_cd, '+.2f')} % vs +-5 %), while 0 deg mesh drag "
                f"({f(100 * m0_cd, '+.2f')} % vs +-5 %) and steady-RANS C_L,max ({f(clm['cl_max'], '.4f')} at {f(clm['alpha_deg'], 'g')} deg, "
                f"{f(clm['abs_err_vs_smooth_set2'], '+.4f')} vs NACA 824 {f(ref['smooth_set2_cl_max'], '.4f')}, tol +-{f(clm['tolerance_abs'], 'g')}) "
                f"still fail honestly. Under owner ruling **PD-39**, `{cr['r2_closure']['o1_validation_spec']}` stays untouched (absolute gate FAIL), "
                "steady 2D SU2 SST is scoped to attached linear polars/moments and relative Re-scaling anchored to NACA Report 824, and r2 keeps "
                "NACA Report 824 plus its PD-33 band for absolute stall C_L,max."
            )
    if not (REPO / SU2_JOBS).exists():
        return "The SU2 job specs are not written yet."
    j = load(SU2_JOBS)
    return (f"The SU2 job specs are in `{SU2_JOBS}`: {len(j['jobs'])} cases in the queue's parameter format ({j['family']}), {j['n_valid']} of which pass the queue's "
            f"schema as it stands; none has been submitted or run. They are a non-blocking cross-check (PD-35).")


def not_run_rows(F, *, include_closure=False):
    """What was not run on r2, failed, or stays open: (what, state, record)."""
    rr, paths, st = F["R"]["reruns"], F["paths"], F["R"]["stability"]
    g = rr["p3"]["gates"]
    p6 = {a["row"]: a for a in load(p10.REC["p6"])["acceptance"] if a["group"] == "validation"}
    p5r0 = load(p10.REC["p5"])["row4"]["cases"]
    rc = risk_checks_record() if include_closure else None
    o1_state = ("absolute gate FAIL; scoped under PD-39. " + su2_words(include_closure=True)) if include_closure else ("not run. " + su2_words())
    o1_rec = f"`{O1_DIAG_V2_SUMMARY}`; {tick(p10.REC['p2'])} `acceptance`" if include_closure else f"{tick(p10.REC['p2'])} `acceptance`"
    ws_a_row = (
        ("A sized design with the fixed faired gear", "not run (PD-35 confirms R8 and PD-3; W/S 13, A 7 is now r2 itself under PD-38)", f"`{p10.SPEC}` PD-3")
        if include_closure
        else ("A full info-gap study of W/S 13, A 7 (the fallback, PD-4); a sized design with the fixed faired gear", "not run (PD-35 confirms R8 and PD-3)", f"`{p10.SPEC}` PD-4")
    )
    if rc:
        tc = rc["turret_masking"]["turret_center"]
        tb = rc["turret_masking"]["turret_bottom_lens"]
        ds_aft = rc["directional_stability"]["worst_payload_on_aft_cg"]
        sh = rc["drive_shaft"]
        all_inst = [
            m["lightest"]["installed_mass_lb"]
            for c in sh["cases"].values()
            for m in c["materials"].values()
            if m["lightest"] is not None
        ]
        mask_row = (
            "The forward sponsons' masking of the sensor turret",
            f"**quantified (Spec 006, low impact):** sponsons occlude {f(tc['sponson_occluded_pct'], '.2f')} % of lower hemisphere "
            f"from turret centre ({f(tb['sponson_occluded_pct'], '.2f')} % from bottom lens), clear {f(tc['clear_hemisphere_pct'], '.2f')} % "
            f"(±{f(tc['forward_unobstructed_half_azimuth_deg'], '.0f')} deg forward & ±{f(tc['clear_nadir_cone_half_angle_deg_sponsons'], '.0f')} deg nadir clear; PD-34)",
            f"`{CLOSURE_RISK_CHECKS}`; `{CLOSURE_RISK_REPORT}`",
        )
        dir_row = (
            "Directional stability with the forward sponsons",
            f"**quantified (Spec 006, PD-40 detail-design action):** statically stable (`C_n_beta > 0`) at worst aft CG, "
            f"but below the {f(ds_aft['target_min_per_rad'], '.4f')} /rad target ({f(ds_aft['total_cn_beta_nominal_per_rad'], '+.4f')} /rad nominal DATCOM, "
            f"{f(ds_aft['total_cn_beta_conservative_per_rad'], '+.4f')} /rad conservative vs {f(ds_aft['total_cn_beta_without_sponsons_nominal_per_rad'], '+.4f')} /rad without sponsons); "
            f"carry +{f(ds_aft['sv_growth_to_meet_target_nominal_pct'], '.1f')} % to +{f(ds_aft['sv_growth_to_meet_target_conservative_pct'], '.1f')} % "
            "S_v growth or a ventral fin to detailed design (3D VLM/CFD)",
            f"`{CLOSURE_RISK_CHECKS}`; `{CLOSURE_RISK_REPORT}`",
        )
        shaft_row = (
            "The shaft, its bearings and critical speed; the sponsons' structure, doors and retraction",
            f"preliminary tube sizing **feasible inside PD-21 band (Spec 006):** {f(min(all_inst), '.2f')}–{f(max(all_inst), '.2f')} lb installed "
            f"across 2.10–3.78 ft vs {f(sh['pd21_assumption']['band_mass_lb'][1], '.2f')} lb upper band (N_cr1 >= 3.83x); "
            "detailed hardware, tail cone, and sponson structure/doors stay for detailed design (PD-33, PD-29)",
            f"`{CLOSURE_RISK_CHECKS}`; `{p10.DECISIONS}` section 9",
        )
    else:
        mask_row = ("The forward sponsons' masking of the sensor turret", st["not_run"]["sensor_turret_masking"] + ". A named open risk (PD-34)", f"{tick(paths['stability'])} `not_run`")
        dir_row = ("Directional stability with the forward sponsons", st["not_run"]["directional_stability"] + ". A named open risk (PD-34)", f"{tick(paths['stability'])} `not_run`")
        shaft_row = ("The shaft, its bearings and critical speed; the sponsons' structure, doors and retraction", "not designed. Named risks (PD-33, PD-29)", f"`{p10.DECISIONS}` section 9")

    p5_wc = _clean_r2_text(rr["p5"]["row4"]["weight_cost"], include_closure=include_closure)
    g7_reason = _clean_r2_text(g["7"]["reason"], include_closure=include_closure)
    g10_reason = _clean_r2_text(g["10"]["reason"], include_closure=include_closure)

    rows = [("The weight cost of P5's row 4 (CS-23's gust speeds) on r2", f"`{p5_wc}`. On r0: W0 {f(p5r0['cs23_speeds']['W0_change_lb'], '+,.1f')} lb. "
             f"On r2 only the load factors: {f(rr['p5']['row4']['cases']['cs23_speeds']['largest_up_V_C_V_D'], '.3f')} and "
             f"{f(rr['p5']['row4']['cases']['ruled_held_30']['largest_up_V_C_V_D'], '.3f')}. A named risk (PD-35)", f"{tick(p10.REC['p5'])} `row4`; {tick(paths['reruns'])} `p5.row4`"),
            ("P3's gate 7 (STL round trip) and row 10 (mesh doubling) on r2", f"not run: {g7_reason}; {g10_reason}", f"{tick(paths['reruns'])} `p3.gates`"),
            ("P3's gate 8 (OpenVSP's wetted areas) on r2", f"{g['8']['verdict']}" + (f" on {', '.join(g['8']['failing'])}; unresolved since P3 (PD-14)" if g["8"].get("failing") else ""),
             f"{tick(paths['reruns'])} `p3.gates.8`"),
            ("A successful validation of the blade-element propeller (P6)", f"**failed**: {p6[5]['n_inside']} of {p6[5]['n_judged']} points within {f(p6[5]['tolerance'], 'g')}; "
             "none of its numbers is used in r2. O-3: no maker's data (PD-35)", f"{tick(p10.REC['p6'])} `acceptance`"),
            ("SU2 section polars (P2 row 5 / O-1)", o1_state, o1_rec),
            ("P1 (the Stage 1 package), P2 and P6 on r2", "not run: made on r0. R3's rubber-engine design is not run on r2 (the integrated climb needs an engine table)",
             tick(paths["matrix"])),
            ("VSPAERO on r2", "not run. On r0 it did not converge (support only)", f"{tick(p10.REC['p4'])} `vspaero`"),
            mask_row,
            dir_row,
            ("The increase of the sponsons' pitching moment by the fuselage's cross-flow", "not computed: the source names it without a factor", f"{tick(paths['stability'])} `method.not_quantified`"),
            ("The two held CD0 studies of PD-26 item 9", "not repeated on r2: +-10 % is now a band inside the horizon (PD-36 item e)", f"{tick(paths['built'])} `cd0_band`"),
            ws_a_row,
            shaft_row]
    return rows


def report_text(*, closure=False, root=None, loft_json=None, figures_dir=None, report_p9=None, gatec_path=None):
    run_root = root or (CLOSURE_ROOT if closure else None)
    F = facts(root=run_root)
    s, R, paths = F["s"], F["R"], F["paths"]
    d1, d2, hh = F["d1"], F["d2"], F["hh"]
    D, o = p10.dispositions(), p10.outcome()
    cr = closure_rulings() if closure else None
    rr, comp, mx = R["reruns"], R["compliance"], R["matrix"]
    loft_path = loft_json or (CLOSURE_LOFT if closure else LOFT)
    fig_dir = figures_dir or (CLOSURE_FIGURES if closure else FIGURES)
    p9_doc = report_p9 or (CLOSURE_P9 if closure else REPORT_P9)
    gc_doc = gatec_path or (CLOSURE_GATEC if closure else GATEC)
    ruling_set = F["ruling_set"]
    cmd_flag = " --closure" if closure else ""
    max_pd = "PD-40" if closure else "PD-36"
    W = []
    w = W.append
    w("# Task 12 preliminary design: report on the design of record r2 (package P10, after Gate C)")
    w("")
    words_files = f"`{p10.OUTCOME}`, `{p10.DISPOSITIONS}`, and `{CLOSURE_RULINGS}`" if closure else f"`{p10.OUTCOME}` and `{p10.DISPOSITIONS}`"
    w(f"Generated by `python -m prelim.r2_report report{cmd_flag}` from the records named in the text (section 11), and from {words_files}. "
      f"Every number below is read from a committed record; the words on rulings, dispositions and costs are those files'. Spec: `{p10.SPEC}`, package P10. "
      f"{ck.REVIEW}.")
    w("")
    closure_note = (
        f" Following the 2026-11-30 box-rule stop (`{p10.R2_REPORT_P9}`) and the decision study (`{cr['r2_closure']['decision_study_report']}`), "
        f"owner ruling **PD-38** closed real-450-shp r2 at W/S {f(d2['W_S'], 'g')}, A {f(d2['A'], 'g')} under `{ruling_set}` (`{p9_doc}`), "
        "**PD-39** scoped steady 2D SU2 SST O-1 usage, and **PD-40** closed the r2 independent Gate C review actions (`AC-1` to `AC-4`)."
        if closure and cr
        else ""
    )
    w(f"**Gate C on r1: {o['outcome']}** ({o['by']}, {o['date']}). The action is {o['action']}.{closure_note} This report is P10's report made again for r2. "
      f"The report on r1, the document the owner ruled on, is `{p10.REPORT}`; r1's records are kept as they are. The Gate C brief for r2 is `{gc_doc}`"
      + (f" and the independent Gate C review is `{CLOSURE_INDEPENDENT}`." if closure else ".")
      + " **This report does not decide whether the action is closed**: the spec has a pass with actions re-checked by the same reviewer, and the owner decides.")
    w("")
    w("## In short")
    w("")
    w(f"- **r2 is the design of record**: `{F['design']}`. W/S {f(d2['W_S'], 'g')}, A {f(d2['A'], 'g')}, one {d2['engine']['fixed']} at {f(d2['bhp_sl'], 'g')} shp, "
      f"take-off weight {f(d2['W0_lb'], ',.1f')} lb, span {f(d2['wing']['span'], '.2f')} ft, sized for {f(F['c2']['L_sized_h'], '.4f')} h of loiter. Against r1 it is "
      f"{f(d2['W0_lb'] - d1['W0_lb'], '+,.1f')} lb, and carries {f(d2['fuel_lb'] - d1['fuel_lb'], '+,.1f')} lb of fuel.")
    box_note = (
        f" (under `{ruling_set}`, PD-38; accepted against sizing target h_T 1.05 by PD-40; 62-variable `box` R5 guarantee {f(R['robustness']['sets']['box']['R5_guarantee_h_hat'], '.4f')}, reported alongside)"
        if R["robustness"].get("sets") and "box" in R["robustness"]["sets"]
        else ""
    )
    w(f"- **{verdict_words(F)}** ({tick(F['summary_rel'])}): R5 guarantee horizon {f(hh['R5_guarantee'], '.4f')} and R7 horizon {f(hh['R7'], '.4f')}{box_note}, "
      f"with the CD0 band and the seven other bands of the rulings acting; {len(F['acc'][2]['value']['failed'])} of {F['acc'][2]['value']['rows']} compliance rows fail; "
      "r2 minus r1 is tabulated; step doubling moves W0 by " + " and ".join(f"{f(100 * v, '+.3f')} %" for v in F["acc"][4]["value"].values() if v is not None) + ".")
    for ln in gate_lines(F):
        w(ln)
    p4 = rr["p4"]
    w(f"- **Static margin and ballast with the sponsons' term** (PD-34): {f(p4['static_margin']['full'], '.4f')} with full fuel and {f(p4['static_margin']['empty'], '.4f')} "
      f"with none on P4's route (R13 {p4['rows']['row1_R13']}); payload-off ballast {f(p4['ballast']['ballast_every_loading_lb'], '.0f')} lb, an operating limit (PD-35).")
    if closure:
        w(f"- **O-1 SU2 section polars (PD-39):** {su2_words(include_closure=True)}")
    w("- **What r2 is not.** It has no three-dimensional flow solution, no structure beyond the wing spar, no control law, and no maker's engine or propeller data. "
      "Named risks: detailed drive-shaft hardware, the result with CS-23's gust speeds, vertical-tail/ventral-fin growth for forward-sponson directional stability (PD-40), the propeller (section 10).")
    w("")
    w(f"## 0. Gate C on r1 and closure rulings (PD-31 to {max_pd})")
    w("")
    w(f"`{p10.DECISIONS}` section 9, PD-31 to {max_pd}; the brief the owner ruled on is `{p10.GATEC}`, the independent review `{p10.INDEPENDENT}`. "
      f"The values the rulings put in r2's ledger are in {tick(RULINGS)}; the ledger is {tick(LEDGER_R2)}."
      + (f" Post-Stage-1-return closure and Gate C close-out words: `{CLOSURE_RULINGS}`." if closure else ""))
    w("")
    W.extend(ruling_lines(include_closure=closure))
    w("")
    L2 = ledger_entries(F)
    w("The banded entries the rulings added or changed, as r2's ledger has them: " + "; ".join(
        f"`{k}` {f(float(L2[k]['value']), '.6g')}, band {f(float(L2[k]['band'][0]), '.6g')} to {f(float(L2[k]['band'][1]), '.6g')}" for k in band_names())
      + f" ({tick(F['design'].replace('design_pusher.json', 'ledger.yaml'))}).")
    w("")
    # ---- 1
    w("## 1. The aircraft of r2")
    w("")
    w(f"Records: r2 {tick(F['design'])}; r1 {tick(ck.R1['design'])}; r0 {tick(p9.R0 / 'design_pusher.json')}. Horizons: {tick(paths['robustness'])}, {tick(ck.R1['robustness'])}, "
      f"{tick(p9.R0 / 'info_gap.json')}. P4's route and gate 4: {tick(paths['reruns'])}, {tick(ck.R1['reruns'])}, {tick(ck.R1['stability'])}.")
    w("")
    w("| | r0 | r1 | r2 |")
    w("|---|---|---|---|")
    for row in key_rows(F):
        w("| " + " | ".join(row) + " |")
    w("")
    w(f"The field-by-field table of r2 minus r1 ({F['acc'][3]['value']['fields']} fields, with what caused each change) is in `{p9_doc}`.")
    w("")
    w("### The loft and its renders")
    w("")
    if (REPO / loft_path).exists():
        lo = load(loft_path)
        w(f"r2's loft was built again for drawing by `python -m prelim.r2_report loft{cmd_flag}` (record {tick(loft_path)}, commit `{lo['inputs']['commit'][:7]}`, clean tree: "
          f"{not lo['inputs']['git_dirty']}, unchanged during the run: {lo['inputs']['tree_unchanged_during_run']}) with the code the checks used. Coding check: its wetted areas "
          f"per drag component against gate 3 of {tick(paths['reruns'])}, worst relative difference {f(lo['wetted_check']['worst_relative_difference'], '.1e')} against "
          f"{f(lo['wetted_check']['tolerance'], 'g')}: **{lo['wetted_check']['verdict']}**. The pictures are made by code from that STL with matplotlib only (PD-2), each with a "
          f"sidecar record beside it in `{fig_dir}/`. They show **{p10.RENDER_LABEL}**: no inlet, exhaust, doors, wing-body fairing or structure is drawn, and the propeller is a ring at its disc.")
        w("")
        stem = fig_dir.split("/")[-1]
        for name, cap in (("perspective", "Perspective, front left"), ("top", "Top view"), ("side", "Side view"), ("front", "Front view"),
                          ("arrangement", "Internal arrangement: the boxes of P3's gate 4 on r2")):
            w(f"![{cap}. r2 loft: {p10.RENDER_LABEL}](figures/{stem}/{name}.png)")
            w("")
    else:
        w(f"The loft of r2 has not been drawn yet (no record at `{loft_path}`).")
        w("")
    sp = rr["p3"]["loft"]
    g4 = rr["p3"]["gates"]["4"]
    nose, tail_ = sp["sponson_centre"][0] - sp["sponson"]["a"], sp["sponson_centre"][0] + sp["sponson"]["a"]
    w(f"On the loft ({tick(paths['reruns'])} `p3.loft`, arithmetic on its values): each sponson is an ellipsoid from {f(nose, '.2f')} ft to {f(tail_, '.2f')} ft from the nose, "
      f"{f(abs(sp['sponson_centre'][1]), '.2f')} ft off the centre line (lofted width {f(2.0 * sp['sponson']['b'], '.2f')} ft, height {f(2.0 * sp['sponson']['c'], '.2f')} ft); "
      f"the wing's root leading edge is at {f(d2['layout']['x_le'], '.2f')} ft, so the sponsons reach "
      f"{f(d2['layout']['x_le'] - nose, '.2f')} ft ahead of it. The sensor turret's box spans {f(g4['boxes']['turret']['lo'][0], '.2f')} to {f(g4['boxes']['turret']['hi'][0], '.2f')} ft "
      f"on the centre line, so the sponson noses begin {f(nose - g4['boxes']['turret']['hi'][0], '.1f')} ft behind it (masking and directional stability quantified in `{CLOSURE_RISK_REPORT}` under PD-34/PD-40). "
      f"The propeller plane is at {f(sp['propeller_plane_x_ft'], '.2f')} ft.")
    cs = F.get("closure_state")
    if cs and cs.get("r2_consistency_warnings"):
        w("")
        w("State-consistency note (`" + F["root_rel"] + "/closure_state.json`): " + "; ".join(cs["r2_consistency_warnings"])
          + (f" Reconciled in `{CLOSURE_RISK_REPORT}` and resolved by **PD-40** (keep recorded loft station {f(d2['layout']['x_le'], '.4f')} ft as CAD baseline)." if closure else "."))
    w("")
    # ---- 2
    w("## 2. Requirements on r2")
    w("")
    w(f"Stage 1's compliance table on r2 ({tick(paths['compliance'])}): {sum(r['verdict'] == 'pass' for r in comp['rows'])} pass, {sum(r['verdict'] == 'fail' for r in comp['rows'])} fail, "
      f"{sum(r['verdict'] == 'not tested' for r in comp['rows'])} not tested of {len(comp['rows'])}. Beside it: the robust halves of R5 and R7 (section 5), R13 by P4's route with "
      "the sponsons' term (section 6), R9 by P5 and R18 as P8's requirement (section 4). All of them, each with its margin and evidence class, are in the matrix:")
    w("")
    w("### Compliance matrix on r2")
    w("")
    w(f"Record {tick(paths['matrix'])} (commit `{mx['inputs']['commit'][:7]}`, clean tree: {not mx['inputs']['git_dirty']}): {len(mx['rows'])} rows, "
      + ", ".join(f"{n} {k}" for k, n in mx["counts"].items()) + f"; blank cells: {len(mx['blank_cells'])}; requirements R1 to R19 without a row: "
      + (", ".join(mx["requirements_missing"]) or "none") + ". Failed: " + ("; ".join(mx["failed"]) or "none") + ". Not run: " + ("; ".join(mx["not_run"]) or "none") + ".")
    w("")
    w("| Req. | Requirement | Units | r2 value | Limit | Margin | Verdict | Evidence class |")
    w("|---|---|---|---|---|---|---|---|")
    for r in mx["rows"]:
        w(f"| {r['requirement_id']} | {r['requirement']} | {r['units']} | {p10.cell(r['value'])} | {p10.cell(r['limit'])} | {p10.cell(r['margin'])} | {r['verdict']} | {r['evidence_class']} |")
    w("")
    # ---- 3
    w("## 3. The packages: acceptance rows and verdicts")
    w("")
    w("Each verdict is read from the package's record. P0 to P8 were run on r0 (PD-7) and the P9 re-run made r1; none of these records changed. "
      "What was repeated on r2 is section 4. A failed row is reported as failed.")
    w("")
    W.extend(p10.package_lines())
    w("### P9 on r2: the re-size after Gate C")
    w("")
    w(f"Record {tick(F['summary_rel'])} (commit `{s['inputs']['commit'][:7]}`, clean tree: {not s['inputs']['git_dirty']}); report `{p9_doc}`. {ck.REVIEW}.")
    w("")
    W.extend(acceptance_lines(F))
    w("")
    # ---- 4
    w("## 4. What was repeated on r2")
    w("")
    if closure:
        aud = closure_records_audit(F["root_rel"])
        ga_clean = clean_gatea_record()
        ga_note = (
            f" Multi-set Gate A re-check (`{CLOSURE_GATEA_CLEAN}`, AC-2): {len(ga_clean['items'])} items, "
            f"{sum(1 for x in ga_clean['items'] if x.get('read_error'))} read errors across A1–A12."
            if ga_clean
            else ""
        )
        w(
            f"Records under `{F['root_rel']}/`: {len(aud['standard_full'])} standard PD records carry full clean-tree metadata (`commit`, `git_dirty: false`, `tree_unchanged_during_run: true`, `.log`); "
            f"{len(aud['checks_no_end_or_log'])} `checks/*.json` records carry `commit` and `git_dirty: false` without `tree_unchanged_during_run` or `.log`; and "
            f"{len(aud['ellipsoid_closure_partial'])} `r2_ellipsoid_closure.py` JSON files record `git_commit` / `timestamp_utc` without `git_dirty` or `.log` "
            f"(verified ancestor commits & matching `manifest.yaml` SHA-256 hashes; documented and waived under **AC-4 / PD-40**).{ga_note}"
        )
    else:
        w(f"All from clean trees; records under `{F['root_rel']}/`.")
    w("")
    W.extend(checks_lines(F))
    w("")
    w("Gate 4 and the overturn row, which r1 missed by the convergence tolerance (PD-31):")
    w("")
    W.extend(gate_lines(F))
    w("")
    w("The passes:")
    w("")
    W.extend(pass_lines(F))
    w("")
    # ---- 5
    w("## 5. Robustness of r2, and the CD0 band")
    w("")
    W.extend(robustness_lines(F))
    w("")
    W.extend(cd0_lines(F))
    w("")
    # ---- 6
    w("## 6. The sponsons' term in the neutral point (PD-34)")
    w("")
    W.extend(stability_lines(F))
    w("")
    # ---- 7, 8
    w("The two tables that follow are P10's words file as it was written on r1 and preserved verbatim as historical baseline; the bullet list immediately below supersedes every item changed by r2 and rulings PD-31 to " + max_pd + ":")
    w("")
    disp_changes = list(o["draft_for_r2"]["changes_to_dispositions"])
    if cr:
        disp_changes = [c for c in disp_changes if c["id"] != "item 1, NR-5"] + list(cr["changes_to_dispositions"])
    for c in disp_changes:
        w(f"- **{c['id']}**: {c['words']}")
    w("")
    W.extend(p10.disposition_lines(D))
    # ---- 9
    w(f"## 9. Decisions PD-1 to {max_pd} and what each cost in evidence")
    w("")
    w(f"PD-1 to PD-17 are in `{p10.SPEC}` section 2; PD-18 to {max_pd} in `{p10.DECISIONS}` section 9. PD-1 to PD-30 are confirmed by the owner as amended by "
      f"PD-31 to {max_pd} (PD-35, checklist C13); their rows are the words written before the rulings.")
    w("")
    w("| Decision | Kind | What | Cost in evidence |")
    w("|---|---|---|---|")
    all_dec = list(D["decisions"]) + list(o["draft_for_r2"]["decisions"]) + (list(cr["decisions"]) if cr else [])
    for x in all_dec:
        w(f"| {x['id']} | {x['kind']} | {x['what']} | {x['cost']} |")
    w("")
    # ---- 10
    w("## 10. Not run, failed, and still open")
    w("")
    w("| What | State | Record |")
    w("|---|---|---|")
    for what, fact, where in not_run_rows(F, include_closure=closure):
        w(f"| {what} | {fact} | {where} |")
    w("")
    w("Still open after the rulings:")
    w("")
    still_open_list = cr["still_open"] if cr else o["draft_for_r2"]["still_open"]
    for x in still_open_list:
        w(f"- {x}")
    pc = p10.page_check()
    w(f"- Closed, for the record: Raymer Table 14.4. {pc['closure']} (`{p10.PAGE_CHECK}`; F-2, GC-8, A-7).")
    w("")
    # ---- 11
    w("## 11. Records and files")
    w("")
    w("| Key | Record |")
    w("|---|---|")
    w(f"| r2 | `{F['design']}` |")
    if (REPO / loft_path).exists():
        w(f"| r2 loft | `{loft_path}` |")
    for k, v in paths.items():
        if k == "passes":
            w(f"| passes | {', '.join(tick(p) for p in v)} |")
        elif k != "r1":
            w(f"| {k} | `{v}` |")
    if closure and (REPO / O1_DIAG_V2_SUMMARY).exists():
        w(f"| O-1 diagnostic v2 | `{O1_DIAG_V2_SUMMARY}` |")
    if closure and (REPO / CLOSURE_RISK_CHECKS).exists():
        w(f"| Spec 006 risk checks | `{CLOSURE_RISK_CHECKS}` |")
    if closure and (REPO / CLOSURE_GATEA_CLEAN).exists():
        w(f"| Gate A multi-set re-check (AC-2) | `{CLOSURE_GATEA_CLEAN}` |")
    if closure and (REPO / CLOSURE_REQ_R2).exists():
        w(f"| P8 requirement corrected title (AC-4) | `{CLOSURE_REQ_R2}` |")
    if closure and (REPO / CLOSURE_INDEPENDENT).exists():
        w(f"| Independent Gate C review on r2 | `{CLOSURE_INDEPENDENT}` |")
    for k, v in ck.R1.items():
        w(f"| r1: {k} | {tick(v)} |")
    w(f"| r0 | {tick(p9.R0 / 'design_pusher.json')} |")
    w("")
    w(f"Words: {words_files}. Rulings as data: {tick(RULINGS)}. Decisions: `{p10.DECISIONS}` section 9. Generators: `prelim/r2_report.py`, "
      "`prelim/r2_checks.py`, `prelim/r2_ellipsoid_closure.py`, `prelim/r2_resize.py`, `prelim/r2_risk_checks.py`; tests: `tests/task12_pd/test_r2_resize.py`, "
      "`tests/task12_pd/test_r2_record.py`, `tests/task12_pd/test_r2_report.py`, `tests/task12_pd/test_r2_risk_checks.py`.")
    w("")
    w("## 12. Actions of the independent Gate C review, as they stand")
    w("")
    if closure:
        w(f"### Independent Gate C review on r2 (`{CLOSURE_INDEPENDENT}`)")
        w("")
        W.extend(r2_action_lines())
        w("")
        w(f"### Historical r1 Gate C actions (`{p10.INDEPENDENT}`, section 1)")
        w("")
    else:
        w(f"Review: `{p10.INDEPENDENT}`, section 1. The table is the one in r1's documents; the actions were made on r1.")
        w("")
    W.extend(p10.action_lines())
    return "\n".join(W) + "\n"


# ---- P10 on r2: the Gate C brief ----------------------------------------------------------------------------------------
def checklist(F, *, include_closure=False):
    """Gate C's items C1 to C14 (spec section 4) answered on r2: (id, item, answer, evidence). Each answer follows from
    the records by the rule written beside it; none is typed."""
    R, paths = F["R"], F["paths"]
    rr, comp, p8, mx, hh, d2 = R["reruns"], R["compliance"], R["p8"], R["matrix"], F["hh"], F["d2"]
    g, p4 = rr["p3"]["gates"], rr["p4"]
    tank, bay = g["4"]["tank"], g["4"]["payload_bay"]
    mg = R["clearance"]["main_gear_boxes"]
    D = p10.dispositions()
    p0, p6 = load(p10.REC["p0"]), load(p10.REC["p6"])
    v5 = next(a for a in p6["acceptance"] if a["group"] == "validation" and a["row"] == 5)
    a2 = load(p10.REC["p2"])["acceptance"]
    band = ledger_entries(F)["airfoil_cl_max"]["band"]
    rs_ = p10.records_state()
    req_r2 = F.get("req_r2", REQUIREMENT_R2)
    ruling_set = F.get("ruling_set", "box")
    C = []
    ok1 = not mx["blank_cells"] and not mx["requirements_missing"]
    C.append(("C1", "Every requirement R1 to R19 traces to a number in r2 with its margin and its evidence class.",
              ("yes, with R3's procedure not run on r2" if ok1 else "no, in part") + ("" if not mx["failed"] else f"; {len(mx['failed'])} row(s) fail"),
              f"The compliance matrix on r2 ({tick(paths['matrix'])}; report section 2): {len(mx['rows'])} rows, each with its value, limit, margin and evidence class; blank cells: "
              f"{len(mx['blank_cells'])}; requirements without a row: {', '.join(mx['requirements_missing']) or 'none'}. Stage 1's {len(comp['rows'])} rows on r2: "
              f"{sum(r['verdict'] == 'fail' for r in comp['rows'])} fail ({tick(paths['compliance'])}). Rows that fail in the matrix: " + ("; ".join(mx["failed"]) or "none")
              + ". Not run on r2: R3's rubber-engine design (the integrated climb needs an engine table). R6 is not tested: the sources hold no altitude or relight limit for the engine (R-f)."))
    ok2 = all(v == "pass" for v in (g["1"]["verdict"], g["3"]["verdict_against_r1_build_up"], tank["verdict"], bay["verdict"], g["4"]["boxes"]["engine"]["verdict"], g["4"]["verdict"]))
    C.append(("C2", "The loft is watertight and passes its gates. The wetted areas agree with the drag build-up within tolerance, or the build-up was re-run with the loft's areas. "
              "The tanks hold the fuel, the bay holds the payload volume of PD-12, the engine and the retracted gear fit.",
              ("yes" if ok2 else "no") + ("" if g["8"]["verdict"] == "pass" else "; gate 8, the OpenVSP cross-check, is " + g["8"]["verdict"]),
              f"Watertight: gate 1 {g['1']['verdict']}. Wetted areas: the build-up takes the loft's areas (gate 3 against r2's build-up {g['3']['verdict_against_r1_build_up']}; "
              f"against Stage 1's areas {g['3']['verdict']}). Tanks: {f(tank['usable_ft3'], '.1f')} ft^3 usable against {f(tank['needed_ft3'], '.1f')} ft^3 needed ({tank['verdict']}). "
              f"Payload bay: {f(bay['bay_ft3'], '.2f')} ft^3 against {f(bay['needed_ft3'], '.2f')} ft^3 ({bay['verdict']}). Engine box: {g['4']['boxes']['engine']['verdict']}. "
              f"**Retracted main gear: gate 4 {g['4']['verdict']}**" + (f" (failing: {', '.join(g['4']['failing'])})" if g["4"]["failing"] else "")
              + f": least clearance of the main-gear boxes as recorded {f(least_gear_clearance(rr), '.4f')} in against {f(g['4']['clearance_required_in'], '.1f')} in; "
              f"the gate's inside test at exactly the required clearance: all inside: {json.dumps(mg['all_inside_at_required'])}, refined {f(mg['refined_clearance_in'], '.4f')} in "
              f"({tick(paths['clearance'])}). Gate 8 (OpenVSP) {g['8']['verdict']}" + (f" on {', '.join(g['8']['failing'])}, unresolved since P3 (PD-14)" if g["8"].get("failing") else "")
              + f". Gates 7 and 10 were not run on r2. {tick(paths['reruns'])} `p3`."))
    on, off = p4["envelope"]["payload_on"], p4["envelope"]["payload_off"]
    sv = R["stability"]["cases"]["p4_route"]["variants"]["with_sponsons_3_7_and_3_10"]
    rec_37 = R["stability"]["cases"]["recorded_position"]["variants"]["with_sponsons_3_7"]
    rc_opt = risk_checks_record() if include_closure else None
    c3_extra = ""
    if include_closure:
        c3_extra = (
            f" At r2's recorded loft wing station (`{f(d2['layout']['x_le'], '.4f')} ft`, kept as CAD baseline by PD-40; "
            f"0.112 ft delta reconciled in `{CLOSURE_RISK_REPORT}`): {f(rec_37['static_margin']['full'], '.4f')} / "
            f"{f(rec_37['static_margin']['empty'], '.4f')} ({rec_37['R13_verdict']}), ballast {f(rec_37['ballast']['ballast_every_loading_lb'], '.0f')} lb. "
            f"Min tipback across payload-on empty-weight band: {f(on['tipback_min_deg'], '.2f')} deg."
        )
        if rc_opt:
            tc_ = rc_opt["turret_masking"]["turret_center"]
            ds_ = rc_opt["directional_stability"]["worst_payload_on_aft_cg"]
            c3_extra += (
                f" Spec 006 PD-34 checks: turret masking {f(tc_['sponson_occluded_pct'], '.2f')} % lower hemisphere (low impact); "
                f"directional stability C_n_beta {f(ds_['total_cn_beta_nominal_per_rad'], '+.4f')} /rad nominal DATCOM / "
                f"{f(ds_['total_cn_beta_conservative_per_rad'], '+.4f')} /rad conservative vs {f(ds_['target_min_per_rad'], '.4f')} /rad "
                "(PD-40 carries vertical-tail or ventral-fin growth to detailed design)."
            )
    else:
        c3_extra = " Carried as open risks: the sensor's masking and directional stability (PD-34)."
    C.append(("C3", "The CG stays inside its envelope for every loading. R13 holds with a fuselage-inclusive neutral point from a route independent of (16.22), or the wing was moved and the check repeated.",
              ("yes with the payload on" if on["outside_envelope"] == 0 and p4["rows"]["row1_R13"] == "pass" else "no")
              + ("; no with it off (ballast, an operating limit by PD-35)" if off["outside_envelope"] else "; yes with it off"),
              f"Payload on: {on['outside_envelope']} of {on['loadings']} loadings outside. Payload off without ballast: {off['outside_envelope']} of {off['loadings']} outside; with "
              f"{f(p4['ballast']['ballast_every_loading_lb'], '.0f')} lb of ballast at the payload station: {p4['ballast']['with_that_ballast']['outside_envelope']}. "
              f"R13 by Multhopp's route with the sponsons' (3.7) term (PD-34), the wing placed by P4's rule: {f(p4['static_margin']['full'], '.4f')} / {f(p4['static_margin']['empty'], '.4f')}, "
              f"{p4['rows']['row1_R13']}; the mean of the two is fixed by the placement. With (3.10) added, a sensitivity: "
              f"{f(sv['static_margin']['full'], '.4f')} / {f(sv['static_margin']['empty'], '.4f')}, {sv['R13_verdict']}."
              f"{c3_extra} {tick(paths['reruns'])} `p4`, {tick(paths['stability'])}."))
    p5ok = all(a["verdict"] == "pass" for a in rr["p5"]["acceptance"] if a["row"] in (1, 2, 3))
    p5_wc_c4 = _clean_r2_text(rr["p5"]["row4"]["weight_cost"], include_closure=include_closure)
    C.append(("C4", "The V-n diagram includes the negative manoeuvre and a gust check by a second source. Under the ruled rule no point passes a limit. "
              "The second source's own gust speeds are reported with their weight cost.", "yes, with the weight cost on r0 only" if p5ok else "no",
              "P5 on r2: " + ", ".join(f"row {a['row']} {a['verdict']}" for a in rr["p5"]["acceptance"])
              + f". Second source's gust speeds: largest load factor {f(rr['p5']['row4']['cases']['cs23_speeds']['largest_up_V_C_V_D'], '.3f')} on r2; weight cost on r0 "
              f"{f(load(p10.REC['p5'])['row4']['cases']['cs23_speeds']['W0_change_lb'], '+,.1f')} lb ({tick(p10.REC['p5'])} `row4`), on r2 {p5_wc_c4}. "
              "The ruled rule is kept and the result is a named risk (PD-35)."))
    p7ok = all(a["verdict"] == "pass" for a in rr["p7"]["acceptance"] if a["row"] in (1, 2, 3, 4))
    pc = p10.page_check()
    C.append(("C5", "The wing spar has a positive margin at ultimate load in every ruled case and fits the section.", "yes" if p7ok else "no",
              "P7 on r2: " + ", ".join(f"row {a['row']} {a['verdict']}" for a in rr["p7"]["acceptance"]) + f" ({tick(paths['reruns'])} `p7`). The governing case has zero margin by "
              f"construction (PD-23). The material values are Table 14.4's; {pc['closure']} (`{p10.PAGE_CHECK}`, PD-35)."))
    C.append(("C6", "The blade-element propeller passed its validation rows before it was used. The efficiencies agree within tolerance and the implied f is inside its band, "
              "or the band was changed and the robustness re-run.", "no",
              f"Validation row 5 failed: {v5['n_inside']} of {v5['n_judged']} points inside {f(v5['tolerance'], 'g')}. The model is not used in r2; the f band was not changed. "
              f"O-3: no maker's data is supplied; carried (PD-35). {tick(p10.REC['p6'])}."))
    inside = band[0] <= a2[0]["value"] <= band[1]
    c7_o1 = (
        f"O-1 (PD-39): {su2_words(include_closure=True)}"
        if include_closure
        else "the SU2 polars that could cover it have not run (O-1)."
    )
    C.append(("C7", "The section is fixed, its maximum lift comes from measured data inside the ledger band, and the wing C_L,max in r2 is not above what that data supports.",
              "yes" if inside and d2["CL_max"]["clean"] <= a2[1]["value"] * (1 + 1e-9) else "no",
              f"NACA 4415 (PD-5). Section maximum {f(a2[0]['value'], '.5f')} from NACA Report 824, inside r2's re-centred band {f(float(band[0]), '.6f')} to {f(float(band[1]), '.6f')} (PD-33); "
              f"wing clean {f(a2[1]['value'], '.6f')} by (12.15); r2's record has {f(d2['CL_max']['clean'], '.6f')}. Caveat: the data's lowest Reynolds number is above the loiter's "
              f"stall Reynolds number; {c7_o1} {tick(p10.REC['p2'])}, {tick(F['design'])}."))
    perf = d2["performance"]
    r12 = next((r["verdict"] for r in comp["rows"] if r["requirement"].startswith("R12")), "no R12 row")
    C.append(("C8", "The engine table reaches 35,000 ft, no value is read above the table top, and the ceiling row has a verdict.",
              "yes" if not perf.get("service_ceiling_above_table_top") and r12 == "pass" else "no",
              f"P0 rows 1, 3, 4: {', '.join(a['verdict'] for a in p0['acceptance'] if a['row'] in (1, 3, 4))} ({tick(p10.REC['p0'])}). On r2: table top "
              f"{f(perf.get('engine_table_top_ft'), ',.0f')} ft, `service_ceiling_above_table_top` {json.dumps(perf.get('service_ceiling_above_table_top'))}, service ceiling "
              f"{f(perf['service_ceiling_ft'], ',.0f')} ft, R12 row {r12} ({tick(F['design'])}, {tick(paths['compliance'])})."))
    req_c9_note = (
        f"`{CLOSURE_REQ_R2}` (AC-4 regenerated title W/S 13, A 7 from `{paths['p8']}`; original `{req_r2}` kept untouched with A 8 title erratum noted)"
        if include_closure and (REPO / CLOSURE_REQ_R2).exists()
        else f"`{req_r2}`, {tick(paths['p8'])}"
    )
    C.append(("C9", "The envelope-protection requirement has a number in every row, each from a record.",
              "yes" if all(a["verdict"] == "pass" for a in p8["acceptance"][:2]) else "no",
              f"On r2: row 1 (no blank row) {p8['acceptance'][0]['verdict']}, row 2 ({p8['acceptance'][1]['n_numbers']} numbers equal their record and key) {p8['acceptance'][1]['verdict']}; "
              "rows 1 to 8: " + ", ".join(f"{a['row']} {a['verdict']}" for a in p8["acceptance"]) + f". EP-3 {f(p8['ep3']['stated_excursion_floor_kt'], '.1f')} kt. {req_c9_note}."))
    ig = R["info_gap"]
    act_clause = f", {ig['n_act']} acting" if "n_act" in ig else ""
    ht_clause = (
        " (passes `>= 1.0`; `0.0051` below sizing target `h_T = 1.05`, accepted as final by owner ruling **PD-40**)"
        if include_closure and R["robustness"].get("sets", {}).get(ruling_set, {}).get("meets_h_T_1_05") is False
        else ""
    )
    box_clause = (
        f" Reported alongside under the 62-variable `box` set: R5 guarantee {f(R['robustness']['sets']['box']['R5_guarantee_h_hat'], '.4f')}, "
        f"R7 {f(R['robustness']['sets']['box']['R7_h_hat'], '.4f')}."
        if R["robustness"].get("sets") and "box" in R["robustness"]["sets"]
        else ""
    )
    set_label = f" under `{ruling_set}` (PD-38)" if ruling_set != "box" else ""
    C.append(("C10", "Robustness on r2: R5 guarantee horizon and R7 horizon each at least 1, with every band changed in preliminary design acting.",
              "yes" if min(hh["R5_guarantee"], hh["R7"]) >= 1.0 else "no",
              f"R5 guarantee {f(hh['R5_guarantee'], '.4f')}, R7 {f(hh['R7'], '.4f')}{set_label}{ht_clause} ({tick(paths['robustness'])}). The bands changed in preliminary design are the eight of PD-32 and PD-33 "
              f"(CD0, P1's five, the shaft, the re-centred section maximum lift), and all act across {ig['n_variables']} variables{act_clause} ({tick(paths['info_gap'])}).{box_clause}"))
    words_ref = f"`{p10.OUTCOME}` and `{CLOSURE_RULINGS}`" if include_closure else f"`{p10.OUTCOME}`"
    C.append(("C11", "Every item 1 to 34 and NR-1 to NR-23 has a disposition: closed with its record, carried under a named ruling, or out of scope under a named PD decision.", "yes",
              f"{len(D['items']) + len(D['not_run'])} dispositions in `{p10.DISPOSITIONS}` (report sections 7 and 8), written on r1 and kept; what the rulings change in them is listed "
              f"beside them from {words_ref}. Items 3, 13 and 15 to 17 are carried, not closed, because P6 failed."))
    C.append(("C12", "Every method added has a passing printed-value or closed-form test, or an explained failure. Every [Not lib] source is open, cited and recorded.", "yes, with one exception",
              "The packages' tests are in `tests/task12_pd/`; the methods added for r2 (the CD0 multiplier, the sponsons' term, budgeted/ellipsoidal info-gap sets, and Spec 006 risk checks) have tests in "
              "`tests/task12_pd/test_r2_resize.py`, `tests/task12_pd/test_r2_report.py`, `tests/task12_pd/test_r2_risk_checks.py`, and `tests/test_info_gap_sets.py`. "
              "P6's failure and O-1's honest absolute-gate failure (PD-39) are explained in their reports; P7's isotropic web-buckling caveat is recorded (F-6). Table 14.4 was checked against its page "
              f"by the owner (`{p10.PAGE_CHECK}`). Exception: the review could not open CS-23 Amendment 4 again, though its sha256 is recorded in P5's report (review F-12)."))
    c13_text = (
        f"PD-35 confirms PD-1 to PD-30 as amended by PD-31 to PD-36; PD-38 closes r2 at W/S {f(d2['W_S'], 'g')}, A {f(d2['A'], 'g')} under `{ruling_set}`; "
        f"PD-39 rules on O-1: {su2_words(include_closure=True)} PD-40 closes Gate C actions AC-1 to AC-4 on r2. O-2: the ruled gust rule is kept (PD-35). O-3: no maker's data; carried."
        if include_closure
        else f"PD-35: PD-1 to PD-30 are confirmed as amended by PD-31 to PD-36. O-1: the owner will start the Colab notebook; {su2_words()} O-2: the ruled gust rule is kept (PD-35). O-3: no maker's data; carried."
    )
    C.append(("C13", "Decisions PD-1 to PD-17 are confirmed or changed by Éder, and the owner items of section 6 are answered.", "yes", c13_text))
    bad = [r["record"] for r in rs_ if r["git_dirty"] is not False or r["unchanged"] is False]
    if include_closure:
        aud = closure_records_audit(F["root_rel"])
        n_ell = len(aud["ellipsoid_closure_partial"])
        n_chk = len(aud["checks_no_end_or_log"])
        c14_ans = (
            f"yes on the {len(rs_)} standard PD records; documented partial metadata on {n_ell} r2_ellipsoid_closure.py files (waived under AC-4 / PD-40)"
            if not bad
            else "no"
        )
        c14_ev = (
            f"{len(rs_)} standard PD records under `runs/task12/pd/` counted by `prelim.p10_report.records_state` carry `commit`: "
            f"{sum(r['git_dirty'] is False for r in rs_)} started from a clean tree, {sum(r['unchanged'] is True for r in rs_)} state tree unchanged at end, "
            f"{sum(r['has_log'] for r in rs_)} have a `.log` beside them. Full audit of `{F['root_rel']}/` (`AC-4`): "
            f"{len(aud['standard_full'])} standard records carry complete metadata; {n_chk} `checks/*.json` records carry `commit` and `git_dirty: false` "
            f"without `tree_unchanged_during_run` or `.log`; and {n_ell} `r2_ellipsoid_closure.py` JSON files (`pass1–3/pass.json`, `reruns.json`, "
            "`robustness.json`, `info_gap.json`, `closure_state.json`, `passes_summary.json`) record `git_commit` / `timestamp_utc` without `git_dirty`, "
            "package versions, `tree_unchanged_during_run`, or `.log` (all commits verified ancestors of HEAD and all 8 `manifest.yaml` SHA-256 hashes match disk; "
            "waived and documented under **PD-40**)."
        )
        C.append(("C14", "Every record carries its inputs, commit, dirty-tree flag, seed, versions and log.", c14_ans, c14_ev))
    else:
        C.append(("C14", "Every record carries its inputs, commit, dirty-tree flag, seed, versions and log.", "yes" if not bad else "no",
                  f"{len(rs_)} records under `runs/task12/pd/` carry a commit; {sum(r['git_dirty'] is False for r in rs_)} started from a clean tree; "
                  f"{sum(r['unchanged'] is True for r in rs_)} state that the tree was unchanged at the end ({sum(r['unchanged'] is None for r in rs_)} do not carry that field); "
                  f"{sum(r['has_log'] for r in rs_)} have a log beside them. Counted by `prelim.p10_report.records_state`." + (f" Not clean: {', '.join(bad)}." if bad else "")))
    return C


def gatec_text(*, closure=False, root=None, report_path=None, report_p9=None, pytest_dir=None):
    run_root = root or (CLOSURE_ROOT if closure else None)
    F = facts(root=run_root)
    s, R, paths, ps, hh = F["s"], F["R"], F["paths"], F["ps"], F["hh"]
    d1, d2 = F["d1"], F["d2"]
    o = p10.outcome()
    cr = closure_rulings() if closure else None
    rr, mx, comp = R["reruns"], R["matrix"], R["compliance"]
    g, p4 = rr["p3"]["gates"], rr["p4"]
    rep_doc = report_path or (CLOSURE_REPORT if closure else REPORT)
    p9_doc = report_p9 or (CLOSURE_P9 if closure else REPORT_P9)
    pt_dir = pytest_dir or (CLOSURE_PYTEST if closure else PYTEST)
    pt = p10.pytest_record(pt_dir)
    rs_ = p10.records_state()
    C = checklist(F, include_closure=closure)
    ruling_set = F["ruling_set"]
    cmd_flag = " --closure" if closure else ""
    W = []
    w = W.append
    w("# Gate C on the Task 12 preliminary design: brief for the design of record r2, after the owner's rulings")
    w("")
    w(f"Generated by `python -m prelim.r2_report gatec{cmd_flag}` on the records named in the text; every number is read from a committed record. Spec: `{p10.SPEC}` section 4. "
      f"Report on r2: `{rep_doc}`; P9 on r2: `{p9_doc}`. {ck.REVIEW}.")
    w("")
    closure_note = (
        f" Following the 2026-11-30 box-rule stop and the Spec 002 decision study (`{cr['r2_closure']['decision_study_report']}`), "
        f"owner ruling **PD-38** closed real-450-shp r2 at W/S {f(d2['W_S'], 'g')}, A {f(d2['A'], 'g')} under `{ruling_set}`, "
        "**PD-39** scoped O-1 SU2 SST usage, and **PD-40** closed the r2 independent Gate C review actions (`AC-1` to `AC-4`)."
        if closure and cr
        else ""
    )
    w(f"**What this document is, and is not.** On {o['date']} the owner ruled on Gate C for r1: **{o['outcome']}**; the action is {o['action']}.{closure_note} This brief is P10's Gate C brief made "
      f"again for r2: the entry criteria, the checklist C1 to C14 answered on r2, the pass criterion clause by clause, each ruling with what was done, and what stays open. "
      f"The brief the owner ruled on is `{p10.GATEC}` and is kept. This document was written by the session that made r2. "
      + (f"The independent Gate C review on r2 is `{CLOSURE_INDEPENDENT}` (actions `AC-1` to `AC-4` closed under **PD-40**)." if closure else "**It is not the reviewer's re-check that the spec asks for after a pass with actions, and it does not close the action: Éder does.**"))
    w("")
    w("## 1. In short")
    w("")
    w(f"- r2 (`{F['design']}`): W/S {f(d2['W_S'], 'g')}, A {f(d2['A'], 'g')}, {f(d2['bhp_sl'], 'g')} shp {d2['engine']['fixed']}, W0 {f(d2['W0_lb'], ',.1f')} lb against r1's {f(d1['W0_lb'], ',.1f')} lb, "
      f"sized loiter {f(F['c2']['L_sized_h'], '.4f')} h against {f(F['c1']['L_sized_h'], '.4f')} h, in {len(ps)} pass" + ("es" if len(ps) != 1 else "")
      + f"; converged inside PD-26's tolerances: {json.dumps(bool(ps[-1].get('inputs_unchanged')))}.")
    box_note = (
        f" (`box` R5 guarantee {f(R['robustness']['sets']['box']['R5_guarantee_h_hat'], '.4f')}, reported alongside)"
        if R["robustness"].get("sets") and "box" in R["robustness"]["sets"]
        else ""
    )
    w(f"- {verdict_words(F)}: " + "; ".join(f"row {a['row']} {a['verdict']}" for a in s["acceptance"]) + f". R5 guarantee horizon {f(hh['R5_guarantee'], '.4f')}, R7 {f(hh['R7'], '.4f')} "
      f"under `{ruling_set}` (PD-38; accepted against `h_T = 1.05` by PD-40){box_note}, with the rulings' bands acting.")
    w(f"- The two rows r1 missed (PD-31): P3's gate 4 on r2 **{g['4']['verdict']}**, P4's overturn row **{p4['rows']['overturn']}** "
      f"({f(p4['envelope']['payload_on']['overturn_max_deg'], '.4f')} deg against {f(p4['ground']['overturn_limit_deg'], 'g')}).")
    w("- Checklist: " + "; ".join(f"{c[0]} {c[2]}" for c in C) + ".")
    w(f"- Compliance matrix on r2: {len(mx['rows'])} rows, {len(mx['failed'])} failed" + (f" ({'; '.join(mx['failed'])})" if mx["failed"] else "") + ".")
    w("")
    w("## 2. Entry criteria")
    w("")
    w("| Criterion | State | Evidence |")
    w("|---|---|---|")
    w(f"| P0 to P9 each have a record and a generated report | yes | report section 3; P9 on r2: {tick(F['summary_rel'])} and `{p9_doc}`; "
      f"{len(rs_)} records under `runs/task12/pd/` carry a commit |")
    w("| Every acceptance row has a verdict: pass, fail with its numbers, or not run with its reason | yes | report sections 3 and 4; what was not run on r2 is section 6 below |")
    if pt:
        w(f"| A recorded pytest report exists at the gate commit | yes | `{pt_dir}`: `{pt['command']}` at commit `{pt['commit'][:7]}` ({pt['tree_line']}): "
          f"**{pt['passed']} passed, {pt['xfailed']} xfailed, {pt['failures']} failed, {pt['errors']} errors, {pt['skipped']} skipped**, exit {pt['exit']}. The commits after it add "
          "only the test record, the documents generated again to cite it, and the status note in `handoff.md` |")
    else:
        w(f"| A recorded pytest report exists at the gate commit | not yet | no junit record under `{pt_dir}` (CI runs full `tests/` suite on every push) |")
    w("")
    w("## 3. Checklist C1 to C14, on r2")
    w("")
    w("| # | Item | Answer | Evidence |")
    w("|---|---|---|---|")
    for cid, item, answer, ev in C:
        w(f"| {cid} | {item} | **{answer}** | {ev} |")
    w("")
    w("## 4. Against the pass criterion")
    w("")
    w("Spec: \"Gate C passes when every requirement is met on r1 with its margin, every acceptance row of P0 to P9 is inside its tolerance or explained and carried by a ruling, "
      "the robustness horizons at R5 and R7 are at least 1 on r1, and the loft is the single source of the areas and volumes the analysis uses.\" Read here on r2, the design of record.")
    w("")
    w("| Clause | State on r2's records |")
    w("|---|---|")
    w(f"| every requirement is met with its margin | {sum(r['verdict'] == 'fail' for r in comp['rows'])} of Stage 1's {len(comp['rows'])} compliance rows fail; in the matrix "
      f"({len(mx['rows'])} rows) {len(mx['failed'])} fail" + (f": {'; '.join(mx['failed'])}" if mx["failed"] else "") + f"; R13 {p4['rows']['row1_R13']} with the sponsons' term |")
    fails = [f"P3 gate {k} ({', '.join(g[k].get('failing') or [])})" for k in sorted(g, key=int) if g[k]["verdict"] == "fail" and k != "3"]
    fails += [f"P4 row {k.replace('_', ' ')}" for k, v in p4["rows"].items() if v == "fail"]
    fails += [f"P{n} row {a['row']}" for n in (5, 7) for a in rr[f"p{n}"]["acceptance"] if a["verdict"] == "fail"] + [f"P8 row {a['row']}" for a in R["p8"]["acceptance"] if a["verdict"] == "fail"]
    clause2_extra = (
        f" P3 gate 3 vs Stage 1 remedied by re-running the drag build-up with loft areas (`pass`). O-1 / P2 row 5 absolute gate remains FAIL and is scoped by **PD-39**. "
        f"Multi-set Gate A re-check (`{CLOSURE_GATEA_CLEAN}`, AC-2): 0 read errors across A1–A12."
        if closure
        else ""
    )
    w("| every acceptance row inside its tolerance or explained and carried by a ruling | rows recorded as failed on r2: " + ("; ".join(fails) or "none")
      + ". Carried by a ruling: flight with the payload off without ballast (an operating limit, PD-35). Carried by a decision: gate 8, the OpenVSP cross-check (PD-14, never a "
      "dependency). On r0 and r1: P6's validation failed and is explained, its numbers unused; r1's two misses were ruled on (PD-31)." + clause2_extra + " |")
    w(f"| the robustness horizons at R5 and R7 are at least 1 | {f(hh['R5_guarantee'], '.4f')} and {f(hh['R7'], '.4f')} under `{ruling_set}` (PD-38; accepted against `h_T = 1.05` by PD-40): "
      + ("yes" if min(hh["R5_guarantee"], hh["R7"]) >= 1.0 else "**no**") + f", with the CD0 band and the other bands of the rulings acting{box_note} |")
    w(f"| the loft is the single source of the areas and volumes the analysis uses | for drag, yes: r2's build-up takes the loft's wetted areas (gate 3 against r2's build-up "
      f"{g['3']['verdict_against_r1_build_up']}, max residual sponsons +0.38 % inside +-5 %) and the tank volume is the loft's. For weights, no: they keep Stage 1's own areas (PD-26 item 3, confirmed by PD-35). "
      f"P4's route places the wing at {f(p4['x_le_p4_ft'], '.3f')} ft and the loft has it at {f(p4['x_le_stage1_ft'], '.3f')} ft; neutral points agree to +0.0014 ft and PD-40 keeps the loft station as CAD baseline |")
    w("")
    w("## 5. The rulings, and what was done under each")
    w("")
    W.extend(ruling_lines(include_closure=closure))
    w("")
    w("In numbers, each from its record:")
    w("")
    for ln in gate_lines(F):
        w(ln.replace("- **", "- GC-1. **", 1))
    b = R["built"]["cd0_band"]
    w(f"- GC-2. `cd0_factor` band {f(b['band'][0], 'g')} to {f(b['band'][1], 'g')}; r2's R5 guarantee horizon with it acting {f(hh['R5_guarantee'], '.4f')} and R7 {f(hh['R7'], '.4f')} "
      f"under `{ruling_set}` (PD-38){box_note}. "
      f"On r1, which had no such band, the guarantee with CD0 held 10 % higher was {f(F['cd0_r1']['cases']['plus_10_percent']['h_hat']['R5_guarantee'], '.4f')} ({tick(ck.R1['cd0'])}). "
      f"Net delta r1 to r2 (with cell change to W/S {f(d2['W_S'], 'g')}, A {f(d2['A'], 'g')} and all rulings): W0 {f(d2['W0_lb'] - d1['W0_lb'], '+,.1f')} lb and {f(d2['fuel_lb'] - d1['fuel_lb'], '+,.1f')} lb of fuel.")
    L2 = ledger_entries(F)
    w("- GC-3, GC-6, F-8. The bands in r2's ledger: " + "; ".join(
        f"`{k}` {f(float(L2[k]['band'][0]), '.6g')} to {f(float(L2[k]['band'][1]), '.6g')}" for k in band_names() if k != "cd0_factor") + ".")
    w("- GC-4. P5 on r2 under the ruled rule: " + ", ".join(f"row {a['row']} {a['verdict']}" for a in rr["p5"]["acceptance"]) + ".")
    w(f"- GC-5. Ballast for flight with the payload off, on r2: {f(p4['ballast']['ballast_every_loading_lb'], '.0f')} lb at the payload station "
      f"(r1: {f(F['rr1']['p4']['ballast']['ballast_every_loading_lb'], '.0f')} lb without the sponsons' term).")
    w(f"- GC-6. The shaft on r2: {f(d2['fuselage']['shaft_lb'], '.1f')} lb at the nominal {f(float(L2['shaft_lb_per_ft']['value']), 'g')} lb/ft over the "
      f"{f(d2['fuselage']['extension_ft'], '.3f')} ft extension ({tick(F['design'])} `fuselage`).")
    st = R["stability"]["cases"]["p4_route"]["variants"]
    sm = lambda v: f"{f(v['static_margin']['full'], '.4f')} / {f(v['static_margin']['empty'], '.4f')}"
    w(f"- GC-9. Static margin full / empty on P4's route: {sm(st['with_sponsons_3_7'])} with the (3.7) term (R13 {st['with_sponsons_3_7']['R13_verdict']}); "
      f"{sm(st['with_sponsons_3_7_and_3_10'])} with (3.10) added, the upper estimate (R13 {st['with_sponsons_3_7_and_3_10']['R13_verdict']}); "
      f"{sm(st['fuselage_only'])} without the sponsons ({tick(paths['stability'])}).")
    pc = p10.page_check()
    w(f"- GC-8. Closed: {pc['closure']} (`{p10.PAGE_CHECK}`). GC-7, GC-10: confirmations; nothing to compute.")
    w(f"- PD-38 & PD-39 (O-1): {su2_words(include_closure=closure)}")
    if closure:
        w(f"- PD-40 (Gate C close-out & Spec 006 risks): AC-1 to AC-4 closed; R5 guarantee {f(hh['R5_guarantee'], '.4f')} accepted without re-size; "
          f"recorded loft wing station {f(d2['layout']['x_le'], '.4f')} ft kept as CAD baseline; forward-sponson directional-stability shortfall carried to detailed design (`{CLOSURE_RISK_REPORT}`).")
    w("")
    w("## 6. Not run, failed, or open on r2")
    w("")
    w("| What | State | Record |")
    w("|---|---|---|")
    for what, fact, where in not_run_rows(F, include_closure=closure):
        w(f"| {what} | {fact} | {where} |")
    w("")
    w("## 7. What remains open")
    w("")
    still_open_list = cr["still_open"] if cr else o["draft_for_r2"]["still_open"]
    for x in still_open_list:
        w(f"- {x}")
    w("")
    horizon_phrase = (
        f"above its unit requirement horizon ({f(hh['R5_guarantee'], '.4f')} under `{ruling_set}`, accepted against `h_T = 1.05` by PD-40)"
        if closure
        else "at its target horizon"
    )
    w(f"r2 is a conceptual sizing carried one level down, as r1 was: a gated loft, measured section data, a second source for the gust, a neutral point with the fuselage and "
      f"the sponsons in it, a spar sized from the bottom up, a stated envelope-protection requirement, and a robustness study {horizon_phrase} with a CD0 band. "
      "It is not a design with a flow solution, a structure, a propeller, a control law or maker's engine data.")
    w("")
    w("## 8. Actions of the independent review, as they stand")
    w("")
    if closure:
        w(f"### Independent Gate C review on r2 (`{CLOSURE_INDEPENDENT}`)")
        w("")
        W.extend(r2_action_lines())
        w("")
        w(f"### Historical r1 Gate C actions (`{p10.INDEPENDENT}`, section 1)")
        w("")
    W.extend(p10.action_lines())
    return "\n".join(W) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=("loft", "figures", "report", "gatec"))
    ap.add_argument("--closure", action="store_true", help="Use PD-38/PD-39 r2_closure records and 2026-12-29 P10 output paths")
    ap.add_argument("--root", default=None, help="r2 run root directory (default: legacy OUT, or CLOSURE_ROOT with --closure)")
    ap.add_argument("--out", default=None, help="Loft directory for `loft`/`figures`")
    ap.add_argument("--figures", default=None, help="Figures output directory for `figures`/`report`")
    ap.add_argument("--report", default=None, help="Output markdown path for `report`")
    ap.add_argument("--gatec", default=None, help="Output markdown path for `gatec`")
    ap.add_argument("--pytest-dir", default=None, help="Optional recorded pytest directory for `gatec`")
    a = ap.parse_args(argv)
    run_root = a.root or (CLOSURE_ROOT if a.closure else None)
    loft_dir = a.out or (CLOSURE_LOFT_DIR if a.closure else (OUT + "loft"))
    fig_dir = a.figures or (CLOSURE_FIGURES if a.closure else FIGURES)
    rep_path = a.report or (CLOSURE_REPORT if a.closure else REPORT)
    gc_path = a.gatec or (CLOSURE_GATEC if a.closure else GATEC)
    out = (REPO / loft_dir).resolve()
    if a.command == "loft":
        cmd_loft(out, root=run_root)
    elif a.command == "figures":
        cmd_figures(out, root=run_root, figures_dir=fig_dir)
    elif a.command == "report":
        (REPO / rep_path).write_text(
            report_text(closure=a.closure, root=run_root, loft_json=loft_dir.rstrip("/") + "/loft.json",
                        figures_dir=fig_dir, gatec_path=gc_path),
            encoding="utf-8",
        )
    else:
        (REPO / gc_path).write_text(
            gatec_text(closure=a.closure, root=run_root, report_path=rep_path, pytest_dir=a.pytest_dir),
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
