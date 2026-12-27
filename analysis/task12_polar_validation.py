"""Task 12 owner item O-1: the SU2 validation batch against NACA Report 824, row by row with pass or fail.

    python -m analysis.task12_polar_validation --date 2026-12-01

Reads the ingested run records runs/<tag>/<case_id>/result.json (and error.json) of the validation batch, the case
table designs/task12_o1_validation_cases.csv, the measured sets in P2's record and the tolerances in
data/task12/o1_su2_polar_validation.yaml. Writes runs/task12/o1/validation/verdict.json and the report
docs/validation/<date>_task12_o1_su2_polars.md. The rows and tolerances were fixed before any case ran
(docs/specs/task12_o1_su2_polars.md, section 6); nothing here can change them, and a row that fails is written
as a fail. Every number in the report comes from a record or from the measured data.

The verdict is "pass" only when every gated row passes; designs/make_task12_polars.py stages the low-Reynolds
batch only then.
"""
import argparse
import csv
import hashlib
import itertools
import json
from pathlib import Path

import numpy as np
import yaml

from analysis.drone_polar import GOOD, _cauchy_stopped
from worker.make_case import git_commit

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "data/task12/o1_su2_polar_validation.yaml"
TABLE = ROOT / "designs/task12_o1_validation_cases.csv"
OUT = ROOT / "runs/task12/o1/validation"
SPEC_DOC = "docs/specs/task12_o1_su2_polars.md"


# ---- small pieces ----------------------------------------------------------------------------------------------
def kept(record):
    """Task 10's rule: converged or stationary, or stopped by SU2's own Cauchy criterion before its budget."""
    return record["convergence"]["status"] in GOOD or _cauchy_stopped(record)


def line_fit(points):
    """Least-squares line through [(alpha deg, cl)]: (slope per degree, cl at zero angle)."""
    alpha, cl = np.array([p[0] for p in points]), np.array([p[1] for p in points])
    slope, cl0 = np.polyfit(alpha, cl, 1)
    return float(slope), float(cl0)


def interpolate(x, pairs):
    """y at x on the straight lines between the sorted pairs [(x, y)]; None outside them (no extrapolation)."""
    pairs = sorted(pairs)
    for (x1, y1), (x2, y2) in itertools.pairwise(pairs):
        if x1 <= x <= x2:
            return y1 + (y2 - y1) * (x - x1) / (x2 - x1)
    return None


def peak(points):
    """(alpha, cl) of the highest lift among [(alpha, cl)], or None when no higher angle has less lift (the
    polar has not turned over, so its highest point is not a maximum)."""
    if not points:
        return None
    top = max(points, key=lambda p: p[1])
    return top if any(a > top[0] and c < top[1] for a, c in points) else None


def row(name, reynolds, su2, reference, deviation, tolerance, how, note=""):
    """One comparison row. tolerance None: reported without a verdict. deviation None: not judged."""
    if tolerance is None:
        verdict = "report"
    elif deviation is None:
        verdict = "not judged"
    else:
        verdict = "pass" if abs(deviation) <= tolerance else "fail"
    return {"row": name, "reynolds": reynolds, "su2": su2, "reference": reference, "deviation": deviation,
            "tolerance": tolerance, "how": how, "verdict": verdict, "note": note}


def overall(rows):
    gated = [r["verdict"] for r in rows if r["verdict"] != "report"]
    if "fail" in gated:
        return "fail"
    return "pass" if gated and all(v == "pass" for v in gated) else "incomplete"


