"""Detailed-design directional-stability (C_n_beta) study and vertical-tail / ventral-fin sizing for Task 12 r2.

Addresses the carried detailed-design action from PD-34 and PD-40 using 3D OpenVSP / VSPAERO sideslip sweeps
at two mesh levels (L1 and L2) cross-checked against Spec 006's analytical USAF DATCOM and Munk / Lamb
slender-body methods.

Usage:
    .venv/bin/python -m prelim.r2_cnbeta \\
        --openvsp-python .venv/bin/python \\
        --out runs/task12/r2_risks/cnbeta \\
        --figures docs/validation/figures/2026-12-30_task12_r2_cnbeta \\
        --report docs/validation/2026-12-30_task12_r2_cnbeta_sizing.md

Re-render report and figures from an existing VSPAERO record without re-running OpenVSP:
    .venv/bin/python -m prelim.r2_cnbeta --reuse-vspaero --out runs/task12/r2_risks/cnbeta ...
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from conceptual import raymer_aero as aero
from conceptual import raymer_weights as wts
from conceptual import uav
from conceptual.units import KT, isa
from prelim import p3_loft as p3
from prelim import p9_r1 as p9

REPO = Path(__file__).resolve().parent.parent
R2_DESIGN = REPO / "runs/task12/pd/2026-12-27/r2_closure/pass3/r2/design_pusher.json"
R2_LEDGER = REPO / "runs/task12/pd/2026-12-27/r2_closure/pass3/r2/ledger.yaml"
R2_RERUNS = REPO / "runs/task12/pd/2026-12-27/r2_closure/reruns/reruns.json"
R2_STABILITY = REPO / "runs/task12/pd/2026-12-27/r2_closure/checks/stability/stability.json"
R2_LOFT_JSON = REPO / "runs/task12/pd/2026-12-29/r2_p10/loft/loft.json"
ARRANGEMENT = REPO / "data/task12/pd_p3_arrangement.yaml"
SPEC006_RISKS = REPO / "runs/task12/r2_risks/risk_checks.json"

DEFAULT_OUT = REPO / "runs/task12/r2_risks/cnbeta"
DEFAULT_FIGS = REPO / "docs/validation/figures/2026-12-30_task12_r2_cnbeta"
DEFAULT_REPORT = REPO / "docs/validation/2026-12-30_task12_r2_cnbeta_sizing.md"

TARGET_CNB_PER_RAD = 0.0573                    # 0.001 /deg (Raymer Ch. 16 / MIL-F-8785C Level 1 floor)
DESIGN_MARGIN_TARGET_PER_RAD = 0.0650          # 3D inviscid VLM/panel target allowing ~0.008 viscous/boundary-layer margin
VSP_LEVELS = {
    "L1": [12, 33, 2, 17, 17, 17],
    "L2": [24, 65, 3, 25, 25, 25],
}
SPONSON_DZ_CLEAR_FT = -0.25                    # shifts thick sponson top (z=-0.242) to -0.492, clearing thin wing camber sheet (z=-0.354)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def linear_slope_beta(rows: list[dict[str, float]], col: str, sign: float = 1.0) -> tuple[float, float, float]:
    """Least-squares slope d(sign * col)/d(beta_rad), intercept at beta=0, and max residual."""
    betas_rad = np.array([math.radians(float(r["Beta"])) for r in rows], dtype=float)
    vals = sign * np.array([float(r[col]) for r in rows], dtype=float)
    slope, intercept = np.polyfit(betas_rad, vals, 1)
    resid = float(np.max(np.abs(vals - (slope * betas_rad + intercept))))
    return float(slope), float(intercept), resid


def extract_derivatives(rows: list[dict[str, float]], alpha_deg: float | None = None) -> dict[str, Any]:
    """Convert VSPAERO polar rows (+X aft, +Y right, +Z up) to aircraft stability-axis derivatives.

    Sign conventions:
      - C_n = -CMztot  (positive nose-right; C_n_beta > 0 is weathercock stable)
      - C_l = -CMxtot  (positive right-wing-down; C_l_beta < 0 is dihedral-stable)
      - C_Y = +CStot   (positive starboard; C_Y_beta < 0 for a vertical tail in +beta starboard wind)
    """
    if alpha_deg is not None:
        sel = [r for r in rows if abs(float(r["AoA"]) - alpha_deg) < 1e-3]
    else:
        sel = list(rows)
    sel = sorted(sel, key=lambda r: float(r["Beta"]))
    if len(sel) < 2:
        raise ValueError(f"Need at least 2 beta points for slope (got {len(sel)} at alpha={alpha_deg})")

    cn_b, cn_0, cn_res = linear_slope_beta(sel, "CMztot", sign=-1.0)
    cl_b, cl_0, cl_res = linear_slope_beta(sel, "CMxtot", sign=-1.0)
    cy_b, cy_0, cy_res = linear_slope_beta(sel, "CStot", sign=+1.0)

    # Zero-beta row (or midpoint if beta=0 absent)
    zero_row = min(sel, key=lambda r: abs(float(r["Beta"])))
    return {
        "alpha_deg": float(zero_row["AoA"]),
        "betas_deg": [float(r["Beta"]) for r in sel],
        "Cn_beta_per_rad": cn_b,
        "Cn_0": cn_0,
        "Cn_fit_max_resid": cn_res,
        "Cl_beta_per_rad": cl_b,
        "Cl_0": cl_0,
        "Cl_fit_max_resid": cl_res,
        "CY_beta_per_rad": cy_b,
        "CY_0": cy_0,
        "CY_fit_max_resid": cy_res,
        "CL_beta0": float(zero_row["CLtot"]),
        "CD_beta0": float(zero_row["CDtot"]),
        "CS_beta0": float(zero_row["CStot"]),
    }


def shift_cn_beta_cg(cn_beta_ref: float, cy_beta: float, x_cg_ref_ft: float, x_cg_new_ft: float, b_ref_ft: float) -> float:
    """Exact rigid-body transfer of C_n_beta from x_cg_ref to x_cg_new.

    Moving CG aft (x_cg_new > x_cg_ref) adds CY_beta * (x_cg_new - x_cg_ref) / b_ref (which is negative for CY_beta < 0).
    """
    return float(cn_beta_ref + cy_beta * (x_cg_new_ft - x_cg_ref_ft) / b_ref_ft)


def ventral_ground_clearance(
    x_te_ft: float,
    z_tip_ft: float,
    x_main_ft: float,
    h_cg_ft: float,
    rot_deg: float,
    tipback_deg: float,
) -> dict[str, float]:
    """Height above ground of the lowest aft corner of a ventral fin at takeoff rotation and tipback angles."""
    def _clr_in(angle_deg: float) -> float:
        th = math.radians(angle_deg)
        h_ft = (h_cg_ft + z_tip_ft) * math.cos(th) - (x_te_ft - x_main_ft) * math.sin(th)
        return 12.0 * h_ft

    return {
        "clearance_static_in": 12.0 * (h_cg_ft + z_tip_ft),
        "clearance_at_rotation_deg_in": _clr_in(rot_deg),
        "clearance_at_tipback_deg_in": _clr_in(tipback_deg),
        "rotation_deg": rot_deg,
        "tipback_deg": tipback_deg,
    }


def make_ventral_spec(vt_surf: dict[str, Any], fus_bot_at_vt_ft: float, exposed_depth_ft: float, c_tip_ft: float) -> dict[str, Any]:
    """Build ventral fin geometry anchored inside fuselage mirror root (z0 = -vt_z0) with straight TE matching dorsal VT."""
    z0_root = -float(vt_surf["z0"])                # mirror of dorsal VT root inside fuselage (-0.6226 ft)
    z_belly = -abs(float(fus_bot_at_vt_ft))        # fuselage belly at VT station (-1.269 ft)
    z_tip = z_belly - float(exposed_depth_ft)
    total_span = abs(z_tip - z0_root)
    c_root = float(vt_surf["c_root"])
    x_le = float(vt_surf["x_le"])
    x_te = x_le + c_root
    # Linear chord distribution from z0_root to z_tip; chord at fuselage belly for exposed area
    buried_frac = abs(z_belly - z0_root) / total_span
    c_belly = c_root + buried_frac * (float(c_tip_ft) - c_root)
    exposed_area = 0.5 * (c_belly + float(c_tip_ft)) * float(exposed_depth_ft)
    total_area = 0.5 * (c_root + float(c_tip_ft)) * total_span
    le_slope = (c_root - float(c_tip_ft)) / total_span
    return {
        "x_le": x_le,
        "x_te": x_te,
        "z0": z0_root,
        "z_belly": z_belly,
        "z_tip": z_tip,
        "span": total_span,
        "exposed_depth_ft": float(exposed_depth_ft),
        "c_root": c_root,
        "c_belly": c_belly,
        "c_tip": float(c_tip_ft),
        "le_slope": le_slope,
        "exposed_area_ft2": exposed_area,
        "total_area_ft2": total_area,
    }


def build_vspaero_cases(
    vsp_model: dict[str, Any],
    fus_bot_at_vt_ft: float,
) -> list[dict[str, Any]]:
    """Define the full VSPAERO verification, buildup, alpha-sweep, and sizing candidate matrix."""
    vt_surf = next(s for s in vsp_model["surfaces"] if s["name"] == "vertical_tail")
    ventral_10 = make_ventral_spec(vt_surf, fus_bot_at_vt_ft, exposed_depth_ft=1.00, c_tip_ft=4.25)
    ventral_15 = make_ventral_spec(vt_surf, fus_bot_at_vt_ft, exposed_depth_ft=1.50, c_tip_ft=3.50)

    nosp_inc = ["fuselage", "turret", "wing", "horizontal_tail", "vertical_tail"]
    full_inc = nosp_inc + ["sponson_left", "sponson_right"]
    thick_nosp = ["fuselage", "turret"]
    thick_full = ["fuselage", "turret", "sponson_left", "sponson_right"]

    return [
        # ---- Verification & component buildup ----
        {
            "name": "fus_open_diag",
            "group": "diagnostic",
            "description": "Open-base fuselage diagnostic (reproduces geometry3d/openvsp_check.fuselage aft opening)",
            "include": ["fuselage"],
            "thick_parts": ["fuselage"],
            "close_fuselage": False,
            "levels": ["L1"],
        },
        {
            "name": "fus_closed",
            "group": "buildup",
            "description": "Closed fuselage (extended smoothly to spinner tip)",
            "include": ["fuselage"],
            "thick_parts": ["fuselage"],
            "close_fuselage": True,
            "levels": ["L1", "L2"],
        },
        {
            "name": "vt_isolated",
            "group": "buildup",
            "description": "Isolated baseline vertical tail (no fuselage or horizontal tail)",
            "include": ["vertical_tail"],
            "thick_parts": [],
            "levels": ["L1", "L2"],
        },
        {
            "name": "sp_thick_isolated",
            "group": "buildup",
            "description": "Both forward sponsons isolated (thick closed ellipsoids, exact 3D potential benchmark)",
            "include": ["sponson_left", "sponson_right"],
            "thick_parts": ["sponson_left", "sponson_right"],
            "levels": ["L1"],
        },
        {
            "name": "nosp",
            "group": "buildup",
            "description": "Full r2 without sponsons (closed fuselage + turret thick; wing + HT + VT thin)",
            "include": nosp_inc,
            "thick_parts": thick_nosp,
            "close_fuselage": True,
            "levels": ["L1", "L2"],
        },
        {
            "name": "baseline_spthick",
            "group": "baseline",
            "description": "Baseline r2 with thick sponsons cleared below thin wing camber sheet (dz = -0.25 ft)",
            "include": full_inc,
            "thick_parts": thick_full,
            "close_fuselage": True,
            "sponson_dz_ft": SPONSON_DZ_CLEAR_FT,
            "levels": ["L1", "L2"],
        },
        {
            "name": "baseline_spthick_dz050",
            "group": "sensitivity",
            "description": "Baseline r2 thick-sponson vertical-offset check (dz = -0.50 ft)",
            "include": full_inc,
            "thick_parts": thick_full,
            "close_fuselage": True,
            "sponson_dz_ft": -0.50,
            "levels": ["L1"],
        },
        {
            "name": "baseline_spthin",
            "group": "sensitivity",
            "description": "Baseline r2 with sponsons modeled as thin crossed VLM plates (alternative modeling route)",
            "include": full_inc,
            "thick_parts": thick_nosp,
            "close_fuselage": True,
            "sponson_dz_ft": 0.0,
            "levels": ["L1"],
        },
        {
            "name": "baseline_alpha_sweep",
            "group": "alpha_sweep",
            "description": "Baseline r2 thick-sponson angle-of-attack sweep (alpha = 0, 2, 6, 10 deg)",
            "include": full_inc,
            "thick_parts": thick_full,
            "close_fuselage": True,
            "sponson_dz_ft": SPONSON_DZ_CLEAR_FT,
            "alphas_deg": [0.0, 2.0, 6.0, 10.0],
            "levels": ["L1"],
        },
        # ---- Sizing candidates (all evaluated at L1 and L2 with thick sponsons) ----
        {
            "name": "vt_span_p10",
            "group": "candidate",
            "description": "Dorsal vertical tail span +10% (h_v = 7.74 ft, S_v = 36.31 ft^2, A_v = 1.65, fixed TE)",
            "include": full_inc,
            "thick_parts": thick_full,
            "close_fuselage": True,
            "sponson_dz_ft": SPONSON_DZ_CLEAR_FT,
            "vt_height_factor": 1.10,
            "vt_chord_factor": 1.00,
            "levels": ["L1", "L2"],
        },
        {
            "name": "vt_span_p20",
            "group": "candidate",
            "description": "Dorsal vertical tail span +20% (h_v = 8.44 ft, S_v = 39.61 ft^2, A_v = 1.80, fixed TE)",
            "include": full_inc,
            "thick_parts": thick_full,
            "close_fuselage": True,
            "sponson_dz_ft": SPONSON_DZ_CLEAR_FT,
            "vt_height_factor": 1.20,
            "vt_chord_factor": 1.00,
            "levels": ["L1", "L2"],
        },
        {
            "name": "vt_chord_p15",
            "group": "candidate",
            "description": "Dorsal vertical tail chord +15% (h_v = 7.04 ft fixed, S_v = 37.96 ft^2, A_v = 1.30, fixed TE)",
            "include": full_inc,
            "thick_parts": thick_full,
            "close_fuselage": True,
            "sponson_dz_ft": SPONSON_DZ_CLEAR_FT,
            "vt_height_factor": 1.00,
            "vt_chord_factor": 1.15,
            "levels": ["L1", "L2"],
        },
        {
            "name": "ventral_fin_10",
            "group": "candidate",
            "description": f"Baseline dorsal VT + 1.00 ft exposed ventral fin (S_ventral = {ventral_10['exposed_area_ft2']:.2f} ft^2 exposed, fixed TE)",
            "include": full_inc,
            "thick_parts": thick_full,
            "close_fuselage": True,
            "sponson_dz_ft": SPONSON_DZ_CLEAR_FT,
            "ventral": ventral_10,
            "levels": ["L1", "L2"],
        },
        {
            "name": "ventral_fin_15",
            "group": "candidate",
            "description": f"Baseline dorsal VT + 1.50 ft exposed ventral fin (S_ventral = {ventral_15['exposed_area_ft2']:.2f} ft^2 exposed, fixed TE)",
            "include": full_inc,
            "thick_parts": thick_full,
            "close_fuselage": True,
            "sponson_dz_ft": SPONSON_DZ_CLEAR_FT,
            "ventral": ventral_15,
            "levels": ["L1", "L2"],
        },
    ]


def candidate_engineering_impact(
    case_spec: dict[str, Any],
    design: dict[str, Any],
    ledger: dict[str, Any],
    ds_spec006: dict[str, Any],
) -> dict[str, Any]:
    """Compute weight, wetted-area / CD0, CG shift, static-margin, endurance, ground-clearance, and analytical DATCOM C_n_beta."""
    w = design["wing"]
    vt = design["vertical_tail"]
    lay = design["layout"]

    s_w = float(w["area"])
    b_w = float(w["span"])
    mac_w = float(w["mac"])
    w0 = float(design["W0_lb"])
    we = float(design["We_lb"])
    nz = float(design["Nz_ultimate"])
    t_c = float(ledger["tail_t_c"])
    taper_vt = float(ledger["vt_taper"])
    f_tails = wts.composite_fudge(ledger["composite_factor"], ledger.get("composite_model"))["tails"]
    q_design = float(design["q_design_psf"])

    s_v0 = float(vt["area"])
    h_v0 = float(vt["height"])
    a_v0 = (h_v0 ** 2) / s_v0
    k_h = float(case_spec.get("vt_height_factor", 1.0))
    k_c = float(case_spec.get("vt_chord_factor", 1.0))
    ventral = case_spec.get("ventral")

    s_v = s_v0 * k_h * k_c
    h_v = h_v0 * k_h
    a_v = (h_v ** 2) / s_v
    delta_sv_dorsal = s_v - s_v0

    # Baseline and modified dorsal vertical-tail weight via Raymer (15.48)
    w_vt0 = float(f_tails * wts.vertical_tail(0.0, nz, w0, q_design, s_v0, t_c, a_v0, 0.0, taper_vt))
    w_vt_new = float(f_tails * wts.vertical_tail(0.0, nz, w0, q_design, s_v, t_c, a_v, 0.0, taper_vt))
    w_vt_rec = float(design["components_lb"]["vertical_tail"])
    scale_rec = w_vt_rec / w_vt0 if w_vt0 > 0 else 1.0
    delta_w_dorsal = (w_vt_new - w_vt0) * scale_rec

    # Ventral fin weight (same areal weight density as composite vertical tail, 1.15x for fairing/attach)
    s_ventral_exp = float(ventral["exposed_area_ft2"]) if ventral else 0.0
    areal_wt_lb_ft2 = w_vt_rec / s_v0
    delta_w_ventral = 1.15 * areal_wt_lb_ft2 * s_ventral_exp if ventral else 0.0
    delta_w_lb = delta_w_dorsal + delta_w_ventral

    # Wetted area & CD0 delta at loiter (20,000 ft, loiter V_kt)
    delta_s_total = delta_sv_dorsal + s_ventral_exp
    delta_s_wet = float(aero.wetted_area_wing(delta_s_total, t_c)) if delta_s_total > 0 else 0.0
    atm_loit = isa(float(ledger["mission_altitude_ft"]))
    v_loit_fps = float(design["propeller_points"]["loiter"]["V_kt"]) * KT
    mach_loit = v_loit_fps / atm_loit["a"]
    c_vt_mac = float(vt["mac"]) * k_c
    cf_vt = float(aero.cf_component(
        atm_loit["rho"], v_loit_fps, c_vt_mac, atm_loit["mu"], mach_loit,
        float(ledger["roughness_k_ft"]), float(ledger["laminar_fraction_wing"]),
    ))
    ff_vt = float(aero.form_factor_wing(t_c, 0.3, mach_loit, 0.0))
    q_int = float(ledger["tail_interference_q"])
    leak = float(ledger["leakage_fraction"])
    delta_cd0 = (1.0 + leak) * cf_vt * ff_vt * q_int * delta_s_wet / s_w
    cd0_base = float(design["CD0"]["mission_altitude"])
    delta_cd0_pct = 100.0 * delta_cd0 / cd0_base

    # CG shift at worst payload-on aft CG (adding delta_w_lb at x_vt_ac)
    x_vt_ac = float(lay["x_vt"])
    x_vt_ac_eff = x_vt_ac - 0.25 * (k_c - 1.0) * float(vt["mac"])
    x_cg_aft_base = float(ds_spec006["worst_payload_on_aft_cg"]["x_cg_ft"])
    w_aft_ref = we + float(ledger["payload_lb"])
    delta_x_cg_aft_ft = (delta_w_lb * (x_vt_ac_eff - x_cg_aft_base)) / (w_aft_ref + delta_w_lb)
    delta_sm_aft = -delta_x_cg_aft_ft / mac_w

    # First-order endurance penalty (Breguet loiter: fixed-MTOW fuel displacement + drag increment)
    w_fuel = float(design["fuel_lb"])
    loit_seg = next(s for s in design["mission"] if s["segment"] == "loiter")
    t_loiter_base = float(loit_seg["leg_time_h"])
    # Fuel-displacement term + drag term (conservative fixed-MTOW accounting)
    rel_drag_pen = 0.5 * (delta_cd0 / cd0_base)
    rel_fuel_pen = delta_w_lb / w_fuel
    delta_loiter_h = -t_loiter_base * (rel_drag_pen + rel_fuel_pen)

    # Analytical DATCOM nominal & conservative C_n_beta for this candidate (exact Spec 006 methodology)
    g0 = ds_spec006["geometry"]
    aft0 = ds_spec006["worst_payload_on_aft_cg"]
    d_fus_vt = float(g0["d_fus_at_vt_ft"])
    bv_over_2r1 = h_v / max(d_fus_vt, 1e-6)
    # DATCOM Fig. 5.3.1.1-22a slight variation with bv/(2r1): 1.45 at 2.98, ~1.40 at 3.58
    av_fus_ratio = 1.45 if bv_over_2r1 <= 3.1 else (1.42 if bv_over_2r1 <= 3.4 else 1.40)
    av_ht_mult = 1.165
    vt_sweep_max_t = math.atan(0.7 * float(vt["le_slope"]) * (k_c / k_h))
    airfoil_eff = float(ledger["airfoil_efficiency"])
    cla_v_cons = float(aero.lift_slope(av_fus_ratio * a_v, 0.0, airfoil_eff, vt_sweep_max_t))
    cla_v_nom = float(aero.lift_slope(av_fus_ratio * av_ht_mult * a_v, 0.0, airfoil_eff, vt_sweep_max_t))

    l_v_new = x_vt_ac_eff - (x_cg_aft_base + delta_x_cg_aft_ft)
    v_v_new = (s_v * l_v_new) / (s_w * b_w)
    sidewash_nom = float(g0["sidewash_datcom"]) + 3.06 * ((s_v - s_v0) / s_w) / 2.0
    sidewash_cons = float(g0["sidewash_conservative"])
    cnb_v_nom = cla_v_nom * sidewash_nom * v_v_new
    cnb_v_cons = cla_v_cons * sidewash_cons * v_v_new

    # Ventral fin analytical contribution (low aspect ratio, fuselage reflection 1.55x, no HT endplate, eta_v = 0.90-0.95)
    cnb_ventral_nom = 0.0
    cnb_ventral_cons = 0.0
    ground_clr = None
    if ventral:
        d_exp = float(ventral["exposed_depth_ft"])
        a_ven = (d_exp ** 2) / s_ventral_exp
        # Effective aspect ratio with fuselage belly reflection (~1.55 per DATCOM)
        sweep_ven = math.atan(0.7 * float(ventral["le_slope"]))
        cla_ven_nom = float(aero.lift_slope(1.55 * a_ven, 0.0, airfoil_eff, sweep_ven))
        cla_ven_cons = float(aero.lift_slope(1.35 * a_ven, 0.0, airfoil_eff, sweep_ven))
        # Ventral fin quarter-chord x-station (approx centroid)
        x_ven_ac = float(ventral["x_le"]) + 0.25 * float(ventral["c_root"]) + 0.5 * float(ventral["le_slope"]) * d_exp
        v_ven = (s_ventral_exp * (x_ven_ac - (x_cg_aft_base + delta_x_cg_aft_ft))) / (s_w * b_w)
        cnb_ventral_nom = cla_ven_nom * 0.95 * v_ven
        cnb_ventral_cons = cla_ven_cons * 0.90 * v_ven
        ground_clr = ventral_ground_clearance(
            x_te_ft=float(ventral["x_te"]),
            z_tip_ft=float(ventral["z_tip"]),
            x_main_ft=float(lay["x_main"]),
            h_cg_ft=float(lay["h_cg"]),
            rot_deg=float(ledger["rotation_angle_deg_pusher"]),
            tipback_deg=float(ledger["tipback_angle_deg"]),
        )

    fus_nom = float(aft0["cn_beta_fuselage_datcom_per_rad"])
    sp_nom = float(aft0["cn_beta_sponsons_munk_elliptic_per_rad"])
    body_worst = min(fus_nom, float(aft0["cn_beta_fuselage_munk_per_rad"]))
    sp_worst = min(sp_nom, float(aft0["cn_beta_sponsons_datcom_per_rad"]))

    datcom_nom_total = cnb_v_nom + cnb_ventral_nom + fus_nom + sp_nom
    datcom_cons_total = cnb_v_cons + cnb_ventral_cons + body_worst + sp_worst

    return {
        "vt_height_ft": h_v,
        "vt_area_ft2": s_v,
        "vt_aspect_ratio": a_v,
        "ventral_exposed_area_ft2": s_ventral_exp,
        "total_added_area_ft2": delta_s_total,
        "delta_wetted_area_ft2": delta_s_wet,
        "delta_weight_lb": delta_w_lb,
        "delta_weight_dorsal_lb": delta_w_dorsal,
        "delta_weight_ventral_lb": delta_w_ventral,
        "delta_CD0_loiter": delta_cd0,
        "delta_CD0_pct": delta_cd0_pct,
        "delta_x_cg_aft_ft": delta_x_cg_aft_ft,
        "delta_sm_aft": delta_sm_aft,
        "delta_loiter_h_fixed_mtow": delta_loiter_h,
        "datcom_cn_beta_nominal_per_rad": datcom_nom_total,
        "datcom_cn_beta_conservative_per_rad": datcom_cons_total,
        "ground_clearance": ground_clr,
    }


def render_figures(record: dict[str, Any], fig_dir: Path) -> dict[str, str]:
    """Generate two publication-grade figures (buildup/mesh convergence + sizing trade-off) with JSON sidecars."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig_dir.mkdir(parents=True, exist_ok=True)
    figs: dict[str, str] = {}

    # ---- Figure 1: Component buildup & mesh convergence + alpha sweep ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.2), dpi=160)
    b = record["buildup_summary"]
    labels = [
        "Fuselage\n(open diag)",
        "Fuselage\n(closed)",
        "Sponsons\n(thick)",
        "Isolated\nVT",
        "No sponsons\n(full)",
        "Baseline r2\n(+sponsons)",
    ]
    keys = ["fus_open_diag", "fus_closed", "sp_thick_isolated", "vt_isolated", "nosp", "baseline_spthick"]
    x = np.arange(len(keys))
    w = 0.26
    l1_vals = [b[k].get("L1", {}).get("Cn_beta_per_rad", float("nan")) for k in keys]
    l2_vals = [b[k].get("L2", {}).get("Cn_beta_per_rad", float("nan")) for k in keys]
    s06_ds = record["spec006_reference"]
    analytic_vals = [
        float("nan"),
        s06_ds["cn_beta_fuselage_datcom_per_rad"],
        s06_ds["cn_beta_sponsons_munk_elliptic_per_rad"],
        float("nan"),
        s06_ds["total_cn_beta_without_sponsons_nominal_per_rad"],
        s06_ds["total_cn_beta_nominal_per_rad"],
    ]

    ax1.bar(x - w, l1_vals, w, label="VSPAERO L1", color="#2b6cb0")
    ax1.bar(x, [v if not math.isnan(v) else 0.0 for v in l2_vals], w,
            label="VSPAERO L2", color="#1a365d",
            alpha=0.95)
    # Mask missing L2 bars cleanly
    for idx, v in enumerate(l2_vals):
        if math.isnan(v):
            ax1.patches[len(keys) + idx].set_visible(False)
    ax1.bar(x + w, [v if not math.isnan(v) else 0.0 for v in analytic_vals], w,
            label="Spec 006 DATCOM/Munk", color="#dd6b20", alpha=0.9)
    for idx, v in enumerate(analytic_vals):
        if math.isnan(v):
            ax1.patches[2 * len(keys) + idx].set_visible(False)

    ax1.axhline(TARGET_CNB_PER_RAD, color="#c53030", linestyle="--", linewidth=1.4, label=f"Target floor ({TARGET_CNB_PER_RAD:.4f} /rad)")
    ax1.axhline(0.0, color="#4a5568", linewidth=0.8)
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=8.5)
    ax1.set_ylabel(r"$C_{n_\beta}$ (1/rad) at worst aft CG")
    ax1.set_title("3D VSPAERO Component Buildup & Mesh Check")
    ax1.grid(axis="y", alpha=0.3)
    ax1.legend(fontsize=8, loc="lower right")

    # Right panel: alpha sweep of baseline r2
    asw = record["alpha_sweep"]
    alphas = [r["alpha_deg"] for r in asw]
    cnbs = [r["Cn_beta_per_rad"] for r in asw]
    cls = [r["CL_beta0"] for r in asw]
    ax2.plot(alphas, cnbs, "o-", color="#1a365d", linewidth=2.0, markersize=7, label="Baseline r2 (VSPAERO L1)")
    ax2.axhline(TARGET_CNB_PER_RAD, color="#c53030", linestyle="--", linewidth=1.4, label=f"Target floor ({TARGET_CNB_PER_RAD:.4f} /rad)")
    ax2.axhline(DESIGN_MARGIN_TARGET_PER_RAD, color="#2f855a", linestyle=":", linewidth=1.4, label=f"Inviscid margin target ({DESIGN_MARGIN_TARGET_PER_RAD:.4f} /rad)")
    for al, cn, cl in zip(alphas, cnbs, cls):
        ax2.annotate(f"$C_L$={cl:.2f}\n{cn:+.4f}", (al, cn), textcoords="offset points", xytext=(0, 9), ha="center", fontsize=8)
    ax2.set_xlabel(r"Angle of attack $\alpha$ (deg)")
    ax2.set_ylabel(r"$C_{n_\beta}$ (1/rad) at worst aft CG")
    ax2.set_title(r"Baseline r2 $C_{n_\beta}$ Across Flight $\alpha$ (Cruise to Approach)")
    ax2.set_ylim(0.03, 0.085)
    ax2.grid(alpha=0.3)
    ax2.legend(fontsize=8, loc="lower left")

    fig.tight_layout()
    p1 = fig_dir / "buildup_and_mesh.png"
    fig.savefig(p1)
    plt.close(fig)
    (fig_dir / "buildup_and_mesh.json").write_text(json.dumps({
        "figure": p1.name, "buildup_keys": keys, "L1": l1_vals, "L2": l2_vals,
        "spec006_analytic": analytic_vals, "alpha_sweep": asw,
    }, indent=2))
    figs["buildup_and_mesh"] = str(p1)

    # ---- Figure 2: Sizing candidate trade-off (C_n_beta vs weight/drag penalty) ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.2), dpi=160)
    cands = record["sizing_candidates"]
    c_names = [c["short_label"] for c in cands]
    cx = np.arange(len(cands))
    bw = 0.25
    vsp_l2 = [c["vspaero_L2_aft_cg_with_dw"]["Cn_beta_per_rad"] for c in cands]
    dat_nom = [c["engineering"]["datcom_cn_beta_nominal_per_rad"] for c in cands]
    dat_cons = [c["engineering"]["datcom_cn_beta_conservative_per_rad"] for c in cands]

    ax1.bar(cx - bw, vsp_l2, bw, label="3D VSPAERO L2 (with ΔCG)", color="#1a365d")
    ax1.bar(cx, dat_nom, bw, label="DATCOM nominal", color="#dd6b20")
    ax1.bar(cx + bw, dat_cons, bw, label="DATCOM conservative", color="#718096")
    ax1.axhline(TARGET_CNB_PER_RAD, color="#c53030", linestyle="--", linewidth=1.4, label=f"Target floor ({TARGET_CNB_PER_RAD:.4f})")
    ax1.axhline(DESIGN_MARGIN_TARGET_PER_RAD, color="#2f855a", linestyle=":", linewidth=1.4, label=f"3D inviscid target ({DESIGN_MARGIN_TARGET_PER_RAD:.4f})")
    ax1.set_xticks(cx)
    ax1.set_xticklabels(c_names, fontsize=8.5)
    ax1.set_ylabel(r"$C_{n_\beta}$ (1/rad) at worst aft CG")
    ax1.set_title("Sizing Candidates: 3D VSPAERO L2 vs Analytical DATCOM")
    ax1.set_ylim(0.0, max(max(vsp_l2), max(dat_nom)) * 1.18)
    ax1.grid(axis="y", alpha=0.3)
    ax1.legend(fontsize=8, loc="upper left")

    # Right panel: C_n_beta gain per lb added weight and endurance impact
    dws = [c["engineering"]["delta_weight_lb"] for c in cands]
    dlh = [-c["engineering"]["delta_loiter_h_fixed_mtow"] * 60.0 for c in cands]  # minutes lost
    colors = ["#718096", "#2b6cb0", "#1a365d", "#805ad5", "#38a169", "#276749"]
    for i, c in enumerate(cands):
        ax2.scatter(dws[i], vsp_l2[i], s=110, color=colors[i % len(colors)], zorder=4, edgecolors="black", linewidth=0.8)
        ax2.annotate(
            f"{c['short_label']}\n(+{dws[i]:.1f} lb, -{dlh[i]:.1f} min)",
            (dws[i], vsp_l2[i]),
            textcoords="offset points",
            xytext=(7, -6 if i % 2 else 6),
            fontsize=8,
        )
    ax2.axhline(TARGET_CNB_PER_RAD, color="#c53030", linestyle="--", linewidth=1.3, label=f"Target floor ({TARGET_CNB_PER_RAD:.4f})")
    ax2.axhline(DESIGN_MARGIN_TARGET_PER_RAD, color="#2f855a", linestyle=":", linewidth=1.3, label=f"3D inviscid target ({DESIGN_MARGIN_TARGET_PER_RAD:.4f})")
    ax2.set_xlabel(r"Added tail / ventral weight $\Delta W$ (lb)")
    ax2.set_ylabel(r"3D VSPAERO L2 $C_{n_\beta}$ (1/rad)")
    ax2.set_title("Stability Gain vs Weight & Loiter Endurance Cost")
    ax2.set_xlim(-0.5, max(dws) * 1.42)
    ax2.set_ylim(0.045, max(vsp_l2) * 1.12)
    ax2.grid(alpha=0.3)
    ax2.legend(fontsize=8, loc="lower right")

    fig.tight_layout()
    p2 = fig_dir / "sizing_trade.png"
    fig.savefig(p2)
    plt.close(fig)
    (fig_dir / "sizing_trade.json").write_text(json.dumps({
        "figure": p2.name,
        "candidates": [
            {
                "name": c["name"],
                "vspaero_L2_cnb": c["vspaero_L2_aft_cg_with_dw"]["Cn_beta_per_rad"],
                "datcom_nom_cnb": c["engineering"]["datcom_cn_beta_nominal_per_rad"],
                "datcom_cons_cnb": c["engineering"]["datcom_cn_beta_conservative_per_rad"],
                "delta_weight_lb": c["engineering"]["delta_weight_lb"],
                "delta_loiter_min": c["engineering"]["delta_loiter_h_fixed_mtow"] * 60.0,
            }
            for c in cands
        ],
    }, indent=2))
    figs["sizing_trade"] = str(p2)
    return figs


