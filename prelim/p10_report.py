"""Preliminary design P10: the preliminary-design report and the Gate C brief (spec P10 and section 4; ruling PD-30).

    python -m prelim.p10_report loft    --out runs/task12/pd/2026-11-30/p10/loft
    python -m prelim.p10_report figures --out runs/task12/pd/2026-11-30/p10/loft
    python -m prelim.p10_report report
    python -m prelim.p10_report gatec

`loft` is the only command that computes anything: it builds r1's loft again with the code of the P9 re-run
(prelim/p9_r1.loft), writes it as an STL and checks its wetted areas against the re-run's record. It starts from a
clean committed tree. `figures` draws the renders from that STL. `report` and `gatec` read records and write text:
every number in the two documents is read from a committed record, and the words that are not numbers (the
disposition of each carried item, what each decision cost in evidence) are in data/task12/pd_p10_dispositions.yaml.
The report does not decide Gate C, and neither does the brief: the outcome is the owner's.

After the independent Gate C review of 2026-11-30 both documents were generated again: they cite the records of its
actions A-1, A-4, A-5 and A-6 (prelim/gatec_actions.py), carry its corrections E-1 to E-6 and say which action is closed.
"""
import argparse
import hashlib
import json
import platform
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
P9B = "runs/task12/pd/2026-11-29/p9b/"
R0 = "runs/task12/pd/2026-11-27/p0/r0/"
R1 = P9B + "pass3/r1/"
OUT = "runs/task12/pd/2026-11-30/p10/"
REPORT = "docs/validation/2026-11-30_task12_preliminary_design.md"
GATEC = "docs/reviews/2026-11-30_task12_gateC.md"
FIGURES = "docs/validation/figures/2026-11-30_task12_preliminary_design"
REVIEW = "docs/reviews/2026-11-30_task12_pd_p5_p9b_review.md"
SPEC = "docs/specs/task12_preliminary_design.md"
DECISIONS = "docs/specs/00_decisions.md"
DISPOSITIONS = "data/task12/pd_p10_dispositions.yaml"
OUTCOME = "data/task12/pd_gatec_outcome.yaml"            # the owner's outcome and rulings at Gate C (PD-31 to PD-36)
PAGE_CHECK = "data/task12/pd_p7_page_check.yaml"         # the owner's check of Raymer Table 14.4 against the page (PD-35)
R2_SUMMARY = "runs/task12/pd/2026-11-30/r2/summary/summary.json"   # the re-size after Gate C: its acceptance rows
R2_REPORT_P9 = "docs/validation/2026-11-30_task12_pd_p9_r2.md"
REQUIREMENT_R1 = P9B + "p8_r1/requirement_r1.md"
PYTEST = OUT + "pytest/"
GATEC_RUNS = "runs/task12/pd/2026-11-30/gatec/"          # the records of the Gate C review's actions
PYTEST_ACTIONS = GATEC_RUNS + "pytest/"                   # the recorded test run after the actions
INDEPENDENT = "docs/reviews/2026-11-30_task12_gateC_independent_review.md"
GATE_B_PERF = "runs/task12/stage3/2026-11-27/m250_ws13a8_measure/perf.json"
RENDER_LABEL = "geometry only, no flow solution"
NAME = "r1"            # the design the loft and figures are of; prelim/r2_report.py draws r2 with the same code
REVIEWED = ("Built on Opus 5.5 under owner rulings PD-22, PD-25 and PD-28; reviewed by Fable on 2026-11-30 "
            f"(`{REVIEW}`)")

REC = {"r0": R0 + "design_pusher.json", "r0_cell": R0 + "robust_candidate.json", "r0_info": R0 + "info_gap.json",
       "r1": R1 + "design_pusher.json", "r1_cell": R1 + "robust_candidate.json",
       "p0": "runs/task12/pd/2026-11-27/p0/p0.json", "p1": "runs/task12/pd/2026-11-27/p1/p1.json",
       "p2": "runs/task12/pd/2026-11-27/p2b/p2.json", "p3": "runs/task12/pd/2026-11-27/p3/p3.json",
       "p4": "runs/task12/pd/2026-11-27/p4/p4.json", "p4b": "runs/task12/pd/2026-11-28/p4b/p4b.json",
       "p5": "runs/task12/pd/2026-11-28/p5/p5.json", "p6": "runs/task12/pd/2026-11-27/p6/p6.json",
       "p7": "runs/task12/pd/2026-11-28/p7/p7.json", "p8": "runs/task12/pd/2026-11-28/p8/p8.json",
       "p9": "runs/task12/pd/2026-11-28/p9/summary/summary.json", "p9_diagnose": "runs/task12/pd/2026-11-28/p9/diagnose/diagnose.json",
       "study": P9B + "study/study.json", "pass3": P9B + "pass3/pass.json", "reruns": P9B + "reruns/reruns.json",
       "robustness": P9B + "robustness/robustness.json", "info_gap": P9B + "robustness/info_gap.json",
       "built": P9B + "built/built.json", "cd0": P9B + "cd0/cd0.json", "p8_r1": P9B + "p8_r1/p8.json",
       "compliance": P9B + "checks/compliance.json", "vn": P9B + "checks/vn.json", "stage3": P9B + "checks/perf.json",
       "gatea": P9B + "gatea/gateA.json", "summary": P9B + "summary/summary.json", "loft": OUT + "loft/loft.json",
       "a1": GATEC_RUNS + "a1_clearance/clearance.json", "a4a6": GATEC_RUNS + "a4_a6_stability/stability.json",
       "a5": GATEC_RUNS + "a5_compliance/compliance_matrix.json"}

# package, title, record key, its report, the model that built it
PACKAGES = (
    ("P0", "baseline record r0 (engine table to 35,000 ft)", "p0", "docs/validation/2026-11-27_task12_pd_p0.md", "Fable"),
    ("P1", "Stage 1 package for r0", "p1", "docs/validation/2026-11-27_task12_pd_p1.md", "Fable"),
    ("P2", "wing section and section data", "p2", "docs/validation/2026-11-27_task12_pd_p2.md", "Fable"),
    ("P3", "lofted geometry and geometry gates (on r0)", "p3", "docs/validation/2026-11-27_task12_pd_p3.md", "Fable"),
    ("P4", "balance and longitudinal stability (on r0)", "p4", "docs/validation/2026-11-27_task12_pd_p4.md", "Fable"),
    ("P5", "loads: gust second source, negative manoeuvre (on r0)", "p5", "docs/validation/2026-11-28_task12_pd_p5.md", "Opus"),
    ("P6", "blade-element propeller", "p6", "docs/validation/2026-11-27_task12_pd_p6.md", "Fable"),
    ("P7", "wing spar preliminary sizing (on r0)", "p7", "docs/validation/2026-11-28_task12_pd_p7.md", "Opus"),
    ("P8", "envelope-protection requirement (on r0)", "p8", "docs/validation/2026-11-28_task12_pd_p8.md", "Opus"),
    ("P9", "closing re-record, first attempt with PD-27's sponson (failed)", "p9", "docs/validation/2026-11-28_task12_pd_p9.md", "Opus"),
    ("P9 re-run", "closing re-record r1 with PD-29's sponson", "summary", "docs/validation/2026-11-29_task12_pd_p9_r1.md", "Opus"),
)
# rows whose record stores the verdict without its text (the text is the acceptance table of the package's report)
WHAT = {"p5": {1: "CS 23.341(c) at Raymer's gust speed against r0's gust load factors (four points), within 5 %",
               2: "alleviation factor by time integration against (14.6) at r0's four mass ratios, within 5 %",
               3: "ruled rule, take-off and zero-fuel weight: gust inside +3.8 and -1.7, manoeuvre inside +3.8 and -1.8",
               4: "the second text's gust speeds, and the gust held at 30 ft/s above V_C (no verdict by the spec)",
               5: "payload off: load factors and the operating limit (no verdict by the spec)"},
        "p7": {1: "airload sums to the wing lift; uniform and elliptic cantilevers against their closed forms",
               2: "Schrenk's root bending moment against the lattice's, same lift, within 5 %",
               3: "positive margin at ultimate load, caps and web, every station, every ruled case",
               4: "caps fit inside the section with the assumed skin",
               5: "spar weight as a share of the wing weight (no tolerance)"}}


def load(key_or_path):
    return json.loads((REPO / REC.get(key_or_path, key_or_path)).read_text())


def sha256(path):
    return hashlib.sha256((REPO / path).read_bytes()).hexdigest()


def dispositions():
    return yaml.safe_load((REPO / DISPOSITIONS).read_text())


def outcome():
    """The owner's outcome and rulings at Gate C, or None before he ruled."""
    return yaml.safe_load((REPO / OUTCOME).read_text()) if (REPO / OUTCOME).exists() else None


def page_check():
    """The owner's check of Table 14.4 against the printed page, or None before it was made."""
    return yaml.safe_load((REPO / PAGE_CHECK).read_text()) if (REPO / PAGE_CHECK).exists() else None


def table_14_4_words(open_words, closes):
    """What to say of Table 14.4: the words written while the page check was open, or that the owner closed it."""
    pc = page_check()
    return open_words if pc is None else (f"**closed**: {pc['closure']} (`{PAGE_CHECK}`, decision PD-35); "
                                          f"it closes {closes}. No number changes")


def outcome_lines():
    """The banner both documents on r1 carry once the owner has ruled: the outcome, each ruling with its decision,
    and where r2's documents are. Words from the outcome file; no number of the aircraft."""
    o = outcome()
    if o is None:
        return []
    if not (REPO / R2_SUMMARY).exists():
        state = "**The action has not been run yet.** r1 stays the design on record until it has."
    else:
        r2s = load(R2_SUMMARY)
        rows = "; ".join(f"row {a['row']} {a['verdict']}" for a in r2s["acceptance"])
        if r2s.get("r2") is None:
            state = (f"**The action was run on {o['date']} and is not closed: the re-size found no design.** {r2s['stopped_why'][0].upper()}{r2s['stopped_why'][1:]}. "
                     f"P9's acceptance rows on r2: {rows} (`{R2_SUMMARY}`; report `{R2_REPORT_P9}`). **There is no r2, and r1 stays the design on record** "
                     "until the owner decides what follows; the rulings that needed the re-size (PD-31 to PD-34) are recorded but are not applied to a design.")
        else:
            state = f"**The action was run: r2 exists.** P9's acceptance rows on r2: {rows} (`{R2_SUMMARY}`; report `{R2_REPORT_P9}`)."
    out = [f"## Outcome of Gate C: {o['outcome']} ({o['by']}, {o['date']})", "",
           f"**The owner ruled on {o['date']}: {o['outcome']}.** The action is {o['action']}. The rulings are decisions PD-31 to PD-36 in "
           f"`{DECISIONS}` section 9. {state} r1's records are kept as they are, and everything below this section is the document the owner ruled on, "
           "generated again only to carry this section, the closed page check of Table 14.4 and the states of the review's actions.", "",
           "| Item | Ruling | Decision |", "|---|---|---|"]
    out += [f"| {r['item']} | {r['ruling']} | {r['decision']} |" for r in o["rulings"]]
    return out + [""]


def f(x, fmt=".4g"):
    if x is None:
        return "-"
    if isinstance(x, str):
        return x
    return format(x, fmt)


def tick(path):
    return f"`{REC.get(path, path)}`"


# ---- the loft of r1, for the renders (the one run of P10) ---------------------------------------------------------
def cmd_loft(out):
    """r1's loft built again as the P9 re-run built it, written as an STL, with its wetted areas checked against the
    re-run's record (a coding check that this is the loft the gates were run on)."""
    import numpy as np
    import scipy

    from conceptual import uav
    from geometry3d import aircraft as ac
    from geometry3d import mesh
    from prelim import p9_r1 as p9
    from prelim.record import tree_state
    t0 = time.time()
    own = str(out.relative_to(REPO))
    tree = tree_state(own)
    if tree["git_dirty"]:
        raise SystemExit("P10 loft starts from a clean committed tree; uncommitted: " + "; ".join(tree["git_dirty_files"]))
    out.mkdir(parents=True, exist_ok=True)
    design = REPO / REC["r1"]
    d, L = load("r1"), uav.load_ledger(design.parent / "ledger.yaml")[0]
    A = yaml.safe_load(p9.ARRANGEMENT.read_text())
    model = p9.loft(d, L, A, d["fuselage"].get("extension_ft", 0.0))
    parts = ac.meshes(model)
    mesh.write_stl(out / "loft.stl", parts)
    _, comp = ac.wetted_areas(model, parts)
    rerun = load("reruns")["p3"]["gates"]["3"]["components"]
    check = {k: {"wetted_ft2": comp[k]["wetted_ft2"], "reruns_record_ft2": rerun[k]["loft_wetted_ft2"],
                 "relative_difference": comp[k]["wetted_ft2"] / rerun[k]["loft_wetted_ft2"] - 1.0} for k in comp}
    worst = max(abs(r["relative_difference"]) for r in check.values())
    fus = model["fuselage"]
    x = np.linspace(1e-6, fus.length, 600)
    half, top, bottom, _ = fus.lines(x)
    w = model["wing"]
    res = {"inputs": dict(tree, command="python -m prelim.p10_report " + " ".join(sys.argv[1:]), seed=None,
                          seed_note="no random numbers are drawn", python=platform.python_version(), numpy=np.__version__,
                          scipy=scipy.__version__, pyyaml=yaml.__version__, design=REC["r1"], design_sha256=sha256(REC["r1"]),
                          ledger=str(Path(REC["r1"]).parent / "ledger.yaml"), ledger_sha256=sha256(Path(REC["r1"]).parent / "ledger.yaml"),
                          arrangement=str(p9.ARRANGEMENT.relative_to(REPO)), arrangement_sha256=sha256(p9.ARRANGEMENT.relative_to(REPO)),
                          reruns=REC["reruns"], reruns_sha256=sha256(REC["reruns"])),
           "evidence_class": "geometry only: the loft of the P9 re-run built again for drawing; a coding check against that record",
           "stl": {"file": "loft.stl", "sha256": sha256(out.relative_to(REPO) / "loft.stl"), "bytes": (out / "loft.stl").stat().st_size},
           "wetted_check": {"components": check, "worst_relative_difference": worst, "tolerance": 1e-9,
                            "verdict": "pass" if worst <= 1e-9 else "fail"},
           "propeller": model["propeller"], "fuselage_length_ft": fus.length,
           "fuselage_lines": {"x": x.tolist(), "half": np.asarray(half).tolist(), "top": np.asarray(top).tolist(),
                              "bottom": np.asarray(bottom).tolist()},
           "wing_root": {"x_le": w.x_le, "c_root": w.c_root, "z0": w.z0}}
    end = tree_state(own)
    res["tree_at_end"] = end
    res["inputs"]["tree_unchanged_during_run"] = (not end["git_dirty"]) and end["commit"] == tree["commit"]
    res["runtime_s"] = time.time() - t0
    (out / "loft.json").write_text(json.dumps(res, indent=1))
    (out / "loft.log").write_text(f"commit {tree['commit']}, clean tree\nloft of {REC['r1']} written to loft.stl\n"
                                  f"wetted areas against {REC['reruns']}: worst relative difference {worst:.3g} "
                                  f"({res['wetted_check']['verdict']})\nruntime {res['runtime_s']:.0f} s\n")
    print((out / "loft.log").read_text(), end="")


