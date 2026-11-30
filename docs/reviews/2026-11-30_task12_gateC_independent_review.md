# Gate C independent review: Task 12 preliminary design, r1

Reviewed on 2026-11-30 at HEAD `52ebcaa`, branch `claude/dazzling-edison-2q0tb7`, by the independent review agent that spec `docs/specs/task12_preliminary_design.md` section 4 asks for. **This review recommends. Éder decides the gate.**

What I was given and read: `CLAUDE.md`; the spec (all of it; sections 4 and 6 closely); `docs/specs/00_decisions.md` (PD-18 to PD-30); the report `docs/validation/2026-11-30_task12_preliminary_design.md`; the records under `runs/task12/pd/`; the package reports it cites; the Fable review `docs/reviews/2026-11-30_task12_pd_p5_p9b_review.md`.

What I did not read until sections 1 to 8 below were written: `handoff.md` and the author's brief `docs/reviews/2026-11-30_task12_gateC.md`. Section 9 compares my answers with that brief and was added afterwards.

What I changed: this file only. No design, record, ledger, report or decision text was touched.

How to read the numbers:

- **Read**: copied from a committed record, whose path and key are given. Only these may be quoted elsewhere.
- **Recomputed**: I computed the value again from other fields of the committed record, or by hand from the formula, and compared.
- **Arithmetic**: a sum, difference, ratio or interpolation of read values, done here. Not a result.
- **Probe**: an unrecorded check I ran with the repository's code on a committed record, writing nothing. A probe is described in words or to one figure. It is not a result and must not be quoted. Where a probe matters, the action list asks for a recorded run.

## 1. Recommendation

**Pass with actions.**

- r1 meets P9's four acceptance rows and the two robustness horizons (R5 guarantee 1.0508, R7 1.1561), and no Stage 1 compliance row fails. Every number I spot-checked in the report agrees with its record (22 checks, section 5).
- The pass criterion's second clause is **not met as the records stand**: two rows re-run on r1 are recorded as failed and no ruling carries them yet (PD-30 sends that decision to this gate). Several other failed or unjudged rows are carried by agent's assumptions (PD-13, PD-14, PD-26), which become rulings only when the owner confirms them (C13). So a plain "pass" is not available today; the gate can pass once the owner has ruled.
- I do not recommend "fail". Nothing found sends the design back to Stage 1: the failed rows are small and understood, and the open risks (CD0, the propeller, the forward sponsons) are stated in the report.

Actions, in order of weight. A-1 and A-2 are the owner's and are needed for the pass. A-3 to A-8 are closing work that the same reviewer can re-check.

