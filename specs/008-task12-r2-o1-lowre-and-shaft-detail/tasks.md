# Spec 008 Tasks

- [x] **T0 (Scope & benchmark):** Confirm r2 wing Reynolds numbers (`3.76M`/`2.23M` SL stall, `2.99M`/`1.77M` 20 kft stall) and benchmark `SU2_CFD -t 4` speed.
- [x] **T1 (Part A — Detailed drive-shaft design):** Implement and run `prelim/r2_shaft_detail.py` (couplings, ISO 281 bearing life, MDOF torsional vibration + Campbell diagram, coupled lateral whirling + gyroscopic stiffening, tail-cone bulkhead loads, detailed BOM vs PD-21 band); generate `shaft_detail.json`, figures, and `docs/validation/2026-12-30_task12_r2_shaft_detail.md`.
- [x] **T2 (Part B — O-1 low-Re SU2 SST sweep):** Implement `analysis/task12_o1_lowre_sweep.py` and run 14 medium-mesh Phase 2C SST v2 cases (`Re = 3.0M` and `1.8M`, `alpha = 0, 4, 8, 12, 14, 16, 18 deg`) under `runs/t12_o1_lowre/`; evaluate attached polars/moments and NACA-824-anchored relative `ΔCL_max(Re)` scaling; generate `summary.json`, figure, and `docs/validation/2026-12-30_task12_o1_lowre_sweep.md`.
- [x] **T3 (Tests):** Delegate unit & recorded-artifact tests (`tests/task12_pd/test_r2_shaft_detail.py`, `tests/task12_pd/test_o1_lowre_sweep.py`) to a `flash` subagent; run `ruff check .` and affected `pytest`.
- [x] **T4 (Documentation & Handoff):** Write `specs/008-task12-r2-o1-lowre-and-shaft-detail/review.md`, update `handoff.md`; do NOT commit until user asks.