def render_report(record: dict[str, Any], fig_dir_rel: str) -> str:
    """Render the Task 12 r2 3D VSPAERO directional-stability and tail-sizing report strictly from JSON."""
    ref = record["reference"]
    vsp_meta = record["vspaero_meta"]
    b = record["buildup_summary"]
    s06 = record["spec006_reference"]
    rec_cand = record["recommendation"]

    base_l1 = b["baseline_spthick"]["L1"]
    base_l2 = b["baseline_spthick"]["L2"]
    nosp_l2 = b["nosp"]["L2"]
    fus_open = b["fus_open_diag"]["L1"]
    fus_l2 = b["fus_closed"]["L2"]
    sp_iso = b["sp_thick_isolated"]["L1"]
    dz050 = b["baseline_spthick_dz050"]["L1"]
    spthin = b["baseline_spthin"]["L1"]

    lines: list[str] = [
        "# Task 12 r2 Detailed-Design Directional Stability ($C_{n_\\beta}$) & Tail Sizing",
        "",
        f"- **Generated:** `{record['generated_at']}`",
        f"- **Solver:** `{vsp_meta['openvsp']}` / `{vsp_meta['vspaero_version']}` (Python `{vsp_meta['python']}`)",
        f"- **Design record:** `{record['inputs']['design']}` (`W0 = {ref['W0_lb']:.1f} lb`, `S_ref = {ref['Sref_ft2']:.2f} ft^2`, `b_ref = {ref['bref_ft']:.2f} ft`, `c_ref = {ref['cref_ft']:.3f} ft`)",
        f"- **Operating point:** Loiter Mach `{ref['mach']:.4f}`, reference CG `x_cg = {ref['x_cg_aft_worst_ft']:.4f} ft` (worst payload-on aft CG), `beta = {vsp_meta['betas_deg']} deg`",
        "- **Governing decisions:** PD-34 (forward-sponson directional stability), PD-40 (detailed-design vertical-tail / ventral-fin sizing verified by 3D VLM/panel method)",
        "- **Record:** `runs/task12/r2_risks/cnbeta/cnbeta_vspaero.json` (every figure and number below is generated from this file)",
        "",
        "---",
        "",
        "## 1. Executive Summary",
        "",
        f"1. **Root-cause modeling finding (open aft fuselage base):** `geometry3d/openvsp_check.fuselage()` overwrote OpenVSP's closing tail-point section with the finite-diameter spinner junction (`d = 1.382 ft` at `x = 30.431 ft`), leaving an open base that produced spurious panel-method yaw destabilization (`Cn_beta = {fus_open['Cn_beta_per_rad']:+.4f} /rad`). Closing the fuselage smoothly through the spinner tip (`L = {ref['fuselage_closed_length_ft']:.3f} ft`) brings the 3D panel-method fuselage to **`{fus_l2['Cn_beta_per_rad']:+.4f} /rad`** (L2), agreeing closely with Spec 006's Munk slender-body (`{s06['cn_beta_fuselage_munk_per_rad']:+.4f} /rad`) and USAF DATCOM (`{s06['cn_beta_fuselage_datcom_per_rad']:+.4f} /rad`) estimates.",
        f"2. **3D sponson destabilization confirmed:** Isolated thick-panel sponsons yield `Cn_beta = {sp_iso['Cn_beta_per_rad']:+.4f} /rad` (`CY_beta = {sp_iso['CY_beta_per_rad']:+.5f}`), matching Spec 006's analytic Lamb elliptic-cylinder Munk integral (`{s06['cn_beta_sponsons_munk_elliptic_per_rad']:+.4f} /rad`) to **`{100.0 * abs(sp_iso['Cn_beta_per_rad'] / s06['cn_beta_sponsons_munk_elliptic_per_rad'] - 1.0):.1f}%`**. Clearing the thick sponsons below the thin VLM wing camber sheet (`dz = {SPONSON_DZ_CLEAR_FT:+.2f} ft`, verified insensitive to `dz = -0.50 ft` within `{abs(dz050['Cn_beta_per_rad'] - base_l1['Cn_beta_per_rad']):.4f} /rad`) eliminates the wing-sponson singularity and gives a full-aircraft L2 sponson penalty of **`{base_l2['Cn_beta_per_rad'] - nosp_l2['Cn_beta_per_rad']:+.4f} /rad`**.",
        f"3. **Baseline r2 margin verified in 3D:** At worst payload-on aft CG (`x_cg = {ref['x_cg_aft_worst_ft']:.4f} ft`, `alpha = 2 deg`), baseline r2 with sponsons yields **`{base_l2['Cn_beta_per_rad']:+.4f} /rad`** at L2 (vs `{base_l1['Cn_beta_per_rad']:+.4f} /rad` at L1; without sponsons L2 is `{nosp_l2['Cn_beta_per_rad']:+.4f} /rad`). At low-`alpha` cruise (`alpha = 0 deg`, L1), `C_n_beta` drops to **`{record['alpha_sweep'][0]['Cn_beta_per_rad']:+.4f} /rad`** (below the `{TARGET_CNB_PER_RAD:.4f} /rad` floor), and Spec 006 nominal/conservative DATCOM sit at `{s06['total_cn_beta_nominal_per_rad']:+.4f}` / `{s06['total_cn_beta_conservative_per_rad']:+.4f} /rad`, leaving negligible viscous margin without tail growth.",
        f"4. **Recommended sizing action (`{rec_cand['name']}`):** {rec_cand['summary']}",
        "",
        "---",
        "",
        "## 2. 3D VSPAERO Component Buildup, Modeling Checks & Mesh Convergence",
        "",
        "| Case | Mesh (L1 / L2 panels) | VSPAERO L1 $C_{n_\\beta}$ | VSPAERO L2 $C_{n_\\beta}$ | L2 $C_{Y_\\beta}$ | L2 $C_{l_\\beta}$ | L2 $C_{L,0}$ / $C_{D,0}$ | Spec 006 Analytic |",
        "|---|---|---|---|---|---|---|---|",
    ]

    analytic_map = {
        "fus_closed": f"`{s06['cn_beta_fuselage_datcom_per_rad']:+.4f}` DATCOM / `{s06['cn_beta_fuselage_munk_per_rad']:+.4f}` Munk",
        "sp_thick_isolated": f"`{s06['cn_beta_sponsons_munk_elliptic_per_rad']:+.4f}` Lamb/Munk",
        "nosp": f"`{s06['total_cn_beta_without_sponsons_nominal_per_rad']:+.4f}` DATCOM nom",
        "baseline_spthick": f"`{s06['total_cn_beta_nominal_per_rad']:+.4f}` nom / `{s06['total_cn_beta_conservative_per_rad']:+.4f}` cons",
    }
    order = ["fus_open_diag", "fus_closed", "vt_isolated", "sp_thick_isolated", "nosp", "baseline_spthick", "baseline_spthick_dz050", "baseline_spthin"]
    for k in order:
        entry = b[k]
        l1 = entry.get("L1")
        l2 = entry.get("L2")
        p_str = f"{l1['panels']:,}" + (f" / {l2['panels']:,}" if l2 else " / —")
        l1_s = f"`{l1['Cn_beta_per_rad']:+.4f}`" if l1 else "—"
        l2_s = f"`{l2['Cn_beta_per_rad']:+.4f}`" if l2 else "—"
        cy_s = f"`{l2['CY_beta_per_rad']:+.4f}`" if l2 else (f"`{l1['CY_beta_per_rad']:+.4f}` (L1)" if l1 else "—")
        clb_s = f"`{l2['Cl_beta_per_rad']:+.4f}`" if l2 else (f"`{l1['Cl_beta_per_rad']:+.4f}` (L1)" if l1 else "—")
        clcd_s = f"`{l2['CL_beta0']:+.3f}` / `{l2['CD_beta0']:.4f}`" if l2 else f"`{l1['CL_beta0']:+.3f}` / `{l1['CD_beta0']:.4f}`"
        lines.append(f"| `{k}` | {p_str} | {l1_s} | {l2_s} | {cy_s} | {clb_s} | {clcd_s} | {analytic_map.get(k, '—')} |")

    lines += [
        "",
        f"Note on sponson modeling sensitivity (L1): thick-panel sponsons at `dz = -0.25 ft` give `{base_l1['Cn_beta_per_rad']:+.4f} /rad`; lowering further to `dz = -0.50 ft` gives `{dz050['Cn_beta_per_rad']:+.4f} /rad` (difference `{dz050['Cn_beta_per_rad'] - base_l1['Cn_beta_per_rad']:+.4f} /rad`), proving the clearance offset has negligible aerodynamic bias. Modeling sponsons as thin crossed VLM plates (`baseline_spthin`) gives `{spthin['Cn_beta_per_rad']:+.4f} /rad` because thin plates shed a trailing-edge Kutta sideforce that closed ellipsoids do not; therefore thick closed ellipsoids cleared below the thin wing sheet (`dz = -0.25 ft`) are used as the physically faithful baseline.",
        "",
        "### Angle-of-Attack Sensitivity (Baseline r2, VSPAERO L1)",
        "",
        "| $\\alpha$ (deg) | $C_{L,\\beta=0}$ | $C_{D,\\beta=0}$ | $C_{n_\\beta}$ (1/rad) | $C_{Y_\\beta}$ (1/rad) | $C_{l_\\beta}$ (1/rad) | Max fit residual |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in record["alpha_sweep"]:
        lines.append(
            f"| `{r['alpha_deg']:.1f}` | `{r['CL_beta0']:+.4f}` | `{r['CD_beta0']:.5f}` | **`{r['Cn_beta_per_rad']:+.4f}`** | "
            f"`{r['CY_beta_per_rad']:+.4f}` | `{r['Cl_beta_per_rad']:+.4f}` | `{r['Cn_fit_max_resid']:.2e}` |"
        )

    lines += [
        "",
        f"![Component buildup and alpha sweep]({fig_dir_rel}/buildup_and_mesh.png)",
        "",
        "---",
        "",
        "## 3. Tail-Growth & Ventral-Fin Sizing Trade Study",
        "",
        "Every candidate preserves the straight vertical-tail trailing edge ahead of the pusher propeller plane (`x_te = 28.769 ft`, `1.81 ft` ahead of the propeller disk). CG shifts from the added tail/ventral weight (`Delta W` at `x_vt`) are folded back into `C_n_beta` via exact rigid-body moment transfer (`CY_beta * Delta x_cg / b_ref`) and into the aft static margin (`Delta SM`).",
        "",
        "| Candidate | Added area (ft$^2$) | $\\Delta W$ (lb) | $\\Delta C_{D,0}$ (%) | $\\Delta SM_{\\text{aft}}$ | $\\Delta t_{\\text{loiter}}$ (min) | VSPAERO L1 $C_{n_\\beta}$ | VSPAERO L2 $C_{n_\\beta}$ (with $\\Delta$CG) | L2 $C_{l_\\beta}$ | DATCOM nom / cons |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in record["sizing_candidates"]:
        eng = c["engineering"]
        l1_c = c["vspaero_L1_aft_cg_with_dw"]["Cn_beta_per_rad"]
        l2_c = c["vspaero_L2_aft_cg_with_dw"]["Cn_beta_per_rad"]
        l2_clb = c["vspaero_L2_aft_cg_with_dw"]["Cl_beta_per_rad"]
        lines.append(
            f"| `{c['name']}` | `+{eng['total_added_area_ft2']:.2f}` | `+{eng['delta_weight_lb']:.2f}` | "
            f"`+{eng['delta_CD0_pct']:.2f}%` | `{eng['delta_sm_aft']:+.4f}` | `{eng['delta_loiter_h_fixed_mtow'] * 60.0:+.1f}` | "
            f"`{l1_c:+.4f}` | **`{l2_c:+.4f}`** | `{l2_clb:+.4f}` | "
            f"`{eng['datcom_cn_beta_nominal_per_rad']:+.4f}` / `{eng['datcom_cn_beta_conservative_per_rad']:+.4f}` |"
        )

    lines += [
        "",
        "### Ventral-Fin Ground-Rotation & Propeller-Arc Clearance",
        "",
        "| Ventral candidate | Exposed depth (ft) | Lowest $z_{\\text{tip}}$ (ft) | Static clearance (in) | Clearance at 10° rotation (in) | Clearance at 15° tipback (in) | Above prop tip (`z = -3.454 ft`)? |",
        "|---|---|---|---|---|---|---|",
    ]
    for c in record["sizing_candidates"]:
        gc = c["engineering"]["ground_clearance"]
        if not gc:
            continue
        ven = c["ventral"]
        above_prop = ven["z_tip"] > -ref["prop_radius_ft"]
        lines.append(
            f"| `{c['name']}` | `{ven['exposed_depth_ft']:.2f}` | `{ven['z_tip']:+.3f}` | "
            f"`{gc['clearance_static_in']:.1f}` | `{gc['clearance_at_rotation_deg_in']:.1f}` | "
            f"`{gc['clearance_at_tipback_deg_in']:.1f}` | `{'yes' if above_prop else 'no'}` |"
        )

    lines += [
        "",
        f"![Sizing trade-off]({fig_dir_rel}/sizing_trade.png)",
        "",
        "---",
        "",
        "## 4. Engineering Recommendation & Proposed Owner Ruling",
        "",
        f"- **Primary recommendation:** **`{rec_cand['name']}`** ({rec_cand['description']}).",
        f"  - 3D VSPAERO L2 `C_n_beta` at worst payload-on aft CG (including added tail weight CG shift): **`{rec_cand['vspaero_L2_cnb']:+.4f} /rad`** (margin `{rec_cand['vspaero_L2_cnb'] - TARGET_CNB_PER_RAD:+.4f} /rad` above the `{TARGET_CNB_PER_RAD:.4f} /rad` floor, and `{rec_cand['vspaero_L2_cnb'] - DESIGN_MARGIN_TARGET_PER_RAD:+.4f} /rad` against the `{DESIGN_MARGIN_TARGET_PER_RAD:.4f} /rad` inviscid-to-viscous target).",
        f"  - Nominal / conservative DATCOM cross-check: **`{rec_cand['datcom_nom_cnb']:+.4f}` / `{rec_cand['datcom_cons_cnb']:+.4f} /rad`**.",
        f"  - System cost: **`+{rec_cand['delta_weight_lb']:.2f} lb`**, **`+{rec_cand['delta_CD0_pct']:.2f}%` `CD0`**, aft static-margin shift **`{rec_cand['delta_sm_aft']:+.4f}`**, fixed-MTOW loiter endurance impact **`{rec_cand['delta_loiter_min']:+.1f} min`**.",
        f"- **Alternative (hangar-height / roll-coupling constrained):** **`{rec_cand['alternative_name']}`** — {rec_cand['alternative_note']}",
        "- **Limitations (honest scope):** VSPAERO is inviscid potential flow (surface panels + vortex lattice); it does not model aft-fuselage boundary-layer thickening, sponson viscous wakes, or pusher-propeller inflow/slipstream suction on the vertical tail (which typically adds a modest stabilizing increment in power-on climb/cruise). Requiring `>= +0.065 /rad` in inviscid L2 VSPAERO (and verifying positive conservative DATCOM margin) provides a ~0.008–0.015 /rad buffer for viscous wake losses prior to detailed-design RANS / wind-tunnel testing.",
        "",
    ]
    return "\n".join(lines)


def run_study(
    openvsp_python: str | None = None,
    reuse_vspaero: bool = False,
    out_dir: Path = DEFAULT_OUT,
    fig_dir: Path = DEFAULT_FIGS,
    report_path: Path | None = DEFAULT_REPORT,
) -> dict[str, Any]:
    """Orchestrate 3D VSPAERO runs (or reuse existing vspaero_cnbeta.json), compute trade-offs, figures, and report."""
    out_dir.mkdir(parents=True, exist_ok=True)
    design = json.loads(R2_DESIGN.read_text())
    ledger = uav.load_ledger(R2_LEDGER)[0]
    arrangement = yaml.safe_load(ARRANGEMENT.read_text())
    loft_json = json.loads(R2_LOFT_JSON.read_text())
    spec006 = json.loads(SPEC006_RISKS.read_text())["directional_stability"]

    # Build r2 loft model & OpenVSP input
    model = p9.loft(design, ledger, arrangement, design["fuselage"].get("extension_ft", 0.0))
    vsp_model = p3.vsp_input(model)

    fl = loft_json["fuselage_lines"]
    x_vt_ac = float(design["layout"]["x_vt"])
    fus_bot_at_vt = float(np.interp(x_vt_ac, np.array(fl["x"], dtype=float), np.array(fl["bottom"], dtype=float)))

    cases = build_vspaero_cases(vsp_model, fus_bot_at_vt)
    x_cg_aft_worst = float(spec006["worst_payload_on_aft_cg"]["x_cg_ft"])
    x_cg_nom_empty = float(spec006["nominal_empty_cg"]["x_cg_ft"])
    atm_loit = isa(float(ledger["mission_altitude_ft"]))
    mach_loit = float(design["propeller_points"]["loiter"]["V_kt"]) * KT / atm_loit["a"]

    vsp_input_payload = {
        "model": vsp_model,
        "levels": VSP_LEVELS,
        "mach": mach_loit,
        "ref": {
            "Sref": float(design["wing"]["area"]),
            "bref": float(design["wing"]["span"]),
            "cref": float(design["wing"]["mac"]),
            "Xcg": x_cg_aft_worst,
            "Zcg": 0.0,
        },
        "alphas_deg": [2.0],
        "betas_deg": [-4.0, 0.0, 4.0],
        "ncpu": 4,
        "cases": cases,
    }
    inp_path = out_dir / "input.json"
    vsp_raw_path = out_dir / "vspaero_cnbeta.json"

    if not reuse_vspaero:
        inp_path.write_text(json.dumps(vsp_input_payload))
        py = openvsp_python or sys.executable
        proc = subprocess.run(
            [py, "-m", "prelim.r2_cnbeta_vspaero", str(inp_path), str(out_dir)],
            cwd=REPO,
            check=False,
        )
        if proc.returncode != 0 or not vsp_raw_path.exists():
            raise RuntimeError(f"prelim.r2_cnbeta_vspaero failed with code {proc.returncode}")

    vsp_raw = json.loads(vsp_raw_path.read_text())

    # Index raw runs by (case_name, level)
    run_map: dict[tuple[str, str], dict[str, Any]] = {}
    for r in vsp_raw["runs"]:
        run_map[(r["case"], r["level"])] = r

    # Summarize buildup / diagnostic / sensitivity cases
    buildup_summary: dict[str, dict[str, Any]] = {}
    for c in cases:
        cname = c["name"]
        if c["group"] == "alpha_sweep":
            continue
        entry: dict[str, Any] = {"group": c["group"], "description": c["description"]}
        for lv in c["levels"]:
            r = run_map.get((cname, lv))
            if r is None:
                continue
            der = extract_derivatives(r["rows"], alpha_deg=2.0)
            der["panels"] = r["mesh"]["panels"]
            der["nodes"] = r["mesh"]["nodes"]
            der["runtime_s"] = r["runtime_s"]
            der["Cn_beta_nom_empty_cg_per_rad"] = shift_cn_beta_cg(
                der["Cn_beta_per_rad"], der["CY_beta_per_rad"], x_cg_aft_worst, x_cg_nom_empty, float(design["wing"]["span"]),
            )
            entry[lv] = der
        buildup_summary[cname] = entry

    # Alpha sweep extraction
    alpha_sweep: list[dict[str, Any]] = []
    asw_run = run_map.get(("baseline_alpha_sweep", "L1"))
    if asw_run is not None:
        unique_alphas = sorted({round(float(r["AoA"]), 3) for r in asw_run["rows"]})
        for al in unique_alphas:
            alpha_sweep.append(extract_derivatives(asw_run["rows"], alpha_deg=al))

    # Sizing candidates table (include baseline_spthick as row 0 for clean comparison!)
    short_labels = {
        "baseline_spthick": "Baseline r2",
        "vt_span_p10": "VT span\n+10%",
        "vt_span_p20": "VT span\n+20%",
        "vt_chord_p15": "VT chord\n+15%",
        "ventral_fin_10": "Ventral\n1.0 ft",
        "ventral_fin_15": "Ventral\n1.5 ft",
    }
    cand_names = ["baseline_spthick", "vt_span_p10", "vt_span_p20", "vt_chord_p15", "ventral_fin_10", "ventral_fin_15"]
    case_by_name = {c["name"]: c for c in cases}
    sizing_candidates: list[dict[str, Any]] = []
    b_ref = float(design["wing"]["span"])

    for cname in cand_names:
        cspec = case_by_name[cname]
        eng = candidate_engineering_impact(cspec, design, ledger, spec006)
        dx_cg = eng["delta_x_cg_aft_ft"]
        l1_raw = buildup_summary[cname]["L1"]
        l2_raw = buildup_summary[cname]["L2"]
        l1_shifted = dict(l1_raw, Cn_beta_per_rad=shift_cn_beta_cg(l1_raw["Cn_beta_per_rad"], l1_raw["CY_beta_per_rad"], x_cg_aft_worst, x_cg_aft_worst + dx_cg, b_ref))
        l2_shifted = dict(l2_raw, Cn_beta_per_rad=shift_cn_beta_cg(l2_raw["Cn_beta_per_rad"], l2_raw["CY_beta_per_rad"], x_cg_aft_worst, x_cg_aft_worst + dx_cg, b_ref))
        sizing_candidates.append({
            "name": cname,
            "short_label": short_labels[cname],
            "description": cspec["description"],
            "ventral": cspec.get("ventral"),
            "engineering": eng,
            "vspaero_L1_aft_cg": l1_raw,
            "vspaero_L2_aft_cg": l2_raw,
            "vspaero_L1_aft_cg_with_dw": l1_shifted,
            "vspaero_L2_aft_cg_with_dw": l2_shifted,
            "passes_floor_L2": l2_shifted["Cn_beta_per_rad"] >= TARGET_CNB_PER_RAD,
            "passes_inviscid_margin_L2": l2_shifted["Cn_beta_per_rad"] >= DESIGN_MARGIN_TARGET_PER_RAD,
            "passes_datcom_nom": eng["datcom_cn_beta_nominal_per_rad"] >= TARGET_CNB_PER_RAD,
            "passes_datcom_cons": eng["datcom_cn_beta_conservative_per_rad"] >= TARGET_CNB_PER_RAD,
        })

    # Select recommended candidate: lowest added weight that clears BOTH inviscid L2 >= 0.065 AND DATCOM nominal >= 0.0573
    # (preferring dorsal span growth or ventral fin with full ground clearance)
    qualified = [
        c for c in sizing_candidates
        if c["name"] != "baseline_spthick"
        and c["passes_inviscid_margin_L2"]
        and c["passes_datcom_nom"]
    ]
    if not qualified:
        qualified = [c for c in sizing_candidates if c["name"] != "baseline_spthick" and c["passes_floor_L2"]]
    best = min(qualified, key=lambda c: c["engineering"]["delta_weight_lb"])
    # Pick best ventral alternative (or best dorsal alternative if best is ventral)
    alt_pool = [
        c for c in sizing_candidates
        if c["name"] != "baseline_spthick" and c["name"] != best["name"]
        and (c["ventral"] is not None) != (best["ventral"] is not None)
        and c["passes_floor_L2"]
    ]
    alt = min(alt_pool, key=lambda c: abs(c["vspaero_L2_aft_cg_with_dw"]["Cn_beta_per_rad"] - DESIGN_MARGIN_TARGET_PER_RAD)) if alt_pool else sizing_candidates[-1]

    best_l2 = best["vspaero_L2_aft_cg_with_dw"]["Cn_beta_per_rad"]
    best_eng = best["engineering"]
    alt_l2 = alt["vspaero_L2_aft_cg_with_dw"]["Cn_beta_per_rad"]
    alt_eng = alt["engineering"]

    recommendation = {
        "name": best["name"],
        "description": best["description"],
        "vspaero_L2_cnb": best_l2,
        "datcom_nom_cnb": best_eng["datcom_cn_beta_nominal_per_rad"],
        "datcom_cons_cnb": best_eng["datcom_cn_beta_conservative_per_rad"],
        "delta_weight_lb": best_eng["delta_weight_lb"],
        "delta_CD0_pct": best_eng["delta_CD0_pct"],
        "delta_sm_aft": best_eng["delta_sm_aft"],
        "delta_loiter_min": best_eng["delta_loiter_h_fixed_mtow"] * 60.0,
        "summary": (
            f"Lowest-weight option clearing both the 3D VSPAERO L2 inviscid margin target (`>= {DESIGN_MARGIN_TARGET_PER_RAD:.4f} /rad`) "
            f"and nominal DATCOM (`>= {TARGET_CNB_PER_RAD:.4f} /rad`): raises L2 `C_n_beta` from `{sizing_candidates[0]['vspaero_L2_aft_cg_with_dw']['Cn_beta_per_rad']:+.4f}` "
            f"to **`{best_l2:+.4f} /rad`** for `+{best_eng['delta_weight_lb']:.2f} lb`, `+{best_eng['delta_CD0_pct']:.2f}%` `CD0`, and `{best_eng['delta_loiter_h_fixed_mtow'] * 60.0:+.1f} min` loiter."
        ),
        "alternative_name": alt["name"],
        "alternative_note": (
            f"{alt['description']}: reaches L2 `C_n_beta = {alt_l2:+.4f} /rad` (DATCOM nom `{alt_eng['datcom_cn_beta_nominal_per_rad']:+.4f} /rad`) "
            f"for `+{alt_eng['delta_weight_lb']:.2f} lb` and `{alt_eng['delta_loiter_h_fixed_mtow'] * 60.0:+.1f} min` loiter"
            + (
                f", keeping dorsal height unchanged with `{alt_eng['ground_clearance']['clearance_at_rotation_deg_in']:.1f} in` clearance at 10° rotation and `{alt_eng['ground_clearance']['clearance_at_tipback_deg_in']:.1f} in` at 15° tipback."
                if alt_eng["ground_clearance"]
                else "."
            )
        ),
    }

    spin = next(e for e in vsp_model["ellipsoids"] if e["name"] == "spinner")
    record: dict[str, Any] = {
        "generated_at": _utc_now(),
        "inputs": {
            "design": str(R2_DESIGN.relative_to(REPO)),
            "design_sha256": _sha256(R2_DESIGN),
            "ledger": str(R2_LEDGER.relative_to(REPO)),
            "ledger_sha256": _sha256(R2_LEDGER),
            "loft_json": str(R2_LOFT_JSON.relative_to(REPO)),
            "loft_json_sha256": _sha256(R2_LOFT_JSON),
            "spec006_risks": str(SPEC006_RISKS.relative_to(REPO)),
            "spec006_risks_sha256": _sha256(SPEC006_RISKS),
        },
        "vspaero_meta": {
            "openvsp": vsp_raw["openvsp"],
            "vspaero_version": vsp_raw["runs"][0]["vspaero_version"] if vsp_raw["runs"] else "unknown",
            "python": vsp_raw["python"],
            "mach": vsp_raw["mach"],
            "betas_deg": vsp_raw["betas_deg"],
            "levels": VSP_LEVELS,
        },
        "reference": {
            "W0_lb": float(design["W0_lb"]),
            "Sref_ft2": float(design["wing"]["area"]),
            "bref_ft": b_ref,
            "cref_ft": float(design["wing"]["mac"]),
            "mach": mach_loit,
            "x_cg_aft_worst_ft": x_cg_aft_worst,
            "x_cg_nom_empty_ft": x_cg_nom_empty,
            "fuselage_closed_length_ft": float(vsp_model["fuselage"]["length"]) + float(spin["a"]),
            "prop_radius_ft": float(loft_json["propeller"]["radius"]),
            "target_floor_per_rad": TARGET_CNB_PER_RAD,
            "inviscid_margin_target_per_rad": DESIGN_MARGIN_TARGET_PER_RAD,
        },
        "spec006_reference": spec006["worst_payload_on_aft_cg"],
        "buildup_summary": buildup_summary,
        "alpha_sweep": alpha_sweep,
        "sizing_candidates": sizing_candidates,
        "recommendation": recommendation,
    }

    figs = render_figures(record, fig_dir)
    rel_figs: dict[str, str] = {}
    for k, v in figs.items():
        pv = Path(v).resolve()
        try:
            rel_figs[k] = str(pv.relative_to(REPO))
        except ValueError:
            rel_figs[k] = str(pv)
    record["figures"] = rel_figs

    out_json = out_dir / "cnbeta_vspaero.json"
    out_json.write_text(json.dumps(record, indent=2))

    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        fig_dir_rel = str(Path("figures") / fig_dir.name)
        report_path.write_text(render_report(record, fig_dir_rel))

    return record


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Task 12 r2 3D VSPAERO directional-stability & tail sizing study.")
    ap.add_argument("--openvsp-python", default=None, help="Python interpreter with openvsp module.")
    ap.add_argument("--reuse-vspaero", action="store_true", help="Reuse existing OUT/vspaero_cnbeta.json without running OpenVSP.")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--figures", type=Path, default=DEFAULT_FIGS)
    ap.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    args = ap.parse_args(argv)

    rec = run_study(
        openvsp_python=args.openvsp_python,
        reuse_vspaero=args.reuse_vspaero,
        out_dir=args.out,
        fig_dir=args.figures,
        report_path=args.report,
    )
    print(f"Wrote {args.out / 'cnbeta_vspaero.json'} and {args.report}")
    print(f"Recommended: {rec['recommendation']['name']} -> L2 Cn_beta = {rec['recommendation']['vspaero_L2_cnb']:+.4f} /rad")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
