"""Task 12 preliminary design, owner item O-1 (decision PD-35): the job specs of the 2D SU2 section polars of P2.

    python -m designs.make_task12_polars

Writes designs/task12_pd_su2_polars.json: one parameter set per case in the queue's own format (family airfoil2d,
mcp_server/schemas.py), each with the verdict of the queue's schema as it stands today. Nothing is staged, uploaded
or run: the owner starts the Colab notebook, and the polars are a non-blocking cross-check (PD-1, PD-6).

The cases are read from P2's record, never typed: its queue (the NACA 4415 at the Reynolds numbers of the measured
sets of NACA Report 824, for the validation row 5 of spec P2) and the design Reynolds numbers at stall that lie
below the lowest measured set (P2 finding 4: the low-Reynolds points), at P2's angles. The section is the queue's
four-digit family: camber and thickness in per cent of the chord. The solution is fully turbulent (transition
NONE, plain Spalart-Allmaras), as spec P2 row 5 says of the drag.

A case the schema refuses is kept in the file with the reason. The schema's bounds are the ones Task 10 validated
the mesh and solver settings for; widening them is a decision of its own (a mesh and convergence check at the new
Reynolds numbers) and is not made here.
"""
import json
from pathlib import Path

from mcp_server.schemas import to_params, validate

ROOT = Path(__file__).resolve().parents[1]
P2 = ROOT / "runs/task12/pd/2026-11-27/p2b/p2.json"
OUT = ROOT / "designs/task12_pd_su2_polars.json"
TAG = "t12_pd_polars"
NACA = {"naca4415": {"camber_pct": 4.0, "thickness_pct": 15.0}}       # four-digit name: camber %, (position), thickness %


def cases():
    """[(why, section, reynolds, alpha)] from P2's record."""
    p2 = json.loads(P2.read_text())
    queue = [("validation against the measured set (spec P2 row 5)", q["section"], float(q["reynolds"]), float(q["alpha_deg"])) for q in p2["su2"]["queue"]]
    alphas = sorted({a for _, _, _, a in queue})
    lowest = min(r for _, _, r, _ in queue)
    low = sorted({(f"{p['condition']}, {p['station']} chord: below the lowest measured set (P2 finding 4)", float(p["reynolds"]))
                  for p in p2["reynolds"] if p["condition"].startswith("stall") and p["reynolds"] < lowest}, key=lambda x: -x[1])
    return queue + [(why, "naca4415", re, a) for why, re in low for a in alphas]


def main():
    jobs = []
    for why, section, reynolds, alpha in cases():
        params = dict(NACA[section], family="airfoil2d", reynolds=reynolds, alpha_deg=alpha, transition="NONE", mesh_level="medium", tag=TAG)
        model, errors, warnings = validate(params)
        jobs.append({"why": why, "section": section, "params": params if model is None else to_params(model),
                     "schema_valid": model is not None, "schema_errors": errors, "schema_warnings": warnings})
    reasons = sorted({e.split(":")[0] for j in jobs for e in j["schema_errors"]})
    out = {"what": "job specs of the 2D SU2 section polars of Task 12 preliminary design P2 (owner item O-1, decision PD-35); "
                   "prepared, not staged, not submitted, not run",
           "written_by": "python -m designs.make_task12_polars", "source": str(P2.relative_to(ROOT)), "family": "airfoil2d",
           "queue_format": "mcp_server/schemas.py CaseParams; a valid set goes to mcp_server.queue.create and submit as in designs/make_e0.py",
           "n_jobs": len(jobs), "n_valid": sum(j["schema_valid"] for j in jobs), "fields_refused": reasons,
           "before_submitting": "The queue's schema bounds the chord Reynolds number and the angle of attack to the range Task 10 validated. "
                                "A case outside them is refused here, with its reason, and cannot be staged until the owner widens the bounds "
                                "after a mesh and convergence check at these Reynolds numbers. Mach number is not a parameter of the family: "
                                "its cases are incompressible.",
           "jobs": jobs}
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)}: {out['n_jobs']} jobs, {out['n_valid']} pass the schema; fields refused: {reasons}")


if __name__ == "__main__":
    main()
