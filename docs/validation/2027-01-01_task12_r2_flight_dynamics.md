# Task 12 r2 (PD-41 + PD-42 + Spec 009 Detailing Adjustments) 6-DOF Stability, Control-Surface Sizing & Flying Qualities

- **Generated:** `2027-01-01T23:19:28Z`
- **Configuration:** Task 12 `r2` (`W0 = 3,390.9 lb` incl. PD-41 `vt_span_p10` `+3.41 lb` & PD-42 `7075-T6` shaft delta `+5.01 lb`, PD-42 `2.5°` linear outboard wing washout, **`+2.0°` wing dihedral**, elevator `c_e/c_h = 0.35` `-28°/+20°`, rudder `c_r/c_v = 0.40` `±30°`)
- **Solver:** `OpenVSP 3.57.1` / `VSPAERO v.7.2.2` (hybrid noise-free L2 thin-VLM `-stab` + matched-mesh `L1_full` thick+thin body/sponson/turret interference sweeps + analytical Etkin/Roskam `alpha_dot` & viscous drag/control completions)
- **Record:** `runs/task12/r2_risks/flight_dynamics/flight_dynamics.json` (zero hand-typed numbers)

---

## 1. Executive Summary

1. **Bare-airframe flying qualities (MIL-STD-1797A Class II/III across `8` condition × CG points):** Overall **`8/8` Level 1** — short period **`8/8` Level 1**, phugoid **`8/8` Level 1**, Dutch roll **`8/8` Level 1** (min `ζ_dr = 0.112`, min `ζ_dr·ω_n = 0.153 rad/s`), roll subsidence **`8/8` Level 1**, and spiral **`8/8` Level 1** (`T_2 = 16.7 s` approach Cat C, `T_2 = 46.0 s` loiter Cat B). At primary 20,000 ft loiter, bare-airframe overall rating is **`Level 1`** (takeoff CG) / **`Level 1`** (zero-fuel aft CG).
2. **3D body/sponson/turret interference confirmed:** At `L1_full` loiter (`x_cg_ref = 12.9663 ft`), adding the closed fuselage, thick sponsons, and nose turret shifts `Cn_beta` by `-0.0554 /rad` (full-aircraft `Cn_beta = +0.0737 /rad`, `L2_full` cross-check `+0.0841 /rad` vs Spec 007 PD-41 `+0.0791 /rad`), shifts `Cl_beta` by `+0.0032 /rad` (`L2_full` full-aircraft `Cl_beta = -0.0586 /rad`), and shifts `Cm_alpha` by `+0.1739 /rad`.
3. **Control-surface sizing (`0.85` Roskam viscous factor):** Ailerons (`eta 0.65–0.95`, `c_a/c = 0.25`, `±20°`) achieve `t_30 = 1.19 s` at approach (`<= 1.80 s` Cat C Level 1) and `0.88 s` at 20 kft loiter (`<= 2.00 s` Cat B Level 1). Elevator (`eta 0.10–0.95`, `c_e/c_h = 0.35`, `-28°/+20°`) trims every condition within `5.0°`, rotates at `41.3 kt` with **`-22.3°`** (`5.7°` margin to `-28°`), and clears EP-5 (`+3.7g / -1.7g`) at `cruise_20kft` & `vc_sl`. Rudder (`eta 0.10–0.95`, `c_r/c_v = 0.40`, `±30°`) on `vt_span_p10` trims steady `90°` approach crosswinds up to **`28.9 kt`** (limited by `rudder_30deg`).
4. **EP-4 dive pull-out verified dynamically:** Entering a `-45°` dive at `V_C = 110 kt EAS` (where EP-4 reaches `V_D = 165 kt` in `4.1 s`), a `+3.7g` EP-5 recovery with bare-airframe short-period lag (`0.24 s`) arrests the dive to level flight in **`2.23 s`**, peaking at **`120.3 kt EAS`** (`44.7 kt` below `V_D`) with `183 ft` lost and `-2.2°` elevator.

### 1.1 Before vs. After Detailing Adjustments (3D VSPAERO Trade)

