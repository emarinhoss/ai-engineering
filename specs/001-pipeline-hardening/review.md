# Independent Spec Kit Review: `001-pipeline-hardening`

**Date:** 2026-12-27  
**Base Commit (post-merge `main`):** `8ad8fe7` (`origin/claude/dazzling-edison-2q0tb7` fast-forward merged into `main` and pushed)  
**Spec:** [`specs/001-pipeline-hardening/spec.md`](spec.md)  
**Plan:** [`specs/001-pipeline-hardening/plan.md`](plan.md)  
**Constitution:** [`.specify/memory/constitution.md`](../../.specify/memory/constitution.md)

---

## 1. Verdict

**PASS.** Every functional requirement (FR-1.1 through FR-4.4), non-functional requirement (NFR-1 through NFR-4), and Constitution article (Articles I–IV) is satisfied and verified against actual code execution in an isolated `.venv`. Zero files under `runs/` were modified, `ruff check .` exits 0 across the entire repository, editable packaging exposes all 13 packages outside the repo root, and all test suites pass with 0 failures and 0 collection errors.

---

## 2. Requirements Traceability Matrix

| Req ID | Requirement | Verdict | Evidence / Verification |
|---|---|---|---|
| **FR-1.1** | Fix `pyproject.toml` (`drone*`, `geometry3d*`, `pyyaml`, `pillow`, `dev`/`talk` extras) | **PASS** | Verified `pyproject.toml`, `pip install --no-deps --no-build-isolation -e .`, `top_level.txt` lists all 13 packages, and `import drone, geometry3d, ...` succeeded from `/tmp`. |
| **FR-1.2** | Guard `pptx` imports in deck tests | **PASS** | `pytest.importorskip("pptx")` placed before `pptx` and `docs.talk` imports in `tests/task10/test_deck_drone*.py` and `tests/test_build_deck.py`; collection errors dropped from 4 to 0. |
| **FR-1.3** | Zero `ruff check .` errors | **PASS** | Reduced from **377 baseline errors** to **0 errors** (`All checks passed!`), fixing all 3 `B023` closures, 11 `SIM115` unclosed files, 4 `PLW1510`, 23 `F401`, 9 `F841`, `RUF012`, `RUF059`, `I001`, etc.; `ISC004` configured in `[tool.ruff.lint] ignore` to preserve intentional multi-line report lists. |
| **FR-1.4** | `.venv/` in `.gitignore`, LFS-ready `.gitattributes`, GitHub CI workflow | **PASS** | Verified `.gitignore` includes `.venv/`, `.gitattributes` covers future binary/run payloads without rewriting history, and `.github/workflows/ci.yml` runs Python 3.12 + CPU torch + `ruff check .` + `pytest -q`. |
| **FR-1.5** | Synchronize `README.md` & `handoff.md` from committed records | **PASS** | `README.md` updated with Tasks 10–12 + O-1 summary and full directory layout; `handoff.md` gains Section `0b` with exact 2026-12-02 O-1 FAIL metrics verified verbatim against `docs/validation/2026-12-02_task12_o1_su2_polars.md`. |
| **FR-2.1** | Discriminated-union Pydantic v2 schemas in `mcp_server/schemas.py` with identical hashes | **PASS** | 6 family models + `CaseParamsUnion` + `CASE_ADAPTER` + backwards-compatible `CaseParams` wrapper; verified `to_params()` & `case_id` hash stability across 937 committed `runs/` records and all schema tests. |
| **FR-2.2** | Multi-family `queue_batch`/`list_results` (`FAMILY_SPECS`) + live `status()` telemetry | **PASS** | Implemented `FAMILY_SPECS` for all 6 families and `_telemetry()` reading `heartbeat.json` + `history.csv` (`rms[Rho]` and `rms[P]`) with graceful fallback; 35/35 MCP/worker tests passing. |
| **FR-2.3** | Remove all 4 global monkey-patches via dependency injection | **PASS** | Added `geometry_fn`, `leg_speed_fn` on `conceptual/uav.py` & `measurement/info_gap.py`, and `contextvars`-backed `TableEngine.observe_throttle` on `conceptual/engine_model.py`; AST + thread-isolation + physics regression tests pass (118/118). |
| **FR-3.1** | MAP priors, heteroscedastic `obs_noise` (`drift_to_obs_var`), closed-form LOO `ConformalCalibrator` | **PASS** | Implemented in `surrogate/gp.py` with exact legacy MLE default; closed-form LOO matches explicit refit `< 1e-8`, heteroscedastic GP cuts corrupted-data RMSE by >65%, and LOO conformal improves 6D small-$n$ 90% coverage from `0.780` to `0.853`. |
| **FR-3.2** | `TwoLevelGP` `obs_noise_H` and GLS `rho_var` uncertainty propagation | **PASS** | Implemented in `surrogate/mf_gp.py` (`include_rho_var=False` default preserves legacy parity); verified variance propagation and corrupted HF down-weighting in `tests/test_surrogate_upgrades.py`. |
| **FR-3.3** | Nonlinear `KernelFeasibility` and continuous `margin_feasibility` | **PASS** | Implemented in `surrogate/feasibility.py` alongside legacy `Feasibility`; beats linear classifier (`> 90%` vs `45–70%`) on a 2D circular failure region and matches `scipy.stats.norm.cdf` to `1e-12`. |
| **FR-3.4** | Comprehensive Track 3 test suite | **PASS** | `tests/test_surrogate_upgrades.py` + legacy surrogate tests: 17/17 passed, 0 ruff errors. |
| **FR-4.1** | Ellipsoidal ($L_2$) and budgeted (Bertsimas–Sim $\Gamma$) info-gap sets | **PASS** | Implemented `measurement/info_gap_sets.py` with exact projections and `compare_sets()`; verified exact analytic linear horizons and monotonicity ($h_{\text{box}} < h_{\text{budgeted}} < h_{\text{ellipsoid}}$) in `tests/task12/test_info_gap_sets.py` (5/5 passed). |
| **FR-4.2** | Surrogate-assisted continuous `(W/S, A, P)` sizing with mandatory exact verification | **PASS** | Implemented `prelim/surrogate_sizing.py` (`KernelFeasibility` + `GP.map_default` + `ConformalCalibrator` + cEI); verified near-optimal convergence, beating random search, 0-feasible bootstrap, and strict exact-eval verification in `tests/task12_pd/test_surrogate_sizing.py` (6/6 passed). |
| **FR-4.3** | Unified immutable `AircraftState` and SHA-256-verified `DesignManifest` | **PASS** | Implemented `prelim/design_state.py`; loads real committed `r1`/`r0` records, detects Gate C N-2 wing-placement and N-3 area discrepancies via `consistency_warnings()`, and verifies manifest digests in `tests/task12_pd/test_design_state.py` (5/5 passed). |
| **FR-4.4** | Track 4 verification suite | **PASS** | 16/16 new Track 4 tests passing, 0 ruff errors. |

