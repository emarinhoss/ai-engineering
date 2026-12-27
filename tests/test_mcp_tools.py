import asyncio
import json

import pytest
from mcp import Client

from mcp_server import queue
from mcp_server.server import mcp

WEDGE = {"family": "wedge", "theta1_deg": 8.0, "tag": "test"}


@pytest.fixture(autouse=True)
def queue_env(tmp_path, monkeypatch):
    monkeypatch.setenv("SU2_QUEUE_DIR", str(tmp_path))
    return tmp_path


def call(tool, **args):
    """Call a tool through the in-process MCP client; return the decoded JSON."""
    async def go():
        async with Client(mcp) as client:
            res = await client.call_tool(tool, args)
            assert not res.is_error, res
            return json.loads(res.content[0].text)
    return asyncio.run(go())


def test_tools_are_registered():
    async def go():
        async with Client(mcp) as client:
            return {t.name for t in (await client.list_tools()).tools}
    assert asyncio.run(go()) == {"validate_config", "create_case", "submit", "status",
                                 "list_results", "queue_batch", "export_batch", "record_transfer",
                                 "ingest_result", "ingest_error", "postprocess"}


def test_create_submit_status(queue_env):
    created = call("create_case", params=WEDGE)
    assert created["ok"] and created["case_id"].startswith("wedge-")
    cid = created["case_id"]
    job = queue_env / "jobs" / cid
    for name in ("params.json", "geometry.json", "mesh.su2", "mesh_markers.json",
                 "mesh_quality.json", "case.cfg", "job.json"):
        assert (job / name).is_file(), name
    assert call("status", case_id=cid)[0]["status"] == "created"

    assert call("submit", case_id=cid) == {"ok": True, "case_id": cid, "status": "pending",
                                           "job_json": str(job / "job.json")}
    rows = call("status")
    assert [(r["case_id"], r["status"]) for r in rows] == [(cid, "pending")]
    assert call("submit", case_id=cid)["ok"] is False          # already pending

    info = json.loads((job / "job.json").read_text())
    assert info["case_id"] == cid and info["params"] == json.loads((job / "params.json").read_text())
    assert len(info["mesh_fingerprint"]) == 64 and len(info["mesh_bbox"]) == 4


def test_create_twice_errors_unless_force(queue_env):
    first = call("create_case", params=WEDGE)
    again = call("create_case", params=WEDGE)
    assert again["ok"] is False and again["stage"] == "exists" and again["case_id"] == first["case_id"]
    assert call("create_case", params=WEDGE, force=True)["ok"] is True
    call("submit", case_id=first["case_id"])
    assert call("create_case", params=WEDGE, force=True)["stage"] == "exists"   # pending: not replaced


def test_validate_config_writes_nothing(queue_env):
    res = call("validate_config", params=WEDGE)
    assert res["ok"] and res["stage"] == "done"
    assert not (queue_env / "jobs").exists()
    bad = call("validate_config", params={**WEDGE, "theta1_deg": 99})
    assert bad["ok"] is False and bad["stage"] == "schema"
    assert not (queue_env / "jobs").exists()


def test_inlet2r_create(queue_env):
    res = call("create_case", params={"family": "inlet2r", "theta1_deg": 8.0, "theta2_deg": 8.0,
                                      "tag": "test"})
    assert res["ok"], res
    assert res["mesh_quality"]["pass"] and res["mesh_quality"]["n_inverted"] == 0
    assert (queue_env / "jobs" / res["case_id"] / "case.cfg").is_file()


def test_queue_batch_creates_pending_jobs_in_order(tmp_path):
    design = tmp_path / "design.csv"
    angles = [(9.0, 0), (5.0, 0), (7.0, 0)]
    design.write_text("index,theta1_deg,theta2_deg\n" +
                      "".join(f"{i},{a},{b}\n" for i, (a, b) in enumerate(angles)))
    res = queue.queue_batch(str(design), "pool", "coarse", family="wedge")
    assert res["ok"] and len(res["case_ids"]) == 3
    rows = queue.status()
    assert [r["case_id"] for r in rows] == res["case_ids"]
    assert [r["status"] for r in rows] == ["pending"] * 3
    assert [r["theta1_deg"] for r in queue.list_results(tag="pool")] == [9.0, 5.0, 7.0]
    # Running it again changes nothing and does not fail.
    assert queue.queue_batch(str(design), "pool", "coarse", family="wedge")["case_ids"] == res["case_ids"]


