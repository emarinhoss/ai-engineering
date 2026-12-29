"""Spec 004 Phase 2C unit and artifact-integrity tests for Task 12 O-1 SST diagnostic v2."""
from __future__ import annotations

import json
import subprocess

import yaml

from analysis.task12_o1_diagnostic import (
    BASELINE_DIR,
    ROOT,
    SPEC_PATH,
    _case_sort_key,
    render_report_v2,
)

DIAG_V2_DIR = ROOT / "runs/t12_o1_diag_v2"
REPORT_V2_PATH = ROOT / "docs/validation/2026-12-28_task12_o1_diagnostic_v2_results.md"


# ---- 1. LPT case scheduling order ------------------------------------------------------------------


def test_case_sort_key_orders_diagnostic_v2_batch_in_lpt_order():
    batch = json.loads((DIAG_V2_DIR / "batch.json").read_text(encoding="utf-8"))
    ordered = sorted(batch["jobs"], key=_case_sort_key)
    assert [(j["params"]["mesh_level"], j["params"]["alpha_deg"]) for j in ordered] == [
        ("fine", 8.0),
        ("fine", 0.0),
        ("medium", 20.0),
        ("medium", 18.0),
        ("medium", 16.0),
        ("medium", 14.0),
        ("medium", 12.0),
        ("medium", 8.0),
        ("medium", 4.0),
        ("medium", 0.0),
    ]


# ---- 2. Recorded runs/t12_o1_diag_v2/ integrity ----------------------------------------------------


def test_recorded_diagnostic_v2_directory_and_summary_integrity():
    case_dirs = sorted(d for d in DIAG_V2_DIR.glob("airfoil2d-*") if d.is_dir())
    assert len(case_dirs) == 10

    batch = json.loads((DIAG_V2_DIR / "batch.json").read_text(encoding="utf-8"))
    assert batch["n_jobs"] == 10
    assert batch["n_valid"] == 10
    assert len(batch["jobs"]) == 10
    expected_keys = {(j["params"]["mesh_level"], float(j["params"]["alpha_deg"])) for j in batch["jobs"]}

    recorded_keys: set[tuple[str, float]] = set()
    for d in case_dirs:
        assert (d / "result.json").exists()
        assert (d / "history.csv.gz").exists()
        assert (d / "log.txt.gz").exists()

        rec = json.loads((d / "result.json").read_text(encoding="utf-8"))
        assert rec["run"]["exit_code"] == 0
        assert rec["run"]["timeout"] is False
        metrics = rec["metrics"]
        assert metrics["y_plus_mean"] is not None
        assert metrics["y_plus_max"] is not None
        assert 0.0 < metrics["y_plus_mean"] <= 1.0
        assert 0.0 < metrics["y_plus_max"] <= 5.0
        assert metrics["notes"] == []
        recorded_keys.add((rec["params"]["mesh_level"], float(rec["params"]["alpha_deg"])))

    assert recorded_keys == expected_keys

    done = json.loads((DIAG_V2_DIR / "DONE.json").read_text(encoding="utf-8"))
    assert done["state"] == "done"
    assert done["n_total"] == 10
    assert done["n_done"] == 10
    assert {c["case_id"] for c in done["completed"]} == {d.name for d in case_dirs}
    assert {
        (c["mesh_level"], float(c["alpha_deg"])) for c in done["completed"]
    } == expected_keys

    summary = json.loads((DIAG_V2_DIR / "summary.json").read_text(encoding="utf-8"))
    assert summary["n_recorded"] == 10
    assert summary["n_exit0_result_json"] == 10
    assert summary["n_kept"] == 8
    assert summary["n_budget_capped"] == 2
    assert summary["n_timeout"] == 0
    assert summary["n_y_plus_populated"] == 10
    assert len(summary["cases"]) == 10
    assert {c["case_id"] for c in summary["cases"]} == {d.name for d in case_dirs}

    capped_keys = {(c["mesh_level"], float(c["alpha_deg"])) for c in summary["cases"] if not c["kept"]}
    kept_keys = {(c["mesh_level"], float(c["alpha_deg"])) for c in summary["cases"] if c["kept"]}
    assert capped_keys == {("medium", 18.0), ("medium", 20.0)}
    assert len(kept_keys) == 8
    assert kept_keys | capped_keys == expected_keys


