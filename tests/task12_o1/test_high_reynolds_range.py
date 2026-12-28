"""Owner item O-1: the high-Reynolds range of family airfoil2d: schema bounds, first-cell rule, mesh rule and the
wall y+ the worker records. Spec: docs/specs/task12_o1_su2_polars.md, sections 2 to 4."""
import json
import math

import pytest

from geometry import airfoil2d
from mcp_server import queue
from mcp_server.schemas import AIRFOIL_BOUNDS, AIRFOIL_HIGH_RE_BOUNDS, to_params, validate
from postprocess import metrics
from worker.make_case import (
    MAX_ASPECT,
    MAX_GROWTH,
    MIN_ANGLE_DEG,
    quality_failures,
    requested_first_cell,
)

HIGH = {"family": "airfoil2d", "camber_pct": 4.0, "thickness_pct": 15.0, "reynolds": 3.0e6, "alpha_deg": 0.0,
        "transition": "NONE", "tag": "test"}
LOW = {**HIGH, "reynolds": 2.0e5, "transition": "BCM"}


def errors(**change):
    params = {k: v for k, v in {**HIGH, **change}.items() if v is not None}
    return validate(params)[1]


# ---- schema ----------------------------------------------------------------------------------------------------------
def test_the_two_ranges_are_what_the_spec_says():
    assert AIRFOIL_BOUNDS["reynolds"] == (8.0e4, 5.0e5) and AIRFOIL_BOUNDS["alpha_deg"] == (-4.0, 16.0)      # Task 10's, untouched
    assert AIRFOIL_HIGH_RE_BOUNDS == {"reynolds": (1.6e6, 6.0e6), "alpha_deg": (-12.0, 20.0)}
    assert airfoil2d.HIGH_RE_ABOVE == AIRFOIL_BOUNDS["reynolds"][1]          # the mesh rule switches where the schema does


@pytest.mark.parametrize("reynolds", [1.6e6, 1639646.618779251, 3.0e6, 6.0e6])
def test_the_high_range_accepts_its_reynolds_numbers_and_angles(reynolds):
    for alpha in (-12.0, 0.0, 20.0):
        assert errors(reynolds=reynolds, alpha_deg=alpha) == []
    model = validate({**HIGH, "reynolds": reynolds})[0]
    assert to_params(model) == {**HIGH, "reynolds": reynolds, "mesh_level": "medium", "save_volume": False, "max_iter": 6000}


@pytest.mark.parametrize("reynolds", [5.0e5 * (1 + 1e-12), 7.0e5, 1.59e6, 6.0e6 * (1 + 1e-12), 1.0e7, float("inf")])
def test_between_and_above_the_ranges_is_refused(reynolds):
    got = errors(reynolds=reynolds)
    assert len(got) == 1 and got[0].startswith("reynolds:")
    if math.isfinite(reynolds):
        assert "outside [80000, 500000] and [1.6e+06, 6e+06]" in got[0]


def test_the_high_range_keeps_its_own_gates():
    assert errors(alpha_deg=-12.5) == ["alpha_deg: -12.5 outside [-12, 20] for family airfoil2d"]
    assert errors(alpha_deg=20.5)
    assert errors(transition=None) == ["transition: must be given as NONE (fully turbulent) for reynolds above 500000"]
    assert errors(transition="BCM") and errors(transition="LM")
    assert errors(mesh_level="coarse") == ["mesh_level: coarse not allowed for reynolds above 500000 (medium or fine)"]
    assert errors(mesh_level="fine") == []
    assert errors(thickness_pct=16.0) and errors(camber_pct=None) and errors(mach=4.0) and errors(reynolds=None)


def test_the_first_range_is_as_it_was():
    assert validate(LOW)[1] == []
    assert validate({**LOW, "alpha_deg": -12.0})[1] == ["alpha_deg: -12 outside [-4, 16] for family airfoil2d"]
    assert validate({**LOW, "alpha_deg": 20.0})[1] == ["alpha_deg: 20 outside [-4, 16] for family airfoil2d"]
    assert validate({**LOW, "reynolds": 7.0e4})[1] == ["reynolds: 70000 outside [80000, 500000] for family airfoil2d"]
    assert validate({**LOW, "reynolds": 5.0e5, "mesh_level": "coarse"})[1] == []
    no_transition = {k: v for k, v in LOW.items() if k != "transition"}
    assert to_params(validate(no_transition)[0])["transition"] == "BCM"


