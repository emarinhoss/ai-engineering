# Spec 007 — Task 12 r2 3D VSPAERO Directional Stability ($C_{n_\beta}$) Sizing & Carried-Risk Retirement

- **Date:** 2026-12-30
- **Owner:** Éder
- **Baseline:** Task 12 r2 (`W0 = 3,382.5 lb`, `W/S = 13`, `A = 7`, `RR_M250_B17F` as-is, `ellipsoid_r_3`, Gate C closed by PD-40 at `271a5f8`).
- **Scope:** Execute user-ordered backlog items 5 (housekeeping: stop 15-min check-in trigger and kill idle subagents — completed), 1 (PD-34 / PD-40 detailed-design directional-stability 3D VLM/panel study and vertical-tail / ventral-fin sizing), and 4 (smaller carried risks on r2: PD-35 CS-23 gust weight cost, PD-14 P3 Gate 8 OpenVSP wetted-area diagnosis, PD-32 independent second route for `CD0`, and O-3 / P6 propeller audit and r2 sensitivity).

## 1. Objectives & Acceptance Criteria

### Part A — 3D VSPAERO Directional Stability & Tail / Ventral-Fin Sizing (PD-34, PD-40)
1. **3D solver & root-cause verification:** Run OpenVSP 3.57.1 / VSPAERO sideslip sweeps (`beta = -4, 0, +4 deg`, loiter Mach, worst payload-on aft CG `x_cg = 12.9663 ft`) across component buildup (`fus_open_diag`, `fus_closed`, `vt_isolated`, `sp_thick_isolated`, `nosp`, `baseline_spthick`), mesh refinement (`L1` and `L2`), modeling sensitivity (`dz = -0.25` vs `-0.50 ft`, thin vs thick sponsons), and angle-of-attack sweep (`alpha = 0, 2, 6, 10 deg`).
2. **Sizing trade study:** Evaluate dorsal vertical-tail span growth (`+10%`, `+20%`), dorsal chord growth (`+15%`), and aft tail-cone ventral fins (`1.00 ft` and `1.50 ft` exposed depth) at both L1 and L2, keeping the straight trailing edge ahead of the pusher propeller plane.
3. **System-level accounting:** Quantify for every candidate: 3D VSPAERO L1/L2 `C_n_beta`, `C_Y_beta`, `C_l_beta`, analytical DATCOM nominal/conservative `C_n_beta`, Raymer vertical-tail / ventral weight penalty (`ΔW`), wetted-area and `ΔCD0` penalty, CG shift (`Δx_cg`) folded back into `C_n_beta` and aft static margin (`ΔSM`), fixed-MTOW loiter endurance impact, and ground-rotation / tipback clearance (`10°` rotation, `15°` tipback) + propeller-arc clearance for ventral fins.
4. **Deliverables:** `prelim/r2_cnbeta_vspaero.py`, `prelim/r2_cnbeta.py`, record `runs/task12/r2_risks/cnbeta/cnbeta_vspaero.json`, figures `docs/validation/figures/2026-12-30_task12_r2_cnbeta/{buildup_and_mesh,sizing_trade}.{png,json}`, report `docs/validation/2026-12-30_task12_r2_cnbeta_sizing.md` (zero hand-typed numbers), and unit tests `tests/task12_pd/test_r2_cnbeta.py`.

### Part B — Smaller Carried Risks on r2 (PD-35, PD-14, PD-32, O-3)
1. **PD-35 (CS-23 gust speeds weight cost on r2):** Run EASA CS-23 Amendment 4 gust loads (`50 ft/s` at `V_C`, `25 ft/s` at `V_D`, sea level and 20,000 ft, takeoff and zero-fuel weights) and Stage 1 re-sizing at r2's cell (`W/S = 13`, `A = 7`, `RR_M250_B17F` as-is, r2's ledger) to record r2's exact `ΔW0`, `ΔWe`, `ΔW_wing`, `ΔW_structure`, and power/endurance feasibility (replacing the r0-only record).
2. **PD-14 (P3 Gate 8 OpenVSP CompGeom on r2 + root-cause diagnosis):** Run `geometry3d/openvsp_check.py` (default & fine mesh) on r2's loft, isolate the exact geometric cause of wetted-area differences vs `geometry3d/aircraft.py` on `wing`, `vertical_tail`, and `sponsons`, and quantify the exact `ΔCD0` and endurance impact on r2.
3. **PD-32 (Independent second route for `CD0` on r2):** Compute `CD0` at 20,000 ft loiter/cruise and sea level by two independent open-source routes — (a) OpenVSP 3.57.1 `ParasiteDrag` on r2's 3D `.vsp3` geometry (with explicit engine misc/cooling + leakage accounting), and (b) independent Hoerner / Torenbeek / Prandtl-Schlichting component buildup — and test whether the spread lies inside the ruled `±10%` PD-32 band.
4. **O-3 / P6 (Propeller audit & r2 sensitivity):** Run r2's operating points through `prelim/p6_propeller.py` (explicitly flagging P6's failed validation rows 3 & 5 as non-governing), diagnose the root cause of the P6 validation failures, and quantify r2 endurance, takeoff ground roll, and climb sensitivity across `f_prop ∈ [0.75, 0.90]` while leaving O-3 honestly open pending a vendor propeller map and engine deck.
5. **Deliverables:** `prelim/r2_carried_risks.py`, record `runs/task12/r2_risks/carried_risks/carried_risks.json`, figure `docs/validation/figures/2026-12-30_task12_r2_carried_risks/carried_risks_summary.{png,json}`, report `docs/validation/2026-12-30_task12_r2_carried_risks.md`, and unit tests `tests/task12_pd/test_r2_carried_risks.py`.

## 2. Constraints & Invariants
- Open-source tools and published textbook methods only; zero hand-typed numbers in reports.
- All new records live under `runs/task12/r2_risks/` (never under `runs/task12/pd/` so historical `p10_report.records_state()` counts remain untouched).
- Protected historical records (`data/task12/ledger_r2.yaml`, `pd_gatec_outcome.yaml`, `pd_p10_dispositions.yaml`, `o1_su2_polar_validation.yaml`, `runs/t12_o1_val/`, `runs/task12/pd/2026-11-*`, `runs/task12/pd/2026-12-27/`) remain untouched.
- Honest reporting of limitations and open risks; commit only when explicitly asked by the user.
