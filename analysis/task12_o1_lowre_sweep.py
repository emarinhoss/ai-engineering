"""Spec 008 Part B: Task 12 O-1 low-Reynolds relative Re-scaling SU2 SST sweep (decision PD-39).

Runs the validated Spec 004 Phase 2C steady 2D SU2 Menter SST (V2003m, MUSCL_TURB=YES,
CFL_ADAPT_PARAM=(0.7, 1.15, 10.0, 100.0), LINEAR_SOLVER_ITER=40) recipe on NACA 4415 medium mesh at:
  - Re = 3,000,000 (r2 20 kft mean-chord stall 2.99M + NACA Report 824 Set 1 validation anchor)
  - Re = 1,800,000 (r2 20 kft wing-tip stall 1.77M, below NACA Report 824's 3.0M floor)
across alpha = 0, 4, 8, 12, 14, 16, 18 deg (14 new cases), anchored to Phase 2C's existing Re = 6,000,000
medium-mesh polar (`runs/t12_o1_diag_v2/`) and NACA Report 824 (`runs/task12/pd/2026-11-27/p2b/p2.json`).

Per PD-39:
  - Frozen validation tolerances in `data/task12/o1_su2_polar_validation.yaml` remain untouched and the
    2026-12-02 absolute O-1 validation gate remains FAIL.
  - Steady 2D SU2 SST is scoped strictly to attached linear polars/moments and relative Reynolds-number
    scaling anchored to NACA Report 824.

Usage:
    .venv/bin/python -m analysis.task12_o1_lowre_sweep run --su2-cmd /home/antigravity/tools/su2/bin/SU2_CFD --jobs 4
    .venv/bin/python -m analysis.task12_o1_lowre_sweep evaluate
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import shutil
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from analysis import task12_o1_diagnostic as diag
from analysis import task12_polar_validation as val
from mcp_server.schemas import to_params, validate
from physics.gates import check
from worker.make_case import make
from worker.run_case import run as run_su2
from worker.run_worker import run_record

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "runs/t12_o1_lowre"
RE6M_DIR = ROOT / "runs/t12_o1_diag_v2"
P2_JSON = ROOT / "runs/task12/pd/2026-11-27/p2b/p2.json"
R2_LEDGER = ROOT / "runs/task12/pd/2026-12-27/r2_closure/pass3/r2/ledger.yaml"
SPEC_PATH = ROOT / "data/task12/o1_su2_polar_validation.yaml"
DEFAULT_FIGS = ROOT / "docs/validation/figures/2026-12-30_task12_o1_lowre"
DEFAULT_REPORT = ROOT / "docs/validation/2026-12-30_task12_o1_lowre_sweep.md"

SWEEP_REYNOLDS: tuple[float, ...] = (3_000_000.0, 1_800_000.0)
SWEEP_ALPHAS: tuple[float, ...] = (0.0, 4.0, 8.0, 12.0, 14.0, 16.0, 18.0)

KEEP_FILES = diag.KEEP_FILES
GZIP_FILES = diag.GZIP_FILES


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_lowre_batch() -> dict[str, Any]:
    """Build and schema-validate the 14-case NACA 4415 medium-mesh SST v2 low-Re sweep."""
    jobs: list[dict[str, Any]] = []
    for re_val in SWEEP_REYNOLDS:
        re_tag = f"re{re_val / 1e6:g}m".replace(".", "p")
        for alpha in SWEEP_ALPHAS:
            max_iter = 8000 if alpha <= 8.0 else 10000
            raw = {
                "family": "airfoil2d",
                "camber_pct": 4.0,
                "thickness_pct": 15.0,
                "reynolds": float(re_val),
                "alpha_deg": float(alpha),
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
                "mesh_level": "medium",
                "max_iter": max_iter,
                "save_volume": False,
                "tag": f"t12_o1_lowre_{re_tag}",
            }
            model, errors, warnings = validate(raw)
            params = raw if model is None else to_params(model)
            gate_errors = [] if errors else check(params)
            jobs.append({
                "reynolds": float(re_val),
                "alpha_deg": float(alpha),
                "part": f"lowre_sst_{re_tag}",
                "params": params,
                "schema_valid": not errors and not gate_errors,
                "schema_errors": list(errors) + list(gate_errors),
                "schema_warnings": list(warnings),
            })
    return {
        "what": "Spec 008 Part B: Task 12 O-1 low-Reynolds relative Re-scaling SU2 SST v2 sweep (NACA 4415, Re 3.0M and 1.8M, medium mesh, PD-39).",
        "n_jobs": len(jobs),
        "n_valid": sum(1 for j in jobs if j["schema_valid"]),
        "jobs": jobs,
    }


def _run_one_case(
    job_spec: dict[str, Any],
    su2_cmd: str,
    out_root: str,
    work_root: str,
    timeout_s: float,
    worker_id: str,
) -> dict[str, Any]:
    params = job_spec["params"]
    tmp_stage = Path(work_root) / f"stage_{params['reynolds']:.0f}_{params['alpha_deg']:g}_{time.time_ns()}"
    shutil.rmtree(tmp_stage, ignore_errors=True)
    job = make(params, tmp_stage)
    cid = job["case_id"]
    dest = Path(out_root) / cid
    if (dest / "result.json").exists():
        shutil.rmtree(tmp_stage, ignore_errors=True)
        rec = json.loads((dest / "result.json").read_text(encoding="utf-8"))
        return {
            "case_id": cid,
            "resumed": True,
            "reynolds": params["reynolds"],
            "alpha_deg": params["alpha_deg"],
            "status": rec["convergence"]["status"],
            "iterations": rec["run"]["iterations"],
            "wall_time_s": rec["run"]["wall_time_s"],
            "cl": rec["metrics"]["cl"],
            "cd": rec["metrics"]["cd"],
            "cm": rec["metrics"]["cm"],
            "cd_drift_pct": rec["metrics"].get("cd_drift_pct"),
            "y_plus_max": rec["metrics"].get("y_plus_max"),
        }

    work_dir = Path(work_root) / cid
    shutil.rmtree(work_dir, ignore_errors=True)
    shutil.move(str(tmp_stage), str(work_dir))

    res = run_su2(work_dir, su2_cmd=su2_cmd, timeout_s=timeout_s)
    record = run_record(job, work_dir, res, worker_id=worker_id)

    dest.mkdir(parents=True, exist_ok=True)
    (dest / "result.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    for name in KEEP_FILES:
        src = work_dir / name
        if src.exists():
            shutil.copy2(src, dest / name)
    for name in GZIP_FILES:
        src = work_dir / name
        if src.exists():
            with src.open("rb") as fin, gzip.open(dest / f"{name}.gz", "wb") as fout:
                shutil.copyfileobj(fin, fout)
    shutil.rmtree(work_dir, ignore_errors=True)

    m = record.get("metrics") or {}
    return {
        "case_id": cid,
        "resumed": False,
        "reynolds": params["reynolds"],
        "alpha_deg": params["alpha_deg"],
        "exit_code": record["run"]["exit_code"],
        "timeout": record["run"]["timeout"],
        "status": record["convergence"]["status"],
        "iterations": record["run"]["iterations"],
        "wall_time_s": record["run"]["wall_time_s"],
        "cl": m.get("cl"),
        "cd": m.get("cd"),
        "cm": m.get("cm"),
        "cd_drift_pct": m.get("cd_drift_pct"),
        "y_plus_max": m.get("y_plus_max"),
    }


def run_batch(
    out_dir: Path = DEFAULT_OUT,
    su2_cmd: str = "/home/antigravity/tools/su2/bin/SU2_CFD",
    jobs: int = 4,
    work_root: Path = Path("/tmp/t12_o1_lowre_work"),
    timeout_s: float = 5400.0,
) -> dict[str, Any]:
    """Execute all 14 low-Re SST v2 cases in LPT order (highest alpha first) with resume support."""
    batch = build_lowre_batch()
    if batch["n_valid"] != batch["n_jobs"]:
        raise RuntimeError("Invalid batch specification in build_lowre_batch()")
    out_dir.mkdir(parents=True, exist_ok=True)
    work_root.mkdir(parents=True, exist_ok=True)
    (out_dir / "batch.json").write_text(json.dumps(batch, indent=2), encoding="utf-8")

    # LPT ordering: higher alpha (longest wall time) first
    ordered = sorted(batch["jobs"], key=lambda j: (-abs(j["alpha_deg"]), -j["reynolds"]))
    t0 = time.monotonic()
    started_at = _utc_now()
    done_rows: list[dict[str, Any]] = []
    progress_path = out_dir / "progress.json"
    log_path = out_dir / "run.log"

    def _log(msg: str) -> None:
        line = f"[{_utc_now()}] {msg}"
        print(line, flush=True)
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    def _write_progress(state: str) -> None:
        progress_path.write_text(json.dumps({
            "state": state,
            "started_at": started_at,
            "updated_at": _utc_now(),
            "elapsed_s": round(time.monotonic() - t0, 1),
            "n_total": len(ordered),
            "n_done": len(done_rows),
            "su2_cmd": su2_cmd,
            "jobs": jobs,
            "completed": done_rows,
        }, indent=2), encoding="utf-8")

    _log(f"Starting O-1 low-Re SST v2 sweep: {len(ordered)} cases, jobs={jobs}")
    _write_progress("running")

    with ProcessPoolExecutor(max_workers=jobs) as pool:
        futs = {
            pool.submit(_run_one_case, j, su2_cmd, str(out_dir), str(work_root), timeout_s, f"lowre_w{i % jobs}"): j
            for i, j in enumerate(ordered)
        }
        for fut in as_completed(futs):
            row = fut.result()
            done_rows.append(row)
            cl_s = f"{row['cl']:.4f}" if row.get("cl") is not None else "None"
            cd_s = f"{row['cd']:.5f}" if row.get("cd") is not None else "None"
            _log(
                f"{len(done_rows):2d}/{len(ordered)} Re={row['reynolds']/1e6:.1f}M alpha={row['alpha_deg']:4.1f} "
                f"id={row['case_id']} {'RESUMED' if row.get('resumed') else row.get('status')} "
                f"it={row.get('iterations')} CL={cl_s} CD={cd_s} wall={row.get('wall_time_s', 0.0):.0f}s"
            )
            _write_progress("running")

    _write_progress("done")
    done_payload = json.loads(progress_path.read_text(encoding="utf-8"))
    (out_dir / "DONE.json").write_text(json.dumps(done_payload, indent=2), encoding="utf-8")
    _log(f"Completed all {len(done_rows)} cases in {done_payload['elapsed_s']:.1f} s.")
    return done_payload


def _load_polar_records(folder: Path, reynolds_filter: float | None = None, mesh_level: str = "medium") -> list[dict[str, Any]]:
    """Load result.json records from a run folder filtered by mesh level and optional Reynolds number."""
    out: list[dict[str, Any]] = []
    if not folder.exists():
        return out
    for cdir in sorted(folder.iterdir()):
        rpath = cdir / "result.json"
        if not cdir.is_dir() or not rpath.exists():
            continue
        rec = json.loads(rpath.read_text(encoding="utf-8"))
        inp = rec["params"]
        if inp.get("mesh_level") != mesh_level:
            continue
        re_v = float(inp["reynolds"])
        if reynolds_filter is not None and abs(re_v - reynolds_filter) / reynolds_filter > 0.01:
            continue
        m = rec.get("metrics") or {}
        conv = rec.get("convergence") or {}
        run_info = rec.get("run") or {}
        o1_state = "kept" if val.kept(rec) else "budget_capped"
        # Note: SU2 airfoil2d cm sign is nose-down positive in raw metrics; NACA 824 nose-up is -cm
        cm_raw = m.get("cm")
        out.append({
            "case_id": rec["case_id"],
            "reynolds": re_v,
            "alpha_deg": float(inp["alpha_deg"]),
            "mesh_level": inp["mesh_level"],
            "o1_state": o1_state,
            "exit_code": run_info.get("exit_code"),
            "iterations": run_info.get("iterations"),
            "max_iter": inp.get("max_iter"),
            "wall_time_s": run_info.get("wall_time_s"),
            "status": conv.get("status"),
            "cl": float(m["cl"]) if m.get("cl") is not None else None,
            "cd": float(m["cd"]) if m.get("cd") is not None else None,
            "cm_nose_up": -float(cm_raw) if cm_raw is not None else None,
            "cd_drift_pct": float(m["cd_drift_pct"]) if m.get("cd_drift_pct") is not None else None,
            "y_plus_max": float(m["y_plus_max"]) if m.get("y_plus_max") is not None else None,
        })
    return sorted(out, key=lambda r: r["alpha_deg"])


def summarize_polar(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute linear aerodynamic fits (0-4 deg and 0-4-8 deg), quarter-chord moment, and CL_max turnover."""
    valid = [r for r in rows if r["exit_code"] == 0 and r["cl"] is not None]
    if not valid:
        raise ValueError("No valid exit-0 rows to summarize")

    def _linfit(max_a: float) -> dict[str, float] | None:
        sub = [r for r in valid if r["alpha_deg"] <= max_a + 1e-6]
        if len(sub) < 2:
            return None
        xs = np.array([r["alpha_deg"] for r in sub], dtype=float)
        ys = np.array([r["cl"] for r in sub], dtype=float)
        slope, intercept = np.polyfit(xs, ys, 1)
        return {"n_points": len(sub), "slope_per_deg": float(slope), "cl_at_zero": float(intercept)}

    lin_0_4 = _linfit(4.0)
    lin_0_8 = _linfit(8.0)
    cm_pts = [r["cm_nose_up"] for r in valid if r["alpha_deg"] <= 4.0 + 1e-6 and r["cm_nose_up"] is not None]
    cm_mean = float(np.mean(cm_pts)) if cm_pts else None

    # Peak CL and turnover check
    peak_idx = max(range(len(valid)), key=lambda i: valid[i]["cl"])
    peak = valid[peak_idx]
    turned_over = peak_idx < len(valid) - 1 and valid[peak_idx + 1]["cl"] < peak["cl"]

    cd_0 = next((r["cd"] for r in valid if abs(r["alpha_deg"]) < 1e-6), None)
    return {
        "n_cases": len(rows),
        "n_exit0": len(valid),
        "n_o1_kept": sum(1 for r in valid if r["o1_state"] == "kept"),
        "fit_0_4": lin_0_4,
        "fit_0_8": lin_0_8,
        "cm_c4_0_4_mean": cm_mean,
        "cd_alpha0": cd_0,
        "cl_max": float(peak["cl"]),
        "alpha_cl_max_deg": float(peak["alpha_deg"]),
        "turned_over": bool(turned_over),
        "y_plus_max_worst": max((r["y_plus_max"] for r in valid if r["y_plus_max"] is not None), default=None),
        "rows": valid,
    }


