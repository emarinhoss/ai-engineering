# Handoff: Task 12 preliminary design (P0 to P9b)

Branch `claude/dazzling-edison-2q0tb7`, pushed; HEAD `4ff4c2a`. The tree was clean before this file was added.
Written 2026-11-30. All numbers below are copied from the committed run records and reports cited.

## 1. Goals of the session

- Carry the Task 12 drone design (Raymer method, Gate B cell W/S 13, A 8, design r0) through the preliminary design
  packages P0 to P10 of `docs/specs/task12_preliminary_design.md`.
- End with a closing re-record **r1**: every accepted finding applied, re-sized for an R5 guarantee horizon of 1.05
  (ruling B-2b), and every Gate B check repeated. Then P10 (report and Gate C).
- Standing owner instruction: "Continue with the design. Make common sense assumptions and document your choices. Only
  prompt for my input if absolutely necessary."
- Repository rules in force (see `CLAUDE.md`):
  - open data only;
  - no invented numbers;
  - failed validations are reported, not tuned away;
  - every run is recorded from a clean committed tree (`prelim/record.tree_state`);
  - anything where a wrong number can pass silently gets a Fable review.

## 2. Current state

- **P0 to P9b are done and pushed.** r1 exists and passes all four P9 acceptance rows.
- **P5, P7, P8, P9 and P9b ran on Opus 5.5, not Fable**, because the Fable usage limit was spent (owner rulings PD-22,
  PD-25, PD-28). They are marked "not yet Fable-reviewed".
- **A scheduled task (`trig_019RsSk8Goo6riKEfQaYqEn5`) fires 2026-11-30 17:15 UTC in this session.** It runs the Fable
  review of P5, P7, P8, P9 and P9b into `docs/reviews/<date>_task12_pd_p5_p9b_review.md`. If r1 still passes after the
  review, it runs P10 on Fable.
- **Last recorded test run:** at commit 28ad9c4, `tests/task12` and `tests/task12_pd` gave 812 passed, 1 xfailed.

- **Fable review done, 2026-11-30:** `docs/reviews/2026-11-30_task12_pd_p5_p9b_review.md` (P5, P7, P8, P9, P9b; PD-23 to
  PD-29). r1 still passes P9's four acceptance rows. No number changed and nothing was re-recorded. No blocking finding.
  Four must-fix items before Gate C:
  - F-1: candidate c3 was eligible only "at its limit", and r1 fails P3 gate 4 and P4's overturn row by the same
    convergence tolerance (0.9961 in against 1.0 in; 63.0006 deg against 63). This needs an owner ruling or a fourth
    pass, and a dated note on PD-29. By the plain gates c1 would have been chosen.
  - F-2: Table 14.4 is still not checked against the printed page (the book could not be opened).
  - F-3: PD-29's sponsons reach about 5.7 ft ahead of the wing. Their pitch term is not in P4's neutral point, and they
    sit beside the sensor turret.
  - F-4: the r1 report said "gate 3 pass" without naming the comparison. Fixed in the generator; the report was
    regenerated from the same summary record.
- **P10 has not been started.**

**r1 against r0** (`docs/validation/2026-11-29_task12_pd_p9_r1.md`):

