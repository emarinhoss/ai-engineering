# Spec 009 Review — Task 12 r2 (PD-41 + PD-42) 6-DOF Stability, Control-Surface Sizing & Flying Qualities

- **Date:** 2027-01-01
- **Spec:** `specs/009-task12-r2-6dof-flying-qualities/spec.md`
- **Status:** Complete and ratified by owner ruling **PD-43** (`docs/specs/00_decisions.md`, `data/task12/pd_r2_detailed_design_rulings.yaml`)

## 1. Deliverables & Verification

- **Code:** `prelim/r2_flight_dynamics_vspaero.py` (OpenVSP 3.57.1 / `VSPAERO v.7.2.2` runner), `prelim/r2_flight_dynamics.py` (3D inertia, hybrid derivative assembly, 6-DOF eigenanalysis, MIL-STD-1797A grading, control/crosswind/EP-4 pull-out sizing, figure & report renderer).
- **Records:** `runs/task12/r2_risks/flight_dynamics/{vspaero_input.json,vspaero_fd.json,flight_dynamics.json}`.
- **Report & figures:** `docs/validation/2027-01-01_task12_r2_flight_dynamics.md`, `docs/validation/figures/2027-01-01_task12_r2_flight_dynamics/{eigenvalues_and_fq,control_and_crosswind}.{png,json}`.
- **Tests:** `tests/task12_pd/test_r2_flight_dynamics.py`.

## 2. Key Technical Findings & Diagnostics

- **OpenVSP control-group & fuselage-mesh diagnostics caught early:**
  - Verified OpenVSP symmetric `WING` `SS_CONTROL` gains: `(+1, +1)` produces antisymmetric deflection (aileron), while `(+1, -1)` produces symmetric deflection (elevator); positive rudder corresponds to TE-right and is multiplied by `-1` to match aerospace `+delta_r = TE-left`.
  - Isolated thick-panel `0.01°` GMRES jitter in VSPAERO `-stab` and fuselage needle-panel singularity (`n_fus_u = 8`), curing both via a hybrid methodology: noise-free L2 thin-VLM `-stab` (`L1`/`L2` mesh deltas `0.31%–3.22%`) combined with matched-mesh Spec-007-verified thick+thin finite-difference sweeps (`L1_full` `3,018` panels + `L2_full` `8,796` panels, guarded by an automated drag & slope-symmetry assertion).
  - Full-aircraft `Cn_beta` (`+2.0°` dihedral): `+0.0737 /rad` at `L1_full` (`+0.0841 /rad` at `L2_full` vs Spec 007 `0°`-dihedral `+0.0791 /rad`), `Cl_beta` body interference drops from `+0.0127 /rad` (`0°`) to `+0.0032 /rad` (`+2.0°`, full-aircraft `L2_full` `Cl_beta = -0.0586 /rad`), and fuselage+sponson+turret pitch destabilization `dCm_alpha = +0.1739 /rad` places aft-CG static margin at `0.114–0.117`.
- **3 Detailing Adjustments & Dihedral Trade (`0.0°` baseline vs `+2.0°` selected vs `+2.5°` trade):**
  - **Wing dihedral (`+2.0°` selected):** Raising low-wing dihedral from `0.0°` to `+2.0°` moves bare-airframe overall MIL-STD-1797A compliance from **`4/8` to `8/8` Level 1 (`40/40` mode checks)**:
    - **Short Period:** `8/8` Level 1 (`ω_n = 2.37–4.80 rad/s`, `ζ_sp = 0.79–0.97`, `CAP = 0.71–1.42`).
    - **Phugoid:** `8/8` Level 1 (`ζ_ph = 0.064–0.160`, `T = 19.4–43.6 s` with turboprop constant-power `X_u`).
    - **Dutch Roll:** `8/8` Level 1 (`ω_n,dr = 1.37–2.25 rad/s`, `ζ_dr = 0.112–0.244`, `ζ_dr ω_n,dr = 0.153–0.504 rad/s`) — no yaw damper required.
    - **Roll Subsidence:** `8/8` Level 1 (`τ_r = 0.071–0.271 s`).
    - **Spiral:** `8/8` Level 1 (`T_2 = 16.7–16.8 s` approach Cat C vs `>= 12 s`; `46.0–46.2 s` loiter Cat B vs `>= 20 s`; `110.5–117.0 s` cruise/`V_C`).
    - *Why `+2.0°` beats `+2.5°`:* The `+2.5°` VSPAERO trade check drops `loiter_20kft` TO Dutch-roll `ζ_dr ω_n,dr` to `0.146 rad/s` (just below `0.150 rad/s` Level 1) and trims high-alpha approach spiral `T_2` to `11.5 s` (`5/8` overall Level 1 vs `8/8` at `+2.0°`).
- **Control authority, crosswind landing & EP-4 dive arrest (`0.85` Roskam viscous factor):**
  - **Ailerons (`eta 0.65–0.95`, `c_a/c = 0.25`, `±20°`):** `4/4` Level 1 PASS (`t_30 = 1.19 s` approach vs `1.80 s`, `0.88 s` loiter vs `2.00 s`, `0.58–0.64 s` cruise/`V_C`).
  - **Elevator (`eta 0.10–0.95`, `c_e/c_h = 0.35`, `-28°/+20°`):** trims all 4 conditions within `5.0°`; takeoff rotation at `41.3 kt` drops from `-24.1°` (`+0.9°` margin) to **`-22.3°` (`+5.7°` margin to `-28°`)**; clears EP-5 `+3.7g / -1.7g` above the negative stall corner; arrests EP-4 `-45°` dive from `V_C = 110 kt` in **`2.23 s`** (peaking at `120.3 kt`, `44.7 kt` below `V_D = 165 kt`, `183 ft` lost, `-2.2°` elevator).
  - **Rudder (`eta 0.10–0.95`, `c_r/c_v = 0.40`, `±30°`):** steady `90°` wing-low approach crosswind capability jumps from `19.5 kt` to **`28.9 kt`** (`rudder_30deg`), cleanly passing `15 kt`, `20 kt`, and `25 kt` (`+25.7°` rudder, `-4.3°` aileron, `+5.9°` bank at `25 kt`).