def test_queue_batch_stops_at_first_failure(tmp_path):
    design = tmp_path / "design.csv"
    design.write_text("index,theta1_deg,theta2_deg\n0,9.0,0\n1,30.0,0\n2,7.0,0\n")
    res = queue.queue_batch(str(design), "pool", "coarse", family="wedge", skip_gated=False)
    assert res["ok"] is False and len(res["case_ids"]) == 1
    assert res["failed"]["row"] == 1 and res["failed"]["stage"] == "schema"
    assert len(queue.status()) == 1
    # By default the bad row is skipped and recorded, and the loop goes on.
    res = queue.queue_batch(str(design), "pool", "coarse", family="wedge")
    assert res["ok"] and len(res["case_ids"]) == 2 and res["skipped"][0]["stage"] == "schema"


def test_queue_batch_through_the_tool_uses_inlet2r(tmp_path):
    design = tmp_path / "d.csv"
    design.write_text("index,theta1_deg,theta2_deg\n0,8.0,8.0\n")
    res = call("queue_batch", design_csv=str(design), tag="test", mesh_level="coarse")
    assert res["ok"] and res["case_ids"][0].startswith("inlet2r-")
    assert call("status")[0]["status"] == "pending"


def test_list_results_on_an_empty_queue():
    assert call("list_results") == []
    assert call("status") == []


def test_list_results_reads_result_json(queue_env):
    cid = call("create_case", params=WEDGE)["case_id"]
    rows = call("list_results", tag="test")
    assert rows[0]["recovery_total"] is None and rows[0]["status"] == "created"
    (queue_env / "jobs" / cid / "result.json").write_text(json.dumps(
        {"metrics": {"recovery_total": 0.7, "q_peak_W_m2": 1e5}, "run": {"wall_time_s": 12.0},
         "convergence": {"status": "converged"}}))
    row = call("list_results", tag="test")[0]
    assert (row["recovery_total"], row["q_peak_W_m2"], row["wall_time_s"], row["convergence"]) == \
        (0.7, 1e5, 12.0, "converged")
    assert call("list_results", tag="other") == [] and call("list_results", status="pending") == []


def test_record_transfer_and_audit_log(queue_env):
    cid = call("create_case", params=WEDGE)["case_id"]
    ok = call("record_transfer", case_id=cid, direction="upload", drive_file_id="1AbCdEfGh",
              sha256="a" * 64)
    assert ok["ok"]
    assert call("record_transfer", case_id=cid, direction="sideways", drive_file_id="1AbCdEfGh",
                sha256="a" * 64)["ok"] is False
    assert call("record_transfer", case_id="../../etc", direction="upload", drive_file_id="1AbCdEfGh",
                sha256="a" * 64)["ok"] is False
    lines = [json.loads(x) for x in (queue_env / "mcp_log.jsonl").read_text().splitlines()]
    assert [x["tool"] for x in lines] == ["create", "record_transfer", "record_transfer", "record_transfer"]
    assert all({"time", "tool", "args_sha256", "ok"} <= set(x) for x in lines)
    assert lines[1]["case_id"] == cid and lines[1]["sha256"] == "a" * 64 and lines[2]["ok"] is False


def test_path_traversal_in_case_id_is_refused(queue_env):
    assert call("submit", case_id="../x")["ok"] is False
    assert call("status", case_id="../x")[0]["status"] == "unknown"
    assert call("status", case_id="wedge-0123456789")[0]["status"] == "unknown"


def test_csv_missing(tmp_path):
    res = queue.queue_batch(str(tmp_path / "nope.csv"), "pool", "coarse")
    assert res["ok"] is False and res["failed"]["stage"] == "csv"




def test_queue_batch_skips_gated_rows_and_export_batch_bundles_the_rest(tmp_path, queue_env):
    design = tmp_path / "d.csv"
    design.write_text("index,theta1_deg,theta2_deg\n0,8.0,8.0\n7,12.0,14.0\n9,6.0,7.0\n10,7.0,9.0\n")
    res = queue.queue_batch(str(design), "pool", "coarse")
    assert res["ok"] and len(res["case_ids"]) == 3 and res["pool_index"] == ["0", "9", "10"]
    assert len(res["skipped"]) == 1
    skip = res["skipped"][0]
    assert (skip["row"], skip["index"], skip["theta1_deg"], skip["theta2_deg"], skip["stage"]) == \
        (1, "7", 12.0, 14.0, "gates")
    assert "gate 4" in " ".join(skip["errors"])
    for cid, idx in zip(res["case_ids"], res["pool_index"]):
        job = queue_env / "jobs" / cid
        assert (job / "pool_index.txt").read_text().strip() == idx
        assert "index" not in json.loads((job / "params.json").read_text())
    assert len(queue.status()) == 3                              # the gated row left nothing behind
    # A gate-4 row is not skipped when the caller asks for the old behaviour.
    strict = queue.queue_batch(str(design), "pool", "coarse", skip_gated=False)
    assert strict["ok"] is False and strict["failed"]["stage"] == "gates" and strict["failed"]["row"] == 1

    text = queue.export_batch(res["case_ids"])
    batch = json.loads(text)
    expected = [json.loads((queue_env / "jobs" / c / "job.json").read_text()) for c in res["case_ids"]]
    assert batch["jobs"] == expected
    assert len(batch["batch_id"]) == 10 and {"created_at", "code_commit"} <= set(batch)
    path = queue_env / "batches" / f"{batch['batch_id']}.batch.json"
    assert path.read_text() == text
    again = json.loads(queue.export_batch(list(reversed(res["case_ids"]))))
    assert again["batch_id"] == batch["batch_id"]                # sorted ids: order does not matter
    assert [j["case_id"] for j in again["jobs"]] == list(reversed(res["case_ids"]))
    assert call("export_batch", case_ids=res["case_ids"])["batch_id"] == batch["batch_id"]


