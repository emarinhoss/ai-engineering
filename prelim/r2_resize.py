"""Preliminary design, the re-size after Gate C: the design of record r2 (owner rulings of 2026-11-30, decisions
PD-31 to PD-36 in docs/specs/00_decisions.md section 9).

    python -m prelim.r2_resize inputs --out runs/task12/pd/2026-11-30/r2/pass0     # r2's loft inputs measured on r1
    python -m prelim.r2_resize ledger --inputs runs/task12/pd/2026-11-30/r2/pass0/inputs.json   # data/task12/ledger_r2.yaml
    python -m prelim.r2_resize size --out runs/task12/pd/2026-11-30/r2/pass1       # r2 sized, its inputs measured again
    (then prelim/p9_study.py with --ledger data/task12/ledger_r2.yaml for the checks on r2)

What it does. r1 stays as recorded. r2 is sized by the route of the P9 re-run (prelim/p9_r1.size_cell, PD-26 item 7;
PD-29's stowage and measuring rule, prelim/p9b_gear.measure) with a ledger that carries the rulings:
  GC-1 (PD-31): the sponson length and the track are sized with the measured value plus PD-26's ratio tolerance, so
        a design that converged inside that tolerance holds its gear and its overturn angle outright;
  GC-2 (PD-32): `cd0_factor`, a multiplier on the parasite-drag build-up, 1 with a band of 0.9 to 1.1;
  GC-3, GC-6, F-8 (PD-33): P1's five bands, the shaft's 2 to 10 lb/ft, and the section maximum lift's band moved to
        its measured value with its old relative width;
  GC-9 (PD-34): the two sponsons' Multhopp (3.7) term in P4's neutral point (prelim/p4_methods.sponsons_moment).
The rulings' values are in data/task12/pd_r2_rulings.yaml. The first measurement (pass 0) is made on r1 itself.
Nothing is tuned: a failed row is written down as failed. Units: ft, lb unless a name says otherwise.
"""
import argparse
import re
import time
from pathlib import Path

import yaml

from conceptual import uav
from measurement import info_gap
from measurement import robust_sizing as rs
from prelim import p9_r1 as p9
from prelim import p9b_gear as gb

REPO = p9.REPO
RULINGS = REPO / "data/task12/pd_r2_rulings.yaml"
LEDGER_R2 = REPO / "data/task12/ledger_r2.yaml"
R1 = REPO / "runs/task12/pd/2026-11-29/p9b/pass3/r1/design_pusher.json"
REVIEW = "Built on Fable 5.2 under the owner's Gate C rulings of 2026-11-30 (PD-31 to PD-36)"
PAD = 1.0 + p9.TOL_RATIO                 # GC-1: measured value times this


def rulings():
    return yaml.safe_load(RULINGS.read_text())


def recentred_band(value, old_value, old_band):
    """F-8: a band about `value` with the relative width the old band had about the old value."""
    return [value * old_band[0] / old_value, value * old_band[1] / old_value]


def cl_max_band():
    """The section maximum lift's band in r2: r1's measured value, the Gate B band's relative width."""
    old = uav.load_ledger(p9.LEDGER_GATE_B)[1]["airfoil_cl_max"]
    new = uav.load_ledger(gb.LEDGER_R1B)[1]["airfoil_cl_max"]
    return recentred_band(float(new["value"]), float(old["value"]), [float(x) for x in old["band"]])


def set_band(text, name, band, note):
    """The ledger text with the band of one entry set (added, or replaced) and a note added to its source."""
    pat = re.compile(rf'^(\s*{name}:\s*\{{value: [^,]+, units: [^,]+, confidence: \w+, )(?:band: \[[^\]]*\], )?(source: ")(.*?)("\}}\s*)$',
                     re.MULTILINE)
    new, n = pat.subn(lambda g: f"{g.group(1)}band: [{band[0]!r}, {band[1]!r}], {g.group(2)}{g.group(3)}; {note}{g.group(4)}", text)
    if n != 1:
        raise ValueError(f"{name}: not found once in the ledger")
    return new


def padded(values, names):
    """GC-1: the measured values with the named ones multiplied by 1 + PD-26's ratio tolerance."""
    return dict(values, **{k: values[k] * PAD for k in names})


