"""Spec 004 Task T405 regression and backwards-compatibility tests for O-1 SU2 audit fixes."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

from cases.check_keys import unknown_keys
from cases.config import render
from designs.make_task12_o1_diagnostic import build_diagnostic_specs, build_diagnostic_v2_specs
from geometry import airfoil2d
from geometry.structured import mesh_fingerprint
from mcp_server.schemas import Airfoil2DParams, to_params, validate
from postprocess.metrics import _wall_y_plus
from postprocess.tecplot import read_tecplot_ascii
from worker.make_case import case_id

REPO = Path(__file__).resolve().parents[2]
SU2_TEMPLATE = REPO / "cases/su2_v8.2.0_config_template.cfg"
HIST_CASE = REPO / "runs/t12_o1_val/airfoil2d-1d52abe3e2"
DIAG_BATCH = REPO / "designs/task12_o1_diagnostic_batch.json"
DIAG_V2_BATCH = REPO / "designs/task12_o1_diagnostic_v2_batch.json"

AIRFOIL_MARKERS = {"airfoil": [], "farfield": []}
LOW_RE_BASE = {
    "family": "airfoil2d",
    "camber_pct": 4.0,
    "thickness_pct": 15.0,
    "reynolds": 3.0e5,
    "alpha_deg": 4.0,
    "tag": "t405_test",
}
HIGH_RE_BASE = {
    "family": "airfoil2d",
    "camber_pct": 4.0,
    "thickness_pct": 15.0,
    "reynolds": 6.0e6,
    "alpha_deg": 0.0,
    "transition": "NONE",
    "tag": "t405_test",
}


def _cfg_sha256(cfg_text: str) -> str:
    lines = (line.rstrip() for line in cfg_text.splitlines())
    body = "\n".join(line for line in lines if line and not line.lstrip().startswith("%"))
    return hashlib.sha256(body.encode()).hexdigest()


# ---- 1. Backwards-compatibility hash preservation ----------------------------------------------------


def test_historical_t12_o1_val_config_and_hash_preserved():
    raw_params = json.loads((HIST_CASE / "params.json").read_text(encoding="utf-8"))
    geometry = json.loads((HIST_CASE / "geometry.json").read_text(encoding="utf-8"))
    committed_cfg = (HIST_CASE / "case.cfg").read_text(encoding="utf-8")
    result = json.loads((HIST_CASE / "result.json").read_text(encoding="utf-8"))

    model, errors, warnings = validate(raw_params)
    assert model is not None
    assert errors == []
    assert warnings == []

    params = to_params(model)
    assert params == raw_params
    assert case_id(params) == result["case_id"]

    rendered = render(params, geometry, AIRFOIL_MARKERS)
    assert "MESH_FILENAME= mesh.su2" in rendered.splitlines()
    assert rendered == committed_cfg
    assert _cfg_sha256(rendered) == result["solver"]["config_sha256"]
    assert _cfg_sha256(rendered) == result["job"]["config_sha256"]


# ---- 2. Diagnostic batch validation ------------------------------------------------------------------


def test_diagnostic_batch_matches_generator_and_passes_validation():
    generated = build_diagnostic_specs()
    committed = json.loads(DIAG_BATCH.read_text(encoding="utf-8"))

    assert generated == committed
    assert generated["n_jobs"] == 8
    assert generated["n_valid"] == 8
    assert len(generated["jobs"]) == 8

    for job in generated["jobs"]:
        assert job["schema_valid"] is True
        assert job["schema_errors"] == []
        assert job["unknown_su2_keys"] == []
        params = job["params"]
        assert params["turb_model"] == "SST"
        assert params["transition"] == "NONE"
        assert params["muscl_turb"] is True
        assert params["cauchy_eps"] == 1e-6
        assert params["cauchy_elems"] == 400
        assert params["conv_residual_minval"] == -9.0


# ---- 3. Cross-field validation & SST config rendering ------------------------------------------------


def test_sst_with_bcm_rejected():
    bad = {**LOW_RE_BASE, "turb_model": "SST", "transition": "BCM"}
    model, errors, _ = validate(bad)
    assert model is None
    assert any("SST" in err and "BCM" in err for err in errors)
    with pytest.raises(ValueError, match="SST.*BCM"):
        render(bad, {"chord_m": 1.0}, AIRFOIL_MARKERS)


def test_sa_with_lm_rejected():
    bad = {**LOW_RE_BASE, "turb_model": "SA", "transition": "LM"}
    model, errors, _ = validate(bad)
    assert model is None
    assert any("SA" in err and "LM" in err for err in errors)
    with pytest.raises(ValueError, match="SA.*LM"):
        render(bad, {"chord_m": 1.0}, AIRFOIL_MARKERS)


@pytest.mark.parametrize("bad_minval", [-15.1, -1.9, 0.0, float("nan"), float("-inf")])
def test_conv_residual_minval_outside_bounds_rejected(bad_minval):
    model, errors, _ = validate({**HIGH_RE_BASE, "conv_residual_minval": bad_minval})
    assert model is None
    assert any("conv_residual_minval" in err for err in errors)


@pytest.mark.parametrize("ok_minval", [-15.0, -9.0, -2.0])
def test_conv_residual_minval_within_bounds_accepted(ok_minval):
    model, errors, _ = validate({**HIGH_RE_BASE, "conv_residual_minval": ok_minval})
    assert model is not None
    assert errors == []


def test_sst_none_renders_expected_su2_lines():
    raw = {
        **HIGH_RE_BASE,
        "turb_model": "SST",
        "transition": "NONE",
        "muscl_turb": True,
        "conv_residual_minval": -9.0,
    }
    model, errors, warnings = validate(raw)
    assert model is not None and errors == [] and warnings == []

    cfg = render(to_params(model), {"chord_m": 1.0}, AIRFOIL_MARKERS)
    lines = set(cfg.splitlines())
    for expected in (
        "KIND_TURB_MODEL= SST",
        "SST_OPTIONS= V2003m",
        "KIND_TRANS_MODEL= NONE",
        "MUSCL_TURB= YES",
        "CONV_RESIDUAL_MINVAL= -9",
    ):
        assert expected in lines
    assert unknown_keys(cfg, SU2_TEMPLATE.read_text(encoding="utf-8")) == []


# ---- 4. Tecplot & y+ robustness ----------------------------------------------------------------------


def test_read_tecplot_ascii_parses_fortran_three_digit_exponents(tmp_path):
    surf = tmp_path / "surface_flow.dat"
    surf.write_text(
        'TITLE = "surface"\n'
        'VARIABLES = "x","y","Y_Plus"\n'
        "ZONE NODES= 2, ELEMENTS= 1, DATAPACKING=POINT, ZONETYPE=FELINESEG\n"
        "0.0 0.0 1.2345-100\n"
        "1.0 0.0 -2.5+102\n"
        "1 2\n",
        encoding="utf-8",
    )
    parsed = read_tecplot_ascii(surf)
    y_plus = parsed["data"]["Y_Plus"]
    assert np.isfinite(y_plus).all()
    assert y_plus.tolist() == pytest.approx([1.2345e-100, -2.5e102])


def test_wall_y_plus_surfaces_corrupt_token_detail(tmp_path):
    surf = tmp_path / "surface_flow.dat"
    surf.write_text(
        'TITLE = "surface"\n'
        'VARIABLES = "x","y","Y_Plus"\n'
        "ZONE NODES= 2, ELEMENTS= 1, DATAPACKING=POINT, ZONETYPE=FELINESEG\n"
        "0.0 0.0 NaN_bad\n"
        "1.0 0.0 0.5\n"
        "1 2\n",
        encoding="utf-8",
    )
    vals, notes = _wall_y_plus(tmp_path)
    assert vals == {"y_plus_mean": None, "y_plus_max": None}
    assert len(notes) == 1
    assert "surface_flow.dat" in notes[0]
    assert "ValueError" in notes[0]
    assert "NaN_bad" in notes[0]


# ---- 5. Phase 2C opt-in parameters & diagnostic v2 batch --------------------------------------------


@pytest.mark.parametrize("linear_solver_iter", [5, 40, 200])
def test_airfoil2d_accepts_valid_linear_solver_iter(linear_solver_iter):
    model, errors, _ = validate({**HIGH_RE_BASE, "linear_solver_iter": linear_solver_iter})
    assert isinstance(model, Airfoil2DParams)
    assert errors == []
    assert model.linear_solver_iter == linear_solver_iter


@pytest.mark.parametrize("bad_iter", [4, 201])
def test_airfoil2d_rejects_out_of_range_linear_solver_iter(bad_iter):
    model, errors, _ = validate({**HIGH_RE_BASE, "linear_solver_iter": bad_iter})
    assert model is None
    assert any("linear_solver_iter" in err for err in errors)


@pytest.mark.parametrize("n_normal", [65, 97, 129, 257])
def test_airfoil2d_accepts_valid_odd_n_normal(n_normal):
    model, errors, _ = validate({**HIGH_RE_BASE, "n_normal": n_normal})
    assert isinstance(model, Airfoil2DParams)
    assert errors == []
    assert model.n_normal == n_normal


@pytest.mark.parametrize("bad_n_normal", [63, 128, 259])
def test_airfoil2d_rejects_even_or_out_of_range_n_normal(bad_n_normal):
    model, errors, _ = validate({**HIGH_RE_BASE, "n_normal": bad_n_normal})
    assert model is None
    assert any("n_normal" in err for err in errors)


def test_airfoil2d_cfl_adapt_params_validation():
    ok, errors, _ = validate(
        {
            **HIGH_RE_BASE,
            "cfl_max": 100.0,
            "cfl_adapt_down": 0.7,
            "cfl_adapt_up": 1.15,
            "cfl_adapt_min": 10.0,
        }
    )
    assert isinstance(ok, Airfoil2DParams)
    assert errors == []

    # Boundary acceptance against default cfl_max=20.0
    ok_default_max, errors, _ = validate({**HIGH_RE_BASE, "cfl_adapt_min": 20.0})
    assert isinstance(ok_default_max, Airfoil2DParams)
    assert errors == []

    # Rejects cfl_adapt_min > default cfl_max=20.0
    bad_default, errors, _ = validate({**HIGH_RE_BASE, "cfl_adapt_min": 20.1})
    assert bad_default is None
    assert any("cfl_adapt_min" in err and "20" in err for err in errors)

    # Rejects cfl_adapt_min > explicit cfl_max
    bad_explicit, errors, _ = validate({**HIGH_RE_BASE, "cfl_max": 10.0, "cfl_adapt_min": 12.0})
    assert bad_explicit is None
    assert any("cfl_adapt_min" in err and "10" in err for err in errors)


def test_default_to_params_omits_none_keys_and_preserves_cfg_and_mesh_fingerprint(tmp_path):
    raw_params = json.loads((HIST_CASE / "params.json").read_text(encoding="utf-8"))
    geometry = json.loads((HIST_CASE / "geometry.json").read_text(encoding="utf-8"))
    committed_cfg = (HIST_CASE / "case.cfg").read_text(encoding="utf-8")
    result = json.loads((HIST_CASE / "result.json").read_text(encoding="utf-8"))

    model, errors, _ = validate(raw_params)
    assert isinstance(model, Airfoil2DParams)
    assert errors == []

    params = to_params(model)
    for opt_key in (
        "linear_solver_iter",
        "n_normal",
        "cfl_adapt_down",
        "cfl_adapt_up",
        "cfl_adapt_min",
        "cfl_max",
    ):
        assert opt_key not in params

    assert render(params, geometry, AIRFOIL_MARKERS) == committed_cfg

    _, mesh = airfoil2d.build(params)
    mesh_path = tmp_path / "mesh.su2"
    mesh.write_su2(mesh_path)
    assert mesh_fingerprint(mesh_path) == result["job"]["mesh_fingerprint"]


def test_config_render_cfl_adapt_and_linear_solver_iter_substitution():
    template_text = SU2_TEMPLATE.read_text(encoding="utf-8")
    base = {**HIGH_RE_BASE, "turb_model": "SST", "transition": "NONE"}

    model_unset, errors, _ = validate(base)
    assert model_unset is not None and errors == []
    cfg_unset = render(to_params(model_unset), {"chord_m": 1.0}, AIRFOIL_MARKERS)
    lines_unset = set(cfg_unset.splitlines())
    assert "LINEAR_SOLVER_ITER= 15" in lines_unset
    assert "CFL_ADAPT_PARAM= ( 0.5, 1.05, 1.0, 20.0 )" in lines_unset
    assert unknown_keys(cfg_unset, template_text) == []

    model_set, errors, _ = validate(
        {
            **base,
            "cfl_max": 100.0,
            "cfl_adapt_down": 0.7,
            "cfl_adapt_up": 1.15,
            "cfl_adapt_min": 10.0,
            "linear_solver_iter": 40,
        }
    )
    assert model_set is not None and errors == []
    cfg_set = render(to_params(model_set), {"chord_m": 1.0}, AIRFOIL_MARKERS)
    lines_set = set(cfg_set.splitlines())
    assert "LINEAR_SOLVER_ITER= 40" in lines_set
    assert "CFL_ADAPT_PARAM= ( 0.7, 1.15, 10.0, 100.0 )" in lines_set
    assert unknown_keys(cfg_set, template_text) == []


def test_airfoil2d_build_n_normal_129_vs_default():
    geom_default, mesh_default = airfoil2d.build(HIGH_RE_BASE)
    assert "n_normal" not in geom_default
    assert geom_default["cells"] == 52_224
    assert len(mesh_default.cells) == 52_224

    geom_129, mesh_129 = airfoil2d.build({**HIGH_RE_BASE, "n_normal": 129})
    assert geom_129["n_normal"] == 129
    assert geom_129["cells"] == 69_632
    assert len(mesh_129.cells) == 69_632

    quality = mesh_129.quality()
    assert quality["n_inverted"] == 0
    assert quality["max_growth"] < 1.125


def test_diagnostic_v2_batch_matches_generator_and_passes_validation():
    generated = build_diagnostic_v2_specs()
    committed = json.loads(DIAG_V2_BATCH.read_text(encoding="utf-8"))

    assert generated == committed
    assert generated["n_jobs"] == 10
    assert generated["n_valid"] == 10
    assert len(generated["jobs"]) == 10

    medium_alphas = [j["params"]["alpha_deg"] for j in generated["jobs"] if j["params"]["mesh_level"] == "medium"]
    fine_alphas = [j["params"]["alpha_deg"] for j in generated["jobs"] if j["params"]["mesh_level"] == "fine"]
    assert medium_alphas == [0.0, 4.0, 8.0, 12.0, 14.0, 16.0, 18.0, 20.0]
    assert fine_alphas == [0.0, 8.0]

    for job in generated["jobs"]:
        assert job["schema_valid"] is True
        assert job["schema_errors"] == []
        assert job["unknown_su2_keys"] == []
        params = job["params"]
        assert params["turb_model"] == "SST"
        assert params["transition"] == "NONE"
        assert params["muscl_turb"] is True
        assert params["cfl_max"] == 100.0
        assert params["cfl_adapt_down"] == 0.7
        assert params["cfl_adapt_up"] == 1.15
        assert params["cfl_adapt_min"] == 10.0
        assert params["linear_solver_iter"] == 40
        assert params["cauchy_elems"] == 400
        assert params["cauchy_eps"] == 1e-6
        assert params["conv_residual_minval"] == -10.0

