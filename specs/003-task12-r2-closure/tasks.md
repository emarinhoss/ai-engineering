# Task Breakdown: `003-task12-r2-closure`

- [x] T301 [main] Parameterize `prelim/r2_checks.py` for non-destructive run roots (`--root`) and ellipsoidal/budgeted robustness records while preserving default paths.
- [x] T302 [main] Implement `prelim/r2_ellipsoid_closure.py` (`passes`, `checks`, `report`, `all`) reusing `r2_resize`, `p9_study`, `r2_checks`, `stage1_compliance`, `vn_check`, `stage3_perf`, and `info_gap_sets`.
- [x] T303 [main] Run PD-26 loft-converged sizing passes (`passes`) and full preliminary-design & Gate B/C verification (`checks`) under `runs/task12/pd/2026-12-27/r2_closure/`.
- [x] T304 [main] Generate `docs/validation/2026-12-27_task12_r2_closure.md` strictly from recorded JSONs and verify all rows honestly.
- [x] T305 [flash] Write unit & record-consistency tests in `tests/task12_pd/test_r2_closure.py` covering `r2_checks`, convergence, horizons, compliance matrix, and report reproducibility.
- [x] T306 [main] Run `ruff check .`, pytest on all affected suites, write `specs/003-task12-r2-closure/review.md`, and mark tasks complete.
