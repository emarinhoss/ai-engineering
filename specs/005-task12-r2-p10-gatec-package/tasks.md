# Task Breakdown: `005-task12-r2-p10-gatec-package`

- [x] T501 [main] Generate clean-tree `r2` 3D loft STL + record (`runs/task12/pd/2026-12-29/r2_p10/loft/{loft.stl,loft.json,loft.log}`) from committed `r2_closure` design at clean HEAD `f99646e` (wetted check `0`, `pass`).
- [x] T502 [main] Record owner rulings **PD-38** ($L_2$ ellipsoid $r=3$ `r2` closure at `W/S=13, A=7`, real 450 shp M250-B17F) and **PD-39** (O-1 SU2 SST scope ruling) in `docs/specs/00_decisions.md` and `data/task12/pd_r2_closure_rulings.yaml`.
- [x] T503 [main] Adapt `prelim/r2_report.py` for `runs/task12/pd/2026-12-27/r2_closure/` (`ellipsoid_r_3` multi-set robustness table, PD-37..PD-39 decisions/dispositions, Phase 2C O-1 SU2 status, configurable CLI defaults pointing at `2026-12-29` outputs) and update the module docstring while keeping legacy defaults backwards-compatible with `test_r2_record.py`.
- [x] T504 [main] Render all 5 `r2` loft figures + sidecar JSONs (`docs/validation/figures/2026-12-29_task12_preliminary_design_r2/`) and generate `docs/validation/2026-12-29_task12_preliminary_design_r2.md` and `docs/reviews/2026-12-29_task12_gateC_r2.md`.
- [x] T505 [flash] Add comprehensive unit & artifact-integrity tests in `tests/task12_pd/test_r2_report.py` (facts, checklist C1–C14, multi-set robustness honesty, PD-38/PD-39 coverage, figure sidecar hashes, byte-for-byte report/brief reproducibility, baseline immutability).
- [x] T506 [main] Update `handoff.md`, write `specs/005-task12-r2-p10-gatec-package/review.md`, and run `ruff check .` + full `pytest` verification.
