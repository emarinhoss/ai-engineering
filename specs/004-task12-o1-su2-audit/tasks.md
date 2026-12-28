# Task Breakdown: `004-task12-o1-su2-audit`

- [x] T401 [research] Forensic audit of `runs/t12_o1_val/`, `cases/`, `geometry/airfoil2d.py`, `postprocess/`, and `tests/task12_o1/`.
- [x] T402 [flash] Implement opt-in `turb_model="SST"`, `muscl_turb`, and `conv_residual_minval` in `mcp_server/schemas.py`, `cases/config.py`, `cases/templates/{inc_sst_airfoil,inc_rans_airfoil,inc_sst_lm_airfoil}.cfg` with zero default-config drift.
- [x] T403 [flash] Harden `postprocess/tecplot.py` (dropped-`E` exponent sanitization & contextual errors) and `postprocess/metrics.py` (preserve `str(exc)` in `_wall_y_plus` notes).
- [x] T404 [main] Generate validated 8-case diagnostic batch (`designs/make_task12_o1_diagnostic.py`, `designs/task12_o1_diagnostic_batch.json`) and root-cause report (`docs/validation/2026-12-27_task12_o1_su2_root_cause.md`).
- [x] T405 [flash] Add regression & backwards-compatibility tests in `tests/task12_o1/test_o1_audit_fixes.py` and verify all `tests/task12_o1/` + `tests/test_*.py` pass.
- [x] T406 [main] Run `ruff check .`, full affected pytest suites, update `handoff.md`, write `specs/004-task12-o1-su2-audit/review.md`, and mark all tasks complete.

## Phase 2B: Diagnostic SU2 Execution & Evaluation
- [x] T407 [main] Install official `SU2` v8.2.0 Linux binary outside repo (`/home/antigravity/tools/su2/bin/SU2_CFD`) and verify `inc_sst_airfoil.cfg` + `postprocess/metrics.py` with 100-iter smoke benchmark (`261 ms/iter` serial).
- [x] T408 [main] Implement `analysis/task12_o1_diagnostic.py` (`run` / `evaluate` / `all`) and execute all 8 cases of `designs/task12_o1_diagnostic_batch.json` into `runs/t12_o1_diag/`.
- [x] T409 [main] Evaluate recorded `runs/t12_o1_diag/` results against `runs/t12_o1_val/` SA baseline and NACA Report 824 (`runs/t12_o1_diag/summary.json`, `docs/validation/2026-12-27_task12_o1_diagnostic_results.md`).
- [x] T410 [flash] Add unit & recorded-result consistency tests for `analysis/task12_o1_diagnostic.py` and `runs/t12_o1_diag/`, update `specs/004-task12-o1-su2-audit/review.md` and `handoff.md`, and run `ruff` + `pytest`.
