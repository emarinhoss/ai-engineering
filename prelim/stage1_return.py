"""Task 12, the return to Stage 1 after the re-size to r2 found no design (spec P9, "If 1 or 2 fails"; owner ruling of
2026-11-30: "Back to Stage 1 grid").

    python -m prelim.stage1_return screen --out runs/task12/pd/2026-11-30/stage1_return/screen
    python -m prelim.stage1_return cells  --out runs/task12/pd/2026-12-01/stage1_return/cells --cells "13,7;13,9"
    python -m prelim.stage1_return study  --out runs/task12/pd/2026-12-01/stage1_return/study_ws13_a7 --design .../design/design_pusher.json
    (then prelim/stage1_return_report.py for the summary record and the report)

What it does. Stage 1 is run again with r2's ledger (data/task12/ledger_r2.yaml: every preliminary-design finding and
the rulings' bands, PD-31 to PD-36), over the axes of the Gate B re-size grid (read from its record), by the Gate B
re-size's own functions (measurement/robust_sizing.py), at the target h_T 1.05.
  screen: every cell is bisected on the sized loiter against the corner sets that the failed r2 pass ended with
          (robust_sizing.evaluate_candidate_sets, no pruning). Each corner is a member of U(h_T) of r2's ledger, whatever
          the cell, so a cell with no sized loiter that holds them all has no design at h_T. A cell that holds them is
          not yet a design: its own worst points have to be searched (cells). Every cell of the grid failed at the
          engine's 450 shp, so the W/S axis and then the power axis were extended (--ws, --powers); a power other than
          the rating is the chosen engine photo-scaled (robust_sizing.photo_scaled), a hypothetical engine.
  cells:  the sizing procedure of the r2 pass (prelim/p9_r1.size_cell: bisection, the two mode searches at h_T on the
          design, a violating worst point added, at most three iterations) on each named cell, then the take-off and
          landing horizons (R7) of its design by the info-gap study's own requirement search and its transit-cliff
          horizon by the mode scan (what B-2c ranked the cells by).
  study:  the full study of one sized cell, as P9 made it on r1 (prelim/p9_study.cmd_robustness).
Nothing is tuned and no ruling is changed: a cell that fails is written down as failed. No cell is chosen here.
"""
import argparse
import copy
import json
import multiprocessing as mp
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from conceptual import uav
from measurement import info_gap
from measurement import robust_sizing as rs
from prelim import p9_r1 as p9
from prelim import p9_study as ps
from prelim import r2_resize as r2

REPO = p9.REPO
LEDGER = r2.LEDGER_R2
PASS1 = REPO / "runs/task12/pd/2026-11-30/r2/pass1/pass.json"       # the failed pass: its final corner sets
GATE_B = p9.RESIZE_CURVE                                            # the Gate B re-size grid: its axes
H_T = p9.H_T
REVIEW = "Built on Fable 5.2 under the owner's ruling of 2026-11-30 (back to the Stage 1 grid; spec P9, 'If 1 or 2 fails')"


def gate_b_axes():
    """(powers, W/S levels, A levels) of the Gate B re-size grid, from its record."""
    g = p9.load(GATE_B)["grid"]
    return tuple(g["P_hp"]), tuple(g["W_S"]), tuple(g["A"])


def start_sets():
    """(endurance corners, cliff corners) the failed r2 pass ended with: the Gate B re-size's final sets put at the
    harmful ends of U(h_T) of r2's ledger, and the two worst points the pass found at h_T on its first design."""
    s = p9.load(PASS1)["sizing"]["corner_sets"]
    return copy.deepcopy(s["endurance"]), copy.deepcopy(s["cliff"])


def cell_name(P, ws, a):
    return f"P{P:g}_ws{ws:g}_a{a:g}"


def parse_levels(text, default):
    return tuple(float(x) for x in text.split(",")) if text else tuple(default)


def set_engine(cells):
    """The engine of a run: the chosen engine as is (owner ruling R-a) at its own rating; at any other rated power the
    same engine photo-scaled (robust_sizing.photo_scaled), a hypothetical engine. Returns the note for the record."""
    rs.use_engine_as_is(True)
    rated = rs.as_is_engine()["bhp"]
    other = sorted({c[0] for c in cells} - {rated})
    rs.use_photo_scaled_chosen(bool(other))
    return {"chosen": rs.engine_name(), "rated_hp": rated, "photo_scaled_to_hp": other,
            "note": ("the chosen engine as is" if not other else
                     "a power other than the rating is the chosen engine photo-scaled: its table scaled in power (same lapse and "
                     "part-power SFC curve, same allowance), its weight by Raymer's rubber-engine law (Table 10.3, p. 224). "
                     "A hypothetical engine: no such engine is known to exist, and no ruling names one")}


