# Feature Specification: `005-task12-r2-p10-gatec-package`

**Status:** Approved by owner (Éder, 2026-12-29; Step A Option 1 + Step B Option 1)
**Depends on:** `003-task12-r2-closure`, `004-task12-o1-su2-audit`

## 1. Objective
Formalize the closed real-450-shp Task 12 design `r2` (`runs/task12/pd/2026-12-27/r2_closure/`) into a complete, CI-tested P10 preliminary design report, Gate C brief, and rendered 3D loft figure package, while logging the owner's two post-closure rulings:
- **PD-38:** Real-450-shp `r2` closure at `W/S = 13, A = 7` (`RR_M250_B17F`) under the $L_2$ ellipsoid $r = 3$ uncertainty set (`ellipsoid_r_3`), reporting the 62-variable $L_\infty$ box horizon alongside for full transparency.
- **PD-39:** O-1 SU2 section polar scope ruling following Spec 004 Phase 2A–2C: keep the frozen `data/task12/o1_su2_polar_validation.yaml` tolerances untouched (absolute gate remains `FAIL`), and scope steady 2D SU2 `SST V2003m + MUSCL_TURB = YES` usage in Task 12 to attached linear polars/moments and relative Reynolds-number scaling ($\Delta C_{L,\max}(\text{Re})$ anchored to NACA Report 824), keeping absolute stall $C_{L,\max}$ anchored to NACA Report 824 and `ledger_r2.yaml` bands.

## 2. Requirements & Invariants
1. **Zero hand-typed numbers:** Every aircraft, robustness, check, compliance, and SU2 diagnostic number in the generated P10 report and Gate C brief MUST be read programmatically from committed records (`runs/task12/pd/2026-12-27/r2_closure/`, `runs/task12/pd/2026-12-29/r2_p10/loft/`, `runs/t12_o1_val/`, `runs/t12_o1_diag_v2/summary.json`).
2. **Non-destructive:** Do NOT modify `data/task12/ledger_r2.yaml`, `data/task12/pd_gatec_outcome.yaml`, `data/task12/pd_p10_dispositions.yaml`, `data/task12/o1_su2_polar_validation.yaml`, `runs/t12_o1_val/`, or any historical record under `runs/task12/pd/2026-11-*` or `runs/task12/pd/2026-12-27/`.
3. **Clean-tree PD record discipline:** `runs/task12/pd/2026-12-29/r2_p10/loft/loft.json` must start from a clean committed tree (`git_dirty == False`, `tree_unchanged_during_run == True`), pass wetted-area cross-check (`<= 1e-9`), and have a sibling `loft.log`.
4. **Full honesty & transparency:** Report both `ellipsoid_r_3` and `box` horizons (`R5`, `R5_cliff`, `R7`), every open risk (shaft, CS-23 gust, turret masking, directional stability, P6 propeller failure, P3 gate 8 OpenVSP), the PD-39 O-1 absolute gate `FAIL` alongside passing Phase 2C linear/mesh metrics, and the `0.112 ft` Stage 1 vs P4 wing-LE placement note.
5. **Byte-for-byte reproducibility & CI coverage:** `prelim/r2_report.py` (`loft`, `figures`, `report`, `gatec`) must be tested in `tests/task12_pd/test_r2_report.py`, verifying that `report_text()` and `gatec_text()` reproduce the committed markdown documents byte-for-byte, all 5 rendered figures and sidecar JSONs exist and match `loft.json` hashes, and all existing `tests/task12_pd/test_p10_report.py` tests remain 100% green.
