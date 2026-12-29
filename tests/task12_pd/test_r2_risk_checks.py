"""Unit and recorded-artifact tests for Spec 006 (prelim/r2_risk_checks.py, Gate C pytest record,
regenerated Gate C brief, and independent Gate C review)."""
from __future__ import annotations

import itertools
import json
import math

import numpy as np
import pytest

from prelim import p10_report as p10
from prelim import r2_report as rep
from prelim import r2_risk_checks as rc

REPO = rc.REPO
RISK_RECORD = rc.DEFAULT_OUT_DIR / "risk_checks.json"
RISK_REPORT = rc.DEFAULT_REPORT
FIG_DIR = rc.DEFAULT_FIG_DIR
PYTEST_DIR = REPO / rep.CLOSURE_PYTEST
GATEC_BRIEF = REPO / rep.CLOSURE_GATEC
GATEC_INDEP = REPO / "docs/reviews/2026-12-29_task12_gateC_r2_independent_review.md"


def _make_uv_ellipsoid_triangles(
    center: np.ndarray,
    semi_axes: np.ndarray,
    n_lat: int = 48,
    n_lon: int = 96,
) -> np.ndarray:
    """Build a closed, outward-triangulated ellipsoid mesh (in-memory, no disk I/O)."""
    phi = np.linspace(0.0, math.pi, n_lat + 1)
    theta = np.linspace(0.0, 2.0 * math.pi, n_lon, endpoint=False)
    tris = []
    for i in range(n_lat):
        p0, p1 = phi[i], phi[i + 1]
        for j in range(n_lon):
            t0 = theta[j]
            t1 = theta[(j + 1) % n_lon]

            def _pt(p: float, t: float) -> np.ndarray:
                u = np.array(
                    [math.sin(p) * math.cos(t), math.sin(p) * math.sin(t), math.cos(p)],
                    dtype=float,
                )
                return center + semi_axes * u

            v00 = _pt(p0, t0)
            v01 = _pt(p0, t1)
            v10 = _pt(p1, t0)
            v11 = _pt(p1, t1)
            if i > 0:
                tris.append([v00, v10, v01])
            if i < n_lat - 1:
                tris.append([v01, v10, v11])
    return np.asarray(tris, dtype=float)


# ==================================================================================================
# 1. Closed-form analytical unit tests (no disk I/O)
# ==================================================================================================


def test_ray_directions_hemisphere_weights_norms_and_lower_hemisphere():
    az_deg = np.arange(-180.0, 180.0, 2.0)
    dep_deg = np.arange(0.0, 90.5, 1.0)
    dirs, weights = rc.ray_directions_hemisphere(az_deg, dep_deg)

    assert dirs.shape == (len(dep_deg), len(az_deg), 3)
    assert weights.shape == (len(dep_deg), len(az_deg))

    # Solid-angle integral over the lower hemisphere equals 2*pi sr
    assert float(weights.sum()) == pytest.approx(2.0 * math.pi, abs=1e-3)

    # All direction vectors are unit vectors on the lower hemisphere (z <= 0)
    norms = np.linalg.norm(dirs, axis=-1)
    assert np.allclose(norms, 1.0, atol=1e-12)
    assert np.all(dirs[..., 2] <= 0.0)

    # Spot-check cardinal body axes: az=0 -> -x (nose), az=90 -> +y (starboard), dep=90 -> -z (nadir)
    i_az0 = int(np.where(az_deg == 0.0)[0][0])
    i_az90 = int(np.where(az_deg == 90.0)[0][0])
    assert np.allclose(dirs[0, i_az0], [-1.0, 0.0, 0.0], atol=1e-12)
    assert np.allclose(dirs[0, i_az90], [0.0, 1.0, 0.0], atol=1e-12)
    assert np.allclose(dirs[-1, i_az0], [0.0, 0.0, -1.0], atol=1e-12)


