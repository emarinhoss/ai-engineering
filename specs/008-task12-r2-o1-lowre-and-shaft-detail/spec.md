# Spec 008 — Task 12 r2 O-1 Low-Reynolds SU2 SST Sweep (PD-39) & Detailed Pusher Drive-Shaft Design (PD-33)

- **Date:** 2026-12-30
- **Owner:** Éder
- **Baseline:** Task 12 r2 + PD-41 (`6d3a0b4`, `W0 = 3,382.5 lb`, `W/S = 13`, `A = 7`, `RR_M250_B17F` 450 shp at 2,030 prop rpm, `vt_span_p10` vertical tail).
- **Scope:** Execute the two remaining engineering open items from `data/task12/pd_r2_detailed_design_rulings.yaml`:
  1. **Part A (PD-33) — Detailed Mechanical Design of the Pusher Drive Shaft:** Extend Spec 006's feasible preliminary tube sizing (`prelim/r2_risk_checks.py`) to a complete mechanical assembly design covering flexible disc-pack couplings, angular-contact thrust + floating radial support bearings (ISO 281 `L10h` fatigue life), coupled MDOF torsional vibration & Campbell diagram (1P / 3P / 6P separation), bearing-stiffness-coupled lateral whirling with propeller gyroscopic stiffening, tail-cone bulkhead structural loads (thrust, torque, 5.7g ultimate inertia, gyroscopic precession), and full component mass rollup against PD-21's `4.21–21.04 lb` band.
  2. **Part B (PD-39) — O-1 Low-Reynolds Relative Re-Scaling SU2 SST Sweep:** Run the validated Phase 2C steady 2D SU2 Menter SST (`V2003m`, `MUSCL_TURB = YES`, `CFL_ADAPT_PARAM = (0.7, 1.15, 10.0, 100.0)`, `LINEAR_SOLVER_ITER = 40`) recipe on NACA 4415 at `Re = 3.0M` (r2 20 kft mean-chord stall `2.99M` + NACA Report 824 Set 1 validation anchor) and `Re = 1.8M` (r2 20 kft wing-tip stall `1.77M`, below NACA 824's `3.0M` floor), anchored to Phase 2C's existing `Re = 6.0M` record (`runs/t12_o1_diag_v2/`) and NACA Report 824 (`Re = 3.0M` & `6.0M`). Report attached linear polars/moments (`0°, 4°, 8°`) and relative `ΔCL_max(Re)` scaling while keeping frozen O-1 tolerances untouched (absolute O-1 gate stays `FAIL` per PD-39).

## 1. Acceptance Criteria
- **Part A (`prelim/r2_shaft_detail.py`):**
  - Evaluates both primary lightweight candidate materials (`7075-T6` aluminum and Raymer Table 14.4 `CFRP`, plus `4130` steel backup) across the full engine-to-propeller span (`3.78 ft` = `45.36 in`) and extension span (`2.10 ft` = `25.25 in`).
  - Computes ISO 281 `L10h` bearing life for a back-to-back angular-contact thrust bearing pair (propeller bulkhead) and floating deep-groove/cylindrical radial bearing (engine/mid bulkhead) under max static thrust, cruise/loiter thrust, radial rotor imbalance (ISO 1940 G2.5), and `3.8g` limit / `5.7g` ultimate loads — verifying `L10h >= 5,000 h` (UAV design life target).
  - Solves a coupled discrete MDOF torsional eigenvalue problem (`J_eng` → flexible coupling → drive shaft → `J_prop`) and lateral Timoshenko/Rayleigh-Ritz whirling problem with finite bearing stiffness and propeller gyroscopic couple, verifying `>= 20%` frequency separation from 1P (`33.83 Hz`), 3P (`101.50 Hz`, blade-pass), and 6P (`203.00 Hz`) at 2,030 rpm.
  - Computes tail-cone bulkhead structural reaction loads (thrust, torque, shear, and gyroscopic bending moment at `1.0 rad/s` maneuver pitch/yaw rate) and detailed BOM mass rollup verifying total installed mass stays within PD-21's `4.21–21.04 lb` band.
  - Writes `runs/task12/r2_risks/shaft_detail/shaft_detail.json`, figures `docs/validation/figures/2026-12-30_task12_r2_shaft_detail/{campbell_and_whirl,assembly_and_loads}.{png,json}`, report `docs/validation/2026-12-30_task12_r2_shaft_detail.md` (zero hand-typed numbers), and tests `tests/task12_pd/test_r2_shaft_detail.py`.
- **Part B (`analysis/task12_o1_lowre_sweep.py`):**
  - Runs steady 2D SU2 SST v2 on NACA 4415 across `Re = 3.0M` and `Re = 1.8M` (`alpha = 0, 4, 8, 12, 14, 16, 18 deg`, medium mesh; `14` new cases) with all `result.json` records under `runs/t12_o1_lowre/` (outside `runs/task12/pd/`).
  - Validates relative Reynolds scaling `ΔCL_max(6M -> 3M)` against NACA Report 824 (`Set 1` vs `Set 2`) and applies the NACA-824-anchored relative shift to predict NACA 4415 `CL_max` at `Re = 1.8M` (r2 20 kft wing-tip stall) and compare against r2's `ledger_r2.yaml` `cl_max_airfoil` band (`[1.34, 1.50]` / `1.42`).
  - Evaluates linear lift-curve slope, zero-alpha lift, and quarter-chord pitching moment across `Re = 6.0M, 3.0M, 1.8M` against NACA Report 824.
  - Writes `runs/t12_o1_lowre/summary.json`, figure `docs/validation/figures/2026-12-30_task12_o1_lowre/lowre_scaling.{png,json}`, report `docs/validation/2026-12-30_task12_o1_lowre_sweep.md`, and tests `tests/task12_pd/test_o1_lowre_sweep.py`.

## 2. Constraints & Invariants
- Open-source methods only; zero hand-typed numbers in reports; protected historical paths untouched; commit only when explicitly asked.
- Frozen `data/task12/o1_su2_polar_validation.yaml` untouched; absolute O-1 gate stays `FAIL` per PD-39.