| # | Action | Why | Who |
|---|---|---|---|
| A-1 | Rule on F-1 (the two rows r1 misses). My advice: accept them under PD-26's convergence tolerance, with no fourth pass, **and** first make one recorded run that evaluates gate 4's own inside test at exactly 1.0 in on r1 (finding N-1). The overturn miss (63.0006 deg) is real and stays a recorded miss of 0.0006 deg | Clause 2 of the pass criterion. N-1: the recorded 0.9961 in is the lower end of a bisection bracket about 0.012 in wide, so the record cannot tell 0.9961 in from 1.0 in | owner; one cheap recorded run |
| A-2 | Confirm or change PD-1 to PD-30 and answer O-1 to O-3 (C13). The ones that carry a failed or unjudged row: PD-13 (payload off needs 471 lb of ballast), PD-14 (the OpenVSP disagreement stays unresolved), PD-26 item 3 (weights keep Stage 1's areas) and item 6 (two wing positions), PD-29 (c3) | C13; clause 2 and clause 4 | owner |
| A-3 | Decide whether CD0 gets a band (the report's GC-2). I put this first among the technical risks (finding N-5): r1's CD0 is 9.8 % below r0's (arithmetic), and the guarantee falls below 1 with CD0 10 % higher (0.9818, read) | The R5 guarantee has no reserve against the one input that moved most in preliminary design | owner |
| A-4 | Record the static margin by the independent neutral point **at r1's recorded wing position** (10.261 ft), next to the value on P4's route (10.147 ft), and say in the report that P4's route re-places the wing (finding N-2) | C3 asks whether R13 holds on r1. The reported 0.1015 / 0.0985 is for a wing 0.114 ft ahead of the one in r1's record and loft, and its mean is 0.10 by placement | one recorded run, one report sentence |
| A-5 | Make the compliance matrix with a margin and an evidence class per row on r1 (P1's matrix exists on r0 only), with R3 and R11 in it | C1 as written | generator run |
| A-6 | Record the forward sponsons' term in the neutral point (the Fable review sized it with a probe only), or rule that it is carried. State the sensor masking and the missing yaw check as accepted limits (F-3) | C3; the sponsons are the largest change of shape in preliminary design | one recorded run; owner |
| A-7 | Open Raymer p. 368-369 and confirm the two rows of Table 14.4 (F-2) | C12. Open since P7 | owner or a session with the book |
| A-8 | Report corrections listed in section 7 (E-1 to E-6). None changes a number of r1 | accuracy | generator |

What the owner should know before deciding, in one place:

1. The R5 guarantee is at its target, not above it, and fails with 10 % more parasite drag. CD0 has no band and no second route.
2. There is still no independent check of the propeller. P6 failed its validation; C6 is a plain "no".
3. Flight with the payload off is not possible without 471 lb of ballast.
4. The sponsons now reach about 5.7 ft ahead of the wing. Their pitch term, their effect in yaw and their masking of the sensor are unchecked.

## 2. Entry criteria

| Criterion | Met? | Evidence |
|---|---|---|
| P0 to P9 each have a record and a generated report | **yes** | Records: `runs/task12/pd/2026-11-27/p0/p0.json`, `.../p1/p1.json`, `.../p2b/p2.json`, `.../p3/p3.json`, `.../p4/p4.json`, `.../p6/p6.json`, `runs/task12/pd/2026-11-28/p4b/p4b.json`, `.../p5/p5.json`, `.../p7/p7.json`, `.../p8/p8.json`, `.../p9/summary/summary.json`, `runs/task12/pd/2026-11-29/p9b/summary/summary.json`. Reports: `docs/validation/2026-11-27_task12_pd_p0.md` to `2026-11-29_task12_pd_p9_r1.md` (13 files) |
| Every acceptance row has a verdict: pass, fail with its numbers, or not run with its reason | **yes** | Read from each record's `acceptance`. States other than pass or fail all carry a reason: P2 row 5 "not run" (O-1); P3 row 10 "reported"; P4 row 5 "computed"; P6 aircraft row 3 "not computed"; the first P9's rows 2 to 4 "not judged (no r1)"; P3 gates 7 and 10 on r1 "not run" with reasons (`reruns.json` `p3.gates`) |
| A recorded pytest report exists at the gate commit | **yes, with a note** | `runs/task12/pd/2026-11-30/p10/pytest/`: commit `f5b9b31`, clean tree, 827 passed, 1 skipped, 1 xfailed, exit 0 (`tree.txt`, `pytest.log`, `junit.xml`). The run is two commits before HEAD `52ebcaa`. `git diff --stat f5b9b31 HEAD` shows only the brief, `handoff.md` and the pytest record itself, so no code or test changed. The one skipped test is the one that reads the brief ("no Gate C brief yet", `junit.xml`). Probe: `tests/task12_pd/test_p10_report.py` run at HEAD passes with no skip. A recorded run at HEAD would close the note |

## 3. Checklist C1 to C14

"Yes, with" means the item holds only with the stated limit. I did not turn a "no" into a "yes" because the miss is small.

| # | Answer | Evidence |
|---|---|---|
| C1 | **No, in part.** Every requirement traces to a number, but not every one traces to a number **in r1** with its margin and evidence class | `runs/task12/pd/2026-11-29/p9b/checks/compliance.json`: 30 rows, 19 pass, 0 fail, 11 not tested. It has value, limit and verdict, but no margin column and no evidence class per row, and no row for R3 or R11. Those exist in P1's matrix on r0 only (`runs/task12/pd/2026-11-27/p1/p1.json` `compliance`: R3 "not tested: a procedure", R11 "not tested: by construction"). The report says so (section 2, last bullet). R6 is "not tested" because the sources hold no altitude or relight limit for the engine (ruling R-f) |
| C2 | **No, by the gear fit; yes for the rest.** | `runs/task12/pd/2026-11-29/p9b/reruns/reruns.json` `p3.gates`. Gate 1 watertight: pass. Gate 3 against Stage 1's areas: fail (vertical tail -11.5 %, sponsons -19.0 %); against r1's own build-up, which takes the loft's areas: pass (largest difference -0.021 % on the wing). That is the "or" C2 allows. Tanks: 73.49 ft^3 usable against 21.83 ft^3 needed: pass. Payload bay 17.11 ft^3 against PD-12's 16.67 ft^3: pass. Engine box clearance 1.57 in: pass. Nose gear boxes: pass. **Main-wheel boxes: clearance 0.99609 in against 1.0 in: fail** (both sides). Gate 8 (OpenVSP, 2 %): fail on the sponsons (+3.66 % on OpenVSP's default mesh). Gates 7 and 10 not run on r1. See N-1 for what the 0.99609 in is |
| C3 | **Yes with the payload on; no with the payload off unless ballasted. With two limits (N-2, F-3).** | `reruns.json` `p4`: static margin 0.10148 full, 0.09852 empty, inside 0.05 to 0.15, with Multhopp's term on the loft. All 132 payload-on loadings inside the envelope (`envelope.payload_on.outside_envelope` 0), static margin 0.0659 to 0.1136, nose-wheel load 0.1413 to 0.1555. Payload off: 132 of 132 outside, least static margin -0.2572; inside with 471 lb of ballast (`ballast.ballast_every_loading_lb`). The wing was moved from r0 (P4 row 5) and the check repeated. Limits: the check re-places the wing (N-2), and the forward sponsons are not in the neutral point (F-3) |
| C4 | **Yes.** | `reruns.json` `p5`. Row 1, CS-23 formula at Raymer's gust speed: worst deviation 1.30 % against 5 %: pass. Row 2, time integration: worst deviation 0.57 % against 5 %: pass. Row 3, ruled rule: worst point 3.4458 / -1.4458 at 20,000 ft, zero-fuel weight, V_C; margins 0.354 up and 0.254 down; negative manoeuvre -1.8 in the diagram (negative corner 93.4 kt at take-off weight): pass. Row 4: 5.130 with the second text's gust speeds, 4.752 with 30 ft/s held to V_D, reported. Weight cost: on r0 only, +317.4 lb and +229.9 lb (`runs/task12/pd/2026-11-28/p5/p5.json` `row4.cases.*.W0_change_lb`); not re-run on r1 |
| C5 | **Yes, as a sizing.** The margin at the governing case is zero by construction, not positive | `reruns.json` `p7.row3`: `least_margin` -2.4e-13 ("+3.8 takeoff weight"), 0.0 ("+3.8 zero-fuel weight"); the other ruled cases 0.182 to 2.679. Each station is sized to the envelope, so the row shows that a sizing exists. `p7.row4`: fits, caps at most 1.2 % of the depth. Spar 60.62 lb, 13.3 % of the wing. Limits: Table 14.4 not checked against the page (F-2); isotropic buckling formula for the web (F-6). The spar weight feeds nothing into r1 |
| C6 | **No.** | `runs/task12/pd/2026-11-27/p6/p6.json` `acceptance`: validation row 3 (Table L.1) fail; row 5 (NACA Report 640) fail, 6 of 21 points inside 0.03, largest difference 0.143. `used_in_r1` false. The aircraft rows carry no usable verdict, the take-off row was not computed, the band was not changed. Item 3 stays carried under G-4 and G-9 |
| C7 | **Yes, with one limit.** | `runs/task12/pd/2026-11-27/p2b/p2.json` `acceptance`: section C_l,max 1.41777 (NACA 4415, measured, Re 3e6) inside 1.3 to 1.7; wing 1.275993 by (12.15). r1 `CL_max.clean` 1.275993 (`pass3/r1/design_pusher.json`): equal, so not above what the data supports. Recomputed: 0.9 x 1.41777 = 1.275993. Limit: the lowest measured Reynolds number is above the stall Reynolds number of the loiter at altitude, and the SU2 polars were not run (row 5, O-1) |
| C8 | **Yes, with a note.** | `runs/task12/pd/2026-11-27/p0/p0.json` `acceptance`: row 1 pass (cells equal, 1e-12); row 3 flag false; row 4 ceiling 30,438.5 ft against 30,407 to 30,432 ft, inside 1,000 ft: pass. r1: `performance.engine_table_top_ft` 35,000, `service_ceiling_above_table_top` false, ceiling 30,183.7 ft. Note: `p0.json` `table_reads_above_top` lists reads at 37,500 and 45,000 ft. P0's report explains them as the first probes of the ceiling bisection and shows the ceiling is unchanged with zero power above the top. So "no value is read" is not literally true; no value that is used is |
| C9 | **Yes.** | `runs/task12/pd/2026-11-29/p9b/p8_r1/p8.json` `acceptance`: rows 1 to 8 pass; 68 numbers checked against their records, 0 wrong. `requirement_r1.md` has a number in each of EP-1 to EP-9 (110.0 kt, 100.3 hp, 6.5 kt, 4.2 s, 3.7, 71.3 kt, 15 ft/s, 23,000 ft, 471 lb). It is a requirement on a system not designed here (PD-11). Wording errors in that file: E-5 |
| C10 | **Yes.** No band was added or changed, so "every band changed acting" holds without content | `runs/task12/pd/2026-11-29/p9b/robustness/robustness.json` `info_gap.h_hat`: R5_guarantee 1.05084, R7 1.15613; seed 20261122. `robustness/info_gap.json`: 55 variables, 30 acting, as r0's. Mode scans 1.0509 and 1.1293. Not a band, but the owner should weigh it: CD0 x 1.1 gives 0.9818 (`cd0/cd0.json`). And `airfoil_cl_max` moved inside its unchanged band (F-8) |
| C11 | **Yes, with a note.** | Report sections 7 and 8, from `data/task12/pd_p10_dispositions.yaml`: 34 items and 23 NR items, each with a disposition, a ruling or decision, and a record where one exists. Note: 5 are "closed in part" (items 1, 28; NR-5, NR-6, NR-15), a class C11 does not name; NR-17 and NR-19 are out of scope under the spec's list, which no PD names by number (the report says so) |
| C12 | **No, in part.** | Passing tests: recorded run, 827 passed. Explained failures: P6 validation rows 3 and 5 (above). Open: Raymer Table 14.4 not verified against the printed page (F-2); CS-23 Amendment 4 could not be opened again at the review (F-12), though it was opened and recorded for P5 (`data/task12/pd_p5_sources.yaml`); the web buckling formula is used outside its stated material (F-6). Sources are recorded in `data/task12/pd_p2_section_source.yaml`, `pd_p4_sources.yaml`, `pd_p5_sources.yaml`, `pd_p6_propeller_source.yaml` |
| C13 | **Not yet.** It is the owner's act at this gate | PD-1 to PD-17 (spec section 2) and PD-18 to PD-21, PD-23, PD-24, PD-26, PD-27, PD-29 are agent's assumptions. PD-22, PD-25, PD-28, PD-30 are owner rulings. O-1: not started. O-2: default kept. O-3: none supplied |
| C14 | **Yes, with a note.** | 32 run records checked by script: each has a commit that is an ancestor of HEAD, `git_dirty` false at start, tool versions, and a seed or a statement that none is drawn. Note: `runs/task12/pd/2026-11-29/p9b/checks/compliance.json`, `perf.json` and `vn.json` have no log beside them and no tree state at the end; they carry commit `d101315`, a clean flag and the input hashes |

## 4. The pass criterion, clause by clause

| Clause | Judgement | Reason |
|---|---|---|
| Every requirement is met on r1 with its margin | **Met, with the standing waivers** | 0 of 30 compliance rows fail (`checks/compliance.json`). R13 holds by P4's route (0.1015 / 0.0985) and by Stage 1 with Multhopp's ratio (0.1093 / 0.0907). R9 holds with a second source. R5 and R7 are robust to h = 1. 11 rows are "not tested": by construction, or R6, which the sources cannot test (R-f). R8's stowage is the row of clause 2. The margin on R5 is the target itself: 1.0508 against 1.05 |
| Every acceptance row of P0 to P9 is inside its tolerance, or explained and carried by a ruling | **Not met today.** Met once the owner rules (A-1, A-2) | Rows outside tolerance on r1: (a) P3 gate 4, main-wheel boxes, 0.99609 in against 1.0 in: explained (PD-26's tolerance; and N-1), **no ruling yet**. (b) P4's overturn row, 63.00061 deg against 63: explained, **no ruling yet**. (c) P3 gate 8, sponsons +3.66 %: not resolved, carried by PD-14, an assumption. (d) P3 gate 3 against Stage 1's areas: the build-up was re-run with the loft's areas, which is the remedy the spec prescribes. (e) P4 payload-off envelope: carried by PD-13, an assumption. (f) P6 validation rows 3 and 5: explained in P6's report, carried by rulings G-4 and G-9. (g) P2 row 5 not run: O-1's default. The failed rows of P3 and P4 on r0 and the first P9 are what r1 answered |
| The robustness horizons at R5 and R7 are at least 1 on r1 | **Met** | 1.05084 and 1.15613 (`robustness/robustness.json`). The Fable review reproduced the worst points; I did not run the study again (about an hour) |
| The loft is the single source of the areas and volumes the analysis uses | **Met for drag and tank volume; not met for weights** | Drag: `reruns.json` `p3.gates.3` `loft_over_r1_build_up` between -2.1e-4 and 0. Tank: `usable_over_claim` 3.4e-12. Weights: by PD-26 item 3 the sponsons are weighed on Stage 1's (7.12) area, 123.48 ft^2 against the loft's 100.01 ft^2 (`p3.gates.3.components.sponsons`), and the fuselage on Stage 1's area. This is heavier, so conservative, and it is a stated decision. Also: P4's route and the loft do not use the same wing and wheel stations (N-2). The owner should confirm PD-26 item 3 with this clause in mind |

## 5. Spot checks of the report against the records

22 checks. "r1" is `runs/task12/pd/2026-11-29/p9b/pass3/r1/design_pusher.json`; "reruns" is `runs/task12/pd/2026-11-29/p9b/reruns/reruns.json`. **Every one agrees with its record.**

| # | Report says | Record and key | Read | Check |
|---|---|---|---|---|
| 1 | W0 3,690.0 lb | r1 `W0_lb` | 3,689.978 | recomputed: empty + fuel + payload = 2,095.769 + 1,094.206 + 500 = 3,689.976 (0.002 lb off, the weight iteration); `robustness.json` `w0_check.difference_lb` -0.0022 |
| 2 | 172.7 lb heavier than r0 | r1 and `runs/task12/pd/2026-11-27/p0/r0/design_pusher.json` `W0_lb` | 3,689.978 and 3,517.250 | arithmetic: 172.727 |
| 3 | wing area 283.8 ft^2, span 47.65 ft | r1 `wing` | 283.844, 47.652 | recomputed: W0 / 13 = 283.844; sqrt(8 x 283.844) = 47.652 |
| 4 | R5 guarantee 1.0508, R7 1.1561 | `robustness/robustness.json` `info_gap.h_hat` | 1.05084, 1.15613 | read; P9 summary row 1 holds the same values |
| 5 | R5 0.4039, LD 1.6051, reserve 0.5314 | same | 0.40393, 1.60510, 0.53137 | read. At the R5 worst point `airfoil_cl_max` is 1.37020 = 1.41777 - 0.40393 x (1.41777 - 1.3) (recomputed), which confirms F-8's reading of the band |
| 6 | r0 horizons 1.0501, 1.2845 | `p0.json` `acceptance` row 6 | 1.05011, 1.28448 | read |
| 7 | CD0 x 1.1: 0.9818 and 1.1455; x 0.9: 1.1250 and 1.1666 | `cd0/cd0.json` `cases.*.h_hat` | 0.98181, 1.14551, 1.12500, 1.16656 | read |
| 8 | mode scans 1.0509, 1.1293 | `robustness.json` `modes` | 1.05090, 1.12927 | read |
| 9 | step doubling +0.032 %, +0.031 % | `robustness.json` `step_doubling` | 3,689.978 to 3,691.146 and 3,691.135 lb | recomputed: 0.0317 % and 0.0314 % |
| 10 | static margin 0.1015 / 0.0985 (P4's route) | reruns `p4.static_margin` | 0.10148, 0.09852 | read. Arithmetic: their mean is 0.10000, which is the placement rule (N-2) |
| 11 | r0: 0.0607 / 0.0374 | `runs/task12/pd/2026-11-27/p4/p4.json` `as_arranged.row1` | 0.06066, 0.03736 | read |
| 12 | band ends, e.g. gear down, empty weight x1.05: 0.0782 / 0.0659 | reruns `p4.row1` | 0.07819, 0.06591 | read (all five pairs checked) |
| 13 | R9 row -1.4458; worst gust 3.4458 | r1 `n_gust`, `n_negative_gust`; reruns `p5.row3.worst_up` | 3.44579, -1.44579 | recomputed by hand from (14.4) to (14.8) with the stored lift slope 5.2925, the MAC and ISA density: 3.425, 0.6 % lower; the same hand formula equals the record's `vn` block at sea level to every digit (2.56531). The 0.6 % is the lift slope at the V_C Mach number, which `conceptual/uav.py` line 601 applies. Not an error |
| 14 | largest load factors 5.130 and 4.752 | reruns `p5.row4.cases` | 5.12985, 4.75226 | read; hand values with the stored slope 5.09 and 4.64, lower for the same Mach reason |
| 15 | r0 weight cost +317.4 lb at 5.227, +229.9 lb at 4.841 | `runs/task12/pd/2026-11-28/p5/p5.json` `row4.cases` | 317.43 at 5.2273; 229.90 at 4.8409 | read |
| 16 | spar 60.62 lb, 13.3 % | reruns `p7.row5` | 60.6228, 0.13298 | recomputed: caps 19.771 + web 40.852 = 60.623; 60.623 / 455.872 = 0.13298 |
| 17 | EP-3 6.5 kt (computed 6.524) | `p8_r1/p8.json` `ep3.stated_excursion_kt`, `stated_excursion_floor_kt` | 6.52387, 6.5 | read; row 3 recomputes n at V_C + 6.524 kt as 3.700 / -1.700 |
| 18 | P8 on r0 4.0 kt, forecast 4.9 kt | `runs/task12/pd/2026-11-28/p8/p8.json` `ep3.stated_excursion_kt`, `r1.ep3_excursion_kt` | 3.987, 4.896 | read |
| 19 | EP-6 floor 71.3 kt; clean stall 54.86 kt | `p8_r1/p8.json` `ep6.points`; r1 `performance.V_stall_clean_kt` | 71.313, 54.856 | recomputed: sqrt(2 x 13 / (0.0023769 x 1.275993)) = 92.59 ft/s = 54.86 kt; x 1.3 = 71.31 kt |
| 20 | power margin 0.3649 | r1 `power_required_hp.ceiling` | 285.799 hp | recomputed: 1 - 285.799 / 450 = 0.36489 |
| 21 | gate 4 0.9961 in; overturn 63.0006 deg; ballast 471 lb; tail lift at rotation 0.900; nose load 0.141 to 0.156 | reruns `p3.gates.4.boxes.main_gear_*_wheel.clearance_in`; `p4.envelope.payload_on`; `p4.ballast`; `p4.rotation.used_of_limit` | 0.99609375; 63.00061; 471.0; 0.90000; 0.14133 to 0.15553 | read. See N-1 on the first |
| 22 | sponson 4.47 to 15.78 ft, 4.92 ft out; propeller plane 31.14 ft; fuselage 30.99 ft | reruns `p3.loft` | centre 10.1243, semi-length 5.6508, y 4.9208; 31.139; 30.989 | recomputed: 10.1243 -+ 5.6508 = 4.4735 and 15.7752 |

Also read and equal: service ceiling 30,184 (30,183.7); take-off 751 and landing 1,360 ft; CD0 0.01992 and 0.02208; sponsons 155.6 and 80.2 lb; gear 70.67 in; tail arm 13.727 ft; tail areas 146.6 and 39.4 ft^2; each row of the one-at-a-time table (`built/built.json`); Stage 3 counts 13 / 2 / 6 / 1 (`checks/perf.json` `summary`); V-n reproduction error 1.35e-07 (`checks/vn.json`); P6's 6 of 21 and 0.143; the loft's worst area difference 0 (`runs/task12/pd/2026-11-30/p10/loft/loft.json`).

## 6. Does the report state what r1 is not?

**Yes.** The spec asks for four statements. All four are in the report's section 10 ("Still not known") and section 9:

| Required statement | Where |
|---|---|
| no 3D flow solution | section 10, "The flow. No three-dimensional flow solution, no tunnel data (PD-1)"; PD-1 row of section 9; the renders are labelled "geometry only, no flow solution" |
| no structure beyond the spar | section 10, "The structure. Only the wing spar is sized"; PD-9 row |
| no control law | section 10, "No lateral-directional analysis, no dynamics, no control law (PD-11)"; PD-11 row |
| no maker's engine or propeller data | section 10, "The propeller. No maker's map" and "The engine. No maker's part-power curve, altitude rating or relight envelope" |

The statements are not in the "In short" block at the top. A reader of the first page alone sees the failed rows and P6, but not these four lines. I suggest one sentence there (E-6).

## 7. Findings of this review

New findings are N-1 to N-8. Report errors are E-1 to E-6. Findings of the Fable review are cited by their numbers (F-1 to F-14) and not repeated.

### New findings

**N-1. The 0.9961 in of gate 4 is the lower end of a bisection bracket, not a measured clearance.** (Weighs on A-1.)

- `geometry3d/aircraft.py` `clearance_margin` (lines 209 to 218) bisects between -1 ft and +1 ft until the bracket is under 0.001 ft, and returns the bracket's lower end. The values it can return are steps of 1/1024 ft, which is 0.01172 in (arithmetic). The recorded 0.99609375 in is step 85; the next is 1.0078125 in. 1.0 in is not a value it can return.
- `geometry3d/gates.py` (line 122) passes a box at `clearance_in >= 1.0 - 1e-6`. So the gate as coded needs 1.0078 in, and a true clearance anywhere from 0.9961 in to 1.0078 in is recorded as 0.9961 in and fails.
- The same steps are in the P9b record: c1 passes at 1.01953125 in and c3 fails at 0.99609375 in (`runs/task12/pd/2026-11-29/p9b/study/study.json` `results.*.lightest_8h.fit`), two steps apart.
- Probe: the gate's own inside test, called directly on r1's loft at exactly 1.0 in of clearance, returns "inside" for both main-wheel boxes.
- What this means. The row is recorded as failed and stays so until a record says otherwise; I do not argue it away. But "fails by 0.0039 in" (report section 4) says more than the record can know. The honest statement is "the clearance is between 0.9961 in and 1.0078 in; the gate as coded cannot resolve 1.0 in". A recorded run of the inside test at 1.0 in settles it without a fourth sizing pass. The requirement (1.0 in) would not change; only the resolution of the measurement would.
- The overturn miss is different: 63.00061 deg is a computed angle, 0.0006 deg over. That one is real.

**N-2. The R13 verdict by the independent route is for a wing that P4's route re-places, not for the wing in r1's record and loft.** (Weighs on C3; action A-4.)

- `prelim/p9_r1.py` `place_wing` (lines 300 to 318) solves for the wing position at which the mean of the full and empty static margins is 0.10. So 0.1015 and 0.0985 have a mean of 0.10 by construction. The row can only fail through the spread between full and empty, which is 0.003.
- That wing is at 10.1469 ft; r1's record has it at 10.2612 ft (`reruns.json` `p4.wing_p4_minus_stage1_ft` -0.1143; main wheels 15.1692 against 15.2101 ft). 0.114 ft is 0.018 MAC (arithmetic).
- The loft that gates 3 and 4 and the renders use is built from the record: the carry-through box starts at 11.4936 ft, which is 10.2612 + 0.15 x 8.2159 (arithmetic on `p3.gates.4.boxes.wing_carry_through` and r1 `wing.root_chord`).
- PD-26 item 6 says both positions are reported, and the r1 report does (its line "wing leading edge 10.147 ft against Stage 1's 10.261 ft"). The P10 report gives the 10.15 ft only, and does not say the margin is centred by placement.
- Probe: P4's stability and centre-of-gravity functions at the record's wing position give a static margin of about 0.11 at both ends, inside R13. I expect no change of verdict. It needs a record.
- Stage 1's own R13 on r1 (0.1093 / 0.0907, with Multhopp's ratio on its fuselage term) is likewise centred by Stage 1's rule. So on r1, R13 is a placement rule checked two ways, not a measured margin. That is a sound way to design; the report should say it in those words.

**N-3. Clause 4: the weights do not take the loft's areas.** Stated under clause 4 above. Conservative for the sponsons (Stage 1's area is 23 % larger than the loft's, arithmetic). A decision of PD-26 item 3 for the owner to confirm.

**N-4. The least tipback angle over the payload-on loadings on r1 is 14.43 deg against the 15 deg rule.** `reruns.json` `p4.envelope.payload_on.tipback_min_deg` 14.433; `p4.ground.tipback_needed_deg` 15.0. The rule is judged at nominal empty weight only (P9b's criterion says so, and P4b reports 14.37 to 14.49 deg for its layouts), where it is 15.00 by placement. The value is not in the P10 report. With ballast it is 13.76 deg (`p4.ballast.with_that_ballast.tipback_min_deg`). No acceptance row of the spec covers it; the owner should see it next to the overturn row, since both are ground rows at their limit.

**N-5. r1's guarantee rests on a CD0 that fell by about as much as the sensitivity that breaks it.** (Action A-3.)

- CD0 at 20,000 ft: 0.02208 on r0, 0.01992 on r1 (read). Arithmetic: -9.8 %.
- The two causes, each alone on r0 as built (`built/built.json`): the loft's wetted areas, to 0.02099; PD-29's sponson, to 0.02096.
- With CD0 x 1.1 the guarantee is 0.9818. Arithmetic, a straight line between the two recorded points: the guarantee crosses 1 near +7 % of CD0. Not a result.
- The first cause is measured geometry and I accept it. The second rests on one form-factor formula (F-5) with the interference factor unchanged.
- One row gives some comfort and cannot settle it: Stage 3's equivalent-skin-friction estimate on r1 is 0.01983 against 0.01992, -0.4 % (`checks/perf.json` row `cd0`; at Gate B it was -14.3 %). Its own note says the method resolves CD0 to about 20 %.
- Gate B's item 14 (no second route for CD0) is now the item the guarantee is most exposed to.

**N-6. OpenVSP gate 8 depends on which OpenVSP mesh is read.** `reruns.json` `p3.gates.8`: judged on the default mesh, the sponsons fail (+3.66 %) and the wing passes (-1.95 %). On OpenVSP's fine mesh the sponsons would pass (+1.00 %) and the wing would fail (-2.79 %). The unintersected areas agree within 0.2 % on every part but the sponsons (-1.3 %), so the disagreement is in how the intersections are trimmed. The wing is the largest drag component. The report says "not resolved", which is right; it names the sponsons only.

**N-7. P7's row 3 is a sizing, not a margin check.** Stated under C5. The record says so in its evidence class. C5's "positive margin" is met in the sense that no case exceeds the sized spar.

**N-8. Two labels in records made on r1 still say r0 or carry a Gate B note.** `gatea/gateA.json` item A6 carries the note "The ceiling row value 31,738 ft is Stage 1's, read above the 30,000 ft engine-table top": that was true at Gate B and is not true of r1 (30,184 ft on the 35,000 ft table). `p8_r1/requirement_r1.md`: see E-5. No number is wrong.

**Gate A's items on r1.** The report leaves the verdicts of A1 to A12 to this review. From `gatea/gateA.json`: A2 weight closes (13 components sum to 2,095.769 lb; fractions 0.568 + 0.297; build-up 0.568 against the Table 3.1 fit 0.511, explained on r0 only): yes. A3 fuel closes (1.06 x 1,032.270 = 1,094.206 lb): yes. A4: yes (and C3). A5: yes (n_limit 3.8 against gust 3.446). A6: yes, with the stale note of N-8. A7: yes as at Gate B (60 assumptions without a band; GC-3 is the owner's). A1: as C1. A8: as C12. A9: the scores are the 2026-11-25 package's; P1 row 9 repeated the concept record on r0's sizes and it did not reverse; not repeated on r1. A10: as C2. A11: P1's risk list, on r0. A12: the owner's.

### Errors and gaps in the report

None changes a number of r1. I did not fix any.

| # | Where | What | Evidence |
|---|---|---|---|
| E-1 | section 4, P3 row; "In short" | "Gate 4 fails only at the two main-wheel boxes, by 0.0039 in" states a shortfall the record cannot resolve | N-1 |
| E-2 | section 1 table; section 2 | The static margin on P4's route is given without saying that the route re-places the wing 0.114 ft ahead of r1's record, or that the mean is 0.10 by placement | N-2 |
| E-3 | section 1, "On the loft" | "The wing's root leading edge on P4's route is at 10.15 ft, so the sponsons reach 5.7 ft ahead of it" mixes two layouts under the heading "On the loft". The sponson stations are the loft's; the loft's wing is at 10.26 ft, so on the loft the reach is 5.79 ft (arithmetic: 10.2612 - 4.4735) | N-2; r1 `layout.x_le` |
| E-4 | section 1 table | "sponson length x width x depth 11.30 x 1.71 x 2.31" is Stage 1's box (r1 `layout.gear_track`). The lofted ellipsoid is 11.30 x 1.54 x 2.31 ft: its half-width is 0.7682 ft (`reruns.json` `p3.loft.sponson.b`), 0.45 of Stage 1's width by the arrangement's rule. The table does not say which it gives | reruns `p3.loft.sponson` |
| E-5 | `runs/task12/pd/2026-11-29/p9b/p8_r1/requirement_r1.md`, which the report cites for EP-3 | Its header says it is generated from `runs/task12/pd/2026-11-28/p8/p8.json` (the r0 record) while the commit it names, `3f8c9ab`, is the r1 run's. EP-6 and EP-8 say "r0's C_L,max 1.276" and "r0's service ceiling is 30,184 ft" for r1's values (the record keeps P5's key names and says so). It also still says "Fable reviews it before P9" | the file; `p8_r1/p8.json` `inputs` |
| E-6 | "In short" | The four "what r1 is not" statements are in section 10 only | section 6 above |

Not errors, but the report is silent on them: the tipback value of N-4; the fine-mesh reading of N-6; the stale note of N-8.

## 8. What I did not check

- I did not run the info-gap study, the CD0 studies or the sizing passes again (hours of compute). The horizons are read; the Fable review reproduced their worst points.
- I did not run the full test suite. I read the recorded run and ran one test file as a probe.
- I did not open any outside source (NACA reports, CS-23, Raymer's pages).
- I did not review the code of P0 to P4 and P6 line by line. I read the parts of `prelim/p9_r1.py`, `prelim/p9_study.py`, `geometry3d/aircraft.py` and `geometry3d/gates.py` that produce the numbers in N-1 and N-2.
- P1 to P4 and P6 were built on Fable and have no separate review file in `docs/reviews/`; the Fable review covers P5, P7, P8, P9 and P9b only.

## 9. Comparison with the author's brief

Written after sections 1 to 8. I then read `docs/reviews/2026-11-30_task12_gateC.md` (the brief) and `handoff.md`. After reading them I changed two details of my own text that the brief does not touch: a record count in C14 (33 to 32; one file I had counted is a design record, not a run record) and the P4b tipback figures in N-4 (one value to the range in P4b's table). No answer, verdict or finding was changed.

**The brief and this review agree on the substance.** Same answer on C1, C3, C4, C5, C6, C7, C9, C10 and C13; same reading of all four clauses of the pass criterion, including "not met without owner decisions" and "weights do not take the loft's areas". The brief recommends no outcome, as it should not. The numbers the brief quotes that I also checked agree with the records. Two more that only the brief quotes, checked now: the fixed faired gear's lightest design 3,162.8 lb and h 1.500 (`study/study.json` `results.b_fixed_faired.lightest_8h`); the length and track factors used and measured, 1.87578 / 1.87734 and 1.00111 / 1.00114 (`pass3/pass.json` `comparison`).

Disagreements and differences, every one I found:

| # | Where | The brief | This review | Weight |
|---|---|---|---|---|
| D-1 | GC-1, C2 | The fit row misses "by the convergence tolerance"; "the two gates have no tolerance of their own". Two options: accept, or a fourth pass | The recorded 0.99609 in is the lower end of a bisection bracket 0.0117 in wide, and the gate as coded cannot return 1.0 in (N-1). A probe of the gate's own inside test at 1.0 in returns "inside". So there is a **third option the brief does not offer**: one recorded run of that test on r1, no re-size. It may close the fit row outright. The overturn row stays a real miss of 0.0006 deg. The used and measured length factors differ by 0.0015625, two steps of the length search, which fits the same picture | **the main disagreement**; changes what GC-1 asks of the owner |
| D-2 | C3; report section 1 | "R13 by Multhopp's route, the wing placed by P4's rule: 0.1015 / 0.0985, pass". The brief does say the wing is placed | It does not say that this wing is 0.114 ft ahead of the wing in r1's record and loft, nor that the mean of the two margins is 0.10 by that placement (N-2). I ask for the margin at the recorded position as a record (A-4). I expect the same verdict | medium |
| D-3 | C12 | "yes, with two exceptions" | "no, in part", for the same two exceptions plus the web formula used outside its stated material (F-6). The Fable review also notes that P7's knock-down of 0.50 has no source; it is labelled a judgement and banded. The difference is the label: I do not call an item "yes" while a source it rests on is unverified | small |
| D-4 | C14 | "yes: ... 28 have a log beside them" | Yes, with a note: `checks/compliance.json`, `checks/perf.json` and `checks/vn.json` have no log beside them and no tree state at the end. They are not among the brief's 28 | small |
| D-5 | C8 | "yes" | Yes, with a note: `p0.json` records table reads at 37,500 and 45,000 ft, explained in P0's report as bisection probes that do not affect the ceiling | small |
| D-6 | C11 | "yes", with two remarks | Yes, with one more remark: five dispositions are "closed in part", a class C11 does not name | small |
| D-7 | Entry criteria, pytest | "yes" | Yes, with a note: the recorded run is at `f5b9b31`, two commits before HEAD, with the brief's own test skipped. The brief states both facts; I add that a recorded run at HEAD would close it, and that the skipped test passes at HEAD in a probe | small |
| D-8 | Pass criterion, clause 2 | Lists gate 4, the overturn row, gate 8 and P6 | Adds the payload-off envelope (carried by PD-13, an assumption until confirmed) and states which rulings carry P6 (G-4, G-9) | small |
| D-9 | Pass criterion, clause 4 | Drag yes, weights no | Same, and adds that P4's route and the loft do not share wing and wheel stations (N-2) | small |
| D-10 | GC-9; report section 1 | "the wing's root leading edge is at 10.15 ft" beside the loft's sponson stations | That is P4's route. The loft's wing is at 10.26 ft; on the loft the sponsons reach 5.79 ft ahead, not 5.7 (E-3). The brief repeats the report's mix | small |
| D-11 | GC-2 | States the 0.9818 and offers "no band" or "a band" | Adds why it weighs more than the brief conveys: r1's CD0 is 9.8 % below r0's, so the guarantee is met with a CD0 that fell by about the amount that breaks it; and that Stage 3's coarse estimate now agrees to -0.4 % but cannot resolve the question (N-5) | medium |
| D-12 | C2, gate 8 | "fail on sponsons, unresolved since P3" | Adds that the verdict depends on which OpenVSP mesh is read: on the fine mesh the sponsons would pass and the wing would fail by -2.79 % (N-6) | small |
| D-13 | not in the brief | - | The least tipback angle over the payload-on loadings, 14.43 deg against 15 (N-4); the stale labels in `gateA.json` and `requirement_r1.md` (N-8, E-5); the two sponson widths (E-4); verdicts on Gate A's items on r1, which the report leaves to this review | small |
| D-14 | GC-3, GC-6, GC-7 | Three owner decisions: P1's five bands, the shaft, the fixed faired gear | I have no separate action for them. I agree they are the owner's, and none is needed for the pass. They fall under A-2. On GC-7 I note only what the brief notes: no r1 was sized with the fixed gear, so it is not an alternative on record |  none |
| D-15 | GC-9 item 2 | The sponson noses begin 1.1 ft behind the turret's box, correcting the Fable review's "at the sensor turret's station" | I agree with the brief: 4.47 ft against 3.34 ft (section 5, check 22) | none |

Nothing in `handoff.md` contradicts the report or the records I checked. Its "open near-misses" line gives the same two rows.
