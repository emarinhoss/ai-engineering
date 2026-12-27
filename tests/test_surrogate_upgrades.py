"""Track 3 tests: MAP priors, heteroscedastic GP, closed-form LOO & conformal calibration,
TwoLevelGP upgrades, KernelFeasibility, and margin_feasibility.
"""
import math

import numpy as np
import pytest
import torch
from scipy.stats import norm

from surrogate.feasibility import Feasibility, KernelFeasibility, margin_feasibility
from surrogate.gp import DT, GP, JITTER, ConformalCalibrator, Standardizer, drift_to_obs_var
from surrogate.mf_gp import TwoLevelGP


def test_map_priors_legacy_parity_and_penalty():
    X = torch.linspace(0, 1, 8, dtype=DT)[:, None].repeat(1, 3)
    y = torch.sin(3.0 * X[:, 0])

    gp_mle = GP()
    gp_mle.X, gp_mle.y = X, y
    theta_single = torch.tensor([2.5, -3.0, 4.0, 0.1, -1.0, 0.2], dtype=DT)
    theta_batch = torch.stack([theta_single, torch.zeros_like(theta_single)])
    assert float(gp_mle.log_prior(theta_single)) == 0.0
    assert torch.all(gp_mle.log_prior(theta_batch) == 0.0)

    gp_map = GP.map_default()
    gp_map.X, gp_map.y = X, y
    theta_at_mean = torch.tensor([0.0, 0.0, 0.0, 0.5, -6.0, 0.0], dtype=DT)
    theta_far_ls = torch.tensor([4.0, -4.0, 0.0, 0.5, -6.0, 0.0], dtype=DT)
    assert float(gp_map.log_prior(theta_at_mean)) == 0.0
    assert float(gp_map.log_prior(theta_far_ls)) < -10.0


def test_map_default_fits_6d_small_n_without_collapsing_lengthscales():
    g = torch.Generator().manual_seed(42)
    n, d = 18, 6
    X = torch.rand((n, d), generator=g, dtype=DT)
    y_raw = torch.sin(2.0 * X[:, 0]) + 0.5 * torch.cos(2.0 * X[:, 1]) + 0.3 * X[:, 2] * X[:, 3]
    st = Standardizer().fit(y_raw)
    gp = GP.map_default().fit(X, st.transform(y_raw))

    ls = torch.exp(gp.theta[:d])
    assert torch.all(torch.isfinite(ls))
    assert (ls > 0.2).all() and (ls < 50.0).all()

    Xt = torch.rand((50, d), generator=g, dtype=DT)
    yt = torch.sin(2.0 * Xt[:, 0]) + 0.5 * torch.cos(2.0 * Xt[:, 1]) + 0.3 * Xt[:, 2] * Xt[:, 3]
    mean, var = gp.predict(Xt)
    pred = st.inverse(mean)
    rmse = torch.sqrt(((pred - yt) ** 2).mean())
    assert torch.all(torch.isfinite(pred))
    assert (var > 0).all()
    assert rmse < 0.35


def test_drift_to_obs_var_and_heteroscedastic_downweighting():
    # Direct checks on drift_to_obs_var helper
    v_log = drift_to_obs_var([-1.0, 0.0, 10.0], y_std=2.0, scale=0.5)
    assert float(v_log[0]) == 0.0 and float(v_log[1]) == 0.0
    assert math.isclose(float(v_log[2]), (0.5 * 0.10 / 2.0) ** 2, rel_tol=1e-12)

    v_lin = drift_to_obs_var([10.0], y_std=2.0, scale=0.5, y_abs=[-4.0])
    assert math.isclose(float(v_lin[0]), (0.5 * 0.10 * 4.0 / 2.0) ** 2, rel_tol=1e-12)

    # Corrupt 2 of 20 points on a smooth 1D sine curve
    x = torch.linspace(0.0, 1.0, 20, dtype=DT)[:, None]
    y_clean = torch.sin(2.0 * math.pi * x[:, 0])
    y_corrupt = y_clean.clone()
    bad_idx = [5, 14]
    y_corrupt[bad_idx[0]] += 3.0
    y_corrupt[bad_idx[1]] -= 3.5

    st = Standardizer().fit(y_corrupt)
    z = st.transform(y_corrupt)

    drift_pct = torch.full((20,), 0.01, dtype=DT)
    drift_pct[bad_idx] = 500.0
    obs_var = drift_to_obs_var(drift_pct, y_std=st.std, scale=1.0)

    gp_homo = GP.map_default().fit(x, z)
    gp_het = GP.map_default().fit(x, z, obs_noise=obs_var)

    xs = torch.linspace(0.02, 0.98, 200, dtype=DT)[:, None]
    y_true = torch.sin(2.0 * math.pi * xs[:, 0])
    rmse_homo = torch.sqrt(((st.inverse(gp_homo.predict(xs)[0]) - y_true) ** 2).mean())
    rmse_het = torch.sqrt(((st.inverse(gp_het.predict(xs)[0]) - y_true) ** 2).mean())

    assert rmse_het < 0.15
    assert rmse_het < 0.35 * rmse_homo