def ledger_r2_text(inputs_path):
    """data/task12/ledger_r2.yaml: r1's ledger as P9b writes it from a measurement record, then the rulings."""
    R = rulings()
    rec = p9.load(inputs_path)
    path = Path(inputs_path)
    where = str(path.relative_to(REPO)) if path.is_absolute() and path.is_relative_to(REPO) else str(path)
    text = gb.ledger_r1b_text(inputs_path)
    head_old = text.split("\n", 3)[:3]
    head = ("# r2 ledger of Task 12 preliminary design: r1's ledger (decisions PD-26, PD-29) with the owner's Gate C rulings of\n"
            "# 2026-11-30 (PD-31 to PD-36). Written by `python -m prelim.r2_resize ledger` from data/task12/ledger.yaml (the Gate B\n"
            f"# ledger, not edited), data/task12/pd_p9_findings.yaml, data/task12/pd_r2_rulings.yaml and the loft measurement {where}.\n"
            "# Do not edit by hand: tests/task12_pd/test_r2_resize.py writes it again and compares.")
    text = head + "\n" + text.split("\n", 3)[3]
    assert all(ln.startswith("#") for ln in head_old)
    for name in R["padded"]:                              # GC-1
        text = p9.change_value(text, name, float(rec["values"][name]) * PAD,
                               f"r2 (GC-1, PD-31): the measured {float(rec['values'][name])!r} times {PAD!r}, the measured value plus PD-26's ratio tolerance")
    for name, b in R["bands"].items():                    # GC-3, GC-6
        text = set_band(text, name, [float(x) for x in b["band"]], f"r2: band accepted by the owner at Gate C, {b['ruling']}; {b['basis']}")
    old = "which is not an owner-accepted band and is not acting here (no info-gap variable)"
    if text.count(old) != 1:
        raise ValueError("the shaft entry's source text is not r1's")
    text = text.replace(old, "which the owner accepted at Gate C (GC-6) and which acts in r2 as an info-gap variable")
    text = set_band(text, "airfoil_cl_max", cl_max_band(),          # F-8
                    "r2 (F-8, PD-33): the band re-centred on the measured value with the Gate B band's relative width")
    text = text.replace("the band is unchanged\"", "r1 kept the Gate B band; r2's band is the one of this line\"")
    c = R["cd0_factor"]
    lines = ["  # --- r2 (owner's Gate C rulings of 2026-11-30, PD-31 to PD-36) ---",
             f'  {"cd0_factor:":<24} {{value: {float(c["value"])!r}, units: "-", confidence: assumed, band: [{float(c["band"][0])!r}, {float(c["band"][1])!r}], '
             'source: "r2 (GC-2, PD-32): multiplier on the parasite-drag build-up of (12.24) (conceptual/uav._polar), nominal 1; its band is '
             'the CD0 band the owner ruled, +-10 %. Gate B could not confirm CD0 to better than this (G-3, B-5, item 14)"}',
             f'  {"sponson_pitch_term:":<24} {{value: {R["sponson_pitch_term"]}, units: "-", confidence: definition, '
             'source: "r2 (GC-9, PD-34): the two sponsons\' pure moment by Multhopp\'s (3.7) (NACA TM 1036, printed p. 12) is added to the '
             'fuselage term of P4\'s neutral point (prelim/p4_methods.sponsons_moment); fuselage_cm_alpha_factor carries it into Stage 1"}']
    return text.rstrip("\n") + "\n" + "\n".join(lines) + "\n"


def cmd_ledger(inputs_path):
    LEDGER_R2.write_text(ledger_r2_text(inputs_path))
    uav.load_ledger(LEDGER_R2)                       # the loader's checks (sources, bands of assumed entries)
    print(f"wrote {LEDGER_R2.relative_to(REPO)}")


def measure_on(d, L, A, rule, log):
    """PD-26 item 2 on one record: P4's route (with the sponsons' term if the ledger names it), then every
    loft-measured entry with the chosen stowage (prelim/p9b_gear.measure_inputs_b)."""
    route = p9.p4_route(d, L, A, L["fuselage_extension_ft"], log)
    log(f"P4's route: wing leading edge {route['layout']['x_le']:.4f} ft (Stage 1 {d['layout']['x_le']:.4f}), "
        f"extension needed {route['extension_needed_ft']:.4f} ft (used {L['fuselage_extension_ft']:.4f}), "
        f"bodies' moment slope over (16.22) {route['multhopp_over_16_22']:.4f}")
    values, detail = gb.measure_inputs_b(d, L, A, route["extension_needed_ft"], route["multhopp_over_16_22"], rule, log)
    return values, detail, {"x_le_ft": route["layout"]["x_le"], "x_main_ft": route["layout"]["x_main"],
                            "extension_needed_ft": route["extension_needed_ft"], "tail_rearmost_ft": route["tail_rearmost_ft"],
                            "multhopp_over_16_22": route["multhopp_over_16_22"],
                            "sponsons_moment": route["evaluation"]["neutral_point"].get("sponsons_moment")}


def compare(L, values, kinds, names):
    """PD-26 item 2 with GC-1's rule: each entry measured on the design against the measured value the design was
    sized from (for a padded entry: the ledger's value over 1 + tolerance), and, for a padded entry, whether the value
    it was sized with is at least the one measured on it (then its gate holds outright)."""
    from_measured = {k: L[k] / PAD if k in names else L[k] for k in kinds}
    rows, ok = p9.compare_inputs(from_measured, values, kinds)
    for k in names:
        rows[k].update(sized_with=L[k], sized_with_at_least_measured=L[k] >= values[k])
    return rows, ok


