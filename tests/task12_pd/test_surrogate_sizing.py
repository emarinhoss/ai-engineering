"""Deterministic unit tests for prelim/surrogate_sizing.py (Spec 001-pipeline-hardening FR-4.2)."""

import math

import numpy as np
import pytest

from prelim.surrogate_sizing import make_stage1_evaluator, run_surrogate_sizing

BOUNDS = [(10.0, 20.0), (6.0, 12.0), (420.0, 620.0)]


def _aircraft_cliff_eval(ws: float, ar: float, power_hp: float) -> dict:
    """Synthetic 3D (W/S, A, P) sizing model with a nonlinear 480-550 shp power cliff."""
    p_cliff = (
        485.0
        + 1.2 * (ws - 13.5) ** 2
        + 3.0 * (ar - 8.5) ** 2
        + 8.0 * math.sin(0.6 * (ws - 12.0))
    )
    feasible = (power_hp >= p_cliff) and (ws <= 17.5) and (ar <= 10.8)
    if not feasible:
        return {"feasible": False, "objective": math.inf}
    w0 = 2950.0 + 2.0 * (power_hp - 450.0) + 20.0 * (ws - 14.0) ** 2 + 25.0 * (ar - 8.5) ** 2
    return {"feasible": True, "objective": w0}


def _true_optimum_estimate() -> float:
    ws_grid = np.linspace(10.0, 17.5, 61)
    ar_grid = np.linspace(6.0, 10.8, 49)
    best = math.inf
    for ws in ws_grid:
        for ar in ar_grid:
            p_cliff = (
                485.0
                + 1.2 * (ws - 13.5) ** 2
                + 3.0 * (ar - 8.5) ** 2
                + 8.0 * math.sin(0.6 * (ws - 12.0))
            )
            res = _aircraft_cliff_eval(float(ws), float(ar), float(p_cliff) + 1e-6)
            if res["feasible"] and res["objective"] < best:
                best = res["objective"]
    return best


def test_finds_near_optimal_feasible_design():
    res = run_surrogate_sizing(
        _aircraft_cliff_eval,
        BOUNDS,
        n_init=8,
        n_rounds=14,
        n_candidates=1024,
        seed=0,
    )
    assert res["n_evals"] == 22
    assert res["n_feasible"] >= 4
    best = res["best_exact"]
    assert best is not None
    assert best["feasible"] is True
    # 450 shp is strictly below the power cliff everywhere
    assert best["power_hp"] > 450.0

    true_opt = _true_optimum_estimate()
    assert best["objective"] <= true_opt + 25.0


def test_beats_random_search_same_budget():
    n_init, n_rounds = 6, 12
    budget = n_init + n_rounds
    surrogate_objs = []
    random_objs = []

    for seed in (1, 2):
        s_res = run_surrogate_sizing(
            _aircraft_cliff_eval,
            BOUNDS,
            n_init=n_init,
            n_rounds=n_rounds,
            n_candidates=512,
            seed=seed,
        )
        assert s_res["best_exact"] is not None
        surrogate_objs.append(s_res["best_exact"]["objective"])

        rng = np.random.default_rng(100 + seed)
        best_rand = math.inf
        for _ in range(budget):
            ws = float(rng.uniform(*BOUNDS[0]))
            ar = float(rng.uniform(*BOUNDS[1]))
            p_hp = float(rng.uniform(*BOUNDS[2]))
            ev = _aircraft_cliff_eval(ws, ar, p_hp)
            if ev["feasible"] and ev["objective"] < best_rand:
                best_rand = ev["objective"]
        random_objs.append(best_rand)

    assert np.mean(surrogate_objs) < np.mean(random_objs)


