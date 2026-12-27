"""Surrogate-assisted continuous sizing explorer for Task 12's (W/S, A, P) design space.

Spec 001-pipeline-hardening, FR-4.2:
  - Uses Sobol initial sampling followed by active learning with KernelFeasibility (nonlinear
    boundary classifier), GP.map_default (MAP-regularized Matern-5/2 ARD GP), and
    ConformalCalibrator (closed-form LOO conformal prediction intervals).
  - Ranks a dense Sobol candidate pool by feasibility-weighted Expected Improvement
    (cEI = P(feasible) * EI) once >= 4 feasible points exist, pure P(feasible) exploration
    when 1..3 mixed feasible points exist, or maximin space-filling when 0 feasible points exist.
  - Constitution Article II compliance: the surrogate and acquisition function choose every next
    candidate, and every reported design is strictly verified via `exact_eval`.
"""

import math
from collections.abc import Callable

import numpy as np
import torch
from scipy.stats.qmc import Sobol
from scipy.stats.qmc import scale as qmc_scale

from surrogate.feasibility import KernelFeasibility
from surrogate.gp import DT, GP, ConformalCalibrator, Standardizer, scale_inputs

INV_SQRT_2PI = 1.0 / math.sqrt(2.0 * math.pi)
MIN_FEAS_FOR_GP = 4


def _sobol_samples(bounds: list[tuple[float, float]], n: int, seed: int) -> np.ndarray:
    """Draw n scrambled Sobol points inside bounds without non-power-of-2 warnings."""
    if n <= 0:
        return np.empty((0, len(bounds)), dtype=float)
    m = math.ceil(math.log2(n))
    unit = Sobol(d=len(bounds), scramble=True, seed=seed).random_base2(m)[:n]
    lo = [b[0] for b in bounds]
    hi = [b[1] for b in bounds]
    return qmc_scale(unit, lo, hi)


def _expected_improvement(mean: torch.Tensor, std: torch.Tensor, y_best: float) -> torch.Tensor:
    """Closed-form Expected Improvement for minimization: E[max(y_best - Y, 0)]."""
    s = std.clamp(min=1e-12)
    imp = y_best - mean
    u = imp / s
    phi = torch.exp(-0.5 * u**2) * INV_SQRT_2PI
    cdf = torch.special.ndtr(u)
    ei = (imp * cdf + s * phi).clamp(min=0.0)
    return torch.where(std > 1e-12, ei, torch.zeros_like(ei))


def _wrap_record(
    res: dict,
    ws: float,
    ar: float,
    power_hp: float,
    round_idx: int,
    pred_p_feas: float | None = None,
    pred_mean: float | None = None,
    pred_interval: tuple[float, float] | None = None,
) -> dict:
    """Wrap an already-computed exact_eval dictionary with surrogate diagnostics."""
    feasible = bool(res.get("feasible", False))
    raw_obj = res.get("objective")
    objective = None if raw_obj is None else float(raw_obj)
    if objective is not None and not math.isfinite(objective):
        feasible = False
    return {
        "round": round_idx,
        "ws": float(ws),
        "ar": float(ar),
        "power_hp": float(power_hp),
        "feasible": feasible,
        "objective": objective,
        "predicted_p_feas": pred_p_feas,
        "predicted_mean": pred_mean,
        "predicted_interval": pred_interval,
    }


def _evaluate_record(
    exact_eval: Callable[[float, float, float], dict],
    ws: float,
    ar: float,
    power_hp: float,
    round_idx: int,
    pred_p_feas: float | None = None,
    pred_mean: float | None = None,
    pred_interval: tuple[float, float] | None = None,
) -> dict:
    """Invoke exact_eval and wrap the verified result with surrogate diagnostics."""
    res = exact_eval(float(ws), float(ar), float(power_hp))
    return _wrap_record(
        res, ws, ar, power_hp, round_idx=round_idx,
        pred_p_feas=pred_p_feas, pred_mean=pred_mean, pred_interval=pred_interval,
    )