# ---- the rows ------------------------------------------------------------------------------------------------------
def polar_rows(reynolds, records, measured, spec):
    """The rows of one Reynolds number from its medium-mesh records (result.json dicts, any state)."""
    tol, m = spec["tolerances"], spec["measured"]
    lo, hi = m["linear_range_deg"]
    sets = {s["set"]: s for s in measured}
    smooth = sets[m["smooth_set"][reynolds]]
    ref_fit = sets[m["linear_fit_set"]]["summary"]["fit"]
    good = sorted((r["params"]["alpha_deg"], r) for r in records if kept(r))
    lift = [(a, r["metrics"]["cl"]) for a, r in good]
    linear = [(a, c) for a, c in lift if lo <= a <= hi]
    rows = []

    # every angle of the range that must converge is a kept run
    k_lo, k_hi = tol["kept_alpha_range_deg"]
    wanted = [a for a in spec["batches"]["validation"]["alpha_deg"] if k_lo <= a <= k_hi]
    have = {r["params"]["alpha_deg"] for r in records}
    missing = [a for a in wanted if a not in {a for a, _ in good}]
    waiting = [a for a in missing if a not in have]
    dropped = [a for a in missing if a in have]
    notes = ([f"no record at {waiting} deg"] if waiting else []) + ([f"dropped (budget used up or timed out) at {dropped} deg"] if dropped else [])
    rows.append(row("kept runs", reynolds, len(wanted) - len(missing), len(wanted), None if waiting else float(len(missing)), 0.0,
                    f"validation angles from {k_lo:g} to {k_hi:g} deg that are kept runs, against their number", "; ".join(notes)))

    own = smooth["summary"]["fit"]
    beside = (f"this set's own fit: slope {own['slope_per_deg']:.4f} per deg, lift at zero angle {own['cl_at_zero']:.3f} "
              f"({own['n_points']} points)")
    if len(linear) >= 3:
        slope, cl0 = line_fit(linear)
        rows.append(row("lift-curve slope (per deg)", reynolds, slope, ref_fit["slope_per_deg"],
                        slope / ref_fit["slope_per_deg"] - 1.0, tol["slope_rel"],
                        f"least squares over the {len(linear)} kept angles in [{lo:g}, {hi:g}] deg; relative to set "
                        f"{m['linear_fit_set']}'s fit", beside))
        rows.append(row("lift at zero angle", reynolds, cl0, ref_fit["cl_at_zero"], cl0 - ref_fit["cl_at_zero"],
                        tol["cl_at_zero_abs"], "the same line at zero angle; absolute difference", beside))
    else:
        for name, t in (("lift-curve slope (per deg)", tol["slope_rel"]), ("lift at zero angle", tol["cl_at_zero_abs"])):
            rows.append(row(name, reynolds, None, ref_fit["slope_per_deg" if "slope" in name else "cl_at_zero"], None, t,
                            f"needs 3 kept angles in [{lo:g}, {hi:g}] deg", f"{len(linear)} kept"))

    top = peak(lift)
    ref = smooth["summary"]["cl_max"]
    if top is None:
        highest = max(lift, key=lambda p: p[1]) if lift else None
        rows.append(row("maximum lift", reynolds, None, ref, None, tol["cl_max_abs"], "highest lift among the kept angles, if the polar turns over",
                        "the kept polar does not turn over" + (f": highest kept lift {highest[1]:.4f} at {highest[0]:g} deg" if highest else "")))
    else:
        rows.append(row("maximum lift", reynolds, top[1], ref, top[1] - ref, tol["cl_max_abs"],
                        "highest lift among the kept angles; absolute difference from the highest measured point",
                        f"SU2 at {top[0]:g} deg, measured at {smooth['summary']['alpha_cl_max_deg']:.1f} deg"))

    cm = [-r["metrics"]["cm"] for a, r in good if lo <= a <= hi]
    ref = smooth["summary"]["cm_c4_linear_range"]
    if len(cm) >= 3:
        value = float(np.mean(cm))
        rows.append(row("moment about the quarter chord", reynolds, value, ref, value - ref, tol["cm_abs"],
                        f"mean of -CMz over the {len(cm)} kept angles in [{lo:g}, {hi:g}] deg; absolute difference"))
    else:
        rows.append(row("moment about the quarter chord", reynolds, None, ref, None, tol["cm_abs"], "needs 3 kept angles", f"{len(cm)} kept"))

    band = tol["cd_lift_band"]
    drag = [(r["metrics"]["cl"], r["metrics"]["cd"]) for a, r in good if band[0] <= r["metrics"]["cl"] <= band[1]]
    for kind, key, tolerance in (("rough", "rough_set", tol["cd_rough_mean_abs_rel"]), ("smooth", "smooth_set", None)):
        if reynolds not in m[key]:
            continue
        polar = sets[m[key][reynolds]]["drag"]
        ratios = [cd / interpolate(cl, polar) - 1.0 for cl, cd in drag if interpolate(cl, polar) is not None]
        name = f"drag against the {kind} set"
        how = (f"SU2 lift in [{band[0]:g}, {band[1]:g}], measured drag at the SU2 lift (straight lines between the measured points)")
        if len(ratios) < 2:
            rows.append(row(name, reynolds, None, None, None, tolerance, how, f"{len(ratios)} points; needs 2"))
        elif tolerance is None:
            rows.append(row(name, reynolds, None, None, float(np.mean(ratios)), None, "mean of cd_SU2 / cd_measured - 1 (signed); " + how,
                            f"{len(ratios)} points, from {min(ratios):+.3f} to {max(ratios):+.3f}; fully turbulent against natural transition"))
        else:
            rows.append(row(name, reynolds, None, None, float(np.mean(np.abs(ratios))), tolerance, "mean of the absolute value of cd_SU2 / cd_measured - 1; " + how,
                            f"{len(ratios)} points, from {min(ratios):+.3f} to {max(ratios):+.3f}"))

    for name, key, limit in (("wall y+, largest node mean", "y_plus_mean", tol["y_plus_mean_max"]),
                             ("wall y+, largest value", "y_plus_max", tol["y_plus_max_max"])):
        values = [r["metrics"].get(key) for a, r in good]
        how = f"largest {key} among the kept runs; passes at or below {limit:g}"
        if not values or any(v is None for v in values):
            rows.append(row(name, reynolds, None, limit, None, 0.0, how, "y+ missing from a kept record" if values else "no kept run"))
        else:
            rows.append(row(name, reynolds, max(values), limit, max(0.0, max(values) - limit), 0.0, how))
    return rows


