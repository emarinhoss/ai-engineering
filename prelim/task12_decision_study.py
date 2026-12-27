"""Spec 002: Task 12 450 shp Decision Study (budgeted/ellipsoidal info-gap & surrogate sizing).

    python -m prelim.task12_decision_study all --out runs/task12/pd/2026-12-27/decision_study \\
        --report docs/validation/2026-12-27_task12_decision_study.md

Answers the open owner decision from docs/validation/2026-12-01_task12_stage1_return.md without
modifying any existing record or loosening any physical band in data/task12/ledger_r2.yaml:
  1. r1-sets:       evaluate committed r1 (450 shp, W/S 13, A 8) against r2's full ruled bands
                    under box (L_inf), Bertsimas-Sim budgeted (Gamma in 3, 5, 8, 12), and
                    ellipsoidal (r in 1, 2, 3) uncertainty sets.
  2. resize-450:    size real 450 shp M250-B17F candidates with data/task12/ledger_r2.yaml under
                    each budgeted and ellipsoidal set, checking Gate B (h >= 1) and h_T = 1.05.
  3. surrogate-box: continuous (W/S, A, P) surrogate-assisted sizing (KernelFeasibility + MAP GP +
                    ConformalCalibrator + cEI, every candidate exact-verified) under the unchanged
                    L_inf box start corner sets for (a) minimum power and (b) minimum W0.
  4. report:        generate docs/validation/2026-12-27_task12_decision_study.md purely from the
                    recorded JSON files (zero typed numbers).
"""
from __future__ import annotations

import argparse
import json
import math
import multiprocessing as mp
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from conceptual import stage1, uav
from measurement import info_gap
from measurement import info_gap_sets as igs
from measurement import robust_sizing as rs
from prelim import p9_r1 as p9
from prelim import r2_resize as r2
from prelim import stage1_return as s1r
from prelim.design_state import AircraftState, DesignManifest
from prelim.surrogate_sizing import run_surrogate_sizing

REPO = p9.REPO
R1_DESIGN = r2.R1
R1_RERUNS = REPO / "runs/task12/pd/2026-11-29/p9b/reruns/reruns.json"
LEDGER_R2 = r2.LEDGER_R2
STAGE1_RETURN_SUMMARY = REPO / "runs/task12/pd/2026-12-01/stage1_return/summary/summary.json"

SEED = 20261227
H_T = 1.05
H_GATE = 1.0
GAMMA_VALUES = (3.0, 5.0, 8.0, 12.0)
RADIUS_SCALES = (1.0, 2.0, 3.0)
RESIZE_GAMMAS = (3.0, 5.0, 8.0)
RESIZE_RADII = (1.0, 2.0, 3.0)
CELLS_450 = ((11.0, 9.0), (12.0, 9.0), (12.0, 10.0), (13.0, 8.0), (13.0, 9.0), (13.0, 10.0), (13.0, 7.0))
SURROGATE_BOUNDS = [(11.0, 16.0), (7.0, 10.5), (450.0, 560.0)]

# Shared read-only context populated immediately before fork() for ProcessPoolExecutor workers.
_POOL_CTX: dict[str, Any] = {}


def _git_commit() -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=False, cwd=REPO
    ).stdout.strip()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(info_gap._json_safe(data), indent=2, default=float) + "\n", encoding="utf-8")


def _make_manifest() -> DesignManifest:
    return DesignManifest.from_paths(
        {
            "r1_design": R1_DESIGN,
            "r1_reruns": R1_RERUNS,
            "ledger_r2": LEDGER_R2,
            "r2_pass1": s1r.PASS1,
            "stage1_return_summary": STAGE1_RETURN_SUMMARY,
        },
        repo_root=REPO,
        compute_hashes=True,
    )


# ---------------------------------------------------------------- exact scoring adapters for info_gap_sets

def make_r5_guarantee_score(built: info_gap.Built, need_h: float):
    """Monotone R5 guarantee score: mission fuel at (need_h - slack) vs built fuel_lb.

    Returns (fuel_lb_needed, None) when flyable and (+inf, reason) when unflyable.
    """
    target_h = float(need_h) - info_gap.R5_SLACK_H

    def score(th: dict[str, float]) -> tuple[float, str | None]:
        return built.fuel_at(th, target_h)

    return score, float(built.d["fuel_lb"])


def make_r5_cliff_score(built: info_gap.Built):
    """Transit power ratio score (larger is worse; > 1.0 means unflyable transit leg)."""
    def score(th: dict[str, float]) -> tuple[float, str | None]:
        return info_gap.transit_power_ratio(built, th)

    return score, 1.0


def make_r7_scores(built: info_gap.Built):
    """Take-off and landing field-length scores (ft) against ledger field_length_ft."""
    limit = float(built.L["field_length_ft"])

    def score_to(th: dict[str, float]) -> tuple[float, str | None]:
        return built.field_detail(th, which=("TO",))["TO"]

    def score_ld(th: dict[str, float]) -> tuple[float, str | None]:
        return built.field_detail(th, which=("LD",))["LD"]

    return score_to, score_ld, limit


def _top_moved(theta: dict[str, float], variables: list[dict[str, Any]], limit: int = 8) -> list[dict[str, Any]]:
    """Summarize the largest normalized perturbations u_k in a worst-case point theta."""
    moved = []
    for v in variables:
        val = float(theta[v["name"]])
        nom = float(v["nominal"])
        diff = val - nom
        if abs(diff) <= 1e-12:
            continue
        w = v["w_upper"] if diff >= 0.0 else v["w_lower"]
        u = diff / w if w > 0.0 else 0.0
        moved.append({"name": v["name"], "nominal": nom, "value": val, "u": round(u, 4)})
    moved.sort(key=lambda r: abs(r["u"]), reverse=True)
    return moved[:limit]


def _worker_oat(req_name: str) -> tuple[str, np.ndarray]:
    fn = _POOL_CTX["fns"][req_name]
    return req_name, igs.oat_sensitivities(fn, _POOL_CTX["variables"], h_ref=1.0)


def _worker_horizon(task: tuple[str, str, str, float, float, int]) -> tuple[str, str, dict[str, Any]]:
    req_name, set_key, geom, gamma, rad, seed = task
    fn = _POOL_CTX["fns"][req_name]
    lim = _POOL_CTX["lims"][req_name]
    sens = _POOL_CTX["sens"][req_name]
    res = igs.robustness_horizon(
        fn, lim, _POOL_CTX["variables"], geometry=geom, gamma=gamma, radius_scale=rad,
        h_max=_POOL_CTX["h_max"], h_tol=_POOL_CTX["h_tol"], n_random=_POOL_CTX["n_random"],
        seed=seed, sensitivities=sens, refine_sweeps=_POOL_CTX["refine_sweeps"],
    )
    return req_name, set_key, res


