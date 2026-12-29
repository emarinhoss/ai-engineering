# Spec 004 Review: `004-task12-o1-su2-audit`

**Status:** Phase 2A, Phase 2B & Phase 2C Complete & Verified
**Date:** 2026-12-27 (Phase 2B executed 2026-12-28 UTC; Phase 2C completed 2026-12-29 UTC)

## 1. Deliverables Audited

| Artifact | Purpose | Status |
|---|---|---|
| `mcp_server/schemas.py` | Opt-in `turb_model`, `muscl_turb`, `conv_residual_minval`, `linear_solver_iter`, `n_normal`, `cfl_adapt_{down,up,min}` on `Airfoil2DParams` + cross-field compatibility validation | Verified |
| `cases/templates/inc_sst_airfoil.cfg` | New fully turbulent Menter SST (`V2003m`) template verified against `su2_v8.2.0_config_template.cfg` (`unknown_keys == []`) and live `SU2_CFD` v8.2.0 | Verified |
| `cases/config.py`, `cases/templates/inc_{rans,sst,sst_lm}_airfoil.cfg`, `geometry/airfoil2d.py` | Parameterized `MUSCL_TURB` (default `"NO"`), `LINEAR_SOLVER_ITER` (default `"15"`), `CFL_ADAPT_PARAM` (defaults `0.5, 1.05, 1.0`), SST routing, optional `CONV_RESIDUAL_MINVAL`, opt-in odd `n_normal`, zero default-config/mesh drift | Verified |
| `postprocess/tecplot.py`, `postprocess/metrics.py` | Dropped-`E` 3-digit exponent sanitizer, contextual parse errors, preserved `str(exc)` in `_wall_y_plus` notes | Verified |
| `designs/make_task12_o1_diagnostic.py`, `designs/task12_o1_diagnostic{,_v2}_batch.json` | Validated 8-case Phase 2B and 10-case Phase 2C Re 6M `SST + MUSCL_TURB=YES` diagnostic batches (all schema- and SU2-key-valid) | Verified |
| `analysis/task12_o1_diagnostic.py`, `runs/t12_o1_diag/`, `runs/t12_o1_diag_v2/` | SU2 v8.2.0 runner + NACA 824 evaluator (`render_report()` & `render_report_v2()`): Phase 2B `8/8` (`2` kept, `5` budget-capped, `1` timeout); Phase 2C `10/10` (`8` kept, `2` budget-capped, `0` timeouts) | Verified |
| `docs/validation/2026-12-27_task12_o1_su2_root_cause.md` | Phase 2A forensic root-cause report grounded strictly in `runs/t12_o1_val/*/result.json` | Verified |
| `docs/validation/2026-12-27_task12_o1_diagnostic_results.md` | Phase 2B empirical diagnostic report grounded strictly in `runs/t12_o1_diag/summary.json` (byte-for-byte reproducible) | Verified |
| `docs/validation/2026-12-28_task12_o1_diagnostic_v2_results.md` | Phase 2C empirical diagnostic v2 report grounded strictly in `runs/t12_o1_diag_v2/summary.json` (byte-for-byte reproducible) | Verified |
| `tests/task12_o1/test_o1_audit_fixes.py`, `test_o1_diagnostic.py`, `test_o1_diagnostic_v2.py` | Regression, backwards-compatibility, and Phase 2B/2C recorded-result consistency tests (`flash` subagents) | Verified |

