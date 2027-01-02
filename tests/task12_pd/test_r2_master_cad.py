"""Unit and recorded-artifact tests for Spec 010: Task 12 r2 Post-PD-43 Unified
3D CAD Loft, Master Baseline Reconciliation & High-Resolution Renderings."""
from __future__ import annotations

import gzip
import hashlib
import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from prelim import r2_master_cad as mc

REPO = mc.REPO
OUT_DIR = mc.DEFAULT_OUT
FIG_DIR = mc.DEFAULT_FIGS
REPORT_PATH = mc.DEFAULT_REPORT
RECORD_PATH = OUT_DIR / "master_baseline.json"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


@pytest.fixture(scope="module")
def master_record() -> dict:
    assert RECORD_PATH.exists(), RECORD_PATH
    return json.loads(RECORD_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def rulings_doc() -> dict:
    assert mc.RULINGS_YAML.exists(), mc.RULINGS_YAML
    return yaml.safe_load(mc.RULINGS_YAML.read_text(encoding="utf-8"))


# ==================================================================================================
# 1. CAD Export Integrity (.vsp3, .stp.gz, MultiSolid .stl)
# ==================================================================================================


def test_vsp3_and_step_exports_valid(master_record: dict):
    vsp3_path = OUT_DIR / master_record["cad_exports"]["vsp3"]["file"]
    stp_gz_path = OUT_DIR / master_record["cad_exports"]["step"]["file"]

    assert vsp3_path.exists(), vsp3_path
    assert vsp3_path.stat().st_size == master_record["cad_exports"]["vsp3"]["bytes"]
    assert vsp3_path.stat().st_size > 200_000
    head_vsp3 = vsp3_path.read_text(encoding="utf-8", errors="ignore")[:200]
    assert "<?xml" in head_vsp3 or "<Vsp_Geometry" in head_vsp3

    assert stp_gz_path.exists(), stp_gz_path
    assert stp_gz_path.stat().st_size == master_record["cad_exports"]["step"]["bytes"]
    assert stp_gz_path.stat().st_size > 1_000_000
    with gzip.open(stp_gz_path, "rb") as fh:
        raw_step = fh.read()
    assert len(raw_step) == master_record["cad_exports"]["step"]["uncompressed_bytes"]
    assert raw_step.startswith(b"ISO-10303-21;")
    assert b"END-ISO-10303-21;" in raw_step[-128:]


def test_multisolid_stl_parts_and_alignment(master_record: dict):
    stl_path = OUT_DIR / master_record["cad_exports"]["stl"]["file"]
    assert stl_path.exists(), stl_path
    assert stl_path.stat().st_size == master_record["cad_exports"]["stl"]["bytes"]

    parts = mc.group_stl_parts(stl_path)
    assert set(parts.keys()) == set(mc.PART_KEYS)
    total_tris = sum(len(t) for t in parts.values())
    assert total_tris == master_record["clearances_and_masking"]["stl_part_bboxes"]["overall"]["n_triangles"]
    assert total_tris > 20_000

    # Verify OpenVSP ELLIPSOID X-shift fix kept sponsons & turret aligned with r2 loft.stl
    bboxes = master_record["clearances_and_masking"]["stl_part_bboxes"]
    assert 3.8 <= bboxes["sponson_left"]["min_ft"][0] <= 4.0
    assert 15.4 <= bboxes["sponson_left"]["max_ft"][0] <= 15.6
    assert 2.3 <= bboxes["turret"]["min_ft"][0] <= 2.45
    assert 3.2 <= bboxes["turret"]["max_ft"][0] <= 3.35

    # Verify PD-41 (+10% dorsal VT height -> z_max > 8.3 ft) and PD-43 (+2.0 deg wing dihedral -> z_max > 0.8 ft)
    assert bboxes["vertical_tail"]["max_ft"][2] > 8.3
    assert bboxes["wing"]["max_ft"][2] > 0.80


# ==================================================================================================
# 2. Provenance, Geometry Alignment & Master Baseline Reconciliation
# ==================================================================================================


def test_provenance_hashes_and_geometry_match_rulings(master_record: dict, rulings_doc: dict):
    inp = master_record["inputs"]
    assert inp["design_sha256"] == _sha256(mc.R2_DESIGN)
    assert inp["rulings_sha256"] == _sha256(mc.RULINGS_YAML)
    assert inp["spec007_cnbeta_sha256"] == _sha256(mc.SPEC007_CNBETA)
    assert inp["spec008_shaft_sha256"] == _sha256(mc.SPEC008_SHAFT)
    assert inp["spec009_fd_sha256"] == _sha256(mc.SPEC009_FD)

    geo = master_record["post_pd43_geometry"]
    assert geo["vt_height_factor"] == pytest.approx(rulings_doc["adopted_vertical_tail"]["vt_height_factor"])
    assert geo["wing_dihedral_deg"] == pytest.approx(rulings_doc["adopted_flight_dynamics_controls"]["wing_dihedral_deg"])
    assert geo["wing_washout_deg"] == pytest.approx(2.5)
    assert geo["controls"]["elevator"]["cf_c"] == pytest.approx(0.35)
    assert geo["controls"]["rudder"]["cf_c"] == pytest.approx(0.40)
    assert geo["controls"]["aileron"]["cf_c"] == pytest.approx(0.25)


def test_mass_balance_and_endurance_reconciliation(master_record: dict):
    rec = master_record["reconciliation"]
    mb = rec["mass_buildup"]
    fm = rec["fixed_mtow_mode"]
    ff = rec["fixed_fuel_mode"]

    expected_delta = (
        mb["pd41_vt_span_p10_delta_lb"]
        + mb["pd42_shaft_7075t6_delta_lb"]
        + mb["pd43_dihedral_controls_delta_lb"]
    )
    assert mb["total_we_delta_lb"] == pytest.approx(expected_delta, rel=1e-12)
    assert mb["total_we_delta_lb"] == pytest.approx(8.4235, abs=0.02)
    assert mb["post_pd43_We_lb"] == pytest.approx(mb["r2_gatec_We_lb"] + mb["total_we_delta_lb"], rel=1e-12)

    # Fixed-MTOW accounting
    assert fm["W0_lb"] == pytest.approx(mb["r2_gatec_W0_lb"], rel=1e-12)
    assert fm["fuel_lb"] == pytest.approx(mb["r2_gatec_fuel_lb"] - mb["total_we_delta_lb"], rel=1e-12)
    assert fm["meets_8h_target"] is True
    assert fm["loiter_h_est"] >= 8.50
    assert fm["sm_zero_fuel_p4"] >= 0.08
    assert fm["sm_zero_fuel_spec009_vlm"] >= 0.11
    assert 400.0 <= fm["min_payload_off_ballast_p4_lb"] <= 460.0

    # Fixed-fuel accounting
    assert ff["fuel_lb"] == pytest.approx(mb["r2_gatec_fuel_lb"], rel=1e-12)
    assert ff["W0_lb"] == pytest.approx(mb["r2_gatec_W0_lb"] + mb["total_we_delta_lb"], rel=1e-12)
    assert ff["meets_8h_target"] is True
    assert ff["loiter_h_est"] > fm["loiter_h_est"]


def test_wetted_area_and_parasite_drag_deltas(master_record: dict):
    w = master_record["reconciliation"]["wetted_area_and_cd0"]
    r2_w = w["r2_compgeom_fine_wetted_ft2"]
    pd43_w = w["post_pd43_compgeom_fine_wetted_ft2"]

    # Matched closed-fuselage CompGeom must leave fuselage and turret invariant
    assert abs(pd43_w["fuselage"] - r2_w["fuselage"]) < 0.05
    assert abs(pd43_w["turret"] - r2_w["turret"]) < 0.01

    # PD-41 dorsal fin extension adds > 6 ft^2; +2 deg dihedral exposes sponson top (~1.77 ft^2 each)
    assert pd43_w["vertical_tail"] - r2_w["vertical_tail"] > 6.0
    assert pd43_w["sponson_left"] - r2_w["sponson_left"] > 1.0
    assert pd43_w["sponson_right"] - r2_w["sponson_right"] > 1.0
    assert w["delta_5part_wetted_ft2"] == pytest.approx(
        w["post_pd43_5part_wetted_ft2"] - w["r2_5part_wetted_ft2"], rel=1e-12
    )
    assert 8.0 < w["delta_5part_wetted_ft2"] < 18.0

    # Hoerner & Torenbeek OpenVSP ParasiteDrag percentage deltas must closely agree
    assert 0.5 < w["delta_pdrag_hoerner_pct"] < 2.0
    assert 0.5 < w["delta_pdrag_torenbeek_pct"] < 2.0
    assert abs(w["delta_pdrag_hoerner_pct"] - w["delta_pdrag_torenbeek_pct"]) < 0.1


# ==================================================================================================
# 3. 3D Clearances & EO/IR Turret Optical Masking
# ==================================================================================================


def test_dihedral_tail_prop_clearances_and_turret_masking(master_record: dict):
    cm = master_record["clearances_and_masking"]
    dih = cm["dihedral_clearances"]
    tp = cm["tail_and_prop_clearances"]
    tm = cm["turret_masking_post_pd43_stl"]

    # Dihedral geometry sanity checks
    assert dih["wing_dihedral_deg"] == pytest.approx(2.0)
    assert dih["wing_lift_at_sponson_in"] == pytest.approx(12.0 * dih["wing_lift_at_sponson_ft"], rel=1e-12)
    assert 1.9 < dih["wing_lift_at_sponson_in"] < 2.3
    assert 8.5 < dih["wingtip_lift_in"] < 9.5
    assert dih["wingtip_bank10_positive_clearance"] is True
    assert dih["wingtip_bank10_ground_pd43_ft"] > dih["wingtip_bank10_ground_0deg_ft"] > 3.0
    assert dih["wingtip_static_ground_pd43_ft"] == pytest.approx(
        dih["wingtip_static_ground_0deg_ft"] + dih["wingtip_lift_ft"], rel=1e-12
    )

    # Tail and pusher-prop clearances
    assert tp["tail_to_prop_clearance_ft"] > 1.0
    assert tp["prop_rotation_clearance_in"] >= 9.0
    assert math.isfinite(tp["vt_height_pd41_ft"]) and tp["vt_height_pd41_ft"] > 7.5

    # Turret masking on post-PD-43 STL agrees tightly with Spec 006 loft.stl baseline
    assert abs(tm["center_origin"]["sponson_masked_pct"] - tm["spec006_baseline_center_sponson_pct"]) < 0.25
    assert abs(tm["bottom_origin"]["sponson_masked_pct"] - tm["spec006_baseline_bottom_sponson_pct"]) < 0.05
    assert tm["center_origin"]["clear_hemisphere_pct"] > 97.5
    assert tm["bottom_origin"]["clear_hemisphere_pct"] > 99.0


# ==================================================================================================
# 4. Report Reproducibility, Figures & Standalone --reuse-cad Rebuild
# ==================================================================================================


def test_report_reproducible_and_figures_present(master_record: dict):
    assert REPORT_PATH.exists(), REPORT_PATH
    fig_dir_rel = str(Path("figures") / FIG_DIR.name)
    rendered = mc.render_report(master_record, fig_dir_rel)
    assert REPORT_PATH.read_text(encoding="utf-8") == rendered

    for key in ("cad_orthographic_3view", "cad_3d_beauty_renders"):
        png_path = REPO / master_record["figures"][key]
        sidecar_path = png_path.with_suffix(".json")
        assert png_path.exists(), png_path
        assert png_path.stat().st_size > 50_000
        assert sidecar_path.exists(), sidecar_path
        meta = json.loads(sidecar_path.read_text(encoding="utf-8"))
        assert "sha256" in meta and len(meta["sha256"]) == 64


def test_reuse_cad_standalone_rebuild(tmp_path: Path, master_record: dict):
    tmp_out = tmp_path / "master_cad"
    tmp_figs = tmp_path / "figs"
    tmp_rep = tmp_path / "report.md"
    tmp_out.mkdir(parents=True, exist_ok=True)

    shutil.copy2(OUT_DIR / "cad_vsp_raw.json", tmp_out / "cad_vsp_raw.json")
    shutil.copy2(OUT_DIR / "r2_post_pd43.stl", tmp_out / "r2_post_pd43.stl")

    rebuilt = mc.run_all(out_dir=tmp_out, fig_dir=tmp_figs, report_path=tmp_rep, reuse_cad=True)
    assert rebuilt["reconciliation"]["mass_buildup"] == master_record["reconciliation"]["mass_buildup"]
    assert rebuilt["reconciliation"]["fixed_mtow_mode"] == master_record["reconciliation"]["fixed_mtow_mode"]
    assert rebuilt["clearances_and_masking"]["dihedral_clearances"] == (
        master_record["clearances_and_masking"]["dihedral_clearances"]
    )
    assert rebuilt["clearances_and_masking"]["turret_masking_post_pd43_stl"] == (
        master_record["clearances_and_masking"]["turret_masking_post_pd43_stl"]
    )
    assert tmp_rep.exists() and tmp_rep.stat().st_size > 5_000
    assert (tmp_figs / "cad_orthographic_3view.png").exists()
    assert (tmp_figs / "cad_3d_beauty_renders.png").exists()


def test_protected_paths_untouched():
    protected = (
        "data/task12/ledger_r2.yaml",
        "data/task12/o1_su2_polar_validation.yaml",
        "data/task12/pd_r2_closure_rulings.yaml",
        "runs/t12_o1_val/",
        "runs/task12/pd/",
    )
    res = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=True,
    )
    for line in res.stdout.splitlines():
        path_part = line[3:].strip()
        for p in protected:
            assert not path_part.startswith(p), f"Protected path modified: {path_part}"
