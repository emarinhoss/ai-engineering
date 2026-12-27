"""Exact Gaussian process regression in pure torch (float64).

Model: y = c + f(x) + noise, f ~ GP(0, k), k = Matern-5/2 with ARD lengthscales and signal
variance. Inputs must already be scaled to [0, 1]^d (scale_inputs); outputs should be
standardised (Standardizer). Hyperparameters live in one vector in log space:
theta = [log lengthscale_1..d, log signal variance, log noise variance, mean c].
Kernel and likelihood also accept a batch theta of shape (B, d+3): fit() uses that to run its
3 restarts together (same arithmetic as 3 separate runs, 3x fewer torch calls).

Extensions (Spec 001-pipeline-hardening, Track 3):
  - Optional Gaussian MAP priors on log lengthscales and log noise variance (prior_ls, prior_noise;
    defaults None preserve exact legacy Type-II MLE).
  - Optional per-point heteroscedastic observation variance (obs_noise in fit()) for down-weighting
    high-drift CFD runs (helper: drift_to_obs_var).
  - Closed-form GP leave-one-out predictions (loo_predictions) and finite-sample conformal interval
    calibration (ConformalCalibrator).
"""
import math

import torch

torch.set_num_threads(1)   # matrices are tiny; with 4 threads torch was 30x slower here

DT = torch.float64
NOISE_FLOOR = 1e-6   # added to the noise variance, in standardised units
JITTER = 1e-8        # added to the diagonal before every Cholesky
SQRT5 = math.sqrt(5.0)


def scale_inputs(X, bounds):
    """Map X (n, d) to [0, 1]^d. bounds = [(lo_1, hi_1), ..., (lo_d, hi_d)]."""
    X = torch.as_tensor(X, dtype=DT)
    b = torch.as_tensor(bounds, dtype=DT)
    return (X - b[:, 0]) / (b[:, 1] - b[:, 0])


def drift_to_obs_var(drift_pct, y_std, scale=0.5, y_abs=None):
    """Convert recorded solver convergence drift (%) into standardised observation variance.

    When y_abs is provided (linear objective), observation std is scale * (drift_pct / 100) * |y_abs|
    divided by y_std. When y_abs is None (e.g. log-transformed objective), relative drift maps
    directly to absolute scale: scale * (drift_pct / 100) / y_std.
    """
    drift = torch.as_tensor(drift_pct, dtype=DT).clamp(min=0.0) / 100.0
    std = scale * drift
    if y_abs is not None:
        std = std * torch.as_tensor(y_abs, dtype=DT).abs()
    denom = torch.as_tensor(y_std, dtype=DT).clamp(min=1e-12)
    return (std / denom) ** 2


class Standardizer:
    """z = (y - mean) / std, with the matching inverse for means and for variances."""

    def fit(self, y):
        y = torch.as_tensor(y, dtype=DT)
        self.mean = y.mean()
        std = y.std(unbiased=False)
        self.std = std if std > 0 else torch.ones((), dtype=DT)   # constant data: keep scale 1
        return self

    def transform(self, y):
        return (torch.as_tensor(y, dtype=DT) - self.mean) / self.std

    def inverse(self, z):          # standardised mean -> original units
        return z * self.std + self.mean

    def inverse_var(self, v):      # standardised variance -> original units (scale only)
        return v * self.std**2