def test_ray_triangles_hit_agrees_with_ray_ellipsoid_hit():
    center = np.array([6.0, -3.0, -1.0], dtype=float)
    semi_axes = np.array([2.5, 1.0, 1.5], dtype=float)
    tris = _make_uv_ellipsoid_triangles(center, semi_axes, n_lat=48, n_lon=96)
    origin = np.array([0.0, 0.0, 0.0], dtype=float)

    # Rays aimed well inside the ellipsoid vs rays clearly outside vs rays pointing away
    aim_center = center - origin
    aim_center /= np.linalg.norm(aim_center)
    u_perp = np.cross(aim_center, np.array([0.0, 0.0, 1.0]))
    u_perp /= np.linalg.norm(u_perp)
    v_perp = np.cross(aim_center, u_perp)

    interior_dirs = []
    for alpha in (-0.08, 0.0, 0.08):
        for beta in (-0.08, 0.0, 0.08):
            d = aim_center + alpha * u_perp + beta * v_perp
            interior_dirs.append(d / np.linalg.norm(d))
    interior_dirs_arr = np.asarray(interior_dirs, dtype=float)

    # Rays pointing directly away from the ellipsoid
    away_dirs_arr = -interior_dirs_arr

    # Rays far off-axis (orthogonal / backwards)
    miss_dirs_arr = np.array(
        [
            [0.0, 1.0, 0.0],
            [0.0, 0.0, 1.0],
            [0.0, 0.0, -1.0],
            [-1.0, 0.0, 0.0],
            [-0.5, 0.5, math.sqrt(0.5)],
        ],
        dtype=float,
    )

    all_dirs = np.vstack([interior_dirs_arr, away_dirs_arr, miss_dirs_arr])
    expected_mask = np.array(
        [True] * len(interior_dirs_arr)
        + [False] * len(away_dirs_arr)
        + [False] * len(miss_dirs_arr),
        dtype=bool,
    )

    hit_ana = rc.ray_ellipsoid_hit(origin, all_dirs, center, semi_axes)
    hit_tri = rc.ray_triangles_hit(origin, all_dirs, tris)

    assert np.array_equal(hit_ana, expected_mask)
    assert np.array_equal(hit_tri, hit_ana)
    # Explicitly confirm rays pointing away return False
    assert not np.any(rc.ray_ellipsoid_hit(origin, away_dirs_arr, center, semi_axes))
    assert not np.any(rc.ray_triangles_hit(origin, away_dirs_arr, tris))

    # Full lower-hemisphere dense cross-check (>= 99.5% agreement between mesh & analytic)
    az_deg = np.arange(-180.0, 180.0, 6.0)
    dep_deg = np.arange(0.0, 90.0, 3.0)
    dirs, _ = rc.ray_directions_hemisphere(az_deg, dep_deg)
    dirs_flat = dirs.reshape(-1, 3)
    grid_ana = rc.ray_ellipsoid_hit(origin, dirs_flat, center, semi_axes)
    grid_tri = rc.ray_triangles_hit(origin, dirs_flat, tris)
    assert float(np.mean(grid_ana == grid_tri)) >= 0.995


def test_munk_apparent_mass_factor_limits_monotonicity_and_closed_form():
    # Sphere limit: fineness -> 1 gives 0
    assert rc.munk_apparent_mass_factor(1.0) == 0.0
    assert rc.munk_apparent_mass_factor(1.0 + 1e-12) == 0.0
    assert rc.munk_apparent_mass_factor(1.001) == pytest.approx(0.0, abs=2e-3)

    # Infinite-cylinder limit: fineness -> 100 approaches 1.0
    f_100 = rc.munk_apparent_mass_factor(100.0)
    assert 0.99 < f_100 < 1.0

    # Strictly monotonically increasing across fineness ratios
    ratios = [1.0, 1.25, 1.5, 2.0, 3.0, 5.0, 10.0, 25.0, 50.0, 100.0]
    vals = [rc.munk_apparent_mass_factor(r) for r in ratios]
    assert all(b > a for a, b in itertools.pairwise(vals))

    # Closed-form Lamb / Munk formula verification at fineness = 5.0
    fr = 5.0
    e2 = 1.0 - 1.0 / (fr ** 2)
    e = math.sqrt(e2)
    log_term = 0.5 * math.log((1.0 + e) / (1.0 - e))
    alpha0 = (2.0 * (1.0 - e2) / (e ** 3)) * (log_term - e)
    beta0 = (1.0 / e2) - ((1.0 - e2) / (e ** 3)) * log_term
    k1 = alpha0 / (2.0 - alpha0)
    k2 = beta0 / (2.0 - beta0)
    assert rc.munk_apparent_mass_factor(fr) == pytest.approx(k2 - k1, rel=1e-12, abs=1e-12)