def cmd_figures(out, folder):
    """Three orthographic views and one perspective view of r1's loft from the exported STL, and the arrangement drawing
    with the boxes of the re-run's gate 4, each with a sidecar record (roadmap rendering rules 1, 4 and 5)."""
    import numpy as np

    from geometry3d import mesh, render
    folder.mkdir(parents=True, exist_ok=True)
    res = json.loads((out / "loft.json").read_text())
    rel = str(out.relative_to(REPO))
    parts = mesh.read_stl(out / "loft.stl")
    side = {"label": RENDER_LABEL, "made_by": "prelim/p10_report.py (geometry3d/render.py), matplotlib only",
            "record": rel + "/loft.json", "loft_json_sha256": sha256(rel + "/loft.json"), "stl_sha256": sha256(rel + "/loft.stl"),
            "record_commit": res["inputs"]["commit"], "design": res["inputs"]["design"], "units": "ft"}
    for name in render.VIEWS:
        render.view(parts, name, folder / f"{name}.png", f"Task 12 {NAME} loft: " + RENDER_LABEL, res["propeller"])
        (folder / f"{name}.json").write_text(json.dumps(dict(side, figure=f"{name}.png", view=render.VIEWS[name][3],
                                                             projection=render.VIEWS[name][2]), indent=1))
    ln = res["fuselage_lines"]
    boxes = load("reruns")["p3"]["gates"]["4"]["boxes"]
    wr = res["wing_root"]
    render.arrangement(tuple(np.array(ln[k]) for k in ("x", "half", "top", "bottom")), boxes, (wr["x_le"], wr["c_root"], wr["z0"]),
                       folder / "arrangement.png", f"Task 12 {NAME} loft: " + RENDER_LABEL, x_max=res["propeller"]["x"] + 1.0)
    (folder / "arrangement.json").write_text(json.dumps(dict(side, figure="arrangement.png", boxes_record=REC["reruns"],
                                                             view=f"side and top, boxes of gate 4 as re-run on {NAME}"), indent=1))


# ---- what the records say -------------------------------------------------------------------------------------------
def acceptance(key):
    """[(row label, what, verdict)] of a package's record."""
    rec = load(key)
    rows = []
    for a in rec.get("acceptance", []):
        label = (a["group"] + " " if "group" in a else "") + str(a["row"])
        what = a.get("what") or WHAT.get(key, {}).get(a["row"], "")
        rows.append((label, what, a["verdict"]))
    return rows


def records_state():
    """Every preliminary-design record with an `inputs` block: has it a commit, a clean tree at the start, an unchanged
    tree at the end and a log beside it? (Gate C item C14; entry criterion 1.)"""
    rows = []
    for p in sorted((REPO / "runs/task12/pd").rglob("*.json")):
        try:
            r = json.loads(p.read_text())
        except json.JSONDecodeError:
            continue
        if not isinstance(r, dict) or not isinstance(r.get("inputs"), dict) or "commit" not in r["inputs"]:
            continue
        if p.name in ("info_gap.json", "cell_result.json", "robust_candidate.json") or "info_gap_" in p.name:
            continue                                   # written inside a recorded run by the study's own writer
        i = r["inputs"]
        rows.append({"record": str(p.relative_to(REPO)), "commit": i["commit"], "git_dirty": i.get("git_dirty"),
                     "has_file_list": "git_dirty_files" in i, "unchanged": i.get("tree_unchanged_during_run"),
                     "has_seed": "seed" in i, "has_python": "python" in i,
                     "has_log": any(q.suffix == ".log" for q in p.parent.iterdir())})
    return rows


def pytest_record(where=PYTEST):
    """A recorded pytest run (junit.xml and tree.txt in the folder `where`), or None while it has not been made."""
    folder = REPO / where
    if not (folder / "junit.xml").exists():
        return None
    s = ET.parse(folder / "junit.xml").getroot()
    s = s if s.tag == "testsuite" else s.find("testsuite")
    n = {k: int(s.get(k, 0)) for k in ("tests", "failures", "errors", "skipped")}
    tree = dict(ln.split(" ", 1) for ln in (folder / "tree.txt").read_text().splitlines() if " " in ln)
    xfailed = sum(1 for c in s.iter("testcase") for k in c.findall("skipped") if k.get("type") == "pytest.xfail")
    n.update(xfailed=xfailed, skipped=n["skipped"] - xfailed)
    n["passed"] = n["tests"] - n["failures"] - n["errors"] - n["skipped"] - n["xfailed"]
    return dict(n, commit=tree.get("commit", "").split(" ")[0], exit=tree.get("exit"), command=tree.get("command"),
                tree_line=(folder / "tree.txt").read_text().splitlines()[0])


def facts():
    """The numbers both documents quote, each read from the record named beside it in the text."""
    d0, d1, rr, rob, cd0 = load("r0"), load("r1"), load("reruns"), load("robustness"), load("cd0")
    p3, p4 = rr["p3"], rr["p4"]
    g4 = p3["gates"]["4"]
    last = load("pass3")
    study = load("study")["results"]
    p5 = load("p5")["row4"]["cases"]
    r0ig = load("r0_info")["h_hat"]
    sp = p3["loft"]
    p4b = load("p4b")
    a1, a4 = load("a1"), load("a4a6")
    held, route = a4["cases"]["recorded_position"], a4["cases"]["p4_route"]
    F = {"a1": a1["main_wheel_boxes"], "a1_tolerance_ft": a1["tolerance_ft"], "a1_same_loft": a1["same_loft_check"],
         "a4": a4, "held": held["variants"], "route": route["variants"], "held_ground": held["ground_payload_on"],
         "sponson_terms": held["sponson_one"], "sponsons_over_fuselage": held["sponsons_3_7_over_fuselage"],
         "wing_le_loft_ft": a4["wing_le_ft"]["r1_record_and_loft"], "sponson_below_wing_ft": a4["sponson_on_the_loft"]["widest_section_below_wing_chord_plane_ft"],
         "hh": rob["info_gap"]["h_hat"], "hh0": {k: v["h_hat"] for k, v in r0ig.items()},
         "clearance_in": min(v["clearance_in"] for k, v in g4["boxes"].items() if k.startswith("main_gear_")),
         "clearance_required_in": g4["clearance_required_in"],
         "overturn_deg": p4["envelope"]["payload_on"]["overturn_max_deg"], "overturn_limit_deg": p4["ground"]["overturn_limit_deg"],
         "length_used": last["comparison"]["sponson_length_factor"]["used"],
         "length_measured": last["comparison"]["sponson_length_factor"]["measured"],
         "track_used": last["comparison"]["main_gear_half_track_factor"]["used"],
         "track_measured": last["comparison"]["main_gear_half_track_factor"]["measured"],
         "c3_h": study["c3_best_climbing"]["lightest_8h"]["climb_limit_h"],
         "c1_h": study["c1_least_wetted"]["lightest_8h"]["climb_limit_h"],
         "fixed_h": study["b_fixed_faired"]["lightest_8h"]["climb_limit_h"],
         "c3_W0": study["c3_best_climbing"]["lightest_8h"]["W0_lb"], "fixed_W0": study["b_fixed_faired"]["lightest_8h"]["W0_lb"],
         "c1_W0": study["c1_least_wetted"]["lightest_8h"]["W0_lb"],
         "cd0_plus": cd0["cases"]["plus_10_percent"]["h_hat"], "cd0_minus": cd0["cases"]["minus_10_percent"]["h_hat"],
         "o2_W0_change": p5["cs23_speeds"]["W0_change_lb"], "o2_n_r0": p5["cs23_speeds"]["largest_up_V_C_V_D"],
         "held_W0_change": p5["ruled_held_30"]["W0_change_lb"], "held_n_r0": p5["ruled_held_30"]["largest_up_V_C_V_D"],
         "o2_n_r1": rr["p5"]["row4"]["cases"]["cs23_speeds"]["largest_up_V_C_V_D"],
         "held_n_r1": rr["p5"]["row4"]["cases"]["ruled_held_30"]["largest_up_V_C_V_D"],
         "o2_cost_r1": rr["p5"]["row4"]["weight_cost"],
         "ballast_r1": p4["ballast"]["ballast_every_loading_lb"],
         "ballast_r0": p4b["candidates"][p4b["selection"]["chosen"]]["measures"]["payload_off"]["ballast_every_loading_lb"],
         "off_loadings": p4["envelope"]["payload_off"]["loadings"], "off_outside": p4["envelope"]["payload_off"]["outside_envelope"],
         "sm": p4["static_margin"], "shaft": p4b["shaft_lb_per_ft"], "extension_ft": d1["fuselage"]["extension_ft"],
         "shaft_lb": d1["fuselage"]["shaft_lb"],
         "sponson_nose_ft": sp["sponson_centre"][0] - sp["sponson"]["a"], "sponson_tail_ft": sp["sponson_centre"][0] + sp["sponson"]["a"],
         "sponson_y_ft": abs(sp["sponson_centre"][1]), "wing_le_ft": p4["x_le_p4_ft"],
         "payload_x_ft": g4["payload_bay"]["centroid_x_ft"],
         "turret_x_ft": (g4["boxes"]["turret"]["lo"][0], g4["boxes"]["turret"]["hi"][0]),
         "ep3_kt": load("p8_r1")["ep3"]["stated_excursion_floor_kt"], "ep3_full_kt": load("p8_r1")["ep3"]["stated_excursion_kt"],
         "ep3_forecast_kt": load("p8")["r1"]["ep3_excursion_kt"][1], "ep3_r0_kt": load("p8")["ep3"]["stated_excursion_kt"],
         "p6": {a["row"]: a for a in load("p6")["acceptance"] if a["group"] == "validation"},
         "d0": d0, "d1": d1}
    return F


def five_proposals():
    return [r for r in load("p1")["ledger"]["audit"]["rows"] if r["class"] == "needs a band" and r.get("proposed_band")]


def unbanded():
    return [r for r in load("p1")["ledger"]["audit"]["rows"] if r["class"] == "needs a band"]


def not_run():
    """What was not run, failed or stays unverified, as rows (what, the fact with its numbers, where it is recorded)."""
    F = facts()
    rr = load("reruns")
    g = rr["p3"]["gates"]
    v5 = F["p6"][5]
    return [
        ("The weight cost of P5's row 4 on r1",
         f"`{F['o2_cost_r1']}`. On r0 it is recorded: Stage 1 with the positive limit raised to the second text's largest load "
         f"factor ({f(F['o2_n_r0'], '.3f')}) gives W0 {f(F['o2_W0_change'], '+,.1f')} lb; with the gust held at 30 ft/s above V_C "
         f"({f(F['held_n_r0'], '.3f')}) {f(F['held_W0_change'], '+,.1f')} lb. On r1 only the load factors were computed "
         f"({f(F['o2_n_r1'], '.3f')} and {f(F['held_n_r1'], '.3f')})", f"{tick('p5')} `row4`; {tick('reruns')} `p5.row4`"),
        ("P3's gate 7 (STL round trip) on r1", f"not run: {g['7']['reason']}. P10's own loft run writes r1's STL but does not repeat the gate",
         f"{tick('reruns')} `p3.gates.7`"),
        ("P3's row 10 (mesh doubling) on r1", f"not run: {g['10']['reason']}", f"{tick('reruns')} `p3.gates.10`"),
        ("A successful validation of the blade-element propeller (P6)",
         f"**failed**: {v5['n_inside']} of {v5['n_judged']} points within {f(v5['tolerance'], 'g')} of the measured efficiency of NACA Report 640's "
         f"propeller (largest difference {f(v5['largest_difference'], '.3f')}); validation row 3 (Table L.1) also failed. "
         "P6's aircraft numbers carry no verdict and none is used in r1", f"{tick('p6')} `acceptance`"),
        ("SU2 section polars (P2 row 5)", "not run: owner item O-1, the Colab notebook was not started", f"{tick('p2')} `acceptance`"),
        ("P1 (the Stage 1 package) and P6 on r1", "not run: both were made on r0 only. r1's compliance table, V-n check, Stage 3 rows and "
         "Gate A values were made (section 4), and the compliance matrix with margins and evidence classes by Gate C action A-5 (section 2). "
         "In that matrix R3's rubber-engine design is not run on r1: r1's ledger takes the integrated climb, which needs an engine table, "
         "and a rubber engine has none", f"{tick('summary')}, {tick('a5')}"),
        ("VSPAERO on r1; a converged VSPAERO on r0", "not run on r1. On r0 it ran at three mesh levels and did not converge (support only, no verdict)",
         f"{tick('p4')} `vspaero`"),
        ("A fourth sizing pass (review F-1)", "not run, by owner ruling PD-30: Gate C item GC-1", f"`{DECISIONS}` PD-30"),
        ("The forward sponsons' masking of the sensor turret (review F-3)", F["a4"]["not_run"]["sensor_turret_masking"] + ": Gate C item GC-9",
         f"{tick('a4a6')} `not_run`"),
        ("Directional stability with the forward sponsons (review F-3)", F["a4"]["not_run"]["directional_stability"] + ": Gate C item GC-9",
         f"{tick('a4a6')} `not_run`"),
        ("The increase of the sponsons' pitching moment by the fuselage's cross-flow", "not computed: the source of the method names it without a factor. "
         "The sponsons' own terms are recorded (Gate C action A-6, section 2)", f"{tick('a4a6')} `method.not_quantified`"),
        ("Raymer Table 14.4 against the printed page (review F-2)",
         table_14_4_words("not verified: the book could not be opened in the review or in this session. "
                          "The values in `data/task12/pd_p7_choices.yaml` equal the library's chapter notes: Gate C item GC-8", "F-2, GC-8 and A-7"),
         f"`{REVIEW}` section 2" + (f"; `{PAGE_CHECK}`" if page_check() else "")),
        ("A full info-gap study of W/S 13, A 7 (the fallback, PD-4)", "not run", f"`{SPEC}` PD-4"),
        ("A sized design with the fixed faired gear", "not run: the P9b study sized only its lightest design (Stage 1 at 8 h), not an r1: Gate C item GC-7",
         tick("study")),
    ]


