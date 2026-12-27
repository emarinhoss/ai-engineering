"""Unit tests for prelim.design_state (AircraftState and DesignManifest)."""

from __future__ import annotations

import json
from dataclasses import FrozenInstanceError, replace
from pathlib import Path

import pytest

from prelim.design_state import AircraftState, DesignManifest
from prelim.record import REPO

R0_DESIGN = "runs/task12/pd/2026-11-27/p0/r0/design_pusher.json"
R1_DESIGN = "runs/task12/pd/2026-11-29/p9b/pass3/r1/design_pusher.json"
R1_RERUNS = "runs/task12/pd/2026-11-29/p9b/reruns/reruns.json"
R1_LOFT = "runs/task12/pd/2026-11-30/p10/loft/loft.json"
R1_SHA256 = "4a8cd75f8f0a0b23a0d9b45433bbe7955913c47d5419546dc542fbe3c7ee68e0"


def test_aircraft_state_loads_real_r1_and_is_immutable() -> None:
    state = AircraftState.from_records(R1_DESIGN, loft_path=R1_RERUNS)

    assert state.name == "r1"
    assert state.w0_lb == pytest.approx(3689.9776196693974)
    assert state.fuel_lb == pytest.approx(1094.206392745432)
    assert state.empty_lb == pytest.approx(2095.7691344168434)
    assert state.bhp_sl == pytest.approx(450.0)
    assert state.w_s_psf == pytest.approx(13.0)
    assert state.aspect_ratio == pytest.approx(8.0)
    assert state.wing_area_ft2 == pytest.approx(283.8444322822613)
    assert state.span_ft == pytest.approx(47.65244441010441)
    assert state.mac_ft == pytest.approx(6.242224683923704)
    assert state.wing_le_ft == pytest.approx(10.261189574239168)
    assert state.p4_wing_le_ft == pytest.approx(10.146892241407057)
    assert state.vc_eas_kt == pytest.approx(110.0)
    assert state.source_record == R1_DESIGN
    assert state.record_sha256 == R1_SHA256

    assert state.wetted_areas["wing"] == pytest.approx(523.2113425883506)
    assert state.wetted_areas["sponsons"] == pytest.approx(100.01303759699549)
    assert state.loft_wetted_areas is not None
    assert state.loft_wetted_areas["wing"] == pytest.approx(523.1008194046843)
    assert state.loft_wetted_areas["sponsons"] == pytest.approx(100.01303759699546)

    with pytest.raises(FrozenInstanceError):
        state.w0_lb = 4000.0  # type: ignore[misc]

    assert isinstance(state.wetted_areas_ft2, tuple)
    areas_copy = state.wetted_areas
    areas_copy["wing"] = 0.0
    assert state.wetted_areas["wing"] == pytest.approx(523.2113425883506)

    payload = state.to_dict()
    roundtrip = json.loads(json.dumps(payload))
    assert roundtrip["record_sha256"] == R1_SHA256
    assert roundtrip["wetted_areas_ft2"]["sponsons"] == pytest.approx(100.01303759699549)


def test_aircraft_state_loads_loft_json_and_r0() -> None:
    r1_loft = AircraftState.from_records(R1_DESIGN, loft_path=R1_LOFT)
    assert r1_loft.p4_wing_le_ft is None
    assert r1_loft.loft_wetted_areas is not None
    assert r1_loft.loft_wetted_areas["fuselage"] == pytest.approx(282.1658454303695)
    assert r1_loft.consistency_warnings() == []

    r0 = AircraftState.from_records(R0_DESIGN, name="r0")
    assert r0.name == "r0"
    assert r0.w0_lb == pytest.approx(3517.2502473171944)
    assert r0.wing_le_ft == pytest.approx(9.163346647518651)
    assert r0.wetted_areas["fuselage"] == pytest.approx(277.77636771649355)


def test_consistency_warnings_catch_split_brain_and_area_mismatch() -> None:
    # Real r1 + reruns.json catches Gate C finding N-2 (10.261 vs 10.147 ft)
    r1_reruns = AircraftState.from_records(R1_DESIGN, loft_path=R1_RERUNS)
    warnings_n2 = r1_reruns.consistency_warnings()
    assert len(warnings_n2) == 1
    assert "Wing LE" in warnings_n2[0]
    assert "10.261" in warnings_n2[0]
    assert "10.147" in warnings_n2[0]

    # Stage 1 wetted areas from reruns.json vs loft wetted areas catches N-3
    reruns_data = json.loads((REPO / R1_RERUNS).read_text(encoding="utf-8"))
    stage1_areas = {
        comp: float(vals["stage1_ft2"])
        for comp, vals in reruns_data["p3"]["gates"]["3"]["components"].items()
    }
    stage1_state = replace(r1_reruns, wetted_areas_ft2=stage1_areas)
    warnings_both = stage1_state.consistency_warnings()

    joined = "\n".join(warnings_both)
    assert "horizontal_tail" in joined
    assert "vertical_tail" in joined
    assert "sponsons" in joined
    assert "Wing LE" in joined
    assert "wing:" not in joined and "for wing:" not in joined
    assert "for fuselage:" not in joined

    consistent = replace(r1_reruns, p4_wing_le_ft=r1_reruns.wing_le_ft)
    assert consistent.consistency_warnings() == []


def test_design_manifest_roundtrip_and_verification(tmp_path: Path) -> None:
    manifest = DesignManifest.from_paths(
        {
            "r0_design": R0_DESIGN,
            "r1_design": R1_DESIGN,
            "reruns": R1_RERUNS,
            "loft": R1_LOFT,
        },
        repo_root=REPO,
        compute_hashes=True,
    )
    assert manifest.entries["r1_design"].path == R1_DESIGN
    assert manifest.entries["r1_design"].sha256 == R1_SHA256

    manifest_file = tmp_path / "manifest.yaml"
    manifest.save(manifest_file)
    loaded = DesignManifest.load(manifest_file, repo_root=REPO)

    assert loaded.resolve("r1_design") == (REPO / R1_DESIGN).resolve()
    assert loaded.resolve("loft") == (REPO / R1_LOFT).resolve()

    with pytest.raises(KeyError):
        loaded.resolve("nonexistent")


def test_design_manifest_missing_and_tamper_detection(tmp_path: Path) -> None:
    artifact = tmp_path / "artifact.json"
    artifact.write_text('{"value": 1}\n', encoding="utf-8")

    manifest = DesignManifest.from_paths(
        {"sample": artifact}, repo_root=tmp_path, compute_hashes=True
    )
    assert manifest.entries["sample"].path == "artifact.json"

    manifest_path = tmp_path / "manifest.yaml"
    manifest.save(manifest_path)
    reloaded = DesignManifest.load(manifest_path, repo_root=tmp_path)
    assert reloaded.resolve("sample") == artifact.resolve()

    # Tamper detection: modify bytes -> ValueError
    artifact.write_text('{"value": 2}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        reloaded.resolve("sample")

    # Missing file detection: delete file -> FileNotFoundError
    artifact.unlink()
    with pytest.raises(FileNotFoundError):
        reloaded.resolve("sample")

    # Unhashed manifest (compute_hashes=False) skips digest check
    unhashed = DesignManifest.from_paths(
        {"future": tmp_path / "future.json"}, repo_root=tmp_path, compute_hashes=False
    )
    assert unhashed.entries["future"].sha256 is None
    with pytest.raises(FileNotFoundError):
        unhashed.resolve("future")