def test_cn_beta_slender_body_and_datcom_sign_volume_and_scaling():
    # Circular-section prolate spheroid: length 2a, diameter 2r, fineness a / r
    a = 12.0
    r = 1.5
    fr = a / r
    exact_vol = (4.0 / 3.0) * math.pi * a * (r ** 2)
    x = np.linspace(-a, a, 2001)
    h = 2.0 * r * np.sqrt(np.clip(1.0 - (x / a) ** 2, 0.0, None))

    s_w, b_w = 250.0, 40.0
    sb1 = rc.cn_beta_slender_body_strip(x, h, exact_vol, fr, s_w, b_w)
    assert sb1["cn_beta_per_rad"] < 0.0
    assert sb1["cn_beta_strip_per_rad"] < 0.0
    assert sb1["strip_equiv_volume_ft3"] == pytest.approx(exact_vol, rel=1e-4)

    # Scaling with volume / (S_w * b_w)
    sb_double_vol = rc.cn_beta_slender_body_strip(x, h, 2.0 * exact_vol, fr, s_w, b_w)
    assert sb_double_vol["cn_beta_per_rad"] == pytest.approx(2.0 * sb1["cn_beta_per_rad"], rel=1e-12)

    sb_double_area = rc.cn_beta_slender_body_strip(x, h, exact_vol, fr, 2.0 * s_w, b_w)
    assert sb_double_area["cn_beta_per_rad"] == pytest.approx(0.5 * sb1["cn_beta_per_rad"], rel=1e-12)

    sb_double_span = rc.cn_beta_slender_body_strip(x, h, exact_vol, fr, s_w, 2.0 * b_w)
    assert sb_double_span["cn_beta_per_rad"] == pytest.approx(0.5 * sb1["cn_beta_per_rad"], rel=1e-12)

    # DATCOM fuselage derivative: destabilizing (< 0) and scales as 1 / (S_w * b_w)
    s_bs = math.pi * a * r
    l_b = 2.0 * a
    dat1 = rc.cn_beta_body_datcom(
        s_bs_ft2=s_bs,
        l_b_ft=l_b,
        s_w_ft2=s_w,
        b_w_ft=b_w,
        x_cg_ft=0.45 * l_b,
        h_max_ft=2.0 * r,
        w_max_ft=2.0 * r,
        h_025_ft=2.0 * r * math.sqrt(0.75),
        h_075_ft=2.0 * r * math.sqrt(0.75),
        re_l=1.0e7,
    )
    dat2 = rc.cn_beta_body_datcom(
        s_bs_ft2=s_bs,
        l_b_ft=l_b,
        s_w_ft2=2.0 * s_w,
        b_w_ft=b_w,
        x_cg_ft=0.45 * l_b,
        h_max_ft=2.0 * r,
        w_max_ft=2.0 * r,
        h_025_ft=2.0 * r * math.sqrt(0.75),
        h_075_ft=2.0 * r * math.sqrt(0.75),
        re_l=1.0e7,
    )
    assert dat1["cn_beta_per_rad"] < 0.0
    assert dat2["K_N_per_deg"] == pytest.approx(dat1["K_N_per_deg"], rel=1e-12)
    assert dat2["K_Rl"] == pytest.approx(dat1["K_Rl"], rel=1e-12)
    assert dat2["cn_beta_per_rad"] == pytest.approx(0.5 * dat1["cn_beta_per_rad"], rel=1e-12)