def _select_batch(
    score: torch.Tensor,
    X_cand_scaled: torch.Tensor,
    X_eval_scaled: torch.Tensor,
    batch_size: int,
) -> list[int]:
    """Select batch_size distinct candidate indices with maximin tie-breaking & diversity."""
    chosen: list[int] = []
    taken = X_eval_scaled
    work = score.clone()
    for _ in range(batch_size):
        min_d = torch.cdist(X_cand_scaled, taken).min(dim=1).values
        masked = torch.where(min_d > 1e-6, work, torch.full_like(work, -math.inf))
        best_val = masked.max()
        if not torch.isfinite(best_val):
            idx = int(min_d.argmax().item())
        else:
            tied = torch.nonzero(masked >= best_val - 1e-12, as_tuple=False).squeeze(-1)
            idx = int(tied[int(min_d[tied].argmax().item())].item())
        chosen.append(idx)
        pt = X_cand_scaled[idx : idx + 1]
        taken = torch.cat([taken, pt], dim=0)
        if len(chosen) < batch_size:
            d2 = ((X_cand_scaled - pt) ** 2).sum(dim=1)
            work = work * (1.0 - torch.exp(-0.5 * d2 / (0.15**2)))
    return chosen


def run_surrogate_sizing(
    exact_eval: Callable[[float, float, float], dict],
    bounds: list[tuple[float, float]] | tuple[tuple[float, float], ...],
    n_init: int = 8,
    n_rounds: int = 16,
    batch_size: int = 1,
    n_candidates: int = 1024,
    alpha: float = 0.10,
    seed: int = 0,
    eval_batch: Callable[[list[tuple[float, float, float]]], list[dict]] | None = None,
) -> dict:
    """Explore continuous (W/S, A, P) space with KernelFeasibility + MAP GP + cEI acquisition."""
    clean_bounds = [(float(lo), float(hi)) for lo, hi in bounds]
    if len(clean_bounds) != 3 or any(lo >= hi for lo, hi in clean_bounds):
        raise ValueError(f"Expected 3 valid (lo, hi) bounds, got {bounds}")
    if n_init < 1 or n_rounds < 0 or batch_size < 1 or n_candidates < batch_size:
        raise ValueError("Invalid budget parameters for surrogate sizing")

    history: list[dict] = []
    init_pts = [(float(ws), float(ar), float(p_hp)) for ws, ar, p_hp in _sobol_samples(clean_bounds, n_init, seed=seed)]
    if eval_batch is not None:
        for (ws, ar, p_hp), res in zip(init_pts, eval_batch(init_pts)):
            history.append(_wrap_record(res, ws, ar, p_hp, round_idx=0))
    else:
        for ws, ar, p_hp in init_pts:
            history.append(_evaluate_record(exact_eval, ws, ar, p_hp, round_idx=0))

    for r in range(1, n_rounds + 1):
        X_all = [[rec["ws"], rec["ar"], rec["power_hp"]] for rec in history]
        X_scaled = scale_inputs(X_all, clean_bounds)
        feas_list = [
            bool(rec["feasible"] and rec["objective"] is not None and math.isfinite(rec["objective"]))
            for rec in history
        ]
        n_feas = sum(feas_list)

        X_cand = _sobol_samples(clean_bounds, n_candidates, seed=seed + r)
        X_cand_scaled = scale_inputs(X_cand, clean_bounds)

        if n_feas == 0:
            p_feas = torch.zeros(n_candidates, dtype=DT)
        elif n_feas == len(history):
            p_feas = torch.ones(n_candidates, dtype=DT)
        else:
            kf = KernelFeasibility(lengthscale=0.6, lam=1e-3).fit(
                X_scaled, torch.tensor(feas_list, dtype=DT)
            )
            with torch.no_grad():
                p_feas = kf.predict(X_cand_scaled)

        pred_mean_t = pred_lo_t = pred_hi_t = None
        if n_feas >= MIN_FEAS_FOR_GP:
            mask_t = torch.tensor(feas_list, dtype=torch.bool)
            y_feas = torch.tensor(
                [rec["objective"] for rec, ok in zip(history, feas_list) if ok], dtype=DT
            )
            stdzr = Standardizer().fit(y_feas)
            gp = GP.map_default().fit(X_scaled[mask_t], stdzr.transform(y_feas))
            cal = ConformalCalibrator().fit_loo(gp)
            mean_z, var_f_z = gp.predict(X_cand_scaled, noise=False)
            var_y_z = var_f_z + gp.noise_var()
            lo_z, hi_z = cal.interval(mean_z, var_y_z, alpha=alpha)
            pred_mean_t = stdzr.inverse(mean_z)
            pred_lo_t, pred_hi_t = stdzr.inverse(lo_z), stdzr.inverse(hi_z)
            y_best_z = float(stdzr.transform(y_feas).min().item())
            ei = _expected_improvement(mean_z, torch.sqrt(var_f_z.clamp(min=1e-12)), y_best_z)
            acq = p_feas * ei
        elif 0 < n_feas < len(history):
            acq = p_feas
        else:
            acq = torch.cdist(X_cand_scaled, X_scaled).min(dim=1).values

        idxs = _select_batch(acq, X_cand_scaled, X_scaled, batch_size)
        batch_meta = []
        for idx in idxs:
            ws, ar, p_hp = float(X_cand[idx][0]), float(X_cand[idx][1]), float(X_cand[idx][2])
            p_val = float(p_feas[idx].item())
            m_val = float(pred_mean_t[idx].item()) if pred_mean_t is not None else None
            iv_val = (
                (float(pred_lo_t[idx].item()), float(pred_hi_t[idx].item()))
                if pred_lo_t is not None and pred_hi_t is not None
                else None
            )
            batch_meta.append((ws, ar, p_hp, p_val, m_val, iv_val))

        if eval_batch is not None:
            results = eval_batch([(m[0], m[1], m[2]) for m in batch_meta])
            for (ws, ar, p_hp, p_val, m_val, iv_val), res in zip(batch_meta, results):
                history.append(
                    _wrap_record(
                        res, ws, ar, p_hp, round_idx=r,
                        pred_p_feas=p_val, pred_mean=m_val, pred_interval=iv_val,
                    )
                )
        else:
            for ws, ar, p_hp, p_val, m_val, iv_val in batch_meta:
                history.append(
                    _evaluate_record(
                        exact_eval, ws, ar, p_hp, round_idx=r,
                        pred_p_feas=p_val, pred_mean=m_val, pred_interval=iv_val,
                    )
                )

    feasible_runs = [
        rec for rec in history
        if rec["feasible"] and rec["objective"] is not None and math.isfinite(rec["objective"])
    ]
    best_exact = min(feasible_runs, key=lambda rec: rec["objective"]) if feasible_runs else None
    return {
        "best_exact": best_exact,
        "history": history,
        "n_evals": len(history),
        "n_feasible": len(feasible_runs),
        "seed": seed,
        "bounds": clean_bounds,
    }


