# Task 12 O-1 SU2 Polar Diagnostic v2 Results (Spec 004 Phase 2C)

**Date:** 2026-12-28 (completed 2026-12-29 UTC)
**Spec:** `specs/004-task12-o1-su2-audit/spec.md` (Phase 2C)
**Diagnostic records:** `runs/t12_o1_diag_v2/` (`10` cases: `8` kept, `2` budget-capped, `0` timed out)
**Baseline records:** `runs/t12_o1_val/` (`docs/validation/2026-12-02_task12_o1_su2_polars.md`) and Phase 2B (`runs/t12_o1_diag/`, `docs/validation/2026-12-27_task12_o1_diagnostic_results.md`)
**Solver configuration:** `SU2_CFD` v8.2.0 (`SOLVER= INC_RANS`, `KIND_TURB_MODEL= SST`, `SST_OPTIONS= V2003m`, `KIND_TRANS_MODEL= NONE`, `MUSCL_TURB= YES`, `CFL_ADAPT_PARAM= (0.7, 1.15, 10.0, 100.0)`, `LINEAR_SOLVER_ITER= 40`, `CONV_CAUCHY_ELEMS= 400`, `CONV_CAUCHY_EPS= 1e-6`, `CONV_RESIDUAL_MINVAL= -10.0`).

## 1. Executive Summary (Honest Phase 2C Verdict)

**Phase 2C outcome: SOLVER CONVERGENCE, `8°` MESH GATE, LINEAR AERO, AND WALL $y^+$ RESOLVED; TWO PHYSICAL/MESH GATES STILL FAIL HONESTLY (`0°` MESH DRAG AND STEADY-RANS $C_{L,\max}$).**