| | r0 | r1 |
|---|---|---|
| W0 | 3,517.3 lb | 3,690.0 lb |
| Fuel | 1,098.7 lb | 1,094.2 lb |
| Sized loiter | 11.000 h | 10.8125 h |
| Span | 46.52 ft | 47.65 ft |
| R5 guarantee / R7 horizon | 1.0501 / 1.2845 | 1.0508 / 1.1561 |
| Power margin | 0.3753 | 0.3649 |
| Service ceiling | 30,439 ft | 30,184 ft |
| Static margin full / empty (P4's route) | 0.0607 / 0.0374 | 0.1015 / 0.0985 |
| Payload-off ballast | 474 lb | 471 lb |

**r1's acceptance rows:**
1. R5 guarantee 1.0508 and R7 1.1561, both at least 1: pass.
2. Compliance: 0 of 30 rows fail (19 pass, 11 not tested): pass.
3. r1 minus r0: tabulated.
4. Step doubling: +0.032 % W0, under the 0.5 % limit: pass.

**Re-runs of the earlier packages on r1:** P5 rows 1 to 3, P7 rows 1 to 4 and P8 rows 1 to 8 pass.

## 3. Files created (by package)

| Package | Main files | Report |
|---|---|---|
| P0 baseline re-record | `prelim/p0_baseline.py`, `prelim/record.py`, `data/task12/m250_table.json`, `runs/task12/pd/2026-11-27/p0/r0/` | `docs/validation/2026-11-27_task12_pd_p0.md` |
| P1 mission/climb | `prelim/p1_package.py`, `data/task12/pd_p1_judgements.yaml` | `..._p1.md` |
| P2 wing section (NACA TR-824) | `prelim/p2_section.py`, `prelim/p2_figure_read.py`, `data/task12/tr824_digitized/142.ALL`, `data/task12/pd_p2_section_source.yaml`, `runs/.../p2b` | `..._p2.md` |
| P3 3-D loft | `geometry3d/`, `prelim/p3_loft.py`, `data/task12/pd_p3_*.yaml`, `runs/.../p3/` | `..._p3.md` |
| P4 stability layout | `runs/.../p4/p4.json`, `data/task12/pd_p4_sources.yaml` | `..._p4.md` |
| P4b tail/aft-body trade | `prelim/p4b_trade.py`, `data/task12/pd_p4b_choices.yaml`, `runs/task12/pd/2026-11-28/p4b/` | `2026-11-28_..._p4b.md` |
| P5 loads (CS-23 gusts) | `prelim/p5_loads.py`, `data/task12/pd_p5_sources.yaml`, `runs/.../2026-11-28/p5/` | `..._p5.md` |
| P6 propeller (BEM) | `prelim/bem.py`, `prelim/p6_propeller.py` | `2026-11-27_..._p6.md` |
| P7 wing spar | `prelim/p7_spar.py`, `data/task12/pd_p7_choices.yaml`, `runs/.../2026-11-28/p7/` | `..._p7.md` |
| P8 envelope protection | `docs/specs/task12_envelope_protection.md`, `prelim/p8_envelope.py`, `data/task12/pd_p8_choices.yaml` | `..._p8.md` |
| P9 closing re-record (failed) | `prelim/p9_r1.py`, `prelim/p9_study.py`, `prelim/p9_report.py`, `data/task12/pd_p9_findings.yaml`, `data/task12/ledger_r1.yaml`, `runs/task12/pd/2026-11-28/p9/` | `2026-11-28_..._p9.md` |
| P9b gear stowage + P9 re-run | `prelim/p9b_gear.py`, `prelim/p9b_report.py`, `prelim/p9r1_report.py`, `data/task12/ledger_r1b.yaml`, `runs/task12/pd/2026-11-29/p9b/` (r1 in `pass3/r1/`) | `2026-11-29_..._p9b.md`, `2026-11-29_..._p9_r1.md` |

All reports are in `docs/validation/`. Tests for every package are in `tests/task12_pd/`.

## 4. Changes to existing files and decisions

- **`docs/specs/00_decisions.md` section 9** gained PD-start and PD-18 to PD-29:
  - PD-18: propeller blade.
  - PD-19: nose packaging.
  - PD-20: tail clear of the propeller disc. Superseded in part by PD-21, because PD-20 left the tail at 0.61 of the wing
    area, close-coupled.
  - PD-21: tail and aft-body layout. The tail keeps r0's arm; the aft fuselage is lengthened 1.976 ft with a 5 lb/ft shaft.
  - PD-22, PD-25, PD-28: owner rulings (Opus ahead of Fable; rework gear stowage).
  - PD-23: spar idealisation.
  - PD-24: envelope protection choices.
  - PD-26: how the findings enter r1.
  - PD-27: uniformly scaled sponson. Superseded by PD-29.
  - PD-29: re-shaped sponson, plus the 63° overturn rule applied at P4's positions.
- **Shared code** now reads optional r1 ledger entries: `conceptual/uav.py` (Stage 1), the info-gap rebuild, `geometry3d/`
  and P8. Every new entry defaults to its old value, so r0 and earlier records rebuild unchanged.
- **P0 and P1 field tests** accept one new record field, the sponson width.
- **Environment:** `ntrs.nasa.gov` was added to the Default environment's allowed hosts (owner approved). It was used for
  open NACA/NASA reports:
  - TR-824 (NACA 4415 section);
  - TR-586, TR-460, TR-640, TR-259;
  - TM 1036 (Multhopp);
  - WR L-25 (Ribner);
  - TR-1206 (gust alleviation).

  CS-23 Amdt 4 came from EASA. The PDFs stayed in the scratchpad and are not committed.

## 5. What failed and why

- **P6 propeller validation (V5) failed:** only 6 of 21 points were within tolerance against TR-640. Its numbers are not
  used in r1.
- **P1:** the integrated (stepped) climb at the worst corner gives 3.36 h against 3.5 h. This first showed that Stage 1's
  two-point climb was optimistic.
- **P2:** the measured wing C_L,max is 1.276 against the assumed 1.35, and C_m is −0.0911. Both were applied in r1.
- **P3:**
  - the main gear did not fit the original sponson;
  - the tail sat inside the propeller disc;
  - the payload and avionics stations had to move aft.
- **P4:** R13 failed on r0 as arranged (static margins 0.061 / 0.037). PD-20's fix was unsound, so P4b redid the layout
  (PD-21).
- **P9 acceptance 1 failed (first attempt):**
  - No re-size of W/S 13, A 8 reached horizon 1; the lightest design gave R5 0.693.
  - Cause: at cliff corner C2 the aircraft could not climb to 20,000 ft with the integrated climb.
  - The main driver was PD-27's sponson, scaled ×1.472 to hold the gear: it alone took the rate of climb at 20,000 ft at
    h = 1 to −136 ft/min.
  - Fixed by P9b, which re-shaped the sponson as long and slender with lower drag (PD-29).
- **P9b candidates rejected:**
  - Gear in the fuselage or the wing: does not fit.
  - Fixed faired gear: climbs best, but R8 and PD-3 require retractable gear.
  - Shorter legs with a re-shaped sponson: did not converge, and fails overturn at 63.034°.
- **Open near-misses on r1** (reported, not tuned):
  - The P3 main-wheel box clearance is 0.996 in against 1.0 in.
  - The P4 overturn angle is 63.0006° against 63°.
- **Thin margin:** with CD0 +10 % (a labelled sensitivity, not a band), r1's R5 guarantee falls to 0.9818, below 1.
- **Process issues:**
  - Two agents hit usage limits; one P5 attempt was lost and re-run on Opus.
  - Table 14.4 in P7 was read from library notes, not the book page. Fable should check it.
  - The message of commit 10ac34a names the wrong commit; the summary was run at fbb99ae.
  - `tests/task10` has a pre-existing import error.

## 6. What is next

1. **Fable review** (scheduled 2026-11-30 17:15 UTC):
   - P5 `790c110..c7e9c94`, P7 `f4cee47..79f4a33`, P8 `8786785..bac055e`, P9 `780e87e..79c803d`, P9b `79c803d..4ff4c2a`;
   - PD-23 to PD-29;
   - the Table 14.4 page check;
   - the P9b candidate choice;
   - every r1 number against its record.

   If a number changes, fix it and re-record.
2. **P10** (Fable): the final report and Gate C, only if r1 still passes after the review.
3. **Gate C items for the owner:**
   - the CD0 band (r1 fails at +10 %);
   - P1's five band proposals;
   - the O-2 gust rule (CS-23 gusts cost +317 lb);
   - the ballast operating limit (about 471 lb payload-off);
   - the shaft design;
   - whether to relax R8 and PD-3 to allow fixed faired gear;
   - the two near-miss rows.
4. **Not run yet:** the weight cost of P5 row 4 (left to O-2), P3 gates 7 and 10, and a successful P6 propeller validation.
5. **If r1 fails after the review:** report to the owner. The spec's fallback is Stage 1 with W/S 13, A 7 (PD-4).
6. **Carried items:**
   - fix the `tests/task10` import error;
   - offer to add OpenVSP 3.57.1 to the environment setup script (VSPAERO was not converged in P4).