# ---- the report -----------------------------------------------------------------------------------------------------
def aircraft_table(d0, d1, F):
    c0, c1 = load("r0_cell"), load("r1_cell")
    rr = load("reruns")
    gt0, gt1 = d0["layout"]["gear_track"], d1["layout"]["gear_track"]
    T = ["| | r0 | r1 |", "|---|---|---|"]
    row = lambda name, a, b: T.append(f"| {name} | {a} | {b} |")
    row("take-off weight W0 (lb)", f(d0["W0_lb"], ",.1f"), f(d1["W0_lb"], ",.1f"))
    row("empty weight (lb)", f(d0["We_lb"], ",.1f"), f(d1["We_lb"], ",.1f"))
    row("fuel (lb)", f(d0["fuel_lb"], ",.1f"), f(d1["fuel_lb"], ",.1f"))
    row("payload (lb)", f(d0["payload_lb"], ",.0f"), f(d1["payload_lb"], ",.0f"))
    row("sized loiter (h)", f(c0["L_sized_h"], ".3f"), f(c1["L_sized_h"], ".4f"))
    row("wing loading (lb/ft^2), aspect ratio", f"{f(d0['W_S'], 'g')}, {f(d0['A'], 'g')}", f"{f(d1['W_S'], 'g')}, {f(d1['A'], 'g')}")
    row("wing area (ft^2)", f(d0["wing"]["area"], ".1f"), f(d1["wing"]["area"], ".1f"))
    row("span (ft)", f(d0["wing"]["span"], ".2f"), f(d1["wing"]["span"], ".2f"))
    row("mean aerodynamic chord (ft)", f(d0["wing"]["mac"], ".3f"), f(d1["wing"]["mac"], ".3f"))
    row("fuselage length (ft)", f(d0["fuselage"]["length"], ".2f"),
        f"{f(d1['fuselage']['length_with_extension_ft'], '.2f')} (of which the extension {f(d1['fuselage']['extension_ft'], '.3f')})")
    row("tailplane, fin area (ft^2)", f"{f(d0['horizontal_tail']['area'], '.1f')}, {f(d0['vertical_tail']['area'], '.1f')}",
        f"{f(d1['horizontal_tail']['area'], '.1f')}, {f(d1['vertical_tail']['area'], '.1f')}")
    row("tail arm (ft)", f(d0["tail_arm_ft"], ".3f"), f(d1["tail_arm_ft"], ".3f"))
    row("engine", d0["engine"]["fixed"] + f", {f(d0['bhp_sl'], 'g')} shp", d1["engine"]["fixed"] + f", {f(d1['bhp_sl'], 'g')} shp")
    row("propeller diameter (ft)", f(d0["propeller_diameter_ft"], ".2f"), f(d1["propeller_diameter_ft"], ".2f"))
    e0, e1 = load("p3")["loft"]["ellipsoids"]["sponson_left"], rr["p3"]["loft"]["sponson"]
    lofted = lambda e: " x ".join(f(2.0 * e[k], ".2f") for k in ("a", "b", "c"))           # an ellipsoid's axes are twice its semi-axes
    row("sponson as lofted, an ellipsoid: length x width x depth (ft)", lofted(e0), lofted(e1))
    row("sponson in Stage 1's sizing, a box: length x width x depth (ft)", f"{f(gt0['sponson_length_ft'], '.2f')} x {f(gt0.get('sponson_width_ft', gt0['sponson_depth_ft']), '.2f')} x {f(gt0['sponson_depth_ft'], '.2f')}",
        f"{f(gt1['sponson_length_ft'], '.2f')} x {f(gt1['sponson_width_ft'], '.2f')} x {f(gt1['sponson_depth_ft'], '.2f')}")
    row("sponsons (lb)", f(d0["components_lb"]["sponsons"], ".1f"), f(d1["components_lb"]["sponsons"], ".1f"))
    row("main gear length (in), half track (ft)", f"{f(d0['gear_length_in'], '.2f')}, {f(gt0['half_track_ft'], '.3f')}",
        f"{f(d1['gear_length_in'], '.2f')}, {f(gt1['half_track_ft'], '.3f')}")
    row("clean wing C_L,max", f(d0["CL_max"]["clean"], ".3f"), f(d1["CL_max"]["clean"], ".3f"))
    row("CD0 at 20,000 ft", f(d0["CD0"]["mission_altitude"], ".5f"), f(d1["CD0"]["mission_altitude"], ".5f"))
    p0, p1 = d0["performance"], d1["performance"]
    row("take-off, landing over 50 ft (ft)", f"{f(p0['takeoff_ft'], ',.0f')}, {f(p0['landing_ft'], ',.0f')}", f"{f(p1['takeoff_ft'], ',.0f')}, {f(p1['landing_ft'], ',.0f')}")
    row("clean stall at W0, sea level (kt)", f(p0["V_stall_clean_kt"], ".2f"), f(p1["V_stall_clean_kt"], ".2f"))
    row("sea-level rate of climb (ft/min)", f(p0["roc_sl_fpm"], ",.0f"), f(p1["roc_sl_fpm"], ",.0f"))
    row("service ceiling (ft)", f(p0["service_ceiling_ft"], ",.0f"), f(p1["service_ceiling_ft"], ",.0f"))
    row("power margin", f(1 - max(d0["power_required_hp"].values()) / d0["bhp_sl"], ".4f"), f(1 - max(d1["power_required_hp"].values()) / d1["bhp_sl"], ".4f"))
    row("R5 guarantee horizon, R7 horizon", f"{f(F['hh0']['R5_guarantee'], '.4f')}, {f(F['hh0']['R7'], '.4f')}", f"{f(F['hh']['R5_guarantee'], '.4f')}, {f(F['hh']['R7'], '.4f')}")
    p4r0 = load("p4")["as_arranged"]["row1"]["gear_up/empty_weight_x1"]
    sm = lambda v: f"{f(v['static_margin']['full'], '.4f')} / {f(v['static_margin']['empty'], '.4f')}"
    row("static margin full / empty, P4's route: the wing re-placed by P4's rule", f"{f(p4r0['sm_full'], '.4f')} / {f(p4r0['sm_empty'], '.4f')} (as P3 arranged r0, not re-placed; R13 failed)",
        f"{f(rr['p4']['static_margin']['full'], '.4f')} / {f(rr['p4']['static_margin']['empty'], '.4f')}, with the wing's root leading edge moved to "
        f"{f(rr['p4']['x_le_p4_ft'], '.3f')} ft; the mean of the two is {f(0.5 * sum(F['a4']['R13_band']), '.2f')} by that placement")
    row("the same neutral point with the wing where r1's record and loft have it (action A-4)", "-",
        f"{sm(F['held']['fuselage_only'])}, root leading edge at {f(F['wing_le_loft_ft'], '.3f')} ft")
    row("and with the forward sponsons' term (action A-6): Multhopp's (3.7); (3.7) and (3.10)", "-",
        f"{sm(F['held']['with_sponsons_3_7'])}; {sm(F['held']['with_sponsons_3_7_and_3_10'])}")
    row("ballast for flight with the payload off (lb)", f"{f(F['ballast_r0'], '.0f')} (P4b, PD-21's layout at r0's sizes)", f(F["ballast_r1"], ".0f"))
    return T


def clearance_words(F):
    """Gate 4's main-wheel clearance as the record can state it (review N-1, E-1) and action A-1's result."""
    mw, need = F["a1"], F["clearance_required_in"]
    inside = ("every edge point of both main-wheel boxes is inside the sponson's skin" if mw["all_inside_at_required"]
              else "**not every edge point of the main-wheel boxes is inside the sponson's skin**")
    return (f"Gate 4 records {f(F['clearance_in'], '.4f')} in of clearance against {f(need, '.1f')} in. That value is the lower end of the gate's "
            f"bisection bracket, {f(mw['gate_bracket_in'][0], '.4f')} to {f(mw['gate_bracket_in'][1], '.4f')} in, so the gate as coded cannot tell the "
            f"clearance from {f(need, '.1f')} in, and \"short by {f(need - F['clearance_in'], '.4f')} in\" says more than its record knows. "
            f"Action A-1 asked the gate's own inside test at exactly {f(need, '.1f')} in on r1's loft, as a recorded run: {inside}, and the clearance "
            f"with the bracket closed to {f(F['a1_tolerance_ft'], 'g')} ft is {f(mw['refined_clearance_in'], '.4f')} in ({tick('a1')}). "
            "The gate's recorded verdict is not rewritten: whether that run closes the fit row is the owner's ruling.")


def held_wing_lines(F):
    """R13 with the wing where r1's record and loft have it (action A-4) and with the forward sponsons' term (A-6)."""
    v, r = F["held"], F["route"]
    sm = lambda x: f"{f(x['static_margin']['full'], '.4f')} / {f(x['static_margin']['empty'], '.4f')}"
    span = lambda x: f"{f(x['payload_on']['static_margin_min'], '.4f')} to {f(x['payload_on']['static_margin_max'], '.4f')}"
    t, m = F["sponson_terms"], F["a4"]["method"]
    names = (("fuselage_only", "fuselage only, as P4"), ("with_sponsons_3_7", "with the sponsons' (3.7) term"),
             ("with_sponsons_3_7_and_3_10", "with the sponsons' (3.7) and (3.10) terms"))
    out = [f"- **R13 with the wing held at r1's recorded position (action A-4)**, by the same neutral point ({tick('a4a6')} `cases.recorded_position`): "
           f"static margin **{f(v['fuselage_only']['static_margin']['full'], '.4f')} with full fuel and {f(v['fuselage_only']['static_margin']['empty'], '.4f')} "
           f"with none: {v['fuselage_only']['R13_verdict']}**; over the {v['fuselage_only']['payload_on']['loadings']} payload-on loadings "
           f"{span(v['fuselage_only'])}, {v['fuselage_only']['payload_on']['outside_envelope']} outside the envelope. The wing and the main wheels are "
           "the record's; nothing is placed. The run reproduces the re-run's margins on P4's route (difference "
           f"{f(F['a4']['same_route_check']['largest_difference'], '.1g')}). With the wheels where the record has them the largest overturn angle over the "
           f"payload-on loadings is {f(F['held_ground']['overturn_max_deg'], '.4f')} deg and the least tipback angle {f(F['held_ground']['tipback_min_deg'], '.2f')} deg "
           f"(reported; PD-29 applies the overturn rule at P4's positions, where it is {f(F['overturn_deg'], '.4f')} deg).",
           f"- **The forward sponsons' term in that neutral point (action A-6).** Source: {m['report']}, opened again; {m['pure_moment']}. "
           f"Each sponson reaches {f(t['ahead_of_leading_edge_ft'], '.2f')} ft ({f(t['ahead_of_leading_edge_chords'], '.2f')} local chords) ahead of the leading edge "
           f"and ends ahead of the trailing edge. (3.7) gives {f(t['pure_3_7']['total_ft3'], '.1f')} ft^3 per radian for one sponson; the two together are "
           f"{f(100 * F['sponsons_over_fuselage'], '.0f')} % of the fuselage's term. The report adds a wing moment for a nacelle, its (3.10), "
           f"\"of the order of magnitude of\" {f(t['wing_3_10_ft3'], '.1f')} ft^3 for one sponson here; the sponson's widest section is "
           f"{f(F['sponson_below_wing_ft'], '.2f')} ft below the wing's chord plane, so the full width used makes this an upper estimate. Static margin full / empty:"]
    out += ["", "| Neutral point | wing at the record's position | R13 | payload-on loadings | payload-off ballast (lb) | wing re-placed by P4's rule | R13 | payload-off ballast (lb) |",
            "|---|---|---|---|---|---|---|---|"]
    out += [f"| {words} | {sm(v[k])} | {v[k]['R13_verdict']} | {span(v[k])}, {v[k]['payload_on']['outside_envelope']} outside | "
            f"{f(v[k]['ballast']['ballast_every_loading_lb'], '.0f')} | {sm(r[k])} | {r[k]['R13_verdict']} | {f(r[k]['ballast']['ballast_every_loading_lb'], '.0f')} |"
            for k, words in names]
    out += ["", f"The sponsons move the neutral point forward by {f(-v['with_sponsons_3_7']['neutral_point_shift_mac'], '.4f')} MAC with (3.7) and by "
            f"{f(-v['with_sponsons_3_7_and_3_10']['neutral_point_shift_mac'], '.4f')} MAC with (3.7) and (3.10). "
            "Not applied, because the report gives no factor: the increase of a nacelle's moment by the fuselage's cross-flow. "
            "Fig. 8's upwash is drawn for the fuselage station and is used unchanged at the sponson's span station. "
            "The ballast column is P4b's rule about each neutral point; the envelope-protection requirement's EP-9 keeps the re-run's "
            f"{f(F['ballast_r1'], '.0f')} lb (fuselage only, P4's route). Evidence class: {F['a4']['evidence_class']}."]
    return out


def cell(x):
    """A matrix cell: a number to five figures, text as it is."""
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return str(x)
    return f"{x:,.0f}" if abs(x) >= 1e4 else f"{x:.5g}"


def matrix_lines():
    """The compliance matrix on r1 as recorded by action A-5."""
    a5 = load("a5")
    out = ["### Compliance matrix on r1 (action A-5)", "",
           f"Record {tick('a5')} (commit `{a5['inputs']['commit'][:7]}`, clean tree: {not a5['inputs']['git_dirty']}): {len(a5['rows'])} rows, "
           + ", ".join(f"{n} {k}" for k, n in a5["counts"].items()) + f"; blank cells: {len(a5['blank_cells'])}; requirements R1 to R19 without a row: "
           + (", ".join(a5["requirements_missing"]) or "none") + ". The first rows are Stage 1's table above with P1's margin and step; then the rows P1 adds "
           "(R3, the robust halves of R5 and R7, R11); then the numbers preliminary design has for R8, R9, R13 and R18, each with the verdict its own record carries. "
           "Failed: " + ("; ".join(a5["failed"]) or "none") + ". Not run: " + ("; ".join(a5["not_run"]) or "none") + ".", "",
           "| Req. | Requirement | Units | r1 value | Limit | Margin | Verdict | Evidence class |", "|---|---|---|---|---|---|---|---|"]
    out += [f"| {r['requirement_id']} | {r['requirement']} | {r['units']} | {cell(r['value'])} | {cell(r['limit'])} | {cell(r['margin'])} | "
            f"{r['verdict']} | {r['evidence_class']} |" for r in a5["rows"]]
    return out


def actions():
    """The independent review's actions A-1 to A-8: (id, what, state, record or reason)."""
    F = facts()
    a5 = load("a5")
    v = F["held"]
    sm = lambda x: f"{f(x['static_margin']['full'], '.4f')} / {f(x['static_margin']['empty'], '.4f')}"
    pt = pytest_record(PYTEST_ACTIONS)
    ruled = outcome()                              # None until the owner has ruled at Gate C
    return [
        ("A-1", "Rule on F-1; first one recorded run of gate 4's own inside test at exactly the required clearance on r1",
         "**the run: closed. The ruling: open, the owner's (GC-1)**" if ruled is None else "**closed: the run, and the owner's ruling PD-31**",
         f"{tick('a1')}: inside at exactly {f(F['clearance_required_in'], '.1f')} in for both main-wheel boxes: {json.dumps(F['a1']['all_inside_at_required'])}; "
         f"refined clearance {f(F['a1']['refined_clearance_in'], '.4f')} in; same loft as the re-run: {F['a1_same_loft']['verdict']}. "
         f"The overturn row stays a miss of {f(F['overturn_deg'] - F['overturn_limit_deg'], '.4f')} deg"),
        ("A-2", "Confirm or change PD-1 to PD-30 and answer O-1 to O-3", *(("**open: the owner's**", "not among the actions approved on 2026-11-30 (GC-10)") if ruled is None else
                                                                          ("**closed by the owner's ruling**", f"PD-35: PD-1 to PD-30 confirmed as amended; O-1 and O-3 answered (`{DECISIONS}` section 9)"))),
        ("A-3", "Decide whether CD0 gets a band", *(("**open: the owner's**", "not among the actions approved on 2026-11-30 (GC-2)") if ruled is None else
                                                   ("**closed by the owner's ruling**", f"PD-32: a band of +-10 % (`{DECISIONS}` section 9); the re-size that applies it is the section on the outcome"))),
        ("A-4", "Record the static margin by the independent neutral point at r1's recorded wing position, and say that P4's route re-places the wing",
         "**closed**", f"{tick('a4a6')} `cases.recorded_position.variants.fuselage_only`: {sm(v['fuselage_only'])}, R13 {v['fuselage_only']['R13_verdict']}. Sections 1 and 2"),
        ("A-5", "The compliance matrix on r1 with a margin and an evidence class per row, with R3 and R11", "**closed, with R3's procedure not run on r1**",
         f"{tick('a5')}: {len(a5['rows'])} rows, {len(a5['blank_cells'])} blank cells, {len(a5['failed'])} failed as recorded. Section 2"),
        ("A-6", "Record the forward sponsons' term in the neutral point; state the sensor masking and the missing yaw check as accepted limits",
         "**the pitch term: closed. The masking and the yaw check: not run; accepting them as limits is the owner's (GC-9)**" if ruled is None else
         "**the pitch term: closed. The masking and the yaw check: not run, and carried as named open risks by the owner's ruling PD-34**",
         f"{tick('a4a6')}: with the term {sm(v['with_sponsons_3_7'])} by (3.7), {sm(v['with_sponsons_3_7_and_3_10'])} by (3.7) and (3.10), "
         f"R13 {v['with_sponsons_3_7']['R13_verdict']} and {v['with_sponsons_3_7_and_3_10']['R13_verdict']}; `not_run` gives the two reasons"),
        ("A-7", "Open Raymer p. 368-369 and confirm the two rows of Table 14.4 (F-2)", *(("**open**", "not among the actions approved on 2026-11-30 (GC-8)") if page_check() is None else
                                                                                         ("**closed**", f"{page_check()['closure']} (`{PAGE_CHECK}`, PD-35)"))),
        ("A-8", "Corrections E-1 to E-6", "**closed**",
         "E-1: the clearance wording (\"In short\", section 4). E-2: the wing position and the placement (sections 1, 2 and 4). E-3: the reach measured from "
         "the loft's wing (section 1). E-4: the lofted sponson beside Stage 1's box (section 1). E-5: "
         f"`{REQUIREMENT_R1}` written again by its generator from its unchanged record, and {tick('gatea')} made again with its notes written for r1. "
         "E-6: the four statements in \"In short\""),
        ("after", "A recorded test run after the actions", "**made**" if pt else "**not yet made**",
         (f"`{PYTEST_ACTIONS}`: at commit `{pt['commit'][:7]}`, {pt['passed']} passed, {pt['xfailed']} xfailed, {pt['failures']} failed, {pt['errors']} errors, "
          f"{pt['skipped']} skipped, exit {pt['exit']}") if pt else f"no record under `{PYTEST_ACTIONS}`"),
    ]