| Configuration | Wing Dihedral | Elevator / Rudder | Bare-Airframe Overall L1 | Dutch Roll L1 (min $\zeta_{dr}\omega_n$) | Spiral L1 (App / Loiter $T_2$) | Takeoff Rotation $\delta_e$ (Margin) | Max 90° Approach CW |
|---|---:|---|---|---|---:|---|---:|
| Pre-adj Spec 009 baseline | `+0.0°` | `c_e=0.30` (`-25°`) / `c_r=0.35` (`±25°`) | **`4/8`** | `8/8` (`0.207`) | `4/8` (`9.0 s` / `18.9 s`) | `-24.1°` (`+0.9°`) | **`19.5 kt`** |
| **Selected adjusted baseline** | `+2.0°` | `c_e=0.35` (`-28°`) / `c_r=0.40` (`±30°`) | **`8/8`** | `8/8` (`0.153`) | `8/8` (`16.7 s` / `46.0 s`) | `-22.3°` (`+5.7°`) | **`28.9 kt`** |
| Dihedral trade check (`+2.5°`) | `+2.5°` | `c_e=0.35` (`-28°`) / `c_r=0.40` (`±30°`) | **`5/8`** | `7/8` (`0.146`) | `6/8` (`11.5 s` / `57.1 s`) | `-22.6°` (`+5.4°`) | **`25.7 kt`** |

*Why `+2.0°` dihedral beats `+2.5°`:* At `+2.5°`, the classic spiral-vs-Dutch-roll coupling pushes `loiter_20kft` takeoff Dutch-roll `ζ_dr·ω_n` to `0.146 rad/s` (just below the `0.150 rad/s` MIL-STD-1797A Cat B Level 1 bound) while high-alpha wake interaction trims approach `T_2` to `11.5 s`. At **`+2.0°`**, all `8/8` flight-condition × CG points achieve **Level 1 across all five bare-airframe modes** (`40/40` mode checks).

---

## 2. 3D Mass & Inertia Tensor Across Loading Envelope (vs Raymer Table 16.1)

| Loading State | Weight (lb) | $x_{cg}$ (ft) | $z_{cg}$ (ft) | $I_{xx}$ (slug·ft²) | $I_{yy}$ (slug·ft²) | $I_{zz}$ (slug·ft²) | $I_{xz}$ (slug·ft²) | $(R_x, R_y, R_z)$ | Ratio vs Raymer T16.1 |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| `takeoff_payload_on` | `3,390.9` | `12.8467` | `-0.2886` | `3,259` | `4,693` | `7,746` | `+220.6` | `(0.261, 0.439, 0.469)` | `(1.09×, 1.33×, 1.45×)` |
| `loiter_mid_payload_on` | `2,921.0` | `12.8826` | `-0.3140` | `2,564` | `4,663` | `7,017` | `+221.2` | `(0.249, 0.471, 0.481)` | `(0.99×, 1.54×, 1.52×)` |
| `zero_fuel_payload_on` | `2,451.0` | `12.9324` | `-0.3492` | `1,869` | `4,633` | `6,287` | `+222.1` | `(0.232, 0.513, 0.497)` | `(0.86×, 1.82×, 1.62×)` |
| `payload_off_with_ballast` | `2,415.0` | `13.0609` | `-0.3412` | `1,868` | `4,546` | `6,200` | `+216.8` | `(0.234, 0.511, 0.497)` | `(0.87×, 1.81×, 1.63×)` |

---

## 3. 3D VSPAERO Stability & Control Derivatives (L2 Hybrid + Mesh Check)

**VLM `-stab` mesh convergence (`L1` `531` panels vs `L2` `1328` panels at `loiter_20kft`):** `CL_alpha` `+1.26%`, `Cm_q` `-0.27%`, `Cl_p` `+1.59%`, `Cn_r` `+0.77%`, `Cm_de` `-3.09%`, `Cl_da` `-2.82%`, `Cn_dr` `+4.55%`.

