# Review: Task 12 preliminary design P5, P7, P8, P9 and P9b (Fable review under PD-22, PD-25, PD-28)

Reviewed on 2026-11-30 at HEAD `cc50da8`, branch `claude/dazzling-edison-2q0tb7`. Commit ranges: P5 `790c110..c7e9c94`, P7 `f4cee47..79f4a33`, P8 `8786785..bac055e`, P9 `780e87e..79c803d`, P9b and the P9 re-run `79c803d..4ff4c2a`.

How to read the numbers:

- **Read** means copied from a committed record or from a report generated from one. Only these may be quoted elsewhere.
- **Recomputed** means I ran the repository's code again on the committed record, wrote nothing, and compared with the record.
- **Arithmetic** means a sum, difference, product or ratio of read values, done here.
- **Probe** means an unrecorded check I ran to size a gap. A probe is described in words or to one figure. It is not a result and must not be quoted.

What this review changed: this file, one sentence of the r1 report's generator with the report regenerated from the unchanged summary record (finding F-4), and a short status block in `handoff.md`. No design code, record, ledger or decision text was changed. No number changed.

## Verdict

**r1 still passes P9's four acceptance rows. Yes.**

| # | Row | Value (read) | Recomputed here | Verdict |
|---|---|---|---|---|
| 1 | R5 guarantee and R7 horizon each at least 1 | 1.0508 and 1.1561 | the recorded worst points reproduce: 3.5008 h at h 1.05084 and 3.4994 h at the first failing h (limit 3.5 h); take-off 2,499.9 ft at h 1.15613 and 2,500.9 ft at the first failing h (limit 2,500 ft) | pass |
| 2 | no compliance row fails | 0 of 30 fail, 19 pass, 11 not tested | `measurement.stage1_compliance` on r1's record gives the same rows | pass |
| 3 | r1 minus r0 tabulated | 35 fields | read against `built/built.json` | tabulated |
| 4 | step doubling changes W0 by less than 0.5 % | +0.032 % and +0.031 % | arithmetic on the record's W0 pairs | pass |

- **No number in the r1 report or in `handoff.md` section 2 disagrees with its record.** Section 5 lists what was checked and how.
- **No blocking finding.** Four findings must be closed or ruled on before Gate C (F-1 to F-4); none changes a number of r1. F-4 is fixed here.
- **The margin is thin and that is by construction.** r1 is sized to a guarantee horizon of 1.05 (ruling B-2b), so 1.0508 is the target, not a reserve. With the parasite drag held 10 % higher the guarantee is 0.9818 (read; a labelled sensitivity, no accepted band). The owner should see this next to finding F-5.
- **P5, P7 and P8 feed no input into r1** (findings list, P5-1, P7-1, P8-1: "no"). A fault in them could not have moved an acceptance row of P9. I found none.

## Findings by severity

