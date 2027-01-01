"""Unit and recorded-artifact tests for prelim/r2_flight_dynamics.py,
prelim/r2_flight_dynamics_vspaero.py (parse_stab_file), and Task 12 r2 (PD-41 + PD-42)
6-DOF stability, control-surface sizing & flying-qualities artifacts (Spec 009)."""
from __future__ import annotations

import itertools
import json
import math
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest

from prelim import r2_flight_dynamics as fd

REPO = fd.REPO
RECORD_PATH = fd.DEFAULT_OUT / "flight_dynamics.json"
VSPAERO_RAW_PATH = fd.DEFAULT_OUT / "vspaero_fd.json"
REPORT_PATH = fd.DEFAULT_REPORT
FIG_DIR = fd.DEFAULT_FIGS


def _load_parse_stab_file():
    """Import parse_stab_file without requiring an OpenVSP installation."""
    try:
        from prelim.r2_flight_dynamics_vspaero import parse_stab_file

        return parse_stab_file
    except ModuleNotFoundError:
        if sys.modules.get("openvsp") is None:
            sys.modules["openvsp"] = types.SimpleNamespace()
        from prelim.r2_flight_dynamics_vspaero import parse_stab_file

        return parse_stab_file


@pytest.fixture(scope="module")
def fd_record():
    assert RECORD_PATH.exists(), RECORD_PATH
    return json.loads(RECORD_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def r2_design():
    assert fd.R2_DESIGN.exists(), fd.R2_DESIGN
    return json.loads(fd.R2_DESIGN.read_text(encoding="utf-8"))


# ==================================================================================================
# 1. Pure-Python physics & parser unit tests (no OpenVSP required)
# ==================================================================================================


def test_parse_stab_file_signs_and_groups():
    parse_stab_file = _load_parse_stab_file()

    # Minimal synthetic VSPAERO .stab snippet using OpenVSP sign conventions:
    # - elevator ConGrp_2 (+TE-down): CL_de > 0, Cm_de < 0
    # - aileron  ConGrp_1 (+right-TE-down): Cl_da < 0
    # - rudder   ConGrp_3 (OpenVSP +TE-right -> CFy < 0, CMn > 0, CMl < 0),
    #   which parse_stab_file() sign-flips to standard aerospace +TE-left (CY_dr > 0, Cn_dr < 0, Cl_dr > 0).
    stab_snippet = """\
# Synthetic VSPAERO stability output
Case                     Delta       Units       CL
#
Base_Aero                0.0000000   deg         0.5500000
Alpha                    1.0000000   deg         0.6512000
Beta                     1.0000000   deg         0.5500000
Roll__Rate               1.0000000   rad/s       0.5500000
Pitch_Rate               1.0000000   rad/s       0.6200000
Yaw___Rate               1.0000000   rad/s       0.5500000
Mach                     0.0100000   -           0.5510000
wing_aileron             1.0000000   deg         0.5500000
horizontal_tail_elevator 1.0000000   deg         0.5710000
vertical_tail_rudder     1.0000000   deg         0.5500000
#
Coef       Total      Alpha       Beta          p          q          r       Mach          U   ConGrp_1   ConGrp_2   ConGrp_3
#
CL     0.5500000  5.8000000  0.0010000  0.0000000 12.1000000  0.0000000  0.0800000  0.0050000  0.0001000  1.2000000  0.0000000
CD     0.0400000  0.3500000  0.0000000  0.0000000  0.1000000  0.0000000  0.0040000  0.0000000  0.0000000  0.0500000  0.0000000
CFy    0.0000000  0.0000000 -0.5000000 -0.0500000  0.0000000  0.3000000  0.0000000  0.0000000  0.0250000  0.0000000 -0.3100000
CMl    0.0000000  0.0000000 -0.0300000 -0.5200000  0.0000000  0.1400000  0.0000000  0.0000000 -0.2000000  0.0000000 -0.0250000
CMm   -0.0200000 -0.8500000  0.0000000  0.0000000 -15.7000000  0.0000000  0.0150000  0.0000000  0.0000000 -2.2500000  0.0000000
CMn    0.0000000  0.0000000  0.1400000 -0.1000000  0.0000000 -0.0900000  0.0000000  0.0000000 -0.0060000  0.0000000  0.0880000
#
SM     0.1465517
X_np   13.9025000
"""
    parsed = parse_stab_file(stab_snippet)
    assert parsed["control_groups"] == [
        "wing_aileron",
        "horizontal_tail_elevator",
        "vertical_tail_rudder",
    ]
    assert parsed["group_columns"] == {
        "aileron": "ConGrp_1",
        "elevator": "ConGrp_2",
        "rudder": "ConGrp_3",
    }
    assert parsed["vspaero_sm"] == pytest.approx(0.1465517, rel=1e-12)
    assert parsed["vspaero_x_np"] == pytest.approx(13.9025, rel=1e-12)

    aero = parsed["aerospace_derivatives"]
    assert aero["CL_alpha"] == pytest.approx(5.80, rel=1e-12)
    assert aero["Cm_alpha"] == pytest.approx(-0.85, rel=1e-12)
    assert aero["Cm_q"] == pytest.approx(-15.70, rel=1e-12)
    assert aero["Cl_p"] == pytest.approx(-0.52, rel=1e-12)
    assert aero["Cn_r"] == pytest.approx(-0.09, rel=1e-12)
    assert aero["Cm_de"] == pytest.approx(-2.25, rel=1e-12)
    assert aero["Cl_da"] == pytest.approx(-0.20, rel=1e-12)

    # Rudder sign-flipped from OpenVSP (+TE-right) to aerospace (+TE-left)
    assert aero["CY_dr"] == pytest.approx(0.31, rel=1e-12)
    assert aero["Cn_dr"] == pytest.approx(-0.088, rel=1e-12)
    assert aero["Cl_dr"] == pytest.approx(0.025, rel=1e-12)
    assert aero["CY_dr"] > 0.0
    assert aero["Cn_dr"] < 0.0
    assert aero["Cl_dr"] > 0.0


def test_extract_body_interference_singularity_guard():
    def _make_runs(cd_beta: float = 0.035, cfy_asym: float = 0.0) -> list[dict]:
        alphas = [0.0, 4.0, 8.0]
        betas = [-4.0, 0.0, 4.0]
        vlm_a_rows = [
            {
                "AoA": a,
                "Beta": 0.0,
                "CLtot": 0.20 + 5.90 * math.radians(a),
                "CMytot": 0.06 - 0.80 * math.radians(a),
                "CDtot": 0.03,
            }
            for a in alphas
        ]
        full_a_rows = [
            {
                "AoA": a,
                "Beta": 0.0,
                "CLtot": 0.15 + 5.45 * math.radians(a),
                "CMytot": 0.19 - 0.63 * math.radians(a),
                "CDtot": 0.035,
            }
            for a in alphas
        ]
        vlm_b_rows = [
            {
                "AoA": 5.0,
                "Beta": b,
                "CFytot": -0.50 * math.radians(b),
                "CMxtot": 0.038 * math.radians(b),
                "CMztot": -0.134 * math.radians(b),
                "CDtot": 0.03,
            }
            for b in betas
        ]
        full_b_rows = [
            {
                "AoA": 5.0,
                "Beta": b,
                "CFytot": -0.46 * math.radians(b) + (cfy_asym if b > 0.0 else 0.0),
                "CMxtot": 0.025 * math.radians(b),
                "CMztot": -0.079 * math.radians(b),
                "CDtot": cd_beta,
            }
            for b in betas
        ]
        return [
            {
                "kind": "static_sweep",
                "case": "vlm_alpha_loiter",
                "level": "L1_full",
                "x_cg_ft": 12.97,
                "rows": vlm_a_rows,
            },
            {
                "kind": "static_sweep",
                "case": "vlm_beta_loiter",
                "level": "L1_full",
                "x_cg_ft": 12.97,
                "rows": vlm_b_rows,
            },
            {
                "kind": "static_sweep",
                "case": "full_alpha_loiter",
                "level": "L1_full",
                "x_cg_ft": 12.97,
                "rows": full_a_rows,
            },
            {
                "kind": "static_sweep",
                "case": "full_beta_loiter",
                "level": "L1_full",
                "x_cg_ft": 12.97,
                "rows": full_b_rows,
            },
        ]

    # Clean symmetric sweep succeeds and recovers exact deltas
    clean = fd.extract_body_interference(_make_runs(), level="L1_full")
    inc = clean["body_sponson_turret_deltas"]
    assert inc["dCL_alpha"] == pytest.approx(-0.45, abs=1e-12)
    assert inc["dCm_alpha"] == pytest.approx(0.17, abs=1e-12)
    assert inc["dCY_beta"] == pytest.approx(0.04, abs=1e-12)
    assert inc["dCl_beta"] == pytest.approx(0.013, abs=1e-12)
    assert inc["dCn_beta"] == pytest.approx(-0.055, abs=1e-12)

    # Singular thick-panel drag spike (CDtot > 0.08) raises ValueError
    with pytest.raises(ValueError, match="singularity"):
        fd.extract_body_interference(_make_runs(cd_beta=0.12), level="L1_full")

    # Asymmetric sideforce slope (CFy_slope_asym > 0.005) raises ValueError
    with pytest.raises(ValueError, match="singularity"):
        fd.extract_body_interference(_make_runs(cfy_asym=0.02), level="L1_full")


def test_longitudinal_and_lateral_eigen_physics(fd_record, r2_design):
    loit = fd_record["flight_conditions"]["loiter_20kft"]
    derivs = loit["derivatives_by_loading"]["takeoff_payload_on"]
    mass_in = fd_record["mass_inertia"]["takeoff_payload_on"]
    rho = float(loit["rho_slug_ft3"])
    v_fps = float(loit["v_tas_fps"])

    lon_base = fd.solve_longitudinal_modes(derivs, mass_in, r2_design, rho, v_fps)
    lat_base = fd.solve_lateral_modes(derivs, mass_in, r2_design, rho, v_fps)

    # Exact reproducibility against recorded loiter_20kft eigenvalues
    rec_lon = loit["modes_by_loading"]["takeoff_payload_on"]["longitudinal"]
    rec_lat = loit["modes_by_loading"]["takeoff_payload_on"]["lateral"]
    assert lon_base["short_period"]["omega_n_rad_s"] == pytest.approx(
        rec_lon["short_period"]["omega_n_rad_s"], rel=1e-12
    )
    assert lat_base["spiral"]["lambda_1_s"] == pytest.approx(
        rec_lat["spiral"]["lambda_1_s"], rel=1e-12
    )

    # Doubling |Cm_alpha| raises short-period natural frequency and CAP
    d_stiff_pitch = {**derivs, "Cm_alpha": 2.0 * derivs["Cm_alpha"]}
    lon_stiff = fd.solve_longitudinal_modes(d_stiff_pitch, mass_in, r2_design, rho, v_fps)
    assert lon_stiff["short_period"]["omega_n_rad_s"] > lon_base["short_period"]["omega_n_rad_s"]
    assert lon_stiff["short_period"]["cap_rad_s2_per_g"] > lon_base["short_period"]["cap_rad_s2_per_g"]

    # Making Cl_beta more negative stabilizes the spiral pole (lower lambda_1_s / larger T_2)
    d_more_dihedral = {**derivs, "Cl_beta": 1.5 * derivs["Cl_beta"]}
    lat_more = fd.solve_lateral_modes(d_more_dihedral, mass_in, r2_design, rho, v_fps)
    assert lat_more["spiral"]["lambda_1_s"] < lat_base["spiral"]["lambda_1_s"]
    if not lat_more["spiral"]["stable"]:
        assert lat_more["spiral"]["t_double_s"] > lat_base["spiral"]["t_double_s"]

    # Sufficient negative Cl_beta (past Cl_beta*Cn_r > Cl_r*Cn_beta) makes spiral strictly stable
    d_strong_dihedral = {**derivs, "Cl_beta": -0.15}
    lat_stable = fd.solve_lateral_modes(d_strong_dihedral, mass_in, r2_design, rho, v_fps)
    assert lat_stable["spiral"]["lambda_1_s"] < 0.0
    assert lat_stable["spiral"]["stable"] is True
    assert lat_stable["spiral"]["t_double_s"] is None
    assert lat_stable["spiral"]["t_half_s"] > 0.0

    # Doubling Cn_beta raises Dutch-roll frequency; doubling |Cl_p| shortens roll time constant
    lat_stiff_yaw = fd.solve_lateral_modes(
        {**derivs, "Cn_beta": 2.0 * derivs["Cn_beta"]}, mass_in, r2_design, rho, v_fps
    )
    assert lat_stiff_yaw["dutch_roll"]["omega_n_rad_s"] > lat_base["dutch_roll"]["omega_n_rad_s"]

    lat_high_damp = fd.solve_lateral_modes(
        {**derivs, "Cl_p": 2.0 * derivs["Cl_p"]}, mass_in, r2_design, rho, v_fps
    )
    assert lat_high_damp["roll_subsidence"]["tau_r_s"] < lat_base["roll_subsidence"]["tau_r_s"]


def test_grade_mil_std_1797_levels():
    def _make_modes(
        *,
        sp_zeta: float = 0.70,
        sp_cap: float = 1.00,
        ph_zeta: float = 0.08,
        dr_zeta: float = 0.18,
        dr_wn: float = 1.50,
        tau_r: float = 0.30,
        spiral_stable: bool = True,
        spiral_t2: float | None = None,
    ) -> tuple[dict, dict]:
        lon = {
            "short_period": {"zeta": sp_zeta, "cap_rad_s2_per_g": sp_cap},
            "phugoid": {"zeta": ph_zeta},
        }
        lat = {
            "dutch_roll": {
                "zeta": dr_zeta,
                "omega_n_rad_s": dr_wn,
                "zeta_omega_n_rad_s": dr_zeta * dr_wn,
            },
            "roll_subsidence": {"tau_r_s": tau_r},
            "spiral": {"stable": spiral_stable, "t_double_s": spiral_t2},
        }
        return lon, lat

    # Baseline all Level 1 in both Cat B and Cat C
    lon0, lat0 = _make_modes()
    for cat in ("B", "C"):
        g = fd.grade_mil_std_1797(lon0, lat0, cat)
        assert all(v == "Level 1" for v in g.values()), (cat, g)

    # Short period transitions (Cat B vs Cat C, Level 1 -> Level 2 -> Level 3)
    lon_sp_bc, lat_sp_bc = _make_modes(sp_zeta=0.32, sp_cap=0.12)
    assert fd.grade_mil_std_1797(lon_sp_bc, lat_sp_bc, "B")["short_period"] == "Level 1"
    assert fd.grade_mil_std_1797(lon_sp_bc, lat_sp_bc, "C")["short_period"] == "Level 2"

    lon_sp2, lat_sp2 = _make_modes(sp_zeta=0.25, sp_cap=0.50)
    g_sp2 = fd.grade_mil_std_1797(lon_sp2, lat_sp2, "B")
    assert g_sp2["short_period"] == "Level 2" and g_sp2["overall"] == "Level 2"

    lon_sp3, lat_sp3 = _make_modes(sp_zeta=0.15, sp_cap=0.50)
    g_sp3 = fd.grade_mil_std_1797(lon_sp3, lat_sp3, "B")
    assert g_sp3["short_period"] == "Level 3" and g_sp3["overall"] == "Level 3"

    # Phugoid transitions (Level 1 -> Level 2 -> Level 3)
    assert fd.grade_mil_std_1797(*_make_modes(ph_zeta=0.04), "B")["phugoid"] == "Level 1"
    assert fd.grade_mil_std_1797(*_make_modes(ph_zeta=0.02), "B")["phugoid"] == "Level 2"
    assert fd.grade_mil_std_1797(*_make_modes(ph_zeta=-0.01), "B")["phugoid"] == "Level 3"

    # Dutch roll transitions (Level 1 -> Level 2 -> Level 3)
    assert fd.grade_mil_std_1797(*_make_modes(dr_zeta=0.10, dr_wn=1.60), "B")["dutch_roll"] == "Level 1"
    assert fd.grade_mil_std_1797(*_make_modes(dr_zeta=0.05, dr_wn=1.20), "B")["dutch_roll"] == "Level 2"
    assert fd.grade_mil_std_1797(*_make_modes(dr_zeta=0.01, dr_wn=1.20), "B")["dutch_roll"] == "Level 3"

    # Roll subsidence transitions (Cat B 1.4 s vs Cat C 1.0 s, Level 2 <= 3.0 s, Level 3 > 3.0 s)
    assert fd.grade_mil_std_1797(*_make_modes(tau_r=1.2), "B")["roll_subsidence"] == "Level 1"
    assert fd.grade_mil_std_1797(*_make_modes(tau_r=1.2), "C")["roll_subsidence"] == "Level 2"
    assert fd.grade_mil_std_1797(*_make_modes(tau_r=2.5), "B")["roll_subsidence"] == "Level 2"
    assert fd.grade_mil_std_1797(*_make_modes(tau_r=3.5), "B")["roll_subsidence"] == "Level 3"

    # Spiral transitions (Cat B T2 >= 20 s vs Cat C T2 >= 12 s, Level 2 >= 8 s, Level 3 < 8 s)
    assert fd.grade_mil_std_1797(*_make_modes(spiral_stable=False, spiral_t2=15.0), "C")["spiral"] == "Level 1"
    assert fd.grade_mil_std_1797(*_make_modes(spiral_stable=False, spiral_t2=15.0), "B")["spiral"] == "Level 2"
    assert fd.grade_mil_std_1797(*_make_modes(spiral_stable=False, spiral_t2=9.0), "C")["spiral"] == "Level 2"
    assert fd.grade_mil_std_1797(*_make_modes(spiral_stable=False, spiral_t2=5.0), "B")["spiral"] == "Level 3"


def test_time_to_bank_and_crosswind_scaling(fd_record, r2_design):
    # 1. _solve_time_to_bank exact Newton residual < 1e-6 & monotonic decrease with p_ss
    for phi_deg, p_ss, tau_r in (
        (30.0, 0.56, 0.22),
        (45.0, 0.84, 0.16),
        (60.0, 1.30, 0.11),
    ):
        phi_rad = math.radians(phi_deg)
        t = fd._solve_time_to_bank(phi_rad, p_ss, tau_r)
        resid = abs(p_ss * (t - tau_r * (1.0 - math.exp(-t / tau_r))) - phi_rad)
        assert resid < 1e-6

    p_sweep = [0.3, 0.5, 0.8, 1.2, 1.8]
    times = [fd._solve_time_to_bank(math.radians(30.0), p, 0.20) for p in p_sweep]
    assert all(b < a for a, b in itertools.pairwise(times))
    assert math.isinf(fd._solve_time_to_bank(math.radians(30.0), 0.0, 0.20))

    # 2. Crosswind required rudder scales linearly with Cn_beta / |Cn_dr|
    app = fd_record["flight_conditions"]["approach_sl"]
    base_d = app["derivatives_by_loading"]["zero_fuel_payload_on"]
    lat_m = app["modes_by_loading"]["zero_fuel_payload_on"]["lateral"]
    mass_in = fd_record["mass_inertia"]["zero_fuel_payload_on"]
    rho = float(app["rho_slug_ft3"])
    v_fps = float(app["v_tas_fps"])

    # With Cn_da = 0, yaw moment balance gives exact dr/beta = Cn_beta / |Cn_dr|
    decoupled_base = {**base_d, "Cn_da": 0.0, "Cn_da_visc": 0.0}
    ratios_and_dr = []
    for cnb_scale, cndr_scale in ((0.75, 1.0), (1.0, 1.0), (1.5, 1.0), (1.0, 0.5)):
        d_mod = {
            **decoupled_base,
            "Cn_beta": decoupled_base["Cn_beta"] * cnb_scale,
            "Cn_dr": decoupled_base["Cn_dr"] * cndr_scale,
            "Cn_dr_visc": decoupled_base["Cn_dr_visc"] * cndr_scale,
        }
        res = fd.analyze_controls_and_crosswind(
            d_mod, lat_m, mass_in, r2_design, rho, v_fps, "C", use_viscous_factor=True
        )
        expected_ratio = d_mod["Cn_beta"] / abs(d_mod["Cn_dr_visc"])
        assert res["crosswind"]["dr_per_beta"] == pytest.approx(expected_ratio, rel=1e-12)
        ratios_and_dr.append((expected_ratio, res["crosswind"]["cases"]["15kt"]["delta_r_deg"]))

    # Exact linear proportionality between delta_r_15kt and Cn_beta / |Cn_dr|
    base_ratio, base_dr15 = ratios_and_dr[1]
    for ratio, dr15 in ratios_and_dr:
        assert dr15 / base_dr15 == pytest.approx(ratio / base_ratio, rel=1e-12)

    # On full coupled derivatives, doubling Cn_beta roughly doubles 15kt rudder & cuts max crosswind
    c_base = fd.analyze_controls_and_crosswind(
        base_d, lat_m, mass_in, r2_design, rho, v_fps, "C", use_viscous_factor=True
    )
    c_dbl = fd.analyze_controls_and_crosswind(
        {**base_d, "Cn_beta": 2.0 * base_d["Cn_beta"]},
        lat_m,
        mass_in,
        r2_design,
        rho,
        v_fps,
        "C",
        use_viscous_factor=True,
    )
    dr_ratio = c_dbl["crosswind"]["cases"]["15kt"]["delta_r_deg"] / c_base["crosswind"]["cases"]["15kt"]["delta_r_deg"]
    assert dr_ratio == pytest.approx(2.0, rel=0.05)
    assert c_dbl["crosswind"]["max_crosswind_kt"] < c_base["crosswind"]["max_crosswind_kt"]


# ==================================================================================================
# 2. Recorded flight_dynamics.json schema & physical invariants
# ==================================================================================================


def test_recorded_hashes_and_pd41_pd42_deltas(fd_record):
    expected_keys = {
        "generated_at",
        "inputs",
        "vspaero_meta",
        "pd41_pd42_deltas",
        "detailing_adjustments_comparison",
        "mass_inertia",
        "body_interference",
        "mesh_convergence_loiter",
        "flight_conditions",
        "ep4_dive_pullout",
        "figures",
    }
    assert expected_keys.issubset(fd_record.keys())

    inp = fd_record["inputs"]
    assert inp["design_sha256"] == fd._sha256(fd.R2_DESIGN)
    assert inp["ledger_sha256"] == fd._sha256(fd.R2_LEDGER)
    assert inp["spec007_cnbeta_sha256"] == fd._sha256(fd.SPEC007_CNBETA)
    assert inp["spec008_shaft_sha256"] == fd._sha256(fd.SPEC008_SHAFT)
    assert inp["r2_p8_sha256"] == fd._sha256(fd.R2_P8_JSON)

    deltas = fd_record["pd41_pd42_deltas"]
    assert deltas["vt_candidate"] == "vt_span_p10"
    assert deltas["vt_delta_lb"] > 3.0
    assert deltas["shaft_material"] == "7075_t6_aluminum"
    assert deltas["shaft_delta_lb"] > 4.0
    assert deltas["wing_washout_deg"] == 2.5
    assert deltas["wing_dihedral_deg"] == pytest.approx(2.0, abs=1e-12)
    cs = deltas["control_specs"]
    assert cs["elevator"]["cf_c"] == pytest.approx(0.35, abs=1e-12)
    assert cs["elevator"]["max_up_deg"] == pytest.approx(-28.0, abs=1e-12)
    assert cs["rudder"]["cf_c"] == pytest.approx(0.40, abs=1e-12)
    assert cs["rudder"]["max_deg"] == pytest.approx(30.0, abs=1e-12)


def test_mass_inertia_monotonic_and_raymer_sanity(fd_record):
    mi = fd_record["mass_inertia"]
    expected_states = (
        "takeoff_payload_on",
        "loiter_mid_payload_on",
        "zero_fuel_payload_on",
        "payload_off_with_ballast",
    )
    assert set(mi) == set(expected_states)

    # Strictly monotonic weights across loading states
    weights = [mi[k]["weight_lb"] for k in expected_states]
    assert all(a > b for a, b in itertools.pairwise(weights)), weights

    # Wing fuel burn strictly lowers roll moment of inertia I_xx
    assert mi["takeoff_payload_on"]["I_xx_slug_ft2"] > mi["loiter_mid_payload_on"]["I_xx_slug_ft2"]
    assert mi["loiter_mid_payload_on"]["I_xx_slug_ft2"] > mi["zero_fuel_payload_on"]["I_xx_slug_ft2"]

    for state, mv in mi.items():
        assert mv["wing_dihedral_deg"] == pytest.approx(2.0, abs=1e-12), state
        assert mv["y_cg_ft"] == pytest.approx(0.0, abs=1e-12), state
        assert mv["I_zz_slug_ft2"] > mv["I_yy_slug_ft2"] > mv["I_xx_slug_ft2"] > 0.0, state
        # Positive I_xz (+x fwd, +z down) driven by dorsal vertical tail and low wing
        assert mv["I_xz_slug_ft2"] > 0.0, state
        # Raymer Table 16.1 cross-check ratios stay physically reasonable
        rc = mv["raymer_table16_1_check"]
        for rk in ("ratio_Ixx", "ratio_Iyy", "ratio_Izz"):
            assert 0.5 < rc[rk] < 2.2, (state, rk, rc[rk])


def test_body_interference_matches_spec007_cnbeta(fd_record):
    spec007 = json.loads(fd.SPEC007_CNBETA.read_text(encoding="utf-8"))
    vt_p10 = next(c for c in spec007["sizing_candidates"] if c["name"] == "vt_span_p10")
    spec007_cnb = float(vt_p10["vspaero_L2_aft_cg_with_dw"]["Cn_beta_per_rad"])
    assert fd_record["pd41_pd42_deltas"]["spec007_L2_cn_beta_per_rad"] == pytest.approx(
        spec007_cnb, rel=1e-12
    )

    body = fd_record["body_interference"]
    l1_cnb = float(body["full_beta"]["Cn_beta"])
    l2_cnb = float(body["L2_full_beta_crosscheck"]["full_Cn_beta"])
    # +2.0 deg wing dihedral shifts wing-body-VT crossflow slightly vs 0 deg Spec 007 baseline (< 0.008 /rad)
    assert abs(l1_cnb - spec007_cnb) < 0.008, (l1_cnb, spec007_cnb)
    assert abs(l2_cnb - spec007_cnb) < 0.008, (l2_cnb, spec007_cnb)
    assert l1_cnb > 0.070 and l2_cnb > 0.075

    # Fuselage + sponsons + turret destabilize in pitch (dCm_alpha > 0) and yaw (dCn_beta < 0)
    inc = body["body_sponson_turret_deltas"]
    assert inc["dCm_alpha"] > 0.0
    assert inc["dCn_beta"] < 0.0


def test_mesh_convergence_vlm_stab_tight(fd_record):
    mc = fd_record["mesh_convergence_loiter"]
    assert mc["L2_panels"] > mc["L1_panels"] > 0

    deltas = mc["deltas_pct"]
    for key in ("CL_alpha", "Cm_q", "Cl_p", "Cn_r", "Cm_de", "Cl_da", "Cn_dr"):
        assert abs(deltas[key]) < 5.0, (key, deltas[key])


def test_bare_airframe_modes_level1_and_no_level3(fd_record):
    fcs = fd_record["flight_conditions"]
    assert set(fcs) == {"approach_sl", "loiter_20kft", "cruise_20kft", "vc_sl"}

    n_points = 0
    for cname, cdata in fcs.items():
        for lk in ("takeoff_payload_on", "zero_fuel_payload_on"):
            n_points += 1
            fq = cdata["fq_by_loading"][lk]
            # With +2.0 deg wing dihedral + PD-41 vt_span_p10, all 5 bare-airframe modes are 8/8 Level 1
            for mode in ("short_period", "phugoid", "dutch_roll", "roll_subsidence", "spiral", "overall"):
                assert fq[mode] == "Level 1", (cname, lk, mode, fq[mode])

            modes = cdata["modes_by_loading"][lk]
            assert modes["longitudinal"]["short_period"]["stable"] is True
            assert modes["longitudinal"]["phugoid"]["stable"] is True
            assert modes["lateral"]["dutch_roll"]["stable"] is True
            assert modes["lateral"]["roll_subsidence"]["stable"] is True
    assert n_points == 8


def test_control_authority_roll_crosswind_and_ep4_pullout(fd_record):
    fcs = fd_record["flight_conditions"]

    # Roll time-to-30 deg passes MIL-STD-1797A Level 1 across all 4 conditions & both CG loadings
    for cname, cdata in fcs.items():
        for lk in ("takeoff_payload_on", "zero_fuel_payload_on"):
            ct = cdata["controls_by_loading"][lk]["viscous_0p85"]
            ar = ct["aileron_roll"]
            assert ar["passes_level1_t30"] is True, (cname, lk, ar)
            assert ar["t_30_s"] <= ar["t_30_req_s"], (cname, lk, ar)

            el = ct["elevator"]
            assert el["trim_within_limits"] is True, (cname, lk, el["trim_1g"])
            assert el["rotation_within_limits"] is True, (cname, lk, el["takeoff_rotation_de_deg"])
            assert -28.0 <= el["takeoff_rotation_de_deg"] <= 20.0, (cname, lk)
            assert el["takeoff_rotation_margin_deg"] >= 4.0, (cname, lk, el["takeoff_rotation_margin_deg"])

    # Adjusted c_r/c_v=0.40 (+-30 deg) clears 15, 20, and 25 kt direct 90-deg approach crosswind
    for lk in ("takeoff_payload_on", "zero_fuel_payload_on"):
        cw = fcs["approach_sl"]["controls_by_loading"][lk]["viscous_0p85"]["crosswind"]
        for k_cw in ("15kt", "20kt", "25kt"):
            assert cw["cases"][k_cw]["within_limits"] is True, (lk, k_cw, cw["cases"][k_cw])
        assert cw["max_crosswind_kt"] >= 25.0, (lk, cw["max_crosswind_kt"])
        assert cw["limiting_axis"] == "rudder_30deg", (lk, cw["limiting_axis"])

    # EP-4 dive pull-out recovers cleanly below V_D and within elevator authority
    ep4 = fd_record["ep4_dive_pullout"]
    assert ep4["recovery_time_to_level_s"] < 4.1
    assert ep4["recovery_time_to_level_s"] < ep4["ep4_time_to_vd_s"]
    assert ep4["peak_speed_during_recovery_kt"] < 165.0
    assert ep4["peak_speed_during_recovery_kt"] < ep4["v_d_kt"]
    assert ep4["clears_ep4_time_and_vd"] is True
    assert ep4["elevator_within_limits"] is True
    assert -28.0 <= ep4["elevator_required_deg"] <= 20.0


def test_detailing_adjustments_comparison_improvements(fd_record):
    comp = fd_record["detailing_adjustments_comparison"]
    assert {"baseline_0p0deg", "selected_2p0deg", "trade_2p5deg"}.issubset(comp.keys())

    base = comp["baseline_0p0deg"]
    sel = comp["selected_2p0deg"]
    t25 = comp["trade_2p5deg"]

    # Selected +2.0 deg achieves 8/8 overall Level 1, beating both 0.0 deg baseline and +2.5 deg trade
    assert sel["n_l1_overall"] == 8 and sel["n_l1_spiral"] == 8 and sel["n_l1_dutch_roll"] == 8
    assert base["n_l1_overall"] < sel["n_l1_overall"]
    assert t25["n_l1_overall"] < sel["n_l1_overall"]
    assert sel["min_dr_zeta_wn_rad_s"] >= 0.15
    assert t25["min_dr_zeta_wn_rad_s"] < 0.15  # confirms spiral-vs-DR coupling at +2.5 deg

    # Elevator rotation margin and approach crosswind capability improve substantially vs baseline
    assert sel["takeoff_rotation_margin_deg"] > base["takeoff_rotation_margin_deg"] + 4.0
    assert sel["approach_max_crosswind_kt"] > base["approach_max_crosswind_kt"] + 8.0
    assert sel["approach_25kt_within_limits"] is True
    assert base["approach_25kt_within_limits"] is False


# ==================================================================================================
# 3. Report, figures, standalone --reuse-vspaero, and protected-path invariants
# ==================================================================================================


def test_report_reproducible_byte_for_byte(fd_record):
    assert REPORT_PATH.exists(), REPORT_PATH
    fig_dir_rel = str(Path("figures") / FIG_DIR.name)
    rendered = fd.render_report(fd_record, fig_dir_rel)
    assert REPORT_PATH.read_text(encoding="utf-8") == rendered


def test_figures_and_sidecars_exist_and_nonempty():
    for stem in ("eigenvalues_and_fq", "control_and_crosswind"):
        png = FIG_DIR / f"{stem}.png"
        side = FIG_DIR / f"{stem}.json"
        assert png.exists() and side.exists(), stem
        assert png.stat().st_size > 10 * 1024, (stem, png.stat().st_size)
        assert side.stat().st_size > 0, stem
        meta = json.loads(side.read_text(encoding="utf-8"))
        assert meta["figure"] == f"{stem}.png"


def test_run_all_reuse_standalone_tmp_path(fd_record, tmp_path):
    assert VSPAERO_RAW_PATH.exists(), VSPAERO_RAW_PATH
    shutil.copy2(VSPAERO_RAW_PATH, tmp_path / "vspaero_fd.json")

    fig_dir = tmp_path / "figs"
    rep_path = tmp_path / "rep.md"
    rebuilt = fd.run_all(
        out_dir=tmp_path,
        fig_dir=fig_dir,
        report_path=rep_path,
        reuse_vspaero=True,
    )

    assert (tmp_path / "flight_dynamics.json").exists()
    assert rep_path.exists() and rep_path.stat().st_size > 0
    for stem in ("eigenvalues_and_fq", "control_and_crosswind"):
        p_png = fig_dir / f"{stem}.png"
        p_json = fig_dir / f"{stem}.json"
        assert p_png.exists() and p_png.stat().st_size > 10 * 1024
        assert p_json.exists() and p_json.stat().st_size > 0

    for key in (
        "inputs",
        "vspaero_meta",
        "pd41_pd42_deltas",
        "detailing_adjustments_comparison",
        "mass_inertia",
        "body_interference",
        "mesh_convergence_loiter",
        "flight_conditions",
        "ep4_dive_pullout",
    ):
        assert rebuilt[key] == fd_record[key], key


def test_protected_paths_untouched():
    res = subprocess.run(
        [
            "git",
            "status",
            "--porcelain",
            "--",
            "data/task12/ledger_r2.yaml",
            "data/task12/o1_su2_polar_validation.yaml",
            "runs/t12_o1_val/",
            "runs/task12/pd/",
        ],
        cwd=REPO,
        check=True,
        capture_output=True,
        text=True,
    )
    assert res.stdout.strip() == "", res.stdout