def action_lines():
    return ["| # | Action | State | Record or reason |", "|---|---|---|---|"] + [f"| {a} | {what} | {state} | {where} |" for a, what, state, where in actions()]


def review_block():
    return [f"- **P5, P7, P8, P9 and P9b were built on Opus 5.5, not on Fable**, under owner rulings PD-22, PD-25 and PD-28, while the "
            f"Fable usage limit was spent. Fable reviewed all five on 2026-11-30: `{REVIEW}`. Its verdict: r1 passes P9's four "
            "acceptance rows, no number in the r1 report disagrees with its record, no number changed, no blocking finding. "
            "Their own reports still carry the line \"Not yet Fable-reviewed\": they are generated from records made before the "
            "review and were left as generated (review F-13). This report is where the review is cited.",
            "- The review left four must-fix findings. F-4 (the r1 report named one comparison of gate 3) was fixed in the review. "
            "F-1, F-2 and F-3 are open and go to the owner as Gate C items GC-1, GC-8 and GC-9.",
            f"- The independent Gate C review of the same day (`{INDEPENDENT}`) recommends \"pass with actions\" and lists actions A-1 to A-8, "
            "findings N-1 to N-8 and report errors E-1 to E-6. Section 12 gives the state of each action."]


def package_lines():
    """One block per package P0 to P9 (with P4b and P9b): its record, report, who built it, its acceptance rows and
    verdicts as recorded. The packages ran on r0 (and r1 for the P9 re-run); the text is the same in every report."""
    W = []
    w = W.append
    for pid, title, key, rep, model in PACKAGES:
        rec = load(key)
        i = rec["inputs"]
        w(f"### {pid}: {title}")
        w("")
        w(f"Record {tick(key)} (commit `{i['commit'][:7]}`, clean tree: {not i['git_dirty']}); report `{rep}`. "
          + ("Built on Fable." if model == "Fable" else REVIEWED + "."))
        w("")
        w("| Row | What | Verdict |")
        w("|---|---|---|")
        for label, what, verdict in acceptance(key):
            w(f"| {label} | {what} | **{verdict}** |")
        w("")
        if pid == "P4":
            b = load("p4b")
            sel = b["selection"]
            w(f"**P4b: tail and aft-body layout trade** (follow-up to P4's failed rows; decision PD-21). Record {tick('p4b')} (commit "
              f"`{b['inputs']['commit'][:7]}`, clean tree: {not b['inputs']['git_dirty']}); report `docs/validation/2026-11-28_task12_pd_p4b.md`. "
              f"Built on Fable. It has a selection rule in place of acceptance rows: chosen **{b['chosen_label']}** ({sel['reason']}); "
              "failed the rule's first step: " + ("; ".join(f"{k} ({', '.join(v)})" for k, v in sel["failed_step_1"].items()) or "none")
              + f"; layouts that fly with the payload off without ballast: {len(sel['passing_payload_off_without_ballast'])}.")
            w("")
        if pid == "P6":
            w(f"Validation rows 3 and 5 failed, so the aircraft rows carry no verdict that can be used: the record says "
              f"`used_in_r1: {json.dumps(rec['used_in_r1'])}`. The take-off row was not computed "
              f"({next(a for a in rec['acceptance'] if a['group'] == 'aircraft' and a['row'] == 3)['error']}).")
            w("")
        if pid == "P9":
            w(f"The first attempt stopped at row 1 (PD-28). The cause recorded in {tick('p9_diagnose')} is the climb to 20,000 ft at the "
              "sizing's cliff corner with PD-27's uniformly scaled sponson. The review confirms the diagnosis within the model and adds that the "
              "size of the effect is set by the form-factor formula at a low fineness ratio (review section 3, F-5).")
            w("")
        if pid == "P9 re-run":
            st = load("study")
            ch = st["choice"]
            w(f"**P9b: where the main gear stows** (decision PD-29). Record {tick('study')} (commit `{st['inputs']['commit'][:7]}`, clean tree: "
              f"{not st['inputs']['git_dirty']}); report `docs/validation/2026-11-29_task12_pd_p9b.md`. " + REVIEWED
              + f". It has a criterion in place of acceptance rows: chosen **{ch['chosen']}** ({ch['reason']}); excluded: "
              + "; ".join(f"{k} ({', '.join(v)})" for k, v in ch["excluded"].items() if v) + ". c3 is among the eligible only "
              "\"at its limit\" (section 6, F-1).")
            w("")
    return W


def disposition_lines(D, first=7):
    """The two disposition tables (items 1 to 34, NR-1 to NR-23) from the words file, as sections `first` and the next."""
    W = []
    w = W.append
    for title, key, prefix, src in ((f"## {first}. Disposition of items 1 to 34 (Gate B report, section 8)", "items", "", "8"),
                                    (f"## {first + 1}. Disposition of NR-1 to NR-23 (Gate B report, section 9)", "not_run", "NR-", "9")):
        w(title)
        w("")
        counts = {}
        for it in D[key]:
            counts[it["class"]] = counts.get(it["class"], 0) + 1
        w(f"From `{DISPOSITIONS}`. " + ", ".join(f"{v} {k}" for k, v in counts.items()) + f" of {len(D[key])}. "
          "\"Closed\" means the item has a record; it does not mean the check passed, and the note says when it did not.")
        w("")
        w("| # | Item | Disposition | Under | Records | Note |")
        w("|---|---|---|---|---|---|")
        for it in D[key]:
            w(f"| {prefix}{it['id']} | {it['what']} | **{it['class']}** | {it['under']} | "
              + (", ".join(f"`{r}`" for r in it["records"]) or "-") + f" | {it['note'] or '-'} |")
        w("")
    return W