# ---- first-cell rule -----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("reynolds, medium", [(1.6e6, 6.779e-6), (3.0e6, 3.850e-6), (6.0e6, 2.063e-6)])
def test_first_cell_is_y_plus_one_half_by_the_flat_plate_law(reynolds, medium):
    cf = 0.074 * reynolds ** -0.2                                   # written out again here, not taken from the code
    d0 = 0.5 / (reynolds * math.sqrt(cf / 2.0))
    assert airfoil2d.first_cell(reynolds) == pytest.approx(d0, rel=1e-12)
    assert d0 == pytest.approx(medium, rel=5e-4)                    # the spec's table
    assert airfoil2d.first_cell(reynolds, "fine") == pytest.approx(d0 / 1.4, rel=1e-12)
    assert airfoil2d.Y_PLUS == 0.5


def test_first_cell_agrees_with_raymers_flat_plate_law_within_two_percent():
    for reynolds in (1.6e6, 3.0e6, 6.0e6):
        cf = 0.455 / math.log10(reynolds) ** 2.58                   # Raymer Eq. (12.27), p. 282, at low Mach number
        other = 0.5 / (reynolds * math.sqrt(cf / 2.0))
        assert airfoil2d.first_cell(reynolds) == pytest.approx(other, rel=0.02)


def test_first_cell_follows_one_rule_across_the_boundary():
    below, above = airfoil2d.first_cell(5.0e5), airfoil2d.first_cell(5.0e5 * (1 + 1e-9))
    assert above == pytest.approx(below, rel=1e-8) and above < below
    assert airfoil2d.first_cell(6.0e6) / airfoil2d.first_cell(3.0e6) == pytest.approx(2.0 ** -0.9)


# ---- mesh rule -------------------------------------------------------------------------------------------------------
def test_sizes_change_only_above_the_boundary():
    for level in ("coarse", "medium", "fine"):
        assert airfoil2d.sizes(level, 5.0e5) == airfoil2d.sizes(level) == airfoil2d.sizes(level, 8.0e4)
    medium, high = airfoil2d.sizes("medium"), airfoil2d.sizes("medium", 1.6e6)
    assert {k for k in medium if medium[k] != high[k]} == {"n_surf", "ds_max"}
    assert (high["n_surf"], high["ds_max"]) == (209, 9.0e-3)
    assert airfoil2d.sizes("fine", 6.0e6)["ds_max"] == pytest.approx(9.0e-3 / 1.4)


@pytest.mark.parametrize("reynolds", [1.6e6, 3.0e6, 6.0e6])
@pytest.mark.parametrize("level", ["medium", "fine"])
def test_the_mesh_passes_the_unchanged_quality_gate(reynolds, level):
    params = {**HIGH, "reynolds": reynolds, "mesh_level": level}
    geometry, mesh = airfoil2d.build(params)
    quality = mesh.quality()
    assert quality_failures(quality, requested_first_cell(params)) == []
    assert (MIN_ANGLE_DEG, MAX_ASPECT, MAX_GROWTH) == (40.0, 5000.0, 1.25)          # the gate itself was not loosened
    assert quality["min_angle_deg"] > 60.0 and quality["max_aspect_ratio"] < 4400.0 and quality["max_growth"] < 1.2
    assert quality["first_cell_height"]["airfoil"] == pytest.approx(airfoil2d.first_cell(reynolds, level), rel=0.01)
    assert geometry["mesh_rule"] == "high_reynolds" and geometry["y_plus"] == 0.5
    assert geometry["cells"] == {"medium": 52224, "fine": 102376}[level]


def test_task10s_sizes_fail_the_gate_at_six_million_which_is_why_the_rule_exists(monkeypatch):
    monkeypatch.setattr(airfoil2d, "HIGH_RE_ABOVE", 1.0e9)                          # switch the high-Reynolds rule off
    params = {**HIGH, "reynolds": 6.0e6}
    quality = airfoil2d.build(params)[1].quality()
    fails = quality_failures(quality, requested_first_cell(params))
    assert any(f.startswith("min_angle_deg") for f in fails) and any(f.startswith("max_aspect_ratio") for f in fails)