def mesh_rows(reynolds, medium, fine, spec):
    """Medium against fine at the same angle."""
    t = spec["tolerances"]["mesh"]
    by = {level: {r["params"]["alpha_deg"]: r for r in recs if kept(r)} for level, recs in (("medium", medium), ("fine", fine))}
    rows = []
    for alpha in t["gated_alpha_deg"] + t["reported_alpha_deg"]:
        gated = alpha in t["gated_alpha_deg"]
        a, b = by["medium"].get(alpha), by["fine"].get(alpha)
        for q, kind, tolerance in (("cl", "abs", t["cl_abs"]), ("cd", "rel", t["cd_rel"]), ("cm", "abs", t["cm_abs"])):
            name = f"mesh, {q} at {alpha:g} deg, medium against fine"
            tolerance = tolerance if gated else None
            if a is None or b is None:
                lacking = " and ".join(level for level, r in (("medium", a), ("fine", b)) if r is None)
                rows.append(row(name, reynolds, None, None, None, tolerance, "needs both runs kept", f"no kept {lacking} run"))
                continue
            sign = -1.0 if q == "cm" else 1.0
            va, vb = sign * a["metrics"][q], sign * b["metrics"][q]
            dev = va / vb - 1.0 if kind == "rel" else va - vb
            rows.append(row(name, reynolds, va, vb, dev, tolerance, "relative to fine" if kind == "rel" else "absolute difference",
                            "" if gated else "near the stall: no verdict"))
    return rows


def case_rows(expected, records, errors):
    """One line per expected case: what came back."""
    out = []
    for e in expected:
        r, err = records.get(e["case_id"]), errors.get(e["case_id"])
        line = {"case_id": e["case_id"], "part": e["part"], "reynolds": float(e["reynolds"]), "alpha_deg": float(e["alpha_deg"]),
                "mesh_level": e["mesh_level"]}
        if r is not None:
            mt = r["metrics"]
            line.update(state="kept" if kept(r) else "dropped", status=r["convergence"]["status"], iterations=r["run"]["iterations"],
                        max_iter=r["params"]["max_iter"], wall_time_s=r["run"]["wall_time_s"], cl=mt["cl"], cd=mt["cd"], cm_nose_up=-mt["cm"],
                        cl_drift_pct=mt.get("cl_drift_pct"), cd_drift_pct=mt.get("cd_drift_pct"),
                        y_plus_mean=mt.get("y_plus_mean"), y_plus_max=mt.get("y_plus_max"))
        elif err is not None:
            line.update(state="failed", status=f"failed: {err.get('reason')}")
        else:
            line.update(state="no record", status="no record")
        out.append(line)
    return out


