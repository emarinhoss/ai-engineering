"""Spec 004 Phase 2B unit and artifact-integrity tests for Task 12 O-1 SST diagnostic."""
from __future__ import annotations

import gzip
import json
import subprocess
from pathlib import Path

import pytest
import yaml

from analysis.task12_o1_diagnostic import (
    BASELINE_DIR,
    DEFAULT_OUT,
    DEFAULT_REPORT,
    ROOT,
    SPEC_PATH,
    _case_sort_key,
    _history_telemetry,
    render_report,
)

TIMEOUT_CASE_ID = "airfoil2d-585c8f102e"


# ---- 1. LPT case scheduling order ------------------------------------------------------------------


def test_case_sort_key_orders_fine_before_medium_and_high_alpha_first():
    med_0 = {"params": {"mesh_level": "medium", "alpha_deg": 0.0}}
    med_16 = {"params": {"mesh_level": "medium", "alpha_deg": 16.0}}
    med_neg8 = {"params": {"mesh_level": "medium", "alpha_deg": -8.0}}
    fine_0 = {"params": {"mesh_level": "fine", "alpha_deg": 0.0}}
    fine_8 = {"params": {"mesh_level": "fine", "alpha_deg": 8.0}}

    ordered = sorted([med_0, med_16, med_neg8, fine_0, fine_8], key=_case_sort_key)
    assert [(j["params"]["mesh_level"], j["params"]["alpha_deg"]) for j in ordered] == [
        ("fine", 8.0),
        ("fine", 0.0),
        ("medium", 16.0),
        ("medium", -8.0),
        ("medium", 0.0),
    ]


def test_case_sort_key_orders_diagnostic_batch_in_lpt_order():
    batch = json.loads((DEFAULT_OUT / "batch.json").read_text(encoding="utf-8"))
    ordered = sorted(batch["jobs"], key=_case_sort_key)
    assert [(j["params"]["mesh_level"], j["params"]["alpha_deg"]) for j in ordered] == [
        ("fine", 8.0),
        ("fine", 0.0),
        ("medium", 16.0),
        ("medium", 14.0),
        ("medium", 12.0),
        ("medium", 8.0),
        ("medium", 4.0),
        ("medium", 0.0),
    ]


# ---- 2. History telemetry parsing ------------------------------------------------------------------


def _synthetic_history_csv() -> str:
    header = (
        '"Time_Iter","Outer_Iter","Inner_Iter",'
        '     "rms[P]"     ,"LinSolIter","Avg CFL","CD","CL","CMz"'
    )
    rows = [
        "0,0,0,-4.10,3,1.05,0.4000,0.1000,0.0500",
        "1,1,0,-5.20,6,20.0,0.0500,0.4100,0.0850",
        "2,2,0,-6.80,10,20.0,0.0120,0.4200,0.0880",
        "3,3,0,-8.10,8,20.0,0.0085,0.4215,0.0883",
    ]
    return "\n".join([header, *rows]) + "\n"


def test_history_telemetry_reads_gzipped_history(tmp_path: Path):
    case_dir = tmp_path / "gzipped"
    case_dir.mkdir()
    with gzip.open(case_dir / "history.csv.gz", "wt", encoding="utf-8") as f:
        f.write(_synthetic_history_csv())

    tel = _history_telemetry(case_dir)
    assert tel["n_rows"] == 4
    assert tel["last_cl"] == pytest.approx(0.4215)
    assert tel["last_cd"] == pytest.approx(0.0085)
    assert tel["last_cm"] == pytest.approx(0.0883)
    assert tel["last_rms_p"] == pytest.approx(-8.10)
    assert tel["last_avg_cfl"] == pytest.approx(20.0)
    assert tel["last_lin_iter"] == pytest.approx(8.0)
    assert tel["max_avg_cfl"] == pytest.approx(20.0)
    assert tel["frac_at_max_cfl"] == pytest.approx(0.75)


def test_history_telemetry_reads_plain_history(tmp_path: Path):
    case_dir = tmp_path / "plain"
    case_dir.mkdir()
    (case_dir / "history.csv").write_text(_synthetic_history_csv(), encoding="utf-8")

    tel = _history_telemetry(case_dir)
    assert tel["n_rows"] == 4
    assert tel["last_cl"] == pytest.approx(0.4215)
    assert tel["last_cd"] == pytest.approx(0.0085)
    assert tel["last_cm"] == pytest.approx(0.0883)
    assert tel["max_avg_cfl"] == pytest.approx(20.0)
    assert tel["frac_at_max_cfl"] == pytest.approx(0.75)


