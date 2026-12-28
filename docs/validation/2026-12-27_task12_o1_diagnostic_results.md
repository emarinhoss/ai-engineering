# Task 12 O-1 SU2 Polar Diagnostic Results (Spec 004 Phase 2B)

**Date:** 2026-12-27 (executed 2026-12-28 UTC)
**Spec:** `specs/004-task12-o1-su2-audit/spec.md` (Phase 2B)
**Diagnostic records:** `runs/t12_o1_diag/` (`8` cases: `2` kept, `5` budget-capped, `1` timed out)
**Baseline records:** `runs/t12_o1_val/` (`docs/validation/2026-12-02_task12_o1_su2_polars.md`)
**Solver configuration:** `SU2_CFD` v8.2.0 (`SOLVER= INC_RANS`, `KIND_TURB_MODEL= SST`, `SST_OPTIONS= V2003m`, `KIND_TRANS_MODEL= NONE`, `MUSCL_TURB= YES`, `CFL_ADAPT` capped at default `cfl_max= 20.0`, `CONV_CAUCHY_ELEMS= 400`, `CONV_CAUCHY_EPS= 1e-6`, `CONV_RESIDUAL_MINVAL= -9.0`).

## 1. Executive Summary (Honest Diagnostic Verdict)

**Diagnostic verdict: NOT YET READY FOR FULL 31-CASE O-1 RE-RUN — MAJOR PHYSICS GAINS, TWO REMAINING SOLVER/MESH BOTTLENECKS IDENTIFIED.**