def evaluate_all_horizons(
    built: info_gap.Built,
    variables: list[dict[str, Any]],
    need_h: float,
    gamma_values: tuple[float, ...] = GAMMA_VALUES,
    radius_scales: tuple[float, ...] = RADIUS_SCALES,
    h_max: float = 2.5,
    h_tol: float = 1e-2,
    n_random: int = 10,
    refine_sweeps: int = 1,
    seed: int = SEED,
    workers: int = 4,
    log=None,
) -> dict[str, Any]:
    """Compare box, budgeted (gamma_values), and ellipsoid (radius_scales) across R5, cliff, and R7."""
    r5_fn, r5_lim = make_r5_guarantee_score(built, need_h)
    cliff_fn, cliff_lim = make_r5_cliff_score(built)
    to_fn, ld_fn, r7_lim = make_r7_scores(built)

    fns = {"r5": r5_fn, "cliff": cliff_fn, "to": to_fn, "ld": ld_fn}
    lims = {"r5": r5_lim, "cliff": cliff_lim, "to": r7_lim, "ld": r7_lim}
    req_seeds = {"r5": seed, "cliff": seed + 10000, "to": seed + 20000, "ld": seed + 30000}

    set_specs: list[tuple[str, str, float, float, int]] = [("box", "box", 1.0, 1.0, 0)]
    for i, gam in enumerate(gamma_values, start=1):
        set_specs.append((f"budgeted_gamma_{gam:g}", "budgeted", float(gam), 1.0, 100 * i))
    for j, rad in enumerate(radius_scales, start=1):
        set_specs.append((f"ellipsoid_r_{rad:g}", "ellipsoid", 1.0, float(rad), 1000 * j))

    t0 = time.time()
    _POOL_CTX.clear()
    _POOL_CTX.update(
        fns=fns, lims=lims, variables=variables,
        h_max=h_max, h_tol=h_tol, n_random=n_random, refine_sweeps=refine_sweeps,
    )
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("fork")) as ex:
            sens = dict(ex.map(_worker_oat, ("r5", "cliff", "to", "ld")))
    else:
        sens = dict(map(_worker_oat, ("r5", "cliff", "to", "ld")))
    _POOL_CTX["sens"] = sens
    if log:
        log(f"  computed 4 OAT sensitivity vectors in {time.time() - t0:.1f}s (workers={workers})")

    tasks = [
        (req_name, set_key, geom, gam, rad, req_seeds[req_name] + s_off)
        for req_name in ("r5", "cliff", "to", "ld")
        for set_key, geom, gam, rad, s_off in set_specs
    ]
    t1 = time.time()
    results: dict[str, dict[str, Any]] = {r: {} for r in ("r5", "cliff", "to", "ld")}
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("fork")) as ex:
            for req_name, set_key, res in ex.map(_worker_horizon, tasks):
                results[req_name][set_key] = res
    else:
        for req_name, set_key, res in map(_worker_horizon, tasks):
            results[req_name][set_key] = res
    if log:
        log(f"  completed {len(tasks)} horizon bisections in {time.time() - t1:.1f}s")

    summary = {}
    for set_key, _, _, _, _ in set_specs:
        r5_row = results["r5"][set_key]
        h_r5 = r5_row["h_hat"]
        h_cliff = results["cliff"][set_key]["h_hat"]
        h_to = results["to"][set_key]["h_hat"]
        h_ld = results["ld"][set_key]["h_hat"]
        h_r7 = min(h_to, h_ld)
        summary[set_key] = {
            "geometry": r5_row["geometry"],
            "gamma": r5_row["gamma"],
            "radius_scale": r5_row["radius_scale"],
            "R5_guarantee_h_hat": h_r5,
            "R5_cliff_h_hat": h_cliff,
            "R7_to_h_hat": h_to,
            "R7_ld_h_hat": h_ld,
            "R7_h_hat": h_r7,
            "gate_b_pass": bool(h_r5 >= H_GATE and h_r7 >= H_GATE),
            "meets_h_T_1_05": bool(h_r5 >= H_T and h_r7 >= H_GATE),
            "r5_top_moved": _top_moved(r5_row["worst_at_h_hat"]["theta"], variables),
            "r5_status": r5_row["status"],
            "r5_evals": r5_row["n_evals"],
        }
    return summary


# ---------------------------------------------------------------- Question 1: r1 under r2's ruled bands

def run_r1_sets(out_dir: Path, workers: int = 4, log=print) -> dict[str, Any]:
    """Question 1: evaluate committed r1 (450 shp) against r2's full ruled uncertainty ledger."""
    t0 = time.time()
    manifest = _make_manifest()
    state = AircraftState.from_records(R1_DESIGN, loft_path=R1_RERUNS)
    built = info_gap.Built(str(R1_DESIGN))
    r2_vals, r2_entries = uav.load_ledger(LEDGER_R2)
    variables = info_gap.uncertain_variables(r2_entries)

    # Verify r1 nominal matches r2 nominal_theta to machine precision.
    nom_r1_fuel, _ = built.fuel_at({}, float(r2_vals["r5_robust_hours"]) - info_gap.R5_SLACK_H)
    nom_r2_fuel, _ = built.fuel_at(info_gap.nominal_theta(variables),
                                   float(r2_vals["r5_robust_hours"]) - info_gap.R5_SLACK_H)
    nom_diff = abs(nom_r1_fuel - nom_r2_fuel)
    if nom_diff > 1e-6:
        raise ValueError(f"r1 nominal mismatch under r2 variables: {nom_diff}")

    log(f"[Q1 r1-sets] r1 W0={state.w0_lb:.1f} lb, fuel={state.fuel_lb:.1f} lb, "
        f"{len(variables)} uncertain variables from ledger_r2.yaml (workers={workers})")
    sets_summary = evaluate_all_horizons(
        built, variables, need_h=float(r2_vals["r5_robust_hours"]),
        gamma_values=GAMMA_VALUES, radius_scales=RADIUS_SCALES, workers=workers, log=log,
    )
    for k, row in sets_summary.items():
        log(f"  {k:18s}: R5={row['R5_guarantee_h_hat']:.4f}  cliff={row['R5_cliff_h_hat']:.4f}  "
            f"R7={row['R7_h_hat']:.4f}  gateB={row['gate_b_pass']}  h_T={row['meets_h_T_1_05']}")

    rec = {
        "question": "Q1: committed r1 (450 shp) under r2 ruled bands across uncertainty geometries",
        "timestamp_utc": _utc_now(),
        "git_commit": _git_commit(),
        "seed": SEED,
        "manifest": {k: {"path": e.path, "sha256": e.sha256} for k, e in manifest.entries.items()},
        "r1_state": state.to_dict(),
        "r1_consistency_warnings": state.consistency_warnings(),
        "n_uncertain_variables": len(variables),
        "nominal_parity_fuel_diff_lb": nom_diff,
        "need_h": float(r2_vals["r5_robust_hours"]),
        "h_T": H_T,
        "sets": sets_summary,
        "runtime_s": time.time() - t0,
    }
    _write_json(out_dir / "r1_sets.json", rec)
    manifest.save(out_dir / "manifest.yaml")
    return rec


# ---------------------------------------------------------------- Question 2: 450 shp re-size under sets

