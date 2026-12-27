"""Verify runtime global monkey-patches are removed and replaced by dependency injection / contextvars."""
import ast
import contextvars
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from conceptual import uav
from conceptual.engine_model import M250_TABLE, TableEngine
from measurement import info_gap
from prelim import p0_baseline as p0

REPO = Path(__file__).resolve().parents[2]
DESIGN = REPO / "runs/task12/stage1/2026-11-21f/design_pusher.json"
NO_MONKEYPATCH_FILES = (
    "measurement/info_gap.py",
    "prelim/p3_loft.py",
    "prelim/p4b_trade.py",
    "prelim/p0_baseline.py",
)
FORBIDDEN_ATTR_TARGETS = {
    ("uav", "_geometry"),
    ("uav", "_leg_speed"),
    ("TableEngine", "_full_throttle"),
}


def _assigned_module_attrs(path: Path) -> list[tuple[str, str, int]]:
    tree = ast.parse(path.read_text(), filename=str(path))
    hits = []
    for node in ast.walk(tree):
        targets = []
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, (ast.AugAssign, ast.AnnAssign)):
            targets = [node.target]
        for target in targets:
            if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name):
                pair = (target.value.id, target.attr)
                if pair in FORBIDDEN_ATTR_TARGETS:
                    hits.append((target.value.id, target.attr, node.lineno))
    return hits


def test_no_runtime_global_monkeypatch_assignments():
    for rel in NO_MONKEYPATCH_FILES:
        hits = _assigned_module_attrs(REPO / rel)
        assert hits == [], f"Unexpected global attribute assignment in {rel}: {hits}"


def test_observe_throttle_records_above_top_without_mutating_method():
    original_method = TableEngine._full_throttle
    seen_inside_is = []

    def run():
        seen_inside_is.append(TableEngine._full_throttle is original_method)
        eng = TableEngine(M250_TABLE)
        eng.lapse(36000.0, 100.0)
        eng.bsfc(20000.0, 100.0, 50.0)
        eng.turbine_choked(42000.0, 100.0, 50.0)
        return "ok"

    res, reads = p0.table_reads_above_top(run)
    assert res == "ok"
    assert reads == [36000.0, 42000.0]
    assert seen_inside_is == [True]
    assert TableEngine._full_throttle is original_method


def test_observe_throttle_isolates_contexts_and_threads():
    original_method = TableEngine._full_throttle
    eng = TableEngine(M250_TABLE)

    def run_observed(altitude_ft: float) -> list[float]:
        recorded: list[float] = []

        def cb(_engine, h_ft, _v_kt):
            recorded.append(float(h_ft))

        with TableEngine.observe_throttle(cb):
            assert TableEngine._full_throttle is original_method
            TableEngine(M250_TABLE).lapse(altitude_ft, 100.0)
            eng.lapse(altitude_ft + 500.0, 100.0)
        return recorded

    ctx1 = contextvars.copy_context()
    ctx2 = contextvars.copy_context()
    out1 = ctx1.run(run_observed, 36000.0)
    out2 = ctx2.run(run_observed, 38000.0)
    assert out1 == [36000.0, 36500.0]
    assert out2 == [38000.0, 38500.0]

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(run_observed, 37000.0)
        f2 = pool.submit(run_observed, 39000.0)
        assert f1.result() == [37000.0, 37500.0]
        assert f2.result() == [39000.0, 39500.0]

    assert TableEngine._full_throttle is original_method


def test_table_engine_throttle_observer_preserved_by_scaled():
    calls = []
    eng = TableEngine(M250_TABLE, throttle_observer=lambda _e, h, v: calls.append((h, v)))
    scaled = eng.scaled(sfc=1.05, power_cap=0.95)
    assert scaled.throttle_observer is eng.throttle_observer
    scaled.lapse(25000.0, 110.0)
    assert calls == [(25000.0, 110.0)]


def test_uav_build_injects_geometry_and_leg_speed_without_mutating_globals():
    orig_geom = uav._geometry
    orig_leg = uav._leg_speed
    L, _ = uav.load_ledger()
    geom_calls = []
    leg_calls = []

    def custom_geom(W0, W_S, A, concept, ledger):
        assert uav._geometry is orig_geom
        g = orig_geom(W0, W_S, A, concept, ledger)
        geom_calls.append(W0)
        return g

    def custom_leg(W, S, atm, h_ft, CD0, K, clmax_clean, ledger, mode, model, bhp):
        assert uav._leg_speed is orig_leg
        leg_calls.append(mode)
        return orig_leg(W, S, atm, h_ft, CD0, K, clmax_clean, ledger, mode, model, bhp)

    out = uav._build(
        3000.0,
        "pusher",
        13.0,
        8.0,
        L,
        600.0,
        geometry_fn=custom_geom,
        leg_speed_fn=custom_leg,
    )
    assert out["We"] > 0.0 and out["fuel"] > 0.0
    assert geom_calls == [3000.0]
    assert len(leg_calls) == uav.N_CRUISE_STEPS * 2 + uav.N_LOITER_STEPS
    assert uav._geometry is orig_geom
    assert uav._leg_speed is orig_leg


def test_info_gap_transit_power_ratio_does_not_mutate_uav_leg_speed():
    orig_leg = uav._leg_speed
    built = info_gap.Built(DESIGN)
    _, entries = uav.load_ledger(built.ledger_path)
    th = info_gap.nominal_theta(info_gap.uncertain_variables(entries))
    ratio, reason = info_gap.transit_power_ratio(built, th)
    assert reason is None and 0.0 < ratio < 1.0
    assert uav._leg_speed is orig_leg
