# Task Breakdown: `001-pipeline-hardening`

**Format:** `- [x] T### [P?] [US#] [Model] Description — target files`  
`[P]` = safe to run in parallel with other `[P]` tasks in the same phase (disjoint file ownership).

---

## Phase 0 — Environment & Baseline (Main)
- [x] T001 [US1] [main] Create isolated `.venv`, install dependencies, and record baseline `pytest` & `ruff` counts (377 ruff errors; 1,579 tests collected with 4 `pptx` collection errors).

## Phase 1 — Track 1: Engineering Hygiene, Packaging, CI & Docs
- [x] T002 [P] [US1] [flash_lite -> main review fix] Fix `pyproject.toml` (`drone*`, `geometry3d*`, `pyyaml`, `pillow`, `dev`/`talk` extras), add `.venv/` to `.gitignore`, add LFS-ready `.gitattributes`, and create `.github/workflows/ci.yml`.
- [x] T003 [P] [US1] [flash_lite -> main review fix] Add `pytest.importorskip("pptx")` guards to `tests/task10/test_deck_drone.py`, `tests/task10/test_deck_drone_v2.py`, `tests/task10/test_deck_drone_v3.py`, and `tests/test_build_deck.py`.
- [x] T004 [P] [US1] [flash_lite] Update `README.md` to reflect Tasks 1–12 and append the 2026-12-02 O-1 validation FAIL note to `handoff.md`.
- [x] T005 [US1] [flash] Resolve all `ruff check .` errors across the repo (`B023`, `SIM115`, `PLW1510`, `F401`, `F841`, `F541`, `I001`, `RUF059`, `RUF012`, etc.) and verify `ruff check .` exits 0 (also fixed clean-clone bugs in `tests/test_numerics_params.py`, `tests/test_restart.py`, `tests/task10/test_ledger.py`, and `pytest 9` compat in `tests/task12_pd/test_p6_record.py`).

## Phase 2 — Track 2: Core Pipeline (Schemas, Multi-Family MCP, Remove Monkey-Patching)
- [x] T006 [P] [US2] [flash] Refactor `mcp_server/schemas.py` to a Pydantic v2 discriminated union preserving exact `validate()`, `to_params()`, and `case_id` hashes across 937 committed runs; add unit tests in `tests/test_schemas.py`.
- [x] T007 [P] [US2] [flash] Remove all 4 global monkey-patches by adding explicit hooks to `conceptual/uav.py`, `conceptual/engine_model.py`, `measurement/info_gap.py`, `prelim/p3_loft.py`, `prelim/p4b_trade.py`, and `prelim/p0_baseline.py`; add concurrency/no-mutation test in `tests/task12/test_no_monkeypatch.py`.
- [x] T008 [US2] [flash] Generalize `mcp_server/queue.py` (`FAMILY_SPECS`, multi-family `queue_batch`/`list_results`) and wire live `status()` telemetry (`heartbeat.json` + `history.csv`); update `mcp_server/server.py` docstrings and add tests in `tests/test_mcp_tools.py`.

## Phase 3 — Track 3: Physics-ML Upgrades (Calibrated GP UQ, Drift Noise, Nonlinear Feasibility)
- [x] T009 [P] [US3] [main] Upgrade `surrogate/gp.py` (MAP priors, `obs_noise` heteroscedastic GP, `drift_to_obs_var`, closed-form LOO `ConformalCalibrator`) and `surrogate/mf_gp.py` (`obs_noise_H`, `rho_var` uncertainty propagation).
- [x] T010 [P] [US3] [main] Upgrade `surrogate/feasibility.py` with `KernelFeasibility` (RBF kernel logistic regression) and `margin_feasibility` while preserving legacy `Feasibility`.
- [x] T011 [US3] [flash] Write comprehensive verification tests in `tests/test_surrogate_upgrades.py` covering MAP regularization, heteroscedastic drift noise, conformal 90% coverage calibration, `TwoLevelGP` variance propagation, and nonlinear `KernelFeasibility`.

## Phase 4 — Track 4: Task 12 Upgrades (Info-Gap Sets, Unified State, Surrogate Sizing)
- [x] T012 [P] [US4] [main] Implement `measurement/info_gap_sets.py` supporting `box` ($L_\infty$), `ellipsoid` ($L_2$), and `budgeted` (Bertsimas–Sim $\Gamma$) uncertainty sets with `compare_sets()` over `info_gap.Built`.
- [x] T013 [P] [US4] [flash] Implement `prelim/design_state.py` (`AircraftState` immutable single-source dataclass + `DesignManifest` YAML loader with SHA-256 checks).
- [x] T014 [P] [US4] [flash] Implement `prelim/surrogate_sizing.py` (GP + `KernelFeasibility` continuous `(W/S, A, P)` sizing loop with mandatory exact-solver verification).
- [x] T015 [US4] [flash] Add unit tests `tests/task12/test_info_gap_sets.py`, `tests/task12_pd/test_design_state.py`, and `tests/task12_pd/test_surrogate_sizing.py`.

## Phase 5 — Full Verification & Independent Review (Main)
- [x] T016 [US1-4] [main] Run full `pytest` across all chunks, `ruff check .`, editable package install verification, and verify `runs/` is completely unmodified (`git status --short runs/` empty).
- [x] T017 [US1-4] [main] Write independent Spec Kit review report `specs/001-pipeline-hardening/review.md` checking every FR/NFR and Constitution article, and mark all completed tasks in `tasks.md`.
