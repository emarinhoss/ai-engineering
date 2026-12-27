# Implementation Plan: `002-task12-decision-study`

**Spec:** [`specs/002-task12-decision-study/spec.md`](spec.md)  
**Constitution:** [`.specify/memory/constitution.md`](../../.specify/memory/constitution.md)

---

## 1. Architecture & Reuse

Zero duplicated physics: every evaluation calls existing validated modules directly:
- **Built aircraft & physics:** `measurement.info_gap.Built`, `measurement.info_gap.uncertain_variables`, `measurement.info_gap.transit_power_ratio`, `measurement.robust_sizing.sized_aircraft_guess`, `measurement.robust_sizing.evaluate_candidate_sets`, `measurement.robust_sizing.photo_scaled`, `prelim.p9_r1.ledger_in_use`, `prelim.stage1_return.start_sets`.
- **Uncertainty sets:** `measurement.info_gap_sets.{compare_sets, robustness_horizon, worst_case, oat_sensitivities}`.
- **Unified state & manifest:** `prelim.design_state.{AircraftState, DesignManifest}`.
- **Continuous surrogate optimization:** `prelim.surrogate_sizing.run_surrogate_sizing`.

### Exact Scoring Definitions for `info_gap_sets`
1. **R5 guarantee (`r5_guarantee`):** `score(th) = built.fuel_at(th, need - R5_SLACK_H)` with `limit = built.d["fuel_lb"]`.
   - Returns `(fuel_lb_needed, None)` if flyable, `(inf, reason)` if unflyable.
   - Monotone in $h$ (if unflyable or over fuel budget at $h$, remains violated at all $h' \ge h$), matching `info_gap.py`'s exact `R5_guarantee` criterion!
2. **R5 cliff (`r5_cliff`):** `score(th) = info_gap.transit_power_ratio(built, th)` with `limit = 1.0`.
3. **R7 take-off (`r7_to`) & landing (`r7_ld`):** `score(th) = built.field_detail(th, which=("TO",))["TO"]` (and `"LD"`) with `limit = L["field_length_ft"]` (2,500 ft).
   - `R7 = min(h_hat(r7_to), h_hat(r7_ld))`.

### Handling `r1` Evaluated Against `r2`'s Ledger (Question 1)
`r1`'s record (`runs/task12/pd/2026-11-29/p9b/pass3/r1/design_pusher.json`) has `r1`'s built geometry, `W0 = 3,690.0 lb`, `fuel = 1,094.2 lb`, `bhp_sl = 450 hp`, and `V_C = 110 kt EAS`.
To test **`r1` under `r2`'s ruled bands**:
- Load `Built(R1)` (reproducing `r1` cleanly) and take `variables = info_gap.uncertain_variables(r2_entries)` (from `data/task12/ledger_r2.yaml`, which adds `cd0_factor` $\pm 10\%$, re-centered `airfoil_cl_max`, `shaft_lb_per_ft` `[2, 10]`, and P1's five bands — 55+ ledger entries, 37+ banded variables + 2 engine multipliers).
- Note: `r1` was built with `r1`'s nominal `sponson_length_factor` and `main_gear_half_track_factor` (unpadded), so `Built(R1)` keeps `r1`'s exact built nominal state (`cd0_factor = 1.0`, `airfoil_cl_max = 1.41777`, `shaft_lb_per_ft = 5.0`) while applying `r2`'s full ruled uncertainty bands around those nominals! We also verify that `Built(R1)` at `nominal_theta` matches `r1`'s recorded nominal endurance and field lengths to machine precision.

### Question 2: Exact 450 shp Sizing Under Budgeted & Ellipsoidal Sets
For candidate `(W/S, A)` at fixed `P = 450.0` shp with `data/task12/ledger_r2.yaml`:
- Test a focused set of promising cells from the 2026-12-01 Stage 1 return (`(11, 9)`, `(12, 9)`, `(12, 10)`, `(13, 8)`, `(13, 9)`, `(13, 10)`, `(13, 7)`).
- For each cell, bisect `L_sized` in `[8.0, 14.0]` h (at `tol = 0.0625` h = 1/16 h) to find the smallest `L_sized` that:
  1. Closes Stage 1 with `data/task12/ledger_r2.yaml` at 450 shp (`power_ok` and 0 Stage 1 compliance failures), AND
  2. Meets `worst_case(r5_guarantee, h=1.05) <= fuel_lb` and `worst_case(r7, h=1.00) <= 2500 ft` for the target uncertainty set (`budgeted` at $\Gamma \in \{3, 5, 8\}$ and `ellipsoid` at $r \in \{1.0, 2.0, 3.0\}$).
- Then compute full horizons (`r5_guarantee`, `r5_cliff`, `r7_to`, `r7_ld`) on the lightest feasible 450 shp design for each uncertainty geometry!

### Question 3: Continuous Surrogate Sizing Under Box Start Sets
Using `prelim/surrogate_sizing.run_surrogate_sizing` with `n_init = 16`, `n_rounds = 24` (40 exact evaluations per run, `n_candidates = 1024`, `seed = 20261227`) over continuous bounds `W/S in [11.0, 16.0]`, `A in [7.0, 10.5]`, `P in [450.0, 560.0]`:
- Exact evaluator wraps `robust_sizing.evaluate_candidate_sets(P, W_S, A, E_start, C_start, need=3.5, cache_={}, vc_rule=rs.VC_RULE)` under `p9.ledger_in_use(LEDGER_R2)` with `rs.use_engine_as_is(True)` and `rs.use_photo_scaled_chosen(True)` (when `P != 450`).
- **Run 3a (Min-Power):** `objective = power_hp` if `row["ok"] and not row["failed"]` else `inf`.
- **Run 3b (Min-Weight):** `objective = row["W0_lb"]` if `row["ok"] and not row["failed"]` else `inf`.
- Verify the best discovered continuous designs with `robust_sizing` mode check / `info_gap_sets` and compare directly against the 2026-12-01 discrete grid!

---

## 2. Model Allocation
- **Main model (`inherit`):** Spec 002 authoring, core study runner `prelim/task12_decision_study.py`, execution of recorded runs, validation report verification, and final `specs/002-task12-decision-study/review.md`.
- **`flash` subagent:** Unit tests `tests/task12_pd/test_decision_study.py` verifying schema, manifest integrity, report-to-record exact number match, and fast synthetic execution.
