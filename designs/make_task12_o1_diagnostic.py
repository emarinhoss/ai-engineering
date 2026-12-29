"""Spec 004 Phase 2A: generate a validated 8-case O-1 SU2 diagnostic mini-batch.

    python -m designs.make_task12_o1_diagnostic

Tests the Phase 2A solver upgrades (fully turbulent Menter SST V2003m, 2nd-order turbulence
advection MUSCL_TURB=YES, tighter Cauchy stopping 1E-6 over 400 elems, and residual floor -9)
on NACA 4415 at Re = 6,000,000 across 6 medium-mesh angles (0, 4, 8, 12, 14, 16 deg) plus
2 fine-mesh grid-convergence checks (0 and 8 deg). Every job is schema-validated and checked
against cases/su2_v8.2.0_config_template.cfg via cases.check_keys.unknown_keys.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from cases.check_keys import unknown_keys
from cases.config import render
from mcp_server.schemas import to_params, validate

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "designs/task12_o1_diagnostic_batch.json"
SU2_TEMPLATE = ROOT / "cases/su2_v8.2.0_config_template.cfg"

DIAGNOSTIC_CASES: tuple[tuple[str, float, str, int, str], ...] = (
    ("validation_sst", 0.0, "medium", 8000, "zero-angle lift/drag & medium-vs-fine baseline"),
    ("validation_sst", 4.0, "medium", 8000, "linear-range lift-curve slope check"),
    ("validation_sst", 8.0, "medium", 8000, "high-lift linear-range & medium-vs-fine baseline"),
    ("validation_sst", 12.0, "medium", 10000, "pre-stall approach"),
    ("validation_sst", 14.0, "medium", 10000, "near experimental stall (14.3 deg in NACA 824)"),
    ("validation_sst", 16.0, "medium", 10000, "post-stall turnover check (SA peaked here at 1.864)"),
    ("mesh_check_sst", 0.0, "fine", 12000, "fine-mesh drag convergence at 0 deg (SA missed -5.02%)"),
    ("mesh_check_sst", 8.0, "fine", 12000, "fine-mesh drag convergence at 8 deg (SA missed -6.29%)"),
)


def build_diagnostic_specs() -> dict[str, Any]:
    """Build and validate the 8-case O-1 SU2 diagnostic batch without staging jobs."""
    template_text = SU2_TEMPLATE.read_text(encoding="utf-8")
    markers: dict[str, list[Any]] = {"airfoil": [], "farfield": []}
    jobs: list[dict[str, Any]] = []
    for part, alpha_deg, level, max_iter, why in DIAGNOSTIC_CASES:
        raw = {
            "family": "airfoil2d",
            "camber_pct": 4.0,
            "thickness_pct": 15.0,
            "reynolds": 6_000_000.0,
            "alpha_deg": alpha_deg,
            "transition": "NONE",
            "turb_model": "SST",
            "muscl_turb": True,
            "cauchy_elems": 400,
            "cauchy_eps": 1e-6,
            "conv_residual_minval": -9.0,
            "mesh_level": level,
            "max_iter": max_iter,
            "tag": f"t12_o1_diag_{part}",
        }
        model, errors, warnings = validate(raw)
        params = raw if model is None else to_params(model)
        cfg_unknown: list[str] = []
        if model is not None:
            geom = {"chord_m": 1.0, "reynolds": params["reynolds"], "alpha_deg": params["alpha_deg"]}
            cfg = render(params, geom, markers)
            cfg_unknown = unknown_keys(cfg, template_text)
        jobs.append(
            {
                "part": part,
                "why": why,
                "section": "NACA 4415",
                "params": params,
                "schema_valid": model is not None,
                "schema_errors": errors,
                "schema_warnings": warnings,
                "unknown_su2_keys": cfg_unknown,
            }
        )

    return {
        "what": (
            "Spec 004 Phase 2A diagnostic mini-batch for Task 12 O-1 (NACA 4415, Re 6M): "
            "fully turbulent Menter SST (V2003m) + MUSCL_TURB=YES + tighter Cauchy (400 elems, 1E-6) "
            "+ CONV_RESIDUAL_MINVAL=-9."
        ),
        "written_by": "python -m designs.make_task12_o1_diagnostic",
        "reference_failure": "docs/validation/2026-12-02_task12_o1_su2_polars.md",
        "root_cause_report": "docs/validation/2026-12-27_task12_o1_su2_root_cause.md",
        "n_jobs": len(jobs),
        "n_valid": sum(1 for j in jobs if j["schema_valid"] and not j["unknown_su2_keys"]),
        "jobs": jobs,
    }


OUT_V2 = ROOT / "designs/task12_o1_diagnostic_v2_batch.json"

DIAGNOSTIC_V2_CASES: tuple[tuple[str, float, str, int, str], ...] = (
    ("validation_sst_v2", 0.0, "medium", 8000, "zero-angle lift/drag & medium-vs-fine baseline"),
    ("validation_sst_v2", 4.0, "medium", 8000, "linear-range lift-curve slope check"),
    ("validation_sst_v2", 8.0, "medium", 8000, "high-lift linear-range & medium-vs-fine baseline"),
    ("validation_sst_v2", 12.0, "medium", 8000, "pre-stall approach"),
    ("validation_sst_v2", 14.0, "medium", 10000, "near experimental stall (14.3 deg in NACA 824)"),
    ("validation_sst_v2", 16.0, "medium", 10000, "stall peak region (Phase 2B SST reached 1.7511)"),
    ("validation_sst_v2", 18.0, "medium", 10000, "post-stall turnover confirmation"),
    ("validation_sst_v2", 20.0, "medium", 10000, "deep post-stall confirmation (matches O-1 upper angle)"),
    ("mesh_check_sst_v2", 0.0, "fine", 12000, "fine-mesh drag convergence at 0 deg"),
    ("mesh_check_sst_v2", 8.0, "fine", 12000, "fine-mesh drag convergence at 8 deg (previously timed out at cfl_max=20)"),
)


def build_diagnostic_v2_specs() -> dict[str, Any]:
    """Build and validate the Phase 2C 10-case O-1 SU2 SST diagnostic batch with accelerated CFL adaptation."""
    template_text = SU2_TEMPLATE.read_text(encoding="utf-8")
    markers: dict[str, list[Any]] = {"airfoil": [], "farfield": []}
    jobs: list[dict[str, Any]] = []
    for part, alpha_deg, level, max_iter, why in DIAGNOSTIC_V2_CASES:
        raw = {
            "family": "airfoil2d",
            "camber_pct": 4.0,
            "thickness_pct": 15.0,
            "reynolds": 6_000_000.0,
            "alpha_deg": alpha_deg,
            "transition": "NONE",
            "turb_model": "SST",
            "muscl_turb": True,
            "cfl_max": 100.0,
            "cfl_adapt_down": 0.7,
            "cfl_adapt_up": 1.15,
            "cfl_adapt_min": 10.0,
            "linear_solver_iter": 40,
            "cauchy_elems": 400,
            "cauchy_eps": 1e-6,
            "conv_residual_minval": -10.0,
            "mesh_level": level,
            "max_iter": max_iter,
            "tag": f"t12_o1_diag_v2_{part}",
        }
        model, errors, warnings = validate(raw)
        params = raw if model is None else to_params(model)
        cfg_unknown: list[str] = []
        if model is not None:
            geom = {"chord_m": 1.0, "reynolds": params["reynolds"], "alpha_deg": params["alpha_deg"]}
            cfg = render(params, geom, markers)
            cfg_unknown = unknown_keys(cfg, template_text)
        jobs.append(
            {
                "part": part,
                "why": why,
                "section": "NACA 4415",
                "params": params,
                "schema_valid": model is not None,
                "schema_errors": errors,
                "schema_warnings": warnings,
                "unknown_su2_keys": cfg_unknown,
            }
        )

    return {
        "what": (
            "Spec 004 Phase 2C diagnostic batch for Task 12 O-1 (NACA 4415, Re 6M): "
            "fully turbulent Menter SST (V2003m) + MUSCL_TURB=YES + CFL_ADAPT_PARAM=(0.7,1.15,10,100) "
            "+ LINEAR_SOLVER_ITER=40 + tighter Cauchy (400 elems, 1E-6) across 0..20 deg medium and 0/8 deg fine."
        ),
        "written_by": "python -m designs.make_task12_o1_diagnostic --v2",
        "reference_failure": "docs/validation/2026-12-02_task12_o1_su2_polars.md",
        "phase2b_report": "docs/validation/2026-12-27_task12_o1_diagnostic_results.md",
        "n_jobs": len(jobs),
        "n_valid": sum(1 for j in jobs if j["schema_valid"] and not j["unknown_su2_keys"]),
        "jobs": jobs,
    }


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Generate Task 12 O-1 SU2 diagnostic batches")
    ap.add_argument("--v2", action="store_true", help="Write the Phase 2C 10-case v2 diagnostic batch")
    args = ap.parse_args(argv)
    if args.v2:
        doc = build_diagnostic_v2_specs()
        OUT_V2.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {OUT_V2.relative_to(ROOT)}: {doc['n_valid']}/{doc['n_jobs']} schema- and SU2-key-valid")
    else:
        doc = build_diagnostic_specs()
        OUT.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {OUT.relative_to(ROOT)}: {doc['n_valid']}/{doc['n_jobs']} schema- and SU2-key-valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
