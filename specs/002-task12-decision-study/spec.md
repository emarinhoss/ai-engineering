# Feature Specification: Task 12 450 shp Decision Study (Budgeted/Ellipsoidal Info-Gap & Surrogate Continuous Sizing)

**Feature ID:** `002-task12-decision-study`  
**Status:** Approved for Implementation  
**Date:** 2026-12-27  
**Constitution:** [`.specify/memory/constitution.md`](../../.specify/memory/constitution.md)  
**Context:** Closes the open owner decision from [`docs/validation/2026-12-01_task12_stage1_return.md`](../../docs/validation/2026-12-01_task12_stage1_return.md) Section 7 without altering any existing `r1`, `r2`, or Stage 1 return records.

---

## 1. Problem Statement & Decision Questions

Under `r2`'s ruled ledger (`data/task12/ledger_r2.yaml`, encoding Gate C rulings PD-31 to PD-36 including `cd0_factor` $\pm 10\%$, re-centered `airfoil_cl_max`, shaft weight `2–10 lb/ft`, and P1's five bands):
- The worst-case $L_\infty$ box info-gap set simultaneously places all 37+ uncertain variables at their $h_T = 1.05$ extremes.
- Under that box set, **0 of 36 Stage 1 cells** close at the real **450 shp Rolls-Royce M250-B17F** rating (`runs/task12/pd/2026-11-30/stage1_return/screen/`). All 8 feasible cells found in `2026-12-01` required a hypothetical photo-scaled **500 or 550 shp** engine.
- Meanwhile, the Stage 1 return only evaluated discrete integer `(W/S, A)` grids at 4 powers (`450, 475, 500, 550` shp).

This study answers three concrete, decision-grade questions using recorded, reproducible runs and zero invented numbers:

### Question 1 — Does `r1` (450 shp, `W/S = 13, A = 8`) already meet Gate B ($h \ge 1.0$) and $h_T = 1.05$ under `r2`'s ruled ledger when simultaneous uncertainty is budgeted or ellipsoidal?
- Evaluate the committed built aircraft **`r1`** (`runs/task12/pd/2026-11-29/p9b/pass3/r1/design_pusher.json`) against **`r2`'s full uncertainty ledger** (`data/task12/ledger_r2.yaml`, every band acting — no band narrowed or dropped) across:
  - **Box ($L_\infty$):** $\|u\|_\infty \le h$ (legacy worst-case reference).
  - **Bertsimas–Sim budgeted ($L_1$-constrained):** $\|u\|_\infty \le h,\; \|u\|_1 \le \Gamma h$ for $\Gamma \in \{3, 5, 8, 12\}$.
  - **Ellipsoidal ($L_2$):** $\|u\|_\infty \le h,\; \|u\|_2 \le r h$ for $r \in \{1.0, 2.0, 3.0\}$.
- Report `R5_guarantee` (mission flyable at 3.5 h AND fuel $\le$ `fuel_lb`), `R5_cliff` (transit power ratio $\le 1.0$), `R7_TO`, `R7_LD`, and `R7 = min(R7_TO, R7_LD)` for every uncertainty set, plus which variables drive the worst case at each horizon.

### Question 2 — Can a re-sized 450 shp M250-B17F aircraft meet Gate B ($h \ge 1.0$) and $h_T = 1.05$ under `r2`'s ruled ledger for budgeted or ellipsoidal sets?
- Size 450 shp candidates on `(W/S, A)` with `data/task12/ledger_r2.yaml` (using `robust_sizing.sized_aircraft_guess` and exact `info_gap.Built` verification) over `L_sized` to find the **largest budget $\Gamma^*$** and **largest ellipsoid radius $r^*$** at which a **real 450 shp M250-B17F** aircraft satisfies **all Stage 1 compliance rows, `R5_guarantee` $\ge 1.05$, and `R7` $\ge 1.00$**.
- Report honestly whether 450 shp closes at each $(\Gamma, r)$ level, and report exact `W0`, `fuel`, `span`, `L_sized`, `V_C`, and margins for any feasible 450 shp design found.

### Question 3 — Under the unchanged $L_\infty$ box rule, what is the continuous minimum power and lightest design over `(W/S, A, P)`?
- Run `prelim/surrogate_sizing.run_surrogate_sizing` (`KernelFeasibility` + `GP.map_default` + `ConformalCalibrator` + cEI, with **mandatory exact verification** via `robust_sizing.evaluate_candidate_sets` on `r2`'s start corner sets) over continuous:
  - `W/S` $\in [11.0, 16.0]$ lb/ft²
  - `A` $\in [7.0, 10.5]$
  - `P` $\in [450.0, 560.0]$ shp
- Two independent continuous surrogate-sizing runs:
  - **Run 3a (Min-Power):** minimize `P_hp` subject to holding `r2`'s box start corners at $h_T = 1.05$ and zero Stage 1 compliance failures (resolving the exact power threshold between 475 and 500 shp).
  - **Run 3b (Min-Weight):** minimize `W0_lb` over `(W/S, A, P)` subject to the same exact feasibility criterion (comparing against the discrete grid's lightest 4,001.4 lb at 550 shp and 4,039.5 lb at 500 shp).

---

## 2. Functional & Non-Functional Requirements

- **FR-1:** Implement `prelim/task12_decision_study.py` with subcommands:
  - `r1-sets` (Question 1: `r1` evaluated under `r2`'s ledger across box, budgeted $\Gamma \in \{3, 5, 8, 12\}$, and ellipsoid $r \in \{1, 2, 3\}$).
  - `resize-450` (Question 2: exact 450 shp sizing and horizon verification across budgeted $\Gamma$ and ellipsoid $r$ sets).
  - `surrogate-box` (Question 3: continuous min-power and min-weight surrogate sizing under `r2`'s box start sets).
  - `report` (pure generator reading ONLY the recorded JSON files under `runs/task12/pd/2026-12-27/decision_study/` and writing `docs/validation/2026-12-27_task12_decision_study.md`).
- **FR-2:** Every run record JSON records `git_commit`, `inputs` (ledger path & SHA-256, reference design path & SHA-256 via `DesignManifest`), `seed`, `runtime_s`, and exact per-evaluation details.
- **FR-3:** Unit tests `tests/task12_pd/test_decision_study.py` verify the scoring adapters, manifest hashing, report generation from recorded JSONs (checking every quoted table number matches its JSON record), and fast synthetic end-to-end execution.
- **NFR-1 (Honesty & Non-Mutation):** Existing records under `runs/task12/pd/2026-11-*` and `runs/task12/pd/2026-12-01/` are strictly read-only. New records live exclusively under `runs/task12/pd/2026-12-27/decision_study/`.
- **NFR-2 (Clean Lint & Tests):** `ruff check .` exits 0; new and existing Task 12 tests pass cleanly.

---

## 3. Out of Scope
- Changing any physical band width in `data/task12/ledger_r2.yaml` (all Gate C rulings remain strictly intact).
- Re-running 3D loft / OpenVSP / SU2 CFD on newly proposed points (noted clearly as follow-on work if the owner adopts a budgeted uncertainty ruling or selects a cell).