| # | Severity | Finding | Section |
|---|---|---|---|
| - | blocking | none | |
| F-1 | must-fix before Gate C (owner ruling or a closing pass) | Candidate c3 is eligible only through the criterion's "at its limit" clause, and r1 carries the same two misses: main-wheel box clearance 0.9961 in against 1.0 in, overturn 63.0006 deg against 63. By the gates as P3 and P4 state them, c1 would have been chosen. PD-29 does not say this | 4 |
| F-2 | must-fix before Gate C (stays open) | Raymer Table 14.4 could not be checked against the printed page in this review either. The P7 values equal the library notes | 2 |
| F-3 | must-fix before Gate C (state or compute) | PD-29's sponsons reach about 5.7 ft ahead of the wing leading edge. Their pitching-moment term is not in P4's neutral point on r1, their noses sit at the sensor turret's station, and no lateral-directional check exists | 1 (PD-29) |
| F-4 | must-fix, fixed here | The r1 report said "gate 3 pass" for P3's gates on r1. The record's gate 3 verdict against Stage 1's areas is fail (fin and sponsons); the pass is against r1's own build-up, which uses the loft's factors | 5 |
| F-5 | minor (owner information) | PD-29's drag gain rests on Raymer (12.31) at two fineness ratios. On r0 as built the larger sponson lowers CD0 below r0's own value while its wetted area nearly doubles | 1 (PD-29) |
| F-6 | minor | P7: the web is sized by (14.37), an isotropic-plate formula, with the +-45 laminate's extensional modulus. The web is 68 % of the spar weight and its modulus has no band | 6 |
| F-7 | minor | P7: Schrenk's root-moment arm on the run's 23 stations is 0.24 % below the exact integral (unconservative); the lattice's arm is 1.09 % below Schrenk's (conservative). Net conservative | 6 |
| F-8 | minor (owner information) | `airfoil_cl_max` moved to 1.41777 inside its unchanged band 1.3 to 1.7. The downside the info-gap study explores at h = 1 shrank from 13.3 % to 8.3 %, while P2 says the stall Reynolds number at altitude is below the lowest measured set | 1 (PD-26) |
| F-9 | minor | The banded sponson entries (length and depth per tyre) now multiply a gear-driven length. At the worst endurance point at h = 1 the sponson is 15.1 ft long. Conservative, but no longer what the band was written for | 1 (PD-26) |
| F-10 | note | Trial runs were made before recorded runs in P9 and P9b (the commit messages say so). The criterion text and the choosing code are unchanged between the first P9b commit and the run commit | 4 |
| F-11 | note | P8's report forecasts EP-3 on r1 at 4.9 kt (r0's wing, P4b's weights). On r1's own record it is 6.5 kt. P10 must quote `p8_r1/requirement_r1.md` | 6 |
| F-12 | note | CS-23 Amendment 4 could not be opened again today (the EASA host returns a challenge page). NACA Report 1206 was opened again: same SHA-256, and equations (2) to (7) on printed p. 3 equal the sources file | 6 |
| F-13 | note | The reports still carry "Not yet Fable-reviewed". They are generated from records and tested against their generators, so I left them. P10 should cite this review | 7 |
| F-14 | note | The message of commit 10ac34a names the wrong commit (the summary ran at fbb99ae; the record says so). Already in `handoff.md` | 5 |

## 1. Decisions PD-23 to PD-29

| Decision | Sound? | Remarks |
|---|---|---|
| PD-23 spar idealisation | Yes, as a preliminary sizing | Conservative choices: one spar at 0.15 c where the section is 0.1345 c deep (0.150 c at 0.30 c, recomputed from `geometry3d/sections.py`); caps alone in bending; lighter relief only (wing, fuel, sponsons, gear). The knock-down of 0.50 gives a cap stress of 90,000 psi; a judgement with no source, and it is labelled so and banded. Not covered and said so: cap stability, stiffness and deflection, torsion, joints, minimum gauge. See F-6 for the web |
| PD-24 envelope protection | Yes | Item 1 is right: under the ruled rule U times V has zero slope at V_C (arithmetic: U falls 15 ft/s over 0.5 V_C, so d(UV)/dV = 30 - 30 = 0 at V_C), so the spec's reading bounds nothing below V_D. The record confirms it (ruled-rule excursion 55 kt, the whole of V_D - V_C; rise of n above its V_C value 0.0011). Holding 30 ft/s is the conservative reading. Item 2 leaves 0.1 g for a gust on a commanded manoeuvre; that is thin and is a requirement on a system not designed here (PD-11). Item 3 is sound |
| PD-25, PD-28 | Owner rulings | Followed. The review they ask for is this file |
| PD-26 how findings enter r1 | Yes, with F-8 and F-9 | Entering each finding as a ledger entry that defaults to the old value is the right design: I confirmed r0 rebuilds unchanged (the test suite does this) and that `info_gap.json` on r1 has the same 55 variables, 30 acting and the same inert list as r0's. Measuring loft ratios on the design and iterating to a tolerance is sound. The tolerance is the cause of F-1 |
| PD-27 uniformly scaled sponson | Sound as a first attempt; rightly superseded | The scale 1.4717 keeps fineness 3, where (12.31) gives a form factor of 3.23 (arithmetic), on 2.17 times the area. That is why it failed |
| PD-29 re-shaped sponson | Sound within the method, with F-1, F-3 and F-5 | See below |