def judge(spec, measured, expected, records, errors=None):
    """The whole comparison. expected: rows of the case table; records and errors: {case_id: dict}."""
    errors = errors or {}
    for cid, r in records.items():
        e = next((e for e in expected if e["case_id"] == cid), None)
        if e is None:
            raise ValueError(f"{cid} is not a case of the validation batch")
        p = r["params"]
        if (p["reynolds"], p["alpha_deg"], p["mesh_level"], p["transition"]) != (float(e["reynolds"]), float(e["alpha_deg"]), e["mesh_level"],
                                                                               spec["solver"]["transition"]):
            raise ValueError(f"{cid}: the record's params are not the case table's")
    rows = []
    recs = list(records.values())
    for reynolds in spec["batches"]["validation"]["reynolds"]:
        rows += polar_rows(reynolds, [r for r in recs if r["params"]["reynolds"] == reynolds and r["params"]["mesh_level"] == "medium"],
                           measured, spec)
    for reynolds in spec["batches"]["mesh_check"]["reynolds"]:
        at = [r for r in recs if r["params"]["reynolds"] == reynolds]
        rows += mesh_rows(reynolds, [r for r in at if r["params"]["mesh_level"] == "medium"],
                          [r for r in at if r["params"]["mesh_level"] == "fine"], spec)
    return {"verdict": overall(rows), "rows": rows, "cases": case_rows(expected, records, errors)}


# ---- files ---------------------------------------------------------------------------------------------------------
def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_records(runs_dir, expected):
    """({case_id: result.json}, {case_id: error.json}) for the expected cases that have a record."""
    records, errors = {}, {}
    for e in expected:
        d = Path(runs_dir) / e["case_id"]
        if (d / "result.json").exists():
            records[e["case_id"]] = json.loads((d / "result.json").read_text())
        elif (d / "error.json").exists():
            errors[e["case_id"]] = json.loads((d / "error.json").read_text())
    return records, errors


def fmt(x, digits=4):
    return "-" if x is None else (f"{x:.{digits}f}" if isinstance(x, float) else str(x))


