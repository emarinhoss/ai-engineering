# Feature Specification: `006-task12-r2-risk-retirement-and-gatec-review`

**Status:** Approved by owner (Éder, 2026-12-29; Next Steps 1 & 3)
**Depends on:** `003-task12-r2-closure`, `005-task12-r2-p10-gatec-package`

## 1. Objective
Close Gate C Entry Criterion 3 and perform an independent Gate C audit on `r2`, while retiring the three highest-priority non-CFD open engineering risks on `r2` using open-source analytical and geometric methods:
- **Item 1 (Gate C closure):**
  - Record a clean-tree `pytest` JUnit report at Spec 005 commit `cc86ee7` (`runs/task12/pd/2026-12-29/r2_p10/pytest/{junit.xml,tree.txt,pytest.log}`) and regenerate `docs/reviews/2026-12-29_task12_gateC_r2.md` so Entry Criterion 3 is **yes**.
  - Publish a fresh, read-only **Independent Gate C Review on `r2`** (`docs/reviews/2026-12-29_task12_gateC_r2_independent_review.md`) with 18+ raw-record numerical spot-checks, independent C1–C14 checklist evaluation, pass-criterion assessment, and Gate C sign-off readiness.
- **Item 3a (PD-34 open risks — Turret Masking & Directional Stability):**
  - Exact 3D Möller–Trumbore ray-triangle occlusion map from the `r2` sensor turret against `runs/task12/pd/2026-12-29/r2_p10/loft/loft.stl` (isolating `sponson_left` + `sponson_right` from the baseline airframe), cross-checked against closed-form analytical ray-ellipsoid intersection.
  - Lateral-directional static weathercock stability ($C_{n_\beta}$) with forward sponsons via two independent open-source routes: USAF DATCOM (1978) / Raymer Ch. 16 empirical build-up and slender-body / Multhopp lateral strip integration.
- **Item 3b (PD-33 open risk — Pusher Drive-Shaft Sizing):**
  - Euler–Bernoulli first lateral whirling critical speed, torsional shear stress, thin-wall torsional buckling (Donnell/Timoshenko), and bare + installed driveline mass across 4130 steel, 7075-T6 aluminum, and owner-verified Raymer Table 14.4 CFRP at both `L_ext = 2.104 ft` and full engine-to-propeller span `L_span = 3.781 ft`, checked against PD-21's `5 lb/ft` (`[2, 10] lb/ft`) assumption.
- **Item 3c (Wing-LE `0.112 ft` Reconciliation):**
  - Exact quantitative decomposition of `x_le_stage1 = 10.0675 ft` vs `x_le_p4 = 9.9555 ft` from `r2_closure` records, proving both stations pass R13, CG envelope, and overturn gates and isolating the CG build-up delta.

## 2. Invariants
- Open-source methods only; every new physics function covered by a closed-form analytical test in `tests/task12_pd/test_r2_risk_checks.py`.
- Zero hand-typed numbers in generated reports; zero modifications to historical `runs/task12/pd/2026-11-*`, `runs/task12/pd/2026-12-27/`, `runs/t12_o1_val/`, `data/task12/ledger_r2.yaml`, or `data/task12/o1_su2_polar_validation.yaml`.
- Clean-tree PD record invariant preserved (`test_every_pd_record_starts_clean_and_has_a_log` remains 100% green).