**PD-29 in detail.**

- *What the model does.* r1's sponson is 11.30 ft by 1.71 ft by 2.31 ft (read). Fineness on the equivalent diameter 5.69, form factor 1.340 (recomputed; equal to 1 + 60/f^3 + f/400). The sponsons are 0.00209 of r1's CD0 of 0.01992 at 20,000 ft (recomputed from the rebuilt record with `uav._polar`; the component split is not in the record, so this is a probe).
- *F-5.* On r0 as built, "PD-29 gear stowage" alone takes CD0 at 20,000 ft from 0.02208 to 0.02096 and W0 from 3,517.2 to 3,608.2 lb (read). So a sponson with 1.91 times the Stage 1 wetted area (arithmetic: 153.16 over 80.21 lb of sponson weight at the same lb/ft^2, `built/built.json`) has less drag than r0's. The cause is the 60/f^3 term: r0's sponson sits at fineness 3. This is Raymer's formula used as written, and r1's own value at fineness 5.7 is in the formula's ordinary range, so I do not call r1's sponson drag wrong. But the gain against r0 is a property of one empirical formula at its steep end, the interference factor stays at 1.5, and r1 fails the guarantee with 10 % more parasite drag. P10 should say this in words, and the owner should weigh a CD0 band (already listed for Gate C).
- *F-3.* Read from the record and arithmetic: the sponson centre is 0.45 of its length ahead of the main wheel, so each sponson runs from about 4.4 ft to 15.7 ft from the nose; the wing leading edge is at 10.15 ft (P4's route). Three consequences that no package checks:
  1. *Pitch.* A body ahead of the wing in its upwash is destabilising. P4's Multhopp integral is on the fuselage only. Probe: the same integral (`p4_methods.fuselage_moment`, Fig. 8 upwash, the loft's ellipsoid width, local chord at the half track) on the two sponsons gives a term of about one fifth of the fuselage's, a neutral-point shift of under 0.01 MAC forward. r1's static margins on P4's route are 0.1015 and 0.0985 (read) in a band of 0.05 to 0.15, so I expect no change of the R13 verdict. The term should be added to P4's route or listed under "what this does not show".
  2. *Sensor.* The sponson noses are at the payload station (4.31 ft), 4.9 ft out on each side. They will mask part of the turret's sideways field of regard. No requirement in R1 to R19 states a field of regard, so this is owner information.
  3. *Yaw.* Side area ahead of the centre of gravity reduces directional stability. PD-11 excludes lateral-directional analysis; the statement should be carried into P10.
- *Structure.* The weight is Stage 1's lb per ft^2 of fairing skin. A pod cantilevered 5.7 ft ahead of the leading edge that also carries landing loads will weigh more than a fairing. The report says the structure is not designed. Agreed, and it belongs in the Gate C list of what is not known.

## 2. P7's Table 14.4

**I could not verify it against the printed page.** What I tried: `uv run alex page raymer-aircraft-design-conceptual 368` in the owner's library stops because the source PDF is not in the container; the Drive connector refuses the book (over its 10 MB download limit); the library holds no page image of p. 368 or p. 369.

What I could check:

- The nine values in `data/task12/pd_p7_choices.yaml` (density 0.056; 0 deg: 180, 180, 21.0, 21.0; +-45 deg: 65.5, 2.34, 2.34, 5.52) equal the two high-strength graphite/epoxy rows of the table in the library's unit 13 notes, which I read again.
- The notes' QA file records the table as checked against the page image. The notes also say that the continuation columns on p. 369 carry no material names and are matched to p. 368 by row order. That is the one place a row could have slipped, and it is the reason a page check still has value.

