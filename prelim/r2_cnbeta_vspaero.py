"""VSPAERO sideslip sweeps of the r2 aircraft for the directional-stability (C_n_beta) study (decision PD-40).

Run by prelim/r2_cnbeta.py with the interpreter that has the OpenVSP API (OpenVSP 3.57.1, Python 3.12):

    <python with openvsp> -m prelim.r2_cnbeta_vspaero INPUT.json OUT_DIR

INPUT.json is written by prelim/r2_cnbeta.py: the r2 loft as prelim/p3_loft.vsp_input gives it, the mesh levels,
the Mach number, the reference values, the default angle-of-attack and sideslip sweeps, and the configurations.
Each configuration names the parts it keeps, which parts are thick (surface panels) vs thin (vortex lattice),
whether the fuselage closes smoothly through the spinner tip (`close_fuselage=True`, fixing the open aft
bulkhead in geometry3d/openvsp_check.fuselage that otherwise adds spurious base destabilization), an optional
vertical shift `sponson_dz_ft` so thick sponsons clear the thin VLM wing camber sheet (physically the sponsons
nest in the lower wing half rather than piercing the camber line), and optional vertical-tail scaling or a
ventral fin.

This file only runs VSPAERO and writes the raw polar rows (beta, alpha, coefficients) of every configuration and
mesh level to vspaero_cnbeta.json. The sign convention, line fits, CG shifts, and sizing are done by
prelim/r2_cnbeta.py, which needs no OpenVSP.
"""
import json
import sys
import time
from pathlib import Path

import openvsp as vsp

from conceptual.vspaero_check import parse_polar, vspaero_version
from geometry3d import openvsp_check as oc

THICK_SET, THIN_SET = 3, 4                     # OpenVSP user sets
BULK = (".adb", ".dat", ".slc", ".vspgeom", ".lod", ".fem", ".group", ".quad", ".cases", ".csf", ".cuts",
        ".vkey", ".vspaero", ".history")
KEEP_COLUMNS = ("Beta", "AoA", "Mach", "CLtot", "CDtot", "CStot", "CFytot", "CMxtot", "CMytot", "CMztot")
DEFAULT_THICK = ("fuselage", "sponson_left", "sponson_right", "turret", "spinner")


def base_vt_root_chord(base):
    return next(s["c_root"] for s in base["surfaces"] if s["name"] == "vertical_tail")


def build_fuselage(fus_data, close_length=None):
    """Build the OpenVSP fuselage from loft cross-sections.

    When `close_length` is given (> fus_data["length"]), an extra closing point section is preserved at
    `x = close_length` (the spinner tip), closing the aft fuselage smoothly instead of leaving the finite
    spinner-junction bulkhead open at x/L = 1.0.
    """
    secs = fus_data["sections"]
    length = float(close_length) if close_length is not None else float(fus_data["length"])
    extra_tail_point = close_length is not None
    f = vsp.AddGeom("FUSELAGE")
    vsp.SetGeomName(f, "fuselage")
    oc.set_parm(f, "Length", "Design", length)
    surf = vsp.GetXSecSurf(f, 0)
    n_needed = len(secs) + (2 if extra_tail_point else 1)
    while vsp.GetNumXSec(surf) < n_needed:
        vsp.InsertXSec(f, vsp.GetNumXSec(surf) - 2, vsp.XS_FILE_FUSE)
    for i, s in enumerate(secs, start=1):
        vsp.ChangeXSecShape(surf, i, vsp.XS_FILE_FUSE)
        xs = vsp.GetXSec(surf, i)
        ys = [p[0] for p in s["yz"]]
        zs = [p[1] for p in s["yz"]]
        width, height = max(ys) - min(ys), max(zs) - min(zs)
        zc = 0.5 * (max(zs) + min(zs))
        k = max(range(len(ys)), key=lambda j: ys[j])
        order = list(range(k, len(ys))) + list(range(k)) + [k]
        pts = [vsp.vec3d(ys[j], zs[j] - zc, 0.0) for j in order]
        vsp.SetXSecPnts(xs, pts)
        vsp.SetParmVal(vsp.GetXSecParm(xs, "Width"), width)
        vsp.SetParmVal(vsp.GetXSecParm(xs, "Height"), height)
        vsp.SetParmVal(vsp.GetXSecParm(xs, "XLocPercent"), s["x"] / length)
        vsp.SetParmVal(vsp.GetXSecParm(xs, "ZLocPercent"), zc / length)
    vsp.Update()
    return f


