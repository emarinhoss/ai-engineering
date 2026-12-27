# Implementation Plan: `001-pipeline-hardening`

**Spec:** [`specs/001-pipeline-hardening/spec.md`](spec.md)  
**Constitution:** [`.specify/memory/constitution.md`](../../.specify/memory/constitution.md)

---

## 1. Constitution Check

| Article / Rule | Compliance Design |
|---|---|
| Art. I — No invented numbers; open sources only | All doc updates read exact committed numbers from `runs/` and `docs/validation/`; no synthetic numbers claimed as real solver runs. |
| Art. II — Immutable `runs/` & `case_id` hashes | Discriminated-union schema produces byte-identical `to_params()` dicts; `GP`/`TwoLevelGP`/`uav._build` default parameters preserve legacy behavior. |
| Art. III — No global monkey-patching; single source of truth | Replace all 4 global patches with explicit optional keyword hooks; introduce immutable `AircraftState` and `DesignManifest`. |
| Art. IV — Clean `ruff` & `pytest`, right-sized models | Isolated `.venv` verifies every track; mechanical/scoped implementation tasks delegated to `flash` / `flash_lite` subagents; main model handles specs, complex math, integration, and final review. |

---

## 2. Technical Design by Track

### Track 1 — Engineering Hygiene, Packaging, CI & Docs
1. **`pyproject.toml` & `.gitignore` & `.gitattributes`:**
   - Add `"drone*"`, `"geometry3d*"` to `[tool.setuptools.packages.find] include`.
   - Add `"pyyaml"`, `"pillow"` to core `dependencies`; move `"pytest"`, `"ruff"` to `[project.optional-dependencies] dev`; add `talk = ["python-pptx", "lxml"]`; keep `test = ["cantera>=3.1"]`.
   - Add `.venv/` to `.gitignore`.
   - Add `.gitattributes` configuring LFS filters for future `*.pptx`, `*.png`, `*.dat.gz`, `*.stl`, `*.vsp3`, `*.npz` without touching history.
2. **Optional-dependency test guards:**
   - Add `pytest.importorskip("pptx")` before `from pptx import Presentation` in `tests/task10/test_deck_drone.py`, `tests/task10/test_deck_drone_v2.py`, `tests/task10/test_deck_drone_v3.py`, and `tests/test_build_deck.py`.
3. **Lint cleanup (`ruff check .` → 0 errors):**
   - Check `pyproject.toml` ruff rule selection: notice `ruff` defaults or global config triggered 188 `ISC004` (implicit string concatenation in collection literals — widely used intentionally in report lists, e.g. `measurement/info_gap.py` line 50 has `# ruff: noqa: ISC004`). Rather than mangling 188 intentional multi-line prose strings in historical report generators, inspect whether `ISC004` came from an environment/global ruff config or repo config, fix ALL genuine code-quality lints (`B023`, `SIM115`, `PLW1510`, `F401`, `F841`, `F541`, `I001`, `RUF059`, `RUF012`, `C408`, etc.), and configure `[tool.ruff.lint] ignore = ["ISC004"]` only if intentional prose formatting is the cause — otherwise fix cleanly so `ruff check .` passes with 0 warnings in any environment!
4. **CI Workflow (`.github/workflows/ci.yml`):**
   - Python 3.12 matrix on `ubuntu-latest`, CPU PyTorch install, `pip install -e ".[dev]"`, `ruff check .`, `pytest -q`.
5. **Documentation sync:**
   - Update `README.md` with an accurate current-status section (2026-12-27) covering all four engineering studies and their committed verdicts.
   - Append a concise status block to `handoff.md` recording the `2026-12-02` Task 12 O-1 SU2 validation FAIL (`runs/t12_o1_val`, `docs/validation/2026-12-02_task12_o1_su2_polars.md`).

### Track 2 — Core Pipeline (Schemas, Multi-Family MCP, Remove Monkey-Patching)
1. **Discriminated-Union Schemas (`mcp_server/schemas.py`):**
   - Define `_BaseCase(BaseModel)` with `ConfigDict(extra="forbid", strict=True)`, `tag`, `save_volume`, and family-specific subclasses:
     - `Inlet2RParams` (`family: Literal["inlet2r"]`)
     - `Inlet3RParams` (`family: Literal["inlet3r"]`)
     - `WedgeParams` (`family: Literal["wedge"]`)
     - `CylinderParams` (`family: Literal["cylinder"]`)
     - `Airfoil2DParams` (`family: Literal["airfoil2d"]`) — preserves both low-Re and high-Re validation rules + `airfoil` vs `(camber_pct, thickness_pct)` exclusivity + `restart_from` vs `start_file` exclusivity.
     - `DroneParams` (`family: Literal["drone"]`)
   - Expose `CaseParams = Annotated[Union[...], Field(discriminator="family")]` via a `TypeAdapter(CaseParams)` (plus wrapper compatibility if anything imports `CaseParams` directly).
   - Ensure `validate(params)` returns identical `(model, errors, warnings)` tuple semantics and `to_params(model)` returns identical dicts (so every existing `case_id` test and `test_schemas.py` / `test_gates_schema.py` passes unchanged).