# ---- 3. Honest O-1 mesh & polar reporting ----------------------------------------------------------


def test_honest_o1_v2_mesh_and_polar_reporting():
    summary = json.loads((DIAG_V2_DIR / "summary.json").read_text(encoding="utf-8"))

    strict_by_row = {r["row"]: r for r in summary["mesh_check_sst_strict"]}
    assert strict_by_row["mesh, cl at 0 deg, medium against fine"]["verdict"] == "pass"
    assert strict_by_row["mesh, cm at 0 deg, medium against fine"]["verdict"] == "pass"
    assert strict_by_row["mesh, cd at 0 deg, medium against fine"]["verdict"] == "fail"

    for metric in ("cl", "cd", "cm"):
        row_name = f"mesh, {metric} at 8 deg, medium against fine"
        assert strict_by_row[row_name]["verdict"] == "pass"
    assert abs(strict_by_row["mesh, cd at 8 deg, medium against fine"]["deviation"]) < 0.05

    polar = summary["polar_re6m_exit0_diagnostic"]
    cl_max = polar["cl_max"]
    assert cl_max["turned_over"] is True
    assert cl_max["alpha_deg"] == 16.0
    assert cl_max["verdict"] == "fail"
    assert cl_max["abs_err_vs_smooth_set2"] > 0.10

    s04 = polar["slope_0_4_deg"]
    s048 = polar["slope_0_4_8_deg"]
    assert abs(s04["slope_rel_err_vs_set1"]) <= 0.05
    assert abs(s048["slope_rel_err_vs_set1"]) <= 0.05
    assert abs(s04["cl0_abs_err_vs_set1"]) <= 0.05
    assert abs(s048["cl0_abs_err_vs_set1"]) <= 0.05
    assert abs(polar["cm_c4_0_4_deg"]["abs_err"]) <= 0.01


# ---- 4. Report reproducibility ---------------------------------------------------------------------


def test_render_report_v2_reproduces_committed_markdown_byte_for_byte():
    summary = json.loads((DIAG_V2_DIR / "summary.json").read_text(encoding="utf-8"))
    rendered = render_report_v2(summary)
    committed = REPORT_V2_PATH.read_text(encoding="utf-8")
    assert rendered == committed


# ---- 5. Baseline immutability sanity check ---------------------------------------------------------


def test_sa_baseline_and_o1_spec_unmodified():
    val_dirs = sorted(d for d in BASELINE_DIR.glob("airfoil2d-*") if d.is_dir())
    assert len(val_dirs) == 31
    for d in val_dirs:
        res_path = d / "result.json"
        assert res_path.exists()
        rec = json.loads(res_path.read_text(encoding="utf-8"))
        assert rec["params"]["tag"] == "t12_o1_val"
        assert "turb_model" not in rec["params"]

    spec = yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))
    assert spec["solver"] == {"transition": "NONE", "max_iter": {"medium": 6000, "fine": 12000}}
    assert spec["tolerances"]["mesh"] == {
        "gated_alpha_deg": [0.0, 8.0],
        "reported_alpha_deg": [12.0],
        "cl_abs": 0.02,
        "cd_rel": 0.05,
        "cm_abs": 0.005,
    }

    git_status = subprocess.run(
        [
            "git",
            "status",
            "--porcelain",
            "--",
            "runs/t12_o1_val",
            "data/task12/o1_su2_polar_validation.yaml",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert git_status.stdout.strip() == ""
