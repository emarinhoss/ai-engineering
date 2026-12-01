"""Owner item O-1: widening the airfoil2d range must not change any case of the old range.

Recorded cases made after decision 11 of Task 10 (the mesher's last change) are built again from their own
params.json. Case id, mesh fingerprint and config hash must be the ones in the record.
"""
import json
from pathlib import Path

import pytest

from mcp_server.schemas import to_params, validate
from worker.make_case import make

REPO = Path(__file__).resolve().parents[2]
# a file section at medium, NACA sections at coarse and medium, and (below) a file section at fine
RECORDED = ("e387_smooth", "e0", "s2r_base_a", "w1_control")


def _records():
    out = []
    for tag in RECORDED:
        out += sorted(p for p in (REPO / "runs" / tag).glob("airfoil2d-*") if (p / "result.json").exists())[:2]
    fine = [p for p in sorted((REPO / "runs/e387").glob("airfoil2d-*"))
            if (p / "result.json").exists() and json.loads((p / "params.json").read_text())["mesh_level"] == "fine"]
    return out + fine[:1]


@pytest.mark.parametrize("record", _records(), ids=lambda p: f"{p.parent.name}/{p.name}")
def test_a_recorded_case_of_the_old_range_builds_to_the_same_hashes(record, tmp_path):
    params = json.loads((record / "params.json").read_text())
    rec = json.loads((record / "result.json").read_text())
    model, errors, _ = validate(params)
    assert errors == [] and to_params(model) == params          # the schema fills in nothing new
    job = make(params, tmp_path / "case")
    assert job["case_id"] == rec["case_id"] == record.name
    assert job["mesh_fingerprint"] == rec["job"]["mesh_fingerprint"]
    assert job["config_sha256"] == rec["job"]["config_sha256"]


def test_there_are_recorded_cases_to_check():
    assert len(_records()) == 9