| Condition (Aft ZF CG) | $V_{TAS}$ (kt) | $C_{L,\text{trim}}$ | $C_{L_\alpha}$ | $C_{m_\alpha}$ (SM) | $C_{m_q}$ / $C_{m_{\dot{\alpha}}}$ | $C_{Y_\beta}$ | $C_{l_\beta}$ | $C_{n_\beta}$ | $C_{l_p}$ | $C_{n_r}$ | $C_{m_{\delta_e}}^*$ | $C_{l_{\delta_a}}^*$ | $C_{n_{\delta_r}}^*$ |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `approach_sl` | `61.0` | `0.748` | `5.389` | `-0.849` (`0.157`) | `-17.02` / `-7.13` | `-0.455` | `-0.0513` | `+0.0804` | `-0.518` | `-0.0904` | `-2.068` | `-0.1654` | `-0.0768` |
| `loiter_20kft` | `90.7` | `0.635` | `5.312` | `-0.623` (`0.117`) | `-15.82` / `-7.13` | `-0.411` | `-0.0624` | `+0.0692` | `-0.513` | `-0.0891` | `-2.052` | `-0.1725` | `-0.0766` |
| `cruise_20kft` | `135.1` | `0.286` | `5.399` | `-0.614` (`0.114`) | `-15.95` / `-7.13` | `-0.395` | `-0.0436` | `+0.0652` | `-0.505` | `-0.0873` | `-2.060` | `-0.1784` | `-0.0755` |
| `vc_sl` | `110.0` | `0.230` | `5.371` | `-0.627` (`0.117`) | `-15.88` / `-7.13` | `-0.391` | `-0.0419` | `+0.0646` | `-0.503` | `-0.0867` | `-2.045` | `-0.1690` | `-0.0751` |

*Control derivatives marked with `*` include the Roskam/DATCOM `0.85` viscous effectiveness knock-down; raw inviscid L2 VLM values are archived in `flight_dynamics.json`.

---

## 4. 6-DOF Eigenvalues & MIL-STD-1797A Flying Qualities

| Condition / Loading | Cat | SP $\omega_n$ / $\zeta$ / CAP | Phugoid $\zeta$ / $T$ (s) | DR $\omega_n$ / $\zeta$ / $\zeta\omega_n$ | Roll $\tau_r$ (s) | Spiral $T_{1/2}$ or $T_2$ (s) | Bare-Airframe FQ |
|---|---|---|---|---|---:|---|---|
| `approach_sl` (TO) | C | `2.72` / `0.89` / `1.42` (Level 1) | `0.078` / `19.4` (Level 1) | `1.39` / `0.199` / `0.28` (Level 1) | `0.218` (Level 1) | `T2=16.8` (div) (Level 1) | **`Level 1`** |
| `approach_sl` (ZF aft) | C | `2.89` / `0.93` / `1.16` (Level 1) | `0.086` / `21.5` (Level 1) | `1.53` / `0.244` / `0.37` (Level 1) | `0.126` (Level 1) | `T2=16.7` (div) (Level 1) | **`Level 1`** |
| `loiter_20kft` (TO) | B | `2.37` / `0.79` / `0.93` (Level 1) | `0.064` / `26.5` (Level 1) | `1.37` / `0.112` / `0.15` (Level 1) | `0.271` (Level 1) | `T2=46.2` (div) (Level 1) | **`Level 1`** |
| `loiter_20kft` (ZF aft) | B | `2.46` / `0.86` / `0.72` (Level 1) | `0.070` / `28.9` (Level 1) | `1.52` / `0.148` / `0.22` (Level 1) | `0.158` (Level 1) | `T2=46.0` (div) (Level 1) | **`Level 1`** |
| `cruise_20kft` (TO) | B | `3.52` / `0.80` / `0.91` (Level 1) | `0.083` / `39.7` (Level 1) | `1.84` / `0.131` / `0.24` (Level 1) | `0.187` (Level 1) | `T2=116.0` (div) (Level 1) | **`Level 1`** |
| `cruise_20kft` (ZF aft) | B | `3.66` / `0.86` / `0.71` (Level 1) | `0.114` / `43.6` (Level 1) | `2.03` / `0.157` / `0.32` (Level 1) | `0.107` (Level 1) | `T2=117.0` (div) (Level 1) | **`Level 1`** |
| `vc_sl` (TO) | B | `4.49` / `0.94` / `1.19` (Level 1) | `0.110` / `36.9` (Level 1) | `2.04` / `0.192` / `0.39` (Level 1) | `0.124` (Level 1) | `T2=110.5` (div) (Level 1) | **`Level 1`** |
| `vc_sl` (ZF aft) | B | `4.80` / `0.97` / `0.99` (Level 1) | `0.160` / `42.0` (Level 1) | `2.25` / `0.224` / `0.50` (Level 1) | `0.071` (Level 1) | `T2=112.2` (div) (Level 1) | **`Level 1`** |

![6-DOF short-period and Dutch-roll flying qualities](figures/2027-01-01_task12_r2_flight_dynamics/eigenvalues_and_fq.png)

---