def test_export_batch_refuses_unknown_case(queue_env):
    with pytest.raises(ValueError):
        queue.export_batch(["wedge-0123456789"])
    assert not (queue_env / "batches").exists()


def test_queue_batch_airfoil2d_and_inlet3r(tmp_path, queue_env):
    airfoil_csv = tmp_path / "airfoil.csv"
    airfoil_csv.write_text(
        "index,camber_pct,thickness_pct,reynolds,alpha_deg,transition\n"
        "10,2.0,12.0,200000,4.0,LM\n"
        "11,0.0,12.0,200000,2.0,\n"
    )
    res_af = call(
        "queue_batch",
        design_csv=str(airfoil_csv),
        tag="af_pool",
        mesh_level="coarse",
        family="airfoil2d",
    )
    assert res_af["ok"] and len(res_af["case_ids"]) == 2
    assert all(cid.startswith("airfoil2d-") for cid in res_af["case_ids"])
    assert res_af["pool_index"] == ["10", "11"]
    p0 = json.loads((queue_env / "jobs" / res_af["case_ids"][0] / "params.json").read_text())
    p1 = json.loads((queue_env / "jobs" / res_af["case_ids"][1] / "params.json").read_text())
    assert p0["transition"] == "LM" and p0["alpha_deg"] == 4.0 and p0["mesh_level"] == "coarse"
    assert p1["transition"] == "BCM" and p1["alpha_deg"] == 2.0

    inlet3r_csv = tmp_path / "inlet3r.csv"
    inlet3r_csv.write_text(
        "index,theta1_deg,theta2_deg,theta3_deg,mach,altitude_km,T_wall_K\n"
        "0,6.0,7.0,8.0,4.5,32,350\n"
        "1,6.0,7.0,8.5,,,\n"
    )
    res_3r = call(
        "queue_batch",
        design_csv=str(inlet3r_csv),
        tag="i3r_pool",
        mesh_level="coarse",
        family="inlet3r",
    )
    assert res_3r["ok"] and len(res_3r["case_ids"]) == 2
    assert all(cid.startswith("inlet3r-") for cid in res_3r["case_ids"])
    q0 = json.loads((queue_env / "jobs" / res_3r["case_ids"][0] / "params.json").read_text())
    assert (q0["theta1_deg"], q0["theta2_deg"], q0["theta3_deg"]) == (6.0, 7.0, 8.0)
    assert (q0["mach"], q0["altitude_km"], q0["T_wall_K"]) == (4.5, 32.0, 350.0)


def test_queue_batch_drone_does_not_pass_mesh_level(tmp_path, monkeypatch):
    drone_csv = tmp_path / "drone.csv"
    drone_csv.write_text(
        "index,span_m,aspect_ratio,taper_ratio,battery_fraction,camber_pct,thickness_pct,fidelity\n"
        "0,2.0,10.0,0.5,0.25,2.0,12.0,high\n"
    )
    seen = []

    def fake_create(params):
        seen.append(params)
        return {"ok": False, "stage": "gates", "errors": ["stopped in test"]}

    monkeypatch.setattr(queue, "create", fake_create)
    res = queue.queue_batch(str(drone_csv), "drone_tag", mesh_level="fine", family="drone")
    assert res["ok"] and len(res["skipped"]) == 1
    assert len(seen) == 1
    assert "mesh_level" not in seen[0]
    assert seen[0]["family"] == "drone" and seen[0]["fidelity"] == "high"
    assert seen[0]["span_m"] == 2.0 and seen[0]["battery_fraction"] == 0.25