def report_text():
    F = facts()
    d0, d1 = F["d0"], F["d1"]
    D = dispositions()
    hh = F["hh"]
    rr, summ, comp = load("reruns"), load("summary"), load("compliance")
    acc = {a["row"]: a for a in summ["acceptance"]}
    W = []
    w = W.append
    w("# Task 12 preliminary design: report on the design r1 (package P10)")
    w("")
    w(f"Generated by `python -m prelim.p10_report report` from the records named in the text (section 11) and from `{DISPOSITIONS}`. "
      "Every number below is read from a committed record; the words on dispositions and on what each decision cost are that file's. "
      f"Spec: `{SPEC}`, package P10. Owner ruling PD-30 (`{DECISIONS}` section 9, 2026-11-30): P10 runs now, on r1 as recorded, "
      "and review finding F-1 goes to Gate C as a decision.")
    w("")
    w(f"**This report does not decide Gate C.** The brief for the gate, with its checklist and the decisions put to the owner, is `{GATEC}`.")
    w("")
    w(f"Generated again after the independent Gate C review of 2026-11-30 (`{INDEPENDENT}`), with the records of its actions A-1, A-4, A-5 and A-6 "
      "and its corrections E-1 to E-6. r1 is unchanged. Section 12 gives the state of each action.")
    w("")
    W.extend(outcome_lines())
    w("## In short")
    w("")
    w(f"- **r1 is the design at the end of preliminary design**: `{R1}`. W/S {f(d1['W_S'], 'g')}, A {f(d1['A'], 'g')}, one "
      f"{d1['engine']['fixed']} at {f(d1['bhp_sl'], 'g')} shp, take-off weight {f(d1['W0_lb'], ',.1f')} lb, span {f(d1['wing']['span'], '.2f')} ft, "
      f"sized for {f(load('r1_cell')['L_sized_h'], '.4f')} h of loiter. Against r0 it is {f(d1['W0_lb'] - d0['W0_lb'], ',.1f')} lb heavier, "
      f"its fuselage is {f(d1['fuselage']['extension_ft'], '.2f')} ft longer behind the engine with a shaft to the propeller, and its main gear "
      f"stows in two sponsons {f(d1['layout']['gear_track']['sponson_length_ft'], '.1f')} ft long.")
    w(f"- **P9's four acceptance rows pass on r1**: R5 guarantee horizon {f(hh['R5_guarantee'], '.4f')} and R7 horizon {f(hh['R7'], '.4f')} "
      f"(both at least 1); {len(acc[2]['value']['failed'])} of {acc[2]['value']['rows']} compliance rows fail "
      f"({acc[2]['value']['not_tested']} are not tested, by construction); r1 minus r0 is tabulated; step doubling moves W0 by "
      + " and ".join(f"{f(100 * v, '+.3f')} %" for v in acc[4]["value"].values()) + f". Record {tick('summary')}.")
    w(f"- **The guarantee is at its target, not above it.** r1 is sized to a guarantee horizon of 1.05 (ruling B-2b), so "
      f"{f(hh['R5_guarantee'], '.4f')} is the target met. With the parasite drag held 10 % higher, a labelled sensitivity and not an accepted band, "
      f"the R5 guarantee is **{f(F['cd0_plus']['R5_guarantee'], '.4f')}**, below 1 ({tick('cd0')}).")
    w(f"- **Two rows re-run on r1 are recorded as failed and are reported as failed**: P3's gate 4 at the main-wheel boxes and P4's overturn row. "
      f"The overturn angle is {f(F['overturn_deg'], '.4f')} deg against {f(F['overturn_limit_deg'], 'g')} deg: a computed angle, "
      f"{f(F['overturn_deg'] - F['overturn_limit_deg'], '.4f')} deg over. " + clearance_words(F) + " The chosen sponson was eligible in P9b only "
      "through its criterion's \"at its limit\" clause. Review finding F-1; by ruling PD-30 no fourth pass was made and the owner decides at Gate C (GC-1).")
    v5 = F["p6"][5]
    w(f"- **One package failed its validation**: P6, the blade-element propeller ({v5['n_inside']} of {v5['n_judged']} points). "
      "None of its numbers is used. There is still no independent check of the propeller.")
    w("- **P5, P7, P8, P9 and P9b were b" + REVIEWED[1:] + ". Section 6.")
    w(f"- **Not run**: the weight cost of P5's row 4 on r1; P3's gate 7 and row 10 on r1; a successful P6 validation; the SU2 polars; "
      "and the items of section 10.")
    w("- **What r1 is not.** It has no three-dimensional flow solution, no structure beyond the wing spar, no control law, and no maker's "
      "engine or propeller data (section 10).")
    w("")
    # ---- 1
    w("## 1. The aircraft of r1")
    w("")
    w(f"Records: r1 {tick('r1')} (ledger `{R1}ledger.yaml`, a copy of `data/task12/ledger_r1b.yaml`); r0 {tick('r0')}. Horizons: "
      f"{tick('robustness')} and {tick('r0_info')}. Static margin and ballast: {tick('reruns')}, {tick('a4a6')}, {tick('p4')}, {tick('p4b')}. "
      f"Lofted sponsons: {tick('reruns')} `p3.loft`, {tick('p3')} `loft.ellipsoids`.")
    w("")
    W.extend(aircraft_table(d0, d1, F))
    w("")
    w("What changed from r0 to r1, each a finding of a package applied through a ledger entry (PD-26), then one re-size:")
    w("")
    built = load("built")
    w("| Finding group, alone on r0 as built | W0 (lb) | hours on station on r0's fuel | CD0 at 20,000 ft |")
    w("|---|---|---|---|")
    w(f"| r0 as built | {f(built['r0_built']['W0_lb'], ',.1f')} | {f(built['r0_built']['hours_on_station'], '.3f')} | {f(built['r0_built']['CD0']['mission_altitude'], '.5f')} |")
    for g, o in built["one_at_a_time"].items():
        w(f"| {g} | {f(o['W0_lb'], ',.1f')} | {f(o['hours_on_station'], '.3f')} | {f(o['CD0']['mission_altitude'], '.5f')} |")
    w(f"| every group together (no re-size) | {f(built['r0_built_with_findings']['W0_lb'], ',.1f')} | {f(built['r0_built_with_findings']['hours_on_station'], '.3f')} | "
      f"{f(built['r0_built_with_findings']['CD0']['mission_altitude'], '.5f')} |")
    w("")
    w(f"Record {tick('built')}. The field-by-field table of r1 minus r0 ({acc[3]['value']['fields']} fields) is section 6 of "
      "`docs/validation/2026-11-29_task12_pd_p9_r1.md`.")
    w("")
    w("### The loft and its renders")
    w("")
    if (REPO / REC["loft"]).exists():
        lo = load("loft")
        w(f"r1's loft was built again for drawing by `python -m prelim.p10_report loft` (record {tick('loft')}, commit "
          f"`{lo['inputs']['commit'][:7]}`, clean tree: {not lo['inputs']['git_dirty']}, unchanged during the run: "
          f"{lo['inputs']['tree_unchanged_during_run']}) with the code the P9 re-run used. Coding check: its wetted areas per drag "
          f"component against the re-run's gate 3 ({tick('reruns')}), worst relative difference {f(lo['wetted_check']['worst_relative_difference'], '.1e')} "
          f"against {f(lo['wetted_check']['tolerance'], 'g')}: **{lo['wetted_check']['verdict']}**. The STL is `{OUT}loft/loft.stl` "
          f"({lo['stl']['bytes']:,} bytes). The pictures are made by code from that STL with matplotlib only (PD-2), each with a sidecar record "
          f"beside it in `{FIGURES}/`. They show **{RENDER_LABEL}**: no inlet, exhaust, doors, wing-body fairing or structure is drawn, and the "
          "propeller is a ring at its disc.")
        w("")
        stem = FIGURES.split("/")[-1]
        for name, cap in (("perspective", "Perspective, front left"), ("top", "Top view"), ("side", "Side view"), ("front", "Front view"),
                          ("arrangement", "Internal arrangement: the boxes of P3's gate 4 as re-run on r1")):
            w(f"![{cap}. r1 loft: {RENDER_LABEL}](figures/{stem}/{name}.png)")
            w("")
    else:
        w("The loft of r1 has not been drawn yet (no record of `python -m prelim.p10_report loft`).")
        w("")
    lf = rr["p3"]["loft"]
    w(f"On the loft ({tick('reruns')} `p3.loft`, arithmetic on its values): each sponson is an ellipsoid from {f(F['sponson_nose_ft'], '.2f')} ft "
      f"to {f(F['sponson_tail_ft'], '.2f')} ft from the nose, {f(F['sponson_y_ft'], '.2f')} ft off the centre line. The loft's wing is the record's: "
      f"its root leading edge is at {f(F['wing_le_loft_ft'], '.2f')} ft, so on the loft the sponsons reach "
      f"{f(F['wing_le_loft_ft'] - F['sponson_nose_ft'], '.2f')} ft ahead of it. (P4's route re-places the wing to {f(F['wing_le_ft'], '.2f')} ft; "
      "that layout is not the loft's, section 2.) "
      f"The sensor turret's box spans {f(F['turret_x_ft'][0], '.2f')} to {f(F['turret_x_ft'][1], '.2f')} ft on the centre line, so the sponson noses begin "
      f"{f(F['sponson_nose_ft'] - F['turret_x_ft'][1], '.1f')} ft behind it; the payload bay's centroid is at {f(F['payload_x_ft'], '.2f')} ft. "
      f"The propeller plane is at {f(lf['propeller_plane_x_ft'], '.2f')} ft. Review finding F-3 is about this (section 6). "
      "The arrangement drawing shows the main-gear boxes but not the sponsons' outline round them.")
    w("")
    # ---- 2
    w("## 2. Requirements on r1")
    w("")
    w(f"Stage 1's compliance table on r1 ({tick('compliance')}, `measurement/stage1_compliance.py`): "
      f"{sum(r['verdict'] == 'pass' for r in comp['rows'])} pass, {sum(r['verdict'] == 'fail' for r in comp['rows'])} fail, "
      f"{sum(r['verdict'] == 'not tested' for r in comp['rows'])} not tested (met by construction, or a note) of {len(comp['rows'])}. "
      "Its evidence class is Stage 1's own value: a row here shows what the sizing model says of its own design, not an independent check.")
    w("")
    w("| Requirement | Value | Limit | Verdict |")
    w("|---|---|---|---|")
    for r in comp["rows"]:
        w(f"| {r['requirement']} | {f(r['value'], '.5g') if r['value'] not in ('', None) else '-'} | {f(r['limit'], '.5g') if r['limit'] not in ('', None) else '-'} | {r['verdict']} |")
    w("")
    w("Beside that table, on r1:")
    w("")
    w(f"- **R5 and R7, robust half** ({tick('robustness')}, full info-gap study, seed {load('robustness')['inputs']['seed']}, "
      f"{load('robustness')['inputs']['n_samples']} samples): " + ", ".join(f"{k} {f(v, '.4f')}" for k, v in hh.items())
      + ". Evidence class: a robustness study of the same model.")
    w(f"- **R13 by P4's route** (Multhopp's fuselage term on the loft, partly independent of Stage 1; {tick('reruns')} `p4`): static margin "
      f"{f(F['sm']['full'], '.4f')} with full fuel and {f(F['sm']['empty'], '.4f')} with none, inside 0.05 to 0.15: "
      f"**{rr['p4']['rows']['row1_R13']}**. **That route re-places the wing**: it moves the root leading edge to {f(rr['p4']['x_le_p4_ft'], '.3f')} ft, "
      f"{f(-rr['p4']['wing_p4_minus_stage1_ft'], '.3f')} ft ahead of the {f(F['wing_le_loft_ft'], '.3f')} ft of r1's record and loft, until the mean of the "
      f"two margins is {f(0.5 * sum(F['a4']['R13_band']), '.2f')}, the middle of R13's band. So the mean is fixed by placement, and the row can fail only "
      "through the spread between full and empty. At the ends of the empty-weight band and with the gear down (reported, no verdict): "
      + "; ".join(f"{k.replace('_', ' ').replace('/', ', ')}: {f(v['sm_full'], '.4f')} / {f(v['sm_empty'], '.4f')}"
                  for k, v in rr["p4"]["row1"].items() if isinstance(v, dict) and "sm_full" in v and k != "gear_up/empty_weight_x1") + ".")
    W.extend(held_wing_lines(F))
    w(f"- **R9 with a second source and the negative manoeuvre** (P5 on r1, {tick('reruns')} `p5`): "
      + ", ".join(f"row {a['row']} {a['verdict']}" for a in rr["p5"]["acceptance"]) + f"; row 4 {rr['p5']['row4']['verdict']}.")
    w(f"- **R18** as an envelope-protection requirement on r1: `{REQUIREMENT_R1}` (section 4).")
    w("- **R3 and R11**, and a margin and an evidence class per row: the compliance matrix on r1 below (action A-5). P1's matrix on r0 is "
      f"{tick('p1')} `compliance`.")
    w("")
    W.extend(matrix_lines())
    w("")
    # ---- 3
    w("## 3. The packages: acceptance rows and verdicts")
    w("")
    w("Each verdict is read from the package's record. The row's numbers, tolerance and evidence class are in the package's own report. "
      "P0 to P8 were run on r0 (PD-7); what was repeated on r1 is section 4. A failed row is reported as failed.")
    w("")
    W.extend(package_lines())
    # ---- 4
    w("## 4. What was repeated on r1")
    w("")
    g = rr["p3"]["gates"]
    w(f"All from clean trees; records under `{P9B}`.")
    w("")
    w("| Check | Result on r1 | Record |")
    w("|---|---|---|")
    w("| P3's gates on r1's loft | " + ", ".join(f"gate {k} {g[k]['verdict']}" + (f" ({', '.join(g[k]['failing'])})" if k in ("3", "8") and g[k]["failing"] else "")
                                                for k in sorted(g, key=int))
      + f". Gate 3 as recorded compares the loft with Stage 1's (7.11)/(7.12) areas; against r1's own drag build-up, which takes the loft's areas, "
      f"it is **{g['3']['verdict_against_r1_build_up']}** (the comparison Gate C item C2 allows). Gate 4 fails only at the two main-wheel boxes. "
      + clearance_words(F) + f" Gate 8 (OpenVSP's wetted areas, within 2 %) fails on {', '.join(g['8']['failing'])}; at P3 on r0 it failed on "
      f"{', '.join(load('p3')['gates']['8']['failing'])}. The disagreement was not resolved | {tick('reruns')} `p3` |")
    w("| P4's route | " + ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in rr["p4"]["rows"].items())
      + f". The overturn row is {f(F['overturn_deg'], '.4f')} deg against {f(F['overturn_limit_deg'], 'g')}. Tail lift at rotation "
      f"{f(rr['p4']['rotation']['used_of_limit'], '.3f')} of its limit; nose-wheel load {f(rr['p4']['envelope']['payload_on']['nose_load_min'], '.3f')} to "
      f"{f(rr['p4']['envelope']['payload_on']['nose_load_max'], '.3f')} over the {rr['p4']['envelope']['payload_on']['loadings']} payload-on loadings. "
      f"These are for the wing and wheels as P4's route places them (root leading edge {f(rr['p4']['x_le_p4_ft'], '.3f')} ft, main wheels {f(rr['p4']['x_main_p4_ft'], '.3f')} ft), "
      f"not as r1's record and loft have them ({f(rr['p4']['x_le_stage1_ft'], '.3f')} ft and {f(rr['p4']['x_main_stage1_ft'], '.3f')} ft); "
      f"the static margin at the record's position is in section 2 (action A-4) | {tick('reruns')} `p4`, {tick('a4a6')} |")
    w("| P5's rows | " + ", ".join(f"row {a['row']} {a['verdict']}" for a in rr["p5"]["acceptance"])
      + f"; row 4 {rr['p5']['row4']['verdict']}: largest load factor at V_C or V_D {f(F['o2_n_r1'], '.3f')} with the second text's gust speeds, "
      f"{f(F['held_n_r1'], '.3f')} with the gust held at 30 ft/s; weight cost: {F['o2_cost_r1']} | {tick('reruns')} `p5` |")
    w("| P7's spar | " + ", ".join(f"row {a['row']} {a['verdict']}" for a in rr["p7"]["acceptance"])
      + f"; spar {f(rr['p7']['row5']['spar_lb'], '.2f')} lb, {f(100 * rr['p7']['row5']['share'], '.1f')} % of r1's wing weight | {tick('reruns')} `p7` |")
    p8 = load("p8_r1")
    w("| P8's requirement | " + ", ".join(f"row {a['row']} {a['verdict']}" for a in p8["acceptance"])
      + f". **EP-3, the allowed overspeed above V_C, is {f(F['ep3_kt'], '.1f')} kt on r1** (computed {f(F['ep3_full_kt'], '.3f')} kt, rounded down), "
      f"read from `{REQUIREMENT_R1}`. P8's first run gave {f(F['ep3_r0_kt'], '.1f')} kt on r0 and forecast {f(F['ep3_forecast_kt'], '.1f')} kt for r1 "
      f"with r0's wing and polar ({tick('p8')} `r1.ep3_excursion_kt`); that forecast is superseded and the value to quote for r1 is {f(F['ep3_kt'], '.1f')} kt "
      f"(review F-11) | {tick('p8_r1')} `ep3` |")
    vn, st3 = load("vn"), load("stage3")
    w(f"| Stage 1 compliance | section 2 | {tick('compliance')} |")
    w(f"| V-n check | worst relative reproduction error {f(vn['worst_relative_reproduction_error'], '.3g')} | {tick('vn')} |")
    w("| Stage 3 rows | " + ", ".join(f"{k} {v}" for k, v in st3["summary"].items()) + " (outside: "
      + ", ".join(f"{r['id']} {f(100 * r['deviation'], '+.1f')} %" for r in st3["rows"] if r["verdict"] == "outside")
      + "; at Gate B on the W/S 13, A 8 baseline: "
      + ", ".join(f"{r['id']} {f(100 * r['deviation'], '+.1f')} %" for r in load(GATE_B_PERF)["rows"] if r["verdict"] == "outside")
      + f", explained there under rulings G-2 and B-5) | {tick('stage3')}, `{GATE_B_PERF}` |")
    w(f"| Gate A's items A1 to A12 | values read on r1; the verdicts are left to the Gate C reviewer | {tick('gatea')} |")
    w("")
    w("Not repeated on r1: P1 (the Stage 1 package; its compliance matrix was made on r1 by action A-5, section 2), P2 (its section values are inputs of r1), P6 (failed its validation), P3's gate 7 and row 10, "
      "VSPAERO, and the weight cost of P5's row 4.")
    w("")
    # ---- 5
    w("## 5. Robustness and sensitivities of r1")
    w("")
    rob = load("robustness")
    ig = load("info_gap")
    w(f"Record {tick('robustness')} (commit `{rob['inputs']['commit'][:7]}`, {rob['inputs']['processes']} processes, seed {rob['inputs']['seed']}, "
      f"{rob['inputs']['n_samples']} samples) and {tick('info_gap')}: {ig['n_variables']} variables, {ig['n_act']} acting, the same exclusions "
      "as r0's study. No band was added or changed in preliminary design (PD-26), so the study varies what it varied on r0.")
    w("")
    w("| Horizon | r1 | r0 | r1 with CD0 x 1.1 | r1 with CD0 x 0.9 |")
    w("|---|---|---|---|---|")
    for k, v in hh.items():
        w(f"| {k} | {f(v, '.4f')} | {f(F['hh0'].get(k), '.4f')} | {f(F['cd0_plus'][k], '.4f')} | {f(F['cd0_minus'][k], '.4f')} |")
    w("")
    m = rob["modes"]
    sd = rob["step_doubling"]
    w(f"- Mode scans: endurance {f(m['endurance']['h_hat'], '.4f')}, cliff {f(m['cliff']['h_hat'], '.4f')} (binding: {m['binding_mode']}).")
    w("- Step doubling: " + "; ".join(f"{k.replace('_', ' ')} {f(v['W0_as_run_lb'], ',.2f')} to {f(v['W0_x2_lb'], ',.2f')} lb ({f(100 * v['W0_change_relative'], '+.3f')} %)"
                                        for k, v in sd.items() if isinstance(v, dict) and v.get("closed")) + ", against a limit of 0.5 %.")
    w(f"- The CD0 columns are a labelled sensitivity ({tick('cd0')}; PD-26 item 9): the parasite drag held 10 % higher or lower through the full "
      "study. They are not a band and are not applied. Gate B's item 14 stands: CD0 has no second route.")
    fp = load("built")["faired_peak"]
    w(f"- The faired peak of P2's lift curve (section C_L,max {fp['section_cl_max']:g}, read by eye) on r1 as built: W0 {f(fp['built']['W0_lb'], ',.1f')} lb, "
      f"{f(fp['built']['hours_on_station'], '.3f')} h on station, take-off {f(fp['built']['takeoff_ft'], ',.0f')} ft. A sensitivity ({tick('built')}).")
    w("")
    # ---- 6
    w("## 6. The review of 2026-11-30 and what it leaves open")
    w("")
    W.extend(review_block())
    w("")
    w("| Finding | What | State |")
    w("|---|---|---|")
    w(f"| F-1 | Candidate c3 was eligible only through the criterion's \"at its limit\" clause: on its last lightest design its fit clearance is "
      f"{f(load('study')['results']['c3_best_climbing']['lightest_8h']['fit']['clearance_in'], '.4f')} in and its overturn angle "
      f"{f(load('study')['results']['c3_best_climbing']['lightest_8h']['ground']['overturn_max_deg'], '.4f')} deg. r1 carries the same two misses "
      f"({f(F['clearance_in'], '.4f')} in, {f(F['overturn_deg'], '.4f')} deg). By the plain gates c1 would have been chosen "
      f"(climbing h {f(F['c1_h'], '.4f')} against {f(F['c3_h'], '.4f')}) | **open: GC-1.** Dated note on PD-29 made in PD-30. No fourth pass (PD-30). "
      "Action A-1 recorded the gate's own test at the required clearance on r1 (\"In short\" and section 12); it does not rule |")
    w("| F-2 | Raymer Table 14.4 (P7's material values) is not verified against the printed page | " + table_14_4_words("**open: GC-8**", "F-2, GC-8 and A-7") + " |")
    w("| F-3 | The forward sponsons: their term is not in P4's neutral point, their noses begin just behind the sensor turret and to each side of it, and "
      "directional stability is unchecked | the pitch term is recorded (action A-6, section 2) and R13's verdict does not change with it. "
      "The sensor masking and directional stability were not run: **open: GC-9** |")
    w("| F-4 | The r1 report said \"gate 3 pass\" without naming the comparison | fixed in the review (commit `ed0b7bd`) |")
    w(f"| F-5 | The sponson's drag gain rests on one empirical form-factor formula, Raymer (12.31), and r1 fails the guarantee with 10 % more parasite drag "
      f"({f(F['cd0_plus']['R5_guarantee'], '.4f')}) | owner information: GC-2 |")
    w("| F-6, F-7 | P7: the web's buckling formula is for an isotropic plate; Schrenk's arm on the run's stations | minor; the spar weight feeds nothing into r1. Listed in section 10 |")
    w(f"| F-8 | `airfoil_cl_max` moved to P2's measured {f(load('p2')['acceptance'][0]['value'], '.5f')} inside its unchanged band "
      f"{load('p2')['acceptance'][0]['band'][0]:g} to {load('p2')['acceptance'][0]['band'][1]:g}, so the downside the study explores shrank | owner information: GC-10 |")
    w("| F-9 | The banded sponson entries now multiply a gear-driven length | minor, conservative; noted |")
    w(f"| F-11 | P8's forecast of EP-3 on r1 differs from r1's own record | carried: this report quotes {f(F['ep3_kt'], '.1f')} kt from `{REQUIREMENT_R1}` |")
    w("| F-10, F-12, F-13, F-14 | notes on process (trial runs before recorded runs; CS-23 could not be opened again; the \"not yet reviewed\" lines; "
      "one commit message) | noted; nothing to do in P10 beyond citing the review |")
    w("")
    # ---- 7, 8
    W.extend(disposition_lines(D))
    # ---- 9
    w("## 9. Decisions PD-1 to PD-30 and what each cost in evidence")
    w("")
    w(f"PD-1 to PD-17 are in `{SPEC}` section 2; PD-18 to PD-30 in `{DECISIONS}` section 9. An assumption is the agent's and stands in for a "
      "ruling until the owner confirms or changes it at Gate C (item C13). \"Cost in evidence\" is what the work cannot show because the decision was taken.")
    w("")
    w("| Decision | Kind | What | Cost in evidence |")
    w("|---|---|---|---|")
    for x in D["decisions"]:
        w(f"| {x['id']} | {x['kind']} | {x['what']} | {x['cost']} |")
    w("")
    # ---- 10
    w("## 10. Not run, failed, and still not known")
    w("")
    w("### Not run or failed")
    w("")
    w("| What | State | Record |")
    w("|---|---|---|")
    for what, fact, where in not_run():
        w(f"| {what} | {fact} | {where} |")
    w("")
    w("### Still not known")
    w("")
    w("- **The flow.** No three-dimensional flow solution, no tunnel data (PD-1). The drag is a handbook build-up with no second route; "
      "the sponsons' drag rests on one form-factor formula and an interference factor (review F-5).")
    w("- **The propeller.** No maker's map, no validated blade-element model. Efficiency in climb, cruise and loiter is the App. L disk times a judged factor; "
      "static and low-speed thrust rest on the same judgement (items 3, 13, 15 to 17).")
    w("- **The engine.** No maker's part-power curve, altitude rating or relight envelope (G-6, R-f).")
    w("- **The structure.** Only the wing spar is sized, with typical material values and a judged knock-down, from a table " + ("not checked against its page (F-2). " if page_check() is None else "the owner checked against its page on " + page_check()["date"] + " (F-2 closed, PD-35). ")
      + "Nothing is known of the sponsons' structure, doors and retraction, of the shaft, its bearings and critical speed, or of the tail cone that carries the tails (PD-9, PD-21, PD-29).")
    w("- **Stability and control beyond static pitch.** No lateral-directional analysis, no dynamics, no control law (PD-11). "
      "The sponsons' pitch term is an estimate by Multhopp's method for nacelles, without the fuselage's cross-flow on them (action A-6); "
      "their effect in yaw and their masking of the sensor are unchecked (F-3).")
    w("- **The section at the loiter's Reynolds number.** The measured data stop above the stall Reynolds number at altitude, and the SU2 polars were not run (P2 finding 4, F-8).")
    w("- **The payload.** A weight at an assumed density (PD-12), and no field of regard is required of the sensor (R1 to R19 have no such clause).")
    w("- **Flight with the payload off.** It needs ballast and is an operating limit, not a sized case (PD-13; GC-5).")
    w("")
    # ---- 11
    w("## 11. Records and files")
    w("")
    w("| Key | Record |")
    w("|---|---|")
    for k, v in REC.items():
        w(f"| {k} | `{v}` |")
    w("")
    w(f"Words: `{DISPOSITIONS}`. Reviews: `{REVIEW}`, `{INDEPENDENT}`. Decisions: `{DECISIONS}` section 9. Generator: `prelim/p10_report.py`; "
      "test: `tests/task12_pd/test_p10_report.py`. The actions' runs: `prelim/gatec_actions.py`; test: `tests/task12_pd/test_gatec_actions.py`.")
    w("")
    w("## 12. Actions of the independent Gate C review")
    w("")
    w(f"Review: `{INDEPENDENT}`, section 1. The owner approved A-1 (its run), A-4, A-5, A-6 and A-8 on 2026-11-30. Each run started from a clean "
      "committed tree. No action changed r1, a gate's verdict or an earlier number.")
    w("")
    W.extend(action_lines())
    return "\n".join(W) + "\n"