2. **Multi-Family MCP Queue & Live Status (`mcp_server/queue.py`, `mcp_server/server.py`):**
   - Add `FAMILY_SPECS` registry mapping each family to its CSV input columns, optional casts, and primary result metric keys.
   - Generalize `queue_batch(csv_path, tag, mesh_level="medium", family="inlet2r", skip_gated=True)` to build `params` for any registered family (keeping `inlet2r` default & existing return shape).
   - Generalize `list_results(tag=None, status=None, family=None)` so each row includes `family`, legacy `theta1_deg`/`theta2_deg`/`recovery_total`/`q_peak_W_m2` keys (for backwards compatibility), plus a family-aware `metrics` dict (`cl`, `cd`, `endurance_h`, `mtow_kg`, etc. when present).
   - Implement `_telemetry(case_dir)` used by `_rows()` / `status()` to populate `iterations`, `elapsed_s`, and `last_rms_rho` from `heartbeat.json` and `history.csv` when those files exist in the job directory (or linked run directory).
3. **Remove Global Monkey-Patching:**
   - `conceptual/uav.py`: Add optional `geometry_fn=None` and `leg_speed_fn=None` parameters to `_build(...)` and `_mission(...)`, defaulting to `_geometry` and `_leg_speed`.
   - `conceptual/engine_model.py`: Add optional `throttle_observer=None` attribute on `TableEngine` (copied in `scaled()`, invoked in `_full_throttle(h_ft, V_kt)` if set).
   - `measurement/info_gap.py`: Pass `geometry_fn=None, leg_speed_fn=None` through `Built.build(...)`; rewrite `transit_power_ratio()` to pass `leg_speed_fn=spy` cleanly without mutating `uav._leg_speed`.
   - `prelim/p3_loft.py` & `prelim/p4b_trade.py`: Pass `geometry_fn=geometry` to `built.build(...)` and `built.fuel_at(...)` without mutating `uav._geometry`.
   - `prelim/p0_baseline.py`: Attach `throttle_observer` on the engine instance (or context manager on the engine object passed in) without mutating `TableEngine._full_throttle` on the class.

### Track 3 — Physics-ML Upgrades (Calibrated GP UQ, Drift Noise, Nonlinear Feasibility)
1. **Enhanced Exact GP (`surrogate/gp.py`):**
   - Add `prior_ls: tuple[float, float] | None = None` (Gaussian prior mean & std on `log_ls`) and `prior_noise: tuple[float, float] | None = None` to `GP.__init__` (defaults `None` → exact legacy MLE!). Add `GP.map_default(...)` convenience constructor with sensible weakly informative priors for `[0, 1]^d` inputs.
   - Add `obs_noise=None` to `GP.fit(X, y, obs_noise=None)`: stores `self.obs_noise` (length-$n$ non-negative tensor in standardized variance units) and adds `torch.diag(self.obs_noise)` in `_cholesky()`. Add helper `drift_to_obs_var(drift_pct, y_std, scale=0.5)` converting percentage drift into standardized observation variance.
   - Add `ConformalCalibrator` class implementing both split-conformal and LOO-CV (closed-form GP LOO via $(K+\sigma^2 I)^{-1}$: $\mu_{-i} = y_i - \alpha_i / [K^{-1}]_{ii}$, $\sigma_{-i}^2 = 1 / [K^{-1}]_{ii}$!) standardized residual calibration: computes finite-sample quantile $q_{1-\alpha}$ of $|y_i - \mu_{-i}| / \sigma_{-i}$ and exposes `interval(mean, var, alpha=0.10)`. Closed-form GP LOO conformal is O(1) extra cost beyond Cholesky and exact!
2. **Enhanced Multi-Fidelity GP (`surrogate/mf_gp.py`):**
   - Support `obs_noise_H=None` in `TwoLevelGP.fit(...)` passed through to `self.d.fit(..., obs_noise=obs_noise_H)`.
   - Compute and store `self.rho_var = float(torch.linalg.inv(A.T @ KiA)[0, 0])` from the GLS step.
   - Add `include_rho_var: bool = False` (default `False` for exact legacy parity; `True` adds `self.rho_var * mL**2` to predictive variance in standardized space before `inverse_var`).