def inputs_block(inputs, command):
    return dict(inputs, command=command, review=REVIEW, ledger=str(LEDGER.relative_to(REPO)), ledger_sha256=p9.sha256(LEDGER),
                start_sets=str(PASS1.relative_to(REPO)), start_sets_sha256=p9.sha256(PASS1),
                gate_b_grid=str(GATE_B.relative_to(REPO)), gate_b_grid_sha256=p9.sha256(GATE_B),
                h_T=H_T, vc_rule=rs.VC_RULE, seed=info_gap.SEED, n_samples=info_gap.N_SAMPLES)


# ---- screen: every cell against the corner sets of the failed pass ------------------------------------------------
def screen_cell(cell):
    """The candidate row of one cell (power, W/S, A) against the start corner sets, with the time it took."""
    t0 = time.time()
    E, C = start_sets()
    need = uav.load_ledger()[0]["r5_robust_hours"]
    row = rs.evaluate_candidate_sets(*cell, E, C, need, {}, rs.VC_RULE)
    return dict(row, runtime_s=time.time() - t0)


def cmd_screen(out, cells, workers, command, log):
    t0 = time.time()
    own, inputs = p9.start(out, "screen")
    engine = set_engine(cells)
    with p9.ledger_in_use(LEDGER):
        E, C = start_sets()
        with ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("fork")) as ex:
            rows = []
            for cell, row in zip(cells, ex.map(screen_cell, cells)):
                rows.append(row)
                log(f"P {cell[0]:g} W/S {cell[1]:g} A {cell[2]:g}: " +
                    (f"holds the start sets at L_sized {row['L_sized_h']:.4f} h, W0 {row['W0_lb']:.1f} lb, failed rows {row['failed']}"
                     if row["ok"] else row["status"]))
    res = {"inputs": inputs_block(inputs, command), "engine": engine, "cells": [list(c) for c in cells],
           "corner_sets": {"endurance": E, "cliff": C}, "need_h": uav.load_ledger(LEDGER)[0]["r5_robust_hours"], "rows": rows}
    p9.finish(out, own, res, "screen.json", t0)
    log(f"screen written ({time.time() - t0:.0f} s)")


# ---- cells: the sizing procedure on a cell, and R7 on its design -----------------------------------------------
def horizons(design_path):
    """What B-2c ranked the cells by, on one design record: the take-off and landing horizons and R7 as the smaller
    (info_gap.requirement_study with the full study's seeds for these two rows), and the transit-cliff horizon with its
    worst point at h = 1 (robust_sizing.mode_robustness on the cliff score, started as robust_sizing.mode_study starts
    it). The endurance-mode horizon is not scanned here; the full study of a cell (study) scans both modes."""
    built = info_gap.Built(str(design_path))
    variables = info_gap.uncertain_variables(uav.load_ledger(built.ledger_path)[1])
    info_gap._init(str(design_path))
    oat = info_gap.one_at_a_time(rs._Serial(), variables, info_gap.H_GATE)
    dirs = info_gap.directions(oat)
    out = {}
    for i, (n, key) in enumerate((("TO", "takeoff_ft"), ("LD", "landing_ft")), start=1):   # the study's order: R5, TO, LD
        out[n] = info_gap.requirement_study(built, {"req": n}, variables, dirs, info_gap.top_variables(oat, key),
                                            info_gap.pair_list(oat, key), info_gap.N_SAMPLES, info_gap.SEED + 10 * i)
    out["R7"] = {"h_hat": min(out["TO"]["h_hat"], out["LD"]["h_hat"]), "status": "min of take-off and landing"}
    dirs_C = dict(dirs["R5"], **{n: -1 for n in info_gap.ENGINE_VARS})
    cliff, w1, _ = rs.mode_robustness(rs.cliff_score(built), 1.0, variables, dirs_C, info_gap.pair_list(oat, "R5_hours"))
    out["cliff"] = dict(cliff, worst_at_h1=rs.worst_record("cliff", built, w1))
    out["nominal"] = dict(zip(("R5_hours", "takeoff_ft", "landing_ft"), info_gap.evaluate(info_gap.nominal_theta(variables))))
    return out


