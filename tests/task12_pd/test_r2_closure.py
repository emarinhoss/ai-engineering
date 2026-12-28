"""Spec 003 Task T305 unit and record-consistency tests for r2 ellipsoid closure."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from prelim import p8_envelope, r2_checks, r2_ellipsoid_closure
from prelim.design_state import DesignManifest

REPO = r2_ellipsoid_closure.REPO
OUT_DIR = REPO / "runs/task12/pd/2026-12-27/r2_closure"
REPORT_PATH = REPO / "docs/validation/2026-12-27_task12_r2_closure.md"


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_manifest_sha256_verification() -> None:
    manifest = DesignManifest.load(OUT_DIR / "manifest.yaml", repo_root=REPO)
    expected_keys = {
        "r1_design",
        "r2_design",
        "ledger_r2_base",
        "ledger_r2_converged",
        "reruns",
        "robustness",
        "compliance_matrix",
        "summary",
    }
    assert set(manifest.entries) == expected_keys

    for key, entry in manifest.entries.items():
        assert entry.sha256 is not None and len(entry.sha256) == 64
        resolved = manifest.resolve(key)
        assert resolved.is_file()

    closure_state = _load_json(OUT_DIR / "closure_state.json")
    assert closure_state["ruling_set"] == "ellipsoid_r_3"
    assert closure_state["r2_state"]["bhp_sl"] == 450.0
    assert closure_state["r2_state"]["w_s_psf"] == 13.0
    assert closure_state["r2_state"]["aspect_ratio"] == 7.0
    assert (
        closure_state["r2_state"]["source_record"]
        == "runs/task12/pd/2026-12-27/r2_closure/pass3/r2/design_pusher.json"
    )


def test_pd26_convergence_record() -> None:
    passes_summary = _load_json(OUT_DIR / "passes_summary.json")
    pass3 = _load_json(OUT_DIR / "pass3/pass.json")
    r1_design = _load_json(r2_ellipsoid_closure.R1_DESIGN)

    assert passes_summary["converged"] is True
    assert passes_summary["n_passes"] == 3
    assert passes_summary["final_pass"] == "runs/task12/pd/2026-12-27/r2_closure/pass3/pass.json"
    assert passes_summary["final_design"] == pass3["sizing"]["record"]

    assert pass3["pass"] == 3
    assert pass3["converged"] is True
    assert pass3["inputs_unchanged"] is True
    assert pass3["padded"]["every_padded_value_at_least_measured"] is True
    assert pass3["changed_entries"] == []

    design = pass3["sizing"]["design"]
    assert design["P_hp"] == 450.0
    assert design["W_S"] == 13.0
    assert design["A"] == 7.0
    assert design["raw_engine"] == "RR_M250_B17F"
    assert design["W0_lb"] < 3500.0
    assert design["W0_lb"] < r1_design["W0_lb"]


def test_robustness_and_nr13_step_doubling() -> None:
    rob = _load_json(OUT_DIR / "robustness/robustness.json")
    assert rob["ruling_set"] == "ellipsoid_r_3"

    sets = rob["sets"]
    ruled = sets["ellipsoid_r_3"]
    assert ruled["R5_guarantee_h_hat"] >= 1.04
    assert ruled["R7_h_hat"] >= 1.0
    assert ruled["gate_b_pass"] is True

    for key in ("budgeted_gamma_8", "budgeted_gamma_5", "ellipsoid_r_2"):
        row = sets[key]
        assert row["gate_b_pass"] is True, key
        assert row["meets_h_T_1_05"] is True, key
        assert row["R5_guarantee_h_hat"] >= 1.05, key
        assert row["R7_h_hat"] >= 1.0, key

    legacy_box = sets["box"]
    assert legacy_box["gate_b_pass"] is False
    assert legacy_box["R5_guarantee_h_hat"] < 1.0

    sd = rob["step_doubling"]
    for key in ("cruise_and_loiter", "cruise_loiter_and_climb"):
        entry = sd[key]
        assert entry["closed"] is True, key
        assert entry["within_tolerance"] is True, key
        assert abs(entry["W0_change_relative"]) < 0.005, key


def test_gate_c_r2_checks_real_records() -> None:
    clearance = _load_json(OUT_DIR / "clearance/clearance.json")
    assert clearance["main_gear_boxes"]["all_inside_at_required"] is True
    assert clearance["main_gear_boxes"]["refined_clearance_in"] >= 1.0
    assert clearance["same_loft_check"]["verdict"] == "pass"

    stability = _load_json(OUT_DIR / "stability/stability.json")
    assert stability["same_route_check"]["verdict"] == "pass"
    p4_variants = stability["cases"]["p4_route"]["variants"]
    for variant_name in ("with_sponsons_3_7", "with_sponsons_3_7_and_3_10"):
        variant = p4_variants[variant_name]
        assert variant["R13_verdict"] == "pass", variant_name
        assert 0.05 <= variant["static_margin"]["full"] <= 0.15, variant_name
        assert 0.05 <= variant["static_margin"]["empty"] <= 0.15, variant_name

    matrix = _load_json(OUT_DIR / "compliance_matrix/compliance_matrix.json")
    assert matrix["failed"] == []
    assert matrix["blank_cells"] == []
    assert matrix["requirements_missing"] == []

    summary = _load_json(OUT_DIR / "summary/summary.json")
    assert summary["stopped"] is False
    verdicts = {row["row"]: row["verdict"] for row in summary["acceptance"]}
    assert verdicts[1] == "pass"
    assert verdicts[2] == "pass"
    assert verdicts[3] == "tabulated"
    assert verdicts[4] == "pass"


def test_p8_envelope_protection_and_ep9_none_handling() -> None:
    p8 = _load_json(OUT_DIR / "p8_r2/p8.json")
    p5_r1 = _load_json(OUT_DIR / "p8_r2/p5_r1.json")

    assert len(p8["acceptance"]) == 8
    assert all(row["verdict"] == "pass" for row in p8["acceptance"])

    ob = p5_r1["row5"]["cases"]["payload_off_with_ballast"]
    assert ob["lowest_altitude_limited_below_V_C_ft"] is None

    ep9_recorded = next(row for row in p8["rows"] if row["id"] == "EP-9")
    assert "no altitude limited below V_C" in ep9_recorded["statement"]
    assert {num["name"] for num in ep9_recorded["numbers"]} == {"bal", "W", "up", "dn", "clear"}

    records = {
        key: (
            _load_yaml(REPO / rel_path)
            if rel_path.endswith(".yaml")
            else _load_json(REPO / rel_path)
        )
        for key, rel_path in p8["inputs"]["files"].items()
        if key not in {"choices", "engine_table"}
    }
    rebuilt_rows = p8_envelope.rows(p8, records)
    assert rebuilt_rows == p8["rows"]


def test_report_reproducibility() -> None:
    rendered = r2_ellipsoid_closure.render_report(OUT_DIR)
    committed = REPORT_PATH.read_text(encoding="utf-8")
    assert rendered == committed


def test_r2_checks_records_for_and_changed_entries(tmp_path: Path) -> None:
    orig_out = r2_checks.OUT
    orig_records = dict(r2_checks.RECORDS)

    mapped = r2_checks.records_for(tmp_path)
    assert r2_checks.OUT == orig_out
    assert r2_checks.RECORDS == orig_records

    expected_keys = {
        "pass0",
        "reruns",
        "robustness",
        "info_gap",
        "built",
        "p8",
        "compliance",
        "vn",
        "stage3",
        "gatea",
        "clearance",
        "stability",
        "matrix",
    }
    assert len(mapped) == 13
    assert set(mapped) == expected_keys
    assert all(isinstance(path, Path) and path.is_relative_to(tmp_path) for path in mapped.values())

    entries = r2_checks.changed_entries(OUT_DIR / "pass3/r2/ledger.yaml")
    assert entries
    assert "loiter_h" not in entries
    assert "vc_placard_kt_eas" not in entries
    assert "vc_placard_rule" not in entries

    grouped = {k for keys in r2_checks.GROUPS.values() for k in keys}
    assert set(entries) <= grouped