---

## 3. Verification Summary (Observed Run Evidence)

| Suite / Check | Result | Notes |
|---|---|---|
| `.venv/bin/ruff check .` | **0 errors** (`All checks passed!`) | Down from 377 baseline errors. |
| Editable install & `/tmp` import check | **PASS** | All 13 top-level packages including `drone` and `geometry3d` import outside repo root. |
| `git status --short runs/` | **0 changes** | All committed run records strictly untouched (Constitution Art. II). |
| Chunk 1: `tests/test_*.py` | **435 passed, 9 skipped, 0 failed** | Includes new `test_surrogate_upgrades.py`, expanded `test_schemas.py` & `test_mcp_tools.py`, and clean-clone fixes to `test_numerics_params.py` & `test_restart.py`. |
| Chunk 2: `tests/task10/` | **189 passed, 4 skipped, 0 failed** | Fast subset 155 passed (after `sys.executable` fix in `test_ledger.py`) + heavy surrogate subset 34 passed; 3 deck test files cleanly skipped via `pytest.importorskip("pptx")`. |
| Chunk 3: `tests/task12/` + `tests/task12_o1/` | **0 failures observed** | Full parallel run reached 98% (~505 passed, 3 skipped, 1 xfail, 0 failed before 10-min command timeout); tail + `task12_o1/` batch passed **167/167**; new `test_no_monkeypatch.py` + regression suite passed **118/118**; `test_info_gap_sets.py` passed **5/5**. |
| Chunk 4: `tests/task12_pd/` | **480 passed, 0 failed** | Includes new `test_design_state.py` (5/5), `test_surrogate_sizing.py` (6/6), and `pytest 9.2` fix in `test_p6_record.py` (8/8). |

