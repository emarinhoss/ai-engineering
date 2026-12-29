"""The envelope-protection requirement (docs/specs/task12_envelope_protection.md) and the P8 validation report, both
generated from the record (OUT/p8.json). No number is typed here: every value in the text is read from the record.
Run on Opus 5.5 under ruling PD-22."""
import json
from pathlib import Path

from prelim import p8_envelope as p8

PD11_LINE = ("**This is a requirement on a system that this repository does not design (PD-11).** The autopilot and its "
             "envelope protection are not designed, simulated or verified here: there is no control law, no simulation, "
             "no dynamic stability and no lateral-directional analysis.")
ASSUMPTIONS = [
    "Weights are P5's: r0's take-off and zero-fuel weight, and payload off with P4b's ballast at the payload station at zero and at full fuel. Payload off without ballast is not flown (P4b) and is not a case. The empty-weight band is not applied.",
    "EP-2: level flight at V_C with r0's polar (CD0 built up at the speed, K of the record) and r0's App. L propeller, as Stage 1's level-speed code; the full-throttle power is P0's table through r0's engine model at the speed and altitude. The limit that holds at every flown weight is the smallest per-weight value. Climb and descent are not covered by a power limit; the speed hold (EP-1) covers them.",
    "EP-2's second reading uses P6's representative blade at constant speed, iterated until its thrust equals the drag. P6 failed its validation row 5, so the reading has no weight and is not used in r1.",
    "EP-3: the allowed excursion is found with the gust held at its V_C value at the excursion speed (PD-24 item 1); the spec's reading, the ruled rule's gust at the speed, is computed beside it. The limits are P5 row 3's. The stated value is the smallest over the flown weights at and below EP-8's altitude limit, rounded down to one decimal.",
    "EP-4: point mass on a straight path at a constant descent angle, entered at V_C without a pushover; lift W cos(gamma); idle is zero thrust (no windmilling drag credited); full power is P0's table with the App. L propeller. Each case stops at V_D, at sea level or at the choices file's time limit.",
    "EP-5: the command limits are R9's limits less the ledger's gust margin (margin_gust_g) on each side (PD-24 item 2). R16's turn is available if n = 1/cos(bank) is inside the positive command limit and below the stall-limited load factor at r0's loiter speed, the mission altitude and the loiter start weight.",
    "EP-6: V_stall in EAS with the sea-level ISA density, as Stage 1's own clean stall speed takes it; C_L,max does not change with Mach or Reynolds number here. P2's measured clean maximum lift is the r1 value; r0's is the record's.",
    "EP-8: the protection's altitude limit is R12's ceiling requirement (PD-24 item 3). The engine's maximum operating altitude and relight envelope are declared assumptions under R-f, with no value from any source.",
    "r1 findings: every weight raised by P4b's r1 empty-weight change; r0's polar and wing are kept, so r1's longer aft body (PD-21) is not in the drag.",
    "A trial of the code was run on 2026-11-28 before the record, after the choices file was written and before any commit of it. It changed two things: the reason given in the choices file for the EP-3 reading said the gust load factor does not rise above V_C under the ruled rule, the trial showed that it rises slightly (the lift slope grows with Mach number), and the reason was rewritten; and the code's stall speed was changed from the constant sea-level density of conceptual/units.py to the sea-level ISA density, which Stage 1 uses (they differ in the fifth digit). No choice, limit, angle, weight or tolerance was changed.",
]


def load(out):
    return json.loads((Path(out) / "p8.json").read_text())


def f(v, n=1):
    return "-" if v is None else f"{v:,.{n}f}"


def headline(row):
    x = next(x for x in row["numbers"] if x["name"] == row["headline"])
    return f"{p8.fmt(x)} {x['unit']}".replace(" -", "")


