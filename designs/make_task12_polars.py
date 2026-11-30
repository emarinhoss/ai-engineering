"""Task 12 preliminary design, owner item O-1 (decision PD-35): the 2D SU2 section polars of P2, in two batches.

    python -m designs.make_task12_polars                    # write designs/task12_pd_su2_polars.json (stages nothing)
    python -m designs.make_task12_polars stage validation   # build the validation batch in the local queue (status created)
    python -m designs.make_task12_polars submit validation  # flag it pending and write the batch file for Drive
    python -m designs.make_task12_polars stage low_re       # refused unless the validation verdict is "pass"
    python -m designs.make_task12_polars submit low_re

Owner ruling of 2026-11-30: "widen + validate first". The batches, angles and tolerances are in
data/task12/o1_su2_polar_validation.yaml (words: docs/specs/task12_o1_su2_polars.md):

  validation  NACA 4415 at the Reynolds numbers of the measured sets of NACA Report 824 (3 and 6 million), 14 angles
              each on the medium mesh, and 3 angles at 6 million on the fine mesh (the mesh check). Run first.
  low_re      the design Reynolds numbers at stall below the lowest measured set (P2 finding 4), 12 angles each.
              Staged only when analysis/task12_polar_validation.py has written the verdict "pass".

The Reynolds numbers are read from P2's record and the spec file, never typed here. Every case is fully turbulent
(transition NONE, plain Spalart-Allmaras). `stage` sends each case through mcp_server.queue.create (schema, gates,
geometry, mesh quality, config, config keys) into $SU2_QUEUE_DIR (default ./su2queue_local) and writes the case
table designs/task12_o1_<batch>_cases.csv. `submit` only flags the staged jobs pending and writes one batch file;
it uploads nothing and starts nothing. Putting that file into the Drive folder su2queue/jobs is the main session's
step (the Drive connector, or a copy inside the mounted Colab notebook).
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

import yaml

from mcp_server import queue
from mcp_server.schemas import to_params, validate

ROOT = Path(__file__).resolve().parents[1]
P2 = ROOT / "runs/task12/pd/2026-11-27/p2b/p2.json"
SPEC = ROOT / "data/task12/o1_su2_polar_validation.yaml"
OUT = ROOT / "designs/task12_pd_su2_polars.json"
VERDICT = ROOT / "runs/task12/o1/validation/verdict.json"       # written by analysis/task12_polar_validation.py
BATCHES = {"validation": ("validation", "mesh_check"), "low_re": ("low_re",)}     # batch name: parts of the spec


def spec():
    return yaml.safe_load(SPEC.read_text())


def rel(path):
    """The path as the repository names it, or as it is when it lies outside."""
    return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)


def low_reynolds():
    """[(why, Reynolds number)] from P2's record: the stall conditions below the lowest measured set, highest first."""
    p2 = json.loads(P2.read_text())
    lowest = min(float(q["reynolds"]) for q in p2["su2"]["queue"])
    return sorted({(f"{p['condition']}, {p['station']} chord: below the lowest measured set (P2 finding 4)", float(p["reynolds"]))
                   for p in p2["reynolds"] if p["condition"].startswith("stall") and p["reynolds"] < lowest}, key=lambda x: -x[1])


def cases(part):
    """[{part, why, params}] of one part of the spec ("validation", "mesh_check" or "low_re"), in run order."""
    s = spec()
    b, sec = s["batches"][part], s["section"]
    if part == "low_re":
        points = low_reynolds()
    else:
        why = {"validation": "validation against the measured set of NACA Report 824 (spec P2 row 5)",
               "mesh_check": "mesh check: the fine mesh at the same angle as a validation case"}[part]
        points = [(why, float(re)) for re in b["reynolds"]]
    level = b["mesh_level"]
    return [{"part": part, "why": why,
             "params": {"family": "airfoil2d", "camber_pct": sec["camber_pct"], "thickness_pct": sec["thickness_pct"],
                        "reynolds": re, "alpha_deg": float(a), "transition": s["solver"]["transition"],
                        "mesh_level": level, "max_iter": s["solver"]["max_iter"][level], "tag": b["tag"]}}
            for why, re in points for a in b["alpha_deg"]]


def batch_cases(batch):
    return [c for part in BATCHES[batch] for c in cases(part)]


def validation_passed():
    """(True, words) only when the validation's verdict record exists and says "pass"."""
    if not VERDICT.exists():
        return False, f"no verdict record {rel(VERDICT)}: the validation batch has not been judged"
    verdict = json.loads(VERDICT.read_text())["verdict"]
    return verdict == "pass", f"the validation verdict is {verdict!r}"


