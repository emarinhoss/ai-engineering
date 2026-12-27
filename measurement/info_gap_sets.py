"""Ellipsoidal (L2) and budgeted (Bertsimas-Sim L1) info-gap uncertainty sets (Track 4).

Extends measurement/info_gap.py without altering any legacy box (L_inf) records or verdicts.
In normalized perturbation coordinates u_k = (theta_k - theta_k0) / W_k(+/-), three nested
uncertainty geometries at horizon h >= 0 are supported:

  - box       (L_inf):  ||u||_inf <= h                         (matches measurement/info_gap.py)
  - budgeted  (B-S):    ||u||_inf <= h and ||u||_1 <= gamma*h  (at most gamma vars at full extreme)
  - ellipsoid (L_2):    ||u||_inf <= h and ||u||_2 <= radius_scale*h

Because U_ellipsoid(h; r=1) <= U_box(h) and U_budgeted(h; gamma) <= U_box(h) for gamma <= m,
box horizons provide a lower bound: h_box <= h_budgeted(gamma) and h_box <= h_ellipsoid(r=1).
"""
import math

import numpy as np

GEOMETRIES = ("box", "budgeted", "ellipsoid")


def u_to_theta(u, variables):
    """Map dimensionless perturbation vector u (len m) to clipped parameter dict theta."""
    th = {}
    for uk, v in zip(u, variables):
        w = v["w_upper"] if uk >= 0.0 else v["w_lower"]
        val = v["nominal"] + float(uk) * w
        th[v["name"]] = min(v["clip_hi"], max(v["clip_lo"], val))
    return th


def project_box(u, h):
    """Euclidean projection onto {u : ||u||_inf <= h}."""
    u = np.asarray(u, dtype=float)
    return np.clip(u, -h, h)


def project_budgeted(u, h, gamma):
    """Exact Euclidean projection onto the Bertsimas-Sim set {||u||_inf <= h, ||u||_1 <= gamma*h}."""
    u = np.asarray(u, dtype=float)
    if h <= 0.0 or gamma <= 0.0:
        return np.zeros_like(u)
    clipped = np.clip(u, -h, h)
    cap = float(gamma) * h
    if float(np.abs(clipped).sum()) <= cap + 1e-12:
        return clipped
    abs_u = np.abs(u)
    lo, hi = 0.0, float(abs_u.max())
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        s = float(np.minimum(h, np.maximum(abs_u - mid, 0.0)).sum())
        if s > cap:
            lo = mid
        else:
            hi = mid
    mag = np.minimum(h, np.maximum(abs_u - hi, 0.0))
    return np.sign(u) * mag


def project_ellipsoid(u, h, radius_scale=1.0):
    """Exact Euclidean projection onto {||u||_inf <= h, ||u||_2 <= radius_scale * h}."""
    u = np.asarray(u, dtype=float)
    r = float(radius_scale) * h
    if h <= 0.0 or r <= 0.0:
        return np.zeros_like(u)
    clipped = np.clip(u, -h, h)
    if float(np.linalg.norm(clipped)) <= r + 1e-12:
        return clipped
    # Solve ||clip(u / (1 + lam), -h, h)||_2 = r by bisection on lam >= 0.
    lo, hi = 0.0, max(1.0, float(np.linalg.norm(u)) / max(r, 1e-12))
    while float(np.linalg.norm(np.clip(u / (1.0 + hi), -h, h))) > r:
        hi *= 2.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        cand = np.clip(u / (1.0 + mid), -h, h)
        if float(np.linalg.norm(cand)) > r:
            lo = mid
        else:
            hi = mid
    return np.clip(u / (1.0 + hi), -h, h)


def project(u, h, geometry="budgeted", gamma=3.0, radius_scale=1.0):
    """Project u onto the requested uncertainty set at horizon h."""
    if geometry == "box":
        return project_box(u, h)
    if geometry == "budgeted":
        return project_budgeted(u, h, gamma)
    if geometry == "ellipsoid":
        return project_ellipsoid(u, h, radius_scale)
    raise ValueError(f"geometry must be one of {GEOMETRIES}, got {geometry!r}")


def in_set(u, h, geometry="budgeted", gamma=3.0, radius_scale=1.0, tol=1e-9):
    """True when perturbation vector u lies inside U(h) up to numerical tolerance tol."""
    u = np.asarray(u, dtype=float)
    if u.size == 0:
        return True
    if float(np.max(np.abs(u))) > h + tol:
        return False
    if geometry == "box":
        return True
    if geometry == "budgeted":
        return float(np.sum(np.abs(u))) <= float(gamma) * h + tol
    if geometry == "ellipsoid":
        return float(np.linalg.norm(u)) <= float(radius_scale) * h + tol
    raise ValueError(f"geometry must be one of {GEOMETRIES}, got {geometry!r}")