def test_obs_noise_validation_errors():
    X = torch.linspace(0, 1, 6, dtype=DT)[:, None]
    y = torch.sin(X[:, 0])

    with pytest.raises(ValueError, match="obs_noise shape"):
        GP().fit(X, y, obs_noise=torch.ones(5, dtype=DT))

    with pytest.raises(ValueError, match="obs_noise shape"):
        GP().fit(X, y, obs_noise=torch.ones((6, 1), dtype=DT))

    with pytest.raises(ValueError, match="non-negative"):
        GP().fit(X, y, obs_noise=torch.tensor([0.1, 0.0, -1e-4, 0.0, 0.0, 0.0], dtype=DT))


def test_closed_form_loo_matches_explicit_refit():
    g = torch.Generator().manual_seed(7)
    n, d = 12, 3
    X = torch.rand((n, d), generator=g, dtype=DT)
    y = torch.sin(3.0 * X[:, 0]) + 0.4 * X[:, 1] ** 2 - 0.2 * X[:, 2]
    obs_noise = 0.01 + 0.05 * torch.rand(n, generator=g, dtype=DT)

    gp = GP.map_default().fit(X, y, obs_noise=obs_noise)
    loo_mean, loo_var = gp.loo_predictions()

    c = gp.theta[-1]
    sf2 = torch.exp(gp.theta[d])
    s2 = gp.noise_var() + JITTER

    ref_means = torch.empty(n, dtype=DT)
    ref_vars = torch.empty(n, dtype=DT)
    for i in range(n):
        mask = torch.arange(n) != i
        Xi, yi, obsi = X[mask], y[mask], obs_noise[mask]
        K = gp.kernel(Xi, Xi, gp.theta) + s2 * torch.eye(n - 1, dtype=DT) + torch.diag(obsi)
        L = torch.linalg.cholesky(K)
        alpha = torch.cholesky_solve((yi - c).unsqueeze(1), L)
        ks = gp.kernel(X[i : i + 1], Xi, gp.theta)
        ref_means[i] = c + (ks @ alpha).squeeze()
        V = torch.linalg.solve_triangular(L, ks.T, upper=False)
        ref_vars[i] = sf2 + s2 + obs_noise[i] - (V**2).sum(0).squeeze()

    assert torch.abs(loo_mean - ref_means).max() < 1e-8
    assert torch.abs(loo_var - ref_vars).max() < 1e-8


def test_conformal_calibrator_improves_6d_coverage():
    g = torch.Generator().manual_seed(11)
    n_train, n_test, d = 32, 300, 6

    def f(X):
        return (
            torch.sin(2.5 * X[:, 0])
            + 0.6 * torch.cos(2.0 * X[:, 1])
            + 0.4 * (X[:, 2] - 0.5) ** 2
            + 0.3 * X[:, 3] * X[:, 4]
            + 0.2 * X[:, 5]
        )

    X_train = torch.rand((n_train, d), generator=g, dtype=DT)
    y_train_raw = f(X_train) + 0.1 * torch.randn(n_train, generator=g, dtype=DT)
    st = Standardizer().fit(y_train_raw)
    gp = GP.map_default().fit(X_train, st.transform(y_train_raw))

    X_test = torch.rand((n_test, d), generator=g, dtype=DT)
    y_test_raw = f(X_test) + 0.1 * torch.randn(n_test, generator=g, dtype=DT)
    y_test_z = st.transform(y_test_raw)

    mean_z, var_z = gp.predict(X_test, noise=True)
    sd_z = torch.sqrt(var_z)
    raw_cov = float(
        ((y_test_z >= mean_z - 1.645 * sd_z) & (y_test_z <= mean_z + 1.645 * sd_z)).to(DT).mean()
    )

    cal = ConformalCalibrator().fit_loo(gp)
    lo_z, hi_z = cal.interval(mean_z, var_z, alpha=0.10)
    cal_cov = float(((y_test_z >= lo_z) & (y_test_z <= hi_z)).to(DT).mean())

    assert raw_cov < 0.80
    assert cal_cov >= 0.82
    assert abs(cal_cov - 0.90) < abs(raw_cov - 0.90)

    # API edge cases and fit_residuals check
    cal_res = ConformalCalibrator().fit_residuals(
        [0.0, 1.0, -2.0, 0.5], [0.0, 0.0, 0.0, 0.0], [1.0, 1.0, 1.0, 1.0]
    )
    assert math.isclose(cal_res.quantile(alpha=0.10), 2.0, rel_tol=1e-12)
    with pytest.raises(ValueError, match="fitted"):
        ConformalCalibrator().quantile()
    with pytest.raises(ValueError, match="alpha"):
        cal.quantile(alpha=1.0)


