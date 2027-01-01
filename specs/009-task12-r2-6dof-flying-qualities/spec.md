# Spec 009 — Task 12 r2 (PD-41 + PD-42) 6-DOF Stability, Control-Surface Sizing & Flying Qualities

- **Date:** 2027-01-01
- **Baseline:** Task 12 `r2` (`W/S = 13`, `A = 7`, `W0 = 3,382.5 lb`, `RR_M250_B17F` `450 shp`, Gate C `PD-40`), updated with post-Gate-C detailed-design baselines **PD-41** (`vt_span_p10`, `+10%` dorsal vertical-tail span) and **PD-42** (STANAG 4671 `30/15 fps` gusts, `7075-T6` `15.53 lb` drive shaft, `2.5°` linear outboard wing washout).
- **Protected paths (read-only):** `data/task12/ledger_r2.yaml`, `data/task12/o1_su2_polar_validation.yaml`, `data/task12/pd_r2_closure_rulings.yaml`, `runs/t12_o1_val/`, `runs/task12/pd/`.

## Goals
1. **3D Mass & Inertia Tensor (`I_xx, I_yy, I_zz, I_xz`):** Compute directly from `r2` component weights and 3D loft coordinates across `takeoff_payload_on`, `loiter_mid_payload_on`, `zero_fuel_payload_on`, and `payload_off_with_ballast` (including PD-41 `+3.41 lb` vertical tail and PD-42 `+5.01 lb` drive-shaft delta), cross-checked against Raymer Table 16.1 dimensionless radii of gyration.
2. **3D OpenVSP 3.57.1 / VSPAERO v7.2.2 Stability & Control Derivatives:**
   - Pure thin-VLM (`wing` with `2.5°` washout + `horizontal_tail` + `vt_span_p10` vertical tail + native `SS_CONTROL` aileron, elevator, and rudder groups) using `VSPAERO -stab` (`STABILITY_DEFAULT`) across 4 flight conditions (`approach_sl`, `loiter_20kft`, `cruise_20kft`, `vc_sl`) plus `L1` vs `L2` mesh-convergence check at `loiter_20kft` — yielding noise-free rate (`p, q, r`) and control (`da, de, dr`) derivatives.
   - Full thick+thin 3D VSPAERO (`fuselage` closed + `sponsons dz=-0.25` + `turret` thick + `wing + HT + VT` thin) finite-difference sweeps (`alpha`, `beta`) — yielding exact fuselage/sponson/turret static increments (`ΔCL_a, ΔCm_a, ΔCY_b, ΔCl_b, ΔCn_b`) with zero `0.01°` GMRES jitter, cross-checked against Spec 007 (`Cn_beta = +0.0791 /rad`) and P4 static margin.
   - Analytical completions (explicitly tagged): Roskam/Etkin downwash-lag (`CL_adot`, `Cm_adot`), viscous drag polar (`CD0 + K CL^2`), constant-power turboprop `C_T_u = -3 C_D_trim`, and Roskam `0.85` viscous control-effectiveness knock-down alongside raw inviscid VLM.
3. **6-DOF Linearized State-Space Modal Analysis & Flying Qualities (MIL-STD-1797A / STANAG 4671):**
   - Full 4-state longitudinal (`[u, w, q, theta]` with `Z_wdot`, `M_wdot`) and 4-state lateral-directional (`[v, p, r, phi]` with `I_xz` coupling) eigenvalues across all 4 flight conditions × CG extremes (`takeoff` & `zero_fuel` aft CG).
   - Judge short period (`ω_n,sp`, `ζ_sp`, `CAP`), phugoid (`ζ_ph`, `T_ph`), Dutch roll (`ω_n,dr`, `ζ_dr`, `ζ_dr ω_n,dr`), roll subsidence (`τ_r`), and spiral (`T_2s` / `T_1/2`) against MIL-STD-1797A Class II/III Category B & C Level 1/2/3 criteria.
4. **Control-Surface Sizing, Crosswind Landing & Envelope-Protection Tie-In (`EP-1..EP-9`):**
   - Elevator authority for level trim, `41.3 kt` takeoff rotation, `+3.7g / -1.7g` maneuver limits (EP-5), and EP-4 `45°` dive recovery (`V_C -> V_D` in `4.2 s`).
   - Aileron roll performance (`p_ss`, `pb/2V`, time to bank `30°` and `45°`).
   - Coupled steady crosswind landing (`15, 20, 25 kt` direct `90°` crosswind at approach speed) and max crosswind capability prior to rudder (`±25°` baseline / `±30°` adjusted) or aileron (`±20°`) saturation, plus R16 `30°`-bank loiter turn coordination.
   - Explicit autopilot / SAS bare-airframe requirements summary.
5. **Detailing Adjustments & 3D VSPAERO Trade (`0°` vs `+2.0°` vs `+2.5°` dihedral + resized elevator/rudder):**
   - Evaluate low-wing geometric dihedral (`+2.0°` selected vs `+2.5°` trade check vs `0°` baseline), resized elevator (`c_e/c_h = 0.35`, `-28°/+20°`), and resized rudder (`c_r/c_v = 0.40`, `±30°`) in 3D VSPAERO (both thin-VLM `-stab` and thick+thin body interference sweeps) with dihedral-consistent 3D inertia, archiving an explicit before-vs-after comparison table.
6. **Reproducible Outputs & CI Tests:** Zero hand-typed numbers in `docs/validation/2027-01-01_task12_r2_flight_dynamics.md`, figures + JSON sidecars, and full unit + recorded-artifact tests in `tests/task12_pd/test_r2_flight_dynamics.py`.