def oat_sensitivities(score, variables, h_ref=1.0):
    """One-at-a-time signed directional worsening for each variable at +/- h_ref.

    Returns array g of length m where sign(g_k) is the harmful direction and |g_k| >= 0 is the
    worsening above nominal (inf if unflyable at that end, capped for direction ranking).
    """
    m = len(variables)
    base_val, _ = score(u_to_theta(np.zeros(m), variables))
    g = np.zeros(m, dtype=float)
    for k in range(m):
        u_hi = np.zeros(m)
        u_hi[k] = h_ref
        u_lo = np.zeros(m)
        u_lo[k] = -h_ref
        v_hi, _ = score(u_to_theta(u_hi, variables))
        v_lo, _ = score(u_to_theta(u_lo, variables))
        d_hi = v_hi - base_val if math.isfinite(v_hi) else 1e9
        d_lo = v_lo - base_val if math.isfinite(v_lo) else 1e9
        if max(d_hi, d_lo) <= 0.0:
            g[k] = 0.0
        elif d_hi >= d_lo:
            g[k] = max(d_hi, 0.0)
        else:
            g[k] = -max(d_lo, 0.0)
    return g


def _initial_point(g, h, geometry, gamma, radius_scale):
    """Exact linear-model worst-case point in U(h) from OAT sensitivity vector g."""
    m = len(g)
    if h <= 0.0 or float(np.max(np.abs(g))) == 0.0:
        return np.zeros(m, dtype=float)
    if geometry == "box":
        return h * np.sign(g)
    if geometry == "budgeted":
        u = np.zeros(m, dtype=float)
        order = np.argsort(-np.abs(g))
        rem = float(gamma) * h
        for idx in order:
            if rem <= 1e-12 or abs(g[idx]) == 0.0:
                break
            step = min(h, rem)
            u[idx] = math.copysign(step, g[idx])
            rem -= step
        return u
    if geometry == "ellipsoid":
        norm = float(np.linalg.norm(g))
        raw = (float(radius_scale) * h / norm) * g if norm > 0.0 else np.zeros(m)
        return project_ellipsoid(raw, h, radius_scale)
    raise ValueError(f"unknown geometry {geometry!r}")


def _sample_boundary(rng, m, h, geometry, gamma, radius_scale, n_samples):
    """Draw n_samples points inside/on the boundary of U(h) for non-convexity verification."""
    if n_samples <= 0 or h <= 0.0:
        return np.zeros((0, m), dtype=float)
    raw = rng.standard_normal((n_samples, m))
    if geometry == "box":
        return rng.uniform(-h, h, size=(n_samples, m))
    out = np.empty((n_samples, m), dtype=float)
    scale = (float(gamma) * h) if geometry == "budgeted" else (float(radius_scale) * h)
    for i in range(n_samples):
        v = raw[i]
        nrm = float(np.linalg.norm(v))
        if nrm > 0.0:
            v = v * (scale / nrm)
        out[i] = project(v, h, geometry, gamma, radius_scale)
    return out


def worst_case(score, variables, h, geometry="budgeted", gamma=3.0, radius_scale=1.0,
               sensitivities=None, limit=None, n_random=32, seed=20261227, refine_sweeps=2):
    """Search U(h) for the point maximizing score(theta) -> (val, reason).

    Combines: (1) sensitivity-optimal starting point (exact for linear objectives),
    (2) projected coordinate refinement along top-sensitive variables, and
    (3) random boundary probes for non-convexity checks.
    """
    m = len(variables)
    g = oat_sensitivities(score, variables) if sensitivities is None else np.asarray(sensitivities)
    n_evals = 0

    def ev(u):
        nonlocal n_evals
        n_evals += 1
        val, reason = score(u_to_theta(u, variables))
        return float(val), reason

    u_best = _initial_point(g, h, geometry, gamma, radius_scale)
    v_best, r_best = ev(u_best)
    if limit is not None and v_best > limit:
        return {"u": u_best, "theta": u_to_theta(u_best, variables),
                "score": v_best, "reason": r_best, "n_evals": n_evals}

    # Projected coordinate refinement along active/sensitive directions.
    active = np.argsort(-np.abs(g))[: min(m, 12)]
    for _ in range(refine_sweeps):
        improved = False
        for k in active:
            for sign in (-1.0, 0.0, 1.0):
                cand = u_best.copy()
                cand[k] = sign * h
                cand = project(cand, h, geometry, gamma, radius_scale)
                if np.allclose(cand, u_best, atol=1e-12):
                    continue
                vc, rc = ev(cand)
                if vc > v_best + 1e-12:
                    u_best, v_best, r_best, improved = cand, vc, rc, True
                    if limit is not None and v_best > limit:
                        return {"u": u_best, "theta": u_to_theta(u_best, variables),
                                "score": v_best, "reason": r_best, "n_evals": n_evals}
        if not improved:
            break

    # Random probes inside/on boundary of U(h).
    rng = np.random.default_rng(seed)
    for cand in _sample_boundary(rng, m, h, geometry, gamma, radius_scale, n_random):
        vc, rc = ev(cand)
        if vc > v_best + 1e-12:
            u_best, v_best, r_best = cand, vc, rc
            if limit is not None and v_best > limit:
                break

    return {"u": u_best, "theta": u_to_theta(u_best, variables),
            "score": v_best, "reason": r_best, "n_evals": n_evals}


