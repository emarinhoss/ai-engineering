# Feature Specification: Pipeline Hardening, UQ Calibration & Task 12 Decision Acceleration

**Feature ID:** `001-pipeline-hardening`  
**Status:** Approved for Implementation  
**Date:** 2026-12-27  
**Scope:** Evaluation Tracks 1, 2, 3, and 4 (offline/pure-Python/PyTorch — preserving all committed `runs/`, git history, and legacy hashes)

---

## 1. Problem Statement & Objectives

Following a comprehensive audit of the merged `main` branch (`8ad8fe7`, spanning Tasks 1–12), four concrete bottlenecks limit the repository from cleanly achieving its core goal (a reliable, explainable, gated, automated physics-ML engineering pipeline):

1. **Packaging, hygiene, and documentation drift (Track 1):** `pyproject.toml` omits `drone*`, `geometry3d*`, `pyyaml`, and `Pillow`; `tests/task10` fails collection when `python-pptx` is absent; `ruff check .` reports 377 errors (including 3 `B023` closure warnings and 11 `SIM115` unclosed file handles); there is no CI workflow; and `README.md` / `handoff.md` lag behind Tasks 10–12 and the Dec 2 O-1 validation verdict.
2. **Automation & architectural fragmentation (Track 2):** `mcp_server/schemas.py` uses a fragile 204-line monolithic `CaseParams` model; `mcp_server/queue.py` hardcodes `inlet2r` in `queue_batch()` and `list_results()` and leaves `status()` telemetry (`iterations`, `elapsed_s`, `last_rms_rho`) unimplemented (`None`); four modules in `measurement/` and `prelim/` globally monkey-patch private attributes (`uav._geometry`, `uav._leg_speed`, `TableEngine._full_throttle`).
3. **Surrogate uncertainty under-coverage & linear feasibility limits (Track 3):** Exact GP 90% intervals under-covered on Task 10 (43–78% coverage), contributing to the 32-design inverse confirmation miss; `GP` and `TwoLevelGP` lack MAP regularization, finite-sample conformal calibration, and heteroscedastic observation noise for drift-heavy runs; `surrogate/feasibility.py` uses linear logistic regression, failing on non-convex/multi-gate boundaries.
4. **Task 12 decision bottleneck & structural sprawl (Track 4):** Box ($L_\infty$) info-gap analysis simultaneously pushes 30+ independent assumptions to worst-case extremes (yielding zero feasible cells at 450 shp in `r2`), while multi-hour grid searches lack surrogate assistance, and `prelim/` scatters 320 hardcoded date paths and split-brain geometry across 41 files.

---

## 2. User Stories & Acceptance Requirements

### US1 — Reproducible Packaging, Clean Lint, CI & Synchronized Docs (Track 1)
*As an engineer cloning or evaluating the repo, I can install it cleanly with `pip install -e .`, run `ruff check .` with 0 errors and `pytest` without optional presentation/CAD dependencies, and read accurate up-to-date status docs.*

- **FR-1.1:** Update `pyproject.toml` so `[tool.setuptools.packages.find]` includes `drone*` and `geometry3d*`; add `pyyaml` and `pillow` to runtime dependencies; move `pytest`/`ruff` to `[project.optional-dependencies] dev` (keeping backward compatibility for `test = ["cantera>=3.1"]`) and add `talk = ["python-pptx", "lxml"]`.
- **FR-1.2:** Guard `pptx` imports in `tests/task10/test_deck_drone*.py` (and `tests/test_build_deck.py` if needed) using `pytest.importorskip("pptx")` so `pytest` collects and passes cleanly without `python-pptx`.
- **FR-1.3:** Resolve all `ruff check .` errors so `ruff check .` exits 0 across the entire repository (preserving behavior; explicitly binding loop variables for `B023`, closing file handles with `with` for `SIM115`, adding `check=` on `PLW1510`, removing unused imports/variables, and resolving `ISC004`/`RUF059`/`F541`/`I001` cleanly).
- **FR-1.4:** Add `.venv/` to `.gitignore`, add an LFS-ready `.gitattributes` for future large binary/run artifacts (without rewriting existing git history or altering committed `runs/`), and add `.github/workflows/ci.yml` running `ruff check .` and `pytest`.
- **FR-1.5:** Update `README.md` to summarize all four studies (Tasks 1–7, Task 9, Task 10–11, Task 12 + O-1 FAIL) accurately from committed records, and append the 2026-12-02 O-1 validation FAIL status note to `handoff.md`.

### US2 — Generalized MCP Pipeline, Discriminated Schemas & Zero Monkey-Patching (Track 2)
*As an agent or operator running any problem family through the MCP server, I get strict family-specific schemas, multi-family batch/result/status tools, and thread-safe dependency injection instead of global monkey-patching.*

- **FR-2.1:** Refactor `mcp_server/schemas.py` from a monolithic `CaseParams` into a Pydantic v2 discriminated union (`Inlet2RParams`, `Inlet3RParams`, `WedgeParams`, `CylinderParams`, `Airfoil2DParams`, `DroneParams`) while preserving exact `validate(params) -> (model, errors, warnings)`, `to_params(model) -> dict`, and 100% identical canonical `case_id` hashes for all existing parameter dicts.
- **FR-2.2:** Generalize `mcp_server/queue.py` (`queue_batch`, `list_results`) via a declarative per-family registry supporting `inlet2r`, `inlet3r`, `wedge`, `cylinder`, `airfoil2d`, and `drone` (preserving backwards-compatible `inlet2r` defaults and output keys), and implement live telemetry in `status()` reading `heartbeat.json` and `history.csv` (`iterations`, `elapsed_s`, `last_rms_rho`) when present.
- **FR-2.3:** Remove all four runtime global monkey-patches (`uav._leg_speed`, `uav._geometry` in two places, `TableEngine._full_throttle`) by adding clean optional keyword hooks (`geometry_fn=None`, `leg_speed_fn=None` on `conceptual/uav.py` and `Built.build`, and `throttle_observer=None` on `TableEngine`), updating all callers in `measurement/info_gap.py`, `prelim/p3_loft.py`, `prelim/p4b_trade.py`, and `prelim/p0_baseline.py` with zero numerical change.

