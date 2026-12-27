"""Two-level (multi-fidelity) GP, linear autoregressive form (Kennedy and O'Hagan 2000). Task 9.

    y_H(x) = rho * y_L(x) + d(x)

y_L is the cheap model (Euler + Eckert), y_H the expensive one (laminar Navier-Stokes). One GP is
fitted to all low-fidelity runs; a second GP is fitted to the discrepancy d at the high-fidelity
runs. The design is nested: every high-fidelity point also has a low-fidelity run, so y_L at the
high-fidelity points is observed, not predicted.

rho in two steps, both plain least squares:
  1. ordinary least squares of y_H on (y_L, 1) at the high-fidelity points; fit the GP to d;
  2. generalized least squares with that GP's covariance K: [rho, c] = (A' K^-1 A)^-1 A' K^-1 y_H,
     A = [y_L, 1]; refit the GP to the new d.
Both levels are standardized with one scale, that of the low-fidelity data, so rho is near 1 when
the two agree and the low-level GP does not depend on which high-fidelity runs are used.

Prediction at new points: mean rho m_L + m_d, variance rho^2 v_L + v_d (independent levels), plus
the discrepancy GP's noise variance when predicting a new run (noise=True) and optionally GLS
parameter uncertainty Var(rho) * m_L^2 (include_rho_var=True, Track 3).
"""
import torch

from surrogate.gp import DT, GP, Standardizer


class TwoLevelGP:
    def fit(self, XL, yL, XH, yH, yL_at_H, low=None, obs_noise_H=None, gp_kwargs=None):
        """XL, yL: all low-fidelity runs. XH, yH: high-fidelity runs. yL_at_H: the low-fidelity
        value at each high-fidelity point (nested design). low: optionally the .low GP of an earlier
        TwoLevelGP fitted with the same XL, yL (it is the same fit; saves refitting the large level).
        obs_noise_H: optional per-point observation variance on yH in original units.
        gp_kwargs: optional keyword arguments forwarded to GP() (e.g. MAP priors).
        """
        kw = dict(gp_kwargs or {})
        XL, XH = torch.as_tensor(XL, dtype=DT), torch.as_tensor(XH, dtype=DT)
        self.st = Standardizer().fit(yL)                       # one scale for both levels
        zL, zH, zLH = self.st.transform(yL), self.st.transform(yH), self.st.transform(yL_at_H)
        obs_z = None
        if obs_noise_H is not None:
            obs_z = torch.as_tensor(obs_noise_H, dtype=DT) / (self.st.std ** 2)
        self.low = low if low is not None else GP(**kw).fit(XL, zL)

        A = torch.stack([zLH, torch.ones_like(zLH)], 1)       # columns: y_L, constant
        beta = torch.linalg.lstsq(A, zH.unsqueeze(1)).solution.squeeze(1)     # step 1: OLS
        self.d = GP(**kw).fit(XH, zH - beta[0] * zLH, obs_noise=obs_z)
        L = self.d.L                                           # Cholesky of the GP's K (noise included)
        KiA = torch.cholesky_solve(A, L)
        gram = A.T @ KiA
        beta = torch.linalg.solve(gram, KiA.T @ zH)            # step 2: GLS
        self.rho = float(beta[0])
        self.rho_var = float(torch.linalg.inv(gram)[0, 0].clamp(min=0.0))
        self.d = GP(**kw).fit(XH, zH - self.rho * zLH, obs_noise=obs_z)
        return self

    def predict(self, Xs, noise=False, include_rho_var=False):
        """Mean and variance of y_H at Xs, in original units (noise=True adds the discrepancy GP's
        fitted noise variance; include_rho_var=True adds GLS parameter uncertainty Var(rho)*m_L^2)."""
        mL, vL = self.low.predict(Xs)
        md, vd = self.d.predict(Xs, noise=noise)
        var_z = self.rho**2 * vL + vd
        if include_rho_var:
            var_z = var_z + self.rho_var * (mL ** 2)
        return self.st.inverse(self.rho * mL + md), self.st.inverse_var(var_z)
