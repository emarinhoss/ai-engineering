# Spec 004 Review: `004-task12-o1-su2-audit`

**Status:** Phase 2A & Phase 2B Complete & Verified
**Date:** 2026-12-27 (Phase 2B executed 2026-12-28 UTC)

## 1. Deliverables Audited

| Artifact | Purpose | Status |
|---|---|---|
| `mcp_server/schemas.py` | Opt-in `turb_model`, `muscl_turb`, `conv_residual_minval` on `Airfoil2DParams` + cross-field compatibility validation | Verified |
| `cases/templates/inc_sst_airfoil.cfg` | New fully turbulent Menter SST (`V2003m`) template verified against `su2_v8.2.0_config_template.cfg` (`unknown_keys == []`) and live `SU2_CFD` v8.2.0 | Verified |
| `cases/config.py`, `cases/templates/inc_{rans,sst_lm}_airfoil.cfg` | Parameterized `MUSCL_TURB` (default `"NO"`), SST routing, optional `CONV_RESIDUAL_MINVAL`, zero default-config drift | Verified |
| `postprocess/tecplot.py`, `postprocess/metrics.py` | Dropped-`E` 3-digit exponent sanitizer, contextual parse errors, preserved `str(exc)` in `_wall_y_plus` notes | Verified |
| `designs/make_task12_o1_diagnostic.py`, `designs/task12_o1_diagnostic_batch.json` | 8-case Re 6M `SST + MUSCL_TURB=YES + tighter Cauchy/residual` diagnostic mini-batch (`8/8` valid) | Verified |
| `analysis/task12_o1_diagnostic.py`, `runs/t12_o1_diag/` | Phase 2B SU2 v8.2.0 runner + NACA 824 evaluator (`8/8` executed: `2` kept, `5` budget-capped, `1` timed out at `7,200 s`) | Verified |
| `docs/validation/2026-12-27_task12_o1_su2_root_cause.md` | Phase 2A forensic root-cause report grounded strictly in `runs/t12_o1_val/*/result.json` | Verified |
| `docs/validation/2026-12-27_task12_o1_diagnostic_results.md` | Phase 2B empirical diagnostic report grounded strictly in `runs/t12_o1_diag/summary.json` (byte-for-byte reproducible) | Verified |
| `tests/task12_o1/test_o1_audit_fixes.py`, `tests/task12_o1/test_o1_diagnostic.py` | Regression, backwards-compatibility, and Phase 2B recorded-result consistency tests (`flash` subagents) | Verified |

## 2. Phase 2B Empirical Findings (`runs/t12_o1_diag/summary.json`)
- **Linear aerodynamics fixed:** `CL(0°) = 0.4197` (`-0.0114` vs Set 1 `0.4310`), `cl_alpha = 0.1063 /deg` (`+4.27%`, 0–4°) / `0.1026 /deg` (`+0.65%`, 0–8° vs Set 1 `0.1019 /deg`), and `Cm,c/4 = -0.0863` (`+0.0039` vs Set 2 `-0.0901`) all moved inside O-1 gates.
- **High-alpha lift overshoot halved:** `12°/14°/16°` dropped `-0.081` to `-0.113` vs SA (`1.5730 / 1.6904 / 1.7511` vs SA `1.6539 / 1.7874 / 1.8640`), though turnover did not yet occur by `16°`.
- **Wall $y^+$ resolved:** `7/7` exit-0 cases populated with `notes = []` (`y_plus_mean <= 0.6136 <= 1.0`, `y_plus_max <= 1.5832 <= 5.0`).
- **Two newly identified bottlenecks (honest verdict: NOT yet ready for full 31-case O-1 batch):**
  1. **Default `cfl_max = 20.0` pinned pseudo-time marching** (`Avg CFL = 20.0` from iter ~65 onward), causing 5/6 medium cases to exhaust `max_iter` and `8° fine` to time out at `11,873` iters (`7,200 s`). A `cfl_max = 200` probe showed `LINEAR_SOLVER_ITER = 15` is too tight for `CFL = 200` (causing `CFL_ADAPT` backoff to `1.0`). Fix: parameterize `linear_solver_iter` (`30–40`) alongside moderate `cfl_max` (`60–80`).
  2. **`0°` medium-vs-fine drag gap (`-5.76%`, fail) is mesh-resolution-limited:** At `8°`, `SST + MUSCL_TURB=YES` improved drag agreement from `-6.29%` (SA) to `-3.73%` (diagnostic at 11,873 iters), but `0°` stayed at `-5.76%` (`0.00793` vs `0.00841`, same direction as SA's `-5.02%`), pointing to `high_reynolds` medium wall-normal growth (`max_growth = 1.1655` vs fine `1.1158`).
- Zero modifications to `runs/t12_o1_val/` or `data/task12/o1_su2_polar_validation.yaml`.