# ---- the Gate C brief -----------------------------------------------------------------------------------------------
def checklist():
    """Gate C's items C1 to C14 (spec section 4): (id, item, answer, evidence). The answer is what the records support;
    'for the owner' marks what only he can answer."""
    F = facts()
    rr, comp, p8, p0 = load("reruns"), load("compliance"), load("p8_r1"), load("p0")
    g = rr["p3"]["gates"]
    hh = F["hh"]
    D = dispositions()
    rs = records_state()
    v5 = F["p6"][5]
    n_fail = sum(r["verdict"] == "fail" for r in comp["rows"])
    tank = g["4"]["tank"]
    bay = g["4"]["payload_bay"]
    d1 = F["d1"]
    C = []
    a5 = load("a5")
    held = F["held"]
    sm = lambda x: f"{f(x['static_margin']['full'], '.4f')} / {f(x['static_margin']['empty'], '.4f')}"
    C.append(("C1", "Every requirement R1 to R19 traces to a number in r1 with its margin and its evidence class.",
              "yes, with R3's procedure not run on r1" if not a5["blank_cells"] and not a5["requirements_missing"] else "no, in part",
              f"The compliance matrix on r1 (Gate C action A-5, {tick('a5')}; report section 2): {len(a5['rows'])} rows, each with its value, limit, margin and "
              f"evidence class; blank cells: {len(a5['blank_cells'])}; requirements without a row: {', '.join(a5['requirements_missing']) or 'none'}. "
              f"Stage 1's {len(comp['rows'])} rows on r1: {n_fail} fail ({tick('compliance')}). Rows that fail in the matrix, as their records have them: "
              + ("; ".join(a5["failed"]) or "none") + ". Not run on r1: R3's rubber-engine design (r1's ledger takes the integrated climb, which needs an engine table); "
              f"its row quotes P1's value on r0 ({tick('p1')}). R6 is not tested: the sources hold no altitude or relight limit for the engine (R-f)."))
    C.append(("C2", "The loft is watertight and passes its gates. The wetted areas agree with the drag build-up within tolerance, or the build-up was re-run with the loft's areas. "
              "The tanks hold the fuel, the bay holds the payload volume of PD-12, the engine and the retracted gear fit.", "no",
              f"Watertight: gate 1 {g['1']['verdict']}. Wetted areas: the build-up was re-run with the loft's areas (gate 3 against r1's build-up "
              f"{g['3']['verdict_against_r1_build_up']}; against Stage 1's areas {g['3']['verdict']}). Tanks: {f(tank['usable_ft3'], '.1f')} ft^3 usable against "
              f"{f(tank['needed_ft3'], '.1f')} ft^3 needed ({tank['verdict']}). Payload bay: {f(bay['bay_ft3'], '.2f')} ft^3 against {f(bay['needed_ft3'], '.2f')} ft^3 ({bay['verdict']}). "
              f"Engine box: {g['4']['boxes']['engine']['verdict']}. **Retracted main gear: gate 4 {g['4']['verdict']}**, the wheel boxes have {f(F['clearance_in'], '.4f')} in "
              f"of clearance against {f(F['clearance_required_in'], '.1f')} in as the gate records it, the lower end of a bracket to {f(F['a1']['gate_bracket_in'][1], '.4f')} in. "
              f"Gate C action A-1, the gate's own inside test at exactly {f(F['clearance_required_in'], '.1f')} in: both wheel boxes inside: "
              f"{json.dumps(F['a1']['all_inside_at_required'])}; refined clearance {f(F['a1']['refined_clearance_in'], '.4f')} in ({tick('a1')}). The recorded verdict stands "
              f"until the owner rules (GC-1). Gate 8 (OpenVSP) {g['8']['verdict']} on {', '.join(g['8']['failing'])}, unresolved since P3. "
              f"Gates 7 and 10 were not run on r1. {tick('reruns')} `p3`."))
    C.append(("C3", "The CG stays inside its envelope for every loading. R13 holds with a fuselage-inclusive neutral point from a route independent of (16.22), or the wing was moved and the check repeated.",
              "yes with the payload on; no with it off",
              f"Payload on: {rr['p4']['envelope']['payload_on']['outside_envelope']} of {rr['p4']['envelope']['payload_on']['loadings']} loadings outside. "
              f"Payload off without ballast: {F['off_outside']} of {F['off_loadings']} outside; with {f(F['ballast_r1'], '.0f')} lb of ballast at the payload station: "
              f"{rr['p4']['ballast']['with_that_ballast']['outside_envelope']} (GC-5). R13 by Multhopp's route, the wing placed by P4's rule: "
              f"{f(F['sm']['full'], '.4f')} / {f(F['sm']['empty'], '.4f')}, {rr['p4']['rows']['row1_R13']}; that route moves the wing {f(-rr['p4']['wing_p4_minus_stage1_ft'], '.3f')} ft "
              f"ahead of r1's record and loft, and the mean of the two margins is fixed by the placement. With the wing held at the record's position (action A-4): "
              f"{sm(held['fuselage_only'])}, {held['fuselage_only']['R13_verdict']}, {held['fuselage_only']['payload_on']['outside_envelope']} of "
              f"{held['fuselage_only']['payload_on']['loadings']} payload-on loadings outside. With the forward sponsons' term by Multhopp's method for nacelles (action A-6): "
              f"{sm(held['with_sponsons_3_7'])} by (3.7), {held['with_sponsons_3_7']['R13_verdict']}; {sm(held['with_sponsons_3_7_and_3_10'])} by (3.7) and (3.10), "
              f"{held['with_sponsons_3_7_and_3_10']['R13_verdict']}. Still open: the sensor masking and directional stability (GC-9). "
              f"{tick('reruns')} `p4`, {tick('a4a6')}."))
    C.append(("C4", "The V-n diagram includes the negative manoeuvre and a gust check by a second source. Under the ruled rule no point passes a limit. "
              "The second source's own gust speeds are reported with their weight cost.", "yes, with the weight cost on r0 only",
              f"P5 on r1: " + ", ".join(f"row {a['row']} {a['verdict']}" for a in rr["p5"]["acceptance"])
              + f". Second source's gust speeds: largest load factor {f(F['o2_n_r1'], '.3f')} on r1 ({f(F['o2_n_r0'], '.3f')} on r0); weight cost "
              f"{f(F['o2_W0_change'], '+,.1f')} lb of W0 on r0 ({tick('p5')} `row4`), {F['o2_cost_r1']} (GC-4)."))
    C.append(("C5", "The wing spar has a positive margin at ultimate load in every ruled case and fits the section.", "yes, on values not checked against their page" if page_check() is None else "yes",
              f"P7 on r1: " + ", ".join(f"row {a['row']} {a['verdict']}" for a in rr["p7"]["acceptance"])
              + f" ({tick('reruns')} `p7`). The governing case has zero margin by construction (PD-23). The material values are Table 14.4's as the library notes give them (GC-8)"
              + ("." if page_check() is None else f"; the owner checked them against the printed page on {page_check()['date']} and they match (`{PAGE_CHECK}`, PD-35).")))
    C.append(("C6", "The blade-element propeller passed its validation rows before it was used. The efficiencies agree within tolerance and the implied f is inside its band, "
              "or the band was changed and the robustness re-run.", "no",
              f"Validation row 5 failed: {v5['n_inside']} of {v5['n_judged']} points inside {f(v5['tolerance'], 'g')}; row 3 failed too. The model was therefore not used: "
              f"`used_in_r1: {json.dumps(load('p6')['used_in_r1'])}`. The f band was not changed. {tick('p6')}."))
    a2 = load("p2")["acceptance"]
    C.append(("C7", "The section is fixed, its maximum lift comes from measured data inside the ledger band, and the wing C_L,max in r1 is not above what that data supports.", "yes",
              f"NACA 4415 (PD-5). Section maximum {f(a2[0]['value'], '.5f')} from NACA Report 824, inside {a2[0]['band'][0]:g} to {a2[0]['band'][1]:g}; wing clean "
              f"{f(a2[1]['value'], '.6f')} by (12.15); r1's record has {f(d1['CL_max']['clean'], '.6f')}. Caveats: the data's lowest Reynolds number is above the loiter's "
              f"stall Reynolds number, and the band was not re-centred (GC-10). {tick('p2')}, {tick('r1')}."))
    C.append(("C8", "The engine table reaches 35,000 ft, no value is read above the table top, and the ceiling row has a verdict.", "yes",
              f"P0 rows 1, 3, 4: {', '.join(a['verdict'] for a in p0['acceptance'] if a['row'] in (1, 3, 4))} ({tick('p0')}). On r1: table top "
              f"{f(d1['performance'].get('engine_table_top_ft'), ',.0f')} ft, `service_ceiling_above_table_top` {json.dumps(d1['performance'].get('service_ceiling_above_table_top'))}, "
              f"service ceiling {f(d1['performance']['service_ceiling_ft'], ',.0f')} ft, R12 row pass ({tick('r1')}, {tick('compliance')})."))
    C.append(("C9", "The envelope-protection requirement has a number in every row, each from a record.", "yes",
              f"On r1: row 1 (no blank row) {p8['acceptance'][0]['verdict']}, row 2 ({p8['acceptance'][1]['n_numbers']} numbers equal their record and key) "
              f"{p8['acceptance'][1]['verdict']}. EP-3 {f(F['ep3_kt'], '.1f')} kt. `{REQUIREMENT_R1}`, {tick('p8_r1')}."))
    C.append(("C10", "Robustness on r1: R5 guarantee horizon and R7 horizon each at least 1, with every band changed in preliminary design acting.", "yes; no band was changed",
              f"R5 guarantee {f(hh['R5_guarantee'], '.4f')}, R7 {f(hh['R7'], '.4f')} ({tick('robustness')}). No band was added or changed (PD-26), so the clause on changed bands "
              f"has nothing to act on. With CD0 10 % higher (not a band) the guarantee is {f(F['cd0_plus']['R5_guarantee'], '.4f')} (GC-2)."))
    n_items = len(D["items"]) + len(D["not_run"])
    C.append(("C11", "Every item 1 to 34 and NR-1 to NR-23 has a disposition: closed with its record, carried under a named ruling, or out of scope under a named PD decision.", "yes",
              f"{n_items} dispositions in `{DISPOSITIONS}`, sections 7 and 8 of the report; a test checks that none is missing and that every record named exists. "
              "Two remarks: NR-17 and NR-19 are out of scope by the spec's section 2 list, which names no decision by number; and items 3, 13 and 15 to 17 "
              "are carried, not closed, because P6 failed."))
    C.append(("C12", "Every method added has a passing printed-value or closed-form test, or an explained failure. Every [Not lib] source is open, cited and recorded.", "yes, with two exceptions" if page_check() is None else "yes, with one exception",
              "The packages' tests are in `tests/task12_pd/` (the recorded run is under the entry criteria). P6's failure is explained in its report. "
              + ("Exceptions: Table 14.4 was not checked against its page (GC-8); and the review" if page_check() is None else
                 f"Table 14.4 was checked against its page by the owner on {page_check()['date']} (`{PAGE_CHECK}`). Exception: the review")
              + " could not open CS-23 Amendment 4 again (the host returned a challenge page), "
              "though its sha256 is recorded in P5's report (review F-12)."))
    C.append(("C13", "Decisions PD-1 to PD-17 are confirmed or changed by Éder, and the owner items of section 6 are answered.", "for the owner",
              f"Not yet: this is what the gate asks. PD-1 to PD-30 with what each cost: report section 9. O-1 (Colab) not started; O-2: GC-4; O-3: no maker's data supplied."))
    bad = [r["record"] for r in rs if r["git_dirty"] is not False or r["unchanged"] is False]
    C.append(("C14", "Every record carries its inputs, commit, dirty-tree flag, seed, versions and log.", "yes" if not bad else "no",
              f"{len(rs)} records under `runs/task12/pd/` carry a commit; {sum(r['git_dirty'] is False for r in rs)} started from a clean tree; "
              f"{sum(r['unchanged'] is True for r in rs)} state that the tree was unchanged at the end ({sum(r['unchanged'] is None for r in rs)} do not carry that field); "
              f"{sum(r['has_file_list'] for r in rs)} carry the dirty-file list, {sum(r['has_python'] for r in rs)} the Python version, {sum(r['has_seed'] for r in rs)} a seed entry "
              f"(the others draw no random numbers), {sum(r['has_log'] for r in rs)} have a log beside them. Counted by `prelim.p10_report.records_state`."
              + (f" Not clean: {', '.join(bad)}." if bad else "")))
    return C


