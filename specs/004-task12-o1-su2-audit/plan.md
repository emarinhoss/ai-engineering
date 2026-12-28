# Implementation Plan: `004-task12-o1-su2-audit`

## File Plan
1. `mcp_server/schemas.py`: Add optional `None`-defaulted `turb_model`, `muscl_turb`, and `conv_residual_minval` fields to `Airfoil2DParams` with cross-field compatibility checks (`SST` <-> `BCM` forbidden; `SA` <-> `LM` forbidden).
2. `cases/templates/inc_sst_airfoil.cfg`: New fully turbulent `SST` (`V2003m`) template matching `inc_sst_lm_airfoil.cfg` structure without LM transition, validated with `cases/check_keys.py`.
3. `cases/templates/inc_rans_airfoil.cfg`, `cases/templates/inc_sst_lm_airfoil.cfg`, `cases/config.py`: Parameterize `MUSCL_TURB= $muscl_turb` (default `"NO"`), route `(turb_model="SST", transition="NONE")` to `inc_sst_airfoil.cfg`, and render optional `CONV_RESIDUAL_MINVAL` only when explicitly requested (so default `case.cfg` is byte-identical).
4. `postprocess/tecplot.py` & `postprocess/metrics.py`: Handle Fortran/C++ dropped-`E` scientific tokens (`([0-9])([+-]\d{3})\b`) cleanly in `read_tecplot_ascii`, attach contextual error text on parse failure, and preserve `str(exc)` in `_wall_y_plus` notes.
5. `designs/make_task12_o1_diagnostic.py` & `designs/task12_o1_diagnostic_batch.json`: Deterministic generator + validated 8-case Re 6M `SST` + `MUSCL_TURB=YES` + `cauchy_eps=1e-6, cauchy_elems=400` diagnostic batch ready for SU2 execution.
6. `docs/validation/2026-12-27_task12_o1_su2_root_cause.md`: Root-cause forensic report quoting exact recorded values from `runs/t12_o1_val/*/result.json`.
7. `tests/task12_o1/test_o1_audit_fixes.py`: Unit & backwards-compatibility tests delegated to `flash` subagent.