def report(result, spec, measured, date):
    """The validation report as Markdown. Every number is from `result` (the records) or `measured`."""
    n = {s: sum(c["state"] == s for c in result["cases"]) for s in ("kept", "dropped", "failed", "no record")}
    L = [f"# Task 12 O-1: SU2 section polars against NACA Report 824, validation batch ({date})", "",
         f"Generated by `python -m analysis.task12_polar_validation --date {date}` from the run records under "
         f"`{result['inputs']['runs']}`. Rows and tolerances: `{SPEC_DOC}` section 6 and `{SPEC.relative_to(ROOT)}` "
         f"(sha256 `{result['inputs']['spec_sha256'][:12]}`), fixed before any case ran. Code commit `{result['code_commit'][:10]}`.", "",
         f"**Verdict: {result['verdict'].upper()}.** "
         + {"pass": "Every gated row passes. The low-Reynolds batch may be staged.",
            "fail": "At least one gated row fails. It is reported as it is; no tolerance and no setting was changed. "
                    "By spec P2 row 5 the SU2 polars are not used, and the low-Reynolds batch is not staged.",
            "incomplete": "No gated row fails, and at least one could not be judged. The low-Reynolds batch is not staged."}[result["verdict"]], "",
         f"Cases: {len(result['cases'])} in the batch; {n['kept']} kept, {n['dropped']} dropped (budget used up or timed out), "
         f"{n['failed']} failed, {n['no record']} without a record.", "",
         "## 1. Rows", "",
         "| Row | Re | SU2 | Reference | Deviation | Tolerance | Verdict | How, and notes |", "|---|---|---|---|---|---|---|---|"]
    for r in result["rows"]:
        tol = "report" if r["tolerance"] is None else fmt(float(r["tolerance"]), 3)
        L.append(f"| {r['row']} | {r['reynolds'] / 1e6:g} million | {fmt(r['su2'])} | {fmt(r['reference'])} | {fmt(r['deviation'])} | {tol} | "
                 f"**{r['verdict']}** | {r['how']}{'. ' + r['note'] if r['note'] else ''} |")
    L += ["", "## 2. Cases", "",
          "| Case | Part | Re | Angle (deg) | Mesh | State | Iterations of budget | Wall (s) | cl | cd | cm (nose up) | y+ mean | y+ max |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in result["cases"]:
        its = f"{c['iterations']} of {c['max_iter']}" if "iterations" in c else "-"
        L.append(f"| `{c['case_id']}` | {c['part']} | {c['reynolds'] / 1e6:g} million | {c['alpha_deg']:g} | {c['mesh_level']} | "
                 f"{c['state']} ({c['status']}) | {its} | {fmt(c.get('wall_time_s'), 0)} | {fmt(c.get('cl'))} | {fmt(c.get('cd'), 5)} | "
                 f"{fmt(c.get('cm_nose_up'))} | {fmt(c.get('y_plus_mean'), 3)} | {fmt(c.get('y_plus_max'), 3)} |")
    L += ["", "## 3. The measured points", "",
          "NACA Report 824, printed page 142, as digitized (P2's record). Lift against angle of attack, smooth sets:", ""]
    sets = {s["set"]: s for s in measured}
    for reynolds, k in spec["measured"]["smooth_set"].items():
        pts = ", ".join(f"({a:.2f}, {c:.3f})" for a, c in sorted(sets[k]["lift"]))
        L.append(f"- Re {reynolds / 1e6:g} million (set {k}): {pts}")
    L += ["", "## 4. What this report does and does not say", "",
          "- The solution is steady, fully turbulent RANS (Spalart-Allmaras). The measured smooth sets have natural transition, "
          "so the drag against them carries no verdict.",
          "- Maximum lift from steady RANS is the weakest row: this model tends to hold the flow attached too long, and a "
          "separated steady solution may not converge, in which case the run is dropped and the polar may not turn over. "
          "The angles are 2 deg apart near the stall.",
          "- A dropped or failed run is listed in section 2 and is in no row.",
          f"- The caveats in full: `{SPEC_DOC}` section 7.", ""]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--date", required=True, help="date of the report, YYYY-MM-DD (the file name)")
    ap.add_argument("--runs", default=None, help="folder of the ingested records (default runs/<the batch's tag>)")
    ap.add_argument("--out", default=str(OUT), help="folder of verdict.json")
    ap.add_argument("--report", default=None, help="path of the report (default docs/validation/<date>_task12_o1_su2_polars.md)")
    a = ap.parse_args(argv)
    spec = yaml.safe_load(SPEC.read_text())
    measured = json.loads((ROOT / spec["measured"]["record"]).read_text())["measured"]
    with open(TABLE, newline="") as f:
        expected = list(csv.DictReader(f))
    runs = Path(a.runs) if a.runs else ROOT / "runs" / spec["batches"]["validation"]["tag"]
    records, errors = read_records(runs, expected)
    result = judge(spec, measured, expected, records, errors)
    result = {"what": "Task 12 O-1: SU2 validation batch against NACA Report 824", "date": a.date, "code_commit": git_commit(),
              "inputs": {"runs": str(runs.relative_to(ROOT)) if runs.is_relative_to(ROOT) else str(runs),
                         "spec": str(SPEC.relative_to(ROOT)), "spec_sha256": sha256(SPEC),
                         "measured": spec["measured"]["record"], "measured_sha256": sha256(ROOT / spec["measured"]["record"]),
                         "case_table": str(TABLE.relative_to(ROOT)), "case_table_sha256": sha256(TABLE)}, **result}
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "verdict.json").write_text(json.dumps(result, indent=1) + "\n")
    path = Path(a.report) if a.report else ROOT / f"docs/validation/{a.date}_task12_o1_su2_polars.md"
    path.write_text(report(result, spec, measured, a.date))
    print(f"verdict: {result['verdict']}; {len(records)} records and {len(errors)} failures of {len(expected)} cases; "
          f"wrote {out / 'verdict.json'} and {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
