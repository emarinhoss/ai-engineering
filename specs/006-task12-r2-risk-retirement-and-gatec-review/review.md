# Review: Spec 006 (`006-task12-r2-risk-retirement-and-gatec-review`)

**Date:** 2026-12-29
**Scope:** Gate C Entry Criterion 3 closure (`cc86ee7` pytest record), verbatim independent Gate C review of `r2`, and open-risk retirement for PD-34 (turret optical masking & $C_{n_\beta}$ directional stability), PD-33 (pusher drive-shaft sizing), and `closure_state.json`'s `0.112 ft` wing-LE offset.

## 1. Deliverables Verified

1. **Gate C Entry Criterion 3 closed (`cc86ee7` clean-tree pytest record):**
   - `runs/task12/pd/2026-12-29/r2_p10/pytest/{junit.xml,tree.txt,pytest.log}`: `1065 passed, 1 xfailed, 0 failed, 0 errors, 3 skipped`, `exit 0`, `dirty_lines_outside_this_folder 0`.
   - `docs/reviews/2026-12-29_task12_gateC_r2.md` regenerated via `.venv/bin/python -m prelim.r2_report gatec --closure`; Entry Criterion 3 flipped from `not yet` to **`yes`**.
2. **Independent Gate C Review of `r2`:**
   - Published verbatim at `docs/reviews/2026-12-29_task12_gateC_r2_independent_review.md` (with Spec 006 postscript).
   - Verified 24/24 numerical spot-checks against raw JSON records; recommended **"Pass with actions"** (`AC-1` now closed; `AC-2` `gateA.json` multi-set schema fix, `AC-3` owner confirmation of `R5_guarantee = 1.0449` vs `h_T = 1.05` & `0.112 ft` wing-LE delta, and `AC-4` stale labels + C14 provenance documentation on the 8 `r2_ellipsoid_closure.py` JSON files remain open).
3. **Open-Risk Retirement (`prelim/r2_risk_checks.py`, `runs/task12/r2_risks/risk_checks.json`, `docs/validation/2026-12-29_task12_r2_risk_retirement.md`):**
   - **3a-1 Sponson turret masking:** `1.92%` lower hemisphere occluded from turret centre (`0.37%` from bottom lens), `98.08%` clear, `±108°` forward and `±85°` nadir clear; `99.99%` / `100.00%` STL vs analytical ellipsoid agreement. Figure: `docs/validation/figures/2026-12-29_task12_r2_risks/turret_masking.png`.
   - **3a-2 Directional stability ($C_{n_\beta}$):** **Genuine PD-34 finding flagged for detailed design.** Independent DATCOM (`-0.0413 /rad`) and Munk (`-0.0393 /rad`) fuselage terms agree within 5%. Without sponsons, `r2` passes `0.0573 /rad` (`+0.0642 /rad`). Forward sponsons (`-0.0093 /rad`, `18.3%` of body instability) keep `r2` statically weathercock-stable (`C_{n_\beta} > 0`) but pull it below `0.0573 /rad`: `+0.0550 /rad` nominal DATCOM (`+2.2%` / `+0.7 ft²` `S_v` growth to recover) and `+0.0414 /rad` conservative without HT endplate (`+17.3%` / `+5.7 ft²` `S_v` growth or an equivalent ventral fin).
   - **3b Pusher drive shaft:** All 3 open-source materials (4130 steel, 7075-T6 Al, Raymer Table 14.4 CFRP) pass `SF_shear >= 1.0`, `SF_buckling >= 1.5`, `N_cr1 >= 3.83×` (`>= 7,767 rpm`) at both `2.10 ft` and the full `3.78 ft` engine-to-propeller span; installed mass (`+9 lb` hardware) is `9.99–16.70 lb`, inside PD-21's `4.21–21.04 lb` band. Figure: `docs/validation/figures/2026-12-29_task12_r2_risks/shaft_design.png`.
   - **3c Wing-LE `0.112 ft` offset:** Reconciled — Stage 1 and P4 Multhopp+`(3.7)` neutral points agree to `+0.0014 ft` (`+0.0002 MAC`); the offset is purely P4's boxed CG sitting `0.0641 ft` forward of Stage 1's fractional CG (`×1.79`), and keeping `10.0675 ft` gives `+0.010 MAC` higher stability margin and `20 lb` less ballast (`444 lb` vs `464 lb`).

## 2. Self-Audit Caught & Fixed Before Finalizing

- Fixed `loft.json` `fuselage_lines` sign (`top + bottom = 3.541 ft` instead of `top - bottom = 0.0`).
- Upgraded vertical-tail effective aspect ratio to exact USAF DATCOM Sec. 5.3.1.1 (fuselage reflection `1.45 × A_v` and root-mounted HT endplate `1.69 × A_v` based on `h_v / (2 r_1) = 2.98` at `x_vt = 25.85 ft`).
- Eliminated all hardcoded numbers from `render_report()` so every reported value and verdict is derived directly from `runs/task12/r2_risks/risk_checks.json`.
- Confirmed zero modifications to protected historical records (`data/task12/ledger_r2.yaml`, `pd_gatec_outcome.yaml`, `pd_p10_dispositions.yaml`, `o1_su2_polar_validation.yaml`, `runs/t12_o1_val/`, `runs/task12/pd/2026-11-*`, `2026-12-27/`).