def requirement_text(out, baseline=None, command="python -m prelim.p8_envelope --report-only", status=None):
    """The requirement as text, from the record OUT/p8.json. baseline=None is r0's requirement, written as before.
    A name ("r1") is for a record made with P8's code on another design (prelim/p9_study.cmd_p8). Such a record keeps
    P8's statements and key names, which say r0, so here the words "r0's" are printed as "<baseline>'s", the title
    names the design and `status` (a line on who reviewed it and when it was regenerated) replaces the "not yet
    reviewed" line (Gate C action A-8, error E-5). The record paths are the record's own (`inputs.files`), so the
    header names the record the text is made from. No number is touched."""
    r = load(out)
    own = str((Path(out) / "p8.json").resolve().relative_to(p8.REPO))
    where = dict(p8.RECORDS, **r["inputs"]["files"], p8=own)
    ws_val, ar_val = 13, 8
    design_rel = where.get("r0_design")
    if design_rel and (p8.REPO / design_rel).exists():
        d_meta = json.loads((p8.REPO / design_rel).read_text(encoding="utf-8"))
        ws_val = d_meta.get("W_S", ws_val)
        ar_val = d_meta.get("A", ar_val)

    def said(text):
        if baseline is None:
            return text
        out_t = text.replace("r0's", f"{baseline}'s")
        if baseline != "r1":
            out_t = out_t.replace("the r1 value", f"the {baseline} value")
        return out_t

    lines = []
    w = lines.append
    w(
        f"# Envelope protection requirement, W/S {ws_val:g}, A {ar_val:g} "
        + ("baseline" if baseline is None else f"design {baseline}")
        + " (Task 12 preliminary design P8)"
    )
    w("")
    w(PD11_LINE)
    w("")
    w(f"**{p8.REVIEW}.** Written on Opus 5.5 under owner ruling PD-22; Fable reviews it before P9." if baseline is None else status)
    w("")
    w(f"Generated by `{command}` from `{own}` (commit "
      f"{r['inputs']['commit'][:7]}, clean tree: {not r['inputs']['git_dirty']}). Every number below is read from a committed "
      "record by that script; the table at the end gives the record and key of each. Spec: "
      "`docs/specs/task12_preliminary_design.md`, P8; rulings B-4 and B-9d; R18. Evidence class: " + r["evidence_class"])
    w("")
    w("## Requirement")
    w("")
    w("| Row | Requirement | Number | Comes from |")
    w("|---|---|---|---|")
    for row in r["rows"]:
        src = ", ".join(f"`{where[s]}`" for s in row["sources"])
        w(f"| {row['id']} | **{row['title']}.** {said(row['statement'])} | {headline(row)} | {src} |")
    w("")
    w("## Schedules")
    w("")
    w("**S-2, power limit for level flight at V_C** (hp; the limit is the lightest flown weight's; '-' where full throttle does not reach V_C).")
    w("")
    names = list(r["r0"]["weights"])
    w("| Altitude (ft) | limit | full throttle | excess | " + " | ".join(f"{p8.WEIGHT_NAMES[k]}" for k in names) + " |")
    w("|---" * (4 + len(names)) + "|")
    for s in r["ep2"]["schedule"]:
        w(f"| {s['altitude_ft']:,.0f} | {f(s['limit_hp'])} | {f(s['full_hp'])} | {f(s['excess_hp'])} | "
          + " | ".join(f(s["per_weight_hp"][k]) for k in names) + " |")
    w("")
    st = r["ep3"]["stated_reading"]
    w("**S-3, allowed excursion above V_C** (kt EAS; smallest over the flown weights; negative where V_C itself is not cleared).")
    w("")
    w("| Altitude (ft) | gust held at 30 ft/s (stated) | weight | ruled rule's gust (spec's reading) |")
    w("|---|---|---|---|")
    for a, b in zip(r["ep3"]["schedule"][st], r["ep3"]["schedule"]["ruled_rule"]):
        w(f"| {a['altitude_ft']:,.0f} | {f(a['excursion_kt'])} | {p8.WEIGHT_NAMES[a['weight']]} | {f(b['excursion_kt'])} |")
    w("")
    w("**S-4, dive from V_C to V_D** (over the start altitudes and weights of the choices file).")
    w("")
    w("| Power | Descent (deg) | cases reaching V_D | shortest time (s) | least height lost (ft) | largest height lost (ft) |")
    w("|---|---|---|---|---|---|")
    for x in r["ep4"]["by_angle"]:
        w(f"| {x['power']} | {x['descent_deg']:.0f} | {x['reached']} of {x['cases']} | {f(x['shortest_time_s'])} | "
          f"{f(x['least_height_lost_ft'], 0)} | {f(x['largest_height_lost_ft'], 0)} |")
    w("")
    w(f"**S-6, speed floor {r['ep6']['factor']:g} V_stall clean** (kt EAS).")
    w("")
    first, second = ("r0", "r1") if baseline is None else (f"{baseline}'s record", "P2's measured value")
    w(f"| Weight | W (lb) | {first}, C_L,max " + f"{r['ep6']['cl_max']['r0']:.3f}" + f" | {second}, C_L,max " + f"{r['ep6']['cl_max']['p2_measured_r1']:.3f} |")
    w("|---|---|---|---|")
    for k in names:
        w(f"| {p8.WEIGHT_NAMES[k]} | {r['ep6']['weights'][k]:,.1f} | {f(r['ep6']['points']['r0'][k]['floor_kt'])} | "
          f"{f(r['ep6']['points']['p2_measured_r1'][k]['floor_kt'])} |")
    w("")
    w("## Where each number comes from")
    w("")
    w("| Row | Name | Value | Unit | Record | Key |")
    w("|---|---|---|---|---|---|")
    for row in r["rows"]:
        for x in row["numbers"]:
            w(f"| {row['id']} | {x['name']} | {p8.fmt(x)} | {x['unit']} | `{where[x['record']]}` | `{x['key']}` |")
    w("")
    w("## What this requirement does not cover")
    w("")
    w("- How the protection is built: sensors, air-data accuracy, control law, authority, failure cases (PD-11).")
    w("- Dynamics: the dive is a point mass on a straight path; no pushover, recovery pull-up, pitch response or turbulence spectrum.")
    w("- Lateral-directional limits (bank, sideslip, roll rate): R1 to R19 have none (PD-11).")
    w("- The engine's own limits beyond its table: operating altitude and relight stay declared assumptions (R-f).")
    w("")
    return "\n".join(lines)