class GP:
    def __init__(self, restarts=(-1.0, 0.0, 1.0), steps=300, lr=0.05,
                 prior_ls=None, prior_noise=None):
        self.restarts, self.steps, self.lr = restarts, steps, lr
        self.prior_ls = prior_ls          # optional (mean, std) Gaussian prior on each log_ls
        self.prior_noise = prior_noise    # optional (mean, std) Gaussian prior on log_noise_var
        self.obs_noise = None

    @classmethod
    def map_default(cls, restarts=(-1.0, 0.0, 1.0), steps=300, lr=0.05):
        """Weakly informative MAP priors for [0, 1]^d inputs and standardised outputs."""
        return cls(restarts=restarts, steps=steps, lr=lr,
                   prior_ls=(0.0, 1.0), prior_noise=(-6.0, 2.0))

    def kernel(self, A, B, theta):
        """Matern-5/2: sf2 (1 + sqrt5 r + 5 r^2 / 3) exp(-sqrt5 r), r = ARD-scaled distance."""
        d = A.shape[1]
        diff = (A[:, None, :] - B[None, :, :]) / torch.exp(theta[..., None, None, :d])
        r = torch.sqrt((diff**2).sum(-1).clamp(min=1e-12))   # clamp: sqrt has no gradient at 0
        sf2 = torch.exp(theta[..., d, None, None])
        return sf2 * (1 + SQRT5 * r + 5.0 / 3.0 * r**2) * torch.exp(-SQRT5 * r)

    def noise_var(self, theta=None):
        theta = self.theta if theta is None else theta
        return NOISE_FLOOR + torch.exp(theta[..., -2])

    def log_prior(self, theta):
        """Gaussian log-prior on log lengthscales and log noise variance (0 when unconfigured)."""
        lp = torch.zeros(theta.shape[:-1], dtype=DT)
        d = self.X.shape[1]
        if self.prior_ls is not None:
            mu, sd = self.prior_ls
            lp = lp - 0.5 * (((theta[..., :d] - mu) / sd) ** 2).sum(-1)
        if self.prior_noise is not None:
            mu, sd = self.prior_noise
            lp = lp - 0.5 * (((theta[..., -2] - mu) / sd) ** 2)
        return lp

    def _cholesky(self, theta):
        K = self.kernel(self.X, self.X, theta)
        eye = torch.eye(self.X.shape[0], dtype=DT)
        s2 = self.noise_var(theta)[..., None, None] + JITTER
        mat = K + s2 * eye
        if self.obs_noise is not None:
            mat = mat + torch.diag(self.obs_noise)
        return torch.linalg.cholesky(mat)   # K + s2 I + diag(obs_noise) = L L^T

    def log_marginal_likelihood(self, theta=None):
        """log p(y | X, theta) = -1/2 r^T (K+s2 I)^-1 r - 1/2 log|K+s2 I| - n/2 log 2 pi."""
        theta = self.theta if theta is None else theta
        L = self._cholesky(theta)
        r = (self.y - theta[..., -1, None])[..., None]   # residual y - c as a column
        alpha = torch.cholesky_solve(r, L)
        logdet_half = torch.log(torch.diagonal(L, dim1=-2, dim2=-1)).sum(-1)   # 1/2 log|K+s2 I|
        n = self.y.shape[0]
        return -0.5 * (r * alpha).sum((-2, -1)) - logdet_half - 0.5 * n * math.log(2 * math.pi)

    def fit(self, X, y, obs_noise=None):
        """Adam on -(LML + log_prior) from each restart (run as one batch); keep the best."""
        self.X, self.y = torch.as_tensor(X, dtype=DT), torch.as_tensor(y, dtype=DT)
        if obs_noise is not None:
            obs = torch.as_tensor(obs_noise, dtype=DT)
            if obs.shape != (self.X.shape[0],):
                raise ValueError(f"obs_noise shape {tuple(obs.shape)} != ({self.X.shape[0]},)")
            if (obs < 0).any():
                raise ValueError("obs_noise must be non-negative")
            self.obs_noise = obs
        else:
            self.obs_noise = None
        d = self.X.shape[1]
        # one row per restart: lengthscale e^init, signal var 1, noise 1e-3, mean 0
        init = [[log_ls] * d + [0.0, math.log(1e-3), 0.0] for log_ls in self.restarts]
        theta = torch.tensor(init, dtype=DT, requires_grad=True)
        opt = torch.optim.Adam([theta], lr=self.lr)
        for _ in range(self.steps):
            opt.zero_grad()
            obj = self.log_marginal_likelihood(theta) + self.log_prior(theta)
            (-obj.sum()).backward()   # rows are independent
            opt.step()
        with torch.no_grad():
            score = self.log_marginal_likelihood(theta) + self.log_prior(theta)
        self.theta = theta[score.argmax()].detach().clone()
        self.L = self._cholesky(self.theta)
        self.alpha = torch.cholesky_solve((self.y - self.theta[-1]).unsqueeze(1), self.L)
        return self

    def predict(self, Xs, noise=False):
        """Posterior mean and variance of f at Xs (add the noise variance with noise=True)."""
        Xs = torch.as_tensor(Xs, dtype=DT)
        d = self.X.shape[1]
        with torch.no_grad():
            Ks = self.kernel(Xs, self.X, self.theta)                 # (m, n)
            mean = self.theta[-1] + (Ks @ self.alpha).squeeze(1)     # c + k*^T (K+s2 I)^-1 (y-c)
            V = torch.linalg.solve_triangular(self.L, Ks.T, upper=False)   # L^-1 k*
            var = (torch.exp(self.theta[d]) - (V**2).sum(0)).clamp(min=1e-12)   # k** - |V|^2
            if noise:
                var = var + self.noise_var()
        return mean, var

    def loo_predictions(self):
        """Closed-form leave-one-out predictive mean and variance (Rasmussen & Williams Eq. 5.12)."""
        with torch.no_grad():
            K_inv = torch.cholesky_inverse(self.L)
            diag = torch.diagonal(K_inv).clamp(min=1e-12)
            mean = self.y - self.alpha.squeeze(1) / diag
            var = (1.0 / diag).clamp(min=1e-12)
        return mean, var

    def hypers(self):
        """Fitted hyperparameters as plain floats (for the replay CSV)."""
        d = self.X.shape[1]
        out = {f"log_ls{i + 1}": self.theta[i].item() for i in range(d)}
        out.update(log_sf2=self.theta[d].item(), noise_var=self.noise_var().item(),
                   mean=self.theta[-1].item(), lml=self.log_marginal_likelihood().item())
        return out