def test_a_first_range_mesh_carries_no_new_key():
    geometry, _ = airfoil2d.build({**LOW, "mesh_level": "coarse"})
    assert "mesh_rule" not in geometry and geometry["cells"] == 21760


def test_the_queue_pipeline_takes_a_high_reynolds_case_and_refuses_a_bad_one(tmp_path, monkeypatch):
    monkeypatch.setenv("SU2_QUEUE_DIR", str(tmp_path))
    ok = queue.validate_only({**HIGH, "reynolds": 6.0e6, "alpha_deg": -12.0})
    assert ok["ok"] and ok["mesh_quality"]["pass"] and ok["geometry"]["mesh_rule"] == "high_reynolds"
    for bad in ({"reynolds": 1.0e6}, {"transition": "BCM"}, {"alpha_deg": 21.0}, {"mesh_level": "coarse"}):
        res = queue.create({**HIGH, **bad})
        assert not res["ok"] and res["stage"] == "schema"
    assert not (tmp_path / "jobs").exists()                                         # nothing was staged


# ---- wall y+ in the metrics ------------------------------------------------------------------------------------------
def case_dir(tmp_path, mesh_rule, y_plus=None):
    (tmp_path / "params.json").write_text(json.dumps({**HIGH, "family": "airfoil2d"}))
    (tmp_path / "geometry.json").write_text(json.dumps({"mesh_rule": mesh_rule} if mesh_rule else {}))
    rows = "\n".join(f"{i},{0.5 + 1e-4 * i},{0.01},{-0.09}" for i in range(50))
    (tmp_path / "history.csv").write_text('"Inner_Iter","CL","CD","CMz"\n' + rows + "\n")
    if y_plus is not None:
        lines = ['TITLE = "surface"', 'VARIABLES = "x","y","Y_Plus"', f"ZONE NODES= {len(y_plus)}, ELEMENTS= {len(y_plus) - 1}, DATAPACKING=POINT, ZONETYPE=FELINESEG"]
        lines += [f"{i / 10:.6e}\t0.0\t{v:.6e}" for i, v in enumerate(y_plus)]
        lines += [f"{i + 1}\t{i + 2}" for i in range(len(y_plus) - 1)]
        (tmp_path / "surface_flow.dat").write_text("\n".join(lines) + "\n")
    return tmp_path


def test_a_high_reynolds_case_records_the_wall_y_plus(tmp_path):
    m = metrics.compute(case_dir(tmp_path, "high_reynolds", [0.2, 0.4, 1.8, 0.4]))
    assert m["y_plus_mean"] == pytest.approx(0.7) and m["y_plus_max"] == pytest.approx(1.8) and m["notes"] == []
    assert m["cm"] == pytest.approx(-0.09)                         # SU2's CMz, sign untouched


def test_a_missing_surface_file_gives_a_note_and_keeps_the_forces(tmp_path):
    m = metrics.compute(case_dir(tmp_path, "high_reynolds"))
    assert m["y_plus_mean"] is None and m["y_plus_max"] is None and len(m["notes"]) == 1 and "y+" in m["notes"][0]
    assert "FileNotFoundError:" in m["notes"][0]
    assert m["cl"] > 0.5 and m["cd"] == pytest.approx(0.01)


def test_a_corrupt_surface_file_includes_the_reason_in_the_note(tmp_path):
    case = case_dir(tmp_path, "high_reynolds")
    (case / "surface_flow.dat").write_text(
        'TITLE = "surface"\nVARIABLES = "x","y","Y_Plus"\n'
        "ZONE NODES= 2, ELEMENTS= 1, DATAPACKING=POINT, ZONETYPE=FELINESEG\n"
        "0.0 0.0 bad_tok\n1.0 0.0 0.5\n1 2\n"
    )
    m = metrics.compute(case)
    assert m["y_plus_mean"] is None and m["y_plus_max"] is None
    assert len(m["notes"]) == 1
    assert m["notes"][0].startswith("wall y+ not read from surface_flow.dat: ValueError: ")
    assert "bad_tok" in m["notes"][0]


def test_a_first_range_case_records_nothing_new(tmp_path):
    m = metrics.compute(case_dir(tmp_path, None, [0.2, 0.4]))
    assert "y_plus_mean" not in m and "y_plus_max" not in m and m["notes"] == []