## 2. Phase 2B Empirical Findings (`runs/t12_o1_diag/summary.json`)
- **Linear aerodynamics fixed:** `CL(0°) = 0.4197` (`-0.0114` vs Set 1 `0.4310`), `cl_alpha = 0.1063 /deg` (`+4.27%`, 0–4°) / `0.1026 /deg` (`+0.65%`, 0–8° vs Set 1 `0.1019 /deg`), and `Cm,c/4 = -0.0863` (`+0.0039` vs Set 2 `-0.0901`) all moved inside O-1 gates.
- **High-alpha lift overshoot halved:** `12°/14°/16°` dropped `-0.081` to `-0.113` vs SA (`1.5730 / 1.6904 / 1.7511` vs SA `1.6539 / 1.7874 / 1.8640`), though turnover did not yet occur by `16°`.
- **Wall $y^+$ resolved:** `7/7` exit-0 cases populated with `notes = []` (`y_plus_mean <= 0.6136 <= 1.0`, `y_plus_max <= 1.5832 <= 5.0`).
- **Two newly identified bottlenecks (honest verdict: NOT yet ready for full 31-case O-1 batch):**
  1. **Default `cfl_max = 20.0` pinned pseudo-time marching** (`Avg CFL = 20.0` from iter ~65 onward), causing 5/6 medium cases to exhaust `max_iter` and `8° fine` to time out at `11,873` iters (`7,200 s`). A `cfl_max = 200` probe showed `LINEAR_SOLVER_ITER = 15` is too tight for `CFL = 200` (causing `CFL_ADAPT` backoff to `1.0`). Fix: parameterize `linear_solver_iter` (`30–40`) alongside moderate `cfl_max` (`60–80`).
  2. **`0°` medium-vs-fine drag gap (`-5.76%`, fail) is mesh-resolution-limited:** At `8°`, `SST + MUSCL_TURB=YES` improved drag agreement from `-6.29%` (SA) to `-3.73%` (diagnostic at 11,873 iters), but `0°` stayed at `-5.76%` (`0.00793` vs `0.00841`, same direction as SA's `-5.02%`), pointing to `high_reynolds` medium wall-normal growth (`max_growth = 1.1655` vs fine `1.1158`).

## 3. Phase 2C Empirical Findings (`runs/t12_o1_diag_v2/summary.json`)
- **Solver acceleration & convergence resolved:** `CFL_ADAPT_PARAM = (0.7, 1.15, 10.0, 100.0)` + `LINEAR_SOLVER_ITER = 40` cut `0° medium` from `7,280 → 3,731` iters (`2,074 s → 1,030 s`, **2.01x faster**), `0° fine` from `9,822 → 5,276` iters (`6,408 s → 3,486 s`, **1.84x faster**), and brought `8° fine` in at `5,798` iters (`4,423 s`) instead of timing out at `7,200 s`. O-1 strict `kept` rose from `2/8` to **`8/10`** (all `0°–16°` medium + both `0°` and `8°` fine kept; `0` timeouts; only deep post-stall `18°` and `20°` medium hit `10,000` iters with `exit_code = 0`). Tail `cd_drift_pct = 0.27%–0.73%` (vs SA `0.86%–5.44%`).
- **Gated `8°` mesh check, linear aerodynamics, and wall $y^+$ all pass O-1 gates:**
  - `8°` medium vs fine (BOTH `kept`): **3/3 PASS** (`ΔCL = -0.0002` vs `±0.02`, `ΔCD = -3.99%` vs `±5.0%` [SA baseline `-6.29%` fail], `ΔCm = +0.0002` vs `±0.005`).
  - Linear aero (`0°, 4°, 8°` kept): `cl_alpha = 0.1057 /deg` (`+3.70%`, 0–4°) / `0.1022 /deg` (`+0.27%`, 0–8° vs Set 1 `0.1019 /deg`, gate `±5%`), `CL(0°) = 0.4194` (`-0.0116` vs `±0.05`), `Cm,c/4 = -0.0860` (`+0.0041` vs `±0.01`).
  - Wall $y^+$: **`10/10`** populated with `notes = []` (`y_plus_mean <= 0.6180 <= 1.0`, `y_plus_max <= 1.6642 <= 5.0`).
- **Two honest failures remain under frozen `data/task12/o1_su2_polar_validation.yaml` gates (no tolerance relaxation):**
  1. **`0°` medium-vs-fine drag:** `-5.67%` (`0.00791` vs `0.00839`, gate `±5.0%`, **fail**; `CL` `-0.0017` and `Cm` `+0.0005` pass). Factorial probes (`d0` vs `n_surf` vs `n_normal`) traced the shift to `geometry/airfoil2d.py::first_cell()` scaling `d0` down `1.4x` on `fine` at `AR ≈ 4,362`, shifting leading-edge pressure drag `CD_p` by ~`+5` counts.
  2. **Steady-RANS $C_{L,\max}$:** Polar turns over cleanly (`1.6794 @ 14° → 1.7475 @ 16° → 1.7374 @ 18° → 1.6428 @ 20°`), giving **`1.7475` at `16°`** vs NACA 824 Set 2 `1.5699` at `14.3°` (`+0.1777` vs `±0.10`, **fail** — 40% less overshoot than SA's `+0.2941`, reflecting the steady 2D RANS stall-delay floor).
- Zero modifications to `runs/t12_o1_val/` or `data/task12/o1_su2_polar_validation.yaml`.
