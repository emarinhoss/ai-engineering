"""Learned feasibility (Task 9) and nonlinear/margin-aware extensions (Track 3).

Feasibility (linear logistic regression):
    p(x) = 1 / (1 + exp(-(w . f(x) + b)))
    loss = -mean(y log p + (1 - y) log(1 - p)) + LAM |w|^2 / 2

KernelFeasibility (RBF kernel logistic regression, Track 3):
    p(x) = sigmoid(K(x, X_train) @ alpha + b)
    loss = -mean(y log p + (1 - y) log(1 - p)) + (lam / 2) alpha^T K alpha
Handles non-convex, corner-shaped, and multi-boundary infeasible regions without extra packages.

margin_feasibility:
    Joint probability prod_k P(g_k(x) <= limit_k) for Gaussian-predicted continuous gate margins.
"""
import torch

from surrogate.gp import DT

LAM, STEPS, LR = 1e-3, 5000, 0.5


class Feasibility:
    def __init__(self, steps=STEPS):
        """steps: gradient-descent iterations (default STEPS); fewer gives a cheaper fit."""
        self.steps = steps

    def fit(self, F, y):
        """F (n, k) features already scaled to about [0, 1]; y (n,) of 0 and 1."""
        F, y = torch.as_tensor(F, dtype=DT), torch.as_tensor(y, dtype=DT)
        self.mu, self.sd = F.mean(0), F.std(0).clamp(min=1e-9)      # centre the features
        Z = (F - self.mu) / self.sd
        w = torch.zeros(Z.shape[1], dtype=DT, requires_grad=True)
        b = torch.zeros((), dtype=DT, requires_grad=True)
        opt = torch.optim.SGD([w, b], lr=LR)
        for _ in range(self.steps):
            opt.zero_grad()
            logit = Z @ w + b
            loss = torch.nn.functional.binary_cross_entropy_with_logits(logit, y) + LAM * (w @ w) / 2
            loss.backward()
            opt.step()
        self.w, self.b = w.detach(), b.detach()
        return self

    def predict(self, F):
        """Probability of convergence at each row of F."""
        Z = (torch.as_tensor(F, dtype=DT) - self.mu) / self.sd
        return torch.sigmoid(Z @ self.w + self.b)


class KernelFeasibility:
    """Nonlinear feasibility classifier using RBF kernel logistic regression in float64."""

    def __init__(self, lengthscale=1.0, lam=1e-2, steps=600, lr=0.1):
        self.lengthscale = float(lengthscale)
        self.lam = float(lam)
        self.steps = int(steps)
        self.lr = float(lr)

    def _rbf(self, A, B):
        d2 = ((A[:, None, :] - B[None, :, :]) ** 2).sum(-1)
        return torch.exp(-0.5 * d2 / (self.lengthscale ** 2))

    def fit(self, F, y):
        """F (n, k) features; y (n,) binary feasibility labels in {0, 1}."""
        F, y = torch.as_tensor(F, dtype=DT), torch.as_tensor(y, dtype=DT)
        self.mu = F.mean(0)
        self.sd = F.std(0).clamp(min=1e-9)
        self.Z_train = (F - self.mu) / self.sd
        K = self._rbf(self.Z_train, self.Z_train)
        n = F.shape[0]
        alpha = torch.zeros(n, dtype=DT, requires_grad=True)
        b = torch.zeros((), dtype=DT, requires_grad=True)
        opt = torch.optim.Adam([alpha, b], lr=self.lr)
        for _ in range(self.steps):
            opt.zero_grad()
            Ka = K @ alpha
            logit = Ka + b
            rkhs_pen = 0.5 * self.lam * (alpha @ Ka)
            loss = torch.nn.functional.binary_cross_entropy_with_logits(logit, y) + rkhs_pen
            loss.backward()
            opt.step()
        self.alpha = alpha.detach()
        self.b = b.detach()
        return self

    def predict(self, F):
        """Probability of feasibility at each row of F."""
        Z = (torch.as_tensor(F, dtype=DT) - self.mu) / self.sd
        K_star = self._rbf(Z, self.Z_train)
        return torch.sigmoid(K_star @ self.alpha + self.b)


def margin_feasibility(means, vars_, limit=0.0):
    """Joint probability prod_k P(g_k(x) <= limit_k) for Gaussian-predicted gate margins.

    means, vars_: shape (m,) for one constraint or (m, k) for k independent constraints.
    limit: scalar or shape (k,) upper bound defining feasibility (g <= limit).
    Returns shape (m,) tensor of probabilities in [0, 1].
    """
    m = torch.as_tensor(means, dtype=DT)
    v = torch.as_tensor(vars_, dtype=DT).clamp(min=1e-12)
    lim = torch.as_tensor(limit, dtype=DT)
    if m.ndim == 1:
        m, v = m[:, None], v[:, None]
    z = (lim - m) / torch.sqrt(v)
    return torch.special.ndtr(z).prod(dim=-1)
