# ai-engineering

Aero-thermal design of a two-ramp supersonic inlet (and, in Task 9, a three-ramp inlet over a flight envelope), using a validated SU2 workflow, a Gaussian-process surrogate with active learning, and a thin agent layer that drives the workflow.

The framing is "a physics-ML engineer who automates his own workflow": the physics and the statistics are the substance, and the agent layer is a convenience over tools that are validated and gated. The problem is a two-dimensional inlet at Mach 4.0 and 30 km for a sub-scale body of about 0.3 m (`docs/specs/00_decisions.md`, section 1), solved as laminar Navier-Stokes in SU2 with an isothermal 300 K wall. The two design variables are the ramp angles theta1 and theta2; the objectives are total pressure recovery to maximise and peak wall heat flux on ramp 2 to minimise, and the output is a Pareto front with uncertainty. The LLM never chooses where to sample next: the surrogate and the acquisition function do.

Plan: [PLAN.md](PLAN.md). Decisions and specs: [docs/specs/](docs/specs/).

## Status (2026-11-04)

- **Code.** Tasks 1 to 5 are on `main`: physics relations and gates, the parametric inlet and cylinder geometry with its mesher, SU2 configs and post-processing, the MCP server and Colab queue worker, the Gaussian-process surrogate with its replay harness, and the Pareto, inverse-query and design-map analysis. Task 6 (agent evaluation) is specified in `docs/specs/task6_agent_eval.md` and has not been run.
- **Official Colab records.** Task 1 is recorded in `runs/task1/` (see `runs/task1/README.md`). The official validation batch (10 jobs) is in `runs/val/`: 8 converged records and the 2 expected 12/14 failures (`error.json`). Pool results land in `runs/pool/` as they are ingested (92 runnable points of the 96-point Sobol design, after 4 gate exclusions, `docs/specs/00_decisions.md`, section 2.1). `docs/validation/2026-11-01_colab_records.md` (from `python -m postprocess.colab_summary`) gives V3, V4m, the metrics form of V4e, X1 and the run budget from those records: the cylinder fine mesh is within 4.5% of Fay-Riddell, the 8/8 inlet changes by 0.1% (recovery) and 1.7% (peak heating) from the medium to the fine mesh.
- **Validation.** The table below gives the verdicts from `docs/validation/2026-11-01_report.md`. Most rows are **development runs** (`runs/dev/`, SU2 v8.2.0 on the development container); rows marked official come from `runs/task1/`.
- **Active-learning replay.** `runs/replay/2026-11-02_full/replay.csv` is the Task 4 replay on all 92 converged pool points (10 seeds, 4 strategies, n = 8 to 48); `docs/validation/2026-11-02_replay.md` reads it: EHVI has the lowest hypervolume regret after the shared 8-point start at every budget and contains the whole true front from n = 32 in every seed, is the worst strategy on global held-out error until n = 32, and the recovery intervals are conservative while the q_peak intervals are about nominal. The interim 67-point replay is kept in `runs/replay/2026-11-02/`.
- **Pareto front, inverse query, design maps.** `runs/analysis/2026-11-02/` holds the Task 5 outputs on the complete 92-point pool (observed and predicted front with posterior band and discretisation bar, inverse query under the 40th-percentile heat-flux cap, design maps); `docs/validation/2026-11-02_pareto_inverse.md` reads them. The confirmation case `inlet2r-374dad241f` was staged through the MCP tools, run on Colab and confirmed (see below).
- **Study guide.** `docs/talk/study_guide.html` is a ten-day revision plan for the talk: 30 concepts (compressible flow and heating, CFD numerics and validation, surrogates and active learning, the automation layer), each with the governing relations in LaTeX, a worked example with this repository's numbers, interview questions and a self-check. Open it in a browser; the equations need internet access to load MathJax.
- **Drone study guide.** `docs/talk/study_guide_drone.html` is the same kind of plan for the drone deck (`docs/talk/deck_drone.pptx`): 31 concepts in four blocks (the problem and the low-fidelity model, airfoil RANS at low Reynolds number, surrogates and the study's answers, the automation layer), each with relations in LaTeX, variables with their code names, a worked example from the records, interview questions and a self-check. It states which SU2-pool results were still pending when it was written.
- **Talk deck.** `python docs/talk/build_deck.py` writes `docs/talk/deck.pptx` (47 slides) from `docs/talk/outline.md` and the committed figures and records; the outline's Source lines say where every number on a slide comes from.
- **Confirmation and sensitivity runs.** The inverse-query answer was run on Colab (`runs/confirm/inlet2r-374dad241f/`): recovery 0.34513 and q_peak 31462 W/m2, both inside the predicted 90 percent intervals (`runs/analysis/2026-11-02/confirm/confirm.json`, C2 pass). Three Spalart-Allmaras runs (`runs/sensitivity/`, `docs/validation/2026-11-02_sa_sensitivity.md`) bound the turbulence assumption: peak heating 2.5 to 2.6 times laminar.
- **Flow-field pictures.** Three development runs with volume output (`runs/dev/2026-11-02_flow_fields/`: inlet 8/8, the confirmed design, the fine cylinder), made with the SU2 v8.2.0 release binary on the container; `postprocess.plot_flowfield` draws Mach, pressure, temperature and schlieren pictures and measures the bow-shock stand-off (delta/R = 0.546 against Billig 0.517, +5.6 percent, the V3 report item). The serial runs reproduce the Colab records to every printed digit.
- **Neural-network baseline.** `surrogate/mlp.py` is a deep ensemble of five small networks with the GP's interface; `runs/replay/2026-11-02_mlp/` is the same replay with it (settings fixed in `docs/specs/task4b_mlp_ensemble.md` before the run). `docs/validation/2026-11-02_replay_mlp.md`: the GP is 2 to 10 times more accurate on held-out designs at about a quarter of the cost, and EHVI driven by either model finds the whole true front by 32 runs in every seed.
- **Neural operator for the heat-flux profile.** All 92 pool cases were re-run on the container (`analysis/rerun_surfaces.py`; every one matches its Colab record) to recover the ramp-2 wall profiles (`runs/profiles/2026-11-02/`). A Fourier neural operator (`surrogate/fno.py`) and PCA plus GP (`surrogate/pca_gp.py`) were compared with settings fixed in `docs/specs/task4c_operator_profiles.md`. `docs/validation/2026-11-02_operator_profiles.md`: the FNO profile error is about 3 times lower (median 0.11 against 0.32 percent with all data), but the PCA plus GP error equals its 3-component truncation floor, and the scalar GP still predicts the peak 7 times better than the FNO.
- **Faults through real SU2.** `python -m analysis.real_faults` runs the real worker with the SU2 v8.2.0 binary on injected faults (`docs/faults/real_fault_matrix.md`, records in `runs/faults/2026-11-03/`). Solver kill, timeout and runtime restart are recorded as designed. Two gaps were found and guarded (`tests/test_worker_guards.py`): a hand-made job skipped the physics gates and reached SU2, and a worker that died alone left its solver running so a restart put two in one folder. SU2 converged silently on a tangled mesh (heat load +3.6 percent), which only the mesh-quality gate stops. Details in `docs/faults/README.md`.
- **Task 9: three-ramp inlet over a flight envelope.** Six inputs (three ramp angles, flight Mach 3.5 to 4.5, altitude 28 to 35 km, wall temperature 300 to 600 K), spec `docs/specs/task9_inlet3r_envelope.md`. Validation gate V5 (`docs/validation/2026-11-03_inlet3r_v5.md`) failed as first specified and passed after two recorded changes (plateaus measured off the wall; a pressure outlet on the duct for viscous runs). Pools in `runs/pool3r/`: laminar NS at 159 points (152 converged, 7 solver errors, all seven diagnosed as one numerical start-up failure at the duct outlet: each converges under a two-stage start, `runs/dev/2026-11-04_pool3r_startup_diag/README.md`; the pool records stay failed) and Euler + Eckert at 316 points (all converged); table `runs/pool3r/pool3r_table.csv`. Results (`docs/validation/2026-11-04_task9_report.md`): EHVI reaches zero hypervolume regret by 24 runs while random and LHS are still at 0.057 and 0.113 at 96 (the pool front has 7 points, all at Mach 3.50 to 3.71); the two-level model reaches with 12 NS runs the q_peak error NS alone needs 48 for; the convergence classifier does not beat "always converges" (0.950 against 0.956); the robust heat-flux query has no feasible design (22 of 125 envelope points cannot meet the cap), so no confirmation run was made. Talk section 5b (S20a to S20d), study-guide entry 23b.
- **Not run yet.** A turbulent (RANS_SA) pool and Pareto front. No result is claimed for it. A Task 9 NS pool re-run with the two-stage start.

### Status update (2026-12-27)

- **Task 10 (electric fixed-wing drone sizing):** Validation gate V6a–d pass; V6e lift-slope fail at Re 203,800 (+5.49%) and Re 305,200 (+6.44%) accepted with recorded bias under Decision 8; online EHVI vs feasibility-weighted EHVI (plain EHVI loses due to gateway rejections, feasibility-weighted reaches 0.092 regret vs LHS 0.271); two-level GP shows significant error reduction at small budgets (e.g. 0.824 h vs 1.525 h RMSE at n=8) with an under-coverage caveat on intervals; 32-design inverse confirmation passes on mass (3.936 kg inside interval, cap 4 kg) but misses on endurance (8.955 h below interval 9.116 to 11.163).
- **Task 11 (FNO / learned starts):** E0 fails, S1/S2 fail, S2R fails on 8 deg condition 1; W1 campaign stopped at 50/123 jobs with no result produced.
- **Task 12 (single-turboprop endurance UAV):** Conceptual + preliminary design P0–P10 completed; Gate C passed with actions ("pass with actions"); r2 re-size found no design at 450 shp (0/20 Gate B cells and 0/16 extended W/S cells feasible); Stage 1 return showed 0/36 feasible cells at 450 shp and 8 feasible cells at hypothetical 500–550 shp; O-1 high-Re SU2 polar validation batch (2026-12-02) verdict FAIL (31/31 cases kept, failed on lift slope at Re 3M/6M, max lift, rough-set drag at Re 6M, and medium-vs-fine drag at 0 & 8 deg; y+ missing on one Re 3M case; low-Re batch not staged).

Verdict and measured values as reported in `docs/validation/2026-11-01_report.md`. PASS and FAIL are checked against the tolerance, REPORT is informational, and "not run" means the check could not run.

| Check | Type | Verdict | Measured | Records |
|---|---|---|---|---|
| V1 oblique shock, Euler wedge 10 deg | hard | PASS | beta +0.13 deg; p2/p1 -0.12 %; M2 -0.19 % | official, `runs/task1/` |
| V2a laminar plateau pressure vs inviscid | report | REPORT | +1.69 % (expected band 0 to +6 %) | official, `runs/task1/` |
| V2b laminar wedge heat flux vs Eckert, 0.3 <= x/X_w <= 0.9 | hard | PASS | mean 1.60 %, max 1.95 % | development, final numerics |
| V3 cylinder stagnation heating vs Fay-Riddell, fine mesh | hard | PASS | -4.49 % | development, final numerics |
| V3 cylinder grid study, medium to fine | hard | PASS | -3.46 % | development, final numerics |
| V3 cylinder at entropy fix 0.1 (Roe carbuncle) | hard | FAIL | fine mesh +216.84 %; grid study +628.92 % | development, superseded (`runs/dev/2026-11-01_cylinder_v3_attempt1/`) |
| V4e Euler inlet 8/8, throat p0 and Mach | hard | PASS | -0.34 % and -0.14 % | development (`runs/dev/2026-11-01_inlet_design_point/`) |
| V4v laminar inlet 8/8, mid-50 % core p0 | soft | PASS | +0.39 % | development (`runs/dev/2026-11-01_inlet_design_point/`) |
| V4m inlet 8/8 grid study, recovery and peak heat flux, medium to fine | hard | PASS | +0.09 % and -1.68 % | development, final numerics |
| V4m inlet 12/14 corner grid study | hard | not run | diverged on both meshes | development (`runs/dev/2026-11-01_inlet_grid_study_ef03/`) |
| X1 SU2 mass-averaged total pressure vs our mass average, 8/8 runs | hard | PASS | 0.000 % | development, final numerics |
| V3 cylinder stand-off vs Billig | report | not run | no volume output | development |

Read the table with three things in mind:

- The official Task 1 records were run at entropy fix 0.1. The final numerics (Roe, entropy fix 0.3, CFL capped at 20, for every family) were chosen after the V3 failure and are used by every row marked final numerics (`docs/specs/00_decisions.md`, section 6; `runs/dev/2026-11-01_cylinder_v3_attempt3/README.md`).
- The official first-light tutorial step exited with an error and was not repeated; no physics claim depends on it (`runs/task1/README.md`).
- Known limits: within about 30 mm of a sharp leading edge, SU2's wall-node temperature departs from the imposed 300 K, so that region is kept out of both objectives (`runs/dev/2026-11-01_numerics/README.md`). The 26 deg total-turning corner does not converge, so the design box is trimmed to 24 deg total turning (`runs/dev/2026-11-01_inlet_box_diagnostics/README.md`).

## How it works

A design is two numbers, theta1 and theta2. Before anything is written to the queue, a strict schema and the physics gates check it (attached shocks, the 24 deg total-turning limit, the wall-cell Reynolds number, per `docs/specs/00_decisions.md`, sections 2.1 and 6). The numpy structured mesher builds the two-ramp inlet and its cowl, and a mesh-quality gate refuses a bad mesh with the offending value. SU2 configurations are generated from a template, and the MCP server exposes validate, create, submit, status and ingest as typed tools. Jobs travel as small JSON files on a Google Drive queue because Colab cannot accept inbound connections: a Colab worker polls the queue, rebuilds the mesh from the uploaded parameters, checks it against a fingerprint, runs SU2 and writes `result.json` or `error.json`. Post-processing in `postprocess/metrics.py` turns the surface output into the two objectives and cross-checks the recovery against SU2's own total-pressure average.

A Gaussian process (exact, in PyTorch, Matern 5/2 kernel with automatic relevance lengths) is fitted for each objective on the completed runs. Acquisition is Monte-Carlo expected hypervolume improvement, with a max-variance rule as the control. The replay harness compares these with random and Latin hypercube sampling on the same committed pool, over 10 seeds (`PLAN.md`, Task 4), so every strategy sees identical ground truth and no extra CFD is needed. The Pareto front with its posterior band, an inverse query under a heat-flux cap, and design maps are built from the surrogate, and the inverse answer is then checked by a real SU2 run submitted through the MCP tools.

## How to run

### Tests and lint

```
python -m pytest -q     # tests/; the worker tests use a fake solver (tests/fake_su2.py), no SU2 needed
ruff check .
```

### Notebooks

- `notebooks/00_su2_colab.ipynb` (Task 1): clones this repository inside Colab, downloads the SU2 v8.2.0 release binaries from the su2code GitHub releases, checks the version, runs the wedge cases and writes the records to `su2queue/runs/task1/` on Google Drive. The committed copy is `runs/task1/`.
- `notebooks/01_worker_colab.ipynb` (Task 3): mounts Drive, installs SU2 and serves the queue. See "Running the worker" below.

Both notebooks clone this repository, so the commit that created the jobs and the commit the worker runs must match.

### Running the worker

The worker runs in Colab, next to SU2, and polls a Drive folder. It never decides anything about
physics: it rebuilds the mesh and config from the uploaded `params`, checks their sha256 against the
job file, runs SU2 and writes the result. Layout and flags: `docs/specs/01_interfaces.md`.

```
pip install -e .        # at the same commit that created the jobs (the worker compares commits)
python -m worker.run_worker --queue /content/drive/MyDrive/su2queue \
    --su2-cmd "mpirun -n 2 SU2_CFD" --poll 20 --timeout 2400
```

- `jobs/<case_id>.json` is the `job.json` of a staged case (uploaded by Claude). A job is pending
  until `runs/<case_id>/status/` holds `2-done` or `2-failed`; the oldest `created_at` goes first.
- `jobs/<batch_id>.batch.json` holds many jobs in one file (made by the MCP tool `export_batch`); the
  worker handles each entry like a single job file, mixed with single files by `created_at`.
- Done: `runs/<case_id>/result.json` and a copy `runs/<case_id>.result.json`. Failed: `error.json`
  with `reason` in `mesh_mismatch`, `config_mismatch`, `bad_job`, `make_error`, `timeout`,
  `nonzero_exit`, `nan`, `postprocess_error`. Download the right file and hand its text to the MCP
  tools `ingest_result` or `ingest_error`, or save the downloaded files as `<case_id>.result.json` /
  `<case_id>.error.json` in one directory and run `python -m mcp_server.ingest_files <dir>`, which
  sends each through the same checks.
- Every result comes with `runs/<case_id>.result.sha256` and every failure with
  `runs/<case_id>.error.sha256` (digest of `runs/<case_id>/error.json`), written by the worker (and
  back-filled at start-up for older files). A copy that crossed Drive through a transcription is
  ingested only if it matches the digest (`ingest_result(..., sha256=)`, `ingest_files`).
- `--retry-reason config_mismatch` (in the notebook command) makes jobs refused for that reason
  pending again at start-up, after a worker-side fix; their `error.json` is kept as
  `error.retried.json`.
- Restart after a crash (Colab runtime reset): start the same command again. A job left at
  `1-running` whose `heartbeat.json` is older than `--stale-minutes` (default 10) is re-run;
  finished jobs are never touched. `Ctrl-C` flags nothing.
- To retry a failed job, delete its `status/2-failed` and `status/1-running` files by hand; the
  worker itself never deletes or moves anything.
- `--once` processes at most one job and exits (tests). One worker per queue folder.
- Tests: `python -m pytest -q tests/test_worker_*.py tests/test_ingest.py` (fake SU2, no SU2 needed).

## Repository layout

- `physics/`: analytic relations (shocks, atmosphere, Eckert, Fay-Riddell) and the physics gates.
- `geometry/`, `cases/`, `postprocess/`: parametric geometry and mesh, SU2 configs, metrics and validation checks.
- `mcp_server/`, `worker/`: the MCP tools and the Colab queue worker.
- `surrogate/`, `analysis/`: models (GP, two-level GP, feasibility classifier), acquisition and the replay harnesses; Pareto front and inverse queries.
- `drone/`, `conceptual/`, `measurement/`, `prelim/`, `geometry3d/`, `data/`, `specs/`: drone sizing, conceptual & preliminary design, measurement routines, preliminary solvers, 3D geometry, design data tables, and specifications.
- `notebooks/`: Colab notebooks. `designs/`: committed design tables, including the 96-point Sobol pool. `tests/`: pytest.
- `runs/`: committed run records (inputs, configuration, solver version, history, result). See `runs/README.md`.
- `docs/specs/`: decisions (`00_decisions.md`), interfaces (`01_interfaces.md`) and per-task specs. `docs/validation/`: generated validation reports. `docs/transcripts/`: recorded agent sessions.

## Honesty rules

Every number, plot and claim in the docs or slides must come from a run recorded in `runs/`, and anything not yet run is said to be not yet run. Validation against analytic cases comes before any machine learning, and a failed check is reported rather than tuned away: the cylinder failure at entropy fix 0.1 stays in `runs/dev/` beside the change that fixed it. Active learning is compared with random and Latin hypercube sampling on the same pool, and the comparison is reported whether or not active learning wins. Only converged and stationary runs train the surrogate (`docs/specs/00_decisions.md`, section 6). Only open data and open solvers are used, and no secrets or personal data are committed.

## Licence

The code in this repository is the author's. The repository does not yet contain a licence file for that code. SU2 is licensed under the LGPL and is not vendored here: the notebooks download the SU2 release binaries at run time from the su2code GitHub releases, and the tutorial case from su2code/Tutorials.