def cmd_inputs(out, log):
    """Pass 0: r2's loft inputs measured on r1, with r1's ledger and the sponsons' term of GC-9."""
    t0 = time.time()
    own, inputs = p9.start(out, "inputs")
    name, rule = gb.chosen()
    d, L = p9.load(R1), uav.load_ledger(R1.parent / "ledger.yaml")[0]
    L = dict(L, sponson_pitch_term=rulings()["sponson_pitch_term"])
    A = yaml.safe_load(p9.ARRANGEMENT.read_text())
    values, detail, route = measure_on(d, L, A, rule, log)
    res = {"inputs": dict(inputs, command="python -m prelim.r2_resize inputs", review=REVIEW, study=str(gb.STUDY.relative_to(REPO)),
                          study_sha256=p9.sha256(gb.STUDY), reference=str(R1.relative_to(REPO)), reference_sha256=p9.sha256(R1),
                          rulings=str(RULINGS.relative_to(REPO)), rulings_sha256=p9.sha256(RULINGS), seed=None,
                          seed_note="no random numbers are drawn"),
           "pass": 0, "reference": "r1 (the design of record before the re-size), its own ledger with sponson_pitch_term added",
           "chosen": name, "rule": rule, "values": values, "detail": detail, "p4_route": route}
    p9.finish(out, own, res, "inputs.json", t0)
    log(f"inputs written ({time.time() - t0:.0f} s)")


def cmd_size(out, log):
    """One pass: r2 sized with data/task12/ledger_r2.yaml (prelim/p9_r1.size_cell), then its loft inputs measured on
    the sized design and compared with those it was sized from."""
    t0 = time.time()
    own, inputs = p9.start(out, "size")
    rs.use_engine_as_is(True)
    p9.LEDGER_R1 = LEDGER_R2
    R = rulings()
    if R["target_h"] != p9.H_T:
        raise SystemExit("the ruled target h_T is not prelim/p9_r1.H_T")
    with p9.ledger_in_use(LEDGER_R2):
        res = {"inputs": dict(inputs, command="python -m prelim.r2_resize size", review=REVIEW,
                              ledger=str(LEDGER_R2.relative_to(REPO)), ledger_sha256=p9.sha256(LEDGER_R2),
                              rulings=str(RULINGS.relative_to(REPO)), rulings_sha256=p9.sha256(RULINGS),
                              seed=info_gap.SEED, n_samples=info_gap.N_SAMPLES), "sizing": p9.size_cell(out, log)}
        if res["sizing"]["design"] is not None:
            path = REPO / res["sizing"]["record"]
            path.parent.rename(out / "r2")                   # size_cell names its last folder r1; this design is r2
            path = out / "r2" / path.name
            res["sizing"]["record"] = str(path.relative_to(REPO))
            d, L = p9.load(path), uav.load_ledger(path.parent / "ledger.yaml")[0]
            A = yaml.safe_load(p9.ARRANGEMENT.read_text())
            _name, rule = gb.chosen()
            values, detail, route = measure_on(d, L, A, rule, log)
            kinds = gb.measured_kinds(rule)
            rows, ok = compare(L, values, kinds, R["padded"])
            res.update(values=values, detail=detail, comparison=rows, inputs_unchanged=ok, p4_route=route,
                       padded={"names": R["padded"], "factor": PAD,
                               "every_padded_value_at_least_measured": all(rows[k]["sized_with_at_least_measured"] for k in R["padded"])})
            log("inputs unchanged within tolerance" if ok else "inputs changed: " +
                ", ".join(k for k, r in rows.items() if not r["within"]))
            log("GC-1: " + "; ".join(f"{k} sized with {rows[k]['sized_with']:.5f}, measured on the design {rows[k]['measured']:.5f}"
                                     for k in R["padded"]))
    p9.finish(out, own, res, "pass.json", t0)
    log(f"pass written ({time.time() - t0:.0f} s)")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=("inputs", "ledger", "size"))
    ap.add_argument("--out")
    ap.add_argument("--inputs")
    a = ap.parse_args(argv)
    if a.command == "ledger":
        return cmd_ledger(REPO / a.inputs)
    out = (REPO / a.out).resolve()
    t0, lines = time.time(), []

    def log(msg, **_):
        lines.append(f"[{time.time() - t0:7.0f} s] {msg}")
        print(lines[-1], flush=True)
        if out.exists():
            (out / f"{a.command}.log").write_text("\n".join(lines) + "\n")
    {"inputs": lambda: cmd_inputs(out, log), "size": lambda: cmd_size(out, log)}[a.command]()


if __name__ == "__main__":
    main()