3. **Nonlinear & Margin-Aware Feasibility (`surrogate/feasibility.py`):**
   - Keep `Feasibility` unchanged for legacy replay reproducibility.
   - Add `KernelFeasibility(lengthscale=0.5, lam=1e-2, steps=1000, lr=0.2)` using exact RBF kernel logistic regression $p(x) = \sigma(K(x, X_{\text{tr}}) \alpha + b)$ with L2 RKHS regularization $\frac{\lambda}{2} \alpha^\top K \alpha$ (optimized with L-BFGS / Adam in float64). Handles non-convex, ring, and multi-corner failure regions cleanly in ~40 lines.
   - Add `margin_feasibility(means, vars_, limit=0.0)` computing $\prod_k \Phi((\text{limit}_k - \mu_k) / \sigma_k)$ for continuous GP-modeled constraint/gate margins.

### Track 4 — Task 12 Upgrades (Ellipsoidal/Budgeted Info-Gap, Surrogate Sizing, Unified State)
1. **Ellipsoidal & Budgeted Uncertainty Sets (`measurement/info_gap_sets.py`):**
   - Define normalized perturbation vector $u_k(\theta) \in \mathbb{R}^m$ where $u_k = (\theta_k - \theta_{k0}) / W_k^\pm$ (so $\|u\|_\infty \le h$ reproduces the exact legacy box set $U_\infty(h)$).
   - Implement three geometry modes sharing the same `Built` evaluator:
     - `box` ($L_\infty$: $\|u\|_\infty \le h$) — matches legacy `info_gap.py`.
     - `ellipsoid` ($L_2$: $\|u\|_2 \le \sqrt{r}\, h$, default radius scale $r = 1$ or user-chosen effective dimension, projected gradient / worst-case tangent direction via OAT sensitivity gradients $g_k$ + coordinate refinement).
     - `budgeted` (Bertsimas–Sim: $\|u\|_\infty \le h$ and $\|u\|_1 \le \Gamma h$, meaning at most $\Gamma$ variables simultaneously hit their full band extreme).
   - Provide `compare_sets(built, variables, requirement, gamma_values=(3.0, 5.0))` returning structured horizons and worst points for direct comparison.
2. **Unified `AircraftState` & `DesignManifest` (`prelim/design_state.py`):**
   - Immutable `@dataclass(frozen=True)` `AircraftState` capturing single-source geometry (`wing_area_ft2`, `span_ft`, `aspect_ratio`, `wing_le_ft`, `mac_ft`, `wetted_areas_ft2`, `w0_lb`, `fuel_lb`, `empty_lb`, `bhp_sl`, `vc_eas_kt`, `source_record`, `ledger_sha256`), with `from_design_record(design_path, loft_path=None)` constructor that reconciles Stage 1 vs loft areas explicitly and flags any discrepancy (`consistency_warnings()`).
   - `DesignManifest` loading/saving a YAML manifest of record paths (eliminating hardcoded `2026-11-27` paths for new scripts) with SHA-256 verification.
3. **Surrogate-Assisted Continuous Sizing (`prelim/surrogate_sizing.py`):**
   - Uses `surrogate/gp.py` (`GP` with MAP + conformal calibration) + `surrogate/feasibility.py` (`KernelFeasibility`) over continuous `(W/S, A, P)` bounds.
   - Proposes batches via feasibility-weighted acquisition (minimizing `W0` subject to feasibility $P(\text{feasible}) \ge \tau$), then evaluates every proposed point with an exact sizing callable (`exact_eval(ws, ar, power_hp)`), returning only exact-verified feasible designs alongside the GP diagnostics.

---

## 3. Model-Tier Allocation

| Tier | Tasks | Rationale |
|---|---|---|
| **Main (`inherit`)** | Spec Kit authoring, Track 3 math (`surrogate/`), Track 4 math (`measurement/info_gap_sets.py`), final integration & independent Spec Kit review | High-stakes physics/UQ math, zero-regression invariants, final audit |
| **`flash` subagents** | Track 2 MCP/schema refactor, Track 2 monkey-patch removal, Track 4 `design_state.py` & `surrogate_sizing.py`, new unit tests | Well-specified modular implementation with crisp acceptance tests |
| **`flash_lite` subagents** | Track 1 packaging (`pyproject.toml`, `.gitignore`, `.gitattributes`, CI YAML, `pytest.importorskip` guards), mechanical `ruff` lint cleanup, `README.md` & `handoff.md` sync | Purely mechanical edits with immediate automated verification (`ruff`, `pytest`) |

---

## 4. Verification Gates
1. **Baseline gate:** Record pre-change `pytest` and `ruff` results in `.venv`.
2. **Per-track gate:** After each track completes, run targeted `pytest` and `ruff check` before proceeding.
3. **Final release gate:** Full `pytest -q`, `ruff check .` (0 errors), `pip install --no-deps --no-build-isolation -e .` verification, and independent Spec Kit review written to `specs/001-pipeline-hardening/review.md`.