def make_stage1_evaluator(
    ledger_path=None,
    concept: str = "pusher",
) -> Callable[[float, float, float], dict]:
    """Build an exact Stage 1 (W/S, A, P) evaluator using conceptual.uav & photo-scaled engine."""
    from conceptual import stage1, uav
    from measurement import robust_sizing as rs

    ledger_vals, _ = uav.load_ledger(ledger_path)
    base_eng = rs.as_is_engine()
    raw_eng = stage1.engine_options(stage1.CHOSEN_ENGINE)[1][stage1.CHOSEN_ENGINE]

    def exact_eval(ws: float, ar: float, power_hp: float) -> dict:
        ws_f, ar_f, p_f = float(ws), float(ar), float(power_hp)
        eng = base_eng if abs(p_f - base_eng["bhp"]) < 1e-9 else rs.photo_scaled(base_eng, p_f)
        try:
            d = uav.evaluate(concept, ws_f, ar_f, ledger_vals, engine=eng)
            lay = uav.layout(d, ledger_vals)
            per = uav.performance(d, ledger_vals)
            fv = uav.fuel_volume_check(d, ledger_vals)
            comp = stage1.compliance(d, d["ledger_used"], lay, per, *fv, raw_eng)
            failed = [c["requirement"] for c in comp if c["met"] is False]
            feasible = bool(d.get("power_ok", True)) and not failed
            return {
                "feasible": feasible,
                "objective": float(d["W0"]) if feasible else math.inf,
                "W0_lb": float(d["W0"]),
                "failed": failed,
            }
        except ValueError as exc:
            return {"feasible": False, "objective": math.inf, "error": str(exc)}

    return exact_eval