def robustness_horizon(score, limit, variables, geometry="budgeted", gamma=3.0,
                       radius_scale=1.0, h_max=3.0, h_tol=1e-3, n_random=32,
                       seed=20261227, sensitivities=None, refine_sweeps=2):
    """Largest h in [0, h_max] such that worst_case(h) <= limit."""
    if geometry not in GEOMETRIES:
        raise ValueError(f"geometry must be one of {GEOMETRIES}, got {geometry!r}")
    g = oat_sensitivities(score, variables) if sensitivities is None else np.asarray(sensitivities)
    nom_val, nom_reason = score(u_to_theta(np.zeros(len(variables)), variables))
    if nom_val > limit:
        return {"h_hat": 0.0, "geometry": geometry, "gamma": gamma, "radius_scale": radius_scale,
                "nominal_score": nom_val, "limit": limit, "status": "nominal_fails",
                "worst_at_h_hat": {"score": nom_val, "reason": nom_reason,
                                   "theta": u_to_theta(np.zeros(len(variables)), variables)},
                "n_evals": 1}

    total_evals = 1
    top = worst_case(score, variables, h_max, geometry, gamma, radius_scale,
                     sensitivities=g, limit=limit, n_random=n_random, seed=seed,
                     refine_sweeps=refine_sweeps)
    total_evals += top["n_evals"]
    if top["score"] <= limit:
        return {"h_hat": float(h_max), "geometry": geometry, "gamma": gamma,
                "radius_scale": radius_scale, "nominal_score": nom_val, "limit": limit,
                "status": "capped_at_h_max",
                "worst_at_h_hat": {k: top[k] for k in ("score", "reason", "theta")},
                "n_evals": total_evals}

    lo, hi = 0.0, float(h_max)
    last_pass = {"score": nom_val, "reason": nom_reason,
                 "theta": u_to_theta(np.zeros(len(variables)), variables)}
    step = 0
    while hi - lo > h_tol:
        mid = 0.5 * (lo + hi)
        step += 1
        w = worst_case(score, variables, mid, geometry, gamma, radius_scale,
                       sensitivities=g, limit=limit, n_random=n_random, seed=seed + step,
                       refine_sweeps=refine_sweeps)
        total_evals += w["n_evals"]
        if w["score"] <= limit:
            lo = mid
            last_pass = {k: w[k] for k in ("score", "reason", "theta")}
        else:
            hi = mid

    return {"h_hat": float(lo), "geometry": geometry, "gamma": gamma,
            "radius_scale": radius_scale, "nominal_score": nom_val, "limit": limit,
            "status": "found", "worst_at_h_hat": last_pass, "n_evals": total_evals}


def compare_sets(score, limit, variables, gamma_values=(3.0, 5.0),
                 radius_scales=(1.0, 2.0), h_max=3.0, h_tol=1e-3,
                 n_random=32, seed=20261227, refine_sweeps=2):
    """Compare box, budgeted (for each gamma), and ellipsoidal (for each radius_scale) horizons."""
    g = oat_sensitivities(score, variables)
    results = {
        "box": robustness_horizon(score, limit, variables, geometry="box",
                                  h_max=h_max, h_tol=h_tol, n_random=n_random,
                                  seed=seed, sensitivities=g, refine_sweeps=refine_sweeps),
    }
    for i, gam in enumerate(gamma_values, start=1):
        results[f"budgeted_gamma_{gam:g}"] = robustness_horizon(
            score, limit, variables, geometry="budgeted", gamma=float(gam),
            h_max=h_max, h_tol=h_tol, n_random=n_random, seed=seed + 100 * i,
            sensitivities=g, refine_sweeps=refine_sweeps,
        )
    for j, rad in enumerate(radius_scales, start=1):
        results[f"ellipsoid_r_{rad:g}"] = robustness_horizon(
            score, limit, variables, geometry="ellipsoid", radius_scale=float(rad),
            h_max=h_max, h_tol=h_tol, n_random=n_random, seed=seed + 1000 * j,
            sensitivities=g, refine_sweeps=refine_sweeps,
        )
    return results