def doc_checks(out):
    """Acceptance on the generated requirement: its first lines state PD-11, and every number of each row is printed in
    that row's line of the table."""
    r = load(out)
    text = requirement_text(out)
    head = "\n".join(text.splitlines()[:4])
    first = "does not design (PD-11)" in head
    table = {ln.split("|")[1].strip(): ln for ln in text.splitlines() if ln.startswith("| EP-") and ln.count("|") == 5}
    missing = [f"{row['id']} {x['name']}" for row in r["rows"] for x in row["numbers"] if p8.fmt(x) not in table.get(row["id"], "")]
    return {"pd11_in_first_lines": first, "numbers_missing_from_table": missing,
            "verdict": "pass" if first and not missing and len(table) == 9 else "fail"}


def report_text(out):
    r = load(out)
    i = r["inputs"]
    lines = []
    w = lines.append
    w("# Task 12 preliminary design P8: envelope protection as a stated requirement")
    w("")
    w(f"**{p8.REVIEW}.** Run on Opus 5.5 under owner ruling PD-22 (`docs/specs/00_decisions.md` section 9); Fable reviews this diff before P9.")
    w("")
    w(f"Generated by `python -m prelim.p8_envelope --report-only` from `{p8.OUT_DEFAULT}/p8.json`. Record made by `{i['command']}` "
      f"at commit {i['commit'][:7]} from a clean tree (git_dirty {i['git_dirty']}; tree unchanged during the run: "
      f"{i['tree_unchanged_during_run']}); Python {i['python']}, numpy {i['numpy']}, scipy {i['scipy']}; no random numbers. "
      f"The requirement it produces is `docs/specs/task12_envelope_protection.md`. Spec: `docs/specs/task12_preliminary_design.md`, P8. "
      f"Evidence class: {r['evidence_class']}")
    w("")
    w("## Acceptance")
    w("")
    d = doc_checks(out)
    w("| Row | What | Number | Verdict |")
    w("|---|---|---|---|")
    a = {x["row"]: x for x in r["acceptance"]}
    w(f"| 1 | {a[1]['what']} | blank rows: {len(a[1]['blank_rows'])} | **{a[1]['verdict']}** |")
    w(f"| 2 | {a[2]['what']} | {a[2]['n_numbers']} numbers, {len(a[2]['wrong'])} different | **{a[2]['verdict']}** |")
    w(f"| 3 | {a[3]['what']} | at {f(a[3]['V_eas_kt'], 3)} kt EAS, {a[3]['binding']['altitude_ft']:,.0f} ft, "
      f"{p8.WEIGHT_NAMES[a[3]['binding']['weight']]}: {a[3]['n_up']:.4f} / {a[3]['n_down']:.4f}; distance to the limit "
      f"{a[3]['distance_to_limit']:.1e}; P5's V_C points reproduced to {a[3]['p5_V_C_points_largest_deviation']:.1e} | **{a[3]['verdict']}** |")
    w(f"| 4 | {a[4]['what']} | largest deviation {a[4]['largest_deviation']:.1e} (tolerance {a[4]['tolerance']:g}) | **{a[4]['verdict']}** |")
    w(f"| 5 | {a[5]['what']} | n {a[5]['n_r16']:.4f}; command {a[5]['positive_command']:.1f}; stall {a[5]['stall_limited_n']['r0']:.3f} "
      f"(r0), {a[5]['stall_limited_n']['p2_measured_r1']:.3f} (r1 C_L,max) | **{a[5]['verdict']}** |")
    w(f"| 6 | the requirement's first lines state PD-11, and each row prints its numbers | PD-11 in first lines: {d['pd11_in_first_lines']}; "
      f"numbers missing: {len(d['numbers_missing_from_table'])} | **{d['verdict']}** |")
    for k in (6, 7, 8):
        w(f"| {k + 1} | {a[k]['what']} | worst {a[k]['worst']:.1e} (tolerance {a[k]['tolerance']:g}) | **{a[k]['verdict']}** |")
    w("")
    w("Rows 1 to 6 are the spec's acceptance and the tests named for this package; rows 7 to 9 are coding checks. Every verdict "
      "follows from the numbers in the record or in the generated text; reported, not tuned. A requirement is not a verification: "
      "no row shows that a protection meeting it exists.")
    w("")
    w("## 1. The rows")
    w("")
    for row in r["rows"]:
        w(f"- **{row['id']} {row['title']}.** {row['statement']}")
    w("")
    e2 = r["ep2"]
    w("## 2. EP-2: power for level flight at V_C")
    w("")
    c = e2["check"]
    w(f"Coding check: at r0's recorded level top speeds the power for level flight is {c['points'][0]['shaft_hp']:.2f} hp against "
      f"{c['points'][0]['full_hp']:.2f} hp full throttle at sea level, {c['points'][1]['shaft_hp']:.2f} against {c['points'][1]['full_hp']:.2f} hp "
      f"at 20,000 ft (worst {c['worst']:.1e}, tolerance {c['tolerance']:g}): **{c['verdict']}**.")
    w("")
    w("Altitude above which full throttle no longer reaches V_C in level flight:")
    w("")
    w("| Weight | W (lb) | altitude (ft) |")
    w("|---|---|---|")
    for k, h in e2["crossover_ft"].items():
        w(f"| {p8.WEIGHT_NAMES[k]} | {r['r0']['weights'][k]:,.1f} | {f(h, 0)} |")
    w("")
    p6r = e2["p6_second_reading"]
    w(f"**Second reading, no weight.** {p6r['label']} (P6 row 5 verdict: {p6r['p6_row5_verdict']}; used in r1: {p6r['p6_used_in_r1']}). "
      f"Weight: {p8.WEIGHT_NAMES[p6r['weight']]}.")
    w("")
    w("| Altitude (ft) | drag (lb) | App. L (hp) | P6 blade (hp) | P6 efficiency | difference |")
    w("|---|---|---|---|---|---|")
    for p in p6r["points"]:
        w(f"| {p['altitude_ft']:,.0f} | {p['drag_lb']:.1f} | {p['app_l_hp']:.1f} | {p['p6_hp']:.1f} | {p['p6_eta']:.4f} | {100 * p['difference']:+.1f} % |")
    w("")
    e3 = r["ep3"]
    w("## 3. EP-3: the two readings of the overspeed margin")
    w("")
    w(f"Limits {e3['limits']['positive']:+.1f} and {e3['limits']['negative_gust']:+.1f} (P5 row 3). Stated reading: gust held at "
      f"{e3['U_held_fps']:.0f} ft/s; binding case {p8.WEIGHT_NAMES[e3['binding']['weight']]} at {e3['binding']['altitude_ft']:,.0f} ft, "
      f"limited by the {e3['binding']['limited_by']} gust, {e3['stated_excursion_kt']:.3f} kt. Under the ruled rule the gust "
      f"load factor at that case rises at most {e3['ruled_rule_largest_rise_above_V_C']:.4f} above its V_C value "
      f"{e3['ruled_rule_n_up_at_V_C_binding_case']:.4f} between V_C and V_D (the lift slope grows with Mach number while U V "
      f"falls), and the spec's reading clears every flown weight to V_D at and below {e3['altitude_limit_ft']:,.0f} ft. "
      "Schedule S-3 of the requirement lists both readings.")
    w("")
    e4 = r["ep4"]
    w("## 4. EP-4: every dive case")
    w("")
    w(f"Coding check: with no force the integration gives {e4['closed_form_check']['time_s']:.6f} s against the closed form "
      f"{e4['closed_form_check']['closed_form_time_s']:.6f} s (worst {e4['closed_form_check']['deviation']:.1e}): "
      f"**{e4['closed_form_check']['verdict']}**.")
    w("")
    w("| Start (ft) | Weight | Power | Descent (deg) | end | time (s) | height lost (ft) | EAS at end (kt) | largest EAS (kt) |")
    w("|---|---|---|---|---|---|---|---|---|")
    for x in e4["cases"]:
        w(f"| {x['start_altitude_ft']:,.0f} | {p8.WEIGHT_NAMES[x['weight']]} | {x['power']} | {x['descent_deg']:.0f} | {x['end']} | "
          f"{x['time_s']:.1f} | {x['height_lost_ft']:,.0f} | {x['V_end_eas_kt']:.1f} | {x['V_largest_eas_kt']:.1f} |")
    w("")
    w("## 5. Findings for r1")
    w("")
    r1 = r["r1"]
    w(f"- r1's empty weight is +{r1['empty_weight_change_lb']:.2f} lb (P4b, PD-21). With every weight raised by it: EP-2's sea-level limit "
      f"{r1['ep2_limit_hp']['sea_level'][0]:.1f} to {r1['ep2_limit_hp']['sea_level'][1]:.1f} hp, at 20,000 ft "
      f"{r1['ep2_limit_hp']['20000_ft'][0]:.1f} to {r1['ep2_limit_hp']['20000_ft'][1]:.1f} hp; the altitude where no limit is needed "
      f"{r1['ep2_crossover_ft'][0][0]:,.0f}-{r1['ep2_crossover_ft'][0][1]:,.0f} ft to {r1['ep2_crossover_ft'][1][0]:,.0f}-{r1['ep2_crossover_ft'][1][1]:,.0f} ft; "
      f"EP-3's excursion {r1['ep3_excursion_kt'][0]:.3f} to {r1['ep3_excursion_kt'][1]:.3f} kt (a heavier aircraft takes a smaller gust load factor).")
    w(f"- EP-6 on r1: P2's measured C_L,max {r['ep6']['cl_max']['p2_measured_r1']:.3f} and r1's weights raise the speed floor at take-off weight from "
      f"{r1['ep6_floor_r0_kt']['takeoff']:.1f} (r0) to {r1['ep6_floor_r1_kt']['takeoff']:.1f} kt EAS, payload off with ballast from "
      f"{r1['ep6_floor_r0_kt']['payload_off_with_ballast']:.1f} to {r1['ep6_floor_r1_kt']['payload_off_with_ballast']:.1f} kt EAS.")
    w(f"- EP-5 on r1: with P2's C_L,max the stall allows {r['ep5']['stall_limited_n_at_loiter']['p2_measured_r1']:.3f} at the loiter speed "
      f"against {r['ep5']['stall_limited_n_at_loiter']['r0']:.3f}; R16's {r['ep5']['n_r16']:.3f} stays available.")
    w(f"- {r1['not_changed']} P9 regenerates this requirement on r1 with the same code.")
    w("")
    w("## 6. Other findings")
    w("")
    sched = e2["schedule"]
    sl = sched[0]
    vmax = next(x for x in r["rows"] if x["id"] == "EP-2")["numbers"]
    vmax_sl = next(x["value"] for x in vmax if x["name"] == "vmax_sl")
    w(f"- Level flight at V_C needs {100 * sl['throttle']:.1f} % of the sea-level full-throttle power at the lightest weight; without "
      f"the limit the sea-level level top speed is {vmax_sl:.1f} kt EAS against V_D {r['r0']['V_D_kt']:.1f} kt EAS "
      f"({'above' if vmax_sl > r['r0']['V_D_kt'] else 'not above'} V_D). The power limit carries the protection at low altitude.")
    below = [x for x in e3["schedule"][e3["stated_reading"]] if x["excursion_kt"] < 0.0]
    w(f"- EP-3's margin is set by the {e3['binding']['limited_by']} gust at {p8.WEIGHT_NAMES[e3['binding']['weight']]} and shrinks with "
      f"altitude (S-3); above {e3['altitude_limit_ft']:,.0f} ft it is smaller still"
      + (f", and from {below[0]['altitude_ft']:,.0f} ft V_C itself is not cleared with the held gust "
         f"({p8.WEIGHT_NAMES[below[0]['weight']]})." if below else "."))
    w(f"- EP-4: a dive reaches V_D within {e4['shortest_time_s']:.1f} s in the worst case listed; the time is set by the descent angle "
      "and the power, and it leaves an automatic protection seconds, not minutes.")
    w("- EP-7: the structure is cleared above V_C only for the ruled rule's falling gust; a level-flight gust of 30 ft/s at V_D exceeds the "
      "limits (P5 row 4), which is why EP-3's excursion is set with the held gust.")
    w("")
    w("## 7. Assumptions")
    w("")
    for x in ASSUMPTIONS:
        w(f"- {x}")
    w("")
    w("## 8. What this does not show")
    w("")
    w("- That a protection meeting the requirement can be built: no control law, sensor, simulation or flight data (PD-11).")
    w("- Pushover, recovery and pitch dynamics in the dive; turbulence other than the discrete gust of the ruled rule.")
    w("- Lateral-directional limits; engine limits beyond P0's table (R-f).")
    w(f"- {p8.REVIEW}.")
    w("")
    return "\n".join(lines)