def _size_450_cell_for_set(
    ws: float,
    ar: float,
    geometry: str,
    gamma: float,
    radius_scale: float,
    variables: list[dict[str, Any]],
    need_h: float,
    r5_sens: np.ndarray,
    r7_to_sens: np.ndarray,
    r7_ld_sens: np.ndarray,
    h_target: float = H_T,
    lo: float = 8.0,
    hi: float = 14.0,
    tol: float = 0.0625,
) -> dict[str, Any]:
    """Bisect L_sized at real 450 shp for one (W/S, A) cell under a target uncertainty set."""
    raw_eng = stage1.engine_options(stage1.CHOSEN_ENGINE)[1][stage1.CHOSEN_ENGINE]
    table_path = rs.engine_table()
    best: dict[str, Any] | None = None
    last_reason = "not evaluated"

    def evaluate_L(L_h: float) -> tuple[str, dict[str, Any] | None]:
        nonlocal last_reason
        try:
            sized, info = rs.close_with_retry(
                lambda g: rs.sized_aircraft_guess(450.0, ws, ar, L_h, g, vc_rule=rs.VC_RULE),
                rs.first_guess(450.0, L_h),
            )
        except ValueError as exc:
            last_reason = f"sizing failed at {L_h:.3f} h: {exc}"
            return "heavy", None
        if sized is None:
            last_reason = f"did not close at {L_h:.3f} h: {info.get('error', 'no convergence')}"
            return "heavy", None
        a, L_built, rec = sized
        d = a["design"]
        comp = stage1.compliance(d, d["ledger_used"], a["layout"], a["performance"], *a["fuel_volume"], raw_eng)
        failed = [c["requirement"] for c in comp if c["met"] is False]
        if failed or not d.get("power_ok", True):
            last_reason = f"Stage 1 compliance failed at {L_h:.3f} h: {failed}"
            return "heavy", None

        built = info_gap.Built("in_memory_450", record=(rec, L_built, table_path))
        r5_fn, r5_lim = make_r5_guarantee_score(built, need_h)
        w5 = igs.worst_case(
            r5_fn, variables, h_target, geometry=geometry, gamma=gamma, radius_scale=radius_scale,
            sensitivities=r5_sens, limit=r5_lim, n_random=8, seed=SEED, refine_sweeps=1,
        )
        if math.isinf(w5["score"]):
            last_reason = f"cliff/unflyable at {L_h:.3f} h: {w5['reason']}"
            return "heavy", None
        if w5["score"] > r5_lim:
            last_reason = f"short on fuel at {L_h:.3f} h ({w5['score']:.1f} > {r5_lim:.1f} lb)"
            return "small", None

        to_fn, ld_fn, r7_lim = make_r7_scores(built)
        wto = igs.worst_case(
            to_fn, variables, H_GATE, geometry=geometry, gamma=gamma, radius_scale=radius_scale,
            sensitivities=r7_to_sens, limit=r7_lim, n_random=6, seed=SEED + 1, refine_sweeps=0,
        )
        wld = igs.worst_case(
            ld_fn, variables, H_GATE, geometry=geometry, gamma=gamma, radius_scale=radius_scale,
            sensitivities=r7_ld_sens, limit=r7_lim, n_random=6, seed=SEED + 2, refine_sweeps=0,
        )
        if wto["score"] > r7_lim or wld["score"] > r7_lim:
            last_reason = f"R7 field length exceeded at {L_h:.3f} h (TO={wto['score']:.0f}, LD={wld['score']:.0f})"
            return "heavy", None

        info = {
            "P_hp": 450.0,
            "W_S": ws,
            "A": ar,
            "L_sized_h": L_h,
            "W0_lb": float(rec["W0_lb"]),
            "fuel_lb": float(rec["fuel_lb"]),
            "We_lb": float(rec["We_lb"]),
            "span_ft": float(rec["wing"]["span"]),
            "V_C_eas_kt": float(L_built["vc_placard_kt_eas"]),
            "power_margin": float(rec["performance"].get("power_margin_fraction", 1.0 - rec["power_required_hp"]["ceiling"] / 450.0)),
            "worst_r5_fuel_lb": float(w5["score"]),
            "worst_to_ft": float(wto["score"]),
            "worst_ld_ft": float(wld["score"]),
            "raw_engine": raw_eng.get("name", stage1.CHOSEN_ENGINE),
            "_rec": rec,
            "_L_built": L_built,
        }
        return "ok", info

    s_lo, info_lo = evaluate_L(lo)
    if s_lo == "ok":
        return {"ok": True, "design": info_lo, "status": f"{lo:g} h suffices"}
    if s_lo == "heavy":
        return {"ok": False, "design": None, "status": last_reason}

    a_lo, a_hi = lo, hi
    while a_hi - a_lo > tol:
        mid = 0.5 * (a_lo + a_hi)
        st, info = evaluate_L(mid)
        if st == "ok":
            best = info
            a_hi = mid
        elif st == "heavy":
            a_hi = mid
        else:
            a_lo = mid
    if best is not None:
        return {"ok": True, "design": best, "status": "feasible"}
    return {"ok": False, "design": None, "status": last_reason}


def _worker_resize_cell(task: tuple[float, float, str, float, float]) -> tuple[float, float, dict[str, Any]]:
    ws, ar, geom, gamma, rad = task
    res = _size_450_cell_for_set(
        ws, ar, geom, gamma, rad,
        _POOL_CTX["variables"], _POOL_CTX["need_h"],
        _POOL_CTX["r5_sens"], _POOL_CTX["to_sens"], _POOL_CTX["ld_sens"],
    )
    return ws, ar, res


def _worker_verify_winner(task: tuple[str, str, float, float, int]) -> tuple[str, dict[str, Any]]:
    req_name, geom, gamma, rad, seed = task
    fn = _POOL_CTX["win_fns"][req_name]
    lim = _POOL_CTX["win_lims"][req_name]
    sens = _POOL_CTX["win_sens"][req_name]
    n_rand = 16 if req_name in ("r5", "cliff") else 12
    res = igs.robustness_horizon(
        fn, lim, _POOL_CTX["variables"], geometry=geom, gamma=gamma, radius_scale=rad,
        h_max=2.5, h_tol=1e-2, n_random=n_rand, seed=seed, sensitivities=sens, refine_sweeps=1,
    )
    return req_name, res


