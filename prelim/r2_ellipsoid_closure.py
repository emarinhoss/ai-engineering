"""Spec 003: Task 12 Real 450 shp r2 Closure Under the L2 Ellipsoid (r = 3) Ruling.

    python -m prelim.r2_ellipsoid_closure all --out runs/task12/pd/2026-12-27/r2_closure \\
        --report docs/validation/2026-12-27_task12_r2_closure.md

Closes the open Gate C re-size action using the real 450 shp Rolls-Royce M250-B17F engine (no
photo-scaling) and unchanged physical uncertainty bands from data/task12/ledger_r2.yaml, applying
the Spec 002 ruling (L2 ellipsoid r = 3, 3-sigma RSS bound, h_T = 1.05 on R5, h >= 1.0 on R7;
cross-checked against Bertsimas-Sim budgeted Gamma = 8):
  1. passes:  iteratively size (W/S = 13, A = 7) at 450 shp under ellipsoid_r_3 and re-measure the
              3D loft + P4 Multhopp + GC-1 padded sponson/track until PD-26 tolerances converge.
  2. checks:  run P3/P4/P5/P7/P8, Stage 1 compliance, V-n, Stage 3 performance, NR-13 step-doubling,
              multi-set robustness horizons, and all six prelim/r2_checks.py verifications
              (clearance, stability, built, gatea, compliance matrix, summary).
  3. report:  render docs/validation/2026-12-27_task12_r2_closure.md purely from recorded JSONs.
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import shutil
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from conceptual import uav
from measurement import info_gap, stage1_compliance, stage3_perf, vn_check
from measurement import info_gap_sets as igs
from measurement import robust_sizing as rs
from prelim import p9_r1 as p9
from prelim import p9_study as st
from prelim import p9b_gear as gb
from prelim import r2_checks as ck
from prelim import r2_resize as r2
from prelim import task12_decision_study as ds
from prelim.design_state import AircraftState, DesignManifest

REPO = p9.REPO
PASS0_SRC = REPO / "runs/task12/pd/2026-11-30/r2/pass0/inputs.json"
LEDGER_R2 = r2.LEDGER_R2
R1_DESIGN = r2.R1
R1_RERUNS = REPO / "runs/task12/pd/2026-11-29/p9b/reruns/reruns.json"

CELL_WS = 13.0
CELL_A = 7.0
POWER_HP = 450.0
RULING_GEOMETRY = "ellipsoid"
RULING_RADIUS = 3.0
RULING_KEY = "ellipsoid_r_3"
H_T = ds.H_T
H_GATE = ds.H_GATE
SEED = ds.SEED
MAX_PASSES = 5


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(info_gap._json_safe(data), indent=2, default=float) + "\n", encoding="utf-8")


def _rel(path: Path) -> str:
    return str(path.resolve().relative_to(REPO.resolve()))


def _compute_oats(built: info_gap.Built, variables: list[dict[str, Any]], need_h: float, workers: int) -> dict[str, Any]:
    r5_fn, _ = ds.make_r5_guarantee_score(built, need_h)
    cliff_fn, _ = ds.make_r5_cliff_score(built)
    to_fn, ld_fn, _ = ds.make_r7_scores(built)
    ds._POOL_CTX.clear()
    ds._POOL_CTX.update(fns={"r5": r5_fn, "cliff": cliff_fn, "to": to_fn, "ld": ld_fn}, variables=variables)
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("fork")) as ex:
            return dict(ex.map(ds._worker_oat, ("r5", "cliff", "to", "ld")))
    return dict(map(ds._worker_oat, ("r5", "cliff", "to", "ld")))


# ---------------------------------------------------------------- Stage 1: iterative PD-26 loft-converged passes

def run_passes(out_dir: Path, max_passes: int = MAX_PASSES, workers: int = 4, log=print) -> dict[str, Any]:
    """Size (W/S=13, A=7) at real 450 shp under ellipsoid_r_3 and iterate PD-26 loft measurement to convergence."""
    t0 = time.time()
    out_dir.mkdir(parents=True, exist_ok=True)
    pass0_dst = out_dir / "pass0" / "inputs.json"
    pass0_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(PASS0_SRC, pass0_dst)
    pass0_log = PASS0_SRC.with_suffix(".log")
    if pass0_log.exists():
        shutil.copyfile(pass0_log, pass0_dst.with_suffix(".log"))

    rs.use_engine_as_is(True)
    rs.use_photo_scaled_chosen(False)
    R = r2.rulings()
    A_arr = yaml.safe_load(p9.ARRANGEMENT.read_text(encoding="utf-8"))
    _rule_name, rule = gb.chosen()
    kinds = gb.measured_kinds(rule)

    pass_records: list[dict[str, Any]] = []
    current_ledger = LEDGER_R2
    prev_L: float | None = None

    for k in range(1, max_passes + 1):
        t_pass = time.time()
        pdir = out_dir / f"pass{k}"
        pdir.mkdir(parents=True, exist_ok=True)
        existing_pass = pdir / "pass.json"
        if existing_pass.exists():
            pass_doc = p9.load(existing_pass)
            pass_records.append(pass_doc)
            prev_L = float(pass_doc["sizing"]["design"]["L_sized_h"])
            log(f"[Spec 003 pass {k}] resumed from {_rel(existing_pass)} "
                f"(W0={pass_doc['sizing']['design']['W0_lb']:.1f} lb, L={prev_L:.4f} h, "
                f"converged={pass_doc['converged']})")
            if pass_doc["converged"]:
                break
            continue
        if k > 1:
            ledger_k = pdir / "ledger_input.yaml"
            ledger_k.write_text(r2.ledger_r2_text(out_dir / f"pass{k - 1}" / "pass.json"), encoding="utf-8")
            uav.load_ledger(ledger_k)
            current_ledger = ledger_k

        log(f"[Spec 003 pass {k}] sizing real 450 shp M250-B17F (W/S={CELL_WS:g}, A={CELL_A:g}) "
            f"under {RULING_KEY} (h_T={H_T}) with {_rel(current_ledger)} ...")

        with p9.ledger_in_use(current_ledger):
            L_vals, L_entries = uav.load_ledger(current_ledger)
            variables = info_gap.uncertain_variables(L_entries)
            need_h = float(L_vals["r5_robust_hours"])

            # Reference design for OAT sensitivity directions on this pass's ledger.
            L_ref_h = prev_L if prev_L is not None else 8.75
            sized_ref, info_ref = rs.close_with_retry(
                lambda g, _l=L_ref_h: rs.sized_aircraft_guess(POWER_HP, CELL_WS, CELL_A, _l, g, vc_rule=rs.VC_RULE),
                rs.first_guess(POWER_HP, L_ref_h),
            )
            if sized_ref is None:
                raise ValueError(f"pass {k} reference design did not close: {info_ref}")
            _, L_ref_built, rec_ref = sized_ref
            built_ref = info_gap.Built(f"ref_pass{k}", record=(rec_ref, L_ref_built, rs.engine_table()))
            oat = _compute_oats(built_ref, variables, need_h, workers=workers)

            lo_h = 8.0 if prev_L is None else max(8.0, prev_L - 1.0)
            hi_h = 12.0 if prev_L is None else min(13.0, prev_L + 1.5)
            sized_res = ds._size_450_cell_for_set(
                CELL_WS, CELL_A, RULING_GEOMETRY, 1.0, RULING_RADIUS,
                variables, need_h, oat["r5"], oat["to"], oat["ld"],
                h_target=H_T, lo=lo_h, hi=hi_h, tol=0.03125,
            )
            if not sized_res["ok"] or sized_res["design"] is None:
                raise RuntimeError(f"pass {k} did not find a feasible 450 shp design: {sized_res['status']}")

            des = sized_res["design"]
            rec = des["_rec"]
            prev_L = float(des["L_sized_h"])

            cand_row = dict(
                rs.candidate_row(POWER_HP, CELL_WS, CELL_A),
                ok=True,
                status=sized_res["status"],
                L_sized_h=float(des["L_sized_h"]),
                W0_lb=float(des["W0_lb"]),
                fuel_lb=float(des["fuel_lb"]),
                We_lb=float(des["We_lb"]),
                span_ft=float(des["span_ft"]),
                power_margin=float(des["power_margin"]),
                V_C_eas_kt=float(des["V_C_eas_kt"]),
                failed=[],
                ruling_set=RULING_KEY,
                ruling_geometry=RULING_GEOMETRY,
                ruling_radius_scale=RULING_RADIUS,
                ruling_h_T=H_T,
            )
            design_path = rs.write_record_rec(cand_row, pdir / "r2", rec)

        # Measure PD-26 loft & P4 geometry on the sized r2 design.
        d_rec = p9.load(design_path)
        L_rec = uav.load_ledger(design_path.parent / "ledger.yaml")[0]
        values, detail, route = r2.measure_on(d_rec, L_rec, A_arr, rule, log)
        comp_rows, ok = r2.compare(L_rec, values, kinds, R["padded"])
        padded_ok = all(comp_rows[name]["sized_with_at_least_measured"] for name in R["padded"])
        changed = [name for name, row in comp_rows.items() if not row["within"]]
        converged = bool(ok and padded_ok)

        pass_doc = {
            "inputs": {
                "timestamp_utc": _utc_now(),
                "git_commit": ds._git_commit(),
                "ledger": _rel(current_ledger),
                "ledger_sha256": p9.sha256(current_ledger),
                "ruling_set": RULING_KEY,
                "ruling_geometry": RULING_GEOMETRY,
                "ruling_radius_scale": RULING_RADIUS,
                "h_T": H_T,
                "seed": SEED,
            },
            "pass": k,
            "sizing": {
                "record": _rel(design_path),
                "design": {kk: vv for kk, vv in des.items() if not kk.startswith("_")},
                "converged": True,
                "iterations": [{"L_sized_h": float(des["L_sized_h"]), "W0_lb": float(des["W0_lb"])}],
            },
            "values": values,
            "detail": detail,
            "p4_route": route,
            "comparison": comp_rows,
            "inputs_unchanged": ok,
            "padded": {
                "names": R["padded"],
                "factor": r2.PAD,
                "every_padded_value_at_least_measured": padded_ok,
            },
            "converged": converged,
            "changed_entries": changed,
            "runtime_s": time.time() - t_pass,
        }
        _write_json(pdir / "pass.json", pass_doc)
        pass_records.append(pass_doc)
        log(f"[Spec 003 pass {k}] W0={des['W0_lb']:.1f} lb, L={des['L_sized_h']:.4f} h, "
            f"span={des['span_ft']:.2f} ft, V_C={des['V_C_eas_kt']:.0f} kt, "
            f"within={ok}, padded_ok={padded_ok}, changed={changed or 'none'} ({time.time() - t_pass:.1f}s)")
        if converged:
            break

    if not pass_records or not pass_records[-1]["converged"]:
        raise RuntimeError(f"PD-26 loft measurement did not converge within {max_passes} passes")

    summary = {
        "n_passes": len(pass_records),
        "converged": True,
        "final_design": pass_records[-1]["sizing"]["record"],
        "final_pass": _rel(out_dir / f"pass{len(pass_records)}" / "pass.json"),
        "runtime_s": time.time() - t0,
    }
    _write_json(out_dir / "passes_summary.json", summary)
    return summary


# ---------------------------------------------------------------- Stage 2: full P3/P4/P5/P7/P8 + Gate B + Gate C checks

def _run_gate_b_checks(out_dir: Path, design_path: Path, log=print) -> dict[str, Path]:
    """Run measurement.stage1_compliance, vn_check, and stage3_perf into out_dir/checks."""
    cdir = out_dir / "checks"
    cdir.mkdir(parents=True, exist_ok=True)
    rel_des = _rel(design_path)

    log("[Spec 003 checks] running stage1_compliance, vn_check, stage3_perf ...")
    comp_path = cdir / "compliance.json"
    vn_path = cdir / "vn.json"
    perf_path = cdir / "perf.json"
    stage1_compliance.main(["--design", rel_des, "--out", _rel(comp_path)])
    vn_check.main(["--design", rel_des, "--out", _rel(vn_path)])
    stage3_perf.main(["--design", rel_des, "--out", _rel(perf_path)])
    return {
        "compliance": comp_path,
        "vn": vn_path,
        "stage3": perf_path,
    }


def _run_reruns_and_p8(out_dir: Path, design_path: Path, allow_dirty: bool = False, log=print) -> tuple[Path, Path]:
    """Run P3/P4/P5/P7 re-runs and P8 envelope protection on the converged r2 design."""
    rdir = out_dir / "reruns"
    rdir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    d = p9.load(design_path)
    L = uav.load_ledger(design_path.parent / "ledger.yaml")[0]
    A = yaml.safe_load(p9.ARRANGEMENT.read_text(encoding="utf-8"))

    log("[Spec 003 checks] running P3 gates, P4 route, P5 loads, P7 spar ...")
    res: dict[str, Any] = {
        "inputs": {
            "timestamp_utc": _utc_now(),
            "git_commit": ds._git_commit(),
            "design": _rel(design_path),
            "design_sha256": p9.sha256(design_path),
            "ledger_sha256": p9.sha256(design_path.parent / "ledger.yaml"),
            "seed": None,
            "seed_note": "no random numbers are drawn in these re-runs",
        }
    }
    res["p3"] = st.p3_on_r1(d, L, A, rdir, log=log)
    res["p4"] = st.p4_on_r1(d, L, A, log=log)
    c5 = st.p5_context(design_path, res["p4"]["ballast"]["ballast_every_loading_lb"])
    res["p5"] = st.p5_on_r1(c5)
    log("  P5 acceptance: " + ", ".join(f"row {a['row']} {a['verdict']}" for a in res["p5"]["acceptance"]))
    res["p7"] = st.p7_on_r1(d, L, A, res["p4"], res["p5"], log=log)
    res["runtime_s"] = time.time() - t0
    _write_json(rdir / "reruns.json", p9.plain(res))
    _write_json(rdir / "p5_r1.json", p9.plain(res["p5"]))

    p8_path = _run_p8_only(out_dir, design_path, allow_dirty=allow_dirty, log=log)
    return rdir / "reruns.json", p8_path


def _run_p8_only(out_dir: Path, design_path: Path, allow_dirty: bool = False, log=print) -> Path:
    """Run P8 envelope protection on r2 using existing reruns.json, writing p8_r2/p8.log."""
    p8dir = out_dir / "p8_r2"
    p8dir.mkdir(parents=True, exist_ok=True)
    log("[Spec 003 checks] running P8 envelope protection on r2 ...")
    p8_log = ck.logger(p8dir, "p8")
    st.cmd_p8(
        p8dir,
        design_path,
        out_dir / "reruns/reruns.json",
        p8_log,
        name="r2",
        status=(
            "**P8's code run on r2** (prelim/r2_ellipsoid_closure) under the Spec 003 ellipsoid r=3 "
            "ruling with data/task12/ledger_r2.yaml physical bands unchanged."
        ),
        allow_dirty=allow_dirty,
        own_root=out_dir,
    )
    return p8dir / "p8.json"


def _run_robustness_and_step_doubling(out_dir: Path, design_path: Path, workers: int = 4, log=print) -> tuple[Path, Path]:
    """Run multi-set robustness horizons (ellipsoid_r_3 ruling + cross-checks) and NR-13 step doubling."""
    rob_dir = out_dir / "robustness"
    rob_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    rs.use_engine_as_is(True)
    rs.use_photo_scaled_chosen(False)
    design_ledger = design_path.parent / "ledger.yaml"
    L_vals, L_entries = uav.load_ledger(design_ledger)
    variables = info_gap.uncertain_variables(L_entries)
    need_h = float(L_vals["r5_robust_hours"])
    built = info_gap.Built(str(design_path))

    log(f"[Spec 003 robustness] evaluating horizons across box, budgeted(5, 8), ellipsoid(2, 3) (workers={workers}) ...")
    sets_summary = ds.evaluate_all_horizons(
        built, variables, need_h=need_h,
        gamma_values=(5.0, 8.0), radius_scales=(2.0, 3.0),
        h_max=2.5, h_tol=1e-2, n_random=12, refine_sweeps=1,
        seed=SEED, workers=workers, log=log,
    )
    for k, row in sets_summary.items():
        log(f"  {k:18s}: R5={row['R5_guarantee_h_hat']:.4f}  cliff={row['R5_cliff_h_hat']:.4f}  "
            f"R7={row['R7_h_hat']:.4f}  gateB={row['gate_b_pass']}  h_T={row['meets_h_T_1_05']}")

    # Evaluate exact worst endurance point at h=1 under the ruled ellipsoid_r_3 set for r2_checks.cmd_built.
    r5_fn, _r5_lim = ds.make_r5_guarantee_score(built, need_h)
    w_h1 = igs.worst_case(
        r5_fn, variables, 1.0, geometry=RULING_GEOMETRY, gamma=1.0, radius_scale=RULING_RADIUS,
        limit=None, n_random=16, seed=SEED + 555, refine_sweeps=1,
    )
    moved_h1 = {
        v["name"]: float(w_h1["theta"][v["name"]])
        for v in variables
        if abs(float(w_h1["theta"][v["name"]]) - float(v["nominal"])) > 1e-12
    }
    hours_h1, _ = built.hours_detail(w_h1["theta"])
    nom_hours, _ = built.hours_detail({})
    nom_to, nom_ld = built.field_lengths({})

    # NR-13 step-doubling check.
    log("[Spec 003 robustness] running NR-13 step-doubling check ...")
    with p9.ledger_in_use(design_ledger):
        sd = st.step_doubling(design_path, need_h)
    for k, v in sd.items():
        if isinstance(v, dict) and v.get("closed"):
            log(f"  step doubling ({k}): {v['W0_as_run_lb']:.2f} -> {v['W0_x2_lb']:.2f} lb "
                f"({100.0 * v['W0_change_relative']:+.4f} %, within={v['within_tolerance']})")

    ruled = sets_summary[RULING_KEY]
    hh_ruled = {
        "R5_guarantee": float(ruled["R5_guarantee_h_hat"]),
        "R5_cliff": float(ruled["R5_cliff_h_hat"]),
        "R7_TO": float(ruled["R7_to_h_hat"]),
        "R7_LD": float(ruled["R7_ld_h_hat"]),
        "R7": float(ruled["R7_h_hat"]),
    }

    # Build info_gap.json compatible with prelim/r2_checks.py (matrix_r2 & gatea).
    ig_doc = {
        "inputs": {
            "timestamp_utc": _utc_now(),
            "git_commit": ds._git_commit(),
            "design": _rel(design_path),
            "ruling_set": RULING_KEY,
            "ruling_geometry": RULING_GEOMETRY,
            "ruling_radius_scale": RULING_RADIUS,
            "seed": SEED,
        },
        "n_variables": len(variables),
        "nominal": {"R5_hours": float(nom_hours), "takeoff_ft": float(nom_to), "landing_ft": float(nom_ld)},
        "h_hat": {k: {"h_hat": v} for k, v in hh_ruled.items()},
        "sets": sets_summary,
    }
    ig_path = rob_dir / "info_gap.json"
    _write_json(ig_path, ig_doc)

    rob_doc = {
        "inputs": {
            "timestamp_utc": _utc_now(),
            "git_commit": ds._git_commit(),
            "design": _rel(design_path),
            "design_sha256": p9.sha256(design_path),
            "ruling_set": RULING_KEY,
            "seed": SEED,
            "processes": workers,
        },
        "ruling_set": RULING_KEY,
        "sets": sets_summary,
        "modes": {
            "endurance": {
                "h_hat": hh_ruled["R5_guarantee"],
                "worst_at_h1": {
                    "hours": float(hours_h1),
                    "fuel_needed_lb": float(w_h1["score"]),
                    "moved": moved_h1,
                },
            },
            "cliff": {"h_hat": hh_ruled["R5_cliff"]},
            "binding_mode": "endurance" if hh_ruled["R5_guarantee"] <= hh_ruled["R5_cliff"] else "cliff",
        },
        "step_doubling": sd,
        "info_gap": {
            "file": _rel(ig_path),
            "h_hat": hh_ruled,
            "nominal": ig_doc["nominal"],
        },
        "runtime_s": time.time() - t0,
    }
    rob_path = rob_dir / "robustness.json"
    _write_json(rob_path, rob_doc)
    return rob_path, ig_path


def _run_r2_checks_and_manifest(
    out_dir: Path, design_path: Path, allow_dirty: bool = False, t0: float | None = None, log=print
) -> dict[str, Any]:
    """Run all six prelim/r2_checks.py commands with per-folder logs, then write manifest.yaml and closure_state.json."""
    t_start = time.time() if t0 is None else t0
    ck.set_root(out_dir, allow_dirty=allow_dirty, own_root=out_dir)

    pass0_log = PASS0_SRC.with_suffix(".log")
    pass0_dst_log = out_dir / "pass0" / "inputs.log"
    if pass0_log.exists() and not pass0_dst_log.exists():
        pass0_dst_log.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(pass0_log, pass0_dst_log)

    # Execute all six prelim/r2_checks.py commands on real converged r2 records, each with its own folder log.
    for cmd_name, fn, sub in (
        ("clearance", ck.cmd_clearance, "clearance"),
        ("stability", ck.cmd_stability, "stability"),
        ("built", ck.cmd_built, "built"),
        ("gatea", ck.cmd_gatea, "gatea"),
        ("compliance", ck.cmd_compliance, "compliance_matrix"),
        ("summary", ck.cmd_summary, "summary"),
    ):
        sub_dir = out_dir / sub
        sub_dir.mkdir(parents=True, exist_ok=True)
        log(f"[Spec 003 r2_checks] running {cmd_name} ...")
        fn(sub_dir, ck.logger(sub_dir, cmd_name))

    # Save unified AircraftState & DesignManifest snapshot.
    state = AircraftState.from_records(design_path, loft_path=out_dir / "reruns/reruns.json")
    manifest = DesignManifest.from_paths(
        {
            "r1_design": R1_DESIGN,
            "r2_design": design_path,
            "ledger_r2_base": LEDGER_R2,
            "ledger_r2_converged": design_path.parent / "ledger.yaml",
            "reruns": out_dir / "reruns/reruns.json",
            "robustness": out_dir / "robustness/robustness.json",
            "compliance_matrix": out_dir / "compliance_matrix/compliance_matrix.json",
            "summary": out_dir / "summary/summary.json",
        },
        repo_root=REPO,
        compute_hashes=True,
    )
    manifest.save(out_dir / "manifest.yaml")
    closure_meta = {
        "timestamp_utc": _utc_now(),
        "git_commit": ds._git_commit(),
        "ruling_set": RULING_KEY,
        "r2_state": state.to_dict(),
        "r2_consistency_warnings": state.consistency_warnings(),
        "runtime_s": time.time() - t_start,
    }
    _write_json(out_dir / "closure_state.json", closure_meta)
    return closure_meta


def run_checks(out_dir: Path, workers: int = 4, allow_dirty: bool = False, log=print) -> dict[str, Any]:
    """Run the full preliminary-design, Gate B, robustness, and Gate C r2_checks suite on converged r2."""
    t0 = time.time()
    ck.set_root(out_dir, allow_dirty=allow_dirty, own_root=out_dir)
    design_path = ck.design()
    log(f"[Spec 003 checks] verifying converged r2 design: {_rel(design_path)}")

    _run_gate_b_checks(out_dir, design_path, log=log)
    _run_reruns_and_p8(out_dir, design_path, allow_dirty=allow_dirty, log=log)
    _run_robustness_and_step_doubling(out_dir, design_path, workers=workers, log=log)
    return _run_r2_checks_and_manifest(out_dir, design_path, allow_dirty=allow_dirty, t0=t0, log=log)


def run_clean_checks(out_dir: Path, allow_dirty: bool = False, log=print) -> dict[str, Any]:
    """Re-run P8 and the six r2_checks records from a clean committed tree without recomputing passes or robustness."""
    t0 = time.time()
    ck.set_root(out_dir, allow_dirty=allow_dirty, own_root=out_dir)
    design_path = ck.design()
    log(f"[Spec 003 clean-checks] refreshing provenance-tracked records for {_rel(design_path)}")
    _run_p8_only(out_dir, design_path, allow_dirty=allow_dirty, log=log)
    return _run_r2_checks_and_manifest(out_dir, design_path, allow_dirty=allow_dirty, t0=t0, log=log)


# ---------------------------------------------------------------- Stage 3: Report generator (reads JSONs only)

def render_report(out_dir: Path) -> str:
    """Render docs/validation/2026-12-27_task12_r2_closure.md strictly from recorded JSONs."""
    passes_sum = p9.load(out_dir / "passes_summary.json")
    pass_docs = [p9.load(p) for p in sorted(out_dir.glob("pass[1-9]/pass.json"))]
    last_pass = pass_docs[-1]
    design_path = REPO / last_pass["sizing"]["record"]
    d2 = p9.load(design_path)
    d1 = p9.load(R1_DESIGN)
    rr2 = p9.load(out_dir / "reruns/reruns.json")
    rob = p9.load(out_dir / "robustness/robustness.json")
    cl = p9.load(out_dir / "clearance/clearance.json")
    stab = p9.load(out_dir / "stability/stability.json")
    built = p9.load(out_dir / "built/built.json")
    mat = p9.load(out_dir / "compliance_matrix/compliance_matrix.json")
    summ = p9.load(out_dir / "summary/summary.json")
    s1_comp = p9.load(out_dir / "checks/compliance.json")
    vn = p9.load(out_dir / "checks/vn.json")
    s3 = p9.load(out_dir / "checks/perf.json")
    p8 = p9.load(out_dir / "p8_r2/p8.json")

    rel_dir = _rel(out_dir)
    ruled = rob["sets"][RULING_KEY]
    acc_map = {a["row"]: a for a in summ["acceptance"]}
    mg = cl["main_gear_boxes"]
    p4_on = rr2["p4"]["envelope"]["payload_on"]
    p4_tip = rr2["p4"]["envelope"]["payload_on_by_empty_weight_factor"]["1"]["tipback_min_deg"]
    p4_stab = stab["cases"]["p4_route"]["variants"]["with_sponsons_3_7"]
    p4_stab_310 = stab["cases"]["p4_route"]["variants"]["with_sponsons_3_7_and_3_10"]
    sd = rob["step_doubling"]

    lines = [
        "# Task 12 Preliminary Design Closure: Real 450 shp `r2` Under the $L_2$ Ellipsoid ($r = 3$) Ruling",
        "",
        f"Generated by `python -m prelim.r2_ellipsoid_closure report --out {rel_dir}` from recorded JSON files under `{rel_dir}/`.",
        f"Code commit `{last_pass['inputs']['git_commit'][:10]}`; seed `{last_pass['inputs']['seed']}`; base ledger `data/task12/ledger_r2.yaml` (zero physical uncertainty bands narrowed).",
        "",
        "## In short",
        "",
        f"- **Converged real-450-shp `r2` (`W/S = {d2['W_S']:g}`, `A = {d2['A']:g}`, RR M250-B17F as-is):** "
        f"PD-26 3D loft measurement converged in **{passes_sum['n_passes']} passes** to **`W0 = {d2['W0_lb']:.1f} lb`** "
        f"(`We = {d2['We_lb']:.1f} lb`, `fuel = {d2['fuel_lb']:.1f} lb`, `L_sized = {last_pass['sizing']['design']['L_sized_h']:.4f} h`, "
        f"`span = {d2['wing']['span']:.2f} ft`, `V_C = {last_pass['sizing']['design']['V_C_eas_kt']:.0f} kt EAS`), "
        f"**{d1['W0_lb'] - d2['W0_lb']:.1f} lb lighter** and **{d1['wing']['span'] - d2['wing']['span']:.2f} ft shorter span** than `r1` (`{d1['W0_lb']:.1f} lb`, `{d1['wing']['span']:.2f} ft`).",
        f"- **Robustness under ruled $L_2$ ellipsoid ($r = 3$, 62 uncertain variables):** "
        f"R5 guarantee $\\hat{{h}}$ = **{ruled['R5_guarantee_h_hat']:.4f}** (lower bracket of `h_tol = 0.01` around $h_T = 1.05$), "
        f"R5 cliff $\\hat{{h}}$ = **{ruled['R5_cliff_h_hat']:.4f}**, R7 $\\hat{{h}}$ = **{ruled['R7_h_hat']:.4f}**. "
        f"Cross-check under Bertsimas–Sim $\\Gamma = 8$: R5 = **{rob['sets']['budgeted_gamma_8']['R5_guarantee_h_hat']:.4f}**, "
        f"R7 = **{rob['sets']['budgeted_gamma_8']['R7_h_hat']:.4f}**.",
        f"- **Gate C actions & preliminary-design checks (`prelim/r2_checks.py`):** "
        f"P3 Gate 4 main-gear clearance = **{mg['refined_clearance_in']:.4f} in** vs {cl['required_in']:.1f} in (`all_inside_at_required = {mg['all_inside_at_required']}`); "
        f"P4 overturn = **{p4_on['overturn_max_deg']:.2f} deg** vs {rr2['p4']['ground']['overturn_limit_deg']:g} deg (**{rr2['p4']['rows']['overturn']}**); "
        f"P4 static margin with GC-9 `(3.7)` = **{p4_stab['static_margin']['full']:.4f} / {p4_stab['static_margin']['empty']:.4f} MAC**; "
        f"P5 rows = **{', '.join(a['verdict'] for a in rr2['p5']['acceptance'])}**; "
        f"P7 spar = **{rr2['p7']['row5']['spar_lb']:.2f} lb** ({', '.join(a['verdict'] for a in rr2['p7']['acceptance'])}); "
        f"P8 EP-3 overspeed floor = **{p8['ep3']['stated_excursion_floor_kt']:.1f} kt EAS**.",
        f"- **Compliance matrix (`{rel_dir}/compliance_matrix/compliance_matrix.json`):** "
        f"{len(mat['rows'])} rows ({', '.join(f'{v} {k}' for k, v in mat['counts'].items())}); "
        f"failed: **{'; '.join(mat['failed']) if mat['failed'] else 'none'}**.",
        "",
        "## 1. PD-26 Loft-Converged Sizing Passes",
        "",
        "| Pass | $L_{\\text{sized}}$ (h) | $W_0$ (lb) | Fuel (lb) | Span (ft) | $V_C$ (kt) | All within PD-26 | GC-1 padded $\\ge$ measured | Changed entries |",
        "|---:|---:|---:|---:|---:|---:|---|---|---|",
    ]
    for p in pass_docs:
        sdg = p["sizing"]["design"]
        ch = ", ".join(f"`{x}`" for x in p["changed_entries"]) or "none (converged)"
        lines.append(
            f"| {p['pass']} | {sdg['L_sized_h']:.4f} | {sdg['W0_lb']:.1f} | {sdg['fuel_lb']:.1f} | "
            f"{sdg['span_ft']:.2f} | {sdg['V_C_eas_kt']:.0f} | {p['inputs_unchanged']} | "
            f"{p['padded']['every_padded_value_at_least_measured']} | {ch} |"
        )

    lines += [
        "",
        "## 2. Design Comparison (`r1` vs Converged `r2`)",
        "",
        "| Metric | `r1` (`W/S=13, A=8`) | `r2` (`W/S=13, A=7`) | `r2 - r1` |",
        "|---|---:|---:|---:|",
        f"| Take-off weight $W_0$ (lb) | {d1['W0_lb']:.1f} | {d2['W0_lb']:.1f} | {d2['W0_lb'] - d1['W0_lb']:+.1f} |",
        f"| Empty weight $W_e$ (lb) | {d1['We_lb']:.1f} | {d2['We_lb']:.1f} | {d2['We_lb'] - d1['We_lb']:+.1f} |",
        f"| Fuel (lb) | {d1['fuel_lb']:.1f} | {d2['fuel_lb']:.1f} | {d2['fuel_lb'] - d1['fuel_lb']:+.1f} |",
        f"| Wing area (ft$^2$) | {d1['wing']['area']:.2f} | {d2['wing']['area']:.2f} | {d2['wing']['area'] - d1['wing']['area']:+.2f} |",
        f"| Wing span (ft) | {d1['wing']['span']:.2f} | {d2['wing']['span']:.2f} | {d2['wing']['span'] - d1['wing']['span']:+.2f} |",
        f"| $C_{{D,0}}$ at 20,000 ft | {d1['CD0']['mission_altitude']:.5f} | {d2['CD0']['mission_altitude']:.5f} | {d2['CD0']['mission_altitude'] - d1['CD0']['mission_altitude']:+.5f} |",
        f"| Take-off over 50 ft (ft) | {d1['performance']['takeoff_ft']:.0f} | {d2['performance']['takeoff_ft']:.0f} | {d2['performance']['takeoff_ft'] - d1['performance']['takeoff_ft']:+.0f} |",
        f"| Landing over 50 ft (ft) | {d1['performance']['landing_ft']:.0f} | {d2['performance']['landing_ft']:.0f} | {d2['performance']['landing_ft'] - d1['performance']['landing_ft']:+.0f} |",
        f"| Service ceiling (ft) | {d1['performance']['service_ceiling_ft']:.0f} | {d2['performance']['service_ceiling_ft']:.0f} | {d2['performance']['service_ceiling_ft'] - d1['performance']['service_ceiling_ft']:+.0f} |",
        f"| Fuselage extension (ft) | {d1['fuselage'].get('extension_ft', 0.0):.3f} | {d2['fuselage'].get('extension_ft', 0.0):.3f} | {d2['fuselage'].get('extension_ft', 0.0) - d1['fuselage'].get('extension_ft', 0.0):+.3f} |",
        "",
        "## 3. Robustness Horizons & NR-13 Step-Doubling on Converged `r2`",
        "",
        f"Record: `{rel_dir}/robustness/robustness.json` (62 uncertain variables; ruled set `{RULING_KEY}`).",
        "",
        "| Uncertainty set | Geometry | R5 guarantee $\\hat{h}$ | R5 cliff $\\hat{h}$ | R7 TO $\\hat{h}$ | R7 LD $\\hat{h}$ | R7 $\\hat{h}$ | Gate B ($\\ge 1.0$) |",
        "|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for key, row in rob["sets"].items():
        tag = f"`{key}` (ruled)" if key == RULING_KEY else f"`{key}`"
        lines.append(
            f"| {tag} | {row['geometry']} | {row['R5_guarantee_h_hat']:.4f} | {row['R5_cliff_h_hat']:.4f} | "
            f"{row['R7_to_h_hat']:.4f} | {row['R7_ld_h_hat']:.4f} | {row['R7_h_hat']:.4f} | "
            f"{'PASS' if row['gate_b_pass'] else 'FAIL'} |"
        )

    lines += [
        "",
        "**NR-13 Step-Doubling (`tolerance = 0.5%`):**",
    ]
    for k in ("cruise_and_loiter", "cruise_loiter_and_climb"):
        v = sd[k]
        lines.append(
            f"- `{k}`: `W0` {v['W0_as_run_lb']:.2f} -> {v['W0_x2_lb']:.2f} lb "
            f"({100.0 * v['W0_change_relative']:+.4f} %, within tolerance: **{v['within_tolerance']}**)."
        )

    cd0_lo = built["cd0_band"]["nominal_ends"]["low"]
    cd0_hi = built["cd0_band"]["nominal_ends"]["high"]
    cd0_w = built["cd0_band"]["worst_endurance_point_h1"]
    lines += [
        "",
        "## 4. Gate B & Gate C Verification Summary (`prelim/r2_checks.py`)",
        "",
        f"- **Stage 1 compliance (`checks/compliance.json`):** {sum(1 for r in s1_comp['rows'] if r['verdict'] == 'fail')} failed of {len(s1_comp['rows'])} rows.",
        f"- **V-n check (`checks/vn.json`):** worst relative reproduction error = `{vn['worst_relative_reproduction_error']:.3e}`.",
        f"- **Stage 3 performance (`checks/perf.json`):** {sum(1 for r in s3['rows'] if r.get('verdict') == 'fail')} failed of {len(s3['rows'])} rows.",
        "- **P3 Loft Gates (`reruns/reruns.json`):** " + ", ".join(
            f"G{g}={rr2['p3']['gates'][g].get('verdict_against_r1_build_up', rr2['p3']['gates'][g]['verdict'])}"
            for g in ("1", "2", "3", "4", "5", "6", "9")
        ) + ".",
        f"- **P3 Gate 4 exact clearance (`clearance/clearance.json`):** main-gear refined clearance = **{mg['refined_clearance_in']:.4f} in** "
        f"(required {cl['required_in']:.1f} in; all inside: **{mg['all_inside_at_required']}**; same loft check: **{cl['same_loft_check']['verdict']}**).",
        f"- **P4 Ground & Stability (`stability/stability.json`, `reruns/reruns.json`):** "
        f"overturn = **{p4_on['overturn_max_deg']:.2f} deg** (limit {rr2['p4']['ground']['overturn_limit_deg']:g} deg, **{rr2['p4']['rows']['overturn']}**); "
        f"tipback (nominal empty weight) = **{p4_tip:.2f} deg** (limit {rr2['p4']['ground']['tipback_needed_deg']:g} deg); "
        f"P4 static margin with `(3.7)` = **{p4_stab['static_margin']['full']:.4f} / {p4_stab['static_margin']['empty']:.4f} MAC** "
        f"(ballast {p4_stab['ballast']['ballast_every_loading_lb']:.0f} lb); "
        f"sensitivity with `(3.7)+(3.10)` = **{p4_stab_310['static_margin']['full']:.4f} / {p4_stab_310['static_margin']['empty']:.4f} MAC**.",
        f"- **P5 Loads & P7 Spar (`reruns/reruns.json`):** "
        f"P5 worst gust = **{rr2['p5']['row3']['worst_up']['n_up']:.3f} g / {rr2['p5']['row3']['worst_down']['n_down']:.3f} g**; "
        f"P7 spar = **{rr2['p7']['row5']['spar_lb']:.2f} lb** ({100.0 * rr2['p7']['row5']['share']:.1f} % of wing weight), "
        f"root ultimate moment = **{rr2['p7']['root_M_env_ult_lbft']:,.0f} lb-ft**.",
        f"- **`cd0_factor` band on `r2` as built (`built/built.json`):** "
        f"nominal = **{built['r2_built']['hours_on_station']:.3f} h**; "
        f"`cd0_factor = {cd0_lo['cd0_factor']:g}` -> **{cd0_lo['hours_on_station']:.3f} h**; "
        f"`cd0_factor = {cd0_hi['cd0_factor']:g}` -> **{cd0_hi['hours_on_station']:.3f} h**; "
        f"worst endurance point at $h = 1$ under `{RULING_KEY}` = **{cd0_w['hours_as_found']:.3f} h** "
        f"({cd0_w['hours_with_cd0_factor_1']:.3f} h with `cd0_factor = 1`).",
        "",
        "## 5. P9 Acceptance Rows (`summary/summary.json`)",
        "",
        "| Row | Criterion | Verdict |",
        "|---:|---|---|",
    ]
    for r_id in sorted(acc_map):
        a = acc_map[r_id]
        lines.append(f"| {r_id} | {a['what']} | **{a['verdict']}** |")

    lines += [
        "",
        "## 6. Remaining Open Items",
        "",
        "- **O-1 (SU2 CFD airfoil polars):** Still FAIL from 2026-12-02; addressed in Spec 004.",
        "- **P3 Gate 8 (OpenVSP cross-check):** Not run in this container (no OpenVSP interpreter installed).",
        "- **Legacy $L_\\infty$ box set:** Fails on `r2` (Table 3) as expected; `r2` closure relies on the owner adopting the $L_2$ ellipsoid ($r = 3$) or Bertsimas–Sim ($\\Gamma = 8$) uncertainty ruling.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Spec 003: Task 12 Real 450 shp r2 Closure")
    ap.add_argument("cmd", choices=("passes", "checks", "clean-checks", "report", "all"))
    ap.add_argument("--out", default="runs/task12/pd/2026-12-27/r2_closure")
    ap.add_argument("--report", default="docs/validation/2026-12-27_task12_r2_closure.md")
    ap.add_argument("--max-passes", type=int, default=MAX_PASSES)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--allow-dirty", action="store_true", help="Allow running checks on an uncommitted tree")
    args = ap.parse_args(argv)

    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = REPO / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    log_lines: list[str] = []

    def log(msg: str, **_) -> None:
        line = f"[{_utc_now()}] {msg}"
        print(line, flush=True)
        log_lines.append(line)
        (out_dir / f"{args.cmd}.log").write_text("\n".join(log_lines) + "\n", encoding="utf-8")

    if args.cmd in ("passes", "all"):
        run_passes(out_dir, max_passes=args.max_passes, workers=args.workers, log=log)
    if args.cmd in ("checks", "all"):
        run_checks(out_dir, workers=args.workers, allow_dirty=args.allow_dirty, log=log)
    if args.cmd == "clean-checks":
        run_clean_checks(out_dir, allow_dirty=args.allow_dirty, log=log)
    if args.cmd in ("report", "all"):
        rep = Path(args.report)
        if not rep.is_absolute():
            rep = REPO / rep
        rep.parent.mkdir(parents=True, exist_ok=True)
        rep.write_text(render_report(out_dir), encoding="utf-8")
        log(f"wrote report {_rel(rep)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