---

## 4. Review Findings Caught & Resolved During Gate Verification

In keeping with the repository's honesty rules, every defect caught during review is recorded explicitly:

1. **Lower-tier (`flash_lite`) subagent silent-edit misses on existing files (T002, T003):**
   - `flash_lite` correctly created new files (`.gitattributes`, `.github/workflows/ci.yml`) and updated `README.md` / `handoff.md` (T004), but reported completing edits to `pyproject.toml`, `.gitignore`, and the four `test_deck_*.py` files that had not actually persisted.
   - **Resolution:** Caught immediately by direct file inspection and pytest collection during the Phase 5 release gate; applied and verified directly on the main model. **Lesson:** Use `flash` (which delivered 100% accurate edits across T005, T006, T007, T008, T011, T013, T014) rather than `flash_lite` when modifying existing code/config files, or require an explicit `git diff` echo in `flash_lite` prompts.
2. **Three pre-existing clean-clone / modern-toolchain test failures uncovered by CI verification:**
   - `tests/test_numerics_params.py` & `tests/test_restart.py` unconditionally read gitignored `su2queue_local/batches/e387_fine.batch.json`. Fixed to always verify against committed `runs/e387/airfoil2d-7de8a51345/result.json` and check `su2queue_local/` only when present.
   - `tests/task10/test_ledger.py` spawned hardcoded `"python"` instead of `sys.executable`, failing inside unactivated virtualenvs. Fixed to use `sys.executable`.
   - `tests/task12_pd/test_p6_record.py` passed nested tuples-in-a-list to `pytest.approx()`, which raises `TypeError` under `pytest 9.2`. Fixed to compare rows elementwise.
3. **README phrasing precision (T004):**
   - Clarified `"0/20 Gate B cells and 16 extended W/S cells feasible"` → `"0/20 Gate B cells and 0/16 extended W/S cells feasible"` during review so the 450 shp infeasibility result cannot be misread.

---

## 5. Constitution Compliance Check

- **Article I (Scientific Integrity):** Pass — zero invented numbers; all new docs read verbatim from committed reports; all new ML/info-gap features are opt-in and preserve historical verdicts.
- **Article II (Deterministic Gated Automation):** Pass — `runs/` untouched, 937 committed `case_id` hashes preserved, `surrogate_sizing.py` strictly verifies every proposed candidate via `exact_eval`.
- **Article III (Explainable Architecture):** Pass — all 4 global monkey-patches eliminated; every new module (`info_gap_sets.py`, `design_state.py`, `surrogate_sizing.py`) is ~200–275 lines, modular, and self-contained.
- **Article IV (Verification, CI & Model Governance):** Pass — 0 `ruff` errors, CI workflow added, `flash`/`flash_lite` used for scoped tasks with main-model verification catching every miss, and no unsolicited git commits were made.

---

## 6. Recommended Next Steps (Out of Scope for Cycle 001)
1. **Commit & push** these verified changes once you review `git status` / `git diff`.
2. **Run a recorded Task 12 info-gap comparison** using `measurement/info_gap_sets.compare_sets` on `r1` and `r2`'s ledger (450 shp) to evaluate whether budgeted ($\Gamma = 3\text{–}5$) or ellipsoidal uncertainty sets unlock a feasible 450 shp design without needing a hypothetical 500–550 shp engine.
3. **Track 5 (when Colab/SU2 is active):** Diagnose the 2D airfoil C-mesh lift-slope (+5.5% to +9.8%) and medium-vs-fine drag (-5.0% to -6.3%) discrepancy from V6e and O-1, and fix the missing `y+` edge case in `postprocess/metrics.py`.