def test_two_level_gp_rho_var_and_obs_noise_h():
    g = torch.Generator().manual_seed(19)

    def high(X):
        return torch.sin(5.0 * X[:, 0]) + 0.8 * X[:, 1] ** 2 + 0.3 * X[:, 0] * X[:, 1]

    def low(X):
        return 0.8 * high(X) - 0.15 * X[:, 1] + 0.25

    XL = torch.rand((80, 2), generator=g, dtype=DT)
    XH = XL[:12]
    Xt = torch.rand((150, 2), generator=g, dtype=DT)

    mf = TwoLevelGP().fit(XL, low(XL), XH, high(XH), low(XH), gp_kwargs={"prior_ls": (0.0, 1.0)})
    m_no, v_no = mf.predict(Xt, include_rho_var=False)
    m_yes, v_yes = mf.predict(Xt, include_rho_var=True)

    assert mf.rho_var > 0.0
    mL, _ = mf.low.predict(Xt)
    nonzero_mask = mL.abs() > 1e-3
    assert nonzero_mask.any()
    assert torch.allclose(m_no, m_yes)
    assert (v_yes[nonzero_mask] > v_no[nonzero_mask]).all()
    expected_delta = mf.st.inverse_var(mf.rho_var * (mL**2))
    assert torch.allclose(v_yes - v_no, expected_delta, atol=1e-12)

    # Corrupt 1 high-fidelity point and verify obs_noise_H down-weights it
    yH_corrupt = high(XH).clone()
    yH_corrupt[0] += 8.0
    obs_noise_H = torch.full((len(XH),), 1e-6, dtype=DT)
    obs_noise_H[0] = 100.0

    mf_unweighted = TwoLevelGP().fit(XL, low(XL), XH, yH_corrupt, low(XH), low=mf.low)
    mf_weighted = TwoLevelGP().fit(
        XL, low(XL), XH, yH_corrupt, low(XH), low=mf.low, obs_noise_H=obs_noise_H
    )

    yt = high(Xt)
    rmse_unweighted = torch.sqrt(((mf_unweighted.predict(Xt)[0] - yt) ** 2).mean())
    rmse_weighted = torch.sqrt(((mf_weighted.predict(Xt)[0] - yt) ** 2).mean())
    assert rmse_weighted < 0.35 * rmse_unweighted


def test_kernel_feasibility_beats_linear_on_circle():
    g = torch.Generator().manual_seed(23)
    F_train = torch.rand((250, 2), generator=g, dtype=DT)
    F_test = torch.rand((400, 2), generator=g, dtype=DT)

    def circle_label(F):
        r = torch.sqrt(((F - 0.5) ** 2).sum(dim=1))
        return (r < 0.35).to(DT)

    y_train = circle_label(F_train)
    y_test = circle_label(F_test)

    lin_acc = float(((Feasibility().fit(F_train, y_train).predict(F_test) > 0.5).to(DT) == y_test).to(DT).mean())
    ker_acc = float(((KernelFeasibility().fit(F_train, y_train).predict(F_test) > 0.5).to(DT) == y_test).to(DT).mean())

    assert 0.45 <= lin_acc <= 0.70
    assert ker_acc > 0.90


def test_margin_feasibility_matches_scipy_norm_cdf():
    # 1D single-constraint case
    m1 = torch.tensor([-0.5, 0.0, 0.4, 1.2], dtype=DT)
    v1 = torch.tensor([0.25, 0.09, 0.16, 0.04], dtype=DT)
    lim1 = 0.2
    got1 = margin_feasibility(m1, v1, limit=lim1)
    ref1 = torch.tensor(norm.cdf((lim1 - m1.numpy()) / np.sqrt(v1.numpy())), dtype=DT)
    assert got1.shape == (4,)
    assert torch.allclose(got1, ref1, atol=1e-12)

    # 2D multi-constraint case with vector limits
    m2 = torch.tensor([[-0.2, 0.1], [0.5, -0.3], [0.0, 0.0]], dtype=DT)
    v2 = torch.tensor([[0.04, 0.25], [0.16, 0.09], [1.0, 0.64]], dtype=DT)
    lim2 = torch.tensor([0.1, 0.2], dtype=DT)
    got2 = margin_feasibility(m2, v2, limit=lim2)
    ref2_np = np.prod(norm.cdf((lim2.numpy() - m2.numpy()) / np.sqrt(v2.numpy())), axis=-1)
    ref2 = torch.tensor(ref2_np, dtype=DT)
    assert got2.shape == (3,)
    assert torch.allclose(got2, ref2, atol=1e-12)