## 5. Control Authority, Crosswind Landing & EP-4 Dive Pull-Out (`0.85` Viscous Factor)

| Condition (TO Weight) | Trim $\delta_e$ | Stall-Lim Pull $\delta_e$ ($n$) | Push `-1.7g` $\delta_e$ | $p_{ss}$ (°/s) | $t_{30}$ / $t_{45}$ (s) | R16 `30°` Turn ($\delta_a$ / $\delta_r$) | Max 90° CW (kt) |
|---|---:|---|---:|---:|---|---|---:|
| `approach_sl` | `+1.5°` | `-0.9°` (`1.23g`) | `+29.6°` | `30.8` | `1.19` / `1.68` (PASS) | `+1.6°` / `-2.6°` | **`28.8`** (rudder_30deg) |
| `loiter_20kft` | `+2.5°` | `-0.0°` (`1.45g`) | `+17.4°` | `48.2` | `0.88` / `1.20` (PASS) | `+0.6°` / `-1.2°` | **`48.9`** (rudder_30deg) |
| `cruise_20kft` | `+4.7°` | `-0.8°` (`3.23g`) | `+11.2°` | `75.4` | `0.58` / `0.78` (PASS) | `+0.1°` / `-0.5°` | **`49.6`** (bank_10deg) |
| `vc_sl` | `+5.0°` | `-2.2°` (`3.70g`) | `+12.2°` | `58.5` | `0.64` / `0.89` (PASS) | `+0.2°` / `-0.8°` | **`33.0`** (bank_10deg) |

### Approach Crosswind Landing Breakdown (`approach_sl`, `61.0 kt`, Zero-Fuel Aft CG, `0.85` Viscous Factor)

| Direct 90° Crosswind | Sideslip $\beta$ | Required Rudder $\delta_r$ (lim `±30°`) | Required Aileron $\delta_a$ (lim `±20°`) | Wing-Low Bank $\phi$ (lim `±10°`) | Status |
|---|---:|---:|---:|---:|---|
| `15kt` | `14.2°` | `+15.1°` | `-2.5°` | `+3.4°` | `PASS` |
| `20kt` | `19.1°` | `+20.3°` | `-3.4°` | `+4.6°` | `PASS` |
| `25kt` | `24.2°` | `+25.7°` | `-4.3°` | `+5.9°` | `PASS` |

![Crosswind trim and roll performance](figures/2027-01-01_task12_r2_flight_dynamics/control_and_crosswind.png)

---

## 6. Autopilot / SAS & Envelope-Protection Implications (EP-1..EP-9)

- **EP-4 dive arrest:** Commanded `+3.7g` pull-out from `-45°` dive at `V_C = 110 kt` recovers to level flight in `2.23 s` (peak speed `120.3 kt` vs `V_D = 165 kt`, `183 ft` lost, elevator `-2.2°`), confirming ample pitch-control bandwidth to satisfy EP-4 without exceeding EP-5 load limits.
- **SAS / inner-loop & geometry detailing closure:** With `+2.0°` low-wing dihedral, `c_e/c_h = 0.35` (`-28°/+20°`) elevator, and `c_r/c_v = 0.40` (`±30°`) rudder on PD-41 `vt_span_p10`, **all five bare-airframe modes achieve `8/8` MIL-STD-1797A Level 1** across the flight and CG envelope (`min ζ_dr = 0.112`, `min ζ_dr·ω_n = 0.153 rad/s`, spiral `T_2 = 16.7 s` approach / `T_2 = 46.0 s` loiter). No yaw damper or roll-stability augmentation is required for Level 1 bare-airframe flying qualities; standard UAV outer-loop attitude/heading hold provides additional gust rejection. Takeoff rotation requires `-22.3°` (`+5.7°` margin to `-28°`) and steady `90°` wing-low approach crosswind capability reaches **`28.9 kt`** (clearing `25 kt` with `delta_r = +25.7°`, `delta_a = -4.3°`, `phi = +5.9°`).
- **Honest scope & limitations:** Aerodynamic derivatives are inviscid 3D VLM + thick-body panel methods plus analytical downwash lag (`CL_adot`, `Cm_adot`) and Roskam `0.85` viscous control knock-down; propeller slipstream/P-factor effects on the aft pusher tail (small because the pusher propeller sits aft of both tails) and nonlinear high-alpha separated-flow damping require wind-tunnel or flight-test system identification before CDR.