def add_ventral(v):
    """A ventral fin: a NACA 0012 trapezoid hanging below the tail cone (the vertical-tail builder rotated
    through -90 deg about x so its span points down along -z)."""
    s = {"name": "ventral_fin", "code": "0012", "x_le": v["x_le"], "z0": v["z0"], "half_span": v["span"],
         "c_root": v["c_root"], "c_tip": v["c_tip"], "le_slope": v["le_slope"], "vertical": True}
    oc.surface(s)
    g = vsp.FindGeomsWithName("ventral_fin")[0]
    oc.set_parm(g, "X_Rel_Rotation", "XForm", -90.0)
    vsp.Update()


def build_case_geometry(base, case):
    """Build OpenVSP geometry for one configuration case."""
    vsp.VSPRenew()
    keep = set(case["include"])
    if "fuselage" in keep:
        close_fus = case.get("close_fuselage", True)
        close_len = None
        if close_fus:
            spin = next((e for e in base["ellipsoids"] if e["name"] == "spinner"), None)
            close_len = float(base["fuselage"]["length"]) + (float(spin["a"]) if spin else 1.0)
        build_fuselage(base["fuselage"], close_length=close_len)

    for s in base["surfaces"]:
        if s["name"] not in keep:
            continue
        s = dict(s)
        if s["name"] == "vertical_tail":
            k_h = float(case.get("vt_height_factor", 1.0))
            k_c = float(case.get("vt_chord_factor", 1.0))
            base_c_root = base_vt_root_chord(base)
            # Keep straight trailing edge fixed at the propeller clearance line (x_te = x_le + c_root).
            x_te = s["x_le"] + base_c_root
            s["half_span"] *= k_h
            s["c_root"] *= k_c
            s["c_tip"] *= k_c
            s["x_le"] = x_te - s["c_root"]
            # Straight TE means tip TE is also at x_te -> tip LE = x_te - c_tip, so le_slope = (c_root - c_tip)/half_span
            s["le_slope"] = (s["c_root"] - s["c_tip"]) / s["half_span"]
        oc.surface(s)

    sp_dz = float(case.get("sponson_dz_ft", 0.0))
    for e in base["ellipsoids"]:
        if e["name"] not in keep:
            continue
        ee = dict(e)
        if e["name"].startswith("sponson") and sp_dz != 0.0:
            ee["centre"] = [e["centre"][0], e["centre"][1], e["centre"][2] + sp_dz]
        oc.ellipsoid(ee)

    if case.get("ventral"):
        add_ventral(case["ventral"])


def set_mesh(level):
    """level: [strips per lifting-surface section, points round a lifting-surface section, strips per fuselage
    section, points round the fuselage, ellipsoid points along, ellipsoid points round]."""
    n_u, n_w, n_fus_u, n_fus_w, n_ell_u, n_ell_w = level
    for g in vsp.FindGeoms():
        name = vsp.GetGeomName(g)
        if name in ("sponson_left", "sponson_right", "turret", "spinner"):
            oc.set_parm(g, "Tess_U", "Shape", n_ell_u)
            oc.set_parm(g, "Tess_W", "Shape", n_ell_w)
            continue
        fus = name == "fuselage"
        oc.set_parm(g, "Tess_W", "Shape", n_fus_w if fus else n_w)
        surf = vsp.GetXSecSurf(g, 0)
        for i in range(1, vsp.GetNumXSec(surf)):
            vsp.SetParmVal(vsp.GetXSecParm(vsp.GetXSec(surf, i), "SectTess_U"), n_fus_u if fus else n_u)
    vsp.Update()


