# Spec 004: Task 12 O-1 SU2 Airfoil Polar Validation Root-Cause Audit, Fixes & Diagnostic Batch

## 1. Objective
Resolve the code, solver-configuration, and post-processing root causes behind the **FAIL** verdict in `docs/validation/2026-12-02_task12_o1_su2_polars.md` (`runs/t12_o1_val`, 31 NACA 4415 cases) while preserving 100% backwards compatibility with all 85 existing tests in `tests/task12_o1/` and all committed historical records.

## 2. Forensic Root Causes (Verified Against `runs/t12_o1_val`)
1. **Early Cauchy stop (`kept (not_converged)` on 31/31 cases):** `CONV_CAUCHY_EPS = 1E-5` / `CONV_CAUCHY_ELEMS = 200` stopped SU2 at 2,207–5,880 iterations while `cd_drift_pct` over the final 20% tail was still `0.86%–5.44%` (at 8° fine, `cd_drift_pct = 5.441%` exceeded the 5.0% mesh convergence gate by itself).
2. **First-order turbulence advection (`MUSCL_TURB = NO`):** Hardcoded in `cases/templates/inc_rans_airfoil.cfg`, causing grid-dependent numerical diffusion in the boundary layer and wake (`cd` shifted `-5.02%` at 0° and `-6.29%` at 8° between medium and fine) and under-predicting viscous decambering (`cl_alpha = 0.1104 / 0.1119 /deg` vs NACA 824 `0.1019 /deg`).
3. **Plain Spalart–Allmaras stall delay ($C_{L,\max}$ overshoot +0.37 / +0.29):** Plain `SA` held the upper-surface boundary layer attached to 16° (vs measured 12.1° / 14.3°). Fully turbulent Menter `SST` (`V2003m`, `KIND_TRANS_MODEL = NONE`) was not wired in `cases/config.py` or `mcp_server/schemas.py`.
4. **Opaque `y+` parse failure on `airfoil2d-c94675f17f` (Re 3M, 16°):** `postprocess/metrics.py` caught `ValueError` from `postprocess/tecplot.py:read_tecplot_ascii` and discarded `str(exc)`; Tecplot ASCII scientific floats with dropped `E` in 3-digit exponents (e.g. `1.2345-100`) raise `ValueError` in `np.array(..., dtype=float)`.

## 3. Scope & Invariants (Phase 2A)
1. **Zero breaking changes to existing hashes/IDs:** Every new field on `Airfoil2DParams` defaults to `None` (`exclude_none=True` in `to_params()`), leaving existing `case_id`, `mesh_fingerprint`, and `config_sha256` byte-identical.
2. **Opt-in solver upgrades:**
   - Add `turb_model: Literal["SA", "SST"] | None = None`, `muscl_turb: bool | None = None`, and `conv_residual_minval: float | None = None` to `Airfoil2DParams` (rejecting incompatible combinations like `turb_model="SST"` + `transition="BCM"` or `turb_model="SA"` + `transition="LM"`).
   - Add `cases/templates/inc_sst_airfoil.cfg` (`KIND_TURB_MODEL= SST`, `SST_OPTIONS= V2003m`, `KIND_TRANS_MODEL= NONE`) verified against `cases/su2_v8.2.0_config_template.cfg` (`unknown_keys == []`).
   - Parameterize `MUSCL_TURB` (`default="NO"`) across airfoil templates.
3. **Post-processing & Tecplot parser hardening:**
   - Sanitize Fortran/C++ dropped-`E` 3-digit exponents (`1.2345-100` -> `1.2345E-100`) in `postprocess/tecplot.py` and surface contextual line/token info on genuine parse errors.
   - Include `str(exc)` in `_wall_y_plus` notes in `postprocess/metrics.py`.
4. **Diagnostic mini-batch & root-cause report:**
   - Generate a validated 8-case diagnostic batch (`designs/task12_o1_diagnostic_batch.json`) comparing `SST + MUSCL_TURB=YES + tighter Cauchy (1E-6, 400 elems)` across Re 6M (0°, 4°, 8°, 12°, 14°, 16° medium + 0°/8° fine) ready for SU2 execution on a workstation/Colab worker.
   - Write `docs/validation/2026-12-27_task12_o1_su2_root_cause.md` strictly quoting recorded numbers from `runs/t12_o1_val/`.
5. **Regression tests:** Add `tests/task12_o1/test_o1_audit_fixes.py` verifying all new options, backwards-compatibility hashes, SU2 v8.2.0 config key validity, Tecplot sanitizer, and diagnostic batch schema compliance.