- **O-1 strict `kept` count:** `2 / 8` (`0° medium` stopped at `7,280/8,000`, `0° fine` at `9,822/12,000`). `5` medium cases (`4°, 8°, 12°, 14°, 16°`) exhausted `max_iter` (`8,000–10,000`), and `8° fine` hit the `7,200 s` wall-time limit at `11,873/12,000` iters.
- **Strict convergence (`converged` / `stationary`):** `0 / 7` exit-0 cases (tail `cd_drift_pct < 0.2%` on `1 / 7`, improved from baseline `0.859%–5.441%` down to `0.192%–1.336%`).
- **Wall $y^+$ populated:** `7 / 7` exit-0 cases (`notes = []` on all 7; medium max node-mean `0.6136` vs `<= 1`, max wall value `1.5832` vs `<= 5`).
- **Two new root causes uncovered by live SU2 telemetry:**
  1. **Default `cfl_max = 20.0` pins pseudo-time marching:** `Avg CFL` hit `20.0` by iteration ~65 and remained pinned at `20.0` for >99% of every run while `LinSolIter ≈ 10/15`, causing monotonic drift past 10,000 iterations (`CL` still slowly dropping at iter 10,000). A follow-up `cfl_max = 200` probe showed `LINEAR_SOLVER_ITER = 15` is too tight for `CFL = 200` (triggering `CFL_ADAPT` backoff to `1.0`), so moderate `cfl_max` (`50–80`) paired with higher `LINEAR_SOLVER_ITER` (`30–50`) is required.
  2. **`0°` medium-vs-fine drag gap (`-5.76%`) is mesh-resolution-limited, not purely `MUSCL_TURB`:** Switching from SA (`MUSCL_TURB=NO`) to SST (`MUSCL_TURB=YES`) improved `8°` drag agreement from `-6.29%` to `-3.73%` (diagnostic at 11,873 iters), **but** `0°` medium-vs-fine drag remained `-5.76%` (`0.007928` vs `0.008413`, same direction as SA's `-5.02%`) where medium has wall-normal `max_growth = 1.1655` vs fine `1.1158` at `Re = 6e6`.

## 2. Case-by-Case Convergence & Forces (SST Diagnostic vs SA Baseline, Re 6M)

| Case ID | Mesh | $\alpha$ (deg) | O-1 State | Status | Iters | Drop (dec) | $C_L$ (SST / SA) | $C_D$ (SST / SA) | `cd_drift_%` (SST / SA) | $y^+_{\max}$ | Max Avg CFL | Wall (s) |
|---|---|---:|---|---|---:|---:|---|---|---|---|---:|---:|
| `airfoil2d-edf2f559d5` | medium | 0 | kept | `not_converged` | 7280/8000 | 4.00 | 0.4197 / 0.4400 | 0.00793 / 0.00849 | 0.4674 / 1.3464 | 0.710 | 20.0 | 2074.3 |
| `airfoil2d-77dd239e16` | medium | 4 | dropped (budget) | `not_converged` | 8000/8000 | 3.70 | 0.8447 / 0.8840 | 0.01032 / 0.01130 | 0.1924 / 1.1885 | 0.842 | 20.0 | 2197.8 |
| `airfoil2d-59886df573` | medium | 8 | dropped (budget) | `not_converged` | 8000/8000 | 5.29 | 1.2403 / 1.2976 | 0.01403 / 0.01522 | 0.6768 / 1.7975 | 1.090 | 20.0 | 2284.3 |
| `airfoil2d-2740df7ccd` | medium | 12 | dropped (budget) | `not_converged` | 10000/10000 | 5.23 | 1.5730 / 1.6539 | 0.02053 / 0.02222 | 1.3355 / 3.7780 | 1.365 | 20.0 | 2806.6 |
| `airfoil2d-29b7b4bbea` | medium | 14 | dropped (budget) | `not_converged` | 10000/10000 | 5.38 | 1.6904 / 1.7874 | 0.02659 / 0.02879 | 1.2241 / 5.0574 | 1.486 | 20.0 | 2914.7 |
| `airfoil2d-b5ca457dba` | medium | 16 | dropped (budget) | `not_converged` | 10000/10000 | 5.82 | 1.7511 / 1.8640 | 0.03710 / 0.03839 | 0.5864 / 4.6316 | 1.583 | 20.0 | 3106.6 |
| `airfoil2d-f2353f8cca` | fine | 0 | kept | `not_converged` | 9822/12000 | 3.75 | 0.4215 / 0.4448 | 0.00841 / 0.00894 | 0.4968 / 1.3650 | 0.515 | 20.0 | 6407.9 |
| `airfoil2d-585c8f102e` | fine | 8 | dropped (timeout) | `timeout` | 11873/12000 | 5.22 | 1.2428 (last) / 1.3122 | 0.01460 (last) / 0.01624 | 0.3311 / 5.4409 | n/a | 20.0 | 7200.0 |

## 3. Medium-vs-Fine Mesh Convergence (Re 6M, `0°` and `8°` Gated)

| Metric | SST Medium | SST Fine | SST Deviation | SA Baseline Deviation | Tolerance | Strict O-1 Verdict |
|---|---:|---:|---:|---:|---:|---|
| mesh, cl at 0 deg, medium against fine | 0.41965 | 0.42149 | -0.0018 | -0.0047 | ±0.02 | **pass** |
| mesh, cd at 0 deg, medium against fine | 0.00793 | 0.00841 | -5.76% | -5.02% | ±5.0% | **fail** |
| mesh, cm at 0 deg, medium against fine | -0.08777 | -0.08831 | +0.0005 | +0.0011 | ±0.005 | **pass** |
| mesh, cl at 8 deg, medium against fine | n/a | n/a | n/a | -0.0145 | ±0.02 | **not judged** |
| mesh, cd at 8 deg, medium against fine | n/a | n/a | n/a | -6.29% | ±5.0% | **not judged** |
| mesh, cm at 8 deg, medium against fine | n/a | n/a | n/a | +0.0031 | ±0.005 | **not judged** |

*Diagnostic 8° comparison (last history row: medium iter 8,000 vs fine iter 11,873 before 7,200 s timeout — NOT `kept`):* $\Delta C_L = -0.0038$ (gate `±0.02`), $\Delta C_D = -3.73\%$ (gate `±5.0%`, vs SA baseline `-6.29%`), $\Delta C_{m,c/4} = +0.0008$ (gate `±0.005`).

## 4. Diagnostic Comparison Against NACA Report 824 (Re 6,000,000)

> Note: Computed over all 6 exit-0 medium-mesh SST runs; only 0 deg was kept under O-1 rules (4, 8, 12, 14, 16 deg exhausted max_iter due to cfl_max=20).

| Quantity | SST Diagnostic | NACA 824 Reference | Deviation | O-1 Gate Tolerance | Diagnostic Assessment |
|---|---:|---:|---:|---:|---|
| Lift-curve slope (`0°, 4°` inside `[-6°, 6°]`) | 0.1063 /deg | 0.1019 /deg (Set 1) | +4.27% | ±5% | within gate (vs SA `+9.8%` fail) |
| Lift-curve slope (`0°, 4°, 8°` fit) | 0.1026 /deg | 0.1019 /deg (Set 1) | +0.65% | ±5% | within gate |
| Lift at `0°` (`0°, 4°` fit) | 0.4197 | 0.4310 (Set 1) | -0.0114 | ±0.05 | within gate |
| Maximum lift $C_{L,\max}$ | 1.7511 at 16° | 1.5699 at 14.3° (Set 2) | n/a | ±0.1 | **not judged** (turned_over=False; vs SA `1.8640` at `16°`) |
| Quarter-chord moment $C_{m,c/4}$ (`0°, 4°` mean, nose-up) | -0.0863 | -0.0901 (Set 2) | +0.0039 | ±0.01 | within gate |
| Drag vs rough Set 4 (`C_L` in `[0, 0.7]`) | mean \|err\| 26.20% (1 pt) | NACA 824 Set 4 | 26.20% | <= 20% | outside gate / insufficient pts |
| Drag vs smooth Set 2 (`C_L` in `[0, 0.7]`, report only) | mean signed +19.42% (1 pt) | NACA 824 Set 2 | +19.42% | report | report |

## 5. Hypothesis Scorecard & Recommended Phase 2C Actions

1. **H1 (Tighter Cauchy + residual floor fixes `not_converged`):** **Partially confirmed.** Tail `cd_drift_pct` dropped sharply (`0.19%–1.34%` vs SA `0.86%–5.44%`), but default `cfl_max = 20.0` pinned pseudo-time marching and caused `6/8` runs to exhaust `max_iter` or `7,200 s`. **Action:** Raise `cfl_max` to `60–80` AND parameterize `LINEAR_SOLVER_ITER` (raise from `15` to `30–40`) so `CFL_ADAPT` does not back off to `1.0`.
2. **H2 (`MUSCL_TURB = YES` fixes `< 5%` medium-vs-fine drag):** **Confirmed at 8° (`-3.73%`), refuted as sole cause at 0° (`-5.76%`).** Both SA (`-5.02%`) and SST (`-5.76%`) show `fine` drag ~5–6% higher than `medium` at `0°`. **Action:** Tighten wall-normal stretching (`max_growth` `1.166 -> <= 1.12`) or increase `high_reynolds` medium-mesh cell count in `geometry/airfoil2d.py` before re-running the 31-case O-1 batch.
3. **H3 (`SST V2003m` fixes linear slope and $C_{L,\max}$ overshoot):** **Confirmed for linear range, partial at stall.** `cl_alpha` (`+4.27%` / `+0.65%`), `CL(0°)` (`-0.0114`), and `Cm,c/4` (`+0.0039`) all moved inside O-1 gates; high-alpha $C_L$ dropped by `-0.10` to `-0.115` vs SA (`1.7511` vs `1.8640` at `16°`), cutting overshoot in half, though turnover did not yet occur by `16°` (and `CL` was still dropping at iter 10,000). **Action:** Include `18°` and `20°` once `cfl_max` / `LINEAR_SOLVER_ITER` allow full convergence.
4. **H4 (Tecplot sanitizer fixes missing $y^+$):** **Confirmed (`7/7` exit-0 cases populated, `notes = []`, max `y+ = 1.583 <= 5`).**
