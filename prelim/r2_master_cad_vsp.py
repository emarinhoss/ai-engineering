"""Spec 010: Unified Post-PD-43 OpenVSP 3.57.1 CAD Builder, Exporter (.vsp3/.stp/.stl), CompGeom & ParasiteDrag.

Builds the single unified Task 12 r2 airframe incorporating all post-Gate-C owner rulings:
  - PD-40: recorded loft wing leading edge x_le = 10.0675 ft, r2 closed baseline
  - PD-41: vt_span_p10 (+10% dorsal vertical-tail span to 7.7403 ft, S_v = 36.3108 ft^2, fixed straight TE)
  - PD-42: 2.5 deg linear outboard wing washout (0 deg root -> -2.5 deg tip about quarter-chord)
  - PD-43: +2.0 deg low-wing geometric dihedral, aileron (eta 0.65..0.95, cf/c = 0.25),
           resized elevator (eta 0.10..0.95, cf/c = 0.35), resized rudder (eta 0.10..0.95, cf/c = 0.40)

Usage:
    .venv/bin/python -m prelim.r2_master_cad_vsp INPUT.json OUT_DIR
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import openvsp as vsp

from geometry3d import openvsp_check as oc
from prelim import r2_cnbeta_vspaero as rv
from prelim import r2_flight_dynamics_vspaero as fd_vsp


def build_post_pd43_airframe(
    model: dict[str, Any],
    *,
    vt_height_factor: float = 1.10,
    wing_washout_deg: float = 2.5,
    wing_dihedral_deg: float = 2.0,
    controls: dict[str, dict[str, float]] | None = None,
    include_turret: bool = True,
    close_fuselage: bool = True,
    tess_mode: str = "cad",
) -> dict[str, str]:
    """Build the unified post-PD-43 airframe in OpenVSP 3.57.1."""
    include = ["fuselage", "wing", "horizontal_tail", "vertical_tail", "sponson_left", "sponson_right"]
    if include_turret:
        include.append("turret")
    case = {
        "include": include,
        "close_fuselage": close_fuselage,
        "sponson_dz_ft": 0.0,  # physical CAD loft position (zero artificial VLM shift)
        "vt_height_factor": vt_height_factor,
        "vt_chord_factor": 1.0,
        "wing_washout_deg": wing_washout_deg,
        "wing_dihedral_deg": wing_dihedral_deg,
        "controls": controls or {},
    }
    # Shift ellipsoid X_Rel_Location by -a because OpenVSP ELLIPSOID places its nose (not center) at X_Rel_Location
    adj_model = dict(model)
    adj_ells = []
    for e in model["ellipsoids"]:
        ee = dict(e)
        c = list(e["centre"])
        c[0] = float(c[0]) - float(e["a"])
        ee["centre"] = c
        adj_ells.append(ee)
    adj_model["ellipsoids"] = adj_ells

    geoms = fd_vsp.build_fd_geometry(adj_model, case, add_controls=bool(controls))

    if tess_mode == "fine":
        for name, g in geoms.items():
            oc.set_parm(g, "Tess_W", "Shape", 97)
            if name in ("wing", "horizontal_tail", "vertical_tail"):
                oc.set_parm(g, "SectTess_U", "XSec_1", 41)
            elif name in ("sponson_left", "sponson_right", "turret"):
                oc.set_parm(g, "Tess_U", "Shape", 65)
    elif tess_mode == "cad":
        # Smooth, crisp CAD mesh suitable for STEP + compact multi-solid STL (~9 MB)
        for name, g in geoms.items():
            if name in ("sponson_left", "sponson_right", "turret"):
                oc.set_parm(g, "Tess_U", "Shape", 29)
                oc.set_parm(g, "Tess_W", "Shape", 33)
            elif name == "fuselage":
                oc.set_parm(g, "Tess_W", "Shape", 49)
                surf = vsp.GetXSecSurf(g, 0)
                for i in range(1, vsp.GetNumXSec(surf)):
                    vsp.SetParmVal(vsp.GetXSecParm(vsp.GetXSec(surf, i), "SectTess_U"), 4)
            else:
                oc.set_parm(g, "Tess_W", "Shape", 49)
                oc.set_parm(g, "SectTess_U", "XSec_1", 21)
    elif tess_mode == "pdrag":
        for name, g in geoms.items():
            oc.set_parm(g, "Tess_W", "Shape", 65)
            if name in ("wing", "horizontal_tail", "vertical_tail"):
                oc.set_parm(g, "SectTess_U", "XSec_1", 25)
            elif name in ("sponson_left", "sponson_right", "turret"):
                oc.set_parm(g, "Tess_U", "Shape", 41)
    vsp.Update()
    return geoms


def run_parasite_drag(
    model: dict[str, Any],
    *,
    s_ref: float,
    conditions: list[dict[str, Any]],
    laminar_wing_pct: float,
    vt_height_factor: float,
    wing_washout_deg: float,
    wing_dihedral_deg: float,
    work_dir: Path,
) -> dict[str, Any]:
    """Run OpenVSP ParasiteDrag (Hoerner & Torenbeek form factors) on the clean 5-part airframe."""
    routes = {
        "hoerner_schlichting": (vsp.CF_TURB_SCHLICHTING_COMPRESSIBLE, vsp.FF_W_HOERNER, vsp.FF_B_HOERNER_STREAMBODY),
        "torenbeek_schlichting": (vsp.CF_TURB_IMPLICIT_KARMAN_SCHOENHERR, vsp.FF_W_TORENBEEK, vsp.FF_B_TORENBEEK),
    }
    out: dict[str, Any] = {}
    for tag, (turb_cf, ff_w, ff_b) in routes.items():
        build_post_pd43_airframe(
            model,
            vt_height_factor=vt_height_factor,
            wing_washout_deg=wing_washout_deg,
            wing_dihedral_deg=wing_dihedral_deg,
            controls=None,
            include_turret=False,
            close_fuselage=True,
            tess_mode="pdrag",
        )
        cond_res: dict[str, Any] = {}
        for cond in conditions:
            a = "ParasiteDrag"
            vsp.SetAnalysisInputDefaults(a)
            vsp.SetIntAnalysisInput(a, "LengthUnit", [vsp.LEN_FT])
            vsp.SetIntAnalysisInput(a, "FreestreamPropChoice", [vsp.ATMOS_TYPE_MANUAL_RE_L])
            vsp.SetDoubleAnalysisInput(a, "Re_L", [float(cond["Re_L"])])
            vsp.SetDoubleAnalysisInput(a, "Mach", [float(cond["Mach"])])
            vsp.SetIntAnalysisInput(a, "RefFlag", [0])
            vsp.SetDoubleAnalysisInput(a, "Sref", [float(s_ref)])
            vsp.SetIntAnalysisInput(a, "TurbCfEqnChoice", [turb_cf])
            vsp.SetIntAnalysisInput(a, "LamCfEqnChoice", [vsp.CF_LAM_BLASIUS])
            csv_path = work_dir / f"_tmp_pdrag_{tag}_{cond['name']}.csv"
            vsp.SetStringAnalysisInput(a, "FileName", [str(csv_path)])
            vsp.ExecAnalysis(a)
            for g in vsp.FindGeoms():
                gname = vsp.GetGeomName(g)
                is_wing = gname in ("wing", "horizontal_tail", "vertical_tail")
                ff_p = vsp.GetParm(g, "FFWingEqnType" if is_wing else "FFBodyEqnType", "ParasiteDragProps")
                if ff_p:
                    vsp.SetParmVal(ff_p, ff_w if is_wing else ff_b)
                lam_p = vsp.GetParm(g, "PercLam", "ParasiteDragProps")
                if lam_p:
                    vsp.SetParmVal(lam_p, laminar_wing_pct if is_wing else 0.0)
            vsp.Update()
            rid = vsp.ExecAnalysis(a)
            labels = list(vsp.GetStringResults(rid, "Comp_Label"))
            swet = list(vsp.GetDoubleResults(rid, "Comp_Swet"))
            cds = list(vsp.GetDoubleResults(rid, "Comp_CD"))
            cfs = list(vsp.GetDoubleResults(rid, "Comp_Cf"))
            ffs = list(vsp.GetDoubleResults(rid, "Comp_FFOut"))
            comps: dict[str, dict[str, float]] = {}
            for lbl, sw, cd, cf, ff in zip(labels, swet, cds, cfs, ffs):
                if lbl not in comps:
                    comps[lbl] = {"Swet_ft2": 0.0, "CD": 0.0, "Cf": float(cf), "FF": float(ff)}
                comps[lbl]["Swet_ft2"] += float(sw)
                comps[lbl]["CD"] += float(cd)
            if csv_path.exists():
                csv_path.unlink()
            cond_res[cond["name"]] = {
                "Re_L": float(vsp.GetDoubleResults(rid, "Re_L")[0]),
                "Mach": float(cond["Mach"]),
                "total_Swet_ft2": float(sum(v["Swet_ft2"] for v in comps.values())),
                "total_CD_clean_5part": float(sum(v["CD"] for v in comps.values())),
                "components": comps,
            }
        out[tag] = cond_res
    return out


def main(argv: list[str] | None = None) -> int:
    import gzip
    import os
    import tempfile

    inp_path, out_dir = [Path(a).resolve() for a in (argv or sys.argv[1:])[:2]]
    data = json.loads(inp_path.read_text(encoding="utf-8"))
    out_dir.mkdir(parents=True, exist_ok=True)

    model = data["model"]
    vt_k = float(data["vt_height_factor"])
    washout = float(data["wing_washout_deg"])
    dihedral = float(data["wing_dihedral_deg"])
    controls = data["controls"]

    orig_cwd = Path.cwd()
    with tempfile.TemporaryDirectory(prefix="vsp_master_cad_") as scratch:
        os.chdir(scratch)
        try:
            # 1. Build CAD model with controls & export .vsp3, .stp.gz (STEP AP203), and multi-solid .stl
            build_post_pd43_airframe(
                model,
                vt_height_factor=vt_k,
                wing_washout_deg=washout,
                wing_dihedral_deg=dihedral,
                controls=controls,
                include_turret=True,
                close_fuselage=True,
                tess_mode="cad",
            )
            veh = vsp.FindContainer("Vehicle", 0)
            vsp.SetParmVal(veh, "MultiSolid", "STLSettings", 1)
            vsp.SetParmVal(veh, "SplitSurfs", "STEPSettings", 0)
            vsp.SetParmVal(veh, "ToCubic", "STEPSettings", 1)
            vsp.SetParmVal(veh, "ToCubicTol", "STEPSettings", 1e-4)
            vsp.Update()

            vsp3_path = out_dir / "r2_post_pd43.vsp3"
            stp_raw_path = out_dir / "r2_post_pd43.stp"
            stp_gz_path = out_dir / "r2_post_pd43.stp.gz"
            stl_path = out_dir / "r2_post_pd43.stl"
            vsp.WriteVSPFile(str(vsp3_path), vsp.SET_ALL)
            vsp.ExportFile(str(stp_raw_path), vsp.SET_ALL, vsp.EXPORT_STEP)
            vsp.ExportFile(str(stl_path), vsp.SET_ALL, vsp.EXPORT_STL)
            stp_raw_bytes = stp_raw_path.stat().st_size
            with stp_raw_path.open("rb") as f_in, gzip.open(stp_gz_path, "wb", compresslevel=6) as f_out:
                f_out.writelines(f_in)
            stp_raw_path.unlink()

            # 2. Matched-mesh CompGeom & ParasiteDrag: Gate C r2 baseline (0 deg dih, 0 deg twist, 1.0x VT) vs Post-PD-43
            build_post_pd43_airframe(
                model, vt_height_factor=1.0, wing_washout_deg=0.0, wing_dihedral_deg=0.0,
                controls=None, include_turret=True, close_fuselage=True, tess_mode="fine",
            )
            cg_r2_fine = oc.comp_geom(str(out_dir / "_tmp_cg_r2"))

            build_post_pd43_airframe(
                model, vt_height_factor=vt_k, wing_washout_deg=washout, wing_dihedral_deg=dihedral,
                controls=None, include_turret=True, close_fuselage=True, tess_mode="default",
            )
            cg_def = oc.comp_geom(str(out_dir / "_tmp_cg_def"))
            build_post_pd43_airframe(
                model, vt_height_factor=vt_k, wing_washout_deg=washout, wing_dihedral_deg=dihedral,
                controls=None, include_turret=True, close_fuselage=True, tess_mode="fine",
            )
            cg_fine = oc.comp_geom(str(out_dir / "_tmp_cg_fine"))
            for tmp in out_dir.glob("_tmp_cg_*"):
                tmp.unlink()

            pdrag_r2 = run_parasite_drag(
                model, s_ref=float(data["Sref"]), conditions=data["conditions"],
                laminar_wing_pct=float(data["laminar_wing_pct"]),
                vt_height_factor=1.0, wing_washout_deg=0.0, wing_dihedral_deg=0.0, work_dir=out_dir,
            )
            pdrag_pd43 = run_parasite_drag(
                model, s_ref=float(data["Sref"]), conditions=data["conditions"],
                laminar_wing_pct=float(data["laminar_wing_pct"]),
                vt_height_factor=vt_k, wing_washout_deg=washout, wing_dihedral_deg=dihedral, work_dir=out_dir,
            )
        finally:
            os.chdir(orig_cwd)

    rec = {
        "openvsp": vsp.GetVSPVersion(),
        "python": sys.version.split()[0],
        "vt_height_factor": vt_k,
        "wing_washout_deg": washout,
        "wing_dihedral_deg": dihedral,
        "controls": controls,
        "exports": {
            "vsp3": {"file": vsp3_path.name, "bytes": vsp3_path.stat().st_size},
            "step": {"file": stp_gz_path.name, "bytes": stp_gz_path.stat().st_size, "uncompressed_bytes": stp_raw_bytes},
            "stl": {"file": stl_path.name, "bytes": stl_path.stat().st_size},
        },
        "compgeom_r2_baseline_fine": cg_r2_fine,
        "compgeom_default": cg_def,
        "compgeom_fine": cg_fine,
        "parasite_drag_r2_baseline": pdrag_r2,
        "parasite_drag": pdrag_pd43,
        "reference_vt_root_chord_ft": rv.base_vt_root_chord(model),
    }
    (out_dir / "cad_vsp_raw.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
    print(f"Exported {vsp3_path.name} ({vsp3_path.stat().st_size:,} B), {stp_gz_path.name} ({stp_gz_path.stat().st_size:,} B), {stl_path.name} ({stl_path.stat().st_size:,} B)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