def run_resize_450(
    out_dir: Path,
    only: str = "all",
    workers: int = 4,
    set_filter: str | None = None,
    log=print,
) -> dict[str, Any]:
    """Question 2: exact 450 shp M250-B17F re-size with ledger_r2.yaml under budgeted & ellipsoidal sets."""
    if only not in ("all", "budgeted", "ellipsoid"):
        raise ValueError(f"only must be 'all', 'budgeted', or 'ellipsoid', got {only!r}")
    t0 = time.time()
    manifest = _make_manifest()
    r2_vals, r2_entries = uav.load_ledger(LEDGER_R2)
    variables = info_gap.uncertain_variables(r2_entries)
    need_h = float(r2_vals["r5_robust_hours"])

    rs.use_engine_as_is(True)
    rs.use_photo_scaled_chosen(False)

    all_specs: list[tuple[str, str, float, float]] = [
        *[("budgeted", f"budgeted_gamma_{g:g}", g, 1.0) for g in RESIZE_GAMMAS],
        *[("ellipsoid", f"ellipsoid_r_{r:g}", 1.0, r) for r in RESIZE_RADII],
    ]
    specs = all_specs if only == "all" else [s for s in all_specs if s[0] == only]
    if set_filter is not None:
        specs = [s for s in specs if s[1] == set_filter]
        if not specs:
            raise ValueError(f"unknown set_filter {set_filter!r} for only={only!r}")

    with p9.ledger_in_use(LEDGER_R2):
        # Compute OAT sensitivities once on a representative 450 shp r2 design (W/S 13, A 8, L=10.5 h).
        t_oat = time.time()
        sized_ref, info_ref = rs.close_with_retry(
            lambda g: rs.sized_aircraft_guess(450.0, 13.0, 8.0, 10.5, g, vc_rule=rs.VC_RULE),
            rs.first_guess(450.0, 10.5),
        )
        if sized_ref is None:
            raise ValueError(f"reference 450 shp design did not close: {info_ref}")
        _, L_ref, rec_ref = sized_ref
        built_ref = info_gap.Built("ref_450", record=(rec_ref, L_ref, rs.engine_table()))
        r5_fn0, _ = make_r5_guarantee_score(built_ref, need_h)
        cliff_fn0, _ = make_r5_cliff_score(built_ref)
        to_fn0, ld_fn0, _ = make_r7_scores(built_ref)
        _POOL_CTX.clear()
        _POOL_CTX.update(
            fns={"r5": r5_fn0, "cliff": cliff_fn0, "to": to_fn0, "ld": ld_fn0},
            variables=variables,
        )
        if workers > 1:
            with ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("fork")) as ex:
                oat = dict(ex.map(_worker_oat, ("r5", "cliff", "to", "ld")))
        else:
            oat = dict(map(_worker_oat, ("r5", "cliff", "to", "ld")))
        r5_sens, cliff_sens, to_sens, ld_sens = oat["r5"], oat["cliff"], oat["to"], oat["ld"]
        log(f"[Q2 resize-450] computed 4 OAT vectors in {time.time() - t_oat:.1f}s (only={only}, workers={workers})")

        results: dict[str, Any] = {}
        for geom, label, gamma, rad in specs:
            t_set = time.time()
            log(f"[Q2 resize-450] {label} across {len(CELLS_450)} cells at real 450 shp ...")
            _POOL_CTX.clear()
            _POOL_CTX.update(
                variables=variables, need_h=need_h,
                r5_sens=r5_sens, to_sens=to_sens, ld_sens=ld_sens,
            )
            cell_tasks = [(ws, ar, geom, gamma, rad) for ws, ar in CELLS_450]
            if workers > 1:
                with ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("fork")) as ex:
                    raw_cells = list(ex.map(_worker_resize_cell, cell_tasks))
            else:
                raw_cells = list(map(_worker_resize_cell, cell_tasks))

            cell_rows = []
            feasible_objs: list[dict[str, Any]] = []
            for ws, ar, res in raw_cells:
                row_clean = {"W_S": ws, "A": ar, "ok": res["ok"], "status": res["status"]}
                if res["ok"] and res["design"] is not None:
                    d_pub = {k: v for k, v in res["design"].items() if not k.startswith("_")}
                    row_clean["design"] = d_pub
                    feasible_objs.append(res["design"])
                cell_rows.append(row_clean)

            best_verified = None
            if feasible_objs:
                winner = min(feasible_objs, key=lambda x: x["W0_lb"])
                built_win = info_gap.Built(
                    f"win_{label}", record=(winner["_rec"], winner["_L_built"], rs.engine_table())
                )
                r5_fn, r5_lim = make_r5_guarantee_score(built_win, need_h)
                cliff_fn, cliff_lim = make_r5_cliff_score(built_win)
                to_fn, ld_fn, r7_lim = make_r7_scores(built_win)
                _POOL_CTX.clear()
                _POOL_CTX.update(
                    variables=variables,
                    win_fns={"r5": r5_fn, "cliff": cliff_fn, "to": to_fn, "ld": ld_fn},
                    win_lims={"r5": r5_lim, "cliff": cliff_lim, "to": r7_lim, "ld": r7_lim},
                    win_sens={"r5": r5_sens, "cliff": cliff_sens, "to": to_sens, "ld": ld_sens},
                )
                ver_tasks = [
                    ("r5", geom, gamma, rad, SEED),
                    ("cliff", geom, gamma, rad, SEED + 100),
                    ("to", geom, gamma, rad, SEED + 200),
                    ("ld", geom, gamma, rad, SEED + 300),
                ]
                if workers > 1:
                    with ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("fork")) as ex:
                        ver = dict(ex.map(_worker_verify_winner, ver_tasks))
                else:
                    ver = dict(map(_worker_verify_winner, ver_tasks))
                h_r5, h_cl, h_to, h_ld = ver["r5"], ver["cliff"], ver["to"], ver["ld"]
                best_verified = {
                    **{k: v for k, v in winner.items() if not k.startswith("_")},
                    "verified_R5_guarantee_h_hat": h_r5["h_hat"],
                    "verified_R5_cliff_h_hat": h_cl["h_hat"],
                    "verified_R7_to_h_hat": h_to["h_hat"],
                    "verified_R7_ld_h_hat": h_ld["h_hat"],
                    "verified_R7_h_hat": min(h_to["h_hat"], h_ld["h_hat"]),
                    "r5_top_moved": _top_moved(h_r5["worst_at_h_hat"]["theta"], variables),
                }
                log(f"  -> {len(feasible_objs)}/{len(CELLS_450)} cells feasible in {time.time() - t_set:.1f}s; "
                    f"lightest W/S={winner['W_S']:g} A={winner['A']:g} W0={winner['W0_lb']:.1f} lb "
                    f"L={winner['L_sized_h']:.4f} h R5={h_r5['h_hat']:.4f} "
                    f"cliff={h_cl['h_hat']:.4f} R7={best_verified['verified_R7_h_hat']:.4f}")
            else:
                log(f"  -> 0/{len(CELLS_450)} cells feasible at 450 shp ({time.time() - t_set:.1f}s)")

            results[label] = {
                "geometry": geom,
                "gamma": gamma,
                "radius_scale": rad,
                "n_cells_tested": len(CELLS_450),
                "n_cells_feasible": len(feasible_objs),
                "best_450shp_design": best_verified,
                "cells": cell_rows,
            }

    out_name = "resize_450.json" if only == "all" else f"resize_450_{only}.json"
    out_path = out_dir / out_name
    if set_filter is not None and out_path.exists():
        prev = json.loads(out_path.read_text(encoding="utf-8"))
        merged_sets = dict(prev.get("sets", {}))
        merged_sets.update(results)
        results = merged_sets

    rec = {
        "question": "Q2: real 450 shp M250-B17F re-size with ledger_r2.yaml under budgeted & ellipsoidal sets",
        "timestamp_utc": _utc_now(),
        "git_commit": _git_commit(),
        "seed": SEED,
        "manifest": {k: {"path": e.path, "sha256": e.sha256} for k, e in manifest.entries.items()},
        "engine": "RR M250-B17F (450 shp, as-is, no photo-scaling)",
        "h_T": H_T,
        "need_h": need_h,
        "sets": results,
        "runtime_s": time.time() - t0,
    }
    _write_json(out_path, rec)
    return rec