def test_shaft_mechanics_closed_form_and_scaling():
    power_hp = 450.0
    rpm = 2030.0
    length_in = 36.0
    d_o = 3.0
    wall = 0.083
    E_psi = 10.4e6
    G_psi = 3.9e6
    rho = 0.101
    tau_allow = 42_000.0
    service_factor = 1.5
    ult_factor = 1.5

    res = rc.shaft_mechanics(
        power_hp=power_hp,
        rpm=rpm,
        length_in=length_in,
        d_o_in=d_o,
        wall_in=wall,
        E_psi=E_psi,
        G_psi=G_psi,
        rho_lb_in3=rho,
        tau_allow_psi=tau_allow,
        service_factor=service_factor,
        ult_factor=ult_factor,
    )

    d_i = d_o - 2.0 * wall
    area = 0.25 * math.pi * (d_o ** 2 - d_i ** 2)
    ix = (math.pi / 64.0) * (d_o ** 4 - d_i ** 4)
    j_polar = 2.0 * ix

    # Torque: 63025 * P / N (exact 550*12 / (2*pi/60) = 63025.37...)
    expected_torque = (power_hp * 550.0 * 12.0) / (2.0 * math.pi * rpm / 60.0)
    assert res["torque_rated_inlb"] == pytest.approx(expected_torque, rel=1e-12)
    assert res["torque_rated_inlb"] == pytest.approx(63025.0 * power_hp / rpm, rel=1e-4)

    # Design torsional shear stress
    expected_tau = (expected_torque * service_factor * ult_factor) * (0.5 * d_o) / j_polar
    assert res["tau_design_psi"] == pytest.approx(expected_tau, rel=1e-12)

    # Euler-Bernoulli pinned-pinned first lateral critical speed
    expected_ncr1 = (
        ((math.pi / length_in) ** 2)
        * math.sqrt((E_psi * ix * rc.G_IN_S2) / (rho * area))
        * 60.0
        / (2.0 * math.pi)
    )
    assert res["n_cr1_rpm"] == pytest.approx(expected_ncr1, rel=1e-12)

    # Bare tube mass
    expected_mass = rho * 0.25 * math.pi * (d_o ** 2 - d_i ** 2) * length_in
    assert res["bare_tube_mass_lb"] == pytest.approx(expected_mass, rel=1e-12)

    # N_cr1 scaling: 1 / L^2 and sqrt(E / rho)
    res_2L = rc.shaft_mechanics(power_hp, rpm, 2.0 * length_in, d_o, wall, E_psi, G_psi, rho, tau_allow)
    assert res_2L["n_cr1_rpm"] == pytest.approx(0.25 * res["n_cr1_rpm"], rel=1e-12)

    res_4E = rc.shaft_mechanics(power_hp, rpm, length_in, d_o, wall, 4.0 * E_psi, G_psi, rho, tau_allow)
    assert res_4E["n_cr1_rpm"] == pytest.approx(2.0 * res["n_cr1_rpm"], rel=1e-12)

    res_4rho = rc.shaft_mechanics(power_hp, rpm, length_in, d_o, wall, E_psi, G_psi, 4.0 * rho, tau_allow)
    assert res_4rho["n_cr1_rpm"] == pytest.approx(0.5 * res["n_cr1_rpm"], rel=1e-12)

    with pytest.raises(ValueError):
        rc.shaft_mechanics(power_hp, rpm, length_in, 1.0, 0.5, E_psi, G_psi, rho, tau_allow)


# ==================================================================================================
# 2. Recorded Spec 006 artifact & reproducibility tests
# ==================================================================================================


@pytest.fixture(scope="module")
def risk_record():
    assert RISK_RECORD.exists(), RISK_RECORD
    return json.loads(RISK_RECORD.read_text(encoding="utf-8"))


def test_risk_checks_json_and_report_reproducible_byte_for_byte(risk_record):
    assert RISK_REPORT.exists(), RISK_REPORT
    fig_dir_rel = str(FIG_DIR.relative_to(REPO))
    rendered = rc.render_report(risk_record, fig_dir_rel)
    assert RISK_REPORT.read_text(encoding="utf-8") == rendered


def test_turret_masking_cross_check(risk_record):
    tm = risk_record["turret_masking"]
    for key in ("turret_center", "turret_bottom_lens"):
        entry = tm[key]
        assert entry["stl_vs_analytic_agreement_pct"] >= 99.5, (key, entry["stl_vs_analytic_agreement_pct"])
        assert 0.0 < entry["sponson_occluded_pct"] < 5.0, (key, entry["sponson_occluded_pct"])