def test_zero_feasible_bootstrap_regime():
    def narrow_island_eval(ws: float, ar: float, power_hp: float) -> dict:
        p_req = 555.0 + 1.0 * (ws - 17.0) ** 2 + 2.5 * (ar - 9.5) ** 2
        if not (ws >= 14.5 and ar >= 7.5 and power_hp >= p_req):
            return {"feasible": False, "objective": None}
        return {
            "feasible": True,
            "objective": 3100.0 + 1.5 * (power_hp - 550.0) + 15.0 * (ws - 17.0) ** 2,
        }

    n_init = 4
    res = run_surrogate_sizing(
        narrow_island_eval,
        BOUNDS,
        n_init=n_init,
        n_rounds=18,
        n_candidates=512,
        seed=0,
    )
    init_rows = res["history"][:n_init]
    assert all(not r["feasible"] for r in init_rows), "Test requires 0 initial feasible points"
    assert all(r["predicted_p_feas"] is None and r["predicted_mean"] is None for r in init_rows)

    # First active round sees 0 feasible points -> constant p_feas=0.0, maximin exploration
    first_active = res["history"][n_init]
    assert first_active["round"] == 1
    assert first_active["predicted_p_feas"] == 0.0
    assert first_active["predicted_mean"] is None
    assert first_active["predicted_interval"] is None

    # Transitions cleanly to GP + ConformalCalibrator once >= 4 feasible points exist
    assert res["n_feasible"] >= 4
    assert res["best_exact"] is not None and res["best_exact"]["feasible"] is True
    gp_rows = [r for r in res["history"] if r["predicted_mean"] is not None]
    assert len(gp_rows) >= 1
    for r in gp_rows:
        lo, hi = r["predicted_interval"]
        assert lo <= r["predicted_mean"] <= hi


def test_constitution_article_ii_exact_verification():
    evaluated_calls: list[tuple[float, float, float, bool, float]] = []

    def spied_eval(ws: float, ar: float, power_hp: float) -> dict:
        out = _aircraft_cliff_eval(ws, ar, power_hp)
        evaluated_calls.append((ws, ar, power_hp, out["feasible"], out["objective"]))
        return out

    res = run_surrogate_sizing(
        spied_eval,
        BOUNDS,
        n_init=6,
        n_rounds=8,
        n_candidates=256,
        seed=7,
    )
    assert res["n_evals"] == len(res["history"]) == len(evaluated_calls)
    best = res["best_exact"]
    assert best is not None
    assert best in res["history"]
    verified = _aircraft_cliff_eval(best["ws"], best["ar"], best["power_hp"])
    assert verified["feasible"] is True
    assert best["objective"] == pytest.approx(verified["objective"])

    # All-infeasible evaluator must never hallucinate a feasible design from surrogate predictions
    infeasible_res = run_surrogate_sizing(
        lambda ws, ar, p: {"feasible": False, "objective": math.inf},
        BOUNDS,
        n_init=4,
        n_rounds=4,
        n_candidates=128,
        seed=0,
    )
    assert infeasible_res["best_exact"] is None
    assert infeasible_res["n_feasible"] == 0
    assert infeasible_res["n_evals"] == 8


def test_batch_size_determinism_and_validation():
    res_a = run_surrogate_sizing(
        _aircraft_cliff_eval,
        BOUNDS,
        n_init=6,
        n_rounds=4,
        batch_size=2,
        n_candidates=256,
        seed=42,
    )
    res_b = run_surrogate_sizing(
        _aircraft_cliff_eval,
        BOUNDS,
        n_init=6,
        n_rounds=4,
        batch_size=2,
        n_candidates=256,
        seed=42,
    )
    assert res_a["n_evals"] == 6 + 4 * 2
    coords = {(round(r["ws"], 9), round(r["ar"], 9), round(r["power_hp"], 9)) for r in res_a["history"]}
    assert len(coords) == res_a["n_evals"]
    assert res_a["best_exact"] == res_b["best_exact"]
    assert res_a["history"] == res_b["history"]

    with pytest.raises(ValueError):
        run_surrogate_sizing(_aircraft_cliff_eval, [(10.0, 10.0), BOUNDS[1], BOUNDS[2]])
    with pytest.raises(ValueError):
        run_surrogate_sizing(_aircraft_cliff_eval, BOUNDS, n_init=0)


def test_make_stage1_evaluator_returns_callable():
    evaluator = make_stage1_evaluator()
    assert callable(evaluator)