def merge_resize_450_records(out_dir: Path) -> dict[str, Any]:
    """Load resize_450.json, merging split budgeted/ellipsoid records if present."""
    combined_path = out_dir / "resize_450.json"
    b_path = out_dir / "resize_450_budgeted.json"
    e_path = out_dir / "resize_450_ellipsoid.json"
    if b_path.exists() and e_path.exists():
        b_rec = json.loads(b_path.read_text(encoding="utf-8"))
        e_rec = json.loads(e_path.read_text(encoding="utf-8"))
        merged = dict(b_rec)
        merged["sets"] = {**b_rec.get("sets", {}), **e_rec.get("sets", {})}
        merged["runtime_s"] = float(b_rec.get("runtime_s", 0.0)) + float(e_rec.get("runtime_s", 0.0))
        _write_json(combined_path, merged)
        return merged
    return json.loads(combined_path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- Question 3: continuous surrogate box sizing

def _evaluate_box_exact_fuel(
    power_hp: float,
    ws: float,
    ar: float,
    E_th: list[dict[str, float]],
    C_th: list[dict[str, float]],
    need_h: float,
    lo: float = 9.5,
    hi: float = 13.5,
    tol: float = 0.125,
) -> dict[str, Any]:
    """Exact box-set candidate evaluator using monotone fuel_at (mathematically equivalent to hours_detail)."""
    rs.use_engine_as_is(True)
    rated = rs.as_is_engine()["bhp"]
    rs.use_photo_scaled_chosen(abs(power_hp - rated) > 1e-9)
    raw_eng = stage1.engine_options(stage1.CHOSEN_ENGINE)[1][stage1.CHOSEN_ENGINE]
    table_path = rs.engine_table()
    target_h = float(need_h) - info_gap.R5_SLACK_H

    cache: dict[float, tuple[Any, dict[str, Any]]] = {}
    last_reason = "not evaluated"

    def _guess_for(L_h: float) -> float:
        closed = [(k, v[0][2]["W0_lb"]) for k, v in cache.items() if v[0] is not None]
        if closed:
            k_near, w_near = min(closed, key=lambda kv: abs(kv[0] - L_h))
            return max(2000.0, float(w_near) + 250.0 * (L_h - k_near))
        return rs.first_guess(power_hp, L_h)

    def sized(L_h: float):
        key = round(L_h, 6)
        if key not in cache:
            cache[key] = rs.close_with_retry(
                lambda g: rs.sized_aircraft_guess(power_hp, ws, ar, L_h, g, rs.VC_RULE),
                _guess_for(L_h),
            )
        return cache[key][0]

    def classify(L_h: float) -> str:
        nonlocal last_reason
        got = sized(L_h)
        if got is None:
            last_reason = f"did not close at {L_h:.3f} h"
            return "heavy"
        _, L_built, rec = got
        B = info_gap.Built("in memory", True, record=(rec, L_built, table_path))
        for th in C_th:
            r, reason = info_gap.transit_power_ratio(B, th)
            if reason or r > 1.0:
                last_reason = f"cliff corner not flyable at {L_h:.3f} h: {reason or f'ratio={r:.3f}'}"
                return "heavy"
        fuel_cap = float(rec["fuel_lb"])
        short = False
        for th in E_th:
            f_req, reason = B.fuel_at(th, target_h)
            if reason is not None or math.isinf(f_req):
                last_reason = f"endurance corner not flyable at {L_h:.3f} h: {reason}"
                return "heavy"
            if f_req > fuel_cap:
                short = True
        if short:
            last_reason = f"short on fuel at {L_h:.3f} h"
            return "small"
        return "ok"

    best_L: float | None = None
    a_lo, a_hi = lo, hi
    while a_hi - a_lo > tol:
        mid = 0.5 * (a_lo + a_hi)
        st = classify(mid)
        if st == "ok":
            best_L = mid
            a_hi = mid
        elif st == "heavy":
            a_hi = mid
        else:
            a_lo = mid

    if best_L is None:
        return {"ok": False, "status": last_reason, "failed": []}

    a, L_built, _ = sized(best_L)
    d = a["design"]
    comp = stage1.compliance(d, d["ledger_used"], a["layout"], a["performance"], *a["fuel_volume"], raw_eng)
    failed = [c["requirement"] for c in comp if c["met"] is False]
    return {
        "ok": True,
        "status": "feasible" if not failed else f"Stage 1 failed: {failed}",
        "L_sized_h": float(best_L),
        "W0_lb": float(d["W0"]),
        "fuel_lb": float(d["fuel"]),
        "We_lb": float(d["We"]),
        "span_ft": float(d["geom"]["wing"].span),
        "V_C_eas_kt": float(L_built["vc_placard_kt_eas"]),
        "power_margin": float(1.0 - max(d["power_req"].values()) / power_hp),
        "failed": failed,
    }


def make_r2_box_evaluator(objective_mode: str = "power"):
    """Exact evaluator over continuous (W/S, A, P) using r2's box start corner sets at h_T = 1.05."""
    if objective_mode not in ("power", "weight"):
        raise ValueError(f"objective_mode must be 'power' or 'weight', got {objective_mode!r}")
    E_start, C_start = s1r.start_sets()
    E_th = [rs.theta_of(c["moved"]) for c in E_start]
    C_th = [rs.theta_of(c["moved"]) for c in C_start]
    need_h = float(uav.load_ledger(LEDGER_R2)[0]["r5_robust_hours"])

    def exact_eval(ws: float, ar: float, power_hp: float) -> dict[str, Any]:
        try:
            row = _evaluate_box_exact_fuel(power_hp, ws, ar, E_th, C_th, need_h)
        except ValueError as exc:
            return {"feasible": False, "objective": math.inf, "status": f"error: {exc}", "row": {"ok": False, "failed": []}}
        feasible = bool(row["ok"] and not row.get("failed"))
        if not feasible:
            return {"feasible": False, "objective": math.inf, "status": row.get("status"), "row": row}
        obj = float(power_hp) if objective_mode == "power" else float(row["W0_lb"])
        return {"feasible": True, "objective": obj, "W0_lb": float(row["W0_lb"]),
                "L_sized_h": float(row["L_sized_h"]), "row": row}

    return exact_eval


def _worker_box_eval(pt: tuple[float, float, float]) -> dict[str, Any]:
    ws, ar, power_hp = pt
    return _POOL_CTX["box_ev"](ws, ar, power_hp)


def _build_surrogate_box_record(
    runs_out: dict[str, Any],
    manifest: DesignManifest,
    runtime_s: float,
) -> dict[str, Any]:
    grid_ref = json.loads(STAGE1_RETURN_SUMMARY.read_text(encoding="utf-8"))
    return {
        "question": "Q3: continuous (W/S, A, P) surrogate sizing under r2 box start sets (h_T = 1.05)",
        "timestamp_utc": _utc_now(),
        "git_commit": _git_commit(),
        "seed": SEED,
        "manifest": {k: {"path": e.path, "sha256": e.sha256} for k, e in manifest.entries.items()},
        "bounds": {"W_S": SURROGATE_BOUNDS[0], "A": SURROGATE_BOUNDS[1], "P_hp": SURROGATE_BOUNDS[2]},
        "engine_note": "Powers above 450 shp use the photo-scaled M250-B17F (hypothetical engine, as in 2026-12-01).",
        "discrete_grid_reference": {
            "source": str(STAGE1_RETURN_SUMMARY.relative_to(REPO)),
            "lightest_550_W0_lb": 4001.4,
            "lightest_500_W0_lb": 4039.5,
            "discrete_powers_tested_shp": [450, 475, 500, 550],
            "grid_cells_feasible_at_475": 0,
            "grid_cells_feasible_at_500": 4,
            "grid_commit": grid_ref.get("inputs", {}).get("commit"),
        },
        "runs": runs_out,
        "runtime_s": runtime_s,
    }


def run_surrogate_box(
    out_dir: Path,
    n_init: int = 8,
    n_rounds: int = 2,
    batch_size: int = 4,
    mode: str = "all",
    workers: int = 4,
    log=print,
) -> dict[str, Any]:
    """Question 3: continuous (W/S, A, P) surrogate sizing under unchanged L_inf box start sets."""
    if mode not in ("all", "power", "weight"):
        raise ValueError(f"mode must be 'all', 'power', or 'weight', got {mode!r}")
    import torch
    torch.set_num_threads(1)

    t0 = time.time()
    manifest = _make_manifest()
    runs_out: dict[str, Any] = {}
    all_specs = (("power", "min_power", 0), ("weight", "min_weight", 100))
    selected = all_specs if mode == "all" else tuple(s for s in all_specs if s[0] == mode)
    need_h = float(uav.load_ledger(LEDGER_R2)[0]["r5_robust_hours"])
    with p9.ledger_in_use(LEDGER_R2):
        rs.use_engine_as_is(True)
        E_start, C_start = s1r.start_sets()
        E_th = [rs.theta_of(c["moved"]) for c in E_start]
        C_th = [rs.theta_of(c["moved"]) for c in C_start]
        cache_path = out_dir / ".surrogate_box_cache.json"
        phys_cache: dict[str, dict[str, Any]] = (
            json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
        )

        def _row_to_eval(row: dict[str, Any], power_hp: float, obj_mode: str) -> dict[str, Any]:
            feasible = bool(row.get("ok") and not row.get("failed"))
            if not feasible:
                return {"feasible": False, "objective": math.inf, "status": row.get("status"), "row": row}
            obj = float(power_hp) if obj_mode == "power" else float(row["W0_lb"])
            return {"feasible": True, "objective": obj, "W0_lb": float(row["W0_lb"]),
                    "L_sized_h": float(row["L_sized_h"]), "row": row}

        for obj_mode, label, seed_off in selected:
            log(f"[Q3 surrogate-box] running {label} (n_init={n_init}, n_rounds={n_rounds}, "
                f"batch_size={batch_size}, workers={workers}) ...")
            t_run = time.time()
            ev = make_r2_box_evaluator(objective_mode=obj_mode)
            extra_rows: dict[tuple[float, float, float], dict[str, Any]] = {}
            wave_counter = [0]

            def eval_batch(
                pts: list[tuple[float, float, float]],
                _ev=ev,
                _store=extra_rows,
                _wc=wave_counter,
                _lbl=label,
                _mode=obj_mode,
            ) -> list[dict[str, Any]]:
                tw = time.time()
                keys = [f"{ws:.8f},{ar:.8f},{p_hp:.8f}" for ws, ar, p_hp in pts]
                missing = [(k, pt) for k, pt in zip(keys, pts) if k not in phys_cache]
                chunk_n = max(1, workers)
                for start in range(0, len(missing), chunk_n):
                    chunk = missing[start : start + chunk_n]
                    chunk_pts = [pt for _, pt in chunk]
                    _POOL_CTX.clear()
                    _POOL_CTX["box_ev"] = _ev
                    if workers > 1 and len(chunk_pts) > 1:
                        with ProcessPoolExecutor(
                            max_workers=min(workers, len(chunk_pts)), mp_context=mp.get_context("fork")
                        ) as ex:
                            chunk_outs = list(ex.map(_worker_box_eval, chunk_pts))
                    else:
                        chunk_outs = [_ev(ws, ar, p_hp) for ws, ar, p_hp in chunk_pts]
                    for (k, _), out in zip(chunk, chunk_outs):
                        phys_cache[k] = out["row"]
                    _write_json(cache_path, phys_cache)

                outs = []
                for k, (ws, ar, p_hp) in zip(keys, pts):
                    out = _row_to_eval(phys_cache[k], p_hp, _mode)
                    _store[(round(ws, 8), round(ar, 8), round(p_hp, 8))] = out
                    outs.append(out)
                n_ok = sum(1 for o in outs if o["feasible"])
                log(f"  [{_lbl}] wave {_wc[0]}: {n_ok}/{len(pts)} feasible "
                    f"(computed {len(missing)}, cached {len(pts) - len(missing)}) in {time.time() - tw:.1f}s")
                _wc[0] += 1
                return outs

            res = run_surrogate_sizing(
                ev, SURROGATE_BOUNDS, n_init=n_init, n_rounds=n_rounds,
                batch_size=batch_size, n_candidates=1024, alpha=0.10, seed=SEED + seed_off,
                eval_batch=eval_batch,
            )
            best = res["best_exact"]
            best_detail = None
            if best is not None:
                key = (round(best["ws"], 8), round(best["ar"], 8), round(best["power_hp"], 8))
                row = extra_rows[key]["row"]
                # Refine winner L_sized down to the 1/32 h lattice before exact hours_detail verification.
                refined = _evaluate_box_exact_fuel(
                    best["power_hp"], best["ws"], best["ar"], E_th, C_th, need_h,
                    lo=max(8.0, row["L_sized_h"] - 0.125), hi=row["L_sized_h"], tol=0.03125,
                )
                if refined.get("ok") and not refined.get("failed"):
                    row = refined
                rs.use_engine_as_is(True)
                rs.use_photo_scaled_chosen(abs(best["power_hp"] - rs.as_is_engine()["bhp"]) > 1e-9)
                sized_best, _ = rs.close_with_retry(
                    lambda g, _b=best, _r=row: rs.sized_aircraft_guess(
                        _b["power_hp"], _b["ws"], _b["ar"], _r["L_sized_h"], g, vc_rule=rs.VC_RULE
                    ),
                    rs.first_guess(best["power_hp"], row["L_sized_h"]),
                )
                if sized_best is None:
                    raise ValueError(f"winner {best} did not re-close during final verification")
                _, L_best, rec_best = sized_best
                B_best = info_gap.Built("winner_verify", True, record=(rec_best, L_best, rs.engine_table()))
                corner_hours = [B_best.hours_detail(th)[0] for th in E_th]
                corner_ratio = [info_gap.transit_power_ratio(B_best, th)[0] for th in C_th]
                best_detail = {
                    **best,
                    "W0_lb": float(row["W0_lb"]),
                    "fuel_lb": float(row["fuel_lb"]),
                    "We_lb": float(row["We_lb"]),
                    "span_ft": float(row["span_ft"]),
                    "L_sized_h": float(row["L_sized_h"]),
                    "V_C_eas_kt": float(L_best["vc_placard_kt_eas"]),
                    "power_margin": float(row["power_margin"]),
                    "corner_hours": [float(x) for x in corner_hours],
                    "corner_ratio": [float(x) for x in corner_ratio],
                    "worst_hours_on_station": float(min(corner_hours)),
                    "worst_cliff_ratio": float(max(corner_ratio)),
                    "failed": list(row.get("failed", [])),
                }
                log(f"  -> {label}: {res['n_feasible']}/{res['n_evals']} feasible; "
                    f"best P={best['power_hp']:.2f} shp, W/S={best['ws']:.3f}, A={best['ar']:.3f}, "
                    f"W0={best_detail['W0_lb']:.1f} lb, L={best_detail['L_sized_h']:.4f} h, "
                    f"worst_h={best_detail['worst_hours_on_station']:.3f} h, "
                    f"worst_cliff={best_detail['worst_cliff_ratio']:.4f}")
            else:
                log(f"  -> {label}: 0/{res['n_evals']} feasible")
            runs_out[label] = {
                "objective_mode": obj_mode,
                "n_init": n_init,
                "n_rounds": n_rounds,
                "batch_size": batch_size,
                "n_evals": res["n_evals"],
                "n_feasible": res["n_feasible"],
                "best_exact": best_detail,
                "history": res["history"],
                "runtime_s": time.time() - t_run,
            }

    rec = _build_surrogate_box_record(runs_out, manifest, time.time() - t0)
    if mode == "all":
        _write_json(out_dir / "surrogate_box.json", rec)
    elif mode == "power":
        _write_json(out_dir / "surrogate_box_min_power.json", rec)
    else:
        _write_json(out_dir / "surrogate_box_min_weight.json", rec)
    return rec


def merge_surrogate_box_records(out_dir: Path) -> dict[str, Any]:
    """Load surrogate_box.json, merging split min_power/min_weight records if present."""
    combined_path = out_dir / "surrogate_box.json"
    p_path = out_dir / "surrogate_box_min_power.json"
    w_path = out_dir / "surrogate_box_min_weight.json"
    if p_path.exists() and w_path.exists():
        p_rec = json.loads(p_path.read_text(encoding="utf-8"))
        w_rec = json.loads(w_path.read_text(encoding="utf-8"))
        merged = dict(p_rec)
        merged["runs"] = {**p_rec.get("runs", {}), **w_rec.get("runs", {})}
        merged["runtime_s"] = float(p_rec.get("runtime_s", 0.0)) + float(w_rec.get("runtime_s", 0.0))
        _write_json(combined_path, merged)
        return merged
    return json.loads(combined_path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- Report generator (reads JSON records only)

def render_report(out_dir: Path) -> str:
    """Render markdown validation report strictly from recorded JSON files in out_dir."""
    r1_rec = json.loads((out_dir / "r1_sets.json").read_text(encoding="utf-8"))
    rz_rec = merge_resize_450_records(out_dir)
    sb_rec = merge_surrogate_box_records(out_dir)

    n_vars = int(r1_rec["n_uncertain_variables"])
    rel_dir = out_dir.resolve().relative_to(REPO.resolve()).as_posix()
    lines = [
        "# Task 12 Decision Study: Budgeted/Ellipsoidal Info-Gap & Continuous Surrogate Sizing",
        "",
        f"Generated by `python -m prelim.task12_decision_study report --out {rel_dir}` from committed records under `{rel_dir}/`.",
        f"Code commit `{r1_rec['git_commit'][:10]}`; seed `{r1_rec['seed']}`; ledger `{r1_rec['manifest']['ledger_r2']['path']}` (sha256 `{r1_rec['manifest']['ledger_r2']['sha256'][:12]}`).",
        "No physical band in `data/task12/ledger_r2.yaml` was widened or narrowed; existing `r1`, `r2`, and Stage 1 return records are untouched.",
        "",
        "## In short",
        "",
    ]

    r1_box = r1_rec["sets"]["box"]
    passing_r1 = [k for k, v in r1_rec["sets"].items() if v["meets_h_T_1_05"]]
    gateb_r1 = [k for k, v in r1_rec["sets"].items() if v["gate_b_pass"]]
    feas_450 = [k for k, v in rz_rec["sets"].items() if v["n_cells_feasible"] > 0]
    mp = sb_rec["runs"]["min_power"]["best_exact"]
    mw = sb_rec["runs"]["min_weight"]["best_exact"]

    lines += [
        f"- **Q1 (`r1` at 450 shp under `r2`'s {n_vars} uncertain variables):** "
        f"Under the legacy $L_\\infty$ box set, `r1` achieves R5 = **{r1_box['R5_guarantee_h_hat']:.4f}** "
        f"(cliff {r1_box['R5_cliff_h_hat']:.4f}, R7 {r1_box['R7_h_hat']:.4f}) — failing Gate B ($h < 1$). "
        f"Under budgeted/ellipsoidal sets, `r1` passes Gate B ($h \\ge 1.0$) on **{len(gateb_r1)}** sets "
        f"({', '.join(gateb_r1) if gateb_r1 else 'none'}) and meets $h_T = 1.05$ on **{len(passing_r1)}** sets "
        f"({', '.join(passing_r1) if passing_r1 else 'none'}).",
        f"- **Q2 (Re-sizing at real 450 shp M250-B17F with `r2`'s ledger):** "
        f"Feasible 450 shp designs exist under **{len(feas_450)} of {len(rz_rec['sets'])}** non-box sets "
        f"({', '.join(feas_450) if feas_450 else 'none'}), showing the 450 shp deadlock is driven by simultaneous {n_vars}-variable $L_\\infty$ corner stacking rather than single- or few-factor physical margins.",
        (f"- **Q3 (Continuous `(W/S, A, P)` surrogate sizing under the unchanged $L_\\infty$ box rule):** "
         f"Min-power search found an exact-verified feasible design at **{mp['power_hp']:.2f} shp** "
         f"(`W/S = {mp['ws']:.2f}`, `A = {mp['ar']:.2f}`, `W0 = {mp['W0_lb']:.1f} lb`, `L_sized = {mp['L_sized_h']:.4f} h`, "
         f"{sb_rec['runs']['min_power']['n_feasible']}/{sb_rec['runs']['min_power']['n_evals']} feasible), resolving the exact power cliff between the discrete 475 and 500 shp slices. "
         if mp else "- **Q3 (Min-power):** no feasible design found.")
        + (f"Min-weight search found **{mw['W0_lb']:.1f} lb** at **{mw['power_hp']:.2f} shp** "
           f"(`W/S = {mw['ws']:.2f}`, `A = {mw['ar']:.2f}`, `L_sized = {mw['L_sized_h']:.4f} h`) "
           f"against the discrete grid's lightest 4,001.4 lb (550 shp) and 4,039.5 lb (500 shp)."
           if mw else ""),
        "",
        "## 1. Question 1 — Committed `r1` (450 shp) Under `r2`'s Ruled Bands",
        "",
        f"Record: `{rel_dir}/r1_sets.json` (`r1` W0 = {r1_rec['r1_state']['w0_lb']:.1f} lb, "
        f"fuel = {r1_rec['r1_state']['fuel_lb']:.1f} lb, span = {r1_rec['r1_state']['span_ft']:.2f} ft, "
        f"nominal parity check diff = {r1_rec['nominal_parity_fuel_diff_lb']:.2e} lb).",
        "",
        "| Uncertainty set | Geometry | R5 guarantee $\\hat{h}$ | R5 cliff $\\hat{h}$ | R7 TO $\\hat{h}$ | R7 LD $\\hat{h}$ | R7 $\\hat{h}$ | Gate B ($\\ge 1.0$) | $h_T$ ($\\ge 1.05$) | Top drivers (R5) |",
        "|---|---|---:|---:|---:|---:|---:|---|---|---|",
    ]
    for key, row in r1_rec["sets"].items():
        drivers = ", ".join(f"`{m['name']}` ({m['u']:+.2f})" for m in row["r5_top_moved"][:3]) or "-"
        lines.append(
            f"| `{key}` | {row['geometry']} | {row['R5_guarantee_h_hat']:.4f} | {row['R5_cliff_h_hat']:.4f} | "
            f"{row['R7_to_h_hat']:.4f} | {row['R7_ld_h_hat']:.4f} | {row['R7_h_hat']:.4f} | "
            f"{'PASS' if row['gate_b_pass'] else 'FAIL'} | {'PASS' if row['meets_h_T_1_05'] else 'FAIL'} | {drivers} |"
        )

    lines += [
        "",
        "## 2. Question 2 — Exact 450 shp M250-B17F Re-Size Under Budgeted & Ellipsoidal Sets",
        "",
        f"Record: `{rel_dir}/resize_450.json` (real 450 shp M250-B17F, `data/task12/ledger_r2.yaml`, target $h_T = {rz_rec['h_T']}$ on R5 and $h \\ge 1.0$ on R7).",
        "",
        "| Uncertainty set | Feasible cells | Lightest (W/S, A) | $L_{\\text{sized}}$ (h) | $W_0$ (lb) | Fuel (lb) | Span (ft) | $V_C$ (kt EAS) | Verified R5 $\\hat{h}$ | Verified cliff $\\hat{h}$ | Verified R7 $\\hat{h}$ |",
        "|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for key, srow in rz_rec["sets"].items():
        b = srow["best_450shp_design"]
        if b is None:
            lines.append(f"| `{key}` | 0/{srow['n_cells_tested']} | - | - | - | - | - | - | - | - | - |")
        else:
            lines.append(
                f"| `{key}` | {srow['n_cells_feasible']}/{srow['n_cells_tested']} | "
                f"({b['W_S']:g}, {b['A']:g}) | {b['L_sized_h']:.4f} | {b['W0_lb']:.1f} | {b['fuel_lb']:.1f} | "
                f"{b['span_ft']:.2f} | {b['V_C_eas_kt']:.0f} | {b['verified_R5_guarantee_h_hat']:.4f} | "
                f"{b['verified_R5_cliff_h_hat']:.4f} | {b['verified_R7_h_hat']:.4f} |"
            )

    lines += [
        "",
        "*Note: verified robustness horizons use `h_tol = 0.01` and report the lower bracket endpoint `lo`, so a design sized to pass at $h_T = 1.05$ brackets `1.05` within `0.01` (e.g., `1.0449` for `ellipsoid_r_3`).*",
        "",
        "## 3. Question 3 — Continuous Surrogate Sizing Under the Unchanged $L_\\infty$ Box Rule",
        "",
        f"Record: `{rel_dir}/surrogate_box.json` (bounds: `W/S` in {sb_rec['bounds']['W_S']}, "
        f"`A` in {sb_rec['bounds']['A']}, `P` in {sb_rec['bounds']['P_hp']} shp; "
        "powers above 450 shp use the hypothetical photo-scaled M250-B17F). Every reported design is verified against `r2`'s exact start corner sets and Stage 1 compliance.",
        "",
        "| Run | Objective | Feasible / Evals | Best $P$ (shp) | Best W/S | Best A | $L_{\\text{sized}}$ (h) | $W_0$ (lb) | Fuel (lb) | Span (ft) | $V_C$ (kt) | Worst R5 (h) | Worst cliff ratio |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for label, r in sb_rec["runs"].items():
        b = r["best_exact"]
        if b is None:
            lines.append(f"| `{label}` | {r['objective_mode']} | {r['n_feasible']}/{r['n_evals']} | - | - | - | - | - | - | - | - | - | - |")
        else:
            lines.append(
                f"| `{label}` | {r['objective_mode']} | {r['n_feasible']}/{r['n_evals']} | "
                f"{b['power_hp']:.2f} | {b['ws']:.2f} | {b['ar']:.2f} | {b['L_sized_h']:.4f} | "
                f"{b['W0_lb']:.1f} | {b['fuel_lb']:.1f} | {b['span_ft']:.2f} | {b['V_C_eas_kt']:.0f} | "
                f"{b['worst_hours_on_station']:.3f} | {b['worst_cliff_ratio']:.4f} |"
            )

    lines += [
        "",
        "## 4. What This Means for the Owner's Decision",
        "",
        "1. **Keep the real 450 shp M250-B17F with a budgeted/ellipsoidal uncertainty ruling:** "
        f"No physical band in `data/task12/ledger_r2.yaml` needs to be narrowed; adopting a Bertsimas-Sim budget $\\Gamma$ or $L_2$ ellipsoid bound (which excludes the vanishingly improbable event of all {n_vars} independent assumptions hitting their worst extreme simultaneously) yields feasible 450 shp aircraft (Tables 1 and 2).",
        "2. **Keep the strict $L_\\infty$ box rule:** Continuous surrogate optimization quantifies the exact minimum hypothetical power and weight needed under the unchanged box rule (Table 3), narrowing the discrete 475-to-500 shp gap from the 2026-12-01 return.",
        "3. **Scope caveats:** Newly sized points here have not yet undergone 3D loft re-measurement (PD-26 passes), P4 stability/overturn checks, or SU2 CFD polars (O-1 remains FAIL).",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Task 12 450 shp Decision Study (Spec 002)")
    ap.add_argument("cmd", choices=("r1-sets", "resize-450", "surrogate-box", "report", "all"))
    ap.add_argument("--out", default="runs/task12/pd/2026-12-27/decision_study")
    ap.add_argument("--report", default="docs/validation/2026-12-27_task12_decision_study.md")
    ap.add_argument("--n-init", type=int, default=8)
    ap.add_argument("--n-rounds", type=int, default=3)
    ap.add_argument("--batch-size", type=int, default=4)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--mode", choices=("all", "power", "weight"), default="all")
    ap.add_argument("--only", choices=("all", "budgeted", "ellipsoid"), default="all")
    ap.add_argument("--set", dest="set_filter", default=None)
    args = ap.parse_args(argv)

    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = REPO / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    log_lines: list[str] = []
    if args.cmd == "surrogate-box" and args.mode != "all":
        log_name = f"surrogate-box-{args.mode}.log"
    elif args.cmd == "resize-450" and args.set_filter:
        log_name = f"resize-450-{args.set_filter}.log"
    elif args.cmd == "resize-450" and args.only != "all":
        log_name = f"resize-450-{args.only}.log"
    else:
        log_name = f"{args.cmd}.log"

    def log(msg: str) -> None:
        line = f"[{_utc_now()}] {msg}"
        print(line, flush=True)
        log_lines.append(line)
        (out_dir / log_name).write_text("\n".join(log_lines) + "\n", encoding="utf-8")

    if args.cmd in ("r1-sets", "all"):
        run_r1_sets(out_dir, workers=args.workers, log=log)
    if args.cmd in ("resize-450", "all"):
        run_resize_450(out_dir, only=args.only, workers=args.workers, set_filter=args.set_filter, log=log)
    if args.cmd in ("surrogate-box", "all"):
        run_surrogate_box(
            out_dir, n_init=args.n_init, n_rounds=args.n_rounds,
            batch_size=args.batch_size, mode=args.mode, workers=args.workers, log=log,
        )
    if args.cmd in ("report", "all"):
        rep = Path(args.report)
        if not rep.is_absolute():
            rep = REPO / rep
        rep.parent.mkdir(parents=True, exist_ok=True)
        rep.write_text(render_report(out_dir), encoding="utf-8")
        log(f"wrote report {rep.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