def run_case(data, case, level_name, level, out):
    build_case_geometry(data["model"], case)
    geoms = {vsp.GetGeomName(g): g for g in vsp.FindGeoms()}
    thick_set_names = set(case.get("thick_parts", DEFAULT_THICK))
    has_thick = any(n in thick_set_names for n in geoms)
    has_thin = any(n not in thick_set_names for n in geoms)
    for gname, g in geoms.items():
        vsp.SetSetFlag(g, THICK_SET, gname in thick_set_names)
        vsp.SetSetFlag(g, THIN_SET, gname not in thick_set_names)
    set_mesh(level)
    name = f"{case['name']}__{level_name}"
    stem = out / name
    vsp.WriteVSPFile(str(stem) + ".vsp3", vsp.SET_ALL)      # VSPAERO writes next to this file
    vsp.SetComputationFileName(vsp.VSPAERO_VSPGEOM_TYPE, str(stem) + ".vspgeom")
    a = "VSPAEROComputeGeometry"
    vsp.SetAnalysisInputDefaults(a)
    vsp.SetIntAnalysisInput(a, "GeomSet", [THICK_SET if has_thick else vsp.SET_NONE])
    vsp.SetIntAnalysisInput(a, "ThinGeomSet", [THIN_SET if has_thin else vsp.SET_NONE])
    for key, val in case.get("geometry_flags", {}).items():
        vsp.SetIntAnalysisInput(a, key, [int(val)])
    vsp.ExecAnalysis(a)
    s = "VSPAEROSweep"
    vsp.SetAnalysisInputDefaults(s)
    vsp.SetIntAnalysisInput(s, "GeomSet", [THICK_SET if has_thick else vsp.SET_NONE])
    vsp.SetIntAnalysisInput(s, "ThinGeomSet", [THIN_SET if has_thin else vsp.SET_NONE])
    vsp.SetIntAnalysisInput(s, "RefFlag", [0])
    ref = data["ref"]
    for key in ("Sref", "bref", "cref", "Xcg"):
        vsp.SetDoubleAnalysisInput(s, key, [ref[key]])
    vsp.SetDoubleAnalysisInput(s, "Ycg", [0.0])
    vsp.SetDoubleAnalysisInput(s, "Zcg", [ref.get("Zcg", 0.0)])
    vsp.SetDoubleAnalysisInput(s, "MachStart", [data["mach"]])
    vsp.SetIntAnalysisInput(s, "MachNpts", [1])
    al = case.get("alphas_deg", data["alphas_deg"])
    be = case.get("betas_deg", data["betas_deg"])
    vsp.SetDoubleAnalysisInput(s, "AlphaStart", [al[0]])
    vsp.SetDoubleAnalysisInput(s, "AlphaEnd", [al[-1]])
    vsp.SetIntAnalysisInput(s, "AlphaNpts", [len(al)])
    vsp.SetDoubleAnalysisInput(s, "BetaStart", [be[0]])
    vsp.SetDoubleAnalysisInput(s, "BetaEnd", [be[-1]])
    vsp.SetIntAnalysisInput(s, "BetaNpts", [len(be)])
    vsp.SetIntAnalysisInput(s, "Symmetry", [0])
    vsp.SetIntAnalysisInput(s, "NCPU", [data.get("ncpu", 4)])
    vsp.SetStringAnalysisInput(s, "RedirectFile", [str(stem) + ".log"])
    t0 = time.time()
    vsp.ExecAnalysis(s)
    runtime = time.time() - t0
    header = Path(str(stem) + ".vspgeom").read_text().split("\n", 3)[2].split()
    rows = parse_polar(Path(str(stem) + ".polar").read_text())
    log_text = Path(str(stem) + ".log").read_text(errors="replace")
    for f in out.glob(name + ".*"):
        if f.suffix in BULK:
            f.unlink()
    for f in out.glob(name + ".group.*"):
        f.unlink()
    return {
        "case": case["name"],
        "level": level_name,
        "level_params": level,
        "include": sorted(geoms.keys()),
        "thick": sorted(n for n in geoms if n in thick_set_names),
        "thin": sorted(n for n in geoms if n not in thick_set_names),
        "close_fuselage": case.get("close_fuselage", True) if "fuselage" in geoms else None,
        "sponson_dz_ft": float(case.get("sponson_dz_ft", 0.0)),
        "vt_height_factor": float(case.get("vt_height_factor", 1.0)),
        "vt_chord_factor": float(case.get("vt_chord_factor", 1.0)),
        "ventral": case.get("ventral"),
        "mesh": {"nodes": int(header[0]), "panels": int(header[1])},
        "runtime_s": runtime,
        "rows": [{k: r[k] for k in KEEP_COLUMNS if k in r} for r in rows],
        "vspaero_version": vspaero_version(log_text),
    }


def main(argv=None):
    inp, out = (argv or sys.argv[1:])[:2]
    data = json.loads(Path(inp).read_text())
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rec_path = out / "vspaero_cnbeta.json"
    existing_runs = []
    if rec_path.exists():
        try:
            existing_runs = json.loads(rec_path.read_text()).get("runs", [])
        except (OSError, json.JSONDecodeError):
            existing_runs = []
    done = {(r["case"], r["level"]) for r in existing_runs}
    rec = {"openvsp": vsp.GetVSPVersion(), "python": sys.version.split()[0], "mach": data["mach"], "ref": data["ref"],
           "alphas_deg": data["alphas_deg"], "betas_deg": data["betas_deg"], "runs": list(existing_runs)}
    only = set(data.get("only", []))
    for case in data["cases"]:
        for level_name in case.get("levels", list(data["levels"])):
            if only and f"{case['name']}__{level_name}" not in only:
                continue
            if (case["name"], level_name) in done:
                print(f"{case['name']} {level_name}: cached", flush=True)
                continue
            r = run_case(data, case, level_name, data["levels"][level_name], out)
            rec["runs"].append(r)
            done.add((case["name"], level_name))
            rec_path.write_text(json.dumps(rec, indent=1))
            print(f"{r['case']} {r['level']}: {r['mesh']['panels']} panels, {r['runtime_s']:.0f} s", flush=True)
    rec_path.write_text(json.dumps(rec, indent=1))


if __name__ == "__main__":
    main()
