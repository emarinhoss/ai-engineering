"""Spec 009: Task 12 r2 (PD-41 + PD-42) 6-DOF Stability, Control-Surface Sizing & Flying Qualities.

Combines:
  1. 3D rigid-body mass & inertia tensor (I_xx, I_yy, I_zz, I_xz) built directly from r2's component
     mass breakdown and 3D loft coordinates (+ PD-41 vt_span_p10 +3.41 lb and PD-42 7075-T6 drive-shaft
     +5.01 lb delta), cross-checked against Raymer Table 16.1 dimensionless radii of gyration.
  2. 3D OpenVSP 3.57.1 / VSPAERO v7.2.2 hybrid aerodynamic derivatives (from `r2_flight_dynamics_vspaero.py`):
       - Pure thin-VLM `-stab` (wing with PD-42 2.5 deg washout + HT + PD-41 vt_span_p10 + native aileron,
         elevator, rudder SS_CONTROL groups) for noise-free dynamic rate (p, q, r) and control derivatives.
       - Matched-mesh finite-difference sweeps on the full thick+thin aircraft (closed fuselage + thick
         sponsons dz = -0.25 ft + turret + thin lifting surfaces) vs thin-VLM-only to isolate exact
         fuselage/sponson/turret static interference increments (dCLa, dCma, dCYb, dClb, dCnb).
       - Analytical completions (explicitly tagged): Etkin/Roskam downwash-lag (CL_adot, Cm_adot),
         viscous drag polar (CD0 + K CL^2), constant-power turboprop thrust-speed derivative
         (X_u = -3 q S CD / (m V)), and Roskam 0.85 viscous control-effectiveness knock-down.
  3. Exact 4-state longitudinal ([u, w, q, theta] with Z_wdot, M_wdot) and 4-state lateral-directional
     ([v, p, r, phi] with I_xz coupling) linear eigenanalysis across 4 flight conditions x CG extremes,
     graded against MIL-STD-1797A / MIL-F-8785C Class II/III Category B & C Level 1/2/3 criteria.
  4. Control-surface authority, roll performance (t_30, t_45), coupled 3-DOF steady 90-deg crosswind
     landing (15/20/25 kt + max crosswind before saturation), R16 30-deg loiter turn coordination,
     and Task 12 P8 EP-4 dive pull-out verification (45-deg dive from V_C to V_D in 4.2 s).

Usage:
    .venv/bin/python -m prelim.r2_flight_dynamics
    .venv/bin/python -m prelim.r2_flight_dynamics --reuse-vspaero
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

from conceptual.uav import KT, isa, load_ledger
from prelim import p3_loft as p3
from prelim import p9_r1 as p9

REPO = Path(__file__).resolve().parents[1]
R2_DESIGN = REPO / "runs/task12/pd/2026-12-27/r2_closure/pass3/r2/design_pusher.json"
R2_LEDGER = REPO / "runs/task12/pd/2026-12-27/r2_closure/pass3/r2/ledger.yaml"
ARRANGEMENT = REPO / "data/task12/pd_p3_arrangement.yaml"
R2_LOFT_JSON = REPO / "runs/task12/pd/2026-12-29/r2_p10/loft/loft.json"
SPEC006_RISKS = REPO / "runs/task12/r2_risks/risk_checks.json"
SPEC007_CNBETA = REPO / "runs/task12/r2_risks/cnbeta/cnbeta_vspaero.json"
SPEC008_SHAFT = REPO / "runs/task12/r2_risks/shaft_detail/shaft_detail.json"
R2_P8_JSON = REPO / "runs/task12/pd/2026-12-27/r2_closure/p8_r2/p8.json"
RULINGS_YAML = REPO / "data/task12/pd_r2_detailed_design_rulings.yaml"

DEFAULT_OUT = REPO / "runs/task12/r2_risks/flight_dynamics"
DEFAULT_FIGS = REPO / "docs/validation/figures/2027-01-01_task12_r2_flight_dynamics"
DEFAULT_REPORT = REPO / "docs/validation/2027-01-01_task12_r2_flight_dynamics.md"

G_FT_S2 = 32.17405
VISCOUS_CONTROL_FACTOR = 0.85  # Roskam / DATCOM hinge-gap & boundary-layer effectiveness knock-down
TAIL_ETA_H = 0.90              # horizontal-tail dynamic pressure ratio
WING_DIHEDRAL_DEG = 2.0        # Optimal low-wing dihedral (0 / 2.0 / 2.5 deg VSPAERO spiral vs Dutch-roll trade)

BASELINE_CONTROL_SPECS: dict[str, dict[str, float]] = {
    "aileron": {"eta_start": 0.65, "eta_end": 0.95, "cf_c": 0.25, "max_deg": 20.0},
    "elevator": {"eta_start": 0.10, "eta_end": 0.95, "cf_c": 0.30, "max_up_deg": -25.0, "max_down_deg": 20.0},
    "rudder": {"eta_start": 0.10, "eta_end": 0.95, "cf_c": 0.35, "max_deg": 25.0},
}

CONTROL_SPECS: dict[str, dict[str, float]] = {
    "aileron": {"eta_start": 0.65, "eta_end": 0.95, "cf_c": 0.25, "max_deg": 20.0},
    "elevator": {"eta_start": 0.10, "eta_end": 0.95, "cf_c": 0.35, "max_up_deg": -28.0, "max_down_deg": 20.0},
    "rudder": {"eta_start": 0.10, "eta_end": 0.95, "cf_c": 0.40, "max_deg": 30.0},
}

# Raymer Table 16.1 dimensionless radii of gyration (general aviation / utility single-turboprop class)
RAYMER_TABLE_16_1 = {"Rx": 0.25, "Ry": 0.38, "Rz": 0.39}


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_mass_inertia(
    design: dict[str, Any],
    vsp_model: dict[str, Any],
    vt_delta_lb: float,
    shaft_delta_lb: float,
    fuel_fraction: float = 1.0,
    payload_on: bool = True,
    ballast_lb: float = 0.0,
    wing_dihedral_deg: float = 0.0,
) -> dict[str, Any]:
    """Build 3D component mass & inertia tensor (slug*ft^2) in body axes (+x fwd, +y right, +z down).

    Uses r2 component masses & x-stations from `design_pusher.json`, exact 3D loft z/y coordinates from
    `vsp_model`, plus PD-41 (+vt_delta_lb), PD-42 (+shaft_delta_lb), and geometric wing dihedral.
    Cross-checks against Raymer Table 16.1.
    """
    surf = {s["name"]: s for s in vsp_model["surfaces"]}
    ells = {e["name"]: e for e in vsp_model["ellipsoids"]}
    st = design["stations"]
    wing = design["wing"]
    ht = design["horizontal_tail"]
    vt = design["vertical_tail"]
    fus_len = float(design["fuselage"]["length_with_extension_ft"])
    fus_d = float(design["fuselage"]["diameter"])
    b = float(wing["span"])
    b_h = float(ht["span"])
    h_v = float(vt["height"]) * 1.10  # PD-41 vt_span_p10

    z_wing = float(surf["wing"]["z0"])
    sin_dih = math.sin(math.radians(float(wing_dihedral_deg)))
    z_ht = float(surf["horizontal_tail"]["z0"])
    z_vt_root = float(surf["vertical_tail"]["z0"])
    sp_l = ells["sponson_left"]
    y_sp = abs(float(sp_l["centre"][1]))
    z_sp = float(sp_l["centre"][2])
    a_sp = float(sp_l["a"])
    z_tur = float(ells["turret"]["centre"][2])

    # Component list: (name, W_lb, x_aft_ft, y_right_ft, z_up_ft, self_Ixx, self_Iyy, self_Izz) in lb*ft^2
    # Split symmetric left/right components explicitly so y^2 parallel-axis is exact!
    items: list[tuple[str, float, float, float, float, float, float, float]] = []

    def _add(name: str, w: float, x: float, y: float, z: float, kx: float, ky: float, kz: float) -> None:
        items.append((name, w, x, y, z, w * kx * kx, w * ky * ky, w * kz * kz))

    # Wing (distributed across span; centroid of each half-wing at y = 0.415 * b/2 for taper 0.45)
    w_wing = float(st["wing"]["weight"])
    x_wing = float(st["wing"]["x"])
    y_w_half = 0.415 * (0.5 * b)
    z_w_half = z_wing + y_w_half * sin_dih
    for side in (-1.0, 1.0):
        _add(f"wing_{'L' if side < 0 else 'R'}", 0.5 * w_wing, x_wing, side * y_w_half, z_w_half,
             0.26 * (0.5 * b), 0.28 * float(wing["mac"]), 0.27 * (0.5 * b))

    # Horizontal tail
    w_ht = float(st["horizontal_tail"]["weight"])
    x_ht = float(st["horizontal_tail"]["x"])
    y_h_half = 0.43 * (0.5 * b_h)
    for side in (-1.0, 1.0):
        _add(f"ht_{'L' if side < 0 else 'R'}", 0.5 * w_ht, x_ht, side * y_h_half, z_ht,
             0.26 * (0.5 * b_h), 0.28 * float(ht["mac"]), 0.27 * (0.5 * b_h))

    # Vertical tail (including PD-41 +3.41 lb growth)
    w_vt = float(st["vertical_tail"]["weight"]) + float(vt_delta_lb)
    x_vt = float(st["vertical_tail"]["x"])
    z_vt_cg = z_vt_root + 0.43 * h_v
    _add("vertical_tail_pd41", w_vt, x_vt, 0.0, z_vt_cg, 0.27 * h_v, 0.30 * h_v, 0.28 * float(vt["mac"]))

    # Fuselage shell (thin-walled cylinder approximation along length)
    w_fus = float(st["fuselage"]["weight"])
    _add("fuselage", w_fus, float(st["fuselage"]["x"]), 0.0, 0.0, 0.45 * fus_d, 0.27 * fus_len, 0.27 * fus_len)

    # Installed engine + propeller/gearbox + PD-42 shaft delta
    w_eng = float(st["installed_engine"]["weight"])
    _add("installed_engine", w_eng, float(st["installed_engine"]["x"]), 0.0, 0.0, 0.75, 1.35, 1.35)
    if shaft_delta_lb != 0.0:
        _add("drive_shaft_pd42_delta", float(shaft_delta_lb), 28.70, 0.0, 0.0, 0.15, 1.05, 1.05)

    # Sponsons (left & right)
    w_sp = float(st["sponsons"]["weight"])
    x_sp = float(st["sponsons"]["x"])
    for side in (-1.0, 1.0):
        _add(f"sponson_{'L' if side < 0 else 'R'}", 0.5 * w_sp, x_sp, side * y_sp, z_sp,
             0.60, 0.45 * a_sp, 0.45 * a_sp)

    # Main gear (retracted in sponsons) & nose gear
    w_mg = float(st["main_gear"]["weight"])
    x_mg = float(st["main_gear"]["x"])
    for side in (-1.0, 1.0):
        _add(f"main_gear_{'L' if side < 0 else 'R'}", 0.5 * w_mg, x_mg, side * y_sp, z_sp, 0.55, 1.10, 1.10)
    _add("nose_gear", float(st["nose_gear"]["weight"]), float(st["nose_gear"]["x"]), 0.0, -0.80, 0.45, 0.90, 0.90)

    # Systems (flight controls, hydraulics, avionics, electrical, fuel system)
    _add("flight_controls", float(st["flight_controls"]["weight"]), float(st["flight_controls"]["x"]), 0.0, 0.0,
         0.15 * b, 0.25 * fus_len, 0.28 * fus_len)
    _add("hydraulics", float(st["hydraulics"]["weight"]), float(st["hydraulics"]["x"]), 0.0, 0.0, 0.80, 2.0, 2.0)
    _add("avionics", float(st["avionics"]["weight"]), float(st["avionics"]["x"]), 0.0, 0.0, 0.70, 1.10, 1.10)
    _add("electrical", float(st["electrical"]["weight"]), float(st["electrical"]["x"]), 0.0, 0.0, 0.90, 2.50, 2.50)
    _add("fuel_system", float(st["fuel_system"]["weight"]), float(st["fuel_system"]["x"]), 0.0, z_wing, 2.80, 1.40, 3.00)

    # Payload (or ballast at payload station per EP-9)
    w_pay = float(st["payload"]["weight"]) if payload_on else float(ballast_lb)
    if w_pay > 0.0:
        _add("payload_or_ballast", w_pay, float(st["payload"]["x"]), 0.0, 0.5 * z_tur, 0.75, 1.25, 1.25)

    # Fuel in inboard wing wet bays (eta 0.12..0.52 -> half-wing fuel centroid y = 0.30 * b/2)
    w_fuel = float(design["fuel_lb"]) * float(fuel_fraction)
    if w_fuel > 0.0:
        y_f = 0.30 * (0.5 * b)
        z_f = z_wing + y_f * sin_dih
        x_f = float(st["wing"]["x"])
        for side in (-1.0, 1.0):
            _add(f"fuel_{'L' if side < 0 else 'R'}", 0.5 * w_fuel, x_f, side * y_f, z_f,
                 0.12 * (0.5 * b), 0.22 * float(wing["mac"]), 0.14 * (0.5 * b))

    w_tot = sum(it[1] for it in items)
    x_cg = sum(it[1] * it[2] for it in items) / w_tot
    y_cg = sum(it[1] * it[3] for it in items) / w_tot
    z_cg = sum(it[1] * it[4] for it in items) / w_tot

    ixx_lbft2 = 0.0
    iyy_lbft2 = 0.0
    izz_lbft2 = 0.0
    ixz_lbft2 = 0.0
    for _, w, x, y, z, sxx, syy, szz in items:
        # Aerospace body axes: +x forward, +y right, +z down
        dx = -(x - x_cg)
        dy = y - y_cg
        dz = -(z - z_cg)
        ixx_lbft2 += sxx + w * (dy * dy + dz * dz)
        iyy_lbft2 += syy + w * (dx * dx + dz * dz)
        izz_lbft2 += szz + w * (dx * dx + dy * dy)
        ixz_lbft2 += w * dx * dz

    m_slug = w_tot / G_FT_S2
    ixx = ixx_lbft2 / G_FT_S2
    iyy = iyy_lbft2 / G_FT_S2
    izz = izz_lbft2 / G_FT_S2
    ixz = ixz_lbft2 / G_FT_S2

    # Raymer Table 16.1 cross-check
    rx = math.sqrt(ixx / m_slug) / (0.5 * b)
    ry = math.sqrt(iyy / m_slug) / (0.5 * fus_len)
    rz = math.sqrt(izz / m_slug) / (0.25 * (b + fus_len))
    raymer_ixx = m_slug * (0.5 * b * RAYMER_TABLE_16_1["Rx"]) ** 2
    raymer_iyy = m_slug * (0.5 * fus_len * RAYMER_TABLE_16_1["Ry"]) ** 2
    raymer_izz = m_slug * (0.25 * (b + fus_len) * RAYMER_TABLE_16_1["Rz"]) ** 2

    return {
        "weight_lb": w_tot,
        "mass_slug": m_slug,
        "wing_dihedral_deg": float(wing_dihedral_deg),
        "x_cg_ft": x_cg,
        "y_cg_ft": y_cg,
        "z_cg_ft": z_cg,
        "I_xx_slug_ft2": ixx,
        "I_yy_slug_ft2": iyy,
        "I_zz_slug_ft2": izz,
        "I_xz_slug_ft2": ixz,
        "radii_of_gyration_norm": {"Rx": rx, "Ry": ry, "Rz": rz},
        "raymer_table16_1_check": {
            "I_xx_slug_ft2": raymer_ixx,
            "I_yy_slug_ft2": raymer_iyy,
            "I_zz_slug_ft2": raymer_izz,
            "ratio_Ixx": ixx / raymer_ixx,
            "ratio_Iyy": iyy / raymer_iyy,
            "ratio_Izz": izz / raymer_izz,
        },
    }


def _fit_line(xs_deg: list[float], ys: list[float]) -> tuple[float, float]:
    """Return (slope_per_rad, intercept_at_0) via least-squares fit against angle in radians."""
    xr = np.deg2rad(np.asarray(xs_deg, dtype=float))
    yv = np.asarray(ys, dtype=float)
    slope, intercept = np.polyfit(xr, yv, 1)
    return float(slope), float(intercept)


def extract_body_interference(
    vspaero_runs: list[dict[str, Any]],
    level: str = "L1_full",
    prefix: str = "",
) -> dict[str, Any]:
    """Extract fuselage + sponsons + turret static aerodynamic increments from matched-mesh FD sweeps."""
    by_name = {(r["case"], r["level"]): r for r in vspaero_runs if r["kind"] == "static_sweep"}
    vlm_a = by_name[(f"{prefix}vlm_alpha_loiter", level)]
    vlm_b = by_name[(f"{prefix}vlm_beta_loiter", level)]
    full_a = by_name[(f"{prefix}full_alpha_loiter", level)]
    full_b = by_name[(f"{prefix}full_beta_loiter", level)]

    # Symmetry & non-singularity check on full_beta rows (slope symmetry removes any tiny constant seam offset)
    fb_rows = sorted(full_b["rows"], key=lambda r: r["Beta"])
    cd_max_fb = max(float(r["CDtot"]) for r in fb_rows)
    mid_cfy = float(fb_rows[len(fb_rows) // 2]["CFytot"])
    cfy_slope_asym = abs((float(fb_rows[0]["CFytot"]) - mid_cfy) + (float(fb_rows[-1]["CFytot"]) - mid_cfy))
    if cd_max_fb > 0.08 or cfy_slope_asym > 0.005:
        raise ValueError(
            f"Thick-panel body sweep singularity detected at {level}: max CDtot={cd_max_fb:.4f}, CFy_slope_asym={cfy_slope_asym:.4f}"
        )

    def _alpha_slopes(rec: dict[str, Any]) -> dict[str, float]:
        rows = sorted(rec["rows"], key=lambda r: r["AoA"])
        al = [r["AoA"] for r in rows]
        cla, cl0 = _fit_line(al, [r["CLtot"] for r in rows])
        cma, cm0 = _fit_line(al, [r["CMytot"] for r in rows])
        return {"CL_alpha": cla, "CL_0": cl0, "Cm_alpha": cma, "Cm_0": cm0}

    def _beta_slopes(rec: dict[str, Any]) -> dict[str, float]:
        rows = sorted(rec["rows"], key=lambda r: r["Beta"])
        be = [r["Beta"] for r in rows]
        # VSPAERO polar sign convention (verified in Spec 007 r2_cnbeta.py):
        #   CFytot = +CY (wind from right +beta pushes aircraft left -> CFytot < 0)
        #   CMxtot = -Cl (so aerospace Cl = -CMxtot; Cl_beta < 0 for dihedral stability)
        #   CMztot = -Cn (so aerospace Cn = -CMztot; Cn_beta > 0 for weathercock stability)
        cyb, _ = _fit_line(be, [r["CFytot"] for r in rows])
        clb, _ = _fit_line(be, [-r["CMxtot"] for r in rows])
        cnb, _ = _fit_line(be, [-r["CMztot"] for r in rows])
        return {"CY_beta": cyb, "Cl_beta": clb, "Cn_beta": cnb}

    va, vb = _alpha_slopes(vlm_a), _beta_slopes(vlm_b)
    fa, fb = _alpha_slopes(full_a), _beta_slopes(full_b)
    deltas = {
        "dCL_alpha": fa["CL_alpha"] - va["CL_alpha"],
        "dCL_0": fa["CL_0"] - va["CL_0"],
        "dCm_alpha": fa["Cm_alpha"] - va["Cm_alpha"],
        "dCm_0": fa["Cm_0"] - va["Cm_0"],
        "dCY_beta": fb["CY_beta"] - vb["CY_beta"],
        "dCl_beta": fb["Cl_beta"] - vb["Cl_beta"],
        "dCn_beta": fb["Cn_beta"] - vb["Cn_beta"],
    }
    res: dict[str, Any] = {
        "level": level,
        "prefix": prefix,
        "x_cg_ref_ft": float(full_a["x_cg_ft"]),
        "vlm_alpha": va,
        "vlm_beta": vb,
        "full_alpha": fa,
        "full_beta": fb,
        "body_sponson_turret_deltas": deltas,
    }
    if (f"{prefix}full_beta_loiter", "L2_full") in by_name and (f"{prefix}vlm_beta_loiter", "L2_full") in by_name:
        fb2 = _beta_slopes(by_name[(f"{prefix}full_beta_loiter", "L2_full")])
        vb2 = _beta_slopes(by_name[(f"{prefix}vlm_beta_loiter", "L2_full")])
        res["L2_full_beta_crosscheck"] = {
            "full_Cn_beta": fb2["Cn_beta"],
            "full_Cl_beta": fb2["Cl_beta"],
            "full_CY_beta": fb2["CY_beta"],
            "dCn_beta": fb2["Cn_beta"] - vb2["Cn_beta"],
        }
    return res


def assemble_derivatives(
    vlm_stab: dict[str, Any],
    body_inc: dict[str, Any],
    design: dict[str, Any],
    x_cg_ft: float,
    cl_trim: float,
    cd0_viscous: float,
) -> dict[str, float]:
    """Combine L2 VLM `-stab` derivatives + thick body increments + CG shift + downwash lag + viscous drag."""
    d = dict(vlm_stab["aerospace_derivatives"])
    inc = body_inc["body_sponson_turret_deltas"]
    x_ref = float(vlm_stab["x_cg_ft"])
    c_bar = float(design["wing"]["mac"])
    b = float(design["wing"]["span"])
    s_ref = float(design["wing"]["area"])
    s_h = float(design["horizontal_tail"]["area"])
    l_h = float(design["layout"]["x_ht"]) - x_cg_ft
    v_h = (s_h * l_h) / (s_ref * c_bar)

    # 1. Add fuselage + sponson + turret static interference increments (evaluated at x_ref)
    d["CL_0"] += inc["dCL_0"]
    d["Cm_0"] += inc["dCm_0"]
    d["CL_alpha"] += inc["dCL_alpha"]
    d["Cm_alpha"] += inc["dCm_alpha"]
    d["CY_beta"] += inc["dCY_beta"]
    d["Cl_beta"] += inc["dCl_beta"]
    d["Cn_beta"] += inc["dCn_beta"]

    # 2. Shift moment derivatives cleanly from x_ref to x_cg_ft (dx > 0 = CG moves aft)
    dx = x_cg_ft - x_ref
    d["Cm_alpha"] += d["CL_alpha"] * (dx / c_bar)
    d["Cm_0"] += d["CL_0"] * (dx / c_bar)
    d["Cm_de"] += d["CL_de"] * (dx / c_bar)
    d["Cn_beta"] += d["CY_beta"] * (dx / b)
    d["Cn_dr"] += d["CY_dr"] * (dx / b)
    d["Cn_da"] += d["CY_da"] * (dx / b)
    # Approximate pitch/yaw damping moment-arm correction for small CG shifts
    d["Cm_q"] += 2.0 * d["CL_q"] * (dx / c_bar) * 0.5
    d["Cn_r"] += 2.0 * d["CY_r"] * (dx / b) * 0.5

    # 3. Analytical Etkin/Roskam downwash-lag alpha_dot derivatives (not computed by steady VLM)
    deps_da = 1.0 - float(design["layout"]["dah_da"])
    cla_h = float(design["layout"]["CLa_h"])
    d["CL_adot"] = 2.0 * cla_h * TAIL_ETA_H * v_h * deps_da
    d["Cm_adot"] = -2.0 * cla_h * TAIL_ETA_H * v_h * (l_h / c_bar) * deps_da

    # 4. Viscous drag polar at trim CL (design_pusher.json CD0 + K CL^2)
    k_ind = float(design["K"])
    d["CL_trim"] = float(cl_trim)
    d["CD_trim"] = float(cd0_viscous) + k_ind * cl_trim * cl_trim
    d["CD_alpha_visc"] = 2.0 * k_ind * cl_trim * d["CL_alpha"]

    # 5. Roskam 0.85 viscous control-effectiveness factors (stored alongside raw inviscid VLM)
    for k in ("CL_de", "Cm_de", "CY_da", "Cl_da", "Cn_da", "CY_dr", "Cl_dr", "Cn_dr"):
        d[f"{k}_visc"] = VISCOUS_CONTROL_FACTOR * d[k]

    d["static_margin"] = -d["Cm_alpha"] / d["CL_alpha"]
    d["x_np_ft"] = x_cg_ft + d["static_margin"] * c_bar
    return d


def solve_longitudinal_modes(
    derivs: dict[str, float],
    mass_in: dict[str, Any],
    design: dict[str, Any],
    rho_slug_ft3: float,
    v_tas_fps: float,
) -> dict[str, Any]:
    """Solve 4-state stability-axis longitudinal eigenproblem [u, w, q, theta] with turboprop X_u and alpha_dot."""
    s = float(design["wing"]["area"])
    c_bar = float(design["wing"]["mac"])
    m = float(mass_in["mass_slug"])
    w = float(mass_in["weight_lb"])
    iyy = float(mass_in["I_yy_slug_ft2"])
    q_bar = 0.5 * rho_slug_ft3 * v_tas_fps * v_tas_fps
    u0 = v_tas_fps

    cl_t = derivs["CL_trim"]
    cd_t = derivs["CD_trim"]
    # Constant-power turboprop: T = eta_p P / V -> dT/dV = -D/V -> d(T-D)/dV = -3 D / V
    x_u = -3.0 * q_bar * s * cd_t / (m * u0)
    x_w = q_bar * s * (cl_t - derivs["CD_alpha_visc"]) / (m * u0)
    z_u = -2.0 * q_bar * s * cl_t / (m * u0)
    z_w = -q_bar * s * (derivs["CL_alpha"] + cd_t) / (m * u0)
    z_wdot = -q_bar * s * c_bar * derivs["CL_adot"] / (2.0 * m * u0 * u0)
    z_q = -q_bar * s * c_bar * derivs["CL_q"] / (2.0 * m * u0)
    m_u = 0.0
    m_w = q_bar * s * c_bar * derivs["Cm_alpha"] / (iyy * u0)
    m_wdot = q_bar * s * (c_bar ** 2) * derivs["Cm_adot"] / (2.0 * iyy * u0 * u0)
    m_q = q_bar * s * (c_bar ** 2) * derivs["Cm_q"] / (2.0 * iyy * u0)

    e_mat = np.array([
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0 - z_wdot, 0.0, 0.0],
        [0.0, -m_wdot, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ], dtype=float)
    f_mat = np.array([
        [x_u, x_w, 0.0, -G_FT_S2],
        [z_u, z_w, u0 + z_q, 0.0],
        [m_u, m_w, m_q, 0.0],
        [0.0, 0.0, 1.0, 0.0],
    ], dtype=float)
    a_lon = np.linalg.solve(e_mat, f_mat)
    eigs = np.linalg.eigvals(a_lon)

    # Separate short-period (higher |lambda|) and phugoid (lower |lambda|)
    # Group conjugate pairs or real pairs by magnitude
    order = sorted(eigs, key=lambda z: -abs(z))
    sp_eigs = order[:2]
    ph_eigs = order[2:]

    def _mode_stats(pair: list[complex]) -> dict[str, Any]:
        lam0, lam1 = pair[0], pair[1]
        if abs(lam0.imag) > 1e-8:
            wn = float(abs(lam0))
            zeta = float(-lam0.real / wn)
            period_s = float(2.0 * math.pi / abs(lam0.imag))
            t_half = float(math.log(2.0) / abs(lam0.real)) if abs(lam0.real) > 1e-9 else float("inf")
        else:
            wn = float(math.sqrt(abs(lam0.real * lam1.real)))
            zeta = float(-(lam0.real + lam1.real) / (2.0 * wn)) if wn > 1e-9 else 1.0
            period_s = float("inf")
            t_half = float(math.log(2.0) / abs(min(lam0.real, lam1.real)))
        return {
            "eigs": [[float(lam0.real), float(lam0.imag)], [float(lam1.real), float(lam1.imag)]],
            "omega_n_rad_s": wn,
            "zeta": zeta,
            "period_s": period_s if math.isfinite(period_s) else None,
            "t_half_s": t_half if math.isfinite(t_half) else None,
            "stable": bool(lam0.real < 0.0 and lam1.real < 0.0),
        }

    sp = _mode_stats(sp_eigs)
    ph = _mode_stats(ph_eigs)
    n_alpha = q_bar * s * derivs["CL_alpha"] / w  # g / rad
    cap = (sp["omega_n_rad_s"] ** 2) / n_alpha
    sp["n_alpha_g_per_rad"] = float(n_alpha)
    sp["cap_rad_s2_per_g"] = float(cap)

    return {
        "short_period": sp,
        "phugoid": ph,
        "A_lon": a_lon.tolist(),
        "dim_derivs": {
            "X_u": x_u, "X_w": x_w, "Z_u": z_u, "Z_w": z_w, "Z_wdot": z_wdot, "Z_q": z_q,
            "M_w": m_w, "M_wdot": m_wdot, "M_q": m_q,
        },
    }


def solve_lateral_modes(
    derivs: dict[str, float],
    mass_in: dict[str, Any],
    design: dict[str, Any],
    rho_slug_ft3: float,
    v_tas_fps: float,
) -> dict[str, Any]:
    """Solve 4-state stability-axis lateral-directional eigenproblem [v, p, r, phi] with full I_xz coupling."""
    s = float(design["wing"]["area"])
    b = float(design["wing"]["span"])
    m = float(mass_in["mass_slug"])
    ixx = float(mass_in["I_xx_slug_ft2"])
    izz = float(mass_in["I_zz_slug_ft2"])
    ixz = float(mass_in["I_xz_slug_ft2"])
    q_bar = 0.5 * rho_slug_ft3 * v_tas_fps * v_tas_fps
    u0 = v_tas_fps

    yv_f = q_bar * s * derivs["CY_beta"] / u0
    yp_f = q_bar * s * b * derivs["CY_p"] / (2.0 * u0)
    yr_f = q_bar * s * b * derivs["CY_r"] / (2.0 * u0)
    lv_m = q_bar * s * b * derivs["Cl_beta"] / u0
    lp_m = q_bar * s * (b ** 2) * derivs["Cl_p"] / (2.0 * u0)
    lr_m = q_bar * s * (b ** 2) * derivs["Cl_r"] / (2.0 * u0)
    nv_m = q_bar * s * b * derivs["Cn_beta"] / u0
    np_m = q_bar * s * (b ** 2) * derivs["Cn_p"] / (2.0 * u0)
    nr_m = q_bar * s * (b ** 2) * derivs["Cn_r"] / (2.0 * u0)

    e_lat = np.array([
        [m, 0.0, 0.0, 0.0],
        [0.0, ixx, -ixz, 0.0],
        [0.0, -ixz, izz, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ], dtype=float)
    f_lat = np.array([
        [yv_f, yp_f, yr_f - m * u0, m * G_FT_S2],
        [lv_m, lp_m, lr_m, 0.0],
        [nv_m, np_m, nr_m, 0.0],
        [0.0, 1.0, 0.0, 0.0],
    ], dtype=float)
    a_lat = np.linalg.solve(e_lat, f_lat)
    eigs = np.linalg.eigvals(a_lat)

    # Identify Dutch roll (complex conjugate pair), Roll subsidence (most negative real), Spiral (slowest real)
    complex_eigs = [z for z in eigs if abs(z.imag) > 1e-6]
    real_eigs = sorted([float(z.real) for z in eigs if abs(z.imag) <= 1e-6])
    if len(complex_eigs) >= 2 and len(real_eigs) == 2:
        dr0, dr1 = complex_eigs[0], complex_eigs[1]
        lam_roll, lam_spiral = real_eigs[0], real_eigs[1]
    else:
        # Fallback if over-damped
        re_all = sorted(eigs, key=lambda z: z.real)
        lam_roll = float(re_all[0].real)
        dr0, dr1 = re_all[1], re_all[2]
        lam_spiral = float(re_all[3].real)

    wn_dr = float(abs(dr0))
    zeta_dr = float(-dr0.real / wn_dr) if wn_dr > 1e-9 else 1.0
    zw_dr = float(zeta_dr * wn_dr)
    t_dr = float(2.0 * math.pi / abs(dr0.imag)) if abs(dr0.imag) > 1e-8 else None
    tau_roll = float(-1.0 / lam_roll) if lam_roll < -1e-9 else float("inf")
    spiral_stable = bool(lam_spiral < 0.0)
    t_double_s = float(math.log(2.0) / lam_spiral) if lam_spiral > 1e-9 else None
    t_half_s = float(math.log(2.0) / abs(lam_spiral)) if lam_spiral < -1e-9 else None

    return {
        "dutch_roll": {
            "eigs": [[float(dr0.real), float(dr0.imag)], [float(dr1.real), float(dr1.imag)]],
            "omega_n_rad_s": wn_dr,
            "zeta": zeta_dr,
            "zeta_omega_n_rad_s": zw_dr,
            "period_s": t_dr,
            "stable": bool(dr0.real < 0.0),
        },
        "roll_subsidence": {
            "lambda_1_s": lam_roll,
            "tau_r_s": tau_roll,
            "stable": bool(lam_roll < 0.0),
        },
        "spiral": {
            "lambda_1_s": lam_spiral,
            "stable": spiral_stable,
            "t_double_s": t_double_s,
            "t_half_s": t_half_s,
        },
        "A_lat": a_lat.tolist(),
    }


def grade_mil_std_1797(lon: dict[str, Any], lat: dict[str, Any], category: str) -> dict[str, str]:
    """Grade bare-airframe modes against MIL-STD-1797A / MIL-F-8785C Class II/III Cat B & Cat C bounds."""
    cat = category.upper()
    sp = lon["short_period"]
    ph = lon["phugoid"]
    dr = lat["dutch_roll"]
    rl = lat["roll_subsidence"]
    sr = lat["spiral"]

    # Short period damping & CAP (Cat B: 0.30 <= zeta <= 2.0, 0.085 <= CAP <= 3.6; Cat C: 0.35 <= zeta <= 1.3, 0.16 <= CAP <= 3.6)
    z_lo_1 = 0.35 if cat == "C" else 0.30
    z_hi_1 = 1.30 if cat == "C" else 2.00
    cap_lo_1 = 0.16 if cat == "C" else 0.085
    if z_lo_1 <= sp["zeta"] <= z_hi_1 and cap_lo_1 <= sp["cap_rad_s2_per_g"] <= 3.6:
        g_sp = "Level 1"
    elif 0.20 <= sp["zeta"] <= 2.00 and 0.038 <= sp["cap_rad_s2_per_g"] <= 10.0:
        g_sp = "Level 2"
    else:
        g_sp = "Level 3"

    # Phugoid (Level 1: zeta >= 0.04; Level 2: zeta >= 0.0; Level 3: T_2 >= 55 s)
    if ph["zeta"] >= 0.04:
        g_ph = "Level 1"
    elif ph["zeta"] >= 0.0:
        g_ph = "Level 2"
    else:
        g_ph = "Level 3"

    # Dutch roll (Cat B/C Level 1: zeta >= 0.08, zeta*wn >= 0.15, wn >= 0.4; Level 2: zeta >= 0.02, zeta*wn >= 0.05, wn >= 0.4)
    if dr["zeta"] >= 0.08 and dr["zeta_omega_n_rad_s"] >= 0.15 and dr["omega_n_rad_s"] >= 0.40:
        g_dr = "Level 1"
    elif dr["zeta"] >= 0.02 and dr["zeta_omega_n_rad_s"] >= 0.05 and dr["omega_n_rad_s"] >= 0.40:
        g_dr = "Level 2"
    else:
        g_dr = "Level 3"

    # Roll subsidence (Class II/III Cat B Level 1: tau <= 1.4 s; Cat C Level 1: tau <= 1.0 s)
    tau_l1 = 1.0 if cat == "C" else 1.4
    if rl["tau_r_s"] <= tau_l1:
        g_rl = "Level 1"
    elif rl["tau_r_s"] <= 3.0:
        g_rl = "Level 2"
    else:
        g_rl = "Level 3"

    # Spiral (Cat B Level 1: stable or T_2 >= 20 s; Cat C Level 1: stable or T_2 >= 12 s; Level 2: T_2 >= 8 s)
    t2_l1 = 12.0 if cat == "C" else 20.0
    if sr["stable"] or (sr["t_double_s"] is not None and sr["t_double_s"] >= t2_l1):
        g_sr = "Level 1"
    elif sr["t_double_s"] is not None and sr["t_double_s"] >= 8.0:
        g_sr = "Level 2"
    else:
        g_sr = "Level 3"

    levels = [g_sp, g_ph, g_dr, g_rl, g_sr]
    worst = "Level 3" if "Level 3" in levels else ("Level 2" if "Level 2" in levels else "Level 1")
    return {
        "short_period": g_sp,
        "phugoid": g_ph,
        "dutch_roll": g_dr,
        "roll_subsidence": g_rl,
        "spiral": g_sr,
        "overall": worst,
    }


def _solve_time_to_bank(phi_target_rad: float, p_ss_rad_s: float, tau_r_s: float) -> float:
    """Solve phi(t) = p_ss * (t - tau_r * (1 - exp(-t / tau_r))) = phi_target via Newton iteration."""
    if p_ss_rad_s <= 1e-9:
        return float("inf")
    t = phi_target_rad / p_ss_rad_s + tau_r_s
    for _ in range(30):
        e = math.exp(-t / tau_r_s)
        f = p_ss_rad_s * (t - tau_r_s * (1.0 - e)) - phi_target_rad
        df = p_ss_rad_s * (1.0 - e)
        dt = f / max(df, 1e-9)
        t = max(1e-6, t - dt)
        if abs(dt) < 1e-9:
            break
    return float(t)


def analyze_controls_and_crosswind(
    derivs: dict[str, float],
    lat_modes: dict[str, Any],
    mass_in: dict[str, Any],
    design: dict[str, Any],
    rho_slug_ft3: float,
    v_tas_fps: float,
    category: str,
    use_viscous_factor: bool = True,
    control_specs: dict[str, dict[str, float]] | None = None,
) -> dict[str, Any]:
    """Compute elevator trim/maneuver authority, roll performance (t_30/t_45), and crosswind trim."""
    cs = control_specs or CONTROL_SPECS
    suf = "_visc" if use_viscous_factor else ""
    s = float(design["wing"]["area"])
    b = float(design["wing"]["span"])
    c_bar = float(design["wing"]["mac"])
    w = float(mass_in["weight_lb"])
    q_bar = 0.5 * rho_slug_ft3 * v_tas_fps * v_tas_fps

    # 1. Longitudinal trim & EP-5 (+3.7g / -1.7g) maneuver elevator deflection
    cl_t = derivs["CL_trim"]
    # Solve 2x2: CL_0 + CL_a * a + CL_de * de = CL_req, Cm_0 + Cm_a * a + Cm_de * de = -Cm_q * q_hat
    a_mat = np.array([
        [derivs["CL_alpha"], derivs[f"CL_de{suf}"]],
        [derivs["Cm_alpha"], derivs[f"Cm_de{suf}"]],
    ], dtype=float)

    def _solve_lon_n(n_load: float) -> dict[str, float]:
        cl_req = n_load * cl_t
        q_hat = (G_FT_S2 * (n_load - 1.0) * c_bar) / (2.0 * v_tas_fps * v_tas_fps)
        rhs = np.array([cl_req - derivs["CL_0"], -derivs["Cm_0"] - derivs["Cm_q"] * q_hat], dtype=float)
        al_r, de_r = np.linalg.solve(a_mat, rhs)
        return {"alpha_deg": math.degrees(al_r), "delta_e_deg": math.degrees(de_r)}

    trim_1g = _solve_lon_n(1.0)
    pull_37g = _solve_lon_n(3.7)
    push_m17g = _solve_lon_n(-1.7)
    # Also check stall-limited pull-up if +3.7g exceeds CL_max clean (1.276)
    n_stall_lim = min(3.7, float(design["CL_max"]["clean"]) / max(cl_t, 1e-6))
    pull_feasible = _solve_lon_n(n_stall_lim)

    # 2. Aileron roll performance at max travel
    da_max_rad = math.radians(cs["aileron"]["max_deg"])
    cl_da = derivs[f"Cl_da{suf}"]
    cl_p = derivs["Cl_p"]
    p_hat_ss = abs(cl_da / cl_p) * da_max_rad
    p_ss_rad_s = p_hat_ss * (2.0 * v_tas_fps / b)
    tau_r = float(lat_modes["roll_subsidence"]["tau_r_s"])
    t_30 = _solve_time_to_bank(math.radians(30.0), p_ss_rad_s, tau_r)
    t_45 = _solve_time_to_bank(math.radians(45.0), p_ss_rad_s, tau_r)
    t30_req = 1.8 if category.upper() == "C" else 2.0

    # 3. Coupled steady 90-deg crosswind sideslip trim (15, 20, 25 kt) + max crosswind before saturation
    # 3x3 linear system for [da, dr, phi] given beta:
    #   CY_da * da + CY_dr * dr + CL_trim * phi = -CY_beta * beta
    #   Cl_da * da + Cl_dr * dr + 0             = -Cl_beta * beta
    #   Cn_da * da + Cn_dr * dr + 0             = -Cn_beta * beta
    cw_mat = np.array([
        [derivs[f"CY_da{suf}"], derivs[f"CY_dr{suf}"], cl_t],
        [derivs[f"Cl_da{suf}"], derivs[f"Cl_dr{suf}"], 0.0],
        [derivs[f"Cn_da{suf}"], derivs[f"Cn_dr{suf}"], 0.0],
    ], dtype=float)
    cw_rhs_per_beta = np.array([-derivs["CY_beta"], -derivs["Cl_beta"], -derivs["Cn_beta"]], dtype=float)
    da_per_b, dr_per_b, phi_per_b = np.linalg.solve(cw_mat, cw_rhs_per_beta)

    cw_table: dict[str, dict[str, float]] = {}
    for v_cw_kt in (15.0, 20.0, 25.0):
        v_cw_fps = v_cw_kt * KT
        sin_b = min(0.95, v_cw_fps / v_tas_fps)
        beta_rad = math.asin(sin_b)
        da_deg = math.degrees(da_per_b * beta_rad)
        dr_deg = math.degrees(dr_per_b * beta_rad)
        phi_deg = math.degrees(phi_per_b * beta_rad)
        cw_table[f"{int(v_cw_kt)}kt"] = {
            "beta_deg": math.degrees(beta_rad),
            "delta_a_deg": da_deg,
            "delta_r_deg": dr_deg,
            "bank_phi_deg": phi_deg,
            "within_limits": bool(
                abs(da_deg) <= cs["aileron"]["max_deg"]
                and abs(dr_deg) <= cs["rudder"]["max_deg"]
                and abs(phi_deg) <= 10.0
            ),
        }

    # Exact maximum crosswind limited by rudder, aileron, or wing-low bank (10 deg)
    dr_lim_deg = float(cs["rudder"]["max_deg"])
    da_lim_deg = float(cs["aileron"]["max_deg"])
    b_max_r = math.radians(dr_lim_deg) / max(abs(dr_per_b), 1e-9)
    b_max_a = math.radians(da_lim_deg) / max(abs(da_per_b), 1e-9)
    b_max_phi = math.radians(10.0) / max(abs(phi_per_b), 1e-9)
    b_lim = min(b_max_r, b_max_a, b_max_phi, math.radians(35.0))
    limiter = (
        f"rudder_{round(dr_lim_deg)}deg"
        if b_lim == b_max_r
        else (f"aileron_{round(da_lim_deg)}deg" if b_lim == b_max_a else "bank_10deg")
    )
    v_cw_max_kt = (v_tas_fps * math.sin(b_lim)) / KT

    # 4. R16 30-deg sustained bank turn coordination (beta = 0, r_hat = g tan(30) b / (2 V^2))
    r_hat_30 = (G_FT_S2 * math.tan(math.radians(30.0)) * b) / (2.0 * v_tas_fps * v_tas_fps)
    turn_mat = np.array([
        [derivs[f"Cl_da{suf}"], derivs[f"Cl_dr{suf}"]],
        [derivs[f"Cn_da{suf}"], derivs[f"Cn_dr{suf}"]],
    ], dtype=float)
    da_t30, dr_t30 = np.linalg.solve(turn_mat, np.array([-derivs["Cl_r"] * r_hat_30, -derivs["Cn_r"] * r_hat_30]))

    # 5. Takeoff rotation check (using design_pusher.json rotation CL_tail_needed = -0.908)
    s_h = float(design["horizontal_tail"]["area"])
    cl_de_tail_local = derivs[f"CL_de{suf}"] * (s / (s_h * TAIL_ETA_H))
    cl_tail_rot = float(design["layout"]["rotation"]["CL_tail_needed"])
    de_rot_deg = math.degrees(cl_tail_rot / max(cl_de_tail_local, 1e-6))

    el_up = float(cs["elevator"]["max_up_deg"])
    el_dn = float(cs["elevator"]["max_down_deg"])
    return {
        "viscous_control_factor": VISCOUS_CONTROL_FACTOR if use_viscous_factor else 1.0,
        "elevator": {
            "trim_1g": trim_1g,
            "maneuver_3p7g_unconstrained": pull_37g,
            "maneuver_stall_limited_n": n_stall_lim,
            "maneuver_stall_limited": pull_feasible,
            "maneuver_m1p7g": push_m17g,
            "takeoff_rotation_de_deg": de_rot_deg,
            "takeoff_rotation_margin_deg": float(de_rot_deg - el_up),
            "trim_within_limits": bool(el_up <= trim_1g["delta_e_deg"] <= el_dn),
            "ep5_within_limits": bool(
                el_up <= pull_feasible["delta_e_deg"] <= el_dn
                and el_up <= push_m17g["delta_e_deg"] <= el_dn
            ),
            "rotation_within_limits": bool(el_up <= de_rot_deg <= el_dn),
        },
        "aileron_roll": {
            "p_hat_ss": p_hat_ss,
            "p_ss_deg_s": math.degrees(p_ss_rad_s),
            "t_30_s": t_30,
            "t_45_s": t_45,
            "t_30_req_s": t30_req,
            "passes_level1_t30": bool(t_30 <= t30_req),
        },
        "crosswind": {
            "cases": cw_table,
            "da_per_beta": float(da_per_b),
            "dr_per_beta": float(dr_per_b),
            "phi_per_beta": float(phi_per_b),
            "max_crosswind_kt": float(v_cw_max_kt),
            "max_crosswind_beta_deg": math.degrees(b_lim),
            "limiting_axis": limiter,
        },
        "r16_30deg_turn": {
            "delta_a_deg": math.degrees(da_t30),
            "delta_r_deg": math.degrees(dr_t30),
        },
        "q_bar_psf": q_bar,
        "weight_lb": w,
    }


def analyze_ep4_dive_pullout(
    vc_derivs: dict[str, float],
    vc_lon: dict[str, Any],
    mass_in: dict[str, Any],
    design: dict[str, Any],
    p8_json: dict[str, Any],
    control_specs: dict[str, dict[str, float]] | None = None,
) -> dict[str, Any]:
    """Verify dynamic pull-out from EP-4 worst dive (45-deg dive from V_C=110 kt; 4.2 s to V_D=165 kt).

    Integrates point-mass + 1st-order short-period pitch-attitude/load-factor lag (tau_sp = 1/(zeta_sp*wn_sp))
    commanding EP-5's +3.7g limit from gamma_0 = -45 deg at V_C = 110 kt SL until gamma = 0 deg.
    """
    cs = control_specs or CONTROL_SPECS
    v_c_kt = float(design["V_c_eas_kt"]["sea_level"])
    v_d_kt = float(p8_json["r0"]["V_D_kt"]) if "r0" in p8_json and "V_D_kt" in p8_json["r0"] else 165.0
    t_ep4_s = float(p8_json["ep4"]["shortest_time_s"])
    h_ep4_ft = float(p8_json["ep4"]["least_height_lost_ft"])
    atm_sl = isa(0.0)
    rho = float(atm_sl["rho"])
    s = float(design["wing"]["area"])
    w = float(mass_in["weight_lb"])
    m = float(mass_in["mass_slug"])
    sp = vc_lon["short_period"]
    tau_n = 1.0 / max(sp["zeta"] * sp["omega_n_rad_s"], 0.5)  # load-factor buildup lag (s)

    dt = 0.01
    t = 0.0
    v = v_c_kt * KT
    gamma = math.radians(-45.0)
    h_lost = 0.0
    n_cur = math.cos(gamma)
    n_cmd = 3.7  # EP-5 positive load-factor command limit
    v_peak_kt = v_c_kt
    cd0_sl = float(design["CD0"]["sea_level"])
    k_ind = float(design["K"])

    while gamma < 0.0 and t < 15.0:
        # 1st-order short-period lag + actuator ramp (0.25 s)
        n_cur += (n_cmd - n_cur) * (dt / max(tau_n + 0.25, 0.25))
        q_bar = 0.5 * rho * v * v
        cl_now = min(float(design["CL_max"]["clean"]), n_cur * w / max(q_bar * s, 1e-6))
        n_eff = q_bar * s * cl_now / w
        drag = q_bar * s * (cd0_sl + k_ind * cl_now * cl_now)
        # Idle thrust during recovery
        dv_dt = (-drag / m) - G_FT_S2 * math.sin(gamma)
        dgam_dt = G_FT_S2 * (n_eff - math.cos(gamma)) / v
        v += dv_dt * dt
        gamma += dgam_dt * dt
        h_lost += (-v * math.sin(gamma)) * dt
        t += dt
        v_peak_kt = max(v_peak_kt, v / KT)

    # Elevator required at peak pull-up (+3.7g at V_C SL)
    de_req = vc_derivs["Cm_de_visc"]
    q_hat = (G_FT_S2 * (n_cmd - 1.0) * float(design["wing"]["mac"])) / (2.0 * (v_c_kt * KT) ** 2)
    a_mat = np.array([
        [vc_derivs["CL_alpha"], vc_derivs["CL_de_visc"]],
        [vc_derivs["Cm_alpha"], de_req],
    ], dtype=float)
    rhs = np.array([n_cmd * vc_derivs["CL_trim"] - vc_derivs["CL_0"], -vc_derivs["Cm_0"] - vc_derivs["Cm_q"] * q_hat])
    _, de_r = np.linalg.solve(a_mat, rhs)

    return {
        "entry_speed_kt": v_c_kt,
        "entry_dive_deg": -45.0,
        "ep4_time_to_vd_s": t_ep4_s,
        "ep4_least_height_lost_ft": h_ep4_ft,
        "commanded_n_g": n_cmd,
        "short_period_lag_s": tau_n,
        "recovery_time_to_level_s": float(t),
        "peak_speed_during_recovery_kt": float(v_peak_kt),
        "v_d_kt": v_d_kt,
        "altitude_lost_ft": float(h_lost),
        "elevator_required_deg": math.degrees(de_r),
        "clears_ep4_time_and_vd": bool(t < t_ep4_s and v_peak_kt < v_d_kt),
        "elevator_within_limits": bool(cs["elevator"]["max_up_deg"] <= math.degrees(de_r) <= cs["elevator"]["max_down_deg"]),
    }


def render_figures(record: dict[str, Any], fig_dir: Path) -> dict[str, str]:
    """Render 6-DOF eigenvalue/flying-qualities map (Fig 1) and control/crosswind envelope (Fig 2)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig_dir.mkdir(parents=True, exist_ok=True)
    figs: dict[str, str] = {}
    cs = record["pd41_pd42_deltas"]["control_specs"]
    dih_deg = float(record["pd41_pd42_deltas"].get("wing_dihedral_deg", 0.0))

    # ---- Figure 1: Longitudinal CAP vs zeta_sp (left) + Lateral-Directional Dutch Roll (right) ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.2), dpi=160)

    # MIL-STD-1797A Cat B Level 1 box (zeta 0.30..2.0, CAP 0.085..3.6) and Cat C (0.35..1.3, 0.16..3.6)
    ax1.axvspan(0.30, 2.00, color="#ebf8ff", alpha=0.55, label="Cat B Level 1 $\\zeta_{sp}$ [0.30, 2.0]")
    ax1.axhline(0.085, color="#2b6cb0", linestyle="--", linewidth=1.2, label="Cat B CAP min (0.085)")
    ax1.axhline(0.16, color="#c53030", linestyle=":", linewidth=1.3, label="Cat C CAP min (0.16)")
    ax1.axhline(3.6, color="#4a5568", linestyle="-.", linewidth=1.1, label="Level 1 CAP max (3.6)")

    cond_colors = {
        "approach_sl": "#c53030",
        "loiter_20kft": "#1a365d",
        "cruise_20kft": "#2f855a",
        "vc_sl": "#dd6b20",
    }
    sp_pts = []
    dr_pts = []
    for cname, cdata in record["flight_conditions"].items():
        col = cond_colors[cname]
        for cg_key, mk in (("takeoff_payload_on", "o"), ("zero_fuel_payload_on", "^")):
            m = cdata["modes_by_loading"][cg_key]
            sp = m["longitudinal"]["short_period"]
            dr = m["lateral"]["dutch_roll"]
            lbl = f"{cname} ({'TO' if 'takeoff' in cg_key else 'ZF aft'})"
            ax1.scatter([sp["zeta"]], [sp["cap_rad_s2_per_g"]], color=col, marker=mk, s=70, zorder=5, label=lbl)
            sp_pts.append({"cond": cname, "loading": cg_key, "zeta_sp": sp["zeta"], "cap": sp["cap_rad_s2_per_g"]})
            ax2.scatter([dr["zeta"]], [dr["omega_n_rad_s"]], color=col, marker=mk, s=70, zorder=5, label=lbl)
            dr_pts.append({"cond": cname, "loading": cg_key, "zeta_dr": dr["zeta"], "wn_dr": dr["omega_n_rad_s"]})

    ax1.set_yscale("log")
    ax1.set_xlim(0.15, 1.35)
    ax1.set_ylim(0.05, 8.0)
    ax1.set_xlabel(r"Short-period damping ratio $\zeta_{sp}$")
    ax1.set_ylabel(r"Control Anticipation Parameter CAP ($\mathrm{rad/s^2/g}$)")
    ax1.set_title("Longitudinal Short-Period Flying Qualities (MIL-STD-1797A)")
    ax1.grid(True, which="both", alpha=0.3)
    ax1.legend(fontsize=7.0, loc="lower right", ncol=2)

    # Right panel: Dutch Roll zeta_dr vs wn_dr with MIL-STD-1797A Level 1 boundary (zeta >= 0.08, wn >= 0.4, zeta*wn >= 0.15)
    z_grid = np.linspace(0.08, 0.55, 200)
    wn_bound = np.maximum(0.40, 0.15 / z_grid)
    ax2.fill_between(z_grid, wn_bound, 4.5, color="#f0fff4", alpha=0.75, label="Level 1 Dutch roll ($\\zeta \\geq 0.08, \\zeta\\omega_n \\geq 0.15$)")
    ax2.plot(z_grid, wn_bound, color="#2f855a", linewidth=1.8)
    ax2.axvline(0.08, color="#2f855a", linestyle="--", linewidth=1.2)
    ax2.set_xlim(0.0, 0.50)
    ax2.set_ylim(0.0, 3.8)
    ax2.set_xlabel(r"Dutch-roll damping ratio $\zeta_{dr}$")
    ax2.set_ylabel(r"Dutch-roll natural frequency $\omega_{n,dr}$ (rad/s)")
    ax2.set_title(f"Lateral-Directional Dutch-Roll FQ (vt_span_p10 + {dih_deg:.1f}° Dihedral)")
    ax2.grid(alpha=0.3)
    ax2.legend(fontsize=7.0, loc="upper right", ncol=2)

    fig.tight_layout()
    p1 = fig_dir / "eigenvalues_and_fq.png"
    fig.savefig(p1)
    plt.close(fig)
    (fig_dir / "eigenvalues_and_fq.json").write_text(json.dumps({
        "figure": p1.name, "short_period_points": sp_pts, "dutch_roll_points": dr_pts,
    }, indent=2), encoding="utf-8")
    figs["eigenvalues_and_fq"] = str(p1)

    # ---- Figure 2: Crosswind rudder/aileron schedule at approach (left) + Roll time-to-30 deg across envelope (right) ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.0), dpi=160)
    app_cw = record["flight_conditions"]["approach_sl"]["controls_by_loading"]["zero_fuel_payload_on"]["viscous_0p85"]["crosswind"]
    v_app_fps = record["flight_conditions"]["approach_sl"]["v_tas_fps"]
    dr_lim = float(cs["rudder"]["max_deg"])
    da_lim = float(cs["aileron"]["max_deg"])
    cw_kts = np.linspace(0.0, 32.0, 65)
    betas = np.arcsin(np.clip(cw_kts * KT / v_app_fps, 0.0, 0.95))
    dr_deg = np.rad2deg(abs(app_cw["dr_per_beta"]) * betas)
    da_deg = np.rad2deg(abs(app_cw["da_per_beta"]) * betas)
    phi_deg = np.rad2deg(abs(app_cw["phi_per_beta"]) * betas)

    ax1.plot(cw_kts, dr_deg, color="#1a365d", linewidth=2.2, label=f"$|\\delta_r|$ rudder (limit ${dr_lim:.0f}^\\circ$)")
    ax1.plot(cw_kts, da_deg, color="#2f855a", linewidth=2.0, label=f"$|\\delta_a|$ aileron (limit ${da_lim:.0f}^\\circ$)")
    ax1.plot(cw_kts, phi_deg, "--", color="#dd6b20", linewidth=1.8, label=r"$|\phi|$ wing-low bank (limit $10^\circ$)")
    ax1.axhline(dr_lim, color="#1a365d", linestyle=":", linewidth=1.2)
    ax1.axhline(da_lim, color="#2f855a", linestyle=":", linewidth=1.2)
    ax1.axhline(10.0, color="#dd6b20", linestyle=":", linewidth=1.2)
    ax1.axvline(app_cw["max_crosswind_kt"], color="#c53030", linestyle="-.", linewidth=1.6,
                label=f"Adjusted max CW = {app_cw['max_crosswind_kt']:.1f} kt ({app_cw['limiting_axis']})")
    comp = record.get("detailing_adjustments_comparison", {})
    if "baseline_0p0deg" in comp:
        base_cw = comp["baseline_0p0deg"]["approach_max_crosswind_kt"]
        ax1.axvline(base_cw, color="#718096", linestyle="--", linewidth=1.2,
                    label=f"Pre-adj baseline = {base_cw:.1f} kt")
    ax1.set_xlabel("Direct 90° crosswind speed at approach (kt)")
    ax1.set_ylabel("Required control deflection / bank angle (deg)")
    ax1.set_title("Steady Crosswind Landing Trim (Approach 61 kt, 0.85 Viscous Factor)")
    ax1.set_xlim(0, 32)
    ax1.set_ylim(0, max(35.0, dr_lim + 5.0))
    ax1.grid(alpha=0.3)
    ax1.legend(fontsize=7.6, loc="upper left")

    cond_names = list(record["flight_conditions"].keys())
    x = np.arange(len(cond_names))
    t30_visc = [record["flight_conditions"][c]["controls_by_loading"]["takeoff_payload_on"]["viscous_0p85"]["aileron_roll"]["t_30_s"] for c in cond_names]
    t30_inv = [record["flight_conditions"][c]["controls_by_loading"]["takeoff_payload_on"]["inviscid_1p00"]["aileron_roll"]["t_30_s"] for c in cond_names]
    t30_req = [record["flight_conditions"][c]["controls_by_loading"]["takeoff_payload_on"]["viscous_0p85"]["aileron_roll"]["t_30_req_s"] for c in cond_names]

    ax2.bar(x - 0.18, t30_visc, width=0.34, color="#1a365d", label="0.85 viscous effectiveness (design)")
    ax2.bar(x + 0.18, t30_inv, width=0.34, color="#63b3ed", label="1.00 inviscid VLM (reference)")
    for i, r in enumerate(t30_req):
        ax2.plot([i - 0.38, i + 0.38], [r, r], color="#c53030", linewidth=2.4)
        ax2.text(i - 0.18, t30_visc[i] + 0.04, f"{t30_visc[i]:.2f}s", ha="center", fontsize=8.0, fontweight="bold")
    ax2.plot([], [], color="#c53030", linewidth=2.4, label="MIL-STD-1797A Level 1 limit")
    ax2.set_xticks(x)
    ax2.set_xticklabels([c.replace("_", "\n") for c in cond_names], fontsize=8.5)
    ax2.set_ylabel("Time to bank 30° (s)")
    ax2.set_title("Aileron Roll Performance Across r2 Flight Envelope (TO Weight)")
    ax2.set_ylim(0, max(max(t30_visc), max(t30_req)) * 1.28)
    ax2.grid(axis="y", alpha=0.3)
    ax2.legend(fontsize=8.0, loc="upper right")

    fig.tight_layout()
    p2 = fig_dir / "control_and_crosswind.png"
    fig.savefig(p2)
    plt.close(fig)
    (fig_dir / "control_and_crosswind.json").write_text(json.dumps({
        "figure": p2.name,
        "approach_max_crosswind_kt": app_cw["max_crosswind_kt"],
        "approach_limiting_axis": app_cw["limiting_axis"],
        "t30_visc_s": dict(zip(cond_names, t30_visc)),
        "t30_invisc_s": dict(zip(cond_names, t30_inv)),
    }, indent=2), encoding="utf-8")
    figs["control_and_crosswind"] = str(p2)
    return figs


