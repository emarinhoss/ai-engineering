"""Unit and record-consistency tests for Spec 002 (prelim/task12_decision_study.py)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from conceptual import uav
from measurement import info_gap
from prelim import task12_decision_study as ds
from prelim.design_state import DesignManifest
from prelim.surrogate_sizing import run_surrogate_sizing

OUT_DIR = ds.REPO / "runs/task12/pd/2026-12-27/decision_study"
REPORT_PATH = ds.REPO / "docs/validation/2026-12-27_task12_decision_study.md"


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_scoring_adapters_on_r1_at_nominal() -> None:
    built = info_gap.Built(str(ds.R1_DESIGN))
    r2_vals, r2_entries = uav.load_ledger(ds.LEDGER_R2)
    variables = info_gap.uncertain_variables(r2_entries)
    nominal_th = info_gap.nominal_theta(variables)
    need_h = float(r2_vals["r5_robust_hours"])

    r5_score, fuel_limit = ds.make_r5_guarantee_score(built, need_h)
    r5_val, r5_reason = r5_score(nominal_th)
    assert r5_reason is None
    assert math.isfinite(r5_val)
    assert fuel_limit == pytest.approx(float(built.d["fuel_lb"]))
    assert 0.0 < r5_val < fuel_limit

    cliff_score, cliff_limit = ds.make_r5_cliff_score(built)
    cliff_val, cliff_reason = cliff_score(nominal_th)
    assert cliff_reason is None
    assert math.isfinite(cliff_val)
    assert cliff_limit == 1.0
    assert 0.0 < cliff_val < cliff_limit

    to_score, ld_score, field_limit = ds.make_r7_scores(built)
    to_val, to_reason = to_score(nominal_th)
    ld_val, ld_reason = ld_score(nominal_th)
    assert to_reason is None
    assert ld_reason is None
    assert math.isfinite(to_val)
    assert math.isfinite(ld_val)
    assert field_limit == pytest.approx(float(built.L["field_length_ft"]))
    assert 0.0 < to_val < field_limit
    assert 0.0 < ld_val < field_limit


def test_top_moved_sorts_by_abs_u_and_ignores_zero_shifts() -> None:
    variables = [
        {"name": "zero_shift", "nominal": 1.0, "w_lower": 0.1, "w_upper": 0.2},
        {"name": "tiny_shift", "nominal": 10.0, "w_lower": 1.0, "w_upper": 1.0},
        {"name": "pos_small", "nominal": 2.0, "w_lower": 0.5, "w_upper": 1.0},
        {"name": "neg_large", "nominal": 5.0, "w_lower": 0.5, "w_upper": 2.0},
        {"name": "pos_medium", "nominal": 0.4, "w_lower": 0.1, "w_upper": 0.2},
    ]
    theta = {
        "zero_shift": 1.0,
        "tiny_shift": 10.0 + 5e-13,
        "pos_small": 2.5,   # u = +0.5
        "neg_large": 4.25,  # u = -1.5 (uses w_lower=0.5)
        "pos_medium": 0.6,  # u = +1.0 (uses w_upper=0.2)
    }

    top = ds._top_moved(theta, variables, limit=2)
    assert [row["name"] for row in top] == ["neg_large", "pos_medium"]
    assert top[0]["u"] == pytest.approx(-1.5)
    assert top[1]["u"] == pytest.approx(1.0)

    all_moved = ds._top_moved(theta, variables, limit=8)
    names = [row["name"] for row in all_moved]
    assert names == ["neg_large", "pos_medium", "pos_small"]
    assert "zero_shift" not in names
    assert "tiny_shift" not in names


def test_manifest_sha256_verification() -> None:
    manifest = DesignManifest.load(OUT_DIR / "manifest.yaml", repo_root=ds.REPO)
    expected_keys = {"r1_design", "r1_reruns", "ledger_r2", "r2_pass1", "stage1_return_summary"}
    assert expected_keys <= set(manifest.entries)

    # DesignManifest verifies SHA-256 digests in resolve() rather than exposing verify_hashes().
    for key, entry in manifest.entries.items():
        assert entry.sha256 is not None and len(entry.sha256) == 64
        resolved = manifest.resolve(key)
        assert resolved.is_file()

    expected_dict = {
        k: {"path": e.path, "sha256": e.sha256} for k, e in manifest.entries.items()
    }
    for fname in ("r1_sets.json", "resize_450.json", "surrogate_box.json"):
        rec = _load_json(OUT_DIR / fname)
        assert rec["manifest"] == expected_dict


def test_r1_sets_record_schema_and_monotonicity() -> None:
    rec = _load_json(OUT_DIR / "r1_sets.json")
    assert rec["n_uncertain_variables"] == 62
    assert rec["nominal_parity_fuel_diff_lb"] < 1e-6

    sets = rec["sets"]
    expected_sets = (
        "box",
        "budgeted_gamma_3",
        "budgeted_gamma_5",
        "budgeted_gamma_8",
        "budgeted_gamma_12",
        "ellipsoid_r_1",
        "ellipsoid_r_2",
        "ellipsoid_r_3",
    )
    assert set(sets) == set(expected_sets)
    assert sets["box"]["gate_b_pass"] is False

    for key, row in sets.items():
        assert row["R7_h_hat"] == pytest.approx(min(row["R7_to_h_hat"], row["R7_ld_h_hat"]))
        moved = row["r5_top_moved"]
        assert moved, key
        assert all(abs(moved[i]["u"]) >= abs(moved[i + 1]["u"]) for i in range(len(moved) - 1))
        if key != "box":
            assert row["gate_b_pass"] is True
            assert row["meets_h_T_1_05"] is True

    r5 = {k: sets[k]["R5_guarantee_h_hat"] for k in expected_sets}
    assert (
        r5["box"]
        <= r5["budgeted_gamma_12"]
        <= r5["budgeted_gamma_8"]
        <= r5["budgeted_gamma_5"]
        <= r5["budgeted_gamma_3"]
    )
    assert r5["ellipsoid_r_3"] <= r5["ellipsoid_r_2"] <= r5["ellipsoid_r_1"]


def test_resize_450_record_schema_and_physics() -> None:
    rec = _load_json(OUT_DIR / "resize_450.json")
    expected_sets = (
        "budgeted_gamma_3",
        "budgeted_gamma_5",
        "budgeted_gamma_8",
        "ellipsoid_r_1",
        "ellipsoid_r_2",
        "ellipsoid_r_3",
    )
    sets = rec["sets"]
    assert set(sets) == set(expected_sets)

    for key in expected_sets:
        srow = sets[key]
        assert srow["n_cells_tested"] == 7
        assert srow["n_cells_feasible"] >= 1
        assert len(srow["cells"]) == 7

        best = srow["best_450shp_design"]
        assert best is not None
        assert best["P_hp"] == 450.0
        assert best["verified_R5_guarantee_h_hat"] >= 1.04
        assert best["verified_R7_h_hat"] >= 1.0
        assert best["verified_R7_h_hat"] == pytest.approx(
            min(best["verified_R7_to_h_hat"], best["verified_R7_ld_h_hat"])
        )
        feasible_w0s = [c["design"]["W0_lb"] for c in srow["cells"] if c["ok"]]
        assert best["W0_lb"] == pytest.approx(min(feasible_w0s))

    r5_ver = {k: sets[k]["best_450shp_design"]["verified_R5_guarantee_h_hat"] for k in expected_sets}
    assert r5_ver["budgeted_gamma_8"] <= r5_ver["budgeted_gamma_5"] <= r5_ver["budgeted_gamma_3"]
    assert r5_ver["ellipsoid_r_3"] <= r5_ver["ellipsoid_r_2"] <= r5_ver["ellipsoid_r_1"]


def test_surrogate_box_record_schema_and_verification() -> None:
    rec = _load_json(OUT_DIR / "surrogate_box.json")
    runs = rec["runs"]
    assert set(runs) == {"min_power", "min_weight"}

    for label in ("min_power", "min_weight"):
        run = runs[label]
        assert run["n_evals"] == 20
        assert len(run["history"]) == 20
        assert run["n_feasible"] == sum(1 for h in run["history"] if h["feasible"])

        best = run["best_exact"]
        assert best is not None
        assert best["failed"] == []
        assert best["worst_hours_on_station"] >= 3.49
        assert best["worst_cliff_ratio"] <= 1.0
        assert best["worst_hours_on_station"] == pytest.approx(min(best["corner_hours"]))
        assert best["worst_cliff_ratio"] == pytest.approx(max(best["corner_ratio"]))


def test_report_reproducibility() -> None:
    rendered = ds.render_report(OUT_DIR)
    committed = REPORT_PATH.read_text(encoding="utf-8")
    assert rendered == committed


def test_merge_resize_450_and_surrogate_box_records(tmp_path: Path) -> None:
    resize_dir = tmp_path / "resize"
    resize_dir.mkdir()
    b_payload = {"question": "Q2", "sets": {"budgeted_gamma_3": {"ok": 1}}, "runtime_s": 12.5}
    e_payload = {"question": "Q2", "sets": {"ellipsoid_r_1": {"ok": 2}}, "runtime_s": 7.5}
    (resize_dir / "resize_450_budgeted.json").write_text(json.dumps(b_payload), encoding="utf-8")
    (resize_dir / "resize_450_ellipsoid.json").write_text(json.dumps(e_payload), encoding="utf-8")

    merged_rz = ds.merge_resize_450_records(resize_dir)
    assert set(merged_rz["sets"]) == {"budgeted_gamma_3", "ellipsoid_r_1"}
    assert merged_rz["runtime_s"] == pytest.approx(20.0)
    assert _load_json(resize_dir / "resize_450.json") == merged_rz

    # Fallback when split files are absent
    (resize_dir / "resize_450_budgeted.json").unlink()
    (resize_dir / "resize_450_ellipsoid.json").unlink()
    assert ds.merge_resize_450_records(resize_dir) == merged_rz

    surr_dir = tmp_path / "surrogate"
    surr_dir.mkdir()
    p_payload = {"question": "Q3", "runs": {"min_power": {"n_evals": 20}}, "runtime_s": 30.0}
    w_payload = {"question": "Q3", "runs": {"min_weight": {"n_evals": 20}}, "runtime_s": 45.5}
    (surr_dir / "surrogate_box_min_power.json").write_text(json.dumps(p_payload), encoding="utf-8")
    (surr_dir / "surrogate_box_min_weight.json").write_text(json.dumps(w_payload), encoding="utf-8")

    merged_sb = ds.merge_surrogate_box_records(surr_dir)
    assert set(merged_sb["runs"]) == {"min_power", "min_weight"}
    assert merged_sb["runtime_s"] == pytest.approx(75.5)
    assert _load_json(surr_dir / "surrogate_box.json") == merged_sb

    (surr_dir / "surrogate_box_min_power.json").unlink()
    (surr_dir / "surrogate_box_min_weight.json").unlink()
    assert ds.merge_surrogate_box_records(surr_dir) == merged_sb


def test_run_surrogate_sizing_eval_batch_matches_sequential() -> None:
    bounds = [(0.0, 4.0), (-2.5, 2.5), (1.0, 5.0)]

    def quad_eval(x0: float, x1: float, x2: float) -> dict:
        feasible = (x0**2 + x1**2 <= 9.0) and (x2 >= 1.5)
        if not feasible:
            return {"feasible": False, "objective": math.inf}
        obj = (x0 - 1.5) ** 2 + 2.0 * (x1 + 0.5) ** 2 + 0.5 * (x2 - 2.0) ** 2 + 10.0
        return {"feasible": True, "objective": obj}

    batch_sizes: list[int] = []

    def eval_batch(pts: list[tuple[float, float, float]]) -> list[dict]:
        batch_sizes.append(len(pts))
        return [quad_eval(ws, ar, p_hp) for ws, ar, p_hp in pts]

    res_seq = run_surrogate_sizing(
        quad_eval,
        bounds,
        n_init=6,
        n_rounds=3,
        batch_size=2,
        n_candidates=128,
        seed=2026,
    )
    res_batch = run_surrogate_sizing(
        quad_eval,
        bounds,
        n_init=6,
        n_rounds=3,
        batch_size=2,
        n_candidates=128,
        seed=2026,
        eval_batch=eval_batch,
    )

    assert batch_sizes == [6, 2, 2, 2]
    assert res_batch["n_evals"] == res_seq["n_evals"] == 12
    assert res_batch["n_feasible"] == res_seq["n_feasible"] >= 4
    assert res_batch["best_exact"] == res_seq["best_exact"]
    assert res_batch["history"] == res_seq["history"]
