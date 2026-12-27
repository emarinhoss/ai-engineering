"""Tests for ellipsoidal and budgeted info-gap uncertainty sets (Track 4, FR-4.1)."""
import math

import numpy as np
import pytest

from measurement import info_gap_sets as igs


def _make_vars(n=8):
    return [
        {"name": f"x{i}", "nominal": 1.0, "w_lower": 0.1, "w_upper": 0.1,
         "clip_lo": 0.0, "clip_hi": 2.0}
        for i in range(n)
    ]


def test_projections_satisfy_set_constraints():
    rng = np.random.default_rng(0)
    h = 1.2
    for _ in range(25):
        u = rng.normal(0.0, 3.0, size=10)
        ub = igs.project_box(u, h)
        assert igs.in_set(ub, h, "box")
        ug = igs.project_budgeted(u, h, gamma=3.5)
        assert igs.in_set(ug, h, "budgeted", gamma=3.5)
        ue = igs.project_ellipsoid(u, h, radius_scale=1.5)
        assert igs.in_set(ue, h, "ellipsoid", radius_scale=1.5)


def test_exact_analytic_horizons_on_linear_model():
    # f(theta) = sum_k c_k * (theta_k - 1.0) / 0.1 = sum_k c_k * u_k, limit = 1.0.
    # For box:       max = h * sum(|c_k|)  -> h_hat = 1 / sum(|c_k|)
    # For ellipsoid: max = r * h * ||c||_2 -> h_hat = 1 / (r * ||c||_2) (when r=1)
    # For budgeted:  max = h * (sum of top Gamma |c_k|)
    weights = np.array([1.0, 0.8, 0.6, 0.4, 0.2, 0.1])
    variables = _make_vars(len(weights))

    def score(th):
        u = np.array([(th[f"x{i}"] - 1.0) / 0.1 for i in range(len(weights))])
        return float(weights @ u), None

    res = igs.compare_sets(score, limit=1.0, variables=variables,
                           gamma_values=(2.0, 4.0), radius_scales=(1.0,),
                           h_max=3.0, h_tol=1e-4, n_random=16, seed=7)

    expected_box = 1.0 / float(weights.sum())
    expected_g4 = 1.0 / float(weights[:4].sum())
    expected_g2 = 1.0 / float(weights[:2].sum())
    expected_l2 = 1.0 / float(np.linalg.norm(weights))

    assert res["box"]["h_hat"] == pytest.approx(expected_box, abs=2e-3)
    assert res["budgeted_gamma_4"]["h_hat"] == pytest.approx(expected_g4, abs=2e-3)
    assert res["budgeted_gamma_2"]["h_hat"] == pytest.approx(expected_g2, abs=2e-3)
    assert res["ellipsoid_r_1"]["h_hat"] == pytest.approx(expected_l2, abs=2e-3)

    # Monotonicity: tighter uncertainty sets yield strictly larger robustness horizons.
    assert res["box"]["h_hat"] < res["budgeted_gamma_4"]["h_hat"] < res["budgeted_gamma_2"]["h_hat"]
    assert res["box"]["h_hat"] < res["ellipsoid_r_1"]["h_hat"]


def test_nominal_failure_returns_zero_horizon():
    variables = _make_vars(4)
    res = igs.robustness_horizon(lambda th: (5.0, "always fails"), limit=1.0,
                                 variables=variables, geometry="budgeted", gamma=2.0)
    assert res["h_hat"] == 0.0
    assert res["status"] == "nominal_fails"


def test_budgeted_horizon_equals_box_when_gamma_ge_dim():
    weights = np.array([0.5, 0.4, 0.3, 0.2])
    variables = _make_vars(len(weights))

    def score(th):
        u = np.array([(th[f"x{i}"] - 1.0) / 0.1 for i in range(len(weights))])
        return float(weights @ u + 0.05 * (u @ u)), None

    box = igs.robustness_horizon(score, 0.8, variables, geometry="box", h_tol=5e-4, seed=1)
    bud = igs.robustness_horizon(score, 0.8, variables, geometry="budgeted",
                                 gamma=float(len(weights)), h_tol=5e-4, seed=1)
    assert math.isclose(box["h_hat"], bud["h_hat"], abs_tol=2e-3)


def test_invalid_geometry_raises():
    with pytest.raises(ValueError, match="geometry"):
        igs.robustness_horizon(lambda th: (0.0, None), 1.0, _make_vars(2), geometry="l3")