def owner_items():
    """The decisions put to the owner: (id, title, lines)."""
    F = facts()
    rr = load("reruns")
    hh = F["hh"]
    study = load("study")["results"]
    p7 = load("p7")
    c3 = study["c3_best_climbing"]["lightest_8h"]
    last_tol = load("pass3")["comparison"]["sponson_length_factor"]["tolerance"]
    items = []
    items.append(("GC-1", "Review finding F-1: the two rows r1 misses by the convergence tolerance", [
        f"**What.** r1 fails P3's gate 4 at the main-wheel boxes ({f(F['clearance_in'], '.5f')} in of clearance against {f(F['clearance_required_in'], '.1f')} in) and P4's overturn row "
        f"({f(F['overturn_deg'], '.5f')} deg against {f(F['overturn_limit_deg'], 'g')} deg). Record {tick('reruns')}.",
        f"**Why.** The sponson length and the track are measured rules, and PD-26 stops the passes when a measured ratio is within {f(100 * last_tol, 'g')} % of the one used. On r1 the length factor used is "
        f"{f(F['length_used'], '.5f')} and the one measured on r1 itself {f(F['length_measured'], '.5f')}; the track factor used is {f(F['track_used'], '.5f')} and measured "
        f"{f(F['track_measured'], '.5f')} ({tick('pass3')} `comparison`). The design converged; the two gates have no tolerance of their own.",
        f"**The same in P9b.** The chosen candidate c3 fails the same two gates on its last lightest design ({f(c3['fit']['clearance_in'], '.5f')} in, {f(c3['ground']['overturn_max_deg'], '.5f')} deg) "
        f"and was eligible only through the criterion's \"at its limit\" clause. By the plain gates c1 would have been chosen: its lightest design climbs at corner C2 up to h "
        f"{f(F['c1_h'], '.4f')}, c3's up to {f(F['c3_h'], '.4f')} ({tick('study')}). The clause was in the code before the recorded run (review section 4). Dated note on PD-29: PD-30.",
        "**Action A-1 of the independent review (recorded).** " + clearance_words(F) + " The overturn row is different: its value is a computed angle, "
        f"{f(F['overturn_deg'] - F['overturn_limit_deg'], '.4f')} deg over the limit, and no run changes that.",
        "**Option (a): accept.** Rule that PD-26's convergence tolerance covers P3's gate 4 and P4's overturn row on r1. r1 stands as recorded. Gate C's pass criterion "
        "(\"inside its tolerance or explained and carried by a ruling\") is then met for these two rows by that ruling.",
        "**Option (b): a fourth pass.** Lift PD-26's limit of three passes for one pass with the length and track factor measured on r1. The review estimates the sponson grows by about 0.1 in "
        "(its arithmetic on the two factors, not a run). It needs a full re-record of r1: the sizing, the re-runs of P3, P4, P5, P7 and P8, the robustness study, the built and CD0 studies, "
        "the checks and both reports. The review puts that at several hours of compute.",
        "**The review's view.** It judges the clause reasonable engineering and the choice of c3 physically right, and asks for the ruling or the pass. It also proposes, for any future re-size, "
        "to size with the measured value plus the tolerance so that a converged design passes its own gate; that rule was not made.",
        f"**What A-1 adds to the options.** The independent review (`{INDEPENDENT}`, action A-1 and row D-1) advises option (a), with no fourth pass, after this run, "
        "and says of the run that it \"may close the fit row outright\". If the owner takes the run as closing the fit row, only the overturn row needs the "
        "tolerance ruling of option (a). That is the owner's to say; this document does not.",
        "**Until decided:** both rows stay reported as failed (PD-30)."]))
    items.append(("GC-2", "A band for CD0", [
        f"**What.** The robustness study has no band on the parasite drag. On r1 the R5 guarantee horizon is {f(hh['R5_guarantee'], '.4f')}; with the parasite drag held 10 % higher through the "
        f"full study it is **{f(F['cd0_plus']['R5_guarantee'], '.4f')}**, below 1 (R7 {f(F['cd0_plus']['R7'], '.4f')}); 10 % lower, {f(F['cd0_minus']['R5_guarantee'], '.4f')} "
        f"(R7 {f(F['cd0_minus']['R7'], '.4f')}). Record {tick('cd0')}. A labelled sensitivity, not a band.",
        "**Why it matters.** Gate B carried CD0 without a second route (item 14: the method cannot confirm Stage 1's value to within 10 %; G-3, B-5), and r1's sponson drag rests on one "
        "empirical form-factor formula (review F-5). r1 is sized to a horizon of 1.05, so it has no reserve for an uncertainty the study does not vary.",
        "**Options.** (a) No band: r1 stands, and the CD0 risk stays named and carried. (b) A band, whose width is the owner's choice: it is added to r1's ledger (P1 names "
        "`leakage_fraction` as its natural carrier) and r1 is re-sized with the same code (PD-26's override). A band reaching +10 % means a heavier r1; how much was not run.",
        "**Default the work proceeded on:** no band (PD-26)."]))
    props = five_proposals()
    items.append(("GC-3", "P1's five band proposals", [
        f"**What.** P1's audit found {len(unbanded())} ledger entries that need a band and have none. For {len(props)} of them it proposes a band from the entry's own source text "
        f"({tick('p1')} `ledger.audit`). None is applied: r1's study varies what r0's varied.",
        "| Entry | Value | Proposed band | Basis |", "|---|---|---|---|",
        *[f"| `{r['name']}` | {r['value']:g} | {r['proposed_band'][0]:g} to {r['proposed_band'][1]:g} | {r['basis']} |" for r in props],
        "**Options.** Accept all, some or none. An accepted band enters r1's ledger and r1 is re-sized (PD-26's override). Each proposed band has the ledger value at one end, "
        "so each moves the entry one way only. The other "
        + f"{len(unbanded()) - len(props)} entries have no proposal ({', '.join('`' + r['name'] + '`' for r in unbanded() if not r.get('proposed_band'))}); "
        "`leakage_fraction` is GC-2.",
        "**Default the work proceeded on:** none applied."]))
    items.append(("GC-4", "Owner item O-2: the gust rule", [
        f"**What.** Under the ruled rule (B-4, B-9d, PD-8: 30 ft/s to V_C falling to 15 ft/s at V_D) no point passes a limit on r1 (P5 row 3 pass). With the second text's gust speeds "
        f"(CS-23 Amendment 4: 50 ft/s at V_C, 25 ft/s at V_D) the largest load factor at V_C or V_D is {f(F['o2_n_r1'], '.3f')} on r1 against the limit of 3.8 "
        f"({f(F['o2_n_r0'], '.3f')} on r0). With the ruled formula and the gust held at 30 ft/s above V_C it is {f(F['held_n_r1'], '.3f')} ({f(F['held_n_r0'], '.3f')} on r0). "
        f"Records {tick('reruns')} `p5.row4`, {tick('p5')} `row4`.",
        f"**Weight cost.** On r0, Stage 1 with the positive limit raised to cover the second text's speeds: **W0 {f(F['o2_W0_change'], '+,.1f')} lb**; to cover the held gust: "
        f"{f(F['held_W0_change'], '+,.1f')} lb. Stage 1 has no negative-load sizing, so the negative values carry no weight cost in it. **On r1 the weight cost was not run** "
        f"(`{F['o2_cost_r1']}`).",
        "**Options.** (a) Keep the ruled rule: r1 stands, and the envelope protection carries the speed side (P8). (b) Adopt the higher gust speeds as the rule: a re-size (PD-8's override), "
        "with the weight cost to be run on r1; a lower aspect ratio would then be worth the study PD-4 names.",
        "**Default the work proceeded on:** the ruled rule (PD-8)."]))
    items.append(("GC-5", "The ballast operating limit for flight with the payload off", [
        f"**What.** With the payload off and no ballast, {F['off_outside']} of {F['off_loadings']} loadings of r1 are aft of the envelope. With **{f(F['ballast_r1'], '.0f')} lb** of ballast at "
        f"the payload station every loading is inside ({tick('reruns')} `p4.ballast`; {f(F['ballast_r0'], '.0f')} lb on PD-21's layout at r0's sizes, {tick('p4b')}). "
        "P4b found that no tail and aft-body layout flies payload-off without ballast.",
        "**Options.** (a) Accept it as an operating limit: the aircraft does not fly without the payload or its weight in ballast (PD-13). (b) Require payload-off flight without ballast: "
        "a change of layout and a re-size, not studied beyond P4b's finding that moving the main wheels does not cure it.",
        "**Default the work proceeded on:** an operating limit (PD-13), stated in the envelope-protection requirement."]))
    items.append(("GC-6", "The shaft", [
        f"**What.** PD-21 lengthens the aft fuselage so that the tails clear the propeller disc; on r1 the extension is {f(F['extension_ft'], '.3f')} ft and the engine, which stays at its station, "
        f"drives the propeller through a shaft. Its weight is **assumed**: {f(F['shaft']['value'], 'g')} lb/ft, band {f(F['shaft']['band'][0], 'g')} to {f(F['shaft']['band'][1], 'g')} lb/ft, "
        f"for which no library or open number was found; {f(F['shaft_lb'], '.1f')} lb in r1 ({tick('r1')} `fuselage`; {tick('p4b')} `shaft_lb_per_ft`). "
        "P4b repeated its trade at both band ends and the choice did not change. The band is not in r1's robustness study (PD-26).",
        "**Not designed:** the shaft, its bearings and supports, its critical speed, the tail cone that carries the tails round it.",
        "**Options.** (a) Accept the assumption for preliminary design and carry the shaft as a named risk. (b) Ask for a shaft design (a new package: sizing, bearings, critical speed) "
        "before the design is taken further. (c) Supply a maker's or measured weight, which replaces the assumption (PD-21's override).",
        "**Default the work proceeded on:** the assumed weight."]))
    fx = study["b_fixed_faired"]["lightest_8h"]
    items.append(("GC-7", "Whether to relax R8 and PD-3 to allow a fixed faired gear", [
        f"**What.** In the P9b study the fixed main gear with closed wheel fairings climbs best at the corner that failed P9: its lightest design (Stage 1 at 8 h) climbs up to h "
        f"{f(F['fixed_h'], '.3f')}, the upper end of the scan, against c3's {f(F['c3_h'], '.4f')}, and weighs {f(fx['W0_lb'], ',.1f')} lb against {f(F['c3_W0'], ',.1f')} lb "
        f"({tick('study')}). It was excluded because R8 asks for a retractable tricycle gear and PD-3 freezes that configuration.",
        "**What is not known.** No r1 was sized with the fixed gear, so its robust weight, its horizons and its drag in cruise at r1's sizes are not recorded. Its drag is Raymer's Table 12.5 "
        "faired-wheel value with an interference factor.",
        "**Options.** (a) Keep R8 and PD-3: r1 stands with its sponsons, and GC-1 and GC-9 apply. (b) Relax R8: a change of configuration, so a return to the sizing with the same code "
        "(P9b's candidate b), a new r1 and every check on it again. It would also remove the forward sponsons that GC-9 is about.",
        "**Default the work proceeded on:** retractable gear in sponsons (R8, PD-3)."]))
    items.append(("GC-8", "Review finding F-2: Raymer Table 14.4 against the printed page", [
        "**What.** P7's material values (density and the strengths and moduli of the 0 deg and +-45 deg high-strength graphite/epoxy rows, `data/task12/pd_p7_choices.yaml`) were taken from the "
        "library's chapter notes. Neither P7, the review nor this session could open pages 368 and 369 of the book: the source PDF is not in the container and the Drive connector refuses "
        "a file of its size (tried again in this session, with the same result). The notes say the continuation columns on p. 369 are matched to p. 368 by row order, which is where a row could have slipped.",
        f"**What depends on it.** P7's rows 4 (fit) and 5 (weight). The spar is {f(rr['p7']['row5']['spar_lb'], '.2f')} lb on r1 "
        f"({f(p7['band_ends']['knock_down']['0.65']['spar_lb'], '.1f')} to {f(p7['band_ends']['knock_down']['0.35']['spar_lb'], '.1f')} lb over the knock-down band on r0; "
        f"{tick('p7')} `band_ends`). **P7 feeds nothing into r1**, so no number of r1 can change.",
        "**Asked of the owner.** Open the book at Table 14.4 and confirm the two rows, or let a session that has the PDF do it. Until then P7's report keeps its \"page check open\" paragraph."
        + ("" if page_check() is None else f" **Done:** " + table_14_4_words("", "F-2, GC-8 and A-7") + ". P7's report now carries the check beside that paragraph.")]))
    items.append(("GC-9", "Review finding F-3: three checks missing on the forward sponsons", [
        f"**What.** r1's sponsons run from {f(F['sponson_nose_ft'], '.2f')} ft to {f(F['sponson_tail_ft'], '.2f')} ft from the nose, {f(F['sponson_y_ft'], '.2f')} ft off the centre line; "
        f"the root leading edge of the loft's wing is at {f(F['wing_le_loft_ft'], '.2f')} ft (the sponsons reach {f(F['wing_le_loft_ft'] - F['sponson_nose_ft'], '.2f')} ft "
        f"ahead of it; P4's route re-places the wing to {f(F['wing_le_ft'], '.2f')} ft), the sensor turret's box spans {f(F['turret_x_ft'][0], '.2f')} to {f(F['turret_x_ft'][1], '.2f')} ft "
        f"and the payload bay's centroid is at {f(F['payload_x_ft'], '.2f')} ft (arithmetic on {tick('reruns')} `p3.loft`, `p3.gates.4`, `p4`). "
        "Of three consequences one now has a recorded estimate and two have no check:",
        f"1. **Pitch (recorded, action A-6).** A body ahead of the wing is destabilising. P4's Multhopp integral covers the fuselage only. The sponsons' term was added by the "
        f"same report's method for nacelles ({tick('a4a6')}). With the wing at r1's recorded position the static margin full / empty is "
        f"{f(F['held']['fuselage_only']['static_margin']['full'], '.4f')} / {f(F['held']['fuselage_only']['static_margin']['empty'], '.4f')} without the term, "
        f"{f(F['held']['with_sponsons_3_7']['static_margin']['full'], '.4f')} / {f(F['held']['with_sponsons_3_7']['static_margin']['empty'], '.4f')} with (3.7) and "
        f"{f(F['held']['with_sponsons_3_7_and_3_10']['static_margin']['full'], '.4f')} / {f(F['held']['with_sponsons_3_7_and_3_10']['static_margin']['empty'], '.4f')} with (3.7) "
        f"and the order-of-magnitude wing term (3.10); on P4's route {f(F['route']['with_sponsons_3_7_and_3_10']['static_margin']['full'], '.4f')} / "
        f"{f(F['route']['with_sponsons_3_7_and_3_10']['static_margin']['empty'], '.4f')} with both. R13's verdict is "
        f"{F['held']['with_sponsons_3_7_and_3_10']['R13_verdict']} in each case (band 0.05 to 0.15). Not in the estimate: the increase of the sponsons' moment by the "
        "fuselage's cross-flow, which the report names without a factor. The payload-off ballast by P4b's rule rises with the term: "
        f"{f(F['route']['fuselage_only']['ballast']['ballast_every_loading_lb'], '.0f')} lb without it, "
        f"{f(F['route']['with_sponsons_3_7']['ballast']['ballast_every_loading_lb'], '.0f')} lb and "
        f"{f(F['route']['with_sponsons_3_7_and_3_10']['ballast']['ballast_every_loading_lb'], '.0f')} lb with it on P4's route (GC-5's number is the first).",
        f"2. **The sensor.** The sponson noses begin {f(F['sponson_nose_ft'] - F['turret_x_ft'][1], '.1f')} ft behind the turret's box and {f(F['sponson_y_ft'], '.1f')} ft out on each side "
        "(the review says \"at the sensor turret's station\"; the record puts them just behind it). They will mask part of the turret's view to the side and rear. "
        "How much was not computed. R1 to R19 state no field of regard.",
        "3. **Yaw.** Side area ahead of the centre of gravity reduces directional stability. PD-11 excludes lateral-directional analysis; nothing was computed.",
        "**Also noted by the review:** the sponson's weight is a fairing's weight per area, and a pod this far ahead of the wing that also takes landing loads will weigh more.",
        "**Options.** (a) Accept the sponsons with the pitch term as estimated and the other two points stated as open. (b) Ask for more on the pitch term "
        "(the fuselage's cross-flow on the sponsons has no factor in the source), or for the ballast of EP-9 to be restated with the term. "
        "(c) Ask for a shorter sponson: the review notes that shapes over a range of lengths climb almost equally in the P9b table, so a shorter one would cost little in the criterion; "
        "that is a new choice under PD-29 and a re-record. (d) GC-7's fixed gear removes the question.",
        "**Default the work proceeded on:** none; the finding is of 2026-11-30. EP-9 and GC-5 keep the ballast of the re-run."]))
    a2 = load("p2")["acceptance"][0]
    items.append(("GC-10", "Confirm or change the decisions, and the remaining owner items (checklist C13)", [
        f"**PD-1 to PD-30.** PD-22, PD-25, PD-28 and PD-30 are the owner's own rulings. The others are the agent's assumptions and stand in for rulings until confirmed or changed: "
        f"`{SPEC}` section 2 and `{DECISIONS}` section 9; what each cost in evidence is section 9 of the report.",
        "**O-1.** The Colab notebook for the 2D SU2 polars was not started; P2 closed on measured data. Start it, or leave the polars not run.",
        "**O-3.** No maker's part-power engine curve or propeller map was supplied. With P6 failed, a propeller map is the only route left in sight to an independent propeller check.",
        f"**Review F-8, the `airfoil_cl_max` band.** The entry moved to P2's measured {f(a2['value'], '.5f')} inside its unchanged band {a2['band'][0]:g} to {a2['band'][1]:g}, so the downside "
        "the study explores is smaller than it was, while P2 says the stall Reynolds number at altitude is below the lowest measured set. Confirm the band or re-centre it "
        "(a re-centred band is a re-size)."]))
    return items


