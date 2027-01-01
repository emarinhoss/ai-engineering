"""Spec 009: 3D OpenVSP 3.57.1 / VSPAERO v7.2.2 6-DOF stability & control derivative runner.

Runs two complementary, noise-free VSPAERO passes on the Task 12 r2 + PD-41 (vt_span_p10) + PD-42 (2.5 deg
linear outboard wing washout) configuration:
  1. Pure thin-VLM `VSPAERO -stab` (STABILITY_DEFAULT) with native SS_CONTROL groups (aileron, elevator,
     rudder) across 4 flight conditions (approach_sl, loiter_20kft, cruise_20kft, vc_sl) plus L1 vs L2 mesh
     convergence at loiter_20kft. Thin-only VLM has zero thick-panel GMRES jitter on 0.01 deg / 0.1 deg
     internal perturbations, yielding clean dynamic rate (p, q, r) and control-surface (da, de, dr) derivatives.
  2. Matched-mesh finite-difference sweeps (alpha = 0, 4, 8 deg; beta = -4, 0, +4 deg) on the full thick+thin
     aircraft (closed fuselage + thick sponsons dz = -0.25 ft + turret + thin wing/HT/VT) vs thin-VLM-only,
     isolating exact fuselage + sponson + turret static interference increments (dCLa, dCma, dCYb, dClb, dCnb).

Sign conventions standardized in `parse_stab_file()` (standard NASA/Roskam/Etkin body-stability axes):
  - Pitch: +alpha nose-up, +q nose-up, +delta_e TE-down -> +CL_de, -Cm_de (OpenVSP symmetric HT group gain +1/-1).
  - Roll:  +beta wind from right, +p right-wing-down, +delta_a right-TE-down / left-TE-up -> -Cl_da
           (OpenVSP antisymmetric wing group gain +1/+1 already gives CL_da ~ 0, CMl_da < 0; we also store
           `roll_right_cmd` = -delta_a so +u_roll gives +Cl_u > 0).
  - Yaw:   +r nose-right, +delta_r TE-left -> +CY_dr, -Cn_dr, +Cl_dr (OpenVSP rudder group positive deflection
           corresponds to TE-right, so multiplying by -1 maps directly to standard aerospace +delta_r = TE-left).

Usage:
    .venv/bin/python -m prelim.r2_flight_dynamics_vspaero INPUT.json OUT_DIR
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path
from typing import Any

import openvsp as vsp

from conceptual.vspaero_check import parse_polar, vspaero_version
from geometry3d import openvsp_check as oc
from prelim import r2_cnbeta_vspaero as rv

THICK_SET, THIN_SET = rv.THICK_SET, rv.THIN_SET
BULK = rv.BULK + (".stab", ".polar", ".tag", ".taglist", ".flt")
KEEP_COLUMNS = rv.KEEP_COLUMNS


def _add_control_subsurf(geom_id: str, name: str, eta0: float, eta1: float, cf: float) -> str:
    """Attach a trailing-edge SS_CONTROL subsurface specified by span fraction eta and chord fraction cf."""
    ss = vsp.AddSubSurf(geom_id, vsp.SS_CONTROL)
    vsp.SetSubSurfName(geom_id, ss, name)
    for pid in vsp.GetSubSurfParmIDs(ss):
        pn = vsp.GetParmName(pid)
        if pn == "EtaFlag":
            vsp.SetParmVal(pid, 1.0)
        elif pn == "EtaStart":
            vsp.SetParmVal(pid, float(eta0))
        elif pn == "EtaEnd":
            vsp.SetParmVal(pid, float(eta1))
        elif pn in ("Length_C_Start", "Length_C_End"):
            vsp.SetParmVal(pid, float(cf))
        elif pn == "Abs_Rel_Flag":
            vsp.SetParmVal(pid, 1.0)
        elif pn == "LE_Flag":
            vsp.SetParmVal(pid, 0.0)
    return ss


def build_fd_geometry(base_model: dict[str, Any], case: dict[str, Any], add_controls: bool = False) -> dict[str, str]:
    """Build OpenVSP geometry for PD-41 + PD-42 r2 flight-dynamics case, with optional washout & controls."""
    rv.build_case_geometry(base_model, case)
    geoms = {vsp.GetGeomName(g): g for g in vsp.FindGeoms()}

    # Apply PD-42 linear wing washout (0 deg at root -> -washout_deg at tip, pivoted about quarter-chord)
    washout_deg = float(case.get("wing_washout_deg", 0.0))
    if "wing" in geoms and washout_deg != 0.0:
        w = geoms["wing"]
        oc.set_parm(w, "Twist", "XSec_1", -abs(washout_deg))
        oc.set_parm(w, "Twist_Location", "XSec_1", 0.25)

    # Apply geometric wing dihedral (+dihedral_deg upward on both half-wings)
    dihedral_deg = float(case.get("wing_dihedral_deg", 0.0))
    if "wing" in geoms and dihedral_deg != 0.0:
        oc.set_parm(geoms["wing"], "Dihedral", "XSec_1", dihedral_deg)

    if add_controls:
        ctrl = case["controls"]
        if "wing" in geoms and "aileron" in ctrl:
            a = ctrl["aileron"]
            _add_control_subsurf(geoms["wing"], "aileron", a["eta_start"], a["eta_end"], a["cf_c"])
        if "horizontal_tail" in geoms and "elevator" in ctrl:
            e = ctrl["elevator"]
            _add_control_subsurf(geoms["horizontal_tail"], "elevator", e["eta_start"], e["eta_end"], e["cf_c"])
        if "vertical_tail" in geoms and "rudder" in ctrl:
            r = ctrl["rudder"]
            _add_control_subsurf(geoms["vertical_tail"], "rudder", r["eta_start"], r["eta_end"], r["cf_c"])
        vsp.Update()
        vsp.AutoGroupVSPAEROControlSurfaces()
        # Verified OpenVSP symmetric WING convention:
        #   (+1, +1) -> antisymmetric deflection (aileron)
        #   (+1, -1) -> symmetric deflection (elevator)
        #   (+1)     -> single vertical surface (rudder)
        for gid in vsp.GetControlSurfaceGroupIDVec():
            gname = vsp.GetVSPAEROControlGroupNameByID(gid)
            if "elevator" in gname:
                for pid in vsp.FindContainerParmIDs(gid):
                    if vsp.GetParmName(pid).endswith("_1_Gain"):
                        vsp.SetParmVal(pid, -1.0)
    vsp.Update()
    return geoms


def parse_stab_file(stab_text: str) -> dict[str, Any]:
    """Parse VSPAERO `.stab` output into structured base aero and stability/control derivative dicts.

    Returns raw VSPAERO columns (`raw_derivatives`) plus standardized aerospace stability/control
    derivatives (`aerospace_derivatives`, per rad) with explicit sign mapping verified against
    OpenVSP 3.57.1 / VSPAERO v7.2.2 smoke runs.
    """
    lines = stab_text.splitlines()
    # Map ConGrp_1/2/3 order from the perturbation table rows (after Mach row)
    group_names: list[str] = []
    in_cases = False
    for ln in lines:
        s = ln.strip()
        if s.startswith("Case ") and "Delta" in s:
            in_cases = True
            continue
        if in_cases:
            if s.startswith("#"):
                if group_names:
                    break
                continue
            parts = s.split()
            if len(parts) >= 4 and parts[0] not in (
                "Base_Aero", "Alpha", "Beta", "Roll__Rate", "Pitch_Rate", "Yaw___Rate", "Mach"
            ):
                group_names.append(parts[0])

    # Parse derivative matrix block
    cols: list[str] = []
    matrix: dict[str, dict[str, float]] = {}
    in_deriv = False
    for ln in lines:
        s = ln.strip()
        if s.startswith("Coef ") and "Total" in s and "Alpha" in s:
            cols = s.split()[1:]  # ['Total', 'Alpha', 'Beta', 'p', 'q', 'r', 'Mach', 'U', 'ConGrp_1', ...]
            in_deriv = True
            continue
        if in_deriv:
            if s.startswith("#"):
                if matrix:
                    break
                continue
            parts = s.split()
            if len(parts) == len(cols) + 1:
                coef = parts[0]
                matrix[coef] = {c: float(v) for c, v in zip(cols, parts[1:])}

    sm_match = re.search(r"^SM\s+([-+0-9.eE]+)", stab_text, re.MULTILINE)
    xnp_match = re.search(r"^X_np\s+([-+0-9.eE]+)", stab_text, re.MULTILINE)

    # Identify ConGrp_k indices for aileron, elevator, rudder
    grp_col: dict[str, str] = {}
    for idx, gname in enumerate(group_names, start=1):
        col = f"ConGrp_{idx}"
        if "aileron" in gname:
            grp_col["aileron"] = col
        elif "elevator" in gname:
            grp_col["elevator"] = col
        elif "rudder" in gname:
            grp_col["rudder"] = col

    def _g(coef: str, col: str) -> float:
        return float(matrix[coef][col])

    # Standard aerospace stability/control derivatives (per rad):
    # OpenVSP CMl, CMm, CMn already match aerospace roll/pitch/yaw moment signs for Alpha, Beta, p, q, r:
    #   CMl_beta < 0 (dihedral), CMl_p < 0 (roll damping), CMl_r > 0,
    #   CMm_alpha < 0 (static pitch stability), CMm_q < 0 (pitch damping),
    #   CMn_beta > 0 (weathercock), CMn_r < 0 (yaw damping), CMn_p < 0 (adverse yaw due to roll rate).
    # Control surfaces:
    #   elevator (ConGrp): +de TE-down -> CL_de > 0, Cm_de < 0 (direct match).
    #   aileron (ConGrp):  +da right-TE-down / left-TE-up -> Cl_da < 0 (standard NASA/Roskam convention;
    #                      positive right-roll command is -da).
    #   rudder (ConGrp):   OpenVSP positive deflection is TE-right (CY < 0, Cn > 0), so multiply by -1
    #                      to match standard aerospace +dr = TE-left (CY_dr > 0, Cn_dr < 0, Cl_dr > 0).
    aero: dict[str, float] = {
        "CL_0": _g("CL", "Total"),
        "CD_0": _g("CD", "Total"),
        "Cm_0": _g("CMm", "Total"),
        "CL_alpha": _g("CL", "Alpha"),
        "CD_alpha": _g("CD", "Alpha"),
        "Cm_alpha": _g("CMm", "Alpha"),
        "CL_q": _g("CL", "q"),
        "Cm_q": _g("CMm", "q"),
        "CL_M": _g("CL", "Mach"),
        "CD_M": _g("CD", "Mach"),
        "Cm_M": _g("CMm", "Mach"),
        "CY_beta": _g("CFy", "Beta"),
        "Cl_beta": _g("CMl", "Beta"),
        "Cn_beta": _g("CMn", "Beta"),
        "CY_p": _g("CFy", "p"),
        "Cl_p": _g("CMl", "p"),
        "Cn_p": _g("CMn", "p"),
        "CY_r": _g("CFy", "r"),
        "Cl_r": _g("CMl", "r"),
        "Cn_r": _g("CMn", "r"),
    }
    if "elevator" in grp_col:
        ec = grp_col["elevator"]
        aero["CL_de"] = _g("CL", ec)
        aero["CD_de"] = _g("CD", ec)
        aero["Cm_de"] = _g("CMm", ec)
    if "aileron" in grp_col:
        ac = grp_col["aileron"]
        aero["CY_da"] = _g("CFy", ac)
        aero["Cl_da"] = _g("CMl", ac)
        aero["Cn_da"] = _g("CMn", ac)
    if "rudder" in grp_col:
        rc_col = grp_col["rudder"]
        aero["CY_dr"] = -_g("CFy", rc_col)
        aero["Cl_dr"] = -_g("CMl", rc_col)
        aero["Cn_dr"] = -_g("CMn", rc_col)

    return {
        "control_groups": group_names,
        "group_columns": grp_col,
        "vspaero_sm": float(sm_match.group(1)) if sm_match else None,
        "vspaero_x_np": float(xnp_match.group(1)) if xnp_match else None,
        "aerospace_derivatives": aero,
        "raw_matrix": matrix,
    }


def run_vlm_stab_case(data: dict[str, Any], case: dict[str, Any], level_name: str, level: list[int], out: Path) -> dict[str, Any]:
    """Run pure thin-VLM VSPAERO -stab (STABILITY_DEFAULT) with aileron/elevator/rudder control groups."""
    geoms = build_fd_geometry(data["model"], case, add_controls=True)
    for g in geoms.values():
        vsp.SetSetFlag(g, THICK_SET, False)
        vsp.SetSetFlag(g, THIN_SET, True)
    rv.set_mesh(level)

    name = f"stab_{case['name']}__{level_name}"
    stem = out / name
    vsp.WriteVSPFile(str(stem) + ".vsp3", vsp.SET_ALL)
    vsp.SetComputationFileName(vsp.VSPAERO_VSPGEOM_TYPE, str(stem) + ".vspgeom")
    a = "VSPAEROComputeGeometry"
    vsp.SetAnalysisInputDefaults(a)
    vsp.SetIntAnalysisInput(a, "GeomSet", [vsp.SET_NONE])
    vsp.SetIntAnalysisInput(a, "ThinGeomSet", [THIN_SET])
    vsp.ExecAnalysis(a)

    s = "VSPAEROSweep"
    vsp.SetAnalysisInputDefaults(s)
    vsp.SetIntAnalysisInput(s, "GeomSet", [vsp.SET_NONE])
    vsp.SetIntAnalysisInput(s, "ThinGeomSet", [THIN_SET])
    vsp.SetIntAnalysisInput(s, "RefFlag", [0])
    ref = data["ref"]
    for key in ("Sref", "bref", "cref", "Xcg"):
        vsp.SetDoubleAnalysisInput(s, key, [float(case.get(key, ref[key]))])
    vsp.SetDoubleAnalysisInput(s, "Ycg", [0.0])
    vsp.SetDoubleAnalysisInput(s, "Zcg", [float(case.get("Zcg", ref.get("Zcg", 0.0)))])
    vsp.SetDoubleAnalysisInput(s, "MachStart", [float(case["mach"])])
    vsp.SetIntAnalysisInput(s, "MachNpts", [1])
    vsp.SetDoubleAnalysisInput(s, "AlphaStart", [float(case["alpha_deg"])])
    vsp.SetDoubleAnalysisInput(s, "AlphaEnd", [float(case["alpha_deg"])])
    vsp.SetIntAnalysisInput(s, "AlphaNpts", [1])
    vsp.SetDoubleAnalysisInput(s, "BetaStart", [0.0])
    vsp.SetDoubleAnalysisInput(s, "BetaEnd", [0.0])
    vsp.SetIntAnalysisInput(s, "BetaNpts", [1])
    vsp.SetIntAnalysisInput(s, "Symmetry", [0])
    vsp.SetIntAnalysisInput(s, "NCPU", [int(data.get("ncpu", 4))])
    vsp.SetIntAnalysisInput(s, "UnsteadyType", [vsp.STABILITY_DEFAULT])
    vsp.SetStringAnalysisInput(s, "RedirectFile", [str(stem) + ".log"])

    t0 = time.time()
    vsp.ExecAnalysis(s)
    runtime = time.time() - t0

    header = Path(str(stem) + ".vspgeom").read_text().split("\n", 3)[2].split()
    stab_text = Path(str(stem) + ".stab").read_text(errors="replace")
    log_text = Path(str(stem) + ".log").read_text(errors="replace")
    parsed = parse_stab_file(stab_text)

    for f in out.glob(name + ".*"):
        if f.suffix in BULK or f.suffix == ".vsp3" or f.suffix == ".log":
            f.unlink()
    for f in out.glob(name + ".group.*"):
        f.unlink()

    return {
        "kind": "vlm_stab",
        "case": case["name"],
        "level": level_name,
        "level_params": level,
        "mach": float(case["mach"]),
        "alpha_deg": float(case["alpha_deg"]),
        "x_cg_ft": float(case.get("Xcg", ref["Xcg"])),
        "z_cg_ft": float(case.get("Zcg", ref.get("Zcg", 0.0))),
        "wing_washout_deg": float(case.get("wing_washout_deg", 0.0)),
        "wing_dihedral_deg": float(case.get("wing_dihedral_deg", 0.0)),
        "vt_height_factor": float(case.get("vt_height_factor", 1.0)),
        "controls": case["controls"],
        "mesh": {"nodes": int(header[0]), "panels": int(header[1])},
        "runtime_s": runtime,
        "vspaero_version": vspaero_version(log_text),
        **parsed,
    }


def run_static_sweep_case(data: dict[str, Any], case: dict[str, Any], level_name: str, level: list[int], out: Path) -> dict[str, Any]:
    """Run clean finite-difference alpha/beta sweep (full thick+thin or thin-only) to extract body interference."""
    geoms = build_fd_geometry(data["model"], case, add_controls=False)
    thick_names = set(case.get("thick_parts", rv.DEFAULT_THICK))
    has_thick = any(n in thick_names for n in geoms)
    has_thin = any(n not in thick_names for n in geoms)
    for n, g in geoms.items():
        vsp.SetSetFlag(g, THICK_SET, n in thick_names)
        vsp.SetSetFlag(g, THIN_SET, n not in thick_names)
    rv.set_mesh(level)

    name = f"sweep_{case['name']}__{level_name}"
    stem = out / name
    vsp.WriteVSPFile(str(stem) + ".vsp3", vsp.SET_ALL)
    vsp.SetComputationFileName(vsp.VSPAERO_VSPGEOM_TYPE, str(stem) + ".vspgeom")
    a = "VSPAEROComputeGeometry"
    vsp.SetAnalysisInputDefaults(a)
    vsp.SetIntAnalysisInput(a, "GeomSet", [THICK_SET if has_thick else vsp.SET_NONE])
    vsp.SetIntAnalysisInput(a, "ThinGeomSet", [THIN_SET if has_thin else vsp.SET_NONE])
    vsp.ExecAnalysis(a)

    s = "VSPAEROSweep"
    vsp.SetAnalysisInputDefaults(s)
    vsp.SetIntAnalysisInput(s, "GeomSet", [THICK_SET if has_thick else vsp.SET_NONE])
    vsp.SetIntAnalysisInput(s, "ThinGeomSet", [THIN_SET if has_thin else vsp.SET_NONE])
    vsp.SetIntAnalysisInput(s, "RefFlag", [0])
    ref = data["ref"]
    for key in ("Sref", "bref", "cref", "Xcg"):
        vsp.SetDoubleAnalysisInput(s, key, [float(case.get(key, ref[key]))])
    vsp.SetDoubleAnalysisInput(s, "Ycg", [0.0])
    vsp.SetDoubleAnalysisInput(s, "Zcg", [float(case.get("Zcg", ref.get("Zcg", 0.0)))])
    vsp.SetDoubleAnalysisInput(s, "MachStart", [float(case["mach"])])
    vsp.SetIntAnalysisInput(s, "MachNpts", [1])
    al = case["alphas_deg"]
    be = case["betas_deg"]
    vsp.SetDoubleAnalysisInput(s, "AlphaStart", [float(al[0])])
    vsp.SetDoubleAnalysisInput(s, "AlphaEnd", [float(al[-1])])
    vsp.SetIntAnalysisInput(s, "AlphaNpts", [len(al)])
    vsp.SetDoubleAnalysisInput(s, "BetaStart", [float(be[0])])
    vsp.SetDoubleAnalysisInput(s, "BetaEnd", [float(be[-1])])
    vsp.SetIntAnalysisInput(s, "BetaNpts", [len(be)])
    vsp.SetIntAnalysisInput(s, "Symmetry", [0])
    vsp.SetIntAnalysisInput(s, "NCPU", [int(data.get("ncpu", 4))])
    vsp.SetStringAnalysisInput(s, "RedirectFile", [str(stem) + ".log"])

    t0 = time.time()
    vsp.ExecAnalysis(s)
    runtime = time.time() - t0

    header = Path(str(stem) + ".vspgeom").read_text().split("\n", 3)[2].split()
    rows = parse_polar(Path(str(stem) + ".polar").read_text())
    log_text = Path(str(stem) + ".log").read_text(errors="replace")

    for f in out.glob(name + ".*"):
        if f.suffix in BULK or f.suffix == ".vsp3" or f.suffix == ".log":
            f.unlink()
    for f in out.glob(name + ".group.*"):
        f.unlink()

    return {
        "kind": "static_sweep",
        "case": case["name"],
        "level": level_name,
        "level_params": level,
        "mach": float(case["mach"]),
        "include": sorted(geoms.keys()),
        "thick": sorted(n for n in geoms if n in thick_names),
        "thin": sorted(n for n in geoms if n not in thick_names),
        "wing_washout_deg": float(case.get("wing_washout_deg", 0.0)),
        "wing_dihedral_deg": float(case.get("wing_dihedral_deg", 0.0)),
        "vt_height_factor": float(case.get("vt_height_factor", 1.0)),
        "x_cg_ft": float(case.get("Xcg", ref["Xcg"])),
        "mesh": {"nodes": int(header[0]), "panels": int(header[1])},
        "runtime_s": runtime,
        "rows": [{k: r[k] for k in KEEP_COLUMNS if k in r} for r in rows],
        "vspaero_version": vspaero_version(log_text),
    }


def main(argv: list[str] | None = None) -> int:
    inp, out = (argv or sys.argv[1:])[:2]
    data = json.loads(Path(inp).read_text(encoding="utf-8"))
    out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)
    rec_path = out_dir / "vspaero_fd.json"
    existing: list[dict[str, Any]] = []
    if rec_path.exists():
        try:
            existing = json.loads(rec_path.read_text(encoding="utf-8")).get("runs", [])
        except (OSError, json.JSONDecodeError):
            existing = []
    done = {(r["kind"], r["case"], r["level"]) for r in existing}
    rec: dict[str, Any] = {
        "openvsp": vsp.GetVSPVersion(),
        "python": sys.version.split()[0],
        "ref": data["ref"],
        "runs": list(existing),
    }

    for case in data.get("vlm_stab_cases", []):
        for level_name in case.get("levels", ["L2"]):
            if ("vlm_stab", case["name"], level_name) in done:
                print(f"vlm_stab {case['name']} {level_name}: cached", flush=True)
                continue
            r = run_vlm_stab_case(data, case, level_name, data["levels"][level_name], out_dir)
            rec["runs"].append(r)
            done.add(("vlm_stab", case["name"], level_name))
            rec_path.write_text(json.dumps(rec, indent=2), encoding="utf-8")
            print(f"vlm_stab {r['case']} {r['level']}: {r['mesh']['panels']} panels, {r['runtime_s']:.1f} s", flush=True)

    for case in data.get("static_sweep_cases", []):
        for level_name in case.get("levels", ["L2"]):
            if ("static_sweep", case["name"], level_name) in done:
                print(f"static_sweep {case['name']} {level_name}: cached", flush=True)
                continue
            r = run_static_sweep_case(data, case, level_name, data["levels"][level_name], out_dir)
            rec["runs"].append(r)
            done.add(("static_sweep", case["name"], level_name))
            rec_path.write_text(json.dumps(rec, indent=2), encoding="utf-8")
            print(f"static_sweep {r['case']} {r['level']}: {r['mesh']['panels']} panels, {r['runtime_s']:.1f} s", flush=True)

    rec_path.write_text(json.dumps(rec, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