def write_specs():
    """designs/task12_pd_su2_polars.json: every job spec with the schema's verdict. Stages nothing."""
    jobs = []
    for batch in BATCHES:
        for c in batch_cases(batch):
            model, errors, warnings = validate(c["params"])
            jobs.append({"batch": batch, "part": c["part"], "why": c["why"], "section": spec()["section"]["name"],
                         "params": c["params"] if model is None else to_params(model),
                         "schema_valid": model is not None, "schema_errors": errors, "schema_warnings": warnings})
    ok, words = validation_passed()
    out = {"what": "job specs of the 2D SU2 section polars of Task 12 preliminary design P2 (owner item O-1, decision PD-35), in two "
                   "batches: the validation against NACA Report 824, and the low-Reynolds polars that wait for its verdict",
           "written_by": "python -m designs.make_task12_polars", "source": str(P2.relative_to(ROOT)),
           "spec": str(SPEC.relative_to(ROOT)), "family": "airfoil2d",
           "queue_format": "mcp_server/schemas.py CaseParams; staged by `python -m designs.make_task12_polars stage <batch>` "
                           "through mcp_server.queue.create",
           "n_jobs": len(jobs), "n_valid": sum(j["schema_valid"] for j in jobs),
           "n_by_batch": {b: sum(j["batch"] == b for j in jobs) for b in BATCHES},
           "fields_refused": sorted({e.split(":")[0] for j in jobs for e in j["schema_errors"]}),
           "before_submitting": "The schema's high-Reynolds range (owner ruling of 2026-11-30) lets these cases through; it does not "
                                "say they are validated. The validation batch runs first. The low_re batch is staged only when "
                                f"{rel(VERDICT)} says pass. The family has no Mach number: its cases are incompressible.",
           "low_re_may_be_staged": ok, "low_re_reason": words, "jobs": jobs}
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)}: {out['n_jobs']} jobs ({out['n_by_batch']}), {out['n_valid']} pass the schema; "
          f"low_re may be staged: {ok} ({words})")


def table(batch):
    return ROOT / f"designs/task12_o1_{batch}_cases.csv"


def stage(batch):
    """queue.create for every case of the batch; the case table. A case already staged is kept as it is."""
    if batch == "low_re":
        ok, words = validation_passed()
        if not ok:
            raise SystemExit(f"low_re is not staged: {words}. It waits for a validation that passes (owner ruling 2026-11-30).")
    rows = []
    for c in batch_cases(batch):
        res = queue.create(c["params"])
        if not res["ok"] and res.get("stage") == "exists":
            res = {"ok": True, "case_id": res["case_id"]}
        if not res["ok"]:
            raise SystemExit(f"{c['params']}: refused at stage {res['stage']}: {res['errors']}")
        job = json.loads((queue.queue_dir() / "jobs" / res["case_id"] / "job.json").read_text())
        quality = json.loads((queue.queue_dir() / "jobs" / res["case_id"] / "mesh_quality.json").read_text())
        p = job["params"]
        rows.append({"case_id": res["case_id"], "part": c["part"], "reynolds": p["reynolds"], "alpha_deg": p["alpha_deg"],
                     "mesh_level": p["mesh_level"], "max_iter": p["max_iter"], "tag": p["tag"],
                     "first_cell_m": quality["requested_first_cell_m"]["airfoil"],
                     "min_angle_deg": round(quality["min_angle_deg"], 2), "max_aspect_ratio": round(quality["max_aspect_ratio"], 1),
                     "max_growth": round(quality["max_growth"], 4), "timeout_s": job["timeout_s"],
                     "mesh_fingerprint": job["mesh_fingerprint"], "config_sha256": job["config_sha256"]})
    with open(table(batch), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{batch}: {len(rows)} cases staged in {queue.queue_dir()} (status created; nothing submitted); "
          f"table {rel(table(batch))}")
    return rows


def submit(batch):
    """Flag the staged cases of the batch pending and write its batch file. Uploads nothing."""
    with open(table(batch), newline="") as f:
        ids = [r["case_id"] for r in csv.DictReader(f)]
    if batch == "low_re" and not validation_passed()[0]:
        raise SystemExit(f"low_re is not submitted: {validation_passed()[1]}")
    for cid in ids:
        sub = queue.submit(cid)
        if not sub["ok"] and "only a created job" not in " ".join(sub.get("errors", [])):
            raise SystemExit(f"submit {cid}: {sub}")
    path = queue.queue_dir() / "batches" / f"t12_o1_{batch}.batch.json"
    text = queue.export_batch(ids, path=str(path))
    folders = json.loads((ROOT / "mcp_server/drive_folders.json").read_text())
    print(f"{batch}: {len(ids)} cases pending; batch file {path} ({len(text)} bytes, sha256 {hashlib.sha256(text.encode()).hexdigest()})")
    print(f"NOT uploaded. To queue it, put that file, unchanged, into the Drive folder su2queue/jobs (id {folders['jobs']['id']}).")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        write_specs()
    elif len(argv) == 2 and argv[0] in ("stage", "submit") and argv[1] in BATCHES:
        {"stage": stage, "submit": submit}[argv[0]](argv[1])
    else:
        raise SystemExit(__doc__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
