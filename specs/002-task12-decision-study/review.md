# Spec 002 Review: `002-task12-decision-study`

**Status:** Complete & Verified
**Date:** 2026-12-27
**Base Commit:** `f0ebbb2a27`

## 1. Deliverables Audited

| Artifact | Purpose | Status |
|---|---|---|
| `.github/workflows/ci.yml` | Fix CI run `#52151127445`: `fetch-depth: 0` for git-history tests + `-n 1` on `core` shard | Verified |
| `measurement/info_gap_sets.py` | Backwards-compatible `refine_sweeps=2` parameter on `robustness_horizon` and `compare_sets` | Verified |
| `prelim/surrogate_sizing.py` | Backwards-compatible `eval_batch` callback for parallel batch evaluation in `run_surrogate_sizing` | Verified |
| `prelim/task12_decision_study.py` | End-to-end CLI (`r1-sets`, `resize-450`, `surrogate-box`, `report`, `all`) with 4-core fork-pool parallelism | Verified |
| `runs/task12/pd/2026-12-27/decision_study/` | Recorded JSON outputs (`r1_sets.json`, `resize_450.json`, `surrogate_box.json`), `manifest.yaml`, and logs | Verified |
| `docs/validation/2026-12-27_task12_decision_study.md` | Validation report rendered strictly from recorded JSON files (byte-for-byte reproducible) | Verified |
| `tests/task12_pd/test_decision_study.py` | 9 deterministic unit & record-consistency tests (authored by `flash` subagent, verified on main) | Verified |

## 2. Key Quantitative Findings (Verbatim from Recorded JSONs)

No physical band in `data/task12/ledger_r2.yaml` (`sha256: 8eed250ec407...`, 62 uncertain variables) was altered, and no pre-existing record under `runs/` was modified.

1. **Q1 — Committed `r1` (450 shp M250-B17F, `W0 = 3690.0 lb`) under `r2`'s ruled bands (`r1_sets.json`):**
   - Legacy $L_\infty$ `box`: `R5 = 0.9668`, `cliff = 1.0156`, `R7 = 1.1035` -> **FAIL** Gate B.
   - Budgeted ($\Gamma \in \{3, 5, 8, 12\}$): `R5` = `2.2656`, `1.8848`, `1.4844`, `1.2012`; all **PASS** Gate B and $h_T = 1.05$.
   - Ellipsoidal ($r \in \{1, 2, 3\}$): `R5` = `2.5000`, `1.7676`, `1.2988`; all **PASS** Gate B and $h_T = 1.05$.
2. **Q2 — Real 450 shp M250-B17F re-size with `ledger_r2.yaml` (`resize_450.json`):**
   - All **6 of 6** budgeted and ellipsoidal sets achieved **7/7 feasible `(W/S, A)` cells** at real 450 shp (no photo-scaling).
   - Lightest geometry across all 6 sets is `(W/S = 13, A = 7)`:
     - `budgeted_gamma_3`: `W0 = 3292.3 lb`, `L_sized = 8.0000 h`, verified `R5 = 1.8652`, `cliff = 2.4121`, `R7 = 2.0898`.
     - `budgeted_gamma_5`: `W0 = 3292.3 lb`, `L_sized = 8.0000 h`, verified `R5 = 1.4160`, `cliff = 2.1289`, `R7 = 1.9238`.
     - `budgeted_gamma_8`: `W0 = 3292.3 lb`, `L_sized = 8.0000 h`, verified `R5 = 1.0742`, `cliff = 1.6992`, `R7 = 1.7871`.
     - `ellipsoid_r_1`: `W0 = 3292.3 lb`, `L_sized = 8.0000 h`, verified `R5 = 2.4902`, `cliff = 2.5000`, `R7 = 2.5000`.
     - `ellipsoid_r_2`: `W0 = 3292.3 lb`, `L_sized = 8.0000 h`, verified `R5 = 1.3770`, `cliff = 1.9629`, `R7 = 1.9629`.
     - `ellipsoid_r_3`: `W0 = 3361.9 lb`, `L_sized = 8.6094 h`, verified `R5 = 1.0449` (lower bracket of `h_tol = 0.01` around `1.05`), `cliff = 1.3965`, `R7 = 1.7285`.
3. **Q3 — Continuous `(W/S, A, P)` surrogate sizing under the unchanged $L_\infty$ box rule (`surrogate_box.json`):**
   - `min_power` (20 exact evals, `6/20` feasible): **492.41 shp** (`W/S = 12.27`, `A = 8.71`, `W0 = 4152.9 lb`, `L_sized = 12.2188 h`, `worst_h = 3.507 h`, `worst_cliff = 0.9933`), resolving the continuous power threshold inside the discrete 475–500 shp gap.
   - `min_weight` (20 exact evals, `12/20` feasible): **4012.7 lb** at **559.19 shp** (`W/S = 15.39`, `A = 8.74`, `L_sized = 11.0625 h`, `worst_h = 3.511 h`, `worst_cliff = 0.9599`), confirming no hidden low-weight valley exists below ~4,000 lb under the strict 62-variable box rule.

## 3. Defects Caught & Fixed During Execution

1. **Non-linear ellipsoid corner missed by `refine_sweeps=0`:** Independent post-verification (`refine_sweeps=1`) caught that `ellipsoid_r_3`'s unrefined `L = 8.0000 h` (`3292.3 lb`) candidate verified at `R5 = 0.9473 < 1.05`. Enabling `refine_sweeps=1` inside `_size_450_cell_for_set` and re-sizing `ellipsoid_r_3` cleanly grew it to `L = 8.6094 h` (`3361.9 lb`, verified `R5 = 1.0449`).
2. **Forked worker engine-table order bug caught by `rebuild_record`:** In `_evaluate_box_exact_fuel`, calling `rs.engine_table()` before `rs.use_engine_as_is(True)` loaded `tp100_table.json` on first worker call; `stage3_perf.rebuild_record` caught the 450 lb fuel mismatch immediately. Reordering initialization fixed it cleanly.
3. **Hardcoded variable count in report prose:** Replaced `"37"` with dynamic `r1_rec['n_uncertain_variables']` (`62`) from `data/task12/ledger_r2.yaml`.

## 4. Verification Results

- `.venv/bin/ruff check .`: **All checks passed!**
- `.venv/bin/pytest -q tests/task12/test_info_gap_sets.py tests/task12_pd/test_decision_study.py tests/task12_pd/test_design_state.py tests/task12_pd/test_surrogate_sizing.py tests/task12_pd/test_r2_resize.py tests/task12_pd/test_stage1_return.py`: **49 passed in 36.94s**.
- `git status --short`: Confirms zero edits to pre-existing `runs/` records or `data/task12/ledger_r2.yaml`.

## 5. Constitution & Scope Compliance

- **Article I (Open Sources & Exact Numbers):** Every table value in `docs/validation/2026-12-27_task12_decision_study.md` is generated directly from recorded JSONs and locked by `test_report_reproducibility`.
- **Article II (Exact Verification):** All surrogate winners are exact-verified at 1/32 h `L_sized` precision via `Built.hours_detail`, `transit_power_ratio`, and `stage1.compliance`.
- **Scope Caveats Preserved:** Newly sized points have not undergone 3D loft re-measurement (PD-26), P4 stability/overturn checks, or SU2 CFD polars (O-1 remains FAIL).