def gatec_text():
    F = facts()
    hh = F["hh"]
    pt = pytest_record()
    rs = records_state()
    summ = load("summary")
    W = []
    w = W.append
    w("# Gate C: preliminary design review of the Task 12 design r1. Brief, checklist and the decisions for the owner")
    w("")
    w(f"Generated by `python -m prelim.p10_report gatec` on the records named in the text; every number is read from a committed record. "
      f"Spec: `{SPEC}` section 4. Report: `{REPORT}`. Owner ruling PD-30 (2026-11-30): \"Run P10 now with F-1 as a Gate C item.\"")
    w("")
    w("**What this document is, and is not.** It is the Gate C brief that package P10 owes: the entry criteria, the checklist C1 to C14 answered from the records, "
      "and the decisions put to the owner. It was written by the session that wrote the report. **It is not the independent review the spec asks for** "
      "(a review agent given the report, the spec and the records, and not the working notes), and **it does not decide the gate: Éder does.** "
      "An independent reviewer can check each answer against the record named beside it.")
    w("")
    w(f"**Generated again after the independent review.** That review is `{INDEPENDENT}` (2026-11-30): it recommends \"pass with actions\" and lists actions A-1 to A-8. "
      "The owner approved A-1's run, A-4, A-5, A-6 and A-8; this brief now cites their records and carries the review's corrections. Section 8 gives the state of each action. "
      "The answers below are still the records', and the gate is still the owner's.")
    w("")
    W.extend(outcome_lines())
    w("## 1. In short")
    w("")
    w(f"- r1 (`{R1}`) passes P9's four acceptance rows: R5 guarantee horizon {f(hh['R5_guarantee'], '.4f')}, R7 {f(hh['R7'], '.4f')}, "
      f"{len(summ['acceptance'][1]['value']['failed'])} of {summ['acceptance'][1]['value']['rows']} compliance rows fail. The Fable review of 2026-11-30 confirms it (`{REVIEW}`).")
    C = checklist()
    w("- Checklist: " + "; ".join(f"{c[0]} {c[2]}" for c in C) + ".")
    w("- Against the pass criterion (section 4): it is **not met as r1 stands without owner decisions**. Two acceptance rows on r1 are recorded as failed and need "
      "a ruling or a fourth pass (GC-1); for one of them, the gear fit, action A-1's recorded run finds the required clearance met, and the owner rules whether that closes it. "
      "P6's validation failed and its package closed nothing. The robustness horizons are at least 1.")
    w("- Ten decisions are put to the owner (section 5). GC-1, GC-2, GC-4 and GC-7 can each change the aircraft.")
    w("- Of the independent review's actions, A-4, A-5, A-8, the run of A-1 and the pitch term of A-6 are closed with records; A-2, A-3, A-7 and the rulings are open (section 8).")
    w("")
    w("## 2. Entry criteria")
    w("")
    w("| Criterion | State | Evidence |")
    w("|---|---|---|")
    w(f"| P0 to P9 each have a record and a generated report | yes | report section 3: {len(PACKAGES)} packages, with P4b and P9b, each with its record and report; "
      f"{len(rs)} records under `runs/task12/pd/` carry a commit |")
    n_rows = sum(len(acceptance(k)) for _, _, k, _, _ in PACKAGES)
    w(f"| Every acceptance row has a verdict: pass, fail with its numbers, or not run with its reason | yes | {n_rows} rows in the packages' records, none blank (report section 3). "
      "The rows not run on r1 and the failed ones are in report section 10 |")
    after = pytest_record(PYTEST_ACTIONS)
    if after:
        w(f"| A recorded pytest report exists at the gate commit | yes | `{PYTEST_ACTIONS}`: `{after['command']}` at commit `{after['commit'][:7]}` from a clean tree "
          f"({after['tree_line']}): **{after['passed']} passed, {after['xfailed']} xfailed, {after['failures']} failed, {after['errors']} errors, {after['skipped']} skipped**, "
          "exit " + f"{after['exit']}. That commit holds the code of the Gate C actions, their records, the report, its generator and this document as generated before the run; "
          "the commits after it add only the test record, this document and the report generated again to cite it, and a status note in `handoff.md`. "
          + (f"The earlier run of P10 is `{PYTEST}` (commit `{pt['commit'][:7]}`: {pt['passed']} passed, {pt['xfailed']} xfailed, {pt['skipped']} skipped)" if pt else "") + " |")
    elif pt:
        w(f"| A recorded pytest report exists at the gate commit | yes, at P10's commit; not yet after the Gate C actions | `{PYTEST}`: `{pt['command']}` at commit `{pt['commit'][:7]}` from a clean tree ({pt['tree_line']}): "
          f"**{pt['passed']} passed, {pt['xfailed']} xfailed, {pt['failures']} failed, {pt['errors']} errors, {pt['skipped']} skipped**, exit {pt['exit']}. "
          "That commit holds the report and its generator; the commits after it add only the test record, this document and a status note in `handoff.md`."
          + (f" {pt['skipped']} test was skipped in that run: the one that reads this document, which did not exist yet" if pt["skipped"] else "") + " |")
    else:
        w(f"| A recorded pytest report exists at the gate commit | not yet | no record under `{PYTEST}` |")
    w("")
    w("**Reviewers.** The spec names an independent review agent and the owner. " + REVIEWED.replace("Built on", "P5, P7, P8, P9 and P9b were built on")
      + ". That review covers those five packages and r1's numbers; it is not a Gate C review of the whole. P0 to P4b and P6 were built on Fable. "
      f"The independent Gate C review, by a review agent given the report, the spec and the records, is `{INDEPENDENT}`.")
    w("")
    w("## 3. Checklist C1 to C14")
    w("")
    w("The spec asks for yes or no with evidence. Where the honest answer has two halves, both are given.")
    w("")
    w("| # | Item | Answer | Evidence |")
    w("|---|---|---|---|")
    for cid, item, answer, ev in C:
        w(f"| {cid} | {item} | **{answer}** | {ev} |")
    w("")
    w("## 4. Against the pass criterion")
    w("")
    w("Spec: \"Gate C passes when every requirement is met on r1 with its margin, every acceptance row of P0 to P9 is inside its tolerance or explained and carried by a ruling, "
      "the robustness horizons at R5 and R7 are at least 1 on r1, and the loft is the single source of the areas and volumes the analysis uses.\"")
    w("")
    rr = load("reruns")
    comp = load("compliance")
    w("| Clause | State on the records | What it waits for |")
    w("|---|---|---|")
    a5 = load("a5")
    w(f"| every requirement is met on r1 with its margin | {sum(r['verdict'] == 'fail' for r in comp['rows'])} of Stage 1's compliance rows fail; R13 holds by P4's neutral point on P4's route, "
      f"with the wing held at the record's position, and with the forward sponsons' term (C3); the margin per row is in the matrix on r1 ({len(a5['rows'])} rows, action A-5), "
      f"where {len(a5['failed'])} rows fail as their records have them: the gear fit as gate 4 records it and the overturn row | GC-1 for those two rows |")
    w(f"| every acceptance row inside its tolerance or explained and carried by a ruling | not all. On r1: P3 gate 4 and P4's overturn row are recorded as failed, with no ruling "
      f"(action A-1's run finds the gear fit's required clearance met; the overturn row is {f(F['overturn_deg'] - F['overturn_limit_deg'], '.4f')} deg over); "
      f"P3 gate 8 fails on the sponsons, unresolved. On r0: P3's and P4's failed rows are what r1 answers; P6's validation failed and is explained, its numbers unused; "
      "the first P9 failed and was answered by P9b under PD-28 | GC-1 (a ruling or a fourth pass). The owner may also want a word on gate 8 and on P6 |")
    w(f"| the robustness horizons at R5 and R7 are at least 1 on r1 | yes: {f(hh['R5_guarantee'], '.4f')} and {f(hh['R7'], '.4f')} | GC-2 if a CD0 band is wanted |")
    w(f"| the loft is the single source of the areas and volumes the analysis uses | for drag, yes: r1's build-up takes the loft's wetted areas (gate 3 against r1's build-up "
      f"{rr['p3']['gates']['3']['verdict_against_r1_build_up']}) and the tank volume is the loft's. For weights, no: they keep Stage 1's own areas by PD-26 item 3. "
      "And P4's route does not use the loft's wing and wheel stations: it re-places both (C3) | "
      "the owner's acceptance of PD-26 (GC-10) |")
    w("")
    w("**Outcomes the spec allows.** Pass: r1 with its loft is the design of record, and it is stated what it is not (no 3D flow solution, no structure beyond the spar, no control law, "
      "no maker's engine or propeller data). Pass with actions: closed and re-checked by the same reviewer. Fail: back to Stage 1 with the measured values, as in P9 "
      "(the full study of W/S 13, A 7, PD-4).")
    w("")
    w("## 5. Decisions put to the owner")
    w("")
    for gid, title, lines in owner_items():
        w(f"### {gid}. {title}")
        w("")
        for k, ln in enumerate(lines):
            w(ln)
            if not ln.startswith("|") or k + 1 == len(lines) or not lines[k + 1].startswith("|"):
                w("")                                          # a blank line after a paragraph and after a table
    w("## 6. Not run, failed, or not verified")
    w("")
    w("| What | State | Record |")
    w("|---|---|---|")
    for what, fact, where in not_run():
        w(f"| {what} | {fact} | {where} |")
    w("")
    w("## 7. What a pass would and would not mean")
    w("")
    w("r1 is a conceptual sizing carried one level down: a gated loft, measured section data, a second source for the gust, a neutral point with the fuselage in it, "
      "a spar sized from the bottom up, a stated envelope-protection requirement, and a robustness study at its target horizon. It is not a design with a flow solution, "
      "a structure, a propeller, a control law or maker's engine data, and three of its features (the forward sponsons, the shaft, the ballast) were introduced in this phase "
      "and are only partly checked. The report's section 10 lists what is still not known.")
    w("")
    w("## 8. Actions of the independent review")
    w("")
    w(f"`{INDEPENDENT}`, section 1. Each run started from a clean committed tree. No action changed r1, a gate's verdict or an earlier number.")
    w("")
    W.extend(action_lines())
    return "\n".join(W) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=("loft", "figures", "report", "gatec"))
    ap.add_argument("--out", default=OUT + "loft")
    a = ap.parse_args(argv)
    out = (REPO / a.out).resolve()
    if a.command == "loft":
        cmd_loft(out)
    elif a.command == "figures":
        cmd_figures(out, REPO / FIGURES)
    elif a.command == "report":
        (REPO / REPORT).write_text(report_text())
    else:
        (REPO / GATEC).write_text(gatec_text())


if __name__ == "__main__":
    main()