def test_directional_stability_cross_check(risk_record):
    ds = risk_record["directional_stability"]
    for case_key in ("nominal_empty_cg", "worst_payload_on_aft_cg"):
        c = ds[case_key]
        datcom_fus = c["cn_beta_fuselage_datcom_per_rad"]
        munk_fus = c["cn_beta_fuselage_munk_per_rad"]
        assert datcom_fus < 0.0 and munk_fus < 0.0
        rel_diff = abs(datcom_fus - munk_fus) / abs(munk_fus)
        assert rel_diff <= 0.10, (case_key, datcom_fus, munk_fus, rel_diff)

        assert c["total_cn_beta_without_sponsons_nominal_per_rad"] >= 0.0573
        assert c["total_cn_beta_nominal_per_rad"] > 0.0
        assert c["total_cn_beta_conservative_per_rad"] > 0.0
        assert c["sv_growth_to_meet_target_nominal_pct"] > 0.0


def test_drive_shaft_cross_check(risk_record):
    sh = risk_record["drive_shaft"]
    band_hi_lb = sh["pd21_assumption"]["band_mass_lb"][1]
    assert math.isclose(sh["cases"]["aft_extension_only"]["length_ft"], 2.10, abs_tol=0.01)
    assert math.isclose(sh["cases"]["full_engine_to_prop_span"]["length_ft"], 3.78, abs_tol=0.01)

    for span_key in ("aft_extension_only", "full_engine_to_prop_span"):
        mats = sh["cases"][span_key]["materials"]
        assert set(mats) == {"4130_chromoly_steel", "7075_t6_aluminum", "cfrp_hybrid_table14_4"}
        for mkey, entry in mats.items():
            assert entry["feasible"] is True, (span_key, mkey)
            lt = entry["lightest"]
            assert lt is not None
            assert lt["sf_shear"] >= 1.0
            assert lt["sf_buckling"] >= 1.5
            assert lt["whirl_ratio"] >= 2.0
            assert lt["installed_mass_lb"] <= band_hi_lb


def test_wing_le_reconciliation_cross_check(risk_record):
    wl = risk_record["wing_le_reconciliation"]
    assert abs(wl["decomposition_at_recorded_wing"]["delta_x_np_ft"]) < 0.01
    assert abs(wl["delta_x_le_ft"] - 0.112) < 0.002


def test_risk_figures_and_sidecars_exist_and_nonempty():
    for stem in ("turret_masking", "shaft_design"):
        png = FIG_DIR / f"{stem}.png"
        side = FIG_DIR / f"{stem}.json"
        assert png.exists() and side.exists(), stem
        assert png.stat().st_size > 10 * 1024, (stem, png.stat().st_size)
        meta = json.loads(side.read_text(encoding="utf-8"))
        assert meta["figure"] == f"{stem}.png"
        assert meta["record"] == "runs/task12/r2_risks/risk_checks.json"


def test_gatec_pytest_record_clean_and_passing():
    for fname in ("junit.xml", "tree.txt", "pytest.log"):
        assert (PYTEST_DIR / fname).exists(), fname

    tree_text = (PYTEST_DIR / "tree.txt").read_text(encoding="utf-8")
    assert "dirty_lines_outside_this_folder 0" in tree_text

    pt = p10.pytest_record(rep.CLOSURE_PYTEST)
    assert pt is not None
    assert int(pt["exit"]) == 0
    assert pt["failures"] == 0
    assert pt["errors"] == 0
    assert pt["tests"] >= 1000


def test_gatec_brief_reproducible_and_entry_criterion_3_yes():
    assert GATEC_BRIEF.exists(), GATEC_BRIEF
    text = GATEC_BRIEF.read_text(encoding="utf-8")
    assert text == rep.gatec_text(closure=True)
    assert "| A recorded pytest report exists at the gate commit | yes |" in text


def test_independent_gatec_review_contains_r2_and_ac_items():
    assert GATEC_INDEP.exists(), GATEC_INDEP
    text = GATEC_INDEP.read_text(encoding="utf-8")
    for k in range(1, 8):
        assert f"R2-{k}" in text, f"R2-{k}"
    for k in range(1, 5):
        assert f"AC-{k}" in text, f"AC-{k}"