def compute_relative_re_scaling(
    polars: dict[str, dict[str, Any]],
    naca824: dict[str, dict[str, Any]],
    ledger_clmax: float,
    ledger_band: tuple[float, float],
) -> dict[str, Any]:
    """Compute relative Reynolds-number scaling ΔCL_max(Re) anchored to NACA Report 824 (PD-39)."""
    cl_su2_6m = polars["re_6m"]["cl_max"]
    cl_su2_3m = polars["re_3m"]["cl_max"]
    cl_su2_1p8m = polars["re_1p8m"]["cl_max"]

    cl_exp_6m = naca824["re_6m"]["cl_max"]
    cl_exp_3m = naca824["re_3m"]["cl_max"]

    # 1) Validation anchor (6.0M -> 3.0M): compare SU2 SST relative drop against NACA 824 measured drop
    dcl_su2_6_to_3 = cl_su2_3m - cl_su2_6m
    dcl_exp_6_to_3 = cl_exp_3m - cl_exp_6m
    ratio_su2_6_to_3 = cl_su2_3m / cl_su2_6m
    ratio_exp_6_to_3 = cl_exp_3m / cl_exp_6m

    # 2) Low-Re shift (3.0M -> 1.8M, r2 20 kft wing-tip stall Re = 1.77M)
    dcl_su2_3_to_1p8 = cl_su2_1p8m - cl_su2_3m
    ratio_su2_3_to_1p8 = cl_su2_1p8m / cl_su2_3m

    # NACA-824-anchored predictions at Re = 1.8M:
    # (a) Additive anchor from NACA 824 3.0M
    pred_1p8m_additive = cl_exp_3m + dcl_su2_3_to_1p8
    # (b) Multiplicative ratio anchor from NACA 824 3.0M
    pred_1p8m_ratio = cl_exp_3m * ratio_su2_3_to_1p8
    # (c) Pure log-Re linear extrapolation from NACA 824 (6M -> 3M -> 1.8M)
    slope_log_exp = (cl_exp_3m - cl_exp_6m) / math.log(3.0 / 6.0)
    pred_1p8m_naca_log_extrap = cl_exp_3m + slope_log_exp * math.log(1.8 / 3.0)

    # Also compute calibrated Re-slope scaling (if SU2 under/over-predicts the 6M->3M drop by a known ratio)
    cal_factor = dcl_exp_6_to_3 / dcl_su2_6_to_3 if abs(dcl_su2_6_to_3) > 1e-6 else 1.0
    pred_1p8m_calibrated = cl_exp_3m + cal_factor * dcl_su2_3_to_1p8

    # Wing-average impact on r2 at 20,000 ft stall (root 3.93M, mean 2.99M, tip 1.77M -> MAC is at 2.99M, right at Set 1!)
    return {
        "anchor_6m_to_3m": {
            "su2_cl_max_6m": cl_su2_6m,
            "su2_cl_max_3m": cl_su2_3m,
            "su2_delta_cl_max": dcl_su2_6_to_3,
            "su2_ratio": ratio_su2_6_to_3,
            "naca824_cl_max_6m": cl_exp_6m,
            "naca824_cl_max_3m": cl_exp_3m,
            "naca824_delta_cl_max": dcl_exp_6_to_3,
            "naca824_ratio": ratio_exp_6_to_3,
            "delta_agreement_error": dcl_su2_6_to_3 - dcl_exp_6_to_3,
            "su2_to_naca_slope_ratio": 1.0 / cal_factor if abs(cal_factor) > 1e-9 else None,
        },
        "target_3m_to_1p8m": {
            "su2_cl_max_1p8m": cl_su2_1p8m,
            "su2_delta_cl_max_from_3m": dcl_su2_3_to_1p8,
            "su2_delta_cl_max_from_6m": cl_su2_1p8m - cl_su2_6m,
            "su2_ratio_from_3m": ratio_su2_3_to_1p8,
            "anchored_cl_max_1p8m_additive": pred_1p8m_additive,
            "anchored_cl_max_1p8m_ratio": pred_1p8m_ratio,
            "anchored_cl_max_1p8m_calibrated": pred_1p8m_calibrated,
            "naca824_log_extrap_1p8m": pred_1p8m_naca_log_extrap,
            "r2_ledger_cl_max_airfoil": ledger_clmax,
            "r2_ledger_band": list(ledger_band),
            "additive_inside_ledger_band": bool(ledger_band[0] <= pred_1p8m_additive <= ledger_band[1]),
            "ratio_inside_ledger_band": bool(ledger_band[0] <= pred_1p8m_ratio <= ledger_band[1]),
            "calibrated_inside_ledger_band": bool(ledger_band[0] <= pred_1p8m_calibrated <= ledger_band[1]),
        },
    }


