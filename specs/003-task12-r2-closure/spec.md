# Spec 003: Task 12 Real 450 shp `r2` Closure Under Ellipsoidal Uncertainty Ruling

## 1. Objective
Close the open Task 12 Gate C action (re-sizing to design of record `r2` under `data/task12/ledger_r2.yaml`, owner rulings PD-31 to PD-36) using the real **450 shp Rolls-Royce M250-B17F** engine (no photo-scaling) and **zero narrowing of any physical uncertainty band**, by applying the Spec 002 finding that $L_2$ ellipsoidal ($r = 3$, $3\sigma$ RSS) and Bertsimas–Sim budgeted ($\Gamma = 8$) sets yield feasible 450 shp designs at `(W/S = 13, A = 7)`.

## 2. Scope & Invariants
1. **Immutable historical records:** Never modify `data/task12/ledger_r2.yaml`, `runs/task12/pd/2026-11-29/p9b/`, `runs/task12/pd/2026-11-30/r2/`, or `runs/task12/pd/2026-12-01/stage1_return/`.
2. **Real engine only:** `P = 450.0 shp` RR M250-B17F as-is (`use_engine_as_is(True)`, `use_photo_scaled_chosen(False)`).
3. **Full PD-26 loft convergence:** Measure the 3D loft, tank volume, aft extension, P4 Multhopp factor (including GC-9 `(3.7)` sponson pitch term), and GC-1 padded sponson length and main-gear half-track on the sized `(13, 7)` aircraft, iterating passes until every measured geometry input converges within PD-26 tolerances (`0.5%` ratio, `0.02 ft` length).
4. **Full preliminary-design & Gate B/C verification:** Run P3 gates, P4 stability/overturn/tipback/ballast, P5 loads, P7 spar, P8 envelope protection, Stage 1 compliance, V-n, Stage 3 performance, NR-13 step-doubling, Gate 4 exact clearance, Multhopp `(3.7)` / `(3.7)+(3.10)` stability sensitivity, field-by-field `r1 -> r2` attribution (`built`), and the full R1–R19 compliance matrix.
5. **Honest reporting:** Every number in `docs/validation/2026-12-27_task12_r2_closure.md` is generated directly from recorded JSON files under `runs/task12/pd/2026-12-27/r2_closure/`. Any failing check is reported verbatim as FAIL.

## 3. Acceptance Criteria
- **AC-1:** Converged real-450-shp `r2` (`W/S = 13, A = 7`) passes PD-26 loft measurement convergence (`all within == True` and GC-1 `sized_with_at_least_measured == True`).
- **AC-2:** Verified robustness horizons on the converged `r2` meet $h_T = 1.05$ (within `h_tol = 0.01`) on `R5_guarantee` and $h \ge 1.0$ on `R7` under `ellipsoid_r_3` (and cross-checked under `budgeted_gamma_8`, `ellipsoid_r_2`, `budgeted_gamma_5`, and legacy `box`).
- **AC-3:** All Gate B/C checks (`reruns`, `clearance`, `stability`, `built`, `compliance`, `vn`, `stage3`, `p8`, `step_doubling`) execute cleanly on real records with zero crashes, exercising and fixing any defects in `prelim/r2_checks.py`.
- **AC-4:** `docs/validation/2026-12-27_task12_r2_closure.md` reproduces byte-for-byte from recorded JSONs and passes automated unit/consistency tests in `tests/task12_pd/test_r2_closure.py`.