def run_cell(args):
    """One cell: sized by prelim/p9_r1.size_cell from the start sets; if it has a design, its horizons. Writes
    folder/cell.json and returns it."""
    cell, out = args
    t0, lines = time.time(), []
    folder = Path(out) / cell_name(*cell)
    folder.mkdir(parents=True, exist_ok=True)

    def log(msg, **_):
        lines.append(f"[{time.time() - t0:7.0f} s] {msg}")
        print(f"{cell_name(*cell)} {lines[-1]}", flush=True)
        (folder / "run.log").write_text("\n".join(lines) + "\n")
    res = {"sizing": p9.size_cell(folder, log, cell=cell, sets=start_sets(), name="design")}
    if res["sizing"]["design"] is not None:
        path = REPO / res["sizing"]["record"]
        res["horizons"] = h = horizons(path)
        log(f"R7 horizon {h['R7']['h_hat']:.4f} (take-off {h['TO']['h_hat']:.4f}, landing {h['LD']['h_hat']:.4f}), "
            f"cliff horizon {h['cliff']['h_hat']:.4f}")
    res["runtime_s"] = time.time() - t0
    (folder / "cell.json").write_text(json.dumps(info_gap._json_safe(p9.plain(res)), indent=1, default=float))
    return res


def cmd_cells(out, cells, workers, command, log):
    t0 = time.time()
    own, inputs = p9.start(out, "cells")
    engine = set_engine(cells)
    with p9.ledger_in_use(LEDGER):
        jobs = [(c, str(out)) for c in cells]
        with ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("fork")) as ex:
            results = list(ex.map(run_cell, jobs))
    res = {"inputs": inputs_block(inputs, command), "engine": engine, "cells": [list(c) for c in cells],
           "files": [str((out / cell_name(*c) / "cell.json").relative_to(REPO)) for c in cells],
           "designs": [r["sizing"]["design"] for r in results]}
    p9.finish(out, own, res, "cells.json", t0)
    log(f"cells written ({time.time() - t0:.0f} s)")


# ---- study: the full study of one sized cell -------------------------------------------------------------------
def cmd_study(out, design, log):
    """The full study of a cell's design, as P9 made it on r1 (prelim/p9_study.cmd_robustness: the endurance and cliff
    mode scans, step doubling, step refinement, the full info_gap.study), with r2's ledger and the cell's own engine.
    The record is that command's robustness.json and info_gap.json; study.json beside them names the engine."""
    row = p9.load(design.parent / "robust_candidate.json")
    engine = set_engine([(row["P_hp"],)])
    p9.LEDGER_R1, p9.POWER = LEDGER, row["P_hp"]        # cmd_robustness reads the ledger and step doubling the power
    ps.cmd_robustness(out, design, log)
    (out / "study.json").write_text(json.dumps({"engine": engine, "design": str(design.relative_to(REPO)), "review": REVIEW,
                                                "cell": {k: row[k] for k in ("P_hp", "W_S", "A")},
                                                "ledger": str(LEDGER.relative_to(REPO)), "ledger_sha256": p9.sha256(LEDGER)}, indent=1))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=("screen", "cells", "study"))
    ap.add_argument("--design", help="for study: the design record of a sized cell")
    ap.add_argument("--out", required=True)
    ap.add_argument("--powers", help="rated powers, comma separated (default: the Gate B re-size grid's)")
    ap.add_argument("--ws", help="W/S levels, comma separated (default: the Gate B re-size grid's)")
    ap.add_argument("--a", help="A levels, comma separated (default: the Gate B re-size grid's)")
    ap.add_argument("--cells", help='for cells: "W/S,A;W/S,A", each at every power')
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(argv)
    out = (REPO / a.out).resolve()
    powers, ws, aspect = gate_b_axes()
    powers, ws, aspect = parse_levels(a.powers, powers), parse_levels(a.ws, ws), parse_levels(a.a, aspect)
    command = "python -m prelim.stage1_return " + " ".join(argv if argv is not None else sys.argv[1:])
    t0, lines = time.time(), []

    def log(msg, **_):
        lines.append(f"[{time.time() - t0:7.0f} s] {msg}")
        print(lines[-1], flush=True)
        if out.exists():
            (out / f"{a.command}.log").write_text("\n".join(lines) + "\n")
    if a.command == "study":
        return cmd_study(out, (REPO / a.design).resolve(), log)
    if a.command == "screen":
        cmd_screen(out, [(P, w, x) for P in powers for w in ws for x in aspect], a.workers, command, log)
    else:
        cells = [(P, *(float(v) for v in c.split(","))) for P in powers for c in a.cells.split(";")]
        cmd_cells(out, cells, a.workers, command, log)


if __name__ == "__main__":
    main()