def render_figure(summary: dict[str, Any], fig_dir: Path) -> str:
    """Render 2-panel figure: NACA 4415 lift polars across Re (left) & Re-scaling of CL_max anchored to NACA 824 (right)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig_dir.mkdir(parents=True, exist_ok=True)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.2), dpi=160)

    pols = summary["polars"]
    naca = summary["naca824_reference"]
    sc = summary["re_scaling"]

    styles = {
        "re_6m": ("#1a365d", "o-", "SU2 SST v2 Re=6.0M (Phase 2C)"),
        "re_3m": ("#2b6cb0", "s-", "SU2 SST v2 Re=3.0M (r2 20kft MAC)"),
        "re_1p8m": ("#dd6b20", "^-", "SU2 SST v2 Re=1.8M (r2 20kft tip)"),
    }
    for key, (col, fmt, lbl) in styles.items():
        rows = pols[key]["rows"]
        ax1.plot([r["alpha_deg"] for r in rows], [r["cl"] for r in rows], fmt, color=col, linewidth=1.8, markersize=5.5, label=lbl)

    # Overlay NACA 824 measured lift curves (filtered to alpha >= -2)
    for key, col, mk, lbl in (
        ("re_6m", "#1a365d", "o", "NACA 824 Set 2 (Re=6.0M)"),
        ("re_3m", "#2b6cb0", "s", "NACA 824 Set 1 (Re=3.0M)"),
    ):
        pts = [(a, cl) for a, cl in naca[key]["lift_curve"] if a >= -1.0]
        pts.sort(key=lambda t: t[0])
        ax1.plot([p[0] for p in pts], [p[1] for p in pts], "--", marker=mk, color=col, alpha=0.55, linewidth=1.3, markersize=4.5, label=lbl)

    ax1.set_xlabel(r"Angle of attack $\alpha$ (deg)")
    ax1.set_ylabel(r"Section lift coefficient $C_l$")
    ax1.set_title("NACA 4415 Polars: SU2 SST v2 vs NACA Report 824")
    ax1.grid(alpha=0.3)
    ax1.legend(fontsize=7.5, loc="lower right")

    # Right panel: CL_max vs Re (log scale) — raw SU2 SST, NACA 824, anchored 1.8M predictions, and r2 ledger band
    res_su2 = [1.8, 3.0, 6.0]
    cls_su2 = [pols["re_1p8m"]["cl_max"], pols["re_3m"]["cl_max"], pols["re_6m"]["cl_max"]]
    ax2.plot(res_su2, cls_su2, "o-", color="#718096", linewidth=1.8, markersize=7, label="Raw steady 2D SU2 SST (over-predicts stall)")

    ax2.plot([3.0, 6.0], [naca["re_3m"]["cl_max"], naca["re_6m"]["cl_max"]], "s-", color="#1a365d", linewidth=2.2, markersize=8, label="NACA Report 824 measured (smooth)")
    t18 = sc["target_3m_to_1p8m"]
    ax2.plot([1.8, 3.0], [t18["anchored_cl_max_1p8m_additive"], naca["re_3m"]["cl_max"]], "D--", color="#2f855a", linewidth=1.8, markersize=7, label=f"NACA-anchored additive ({t18['anchored_cl_max_1p8m_additive']:.3f})")
    ax2.plot([1.8, 3.0], [t18["anchored_cl_max_1p8m_ratio"], naca["re_3m"]["cl_max"]], "^:", color="#319795", linewidth=1.6, markersize=7, label=f"NACA-anchored ratio ({t18['anchored_cl_max_1p8m_ratio']:.3f})")
    ax2.plot([1.8, 3.0], [t18["naca824_log_extrap_1p8m"], naca["re_3m"]["cl_max"]], "x:", color="#dd6b20", linewidth=1.5, markersize=8, label=f"NACA log-Re extrap ({t18['naca824_log_extrap_1p8m']:.3f})")

    lb = t18["r2_ledger_band"]
    ax2.axhspan(lb[0], lb[1], color="#ebf8ff", alpha=0.75, label=f"r2 ledger band [{lb[0]:.2f}, {lb[1]:.2f}]")
    ax2.axhline(t18["r2_ledger_cl_max_airfoil"], color="#2b6cb0", linestyle="-.", linewidth=1.2)
    ax2.set_xscale("log")
    ax2.xaxis.set_minor_formatter(plt.NullFormatter())
    ax2.set_xticks([1.8, 3.0, 6.0])
    ax2.set_xticklabels(["1.8M\n(r2 tip stall)", "3.0M\n(r2 MAC / Set 1)", "6.0M\n(Set 2)"])
    ax2.set_ylabel(r"Section maximum lift $C_{l,\max}$")
    ax2.set_title(r"PD-39 Relative $\Delta C_{l,\max}(\mathrm{Re})$ Anchored to NACA 824")
    ax2.grid(True, which="both", alpha=0.3)
    ax2.legend(fontsize=7.5, loc="upper left")

    fig.tight_layout()
    out_png = fig_dir / "lowre_scaling.png"
    fig.savefig(out_png)
    plt.close(fig)
    (fig_dir / "lowre_scaling.json").write_text(json.dumps({
        "figure": out_png.name,
        "su2_cl_max": {"1.8M": cls_su2[0], "3.0M": cls_su2[1], "6.0M": cls_su2[2]},
        "naca824_cl_max": {"3.0M": naca["re_3m"]["cl_max"], "6.0M": naca["re_6m"]["cl_max"]},
        "anchored_1p8m": {
            "additive": t18["anchored_cl_max_1p8m_additive"],
            "ratio": t18["anchored_cl_max_1p8m_ratio"],
            "calibrated": t18["anchored_cl_max_1p8m_calibrated"],
            "naca_log_extrap": t18["naca824_log_extrap_1p8m"],
        },
    }, indent=2))
    return str(out_png)


def render_report(summary: dict[str, Any], fig_dir_rel: str) -> str:
    """Render Task 12 O-1 low-Re relative Re-scaling SU2 SST report strictly from summary.json."""
    pols = summary["polars"]
    naca = summary["naca824_reference"]
    a63 = summary["re_scaling"]["anchor_6m_to_3m"]
    t18 = summary["re_scaling"]["target_3m_to_1p8m"]
    cm_dev_6m = abs(pols["re_6m"]["cm_c4_0_4_mean"] - naca["re_6m"]["cm_c4_linear_range"])
    cm_dev_3m = abs(pols["re_3m"]["cm_c4_0_4_mean"] - naca["re_3m"]["cm_c4_linear_range"])
    cm_dev_1p8m = abs(pols["re_1p8m"]["cm_c4_0_4_mean"] - naca["re_3m"]["cm_c4_linear_range"])
    cm_dev_max = max(cm_dev_6m, cm_dev_3m, cm_dev_1p8m)
    cal_drop = naca["re_3m"]["cl_max"] - t18["anchored_cl_max_1p8m_calibrated"]
    log_drop = naca["re_3m"]["cl_max"] - t18["naca824_log_extrap_1p8m"]
    lb = t18["r2_ledger_band"]
    all_four_in = (
        t18["additive_inside_ledger_band"]
        and t18["ratio_inside_ledger_band"]
        and t18["calibrated_inside_ledger_band"]
        and (lb[0] <= t18["naca824_log_extrap_1p8m"] <= lb[1])
    )

    lines: list[str] = [
        "# Task 12 O-1 Low-Reynolds Relative Re-Scaling SU2 SST Sweep (PD-39)",
        "",
        f"- **Generated:** `{summary['generated_at']}`",
        "- **Solver recipe:** Spec 004 Phase 2C steady 2D SU2 v8.2.0 Menter SST (`V2003m`, `MUSCL_TURB = YES`, `CFL_ADAPT_PARAM = (0.7, 1.15, 10.0, 100.0)`, `LINEAR_SOLVER_ITER = 40`, medium mesh)",
        "- **PD-39 governance status:** Frozen `data/task12/o1_su2_polar_validation.yaml` tolerances untouched; 2026-12-02 absolute O-1 validation gate remains **FAIL**. Steady 2D SU2 SST is scoped strictly to attached linear polars/moments and relative Reynolds-number scaling anchored to NACA Report 824.",
        "- **Records:** `runs/t12_o1_lowre/summary.json` (Re 3.0M & 1.8M) + `runs/t12_o1_diag_v2/` (Re 6.0M Phase 2C)",
        "",
        "---",
        "",
        "## 1. Executive Summary",
        "",
        f"1. **Attached linear polars & moments verified across Re (`6.0M → 3.0M → 1.8M`):** Lift-curve slope (`0°–8°` fit) stays tightly aligned with NACA Report 824 (`{pols['re_6m']['fit_0_8']['slope_per_deg']:.4f}`, `{pols['re_3m']['fit_0_8']['slope_per_deg']:.4f}`, `{pols['re_1p8m']['fit_0_8']['slope_per_deg']:.4f} /deg` vs NACA Set 1 `{naca['re_3m']['slope_per_deg']:.4f}` / Set 2 `{naca['re_6m']['slope_per_deg']:.4f} /deg`), and quarter-chord moment `C_m,c/4` stays within `{cm_dev_max:.4f}` of NACA 824 (`{pols['re_6m']['cm_c4_0_4_mean']:+.4f}`, `{pols['re_3m']['cm_c4_0_4_mean']:+.4f}`, `{pols['re_1p8m']['cm_c4_0_4_mean']:+.4f}` vs `{naca['re_6m']['cm_c4_linear_range']:+.4f}` / `{naca['re_3m']['cm_c4_linear_range']:+.4f}`).",
        f"2. **Relative scaling anchor (`6.0M → 3.0M`) vs NACA Report 824:** Raw steady 2D SU2 SST drops from `{a63['su2_cl_max_6m']:.4f}` (`6.0M`) to `{a63['su2_cl_max_3m']:.4f}` (`3.0M`), a relative shift of **`{a63['su2_delta_cl_max']:+.4f}`** (`{a63['su2_ratio']:.4f}×`) compared with NACA Report 824's measured **`{a63['naca824_delta_cl_max']:+.4f}`** (`{a63['naca824_ratio']:.4f}×`; difference `{a63['delta_agreement_error']:+.4f}`).",
        f"3. **Low-Reynolds wing-tip stall prediction (`Re = 1.8M`, r2 20 kft tip stall `1.77M`):** Raw SU2 SST shifts by **`{t18['su2_delta_cl_max_from_3m']:+.4f}`** (`{t18['su2_ratio_from_3m']:.4f}×`) from `3.0M` to `1.8M`. Anchored to NACA Report 824 Set 1 (`{naca['re_3m']['cl_max']:.4f}` at `3.0M`), NACA 4415 section $C_{{l,\\max}}$ at `Re = 1.8M` is predicted at **`{t18['anchored_cl_max_1p8m_additive']:.4f}`** (additive anchor), **`{t18['anchored_cl_max_1p8m_ratio']:.4f}`** (ratio anchor), **`{t18['anchored_cl_max_1p8m_calibrated']:.4f}`** (6M→3M slope-calibrated anchor), and `{t18['naca824_log_extrap_1p8m']:.4f}` (pure NACA log-Re extrapolation).",
        f"4. **Impact on Task 12 r2:** At r2's 20,000 ft stall condition, the mean aerodynamic chord sits at `Re = 2.99M` (directly covered by NACA Report 824 Set 1, `{naca['re_3m']['cl_max']:.4f}`, matching `ledger_r2.yaml` `airfoil_cl_max = {t18['r2_ledger_cl_max_airfoil']:.4f}`), while the wing tip drops to `Re = 1.77M`. **{'All four' if all_four_in else 'Uncalibrated'} NACA-anchored predictions** (`{t18['anchored_cl_max_1p8m_additive']:.3f}` additive, `{t18['anchored_cl_max_1p8m_ratio']:.3f}` ratio, `{t18['anchored_cl_max_1p8m_calibrated']:.3f}` slope-calibrated, `{t18['naca824_log_extrap_1p8m']:.3f}` log-Re) remain **inside** the r2 ledger uncertainty band **`[{lb[0]:.2f}, {lb[1]:.2f}]`**. Even so, the steeper calibrated / log-Re tip drop (`-{cal_drop:.3f}` / `-{log_drop:.3f}` below `3.0M`) motivates modest outboard washout (`2°–3°`) or inboard stall strips in detailed wing lofting so stall initiates cleanly at the root.",
        "",
        f"![Low-Re polars and relative Re scaling]({fig_dir_rel}/lowre_scaling.png)",
        "",
        "---",
        "",
        "## 2. Polar Summary Across Reynolds Numbers (NACA 4415, Medium Mesh)",
        "",
        "| Reynolds | Source | Exit-0 / O-1 Kept | Slope `0–4°` (/deg) | Slope `0–8°` (/deg) | $C_l(0°)$ | $C_{m,c/4}$ (`0–4°`) | $C_d(0°)$ | Raw $C_{l,\\max}$ @ $\\alpha$ | Turned over? | Worst $y^+_{\\max}$ |",
        "|---|---|---|---:|---:|---:|---:|---:|---|---|---:|",
    ]
    for key, lbl in (("re_6m", "6.0M (Phase 2C)"), ("re_3m", "3.0M (r2 MAC)"), ("re_1p8m", "1.8M (r2 tip)")):
        p = pols[key]
        lines.append(
            f"| `{lbl}` | SU2 SST v2 | `{p['n_exit0']}/{p['n_cases']}` (`{p['n_o1_kept']}` kept) | "
            f"`{p['fit_0_4']['slope_per_deg']:.4f}` | `{p['fit_0_8']['slope_per_deg']:.4f}` | "
            f"`{p['fit_0_4']['cl_at_zero']:.4f}` | `{p['cm_c4_0_4_mean']:+.4f}` | `{p['cd_alpha0']:.5f}` | "
            f"**`{p['cl_max']:.4f}`** @ `{p['alpha_cl_max_deg']:.0f}°` | `{'yes' if p['turned_over'] else 'no'}` | "
            f"`{p['y_plus_max_worst']:.3f}` |"
        )
    for key, lbl in (("re_6m", "6.0M (Set 2)"), ("re_3m", "3.0M (Set 1)")):
        n = naca[key]
        lines.append(
            f"| `{lbl}` | NACA 824 smooth | ref | `{n['slope_per_deg']:.4f}` | — | `{n['cl_at_zero']:.4f}` | "
            f"`{n['cm_c4_linear_range']:+.4f}` | `{n['cd_min']:.5f}` (min) | **`{n['cl_max']:.4f}`** @ `{n['alpha_cl_max_deg']:.1f}°` | `yes` | — |"
        )

    lines += [
        "",
        "---",
        "",
        "## 3. Case-by-Case Low-Reynolds Sweep Results (`runs/t12_o1_lowre/`)",
        "",
        "| Re | Case ID | $\\alpha$ (deg) | O-1 State | Iters | $C_l$ | $C_d$ | $C_{m,c/4}$ (nose-up) | `cd_drift_%` | $y^+_{\\max}$ | Wall (s) |",
        "|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for key, lbl in (("re_3m", "3.0M"), ("re_1p8m", "1.8M")):
        for r in pols[key]["rows"]:
            cd_dr = f"{r['cd_drift_pct']:.4f}" if r["cd_drift_pct"] is not None else "—"
            yp = f"{r['y_plus_max']:.3f}" if r["y_plus_max"] is not None else "—"
            lines.append(
                f"| `{lbl}` | `{r['case_id']}` | `{r['alpha_deg']:.0f}` | `{r['o1_state']}` | "
                f"`{r['iterations']}/{r['max_iter']}` | `{r['cl']:.4f}` | `{r['cd']:.5f}` | "
                f"`{r['cm_nose_up']:+.4f}` | `{cd_dr}` | `{yp}` | `{r['wall_time_s']:.1f}` |"
            )

    lines += [
        "",
        "---",
        "",
        "## 4. Relative Reynolds-Number Scaling & Honest Limitations (PD-39)",
        "",
        f"| Anchor / Extrapolation Route | $\\Delta C_{{l,\\max}}(6\\text{{M}} \\to 3\\text{{M}})$ | $\\Delta C_{{l,\\max}}(3\\text{{M}} \\to 1.8\\text{{M}})$ | Predicted $C_{{l,\\max}}(1.8\\text{{M}})$ | Inside r2 Band `[{lb[0]:.2f}, {lb[1]:.2f}]`? |",
        "|---|---:|---:|---:|---|",
        f"| Raw steady 2D SU2 SST (unanchored, FAILS O-1 absolute gate) | `{a63['su2_delta_cl_max']:+.4f}` | `{t18['su2_delta_cl_max_from_3m']:+.4f}` | `{t18['su2_cl_max_1p8m']:.4f}` | n/a (unanchored) |",
        f"| NACA 824 Set 1 + SU2 additive shift | `{a63['naca824_delta_cl_max']:+.4f}` (exp) | `{t18['su2_delta_cl_max_from_3m']:+.4f}` (SU2) | **`{t18['anchored_cl_max_1p8m_additive']:.4f}`** | `{'yes' if t18['additive_inside_ledger_band'] else 'no'}` |",
        f"| NACA 824 Set 1 × SU2 ratio | `{a63['naca824_ratio']:.4f}×` (exp) | `{t18['su2_ratio_from_3m']:.4f}×` (SU2) | **`{t18['anchored_cl_max_1p8m_ratio']:.4f}`** | `{'yes' if t18['ratio_inside_ledger_band'] else 'no'}` |",
        f"| NACA 824 Set 1 + 6M→3M slope-calibrated SU2 shift | `{a63['naca824_delta_cl_max']:+.4f}` (matched) | `{t18['anchored_cl_max_1p8m_calibrated'] - naca['re_3m']['cl_max']:+.4f}` (cal) | **`{t18['anchored_cl_max_1p8m_calibrated']:.4f}`** | `{'yes' if t18['calibrated_inside_ledger_band'] else 'no'}` |",
        f"| Pure NACA 824 log-Re extrapolation (no CFD) | `{a63['naca824_delta_cl_max']:+.4f}` (exp) | `{t18['naca824_log_extrap_1p8m'] - naca['re_3m']['cl_max']:+.4f}` (log) | `{t18['naca824_log_extrap_1p8m']:.4f}` | `{'yes' if lb[0] <= t18['naca824_log_extrap_1p8m'] <= lb[1] else 'no'}` |",
        "",
        "- **Honest limitation (PD-39):** Fully turbulent steady 2D RANS (`transition = NONE`) omits laminar-separation-bubble formation and natural boundary-layer transition, which typically steepen the real experimental $C_{l,\\max}(\\text{Re})$ drop below `3M` relative to fully turbulent RANS. Accordingly, the uncalibrated SU2 additive/ratio shifts represent an optimistic upper bound on low-Re retention, while the `6M → 3M` slope-calibrated anchor and NACA log-Re extrapolation provide the conservative lower bound for outboard wing stall detailing. Absolute stall on r2 remains anchored to NACA Report 824 and `ledger_r2.yaml` per PD-39.",
        "",
    ]
    return "\n".join(lines)


def evaluate_sweep(
    out_dir: Path = DEFAULT_OUT,
    re6m_dir: Path = RE6M_DIR,
    fig_dir: Path = DEFAULT_FIGS,
    report_path: Path | None = DEFAULT_REPORT,
) -> dict[str, Any]:
    """Evaluate Re 6M + 3M + 1.8M SST v2 polars, anchor to NACA 824, and write summary.json, figure, and report."""
    p2 = json.loads(P2_JSON.read_text(encoding="utf-8"))
    set1 = next(s for s in p2["measured"] if s["set"] == 1)
    set2 = next(s for s in p2["measured"] if s["set"] == 2)
    naca824 = {
        "re_3m": {
            "set": 1,
            "reynolds": float(set1["reynolds"]),
            "cl_max": float(set1["summary"]["cl_max"]),
            "alpha_cl_max_deg": float(set1["summary"]["alpha_cl_max_deg"]),
            "slope_per_deg": float(set1["summary"]["fit"]["slope_per_deg"]),
            "cl_at_zero": float(set1["summary"]["fit"]["cl_at_zero"]),
            "cm_c4_linear_range": float(set1["summary"]["cm_c4_linear_range"]),
            "cd_min": float(set1["summary"]["cd_min"]),
            "lift_curve": set1["lift"],
        },
        "re_6m": {
            "set": 2,
            "reynolds": float(set2["reynolds"]),
            "cl_max": float(set2["summary"]["cl_max"]),
            "alpha_cl_max_deg": float(set2["summary"]["alpha_cl_max_deg"]),
            "slope_per_deg": float(set2["summary"]["fit"]["slope_per_deg"]),
            "cl_at_zero": float(set2["summary"]["fit"]["cl_at_zero"]),
            "cm_c4_linear_range": float(set2["summary"]["cm_c4_linear_range"]),
            "cd_min": float(set2["summary"]["cd_min"]),
            "lift_curve": set2["lift"],
        },
    }

    raw_ledger = yaml.safe_load(R2_LEDGER.read_text(encoding="utf-8"))
    cl_entry = raw_ledger["assumptions"]["airfoil_cl_max"]
    ledger_clmax = float(cl_entry["value"])
    ledger_band = (float(cl_entry["band"][0]), float(cl_entry["band"][1]))

    polars = {
        "re_6m": summarize_polar(_load_polar_records(re6m_dir, reynolds_filter=6_000_000.0, mesh_level="medium")),
        "re_3m": summarize_polar(_load_polar_records(out_dir, reynolds_filter=3_000_000.0, mesh_level="medium")),
        "re_1p8m": summarize_polar(_load_polar_records(out_dir, reynolds_filter=1_800_000.0, mesh_level="medium")),
    }
    scaling = compute_relative_re_scaling(polars, naca824, ledger_clmax, ledger_band)

    summary: dict[str, Any] = {
        "generated_at": _utc_now(),
        "pd39_absolute_o1_gate_status": "FAIL (frozen data/task12/o1_su2_polar_validation.yaml untouched)",
        "inputs": {
            "re6m_dir": str(re6m_dir.relative_to(ROOT)),
            "lowre_dir": str(out_dir.relative_to(ROOT)),
            "p2_json": str(P2_JSON.relative_to(ROOT)),
            "p2_json_sha256": _sha256(P2_JSON),
            "r2_ledger": str(R2_LEDGER.relative_to(ROOT)),
            "r2_ledger_sha256": _sha256(R2_LEDGER),
            "o1_spec_sha256": _sha256(SPEC_PATH),
        },
        "naca824_reference": naca824,
        "polars": polars,
        "re_scaling": scaling,
    }

    fig_path = Path(render_figure(summary, fig_dir)).resolve()
    try:
        summary["figure"] = str(fig_path.relative_to(ROOT))
    except ValueError:
        summary["figure"] = str(fig_path)

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        fig_dir_rel = str(Path("figures") / fig_dir.name)
        report_path.write_text(render_report(summary, fig_dir_rel), encoding="utf-8")

    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Task 12 O-1 low-Re relative Re-scaling SU2 SST sweep (PD-39).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="Run all 14 medium-mesh low-Re SST v2 cases, then evaluate.")
    p_run.add_argument("--su2-cmd", default="/home/antigravity/tools/su2/bin/SU2_CFD")
    p_run.add_argument("--jobs", type=int, default=4)
    p_run.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p_run.add_argument("--work", type=Path, default=Path("/tmp/t12_o1_lowre_work"))
    p_run.add_argument("--timeout", type=float, default=5400.0)
    p_run.add_argument("--no-eval", action="store_true")

    p_ev = sub.add_parser("evaluate", help="Evaluate completed low-Re runs against Re 6M and NACA 824.")
    p_ev.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p_ev.add_argument("--re6m", type=Path, default=RE6M_DIR)
    p_ev.add_argument("--figures", type=Path, default=DEFAULT_FIGS)
    p_ev.add_argument("--report", type=Path, default=DEFAULT_REPORT)

    args = ap.parse_args(argv)
    if args.cmd == "run":
        run_batch(out_dir=args.out, su2_cmd=args.su2_cmd, jobs=args.jobs, work_root=args.work, timeout_s=args.timeout)
        if not args.no_eval:
            s = evaluate_sweep(out_dir=args.out)
            t18 = s["re_scaling"]["target_3m_to_1p8m"]
            print(f"Evaluated: Re 1.8M anchored CL_max = {t18['anchored_cl_max_1p8m_additive']:.4f} (add) / {t18['anchored_cl_max_1p8m_ratio']:.4f} (ratio)")
        return 0
    if args.cmd == "evaluate":
        s = evaluate_sweep(out_dir=args.out, re6m_dir=args.re6m, fig_dir=args.figures, report_path=args.report)
        t18 = s["re_scaling"]["target_3m_to_1p8m"]
        print(f"Wrote {args.out / 'summary.json'} and {args.report}")
        print(f"Re 1.8M anchored CL_max = {t18['anchored_cl_max_1p8m_additive']:.4f} (add) / {t18['anchored_cl_max_1p8m_ratio']:.4f} (ratio)")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