def test_history_telemetry_missing_or_empty_returns_empty(tmp_path: Path):
    assert _history_telemetry(tmp_path) == {}
    (tmp_path / "history.csv").write_text('"CL","CD"\n', encoding="utf-8")
    assert _history_telemetry(tmp_path) == {}


# ---- 3. Recorded runs/t12_o1_diag/ integrity -------------------------------------------------------


def test_recorded_diagnostic_directory_and_summary_integrity():
    case_dirs = sorted(d for d in DEFAULT_OUT.glob("airfoil2d-*") if d.is_dir())
    assert len(case_dirs) == 8

    with_result = [d for d in case_dirs if (d / "result.json").exists()]
    without_result = [d for d in case_dirs if not (d / "result.json").exists()]
    assert len(with_result) == 7
    assert [d.name for d in without_result] == [TIMEOUT_CASE_ID]

    for d in with_result:
        rec = json.loads((d / "result.json").read_text(encoding="utf-8"))
        assert rec["run"]["exit_code"] == 0
        assert rec["run"]["timeout"] is False
        metrics = rec["metrics"]
        assert metrics["y_plus_mean"] is not None
        assert metrics["y_plus_max"] is not None
        assert 0.0 < metrics["y_plus_mean"] <= 1.0
        assert 0.0 < metrics["y_plus_max"] <= 5.0
        assert metrics["notes"] == []

    timeout_dir = DEFAULT_OUT / TIMEOUT_CASE_ID
    assert (timeout_dir / "result_partial.json").exists()
    assert (timeout_dir / "history.csv.gz").exists()
    partial = json.loads((timeout_dir / "result_partial.json").read_text(encoding="utf-8"))
    assert partial["case_id"] == TIMEOUT_CASE_ID
    assert partial["run"]["timeout"] is True
    assert partial["run"]["exit_code"] is None
    assert partial["convergence"]["status"] == "timeout"

    done = json.loads((DEFAULT_OUT / "DONE.json").read_text(encoding="utf-8"))
    assert done["state"] == "done"
    assert done["n_total"] == 8
    assert done["n_done"] == 8
    assert {c["case_id"] for c in done["completed"]} == {d.name for d in case_dirs}

    summary = json.loads((DEFAULT_OUT / "summary.json").read_text(encoding="utf-8"))
    assert summary["n_recorded"] == 8
    assert summary["n_exit0_result_json"] == 7
    assert summary["n_kept"] == 2
    assert summary["n_budget_capped"] == 5
    assert summary["n_timeout"] == 1
    assert summary["n_y_plus_populated"] == 7
    assert len(summary["cases"]) == 8
    assert {c["case_id"] for c in summary["cases"]} == {d.name for d in case_dirs}


# ---- 4. Honest O-1 reporting -----------------------------------------------------------------------


def test_honest_o1_mesh_and_stall_reporting():
    summary = json.loads((DEFAULT_OUT / "summary.json").read_text(encoding="utf-8"))

    strict_by_row = {r["row"]: r for r in summary["mesh_check_sst_strict"]}
    assert strict_by_row["mesh, cd at 0 deg, medium against fine"]["verdict"] == "fail"

    for metric in ("cl", "cd", "cm"):
        row_name = f"mesh, {metric} at 8 deg, medium against fine"
        assert strict_by_row[row_name]["verdict"] == "not judged"

    diag_8 = summary["mesh_check_sst_8deg_diagnostic"]
    assert diag_8 is not None
    assert abs(diag_8["cd_rel_diff"]) < 0.05
    assert "NOT kept under O-1 rules" in diag_8["note"]

    cl_max = summary["polar_re6m_exit0_diagnostic"]["cl_max"]
    assert cl_max["turned_over"] is False
    assert cl_max["verdict"] == "not judged"


# ---- 5. Report reproducibility ---------------------------------------------------------------------


def test_render_report_reproduces_committed_markdown_byte_for_byte():
    summary = json.loads((DEFAULT_OUT / "summary.json").read_text(encoding="utf-8"))
    rendered = render_report(summary)
    committed = DEFAULT_REPORT.read_text(encoding="utf-8")
    assert rendered == committed


# ---- 6. Baseline immutability sanity check ---------------------------------------------------------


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
