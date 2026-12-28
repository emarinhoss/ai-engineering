# Implementation Plan: `003-task12-r2-closure`

## Architecture
1. **Parametric `r2_checks.py` support:** Add `--root` / `records_for(root)` support to `prelim/r2_checks.py` (defaulting to existing `OUT` so legacy calls stay identical) and support both legacy box `robustness.json` and Spec 003 ellipsoidal/budgeted `robustness.json` seamlessly.
2. **Closure orchestrator (`prelim/r2_ellipsoid_closure.py`):**
   - `passes`: Iteratively sizes `(W/S = 13, A = 7)` at real 450 shp M250-B17F under `ellipsoid_r_3` (`h_T = 1.05` on R5 with `refine_sweeps=1`, `h >= 1.0` on R7), writes `passK/r2/design_pusher.json` + `passK/r2/ledger.yaml` + `passK/r2/robust_candidate.json`, runs `r2_resize.measure_on(...)` and `r2_resize.compare(...)`, and iterates up to 5 passes until PD-26 convergence holds.
   - `checks`: On the converged `passN/r2/design_pusher.json`, runs:
     - `p9_study.p3_on_r1`, `p4_on_r1`, `p5_on_r1`, `p7_on_r1` -> `reruns/reruns.json` + `reruns/p5_r1.json`
     - `p9_study.cmd_p8` -> `p8_r2/p8.json`
     - Gate B checks (`stage1_compliance`, `vn_check`, `stage3_perf`) -> `checks/{compliance,vn,perf}.json`
     - Robustness & NR-13 step-doubling (`evaluate_all_horizons` across `box`, `budgeted_gamma_5`, `budgeted_gamma_8`, `ellipsoid_r_2`, `ellipsoid_r_3` + `p9_study.step_doubling`) -> `robustness/robustness.json`
     - `r2_checks` (`clearance`, `stability`, `built`, `gatea`, `compliance`, `summary`) -> corresponding JSONs
   - `report`: Renders `docs/validation/2026-12-27_task12_r2_closure.md` strictly from recorded JSONs under `runs/task12/pd/2026-12-27/r2_closure/`.
3. **Testing (`tests/task12_pd/test_r2_closure.py`):** Delegated to `flash` subagent to verify pass convergence, manifest SHA-256 hashes, `r2_checks` real-record outputs, NR-13 step-doubling bounds, and byte-for-byte report reproducibility.