class ConformalCalibrator:
    """Finite-sample conformal calibration of GP predictive intervals via standardised residuals.

    Scores s_i = |y_i - mean_i| / sqrt(var_i) are computed either on a held-out calibration split
    (fit_residuals) or via exact closed-form GP leave-one-out predictions (fit_loo).
    """

    def __init__(self):
        self.scores = None

    def fit_residuals(self, y_true, mean, var):
        """Calibrate from held-out (or CV) residuals: s_i = |y_i - mean_i| / sqrt(var_i)."""
        y_t = torch.as_tensor(y_true, dtype=DT)
        m = torch.as_tensor(mean, dtype=DT)
        sd = torch.sqrt(torch.as_tensor(var, dtype=DT).clamp(min=1e-12))
        self.scores = torch.sort(torch.abs(y_t - m) / sd).values
        return self

    def fit_loo(self, gp):
        """Calibrate directly from a fitted GP's closed-form leave-one-out predictions."""
        mean, var = gp.loo_predictions()
        return self.fit_residuals(gp.y, mean, var)

    def quantile(self, alpha=0.10):
        """Finite-sample conformal multiplier q_{1-alpha} at miscoverage level alpha."""
        if self.scores is None or len(self.scores) == 0:
            raise ValueError("ConformalCalibrator must be fitted before calling quantile()")
        if not 0.0 < alpha < 1.0:
            raise ValueError(f"alpha must be in (0, 1), got {alpha}")
        n = len(self.scores)
        k = min(n, max(1, math.ceil((n + 1) * (1.0 - alpha))))
        return float(self.scores[k - 1].item())

    def interval(self, mean, var, alpha=0.10):
        """Calibrated (lo, hi) prediction interval at nominal coverage 1 - alpha."""
        q = self.quantile(alpha)
        m = torch.as_tensor(mean, dtype=DT)
        sd = torch.sqrt(torch.as_tensor(var, dtype=DT).clamp(min=1e-12))
        return m - q * sd, m + q * sd