Consequence if a value were wrong: P7's rows 1, 2 and 3 do not depend on the values. Row 4 (fit) and row 5 (weight) do. The knock-down band (0.35 to 0.65) already moves the cap strength by 30 % each way and the spar stays between 51.5 and 63.4 lb (read). The web modulus has no band (F-6). P7 feeds nothing into r1. **Fix: the owner, or a session with the PDF, opens p. 368-369 and confirms the two rows; until then the P7 report keeps its "page check open" paragraph.**

## 3. P9's diagnosis of the C2 climb failure

**The diagnosis is correct within the model.**

- Read from `runs/task12/pd/2026-11-28/p9/diagnose/diagnose.json`: at corner C2 at h = 1, r0 as recorded has a rate of climb at 20,000 ft of 87.9 ft/min and an absolute ceiling of 21,701 ft at a weight after take-off of 4,432 lb. The corner member is far from the nominal aircraft (heavier by the empty-weight fixed point, 10 % less power, more drag). r0 was never far above its ceiling at this corner; Stage 1's two-point climb did not test it.
- One finding at a time at that corner (read): loft wetted areas +40 ft/min; aft fuselage and shaft -19 ft/min; PD-27's sponson -224 ft/min, to -136.3 ft/min. All findings together: -77.7 ft/min. So the sponson is the main cause, as the report says, and the handoff's "-136 ft/min" is the sponson alone with the integrated climb.
- The integrated climb is the mechanism that exposes it, not a cause of lost performance: "integrated climb only" leaves the rate at 87.9 ft/min.
- Recomputed: `p9_study.climb_limit_h` on the committed lightest designs gives 0.9470 for PD-27, 1.2107 for c1 and 1.3601 for c3, equal to the P9b record. On r1 itself the same function gives a climbing h of about 1.24 at C2 (probe; r1's recorded cliff horizon from the mode scan is 1.1293).
- What the diagnosis does not say, and should: the size of the effect is set by (12.31) at fineness 3 (F-5). A reader could take "the sponson is too big" from the report; the more exact statement is "the sponson is too blunt for its size in this drag model".

## 4. P9b's candidate table and the choice

**The choice followed the criterion as it was coded before the recorded run. The criterion contains a clause without which the choice would differ (F-1).**

Read from `runs/task12/pd/2026-11-29/p9b/study/study.json` (commit `7800477`, clean tree), last lightest design of each candidate:

| Candidate | Climbing h | Fit on the design | Overturn on the design | Converged | Eligible as coded | Eligible by the plain gates |
|---|---|---|---|---|---|---|
| PD-27 | 0.947 | pass (1.16 in) | pass | yes | yes | yes |
| c0 | 1.016 | pass (1.10 in) | pass | yes | yes | yes |
| c1 least wetted | 1.211 | pass (1.02 in) | pass | yes | yes | yes |
| c3 best climbing | 1.360 | **fail (0.9961 in)** | **fail (63.0002 deg)** | yes | yes, "at its limit" twice | no |
| d1 | 1.025 | pass | fail (63.051 deg) | yes | yes, "at its limit" | no |
| d4 | 1.178 | pass | fail (63.002 deg) | yes | yes, "at its limit" | no |
| d2 | 1.397 | pass | fail (63.034 deg) | no | no | no |
| a, d3 | 1.500 | fail | pass | yes | no | no |
| b fixed | 1.500 | pass | pass | yes | no (R8) | no (R8) |
| c2 | 1.335 | fail | fail | no | no | no |

- *Criterion fixed before the run: yes, as far as the history can show.* `CRITERION`, `verdicts` and `choose` are in the first P9b commit (`909f7bd`, 00:03 UTC). The diff to the run commit (`7800477`, 00:30) touches the handling of a shape that holds the gear on no length, the dates in paths and nothing in the criterion (read from `git diff`). The record is from a clean tree at `7800477`. A trial run between the two commits is implied by the second commit's message (F-10); the criterion did not change after it.
- *The choice follows it: yes.* Among the six eligible, c3 has the largest climbing h, above h_T 1.05.
- *F-1.* c3 passes "at its limit" on fit and on overturn: its sponson length and track factor are measured rules, and the design converged under PD-26's 0.5 % tolerance, so the misses are the tolerance (length used 1.99688, measured 1.99766). The misses are tiny: 0.004 in on a 1.0 in clearance that is itself a margin, and 0.0002 deg. A sponson about 0.1 in longer closes the first (arithmetic: 0.08 % of 11.3 ft). I judge the clause reasonable engineering and the choice of c3 physically right: c1, the best candidate that passes the plain gates, climbs to 1.211 against 1.360.
- But three things must be put right before Gate C:
  1. PD-29's text says the choice was made "by the criterion" and does not say that c3 fails two of its own gates on its last design and is admitted by the tolerance clause. The P9b report shows it in the table ("yes / no (1.00 in); at its limit"); the decision should say it in a sentence. I did not edit the decision (PD texts are kept as written); the owner or P10 adds a dated note.
  2. r1 inherits both misses (read from `reruns/reruns.json`: main-wheel boxes 0.99609 in; overturn 63.00061 deg). The r1 report and the handoff report them as failed rows. Gate C's pass criterion needs each acceptance row "inside its tolerance or explained and carried by a ruling". So either the owner rules that PD-26's convergence tolerance covers the two rows, or the limit of three passes is lifted for one closing pass with the measured length and track factor. The second costs a full re-record of r1 (several hours of compute) for a change of about 0.1 in of sponson.
  3. A sturdier rule for a future re-size: size with the measured value plus the tolerance, so a converged design passes its own gate. This is a design change to P9b's rule and was not made here.
- *Engineering judgement on the candidates.* (a) and the wing: the fit failures are geometric and convincing (a 7 ft leg against a 1.8 ft body half-width; a 12.8 in wing depth against a 20 in tyre). (b) fixed faired gear climbs best and is excluded only by R8 and PD-3; that is the owner's to relax, and it is on the Gate C list. The front of the Pareto table is flat: shapes from length 1.65 to 1.91 climb to 1.227 to 1.237 on r0 with findings, so the exact shape matters little and a shorter sponson would cost almost nothing in the criterion. That is worth knowing if F-3's sensor masking matters.

## 5. r1's numbers against their records

Records under `runs/task12/pd/2026-11-29/p9b/`. Every record there and under `2026-11-28/` carries a commit that is an ancestor of HEAD, `git_dirty` false at start and at end (22 records checked by script).

| Number (r1 report, handoff section 2) | Record and key | Read | Check |
|---|---|---|---|
| W0 3,690.0 lb, fuel 1,094.2 lb, empty 2,095.8 lb | `pass3/r1/design_pusher.json` | 3,689.978, 1,094.206, 2,095.769 | recomputed: `stage3_perf.rebuild` reproduces fuel and the five powers to the last digit; a fresh Stage 1 at 10.8125 h with `ledger_r1b.yaml` gives 3,689.967 lb (0.011 lb off, the weight iteration's tolerance) |
| L_sized 10.8125 h | `pass3/r1/robust_candidate.json` | 10.8125 | read |
| span 47.65 ft | design record | 47.652 | read |
| R5 guarantee 1.0508, R7 1.1561, R5 0.4039, LD 1.6051, reserve 0.5314 | `robustness/info_gap.json` `h_hat` | 1.05084, 1.15613, 0.40393, 1.60510, 0.53137 | recomputed at the recorded worst points (see Verdict). The full study was not run again (about 1 h) |
| mode scans 1.0509 and 1.1293 | `robustness/robustness.json` `modes` | 1.05090, 1.12927 | read |
| step doubling +0.032 %, +0.031 % | `robustness.json` `step_doubling` | 3,689.98 to 3,691.15 and 3,691.13 lb | arithmetic: 0.0317 %, 0.0314 % |
| power margin 0.3649 | design record, ceiling power 285.80 of 450 hp | 0.36489 | arithmetic |
| service ceiling 30,184 ft | design record | 30,183.7 | read; the fresh Stage 1 gives 30,183.7 |
| static margin, P4's route, 0.1015 / 0.0985 | `reruns/reruns.json` `p4.static_margin` | 0.10148, 0.09852 | read |
| r0's 0.0607 / 0.0374 | `2026-11-27/p4/p4.json` | 0.06066, 0.03736 | read |
| ballast 471 lb (r0: 474) | `reruns.json` `p4.ballast`; `p4b.json` | 471, 474 | read |
| sponson 11.30 x 1.71 x 2.31 ft, gear 70.67 in | design record `layout.gear_track`, `gear_length_in` | 11.302, 1.707, 2.310, 70.666 | read |
| compliance 0 of 30 fail | `checks/compliance.json` | 19 pass, 11 not tested | recomputed: identical rows |
| gusts on r1 (R9 row -1.4458) | design record `gusts` | 3.44579 at 20,000 ft, zero fuel | recomputed by hand from (14.4) to (14.8) with the record's lift slope: 3.44579 |
| CD0 +10 %: 0.9818 and 1.1455; -10 %: 1.1250 and 1.1666 | `cd0/cd0.json` | 0.98181, 1.14551, 1.12500, 1.16656 | read |
| each finding alone (PD-29 +91.0 lb, 10.944 h) | `built/built.json` `one_at_a_time` | 3,608.2 lb, 10.944 h | read; arithmetic for +91.0 |
| P5 on r1: rows 1 to 3 pass, row 4 largest 5.130 | `reruns.json` `p5` | 5.12985; margins 0.354 up, 0.254 down | recomputed with `p9_study.p5_on_r1`: equal |
| P7 on r1: spar 60.62 lb, 13.3 % | `reruns.json` `p7` | 60.6228, 0.13298 | recomputed with `p9_study.p7_on_r1`: equal |
| P8 on r1: rows 1 to 8 pass | `p8_r1/p8.json` `acceptance` | 8 pass; EP-3 6.52 kt at 23,000 ft | read |
| P3 gate 4 0.9961 in; P4 overturn 63.0006 deg | `reruns.json` | 0.99609, 63.00061 | read |
| handoff: CS-23 gusts +317 lb | `2026-11-28/p5/p5.json` `row4.cases.cs23_speeds.W0_change_lb` | 317.43 | read |
| handoff: lightest design R5 0.693; -136 ft/min | `2026-11-28/p9/diagnose/diagnose.json` | 0.69287, -136.3 | read |

**F-4 (fixed here).** `reruns.json` `p3.gates.3.verdict` is `fail` with `failing: [vertical_tail, sponsons]` (loft over Stage 1's (7.11)/(7.12) area: -11.5 % and -19.0 %). The pass printed by the r1 report is `verdict_against_r1_build_up`: the loft against a build-up that already carries the loft's factors, which can only fail if the passes did not converge. It is a convergence check, and it is the comparison Gate C's item C2 allows ("or the build-up was re-run with the loft's areas"), but the sentence did not say so. Fix: `prelim/p9r1_report.py` now prints both; the report is regenerated from the unchanged `summary.json`. No number changed.

## 6. Where a wrong number could pass silently

**P5 (loads).**

- *Formula and units.* `cs23_load_factor` is n = 1 +- k_g rho_0 U_de V a / (2 W/S) with k_g = 0.88 mu/(5.3 + mu) and mu = 2 (W/S)/(rho C a g): sea-level density with the equivalent speeds, local density in the mass ratio, speeds in ft/s, lift slope per radian, g = 32.174. This is the pre-2017 Part 23 form as I know it and as the sources file transcribes it. Stage 1's `raymer_loads.gust_load_factor` is the same expression with the mean aerodynamic chord; row 1's 1.3 % worst deviation is the chord difference only, which the record shows (deviation with the MAC: 0 to 1e-7).
- *Gust speeds.* 50 ft/s at V_C and 25 ft/s at V_D to 20,000 ft, linear to half at 50,000 ft, linear in speed between: coded as transcribed.
- *Row 2 is the real check.* I derived the plunge equation independently (acceleration = gust lift less the lift of the plunge velocity; with s in chords the plunge term carries 1/mu) and it is the one coded. The two convolutions are turned into first-order states correctly. NACA Report 1206 opened again today: the Wagner and Kussner coefficients, the gust shape and (3), (4) equal the sources file (F-12). The integrated factor is 0.2 to 0.6 % below (14.6) at the four mass ratios (read), inside the report's own stated fit error of 0.01.
- *Signs.* Down gust n = 2 - n_up. The negative limit for gusts is -1.7 (R9's -1.8 with the 0.1 g margin of B-3), for the manoeuvre -1.8. Correct.
- *Not covered, and said:* tail gust loads, pitch response, flexible wing. The lift slope is the wing's, where the rule says the aeroplane's.

**P7 (spar).**

- *Bending.* Independent estimate (arithmetic from read values): +3.8 at take-off weight, wing lift 12,717 lb at V_D, half of it at Schrenk's arm of 9.99 ft, less 3.8 times the wing, fuel and sponson-and-gear relief, times 1.5, gives a root moment near 67,000 lb ft. Record: 67,404 lb ft. The root shear follows from the same sum: 0.5 x (12,717 - 3.8 x 1,831) x 1.5 = 4,319 lb against the record's 4,318.6 lb.
- *Tail load sign.* The trim gives a tail up-load at high lift (1,140 lb at the corner speed, 648 lb at V_D on r0), so the wing carries less than n W. That is right for this aircraft: the tailplane is half the wing area and the centre of gravity is well behind the wing's aerodynamic centre. The case speed is chosen by the largest root moment, which picks V_D, where the relief is least. Conservative.
- *Caps.* The quadratic for the cap area puts the arm at the depth inside the skins less one cap thickness. Lb ft to lb in by 12. Margins of the governing cases are zero to 1e-13 by construction, as the report says.
- *F-6, the web.* Buckling governs at all 24 stations (read). (14.37) is F = K E (t/b)^2 for an isotropic plate; the code puts in the +-45 laminate's extensional modulus, 2.34e6 psi. A +-45 laminate resists shear buckling through its bending stiffnesses, which that modulus understates, so I expect the web to be heavy, not light. The web is 37.6 lb of the 55.6 lb spar (read). It is the largest single number in P7 that rests on a formula used outside its stated material, and its modulus is the one table value with no band. The fix is a line in P10 and, if the spar weight is ever used, a laminate buckling formula from an opened source. Not a wrong number in r1: the spar weight is not used.
- *F-7.* Read: Schrenk's arm on the run's stations 9.9921 ft, exact 10.0165 ft (-0.24 %); lattice 1.09 % below Schrenk's. The row-1 note already reports the 0.9 % elliptic error on the run's stations as "not judged". Acceptable for a preliminary sizing.

**P8 (envelope protection).**

- *EP-2.* Level-flight power at V_C at sea level for the lightest flown weight: 104.7 hp (read). Arithmetic check with q = 41 lb/ft^2, r0's CD0 and K, and the App. L efficiency: about 105 hp. The limit is set by the lightest weight, which needs the least power at V_C, so no heavier weight can exceed V_C on it. Correct direction.
- *EP-3.* The search starts from 1 ft/s and takes the first crossing, so a case that fails below V_C returns a negative excursion instead of hiding it. The stated value is the smallest over the flown weights up to 23,000 ft. Row 3 recomputes n at V_C plus the excursion with P5's code: 3.700 and -1.700 (read).
- *EP-4.* The dive integrates true airspeed and stops on equivalent airspeed; the drag takes lift W cos(gamma). Arithmetic check of the shortest case (45 deg, full power, 10,000 ft): 110 to 165 kt EAS is 108 ft/s of true speed in 4.17 s, 26 ft/s^2, against g sin 45 deg = 22.8 ft/s^2 plus thrust less drag. Plausible. Idle is zero thrust, which shortens nothing; the full-power case is the short one.
- *EP-5, EP-6.* 1.3 V_stall at take-off weight with P2's C_L,max: 71.6 kt against 69.3 kt (read). R16's n = 1.155 against a stall-limited 1.444 at loiter with P2's value (read).

**P9 and P9b (shared code).** I read the whole diff of `conceptual/uav.py`, `conceptual/stage1.py`, `measurement/info_gap.py` and `geometry3d/` in `780e87e..4ff4c2a`.

- Every new ledger entry is read with a default equal to the old behaviour. r0 rebuilds unchanged (tests).
- Sponson: (7.12) on the mean of width and depth; fineness on sqrt(width x depth), which is the equivalent diameter of an elliptic section; weight on Stage 1's area, drag on the loft's. Consistent.
- Tail leading-edge slopes: 4(1 - taper)/(A(1 + taper)) for the tailplane per unit span and half that for the single-panel fin; quarter-chord and 30 %-chord sweeps at 0.75 and 0.7 of it. Correct geometry.
- Integrated climb: energy height, mean rate and mean fuel flow per 1,000 ft step; a step with no rate of climb raises an error that the info-gap study counts as not flyable. Halving the step moves W0 by 0.01 lb (read: 3,691.15 against 3,691.13 lb in the two doubling cases).
- The robustness, built and CD0 commands take `--ledger`; all three recorded commands pass `data/task12/ledger_r1b.yaml`, and the info-gap study reads the ledger beside r1's record. I checked this because the default is the superseded PD-27 ledger: a run without the flag would have used the wrong sponson without an error. A guard (refuse when the design's ledger and the ledger in use differ in a stowage entry) would be cheap. Not a fault in any record.
- Overturn track factor: backs the centre-of-gravity arm out of P4's largest overturn angle and asks Stage 1's own rule for the track at 63 deg. Correct.

## 7. Tests and state

- `python -m pytest -q -p no:cacheprovider tests/task12 tests/task12_pd -W ignore` at HEAD `cc50da8` before any change: **812 passed, 1 xfailed, 0 failed**, exit 0 (600 s). Same counts as the recorded run at `28ad9c4`.
- The same command at `ed0b7bd`, after the F-4 change (one test added): **813 passed, 1 xfailed, 0 failed**, exit 0 (521 s).
- These two runs are this review's own and are not recorded under `runs/`; the recorded pytest report for Gate C is P10's to make at the gate commit.
- Commits of this review: `ed0b7bd` (F-4: generator sentence, regenerated r1 report, one test) and the commit that adds this file and the status block in `handoff.md`.
- `tests/task10` was not run (not touched; its import error is a carried item in `handoff.md`).
- Not pushed. P10 not started.

## 8. For the owner at Gate C (from this review, in order of weight)

1. **F-1:** rule that PD-26's convergence tolerance covers P3 gate 4 and P4's overturn row on r1, or allow a fourth pass. Add a dated note to PD-29 that c3 was admitted "at its limit".
2. **CD0:** r1 has a guarantee of 0.9818 with 10 % more parasite drag, and its sponson drag rests on (12.31) (F-5). Decide whether CD0 gets a band.
3. **F-3:** accept the sponsons ahead of the wing with the three open points (pitch term, sensor masking, yaw), or ask for a shorter shape from the flat part of the Pareto table.
4. **F-2:** confirm Table 14.4's two rows from the book.
5. **F-8:** confirm the `airfoil_cl_max` band around the measured value.
6. R8 and PD-3 against the fixed faired gear, as already listed.