### US3 — Calibrated Surrogate UQ, Drift-Weighted Noise & Nonlinear Feasibility (Track 3)
*As a physics-ML engineer trusting surrogate intervals for inverse design and active learning, my GP intervals achieve reliable empirical coverage, down-weight high-drift CFD runs, and accurately learn nonlinear failure boundaries.*

- **FR-3.1:** Extend `surrogate/gp.py` (`GP`) with optional:
  - Weakly informative MAP log-priors (`prior_strength`, default `0.0` for exact backwards compatibility or configurable MAP mode) on log-lengthscales and log-noise variance to prevent 6D small-$n$ lengthscale collapse.
  - Per-point heteroscedastic observation noise (`obs_noise: Tensor | array | None` in `fit(X, y, obs_noise=None)`), adding `diag(obs_noise)` to $K + \sigma^2 I$ so noisy/drifting CFD runs are automatically down-weighted.
  - A `ConformalCalibrator` (split or LOO-CV nonconformity score scaling $\hat{q}_{1-\alpha}$) returning calibrated prediction intervals with finite-sample coverage guarantees.
- **FR-3.2:** Extend `surrogate/mf_gp.py` (`TwoLevelGP`) to propagate $\hat{\rho}$ GLS parameter uncertainty (`Var(rho) * mL^2` term, opt-in via `include_rho_var=True` or default-safe flag) and support optional `obs_noise_H` on high-fidelity observations.
- **FR-3.3:** Upgrade `surrogate/feasibility.py` with a `KernelFeasibility` (RBF kernel logistic regression / Nyström or exact kernelized classifier) and `margin_feasibility` helper for continuous gate margins, while retaining the existing `Feasibility` linear class interface for backwards compatibility.
- **FR-3.4:** Provide a reproducible verification test suite (`tests/test_surrogate_upgrades.py`) verifying: (a) heteroscedastic GP down-weights corrupted high-noise points, (b) conformal calibration brings 90% interval coverage into $[0.85, 0.96]$ on synthetic 6D under-covered regimes, (c) `TwoLevelGP` with `obs_noise_H` and `include_rho_var` behaves accurately, and (d) `KernelFeasibility` separates non-convex (XOR/ring/corner) failure regions where linear `Feasibility` fails.

### US4 — Task 12 Budgeted/Ellipsoidal Info-Gap, Surrogate-Assisted Sizing & Unified Manifest/State (Track 4)
*As an aircraft designer running Task 12 conceptual/preliminary design trades, I can evaluate realistic ellipsoidal/budgeted uncertainty sets alongside worst-case box horizons, search `(W/S, A, P)` continuously via surrogate-assisted sizing, and pass a single unified `AircraftState` and manifest without hardcoded date paths.*

- **FR-4.1:** Add ellipsoidal ($L_2$) and budgeted ($L_1$-constrained Bertsimas–Sim, parameter $\Gamma$) uncertainty set evaluations (`measurement/info_gap_sets.py`) interoperable with `measurement/info_gap.py`'s `uncertain_variables` and `Built` model—allowing side-by-side comparison of box ($L_\infty$), ellipsoidal ($L_2$), and budgeted ($\Gamma$) robustness horizons without modifying legacy `info_gap.py` verdicts.
- **FR-4.2:** Add a surrogate-assisted continuous sizing explorer (`prelim/surrogate_sizing.py`) built on `surrogate/gp.py` + `surrogate/feasibility.py` that searches continuous `(W/S, A, P)` design space with exact verification of every proposed candidate (respecting Constitution Article II: the LLM never picks points, and every reported number comes from the exact sizing solver).
- **FR-4.3:** Create a unified immutable `AircraftState` dataclass and `DesignManifest` loader (`prelim/design_state.py`) that binds one geometry/loft, wing placement, weight buildup, and run-record paths together—eliminating split-brain wing/area assumptions and providing a clean replacement for hardcoded date paths in new workflows.
- **FR-4.4:** Add comprehensive unit tests (`tests/task12/test_info_gap_sets.py`, `tests/task12_pd/test_design_state.py`, `tests/task12_pd/test_surrogate_sizing.py`) verifying mathematical properties (monotonicity: $h_{\text{box}} \le h_{\text{budgeted}}(\Gamma) \le h_{\text{ellipsoid}}$ for matching normalization), exact candidate verification, and manifest/state invariants.

---

## 3. Non-Functional Requirements & Constraints
- **NFR-1 (Zero historical mutation):** No file under `runs/` is modified or deleted; no existing `case_id` hash changes.
- **NFR-2 (Clean test execution):** Full `pytest` suite (excluding optional `cantera`/`openvsp`/`pptx` when absent) passes with 0 failures and 0 errors.
- **NFR-3 (Zero lint errors):** `ruff check .` exits 0.
- **NFR-4 (Explainability):** Every new module is concise, well-documented, pure Python/NumPy/PyTorch/SciPy, and explainable line by line.

---

## 4. Out of Scope
- Live SU2 or OpenVSP solver runs on Colab (no SU2 binary in this VM; Track 5 excluded by user).
- Rewriting git history or migrating existing committed `runs/` blobs to Git LFS.
- Deleting or moving historical `prelim/r2_*.py` or `docs/talk/build_deck*.py` scripts (kept intact per user preference).