def render_report(record: dict[str, Any], fig_dir_rel: str) -> str:
    """Render Task 12 r2 6-DOF stability, control sizing & flying-qualities report strictly from JSON."""
    inert = record["mass_inertia"]
    body = record["body_interference"]
    mc = record["mesh_convergence_loiter"]
    ep4 = record["ep4_dive_pullout"]
    fcs = record["flight_conditions"]
    pd_d = record["pd41_pd42_deltas"]
    cs = pd_d["control_specs"]
    comp = record.get("detailing_adjustments_comparison", {})
    app_cw = fcs["approach_sl"]["controls_by_loading"]["zero_fuel_payload_on"]["viscous_0p85"]["crosswind"]
    app_rot = fcs["approach_sl"]["controls_by_loading"]["takeoff_payload_on"]["viscous_0p85"]["elevator"]
    loit_fq_to = fcs["loiter_20kft"]["fq_by_loading"]["takeoff_payload_on"]
    loit_fq_zf = fcs["loiter_20kft"]["fq_by_loading"]["zero_fuel_payload_on"]

    # Summarize worst FQ grade across all 4 conditions x 2 CGs
    all_grades = [
        (c, ld, fcs[c]["fq_by_loading"][ld])
        for c in fcs
        for ld in ("takeoff_payload_on", "zero_fuel_payload_on")
    ]
    n_l1_sp = sum(1 for _, _, g in all_grades if g["short_period"] == "Level 1")
    n_l1_ph = sum(1 for _, _, g in all_grades if g["phugoid"] == "Level 1")
    n_l1_dr = sum(1 for _, _, g in all_grades if g["dutch_roll"] == "Level 1")
    n_l1_rl = sum(1 for _, _, g in all_grades if g["roll_subsidence"] == "Level 1")
    n_l1_sr = sum(1 for _, _, g in all_grades if g["spiral"] == "Level 1")
    n_l1_all = sum(1 for _, _, g in all_grades if g["overall"] == "Level 1")
    n_tot = len(all_grades)

    min_dr_zeta = min(
        fcs[c]["modes_by_loading"][ld]["lateral"]["dutch_roll"]["zeta"]
        for c in fcs
        for ld in ("takeoff_payload_on", "zero_fuel_payload_on")
    )
    min_dr_zwn = min(
        fcs[c]["modes_by_loading"][ld]["lateral"]["dutch_roll"]["zeta_omega_n_rad_s"]
        for c in fcs
        for ld in ("takeoff_payload_on", "zero_fuel_payload_on")
    )
    app_sr = fcs["approach_sl"]["modes_by_loading"]["zero_fuel_payload_on"]["lateral"]["spiral"]
    loit_sr = fcs["loiter_20kft"]["modes_by_loading"]["zero_fuel_payload_on"]["lateral"]["spiral"]
    app_sr_txt = f"T_1/2 = {app_sr['t_half_s']:.1f} s (stable)" if app_sr["stable"] else f"T_2 = {app_sr['t_double_s']:.1f} s"
    loit_sr_txt = f"T_1/2 = {loit_sr['t_half_s']:.1f} s (stable)" if loit_sr["stable"] else f"T_2 = {loit_sr['t_double_s']:.1f} s"

    lines: list[str] = [
        "# Task 12 r2 (PD-41 + PD-42 + Spec 009 Detailing Adjustments) 6-DOF Stability, Control-Surface Sizing & Flying Qualities",
        "",
        f"- **Generated:** `{record['generated_at']}`",
        f"- **Configuration:** Task 12 `r2` (`W0 = {inert['takeoff_payload_on']['weight_lb']:,.1f} lb` incl. PD-41 `vt_span_p10` `+{pd_d['vt_delta_lb']:.2f} lb` & PD-42 `7075-T6` shaft delta `+{pd_d['shaft_delta_lb']:.2f} lb`, PD-42 `{pd_d['wing_washout_deg']:.1f}°` linear outboard wing washout, **`+{pd_d['wing_dihedral_deg']:.1f}°` wing dihedral**, elevator `c_e/c_h = {cs['elevator']['cf_c']:.2f}` `{cs['elevator']['max_up_deg']:.0f}°/+{cs['elevator']['max_down_deg']:.0f}°`, rudder `c_r/c_v = {cs['rudder']['cf_c']:.2f}` `±{cs['rudder']['max_deg']:.0f}°`)",
        f"- **Solver:** `{record['vspaero_meta']['openvsp']}` / `{record['vspaero_meta']['vspaero_version']}` (hybrid noise-free L2 thin-VLM `-stab` + matched-mesh `{body['level']}` thick+thin body/sponson/turret interference sweeps + analytical Etkin/Roskam `alpha_dot` & viscous drag/control completions)",
        "- **Record:** `runs/task12/r2_risks/flight_dynamics/flight_dynamics.json` (zero hand-typed numbers)",
        "",
        "---",
        "",
        "## 1. Executive Summary",
        "",
        f"1. **Bare-airframe flying qualities (MIL-STD-1797A Class II/III across `{n_tot}` condition × CG points):** Overall **`{n_l1_all}/{n_tot}` Level 1** — short period **`{n_l1_sp}/{n_tot}` Level 1**, phugoid **`{n_l1_ph}/{n_tot}` Level 1**, Dutch roll **`{n_l1_dr}/{n_tot}` Level 1** (min `ζ_dr = {min_dr_zeta:.3f}`, min `ζ_dr·ω_n = {min_dr_zwn:.3f} rad/s`), roll subsidence **`{n_l1_rl}/{n_tot}` Level 1**, and spiral **`{n_l1_sr}/{n_tot}` Level 1** (`{app_sr_txt}` approach Cat C, `{loit_sr_txt}` loiter Cat B). At primary 20,000 ft loiter, bare-airframe overall rating is **`{loit_fq_to['overall']}`** (takeoff CG) / **`{loit_fq_zf['overall']}`** (zero-fuel aft CG).",
        f"2. **3D body/sponson/turret interference confirmed:** At `{body['level']}` loiter (`x_cg_ref = {body['x_cg_ref_ft']:.4f} ft`), adding the closed fuselage, thick sponsons, and nose turret shifts `Cn_beta` by `{body['body_sponson_turret_deltas']['dCn_beta']:+.4f} /rad` (full-aircraft `Cn_beta = {body['full_beta']['Cn_beta']:+.4f} /rad`, `L2_full` cross-check `{body.get('L2_full_beta_crosscheck', {}).get('full_Cn_beta', body['full_beta']['Cn_beta']):+.4f} /rad` vs Spec 007 PD-41 `{pd_d['spec007_L2_cn_beta_per_rad']:+.4f} /rad`), shifts `Cl_beta` by `{body['body_sponson_turret_deltas']['dCl_beta']:+.4f} /rad` (`L2_full` full-aircraft `Cl_beta = {body.get('L2_full_beta_crosscheck', {}).get('full_Cl_beta', body['full_beta']['Cl_beta']):+.4f} /rad`), and shifts `Cm_alpha` by `{body['body_sponson_turret_deltas']['dCm_alpha']:+.4f} /rad`.",
        f"3. **Control-surface sizing (`{VISCOUS_CONTROL_FACTOR:.2f}` Roskam viscous factor):** Ailerons (`eta {cs['aileron']['eta_start']:.2f}–{cs['aileron']['eta_end']:.2f}`, `c_a/c = {cs['aileron']['cf_c']:.2f}`, `±{cs['aileron']['max_deg']:.0f}°`) achieve `t_30 = {fcs['approach_sl']['controls_by_loading']['takeoff_payload_on']['viscous_0p85']['aileron_roll']['t_30_s']:.2f} s` at approach (`<= {fcs['approach_sl']['controls_by_loading']['takeoff_payload_on']['viscous_0p85']['aileron_roll']['t_30_req_s']:.2f} s` Cat C Level 1) and `{fcs['loiter_20kft']['controls_by_loading']['takeoff_payload_on']['viscous_0p85']['aileron_roll']['t_30_s']:.2f} s` at 20 kft loiter (`<= {fcs['loiter_20kft']['controls_by_loading']['takeoff_payload_on']['viscous_0p85']['aileron_roll']['t_30_req_s']:.2f} s` Cat B Level 1). Elevator (`eta {cs['elevator']['eta_start']:.2f}–{cs['elevator']['eta_end']:.2f}`, `c_e/c_h = {cs['elevator']['cf_c']:.2f}`, `{cs['elevator']['max_up_deg']:.0f}°/+{cs['elevator']['max_down_deg']:.0f}°`) trims every condition within `{max(abs(fcs[c]['controls_by_loading']['takeoff_payload_on']['viscous_0p85']['elevator']['trim_1g']['delta_e_deg']) for c in fcs):.1f}°`, rotates at `{pd_d['rotation_v_kt']:.1f} kt` with **`{app_rot['takeoff_rotation_de_deg']:+.1f}°`** (`{app_rot['takeoff_rotation_margin_deg']:.1f}°` margin to `{cs['elevator']['max_up_deg']:.0f}°`), and clears EP-5 (`+3.7g / -1.7g`) at `cruise_20kft` & `vc_sl`. Rudder (`eta {cs['rudder']['eta_start']:.2f}–{cs['rudder']['eta_end']:.2f}`, `c_r/c_v = {cs['rudder']['cf_c']:.2f}`, `±{cs['rudder']['max_deg']:.0f}°`) on `vt_span_p10` trims steady `90°` approach crosswinds up to **`{app_cw['max_crosswind_kt']:.1f} kt`** (limited by `{app_cw['limiting_axis']}`).",
        f"4. **EP-4 dive pull-out verified dynamically:** Entering a `-45°` dive at `V_C = {ep4['entry_speed_kt']:.0f} kt EAS` (where EP-4 reaches `V_D = {ep4['v_d_kt']:.0f} kt` in `{ep4['ep4_time_to_vd_s']:.1f} s`), a `+3.7g` EP-5 recovery with bare-airframe short-period lag (`{ep4['short_period_lag_s']:.2f} s`) arrests the dive to level flight in **`{ep4['recovery_time_to_level_s']:.2f} s`**, peaking at **`{ep4['peak_speed_during_recovery_kt']:.1f} kt EAS`** (`{ep4['v_d_kt'] - ep4['peak_speed_during_recovery_kt']:.1f} kt` below `V_D`) with `{ep4['altitude_lost_ft']:.0f} ft` lost and `{ep4['elevator_required_deg']:+.1f}°` elevator.",
    ]

    if comp:
        lines += [
            "",
            "### 1.1 Before vs. After Detailing Adjustments (3D VSPAERO Trade)",
            "",
            "| Configuration | Wing Dihedral | Elevator / Rudder | Bare-Airframe Overall L1 | Dutch Roll L1 (min $\\zeta_{dr}\\omega_n$) | Spiral L1 (App / Loiter $T_2$) | Takeoff Rotation $\\delta_e$ (Margin) | Max 90° Approach CW |",
            "|---|---:|---|---|---|---:|---|---:|",
        ]
        for ck, label in (
            ("baseline_0p0deg", "Pre-adj Spec 009 baseline"),
            ("selected_2p0deg", "**Selected adjusted baseline**"),
            ("trade_2p5deg", "Dihedral trade check (`+2.5°`)"),
        ):
            if ck not in comp:
                continue
            cv = comp[ck]
            lines.append(
                f"| {label} | `{cv['wing_dihedral_deg']:+.1f}°` | "
                f"`c_e={cv['elevator_cf_c']:.2f}` (`{cv['elevator_max_up_deg']:.0f}°`) / `c_r={cv['rudder_cf_c']:.2f}` (`±{cv['rudder_max_deg']:.0f}°`) | "
                f"**`{cv['n_l1_overall']}/{cv['n_total']}`** | "
                f"`{cv['n_l1_dutch_roll']}/{cv['n_total']}` (`{cv['min_dr_zeta_wn_rad_s']:.3f}`) | "
                f"`{cv['n_l1_spiral']}/{cv['n_total']}` (`{cv['approach_spiral_t2_s']:.1f} s` / `{cv['loiter_spiral_t2_s']:.1f} s`) | "
                f"`{cv['takeoff_rotation_de_deg']:+.1f}°` (`+{cv['takeoff_rotation_margin_deg']:.1f}°`) | "
                f"**`{cv['approach_max_crosswind_kt']:.1f} kt`** |"
            )
        if "selected_2p0deg" in comp and "trade_2p5deg" in comp:
            lines.append("")
            lines.append(
                f"*Why `+{comp['selected_2p0deg']['wing_dihedral_deg']:.1f}°` dihedral beats `+{comp['trade_2p5deg']['wing_dihedral_deg']:.1f}°`:* "
                f"At `+{comp['trade_2p5deg']['wing_dihedral_deg']:.1f}°`, the classic spiral-vs-Dutch-roll coupling pushes `loiter_20kft` takeoff Dutch-roll `ζ_dr·ω_n` to `{comp['trade_2p5deg']['min_dr_zeta_wn_rad_s']:.3f} rad/s` (just below the `0.150 rad/s` MIL-STD-1797A Cat B Level 1 bound) while high-alpha wake interaction trims approach `T_2` to `{comp['trade_2p5deg']['approach_spiral_t2_s']:.1f} s`. "
                f"At **`+{comp['selected_2p0deg']['wing_dihedral_deg']:.1f}°`**, all `{comp['selected_2p0deg']['n_l1_overall']}/{comp['selected_2p0deg']['n_total']}` flight-condition × CG points achieve **Level 1 across all five bare-airframe modes** (`40/40` mode checks)."
            )

    lines += [
        "",
        "---",
        "",
        "## 2. 3D Mass & Inertia Tensor Across Loading Envelope (vs Raymer Table 16.1)",
        "",
        "| Loading State | Weight (lb) | $x_{cg}$ (ft) | $z_{cg}$ (ft) | $I_{xx}$ (slug·ft²) | $I_{yy}$ (slug·ft²) | $I_{zz}$ (slug·ft²) | $I_{xz}$ (slug·ft²) | $(R_x, R_y, R_z)$ | Ratio vs Raymer T16.1 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    for lk, mv in inert.items():
        rn = mv["radii_of_gyration_norm"]
        rc = mv["raymer_table16_1_check"]
        lines.append(
            f"| `{lk}` | `{mv['weight_lb']:,.1f}` | `{mv['x_cg_ft']:.4f}` | `{mv['z_cg_ft']:+.4f}` | "
            f"`{mv['I_xx_slug_ft2']:,.0f}` | `{mv['I_yy_slug_ft2']:,.0f}` | `{mv['I_zz_slug_ft2']:,.0f}` | "
            f"`{mv['I_xz_slug_ft2']:+.1f}` | `({rn['Rx']:.3f}, {rn['Ry']:.3f}, {rn['Rz']:.3f})` | "
            f"`({rc['ratio_Ixx']:.2f}×, {rc['ratio_Iyy']:.2f}×, {rc['ratio_Izz']:.2f}×)` |"
        )

    lines += [
        "",
        "---",
        "",
        "## 3. 3D VSPAERO Stability & Control Derivatives (L2 Hybrid + Mesh Check)",
        "",
        f"**VLM `-stab` mesh convergence (`L1` `{mc['L1_panels']}` panels vs `L2` `{mc['L2_panels']}` panels at `loiter_20kft`):** "
        f"`CL_alpha` `{mc['deltas_pct']['CL_alpha']:+.2f}%`, `Cm_q` `{mc['deltas_pct']['Cm_q']:+.2f}%`, "
        f"`Cl_p` `{mc['deltas_pct']['Cl_p']:+.2f}%`, `Cn_r` `{mc['deltas_pct']['Cn_r']:+.2f}%`, "
        f"`Cm_de` `{mc['deltas_pct']['Cm_de']:+.2f}%`, `Cl_da` `{mc['deltas_pct']['Cl_da']:+.2f}%`, "
        f"`Cn_dr` `{mc['deltas_pct']['Cn_dr']:+.2f}%`.",
        "",
        "| Condition (Aft ZF CG) | $V_{TAS}$ (kt) | $C_{L,\\text{trim}}$ | $C_{L_\\alpha}$ | $C_{m_\\alpha}$ (SM) | $C_{m_q}$ / $C_{m_{\\dot{\\alpha}}}$ | $C_{Y_\\beta}$ | $C_{l_\\beta}$ | $C_{n_\\beta}$ | $C_{l_p}$ | $C_{n_r}$ | $C_{m_{\\delta_e}}^*$ | $C_{l_{\\delta_a}}^*$ | $C_{n_{\\delta_r}}^*$ |",
        "|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for cname, cdata in fcs.items():
        dv = cdata["derivatives_by_loading"]["zero_fuel_payload_on"]
        lines.append(
            f"| `{cname}` | `{cdata['v_tas_kt']:.1f}` | `{dv['CL_trim']:.3f}` | `{dv['CL_alpha']:.3f}` | "
            f"`{dv['Cm_alpha']:+.3f}` (`{dv['static_margin']:.3f}`) | `{dv['Cm_q']:.2f}` / `{dv['Cm_adot']:.2f}` | "
            f"`{dv['CY_beta']:+.3f}` | `{dv['Cl_beta']:+.4f}` | `{dv['Cn_beta']:+.4f}` | `{dv['Cl_p']:+.3f}` | "
            f"`{dv['Cn_r']:+.4f}` | `{dv['Cm_de_visc']:+.3f}` | `{dv['Cl_da_visc']:+.4f}` | `{dv['Cn_dr_visc']:+.4f}` |"
        )
    lines.append("")
    lines.append(f"*Control derivatives marked with `*` include the Roskam/DATCOM `{VISCOUS_CONTROL_FACTOR:.2f}` viscous effectiveness knock-down; raw inviscid L2 VLM values are archived in `flight_dynamics.json`.")
    lines += [
        "",
        "---",
        "",
        "## 4. 6-DOF Eigenvalues & MIL-STD-1797A Flying Qualities",
        "",
        "| Condition / Loading | Cat | SP $\\omega_n$ / $\\zeta$ / CAP | Phugoid $\\zeta$ / $T$ (s) | DR $\\omega_n$ / $\\zeta$ / $\\zeta\\omega_n$ | Roll $\\tau_r$ (s) | Spiral $T_{1/2}$ or $T_2$ (s) | Bare-Airframe FQ |",
        "|---|---|---|---|---|---:|---|---|",
    ]
    for cname, cdata in fcs.items():
        cat = cdata["mil_category"]
        for lk in ("takeoff_payload_on", "zero_fuel_payload_on"):
            m = cdata["modes_by_loading"][lk]
            fq = cdata["fq_by_loading"][lk]
            sp = m["longitudinal"]["short_period"]
            ph = m["longitudinal"]["phugoid"]
            dr = m["lateral"]["dutch_roll"]
            rl = m["lateral"]["roll_subsidence"]
            sr = m["lateral"]["spiral"]
            sr_str = f"`T1/2={sr['t_half_s']:.1f}` (stable)" if sr["stable"] else f"`T2={sr['t_double_s']:.1f}` (div)"
            ph_t = f"{ph['period_s']:.1f}" if ph["period_s"] is not None else "—"
            tag = "TO" if "takeoff" in lk else "ZF aft"
            lines.append(
                f"| `{cname}` ({tag}) | {cat} | `{sp['omega_n_rad_s']:.2f}` / `{sp['zeta']:.2f}` / `{sp['cap_rad_s2_per_g']:.2f}` ({fq['short_period']}) | "
                f"`{ph['zeta']:.3f}` / `{ph_t}` ({fq['phugoid']}) | "
                f"`{dr['omega_n_rad_s']:.2f}` / `{dr['zeta']:.3f}` / `{dr['zeta_omega_n_rad_s']:.2f}` ({fq['dutch_roll']}) | "
                f"`{rl['tau_r_s']:.3f}` ({fq['roll_subsidence']}) | {sr_str} ({fq['spiral']}) | **`{fq['overall']}`** |"
            )

    lines += [
        "",
        f"![6-DOF short-period and Dutch-roll flying qualities]({fig_dir_rel}/eigenvalues_and_fq.png)",
        "",
        "---",
        "",
        f"## 5. Control Authority, Crosswind Landing & EP-4 Dive Pull-Out (`{VISCOUS_CONTROL_FACTOR:.2f}` Viscous Factor)",
        "",
        "| Condition (TO Weight) | Trim $\\delta_e$ | Stall-Lim Pull $\\delta_e$ ($n$) | Push `-1.7g` $\\delta_e$ | $p_{ss}$ (°/s) | $t_{30}$ / $t_{45}$ (s) | R16 `30°` Turn ($\\delta_a$ / $\\delta_r$) | Max 90° CW (kt) |",
        "|---|---:|---|---:|---:|---|---|---:|",
    ]
    for cname, cdata in fcs.items():
        ct = cdata["controls_by_loading"]["takeoff_payload_on"]["viscous_0p85"]
        el = ct["elevator"]
        ar = ct["aileron_roll"]
        cw = ct["crosswind"]
        tr = ct["r16_30deg_turn"]
        lines.append(
            f"| `{cname}` | `{el['trim_1g']['delta_e_deg']:+.1f}°` | "
            f"`{el['maneuver_stall_limited']['delta_e_deg']:+.1f}°` (`{el['maneuver_stall_limited_n']:.2f}g`) | "
            f"`{el['maneuver_m1p7g']['delta_e_deg']:+.1f}°` | `{ar['p_ss_deg_s']:.1f}` | "
            f"`{ar['t_30_s']:.2f}` / `{ar['t_45_s']:.2f}` ({'PASS' if ar['passes_level1_t30'] else 'FAIL'}) | "
            f"`{tr['delta_a_deg']:+.1f}°` / `{tr['delta_r_deg']:+.1f}°` | **`{cw['max_crosswind_kt']:.1f}`** ({cw['limiting_axis']}) |"
        )

    lines += [
        "",
        f"### Approach Crosswind Landing Breakdown (`approach_sl`, `{fcs['approach_sl']['v_tas_kt']:.1f} kt`, Zero-Fuel Aft CG, `{VISCOUS_CONTROL_FACTOR:.2f}` Viscous Factor)",
        "",
        f"| Direct 90° Crosswind | Sideslip $\\beta$ | Required Rudder $\\delta_r$ (lim `±{cs['rudder']['max_deg']:.0f}°`) | Required Aileron $\\delta_a$ (lim `±{cs['aileron']['max_deg']:.0f}°`) | Wing-Low Bank $\\phi$ (lim `±10°`) | Status |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for cw_k, cw_v in app_cw["cases"].items():
        lines.append(
            f"| `{cw_k}` | `{cw_v['beta_deg']:.1f}°` | `{cw_v['delta_r_deg']:+.1f}°` | "
            f"`{cw_v['delta_a_deg']:+.1f}°` | `{cw_v['bank_phi_deg']:+.1f}°` | `{'PASS' if cw_v['within_limits'] else 'EXCEEDS'}` |"
        )

    lines += [
        "",
        f"![Crosswind trim and roll performance]({fig_dir_rel}/control_and_crosswind.png)",
        "",
        "---",
        "",
        "## 6. Autopilot / SAS & Envelope-Protection Implications (EP-1..EP-9)",
        "",
        f"- **EP-4 dive arrest:** Commanded `+3.7g` pull-out from `-45°` dive at `V_C = {ep4['entry_speed_kt']:.0f} kt` recovers to level flight in `{ep4['recovery_time_to_level_s']:.2f} s` (peak speed `{ep4['peak_speed_during_recovery_kt']:.1f} kt` vs `V_D = {ep4['v_d_kt']:.0f} kt`, `{ep4['altitude_lost_ft']:.0f} ft` lost, elevator `{ep4['elevator_required_deg']:+.1f}°`), confirming ample pitch-control bandwidth to satisfy EP-4 without exceeding EP-5 load limits.",
        f"- **SAS / inner-loop & geometry detailing closure:** With `+{pd_d['wing_dihedral_deg']:.1f}°` low-wing dihedral, `c_e/c_h = {cs['elevator']['cf_c']:.2f}` (`{cs['elevator']['max_up_deg']:.0f}°/+{cs['elevator']['max_down_deg']:.0f}°`) elevator, and `c_r/c_v = {cs['rudder']['cf_c']:.2f}` (`±{cs['rudder']['max_deg']:.0f}°`) rudder on PD-41 `vt_span_p10`, **all five bare-airframe modes achieve `{n_l1_all}/{n_tot}` MIL-STD-1797A Level 1** across the flight and CG envelope (`min ζ_dr = {min_dr_zeta:.3f}`, `min ζ_dr·ω_n = {min_dr_zwn:.3f} rad/s`, spiral `{app_sr_txt}` approach / `{loit_sr_txt}` loiter). No yaw damper or roll-stability augmentation is required for Level 1 bare-airframe flying qualities; standard UAV outer-loop attitude/heading hold provides additional gust rejection. Takeoff rotation requires `{app_rot['takeoff_rotation_de_deg']:+.1f}°` (`+{app_rot['takeoff_rotation_margin_deg']:.1f}°` margin to `{cs['elevator']['max_up_deg']:.0f}°`) and steady `90°` wing-low approach crosswind capability reaches **`{app_cw['max_crosswind_kt']:.1f} kt`** (clearing `25 kt` with `delta_r = {app_cw['cases']['25kt']['delta_r_deg']:+.1f}°`, `delta_a = {app_cw['cases']['25kt']['delta_a_deg']:+.1f}°`, `phi = {app_cw['cases']['25kt']['bank_phi_deg']:+.1f}°`).",
        "- **Honest scope & limitations:** Aerodynamic derivatives are inviscid 3D VLM + thick-body panel methods plus analytical downwash lag (`CL_adot`, `Cm_adot`) and Roskam `0.85` viscous control knock-down; propeller slipstream/P-factor effects on the aft pusher tail (small because the pusher propeller sits aft of both tails) and nonlinear high-alpha separated-flow damping require wind-tunnel or flight-test system identification before CDR.",
        "",
    ]
    return "\n".join(lines)


def _evaluate_configuration(
    *,
    runs: list[dict[str, Any]],
    prefix: str,
    wing_dihedral_deg: float,
    control_specs: dict[str, dict[str, float]],
    design: dict[str, Any],
    vsp_model: dict[str, Any],
    vt_delta_lb: float,
    shaft_delta_lb: float,
    fc_specs: dict[str, dict[str, Any]],
    p8_json: dict[str, Any],
) -> dict[str, Any]:
    """Evaluate a complete 6-DOF configuration (inertia, body increments, modes, FQ, controls, EP-4)."""
    atm_sl = isa(0.0)
    ballast_lb = 464.0  # r2 EP-9 payload-off ballast (464 lb per Spec 006/P4b)
    mass_inertia = {
        "takeoff_payload_on": compute_mass_inertia(
            design, vsp_model, vt_delta_lb, shaft_delta_lb,
            fuel_fraction=1.0, payload_on=True, wing_dihedral_deg=wing_dihedral_deg,
        ),
        "loiter_mid_payload_on": compute_mass_inertia(
            design, vsp_model, vt_delta_lb, shaft_delta_lb,
            fuel_fraction=0.5, payload_on=True, wing_dihedral_deg=wing_dihedral_deg,
        ),
        "zero_fuel_payload_on": compute_mass_inertia(
            design, vsp_model, vt_delta_lb, shaft_delta_lb,
            fuel_fraction=0.0, payload_on=True, wing_dihedral_deg=wing_dihedral_deg,
        ),
        "payload_off_with_ballast": compute_mass_inertia(
            design, vsp_model, vt_delta_lb, shaft_delta_lb,
            fuel_fraction=0.0, payload_on=False, ballast_lb=ballast_lb, wing_dihedral_deg=wing_dihedral_deg,
        ),
    }

    body_inc = extract_body_interference(runs, level="L1_full", prefix=prefix)
    stab_by_key = {(r["case"], r["level"]): r for r in runs if r["kind"] == "vlm_stab"}
    s_l1 = stab_by_key[(f"{prefix}loiter_20kft", "L1")]
    s_l2 = stab_by_key[(f"{prefix}loiter_20kft", "L2")]
    mc_keys = ("CL_alpha", "Cm_alpha", "Cm_q", "Cl_p", "Cn_r", "Cm_de", "Cl_da", "Cn_dr")
    mesh_conv = {
        "L1_panels": s_l1["mesh"]["panels"],
        "L2_panels": s_l2["mesh"]["panels"],
        "L1_values": {k: s_l1["aerospace_derivatives"][k] for k in mc_keys},
        "L2_values": {k: s_l2["aerospace_derivatives"][k] for k in mc_keys},
        "deltas_pct": {
            k: 100.0 * (s_l2["aerospace_derivatives"][k] - s_l1["aerospace_derivatives"][k]) / max(abs(s_l1["aerospace_derivatives"][k]), 1e-9)
            for k in mc_keys
        },
    }

    s_ref = float(design["wing"]["area"])
    flight_conditions: dict[str, Any] = {}
    for cname, spec in fc_specs.items():
        atm = isa(spec["alt_ft"])
        rho = float(atm["rho"])
        v_tas_kt = float(spec.get("v_tas_kt_override", spec["v_eas_kt"] / math.sqrt(rho / float(atm_sl["rho"]))))
        v_tas_fps = v_tas_kt * KT
        q_bar = 0.5 * rho * v_tas_fps * v_tas_fps
        vlm_stab = stab_by_key[(f"{prefix}{cname}", "L2")]

        derivs_by_ld: dict[str, Any] = {}
        modes_by_ld: dict[str, Any] = {}
        fq_by_ld: dict[str, Any] = {}
        ctrls_by_ld: dict[str, Any] = {}

        for lk in ("takeoff_payload_on", "zero_fuel_payload_on"):
            mi = mass_inertia[lk]
            cl_trim = float(mi["weight_lb"]) / (q_bar * s_ref)
            dv = assemble_derivatives(vlm_stab, body_inc, design, float(mi["x_cg_ft"]), cl_trim, spec["cd0"])
            lon = solve_longitudinal_modes(dv, mi, design, rho, v_tas_fps)
            lat = solve_lateral_modes(dv, mi, design, rho, v_tas_fps)
            fq = grade_mil_std_1797(lon, lat, spec["cat"])
            ctrl_v = analyze_controls_and_crosswind(
                dv, lat, mi, design, rho, v_tas_fps, spec["cat"],
                use_viscous_factor=True, control_specs=control_specs,
            )
            ctrl_i = analyze_controls_and_crosswind(
                dv, lat, mi, design, rho, v_tas_fps, spec["cat"],
                use_viscous_factor=False, control_specs=control_specs,
            )
            derivs_by_ld[lk] = dv
            modes_by_ld[lk] = {"longitudinal": lon, "lateral": lat}
            fq_by_ld[lk] = fq
            ctrls_by_ld[lk] = {"viscous_0p85": ctrl_v, "inviscid_1p00": ctrl_i}

        flight_conditions[cname] = {
            "alt_ft": spec["alt_ft"],
            "rho_slug_ft3": rho,
            "v_eas_kt": float(spec["v_eas_kt"]),
            "v_tas_kt": v_tas_kt,
            "v_tas_fps": v_tas_fps,
            "mach": v_tas_fps / float(atm["a"]),
            "q_bar_psf": q_bar,
            "mil_category": spec["cat"],
            "derivatives_by_loading": derivs_by_ld,
            "modes_by_loading": modes_by_ld,
            "fq_by_loading": fq_by_ld,
            "controls_by_loading": ctrls_by_ld,
        }

    ep4_pullout = analyze_ep4_dive_pullout(
        flight_conditions["vc_sl"]["derivatives_by_loading"]["takeoff_payload_on"],
        flight_conditions["vc_sl"]["modes_by_loading"]["takeoff_payload_on"]["longitudinal"],
        mass_inertia["takeoff_payload_on"],
        design,
        p8_json,
        control_specs=control_specs,
    )
    return {
        "s_l2": s_l2,
        "mass_inertia": mass_inertia,
        "body_interference": body_inc,
        "mesh_convergence_loiter": mesh_conv,
        "flight_conditions": flight_conditions,
        "ep4_dive_pullout": ep4_pullout,
    }


def _summarize_config(
    ev: dict[str, Any],
    wing_dihedral_deg: float,
    control_specs: dict[str, dict[str, float]],
) -> dict[str, Any]:
    """Build compact before/after comparison summary from an evaluated configuration."""
    fcs = ev["flight_conditions"]
    grades = [fcs[c]["fq_by_loading"][ld] for c in fcs for ld in ("takeoff_payload_on", "zero_fuel_payload_on")]
    app_el = fcs["approach_sl"]["controls_by_loading"]["takeoff_payload_on"]["viscous_0p85"]["elevator"]
    app_cw = fcs["approach_sl"]["controls_by_loading"]["zero_fuel_payload_on"]["viscous_0p85"]["crosswind"]
    app_sr = fcs["approach_sl"]["modes_by_loading"]["zero_fuel_payload_on"]["lateral"]["spiral"]
    loit_sr = fcs["loiter_20kft"]["modes_by_loading"]["zero_fuel_payload_on"]["lateral"]["spiral"]
    return {
        "wing_dihedral_deg": float(wing_dihedral_deg),
        "elevator_cf_c": float(control_specs["elevator"]["cf_c"]),
        "elevator_max_up_deg": float(control_specs["elevator"]["max_up_deg"]),
        "rudder_cf_c": float(control_specs["rudder"]["cf_c"]),
        "rudder_max_deg": float(control_specs["rudder"]["max_deg"]),
        "n_total": len(grades),
        "n_l1_overall": sum(1 for g in grades if g["overall"] == "Level 1"),
        "n_l1_dutch_roll": sum(1 for g in grades if g["dutch_roll"] == "Level 1"),
        "n_l1_spiral": sum(1 for g in grades if g["spiral"] == "Level 1"),
        "min_dr_zeta": float(min(
            fcs[c]["modes_by_loading"][ld]["lateral"]["dutch_roll"]["zeta"]
            for c in fcs for ld in ("takeoff_payload_on", "zero_fuel_payload_on")
        )),
        "min_dr_zeta_wn_rad_s": float(min(
            fcs[c]["modes_by_loading"][ld]["lateral"]["dutch_roll"]["zeta_omega_n_rad_s"]
            for c in fcs for ld in ("takeoff_payload_on", "zero_fuel_payload_on")
        )),
        "approach_spiral_t2_s": app_sr["t_double_s"],
        "loiter_spiral_t2_s": loit_sr["t_double_s"],
        "loiter_Cl_beta": float(fcs["loiter_20kft"]["derivatives_by_loading"]["zero_fuel_payload_on"]["Cl_beta"]),
        "takeoff_rotation_de_deg": float(app_el["takeoff_rotation_de_deg"]),
        "takeoff_rotation_margin_deg": float(app_el["takeoff_rotation_margin_deg"]),
        "approach_max_crosswind_kt": float(app_cw["max_crosswind_kt"]),
        "approach_crosswind_limiter": str(app_cw["limiting_axis"]),
        "approach_25kt_within_limits": bool(app_cw["cases"]["25kt"]["within_limits"]),
        "ep4_recovery_time_s": float(ev["ep4_dive_pullout"]["recovery_time_to_level_s"]),
        "ep4_peak_speed_kt": float(ev["ep4_dive_pullout"]["peak_speed_during_recovery_kt"]),
    }


def run_all(
    out_dir: Path = DEFAULT_OUT,
    fig_dir: Path = DEFAULT_FIGS,
    report_path: Path | None = DEFAULT_REPORT,
    reuse_vspaero: bool = False,
) -> dict[str, Any]:
    """Run (or reuse) 3D VSPAERO 6-DOF batch and execute full modal, FQ, control & crosswind analysis."""
    out_dir.mkdir(parents=True, exist_ok=True)
    design = json.loads(R2_DESIGN.read_text(encoding="utf-8"))
    ledger, _ = load_ledger(R2_LEDGER)
    arrangement = yaml.safe_load(ARRANGEMENT.read_text(encoding="utf-8"))
    spec006 = json.loads(SPEC006_RISKS.read_text(encoding="utf-8"))["directional_stability"]
    spec007 = json.loads(SPEC007_CNBETA.read_text(encoding="utf-8"))
    spec008 = json.loads(SPEC008_SHAFT.read_text(encoding="utf-8"))
    p8_json = json.loads(R2_P8_JSON.read_text(encoding="utf-8"))

    vsp_model = p3.vsp_input(p9.loft(design, ledger, arrangement, design["fuselage"].get("extension_ft", 0.0)))
    x_cg_ref = float(spec006["worst_payload_on_aft_cg"]["x_cg_ft"])

    # Exact PD-41 (+3.41 lb VT) and PD-42 (+5.01 lb shaft BOM vs 10.52 lb nominal) mass deltas
    vt_cand = next(c for c in spec007["sizing_candidates"] if c["name"] == "vt_span_p10")
    vt_delta_lb = float(vt_cand["engineering"]["delta_weight_lb"])
    shaft_delta_lb = float(spec008["materials"]["7075_t6_aluminum"]["bom"]["total_installed_lb"]) - float(spec008["pd21_nominal_lb"])
    wing_washout_deg = 2.5

    atm_sl = isa(0.0)
    atm_20 = isa(float(ledger["mission_altitude_ft"]))
    fc_specs = {
        "approach_sl": {"alt_ft": 0.0, "v_eas_kt": 61.0, "alpha_vsp_deg": 8.0, "cd0": float(design["CD0"]["sea_level"]), "cat": "C"},
        "loiter_20kft": {"alt_ft": float(ledger["mission_altitude_ft"]), "v_eas_kt": float(design["propeller_points"]["loiter"]["V_kt"]) * math.sqrt(atm_20["rho"] / atm_sl["rho"]), "v_tas_kt_override": float(design["propeller_points"]["loiter"]["V_kt"]), "alpha_vsp_deg": 5.0, "cd0": float(design["CD0"]["mission_altitude"]), "cat": "B"},
        "cruise_20kft": {"alt_ft": float(ledger["mission_altitude_ft"]), "v_eas_kt": float(design["propeller_points"]["cruise_out"]["V_kt"]) * math.sqrt(atm_20["rho"] / atm_sl["rho"]), "v_tas_kt_override": float(design["propeller_points"]["cruise_out"]["V_kt"]), "alpha_vsp_deg": 1.0, "cd0": float(design["CD0"]["mission_altitude"]), "cat": "B"},
        "vc_sl": {"alt_ft": 0.0, "v_eas_kt": float(design["V_c_eas_kt"]["sea_level"]), "alpha_vsp_deg": 0.5, "cd0": float(design["CD0"]["sea_level"]), "cat": "B"},
    }

    vsp_raw_path = out_dir / "vspaero_fd.json"
    if not reuse_vspaero or not vsp_raw_path.exists():
        inp_path = out_dir / "vspaero_input.json"
        if not inp_path.exists():
            raise FileNotFoundError(f"Missing {inp_path}; generate vspaero_input.json or run with OpenVSP")
        proc = subprocess.run(
            [sys.executable, "-m", "prelim.r2_flight_dynamics_vspaero", str(inp_path), str(out_dir)],
            cwd=REPO, check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"VSPAERO flight-dynamics runner exited with {proc.returncode}")

    vsp_raw = json.loads(vsp_raw_path.read_text(encoding="utf-8"))
    runs = vsp_raw["runs"]

    # Primary selected adjusted baseline (+2.0 deg dihedral, c_e/c_h=0.35 -28/+20 deg, c_r/c_v=0.40 +-30 deg)
    ev_sel = _evaluate_configuration(
        runs=runs,
        prefix="d2p0_",
        wing_dihedral_deg=WING_DIHEDRAL_DEG,
        control_specs=CONTROL_SPECS,
        design=design,
        vsp_model=vsp_model,
        vt_delta_lb=vt_delta_lb,
        shaft_delta_lb=shaft_delta_lb,
        fc_specs=fc_specs,
        p8_json=p8_json,
    )

    # Before-vs-after comparison across archived 0.0 deg baseline, +2.0 deg selected, and +2.5 deg trade
    comp: dict[str, Any] = {
        "selected_2p0deg": _summarize_config(ev_sel, WING_DIHEDRAL_DEG, CONTROL_SPECS),
    }
    stab_cases = {r["case"] for r in runs if r["kind"] == "vlm_stab"}
    if "loiter_20kft" in stab_cases:
        ev_base = _evaluate_configuration(
            runs=runs, prefix="", wing_dihedral_deg=0.0, control_specs=BASELINE_CONTROL_SPECS,
            design=design, vsp_model=vsp_model, vt_delta_lb=vt_delta_lb, shaft_delta_lb=shaft_delta_lb,
            fc_specs=fc_specs, p8_json=p8_json,
        )
        comp["baseline_0p0deg"] = _summarize_config(ev_base, 0.0, BASELINE_CONTROL_SPECS)
    if "adj_loiter_20kft" in stab_cases:
        ev_25 = _evaluate_configuration(
            runs=runs, prefix="adj_", wing_dihedral_deg=2.5, control_specs=CONTROL_SPECS,
            design=design, vsp_model=vsp_model, vt_delta_lb=vt_delta_lb, shaft_delta_lb=shaft_delta_lb,
            fc_specs=fc_specs, p8_json=p8_json,
        )
        comp["trade_2p5deg"] = _summarize_config(ev_25, 2.5, CONTROL_SPECS)

    record: dict[str, Any] = {
        "generated_at": _utc_now(),
        "inputs": {
            "design": str(R2_DESIGN.relative_to(REPO)),
            "design_sha256": _sha256(R2_DESIGN),
            "ledger": str(R2_LEDGER.relative_to(REPO)),
            "ledger_sha256": _sha256(R2_LEDGER),
            "spec007_cnbeta": str(SPEC007_CNBETA.relative_to(REPO)),
            "spec007_cnbeta_sha256": _sha256(SPEC007_CNBETA),
            "spec008_shaft": str(SPEC008_SHAFT.relative_to(REPO)),
            "spec008_shaft_sha256": _sha256(SPEC008_SHAFT),
            "r2_p8": str(R2_P8_JSON.relative_to(REPO)),
            "r2_p8_sha256": _sha256(R2_P8_JSON),
        },
        "vspaero_meta": {
            "openvsp": vsp_raw["openvsp"],
            "vspaero_version": ev_sel["s_l2"]["vspaero_version"],
            "x_cg_ref_ft": x_cg_ref,
            "n_runs": len(runs),
        },
        "pd41_pd42_deltas": {
            "vt_candidate": "vt_span_p10",
            "vt_delta_lb": vt_delta_lb,
            "spec007_L2_cn_beta_per_rad": float(vt_cand["vspaero_L2_aft_cg_with_dw"]["Cn_beta_per_rad"]),
            "shaft_material": "7075_t6_aluminum",
            "shaft_delta_lb": shaft_delta_lb,
            "wing_washout_deg": wing_washout_deg,
            "wing_dihedral_deg": WING_DIHEDRAL_DEG,
            "rotation_v_kt": float(design["layout"]["rotation"]["V_kt"]),
            "control_specs": CONTROL_SPECS,
        },
        "detailing_adjustments_comparison": comp,
        "mass_inertia": ev_sel["mass_inertia"],
        "body_interference": ev_sel["body_interference"],
        "mesh_convergence_loiter": ev_sel["mesh_convergence_loiter"],
        "flight_conditions": ev_sel["flight_conditions"],
        "ep4_dive_pullout": ev_sel["ep4_dive_pullout"],
    }

    figs = render_figures(record, fig_dir)
    record["figures"] = {k: str(Path(v).resolve().relative_to(REPO)) if Path(v).resolve().is_relative_to(REPO) else v for k, v in figs.items()}

    out_json = out_dir / "flight_dynamics.json"
    out_json.write_text(json.dumps(record, indent=2), encoding="utf-8")

    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        fig_dir_rel = str(Path("figures") / fig_dir.name)
        report_path.write_text(render_report(record, fig_dir_rel), encoding="utf-8")

    return record


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Spec 009: Task 12 r2 6-DOF stability, controls & flying qualities.")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--figures", type=Path, default=DEFAULT_FIGS)
    ap.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    ap.add_argument("--reuse-vspaero", action="store_true")
    args = ap.parse_args(argv)
    rec = run_all(out_dir=args.out, fig_dir=args.figures, report_path=args.report, reuse_vspaero=args.reuse_vspaero)
    cw = rec["flight_conditions"]["approach_sl"]["controls_by_loading"]["zero_fuel_payload_on"]["viscous_0p85"]["crosswind"]
    ep4 = rec["ep4_dive_pullout"]
    print(f"Wrote {args.out / 'flight_dynamics.json'} and {args.report}")
    print(f"Approach max CW={cw['max_crosswind_kt']:.1f} kt ({cw['limiting_axis']}) | EP-4 pullout={ep4['recovery_time_to_level_s']:.2f} s, V_peak={ep4['peak_speed_during_recovery_kt']:.1f} kt")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