def test_list_results_filters_by_family_and_exposes_metrics(queue_env):
    cid_w = call("create_case", params=WEDGE)["case_id"]
    cid_2r = call(
        "create_case",
        params={"family": "inlet2r", "theta1_deg": 8.0, "theta2_deg": 8.0, "mesh_level": "coarse", "tag": "test"},
    )["case_id"]
    cid_af = call(
        "create_case",
        params={"family": "airfoil2d", "camber_pct": 2.0, "thickness_pct": 12.0,
                "reynolds": 200000.0, "alpha_deg": 4.0, "mesh_level": "coarse", "tag": "test"},
    )["case_id"]

    (queue_env / "jobs" / cid_2r / "result.json").write_text(json.dumps({
        "metrics": {"recovery_total": 0.68, "q_peak_W_m2": 9.5e4, "extra_debug": 123},
        "run": {"wall_time_s": 25.0},
        "convergence": {"status": "converged"},
    }))
    (queue_env / "jobs" / cid_af / "result.json").write_text(json.dumps({
        "metrics": {"cl": 0.55, "cd": 0.015, "cm": -0.04, "alpha_deg": 4.0, "notes": []},
        "run": {"wall_time_s": 40.0},
        "convergence": {"status": "converged"},
    }))

    af_rows = call("list_results", family="airfoil2d")
    assert [r["case_id"] for r in af_rows] == [cid_af]
    assert af_rows[0]["family"] == "airfoil2d"
    assert af_rows[0]["metrics"] == {"cl": 0.55, "cd": 0.015, "cm": -0.04}
    assert af_rows[0]["recovery_total"] is None

    i2r_rows = call("list_results", family="inlet2r")
    assert [r["case_id"] for r in i2r_rows] == [cid_2r]
    assert i2r_rows[0]["family"] == "inlet2r"
    assert i2r_rows[0]["metrics"] == {"recovery_total": 0.68, "q_peak_W_m2": 9.5e4}
    assert i2r_rows[0]["recovery_total"] == 0.68

    w_rows = call("list_results", family="wedge")
    assert [r["case_id"] for r in w_rows] == [cid_w]
    assert w_rows[0]["family"] == "wedge"
    assert w_rows[0]["metrics"] == {}


def test_status_live_telemetry_and_corrupt_files(queue_env):
    cid1 = call("create_case", params={**WEDGE, "tag": "t1"})["case_id"]
    run1 = queue_env / "runs" / cid1
    run1.mkdir(parents=True)
    (run1 / "heartbeat.json").write_text(json.dumps({"iterations": 120, "elapsed_s": 34.5}))
    (run1 / "history.csv").write_text('"Time_Iter", "rms[Rho]", "CL"\n0, -1.5, 0.1\n1, -4.25, 0.2\n')
    st1 = call("status", case_id=cid1)[0]
    assert (st1["iterations"], st1["elapsed_s"], st1["last_rms_rho"]) == (120, 34.5, -4.25)

    # Incompressible rms[P] fallback, row-count iterations, and started_at/last_seen elapsed_s
    cid2 = call("create_case", params={**WEDGE, "theta1_deg": 7.0, "tag": "t2"})["case_id"]
    job2 = queue_env / "jobs" / cid2
    (job2 / "heartbeat.json").write_text(json.dumps({
        "started_at": "2026-01-01T00:00:00+00:00",
        "last_seen": "2026-01-01T00:00:18+00:00",
    }))
    (job2 / "history.csv").write_text(
        '"Time_Iter", "rms[P]"\n"0", " -2.1 "\n"1", " -3.75 "\n"2", " -5.125 "\n'
    )
    st2 = call("status", case_id=cid2)[0]
    assert (st2["iterations"], st2["elapsed_s"], st2["last_rms_rho"]) == (3, 18.0, -5.125)

    # Done fallback to result.json
    cid3 = call("create_case", params={**WEDGE, "theta1_deg": 6.0, "tag": "t3"})["case_id"]
    (queue_env / "jobs" / cid3 / "result.json").write_text(json.dumps({
        "run": {"iterations": 500, "wall_time_s": 88.0},
        "convergence": {"rms_rho_log10_end": -6.5},
    }))
    st3 = call("status", case_id=cid3)[0]
    assert (st3["iterations"], st3["elapsed_s"], st3["last_rms_rho"]) == (500, 88.0, -6.5)

    # Corrupt/partial files never raise and return None cleanly
    cid4 = call("create_case", params={**WEDGE, "theta1_deg": 5.0, "tag": "t4"})["case_id"]
    job4 = queue_env / "jobs" / cid4
    (job4 / "heartbeat.json").write_text("{corrupt json")
    (job4 / "history.csv").write_text("corrupt single line without columns\n")
    st4 = call("status", case_id=cid4)[0]
    assert (st4["iterations"], st4["elapsed_s"], st4["last_rms_rho"]) == (None, None, None)

    # Partial last row in history.csv (missing residual column) returns None for last_rms_rho
    (job4 / "history.csv").write_text('"Time_Iter", "rms[Rho]"\n0, -1.0\n1\n')
    st4_partial = call("status", case_id=cid4)[0]
    assert st4_partial["iterations"] == 2
    assert st4_partial["last_rms_rho"] is None