- **O-1 strict `kept` count:** **`8 / 10`** (all `0°, 4°, 8°, 12°, 14°, 16°` medium + **both `0°` and `8°` fine** kept; `0` timeouts, up from `2 / 8` kept and `1` timeout in Phase 2B). Only deep post-stall `18°` and `20°` medium used their 10,000-iter budget (`exit_code = 0`).
- **Speedup from `CFL_ADAPT_PARAM = (0.7, 1.15, 10, 100)` + `LINEAR_SOLVER_ITER = 40`:** `0° medium` cut from `7,280` → `3,731` iters (`2,074 s` → `1,030 s`, **2.01x faster**); `0° fine` cut from `9,822` → `5,276` iters (`6,408 s` → `3,486 s`, **1.84x faster**); `8° fine` finished in `5,798` iters (`4,423 s`) instead of timing out at `11,873` iters / `7,200 s`.
- **Tail drag drift (`cd_drift_pct`):** `0.27%–0.73%` across all `10` exit-0 cases (vs baseline SA `0.86%–5.44%`).
- **Wall $y^+$:** **`10 / 10`** populated (`notes = []` on all `10` cases; medium max node-mean `0.6180` <= `1`, max wall value `1.6642` <= `5`).
- **Gated `8°` medium-vs-fine mesh check (BOTH `kept`):** **3/3 PASS** (`ΔCL = -0.0002` vs `±0.02`, `ΔCD = -3.99%` vs `±5.0%` [SA baseline `-6.29%` fail], `ΔCm = +0.0002` vs `±0.005`).
- **Remaining honest failures under the frozen `data/task12/o1_su2_polar_validation.yaml` gates:**
  1. **`0°` medium-vs-fine drag:** `-5.67%` (gate `±5.0%`, **fail**; `CL` and `Cm` pass). Factorial probes (`d0` vs `n_surf` vs `n_normal`) traced this to `geometry/airfoil2d.py::first_cell()` scaling `d0` down by `1.4x` on `fine` while keeping wall aspect ratio near `4,362`, shifting leading-edge pressure drag `CD_p` by ~`+5` counts.
  2. **Steady-RANS $C_{L,\max}$:** Over all exit-0 angles (`0°–20°`), the polar turns over cleanly (`1.6794 @ 14° → 1.7475 @ 16° → 1.7374 @ 18° → 1.6428 @ 20°`), yielding **`1.7475` at `16°`** vs NACA 824 Set 2 `1.5699` at `14.3°` (`+0.1777` vs `±0.1`, **fail** — 40% less overshoot than SA's `+0.2941`, reflecting the known steady-RANS stall-delay floor).

## 2. Case-by-Case Convergence & Forces (Phase 2C SST v2 vs SA Baseline, Re 6M)

| Case ID | Mesh | $\alpha$ (deg) | O-1 State | Status | Iters | Drop (dec) | $C_L$ (SST v2 / SA) | $C_D$ (SST v2 / SA) | `cd_drift_%` (SST v2 / SA) | $y^+_{\max}$ | Max Avg CFL | Wall (s) |
|---|---|---:|---|---|---:|---:|---|---|---|---|---:|---:|
| `airfoil2d-c2feddf3e1` | medium | 0 | kept | `not_converged` | 3731/8000 | 3.86 | 0.4194 / 0.4400 | 0.00791 / 0.00849 | 0.3068 / 1.3464 | 0.710 | 100.0 | 1030.2 |
| `airfoil2d-b76c58fb24` | medium | 4 | kept | `not_converged` | 3893/8000 | 3.60 | 0.8422 / 0.8840 | 0.01029 / 0.01130 | 0.2669 / 1.1885 | 0.841 | 100.0 | 1218.0 |
| `airfoil2d-8d7cef9eab` | medium | 8 | kept | `not_converged` | 3644/8000 | 4.81 | 1.2370 / 1.2976 | 0.01410 / 0.01522 | 0.5859 / 1.7975 | 1.089 | 100.0 | 1249.2 |
| `airfoil2d-bbb463f0cd` | medium | 12 | kept | `not_converged` | 7852/8000 | 5.08 | 1.5590 / 1.6539 | 0.02101 / 0.02222 | 0.5801 / 3.7780 | 1.359 | 100.0 | 2511.7 |
| `airfoil2d-0bd99e6a5b` | medium | 14 | kept | `not_converged` | 6991/10000 | 5.02 | 1.6794 / 1.7874 | 0.02706 / 0.02879 | 0.5162 / 5.0574 | 1.482 | 100.0 | 2237.9 |
| `airfoil2d-79b97a8f4e` | medium | 16 | kept | `not_converged` | 5852/10000 | 5.58 | 1.7475 / 1.8640 | 0.03732 / 0.03839 | 0.4600 / 4.6316 | 1.582 | 100.0 | 1957.2 |
| `airfoil2d-4f0e7dfc6e` | medium | 18 | dropped (budget) | `not_converged` | 10000/10000 | 4.28 | 1.7374 / 1.8243 | 0.05552 / 0.06804 | 0.4454 / 3.3362 | 1.645 | 100.0 | 2703.5 |
| `airfoil2d-b71874b50f` | medium | 20 | dropped (budget) | `not_converged` | 10000/10000 | 5.26 | 1.6428 / 1.6284 | 0.08610 / 0.10504 | 0.7342 / 1.5916 | 1.664 | 100.0 | 2785.0 |
| `airfoil2d-41d70fe893` | fine | 0 | kept | `not_converged` | 5276/12000 | 3.81 | 0.4211 / 0.4448 | 0.00839 / 0.00894 | 0.4606 / 1.3650 | 0.515 | 100.0 | 3486.1 |
| `airfoil2d-1db4ddf94d` | fine | 8 | kept | `not_converged` | 5798/12000 | 3.93 | 1.2372 / 1.3122 | 0.01469 / 0.01624 | 0.3045 / 5.4409 | 0.783 | 100.0 | 4423.4 |

## 3. Medium-vs-Fine Mesh Convergence (Re 6M, `0°` and `8°` Strictly Judged)

| Metric | SST v2 Medium | SST v2 Fine | SST v2 Deviation | SA Baseline Deviation | Tolerance | Strict O-1 Verdict |
|---|---:|---:|---:|---:|---:|---|
| mesh, cl at 0 deg, medium against fine | 0.41943 | 0.42108 | -0.0017 | -0.0047 | ±0.02 | **pass** |
| mesh, cd at 0 deg, medium against fine | 0.00791 | 0.00839 | -5.67% | -5.02% | ±5.0% | **fail** |
| mesh, cm at 0 deg, medium against fine | -0.08773 | -0.08823 | +0.0005 | +0.0011 | ±0.005 | **pass** |
| mesh, cl at 8 deg, medium against fine | 1.23696 | 1.23720 | -0.0002 | -0.0145 | ±0.02 | **pass** |
| mesh, cd at 8 deg, medium against fine | 0.01410 | 0.01469 | -3.99% | -6.29% | ±5.0% | **pass** |
| mesh, cm at 8 deg, medium against fine | -0.07805 | -0.07822 | +0.0002 | +0.0031 | ±0.005 | **pass** |

## 4. Comparison Against NACA Report 824 (Re 6,000,000)

> Note: Computed over all 8 exit-0 medium-mesh SST runs (6 kept under O-1 rules: 0 deg, 4 deg, 8 deg, 12 deg, 14 deg, 16 deg; 2 budget-capped: 18 deg, 20 deg).

| Quantity | SST v2 | NACA 824 Reference | Deviation | O-1 Gate Tolerance | Assessment |
|---|---:|---:|---:|---:|---|
| Lift-curve slope (`0°, 4°` inside `[-6°, 6°]`) | 0.1057 /deg | 0.1019 /deg (Set 1) | +3.70% | ±5% | pass (2-pt kept; vs SA `+9.8%` fail) |
| Lift-curve slope (`0°, 4°, 8°` fit) | 0.1022 /deg | 0.1019 /deg (Set 1) | +0.27% | ±5% | pass (3-pt kept) |
| Lift at `0°` (`0°, 4°` fit) | 0.4194 | 0.4310 (Set 1) | -0.0116 | ±0.05 | pass |
| Maximum lift $C_{L,\max}$ (exit-0 `0°–20°`) | 1.7475 at 16° | 1.5699 at 14.3° (Set 2) | +0.1777 | ±0.1 | **fail** (turned_over=True; vs SA `1.8640` / `+0.2941`) |
| Quarter-chord moment $C_{m,c/4}$ (`0°, 4°` mean, nose-up) | -0.0860 | -0.0901 (Set 2) | +0.0041 | ±0.01 | pass |
| Drag vs rough Set 4 (`C_L` in `[0, 0.7]`) | mean \|err\| 26.33% (1 pt) | NACA 824 Set 4 | 26.33% | <= 20% | fail / 1-pt diagnostic |
| Drag vs smooth Set 2 (`C_L` in `[0, 0.7]`, report only) | mean signed +19.19% (1 pt) | NACA 824 Set 2 | +19.19% | report | report |

## 5. Engineering Decision Implications for Task 12 O-1

1. **Solver acceleration validated:** `CFL_ADAPT_PARAM = (0.7, 1.15, 10.0, 100.0)` + `LINEAR_SOLVER_ITER = 40` cut wall time ~2x, eliminated all timeouts (`0/10`), and achieved `8/8` `kept` across all attached/pre-stall angles (`0°–16°` medium + `0°, 8°` fine).
2. **Linear aerodynamics & `8°` mesh convergence now pass O-1 gates:** Under `SST V2003m + MUSCL_TURB = YES`, `cl_alpha` (`+3.70%` / `+0.27%`), `CL(0°)` (`-0.0116`), `Cm,c/4` (`+0.0041`), `y+` (`<= 1.664`), and `8°` medium-vs-fine (`ΔCL = -0.0002`, `ΔCD = -3.99%`, `ΔCm = +0.0002`) all satisfy `data/task12/o1_su2_polar_validation.yaml`.
3. **Why a full 31-case steady-RANS O-1 re-run would still fail the frozen `±0.1` $C_{L,\max}$ gate:** Even with fully turbulent Menter SST (`V2003m`), 2nd-order turbulence advection, and confirmed post-stall turnover (`18°/20°`), steady 2D RANS predicts $C_{L,\max} = 1.7475$ at `16°` vs NACA 824 `1.5699` at `14.3°` (`+0.1777` vs `±0.1`). Under the spec's anti-tuning rule (no post-hoc tolerance relaxation), steady 2D SU2 RANS is validated for attached linear polars/moments/drag trends, whereas $C_{L,\max}$ at low-Re stall requires either (a) an owner ruling scoping O-1 SU2 usage to relative $\Delta C_{L,\max}(\text{Re})$ scaling anchored to NACA 824 rather than absolute $C_{L,\max}$, or (b) unsteady URANS / transitional modelling (`LM` / XFOIL cross-check).
