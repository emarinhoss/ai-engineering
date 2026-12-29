# Task 12 r2 Open-Risk Retirement Report (Spec 006: PD-33, PD-34 & Wing-LE Reconciliation)

**Date:** 2026-12-29
**Spec:** `specs/006-task12-r2-risk-retirement-and-gatec-review/spec.md`
**Source design:** `runs/task12/pd/2026-12-27/r2_closure/pass3/r2/design_pusher.json` (`W0 = 3,382.5 lb`, `W/S = 13`, `A = 7`, `450 shp RR_M250_B17F`)
**Source loft STL:** `runs/task12/pd/2026-12-29/r2_p10/loft/loft.stl`
**Record:** `runs/task12/r2_risks/risk_checks.json`

## 1. Executive Summary

| Risk Item | Source Ruling | Result on `r2` | Engineering Verdict |
|---|---|---|---|
| **3a-1. Sponson turret optical masking** | PD-34 | Sponsons occlude **`1.92%`** of lower hemisphere (`1.92%` unique; `0.37%` from bottom lens); clear lower hemisphere **`98.08%`**; unobstructed forward sector `±108°` & nadir cone `±85°` | **Quantified (low impact)** |
| **3a-2. Lateral-directional stability ($C_{n_\beta}$)** | PD-34 | Worst aft CG: nominal DATCOM **`+0.0550 /rad`** (`+0.0642 /rad` without sponsons), conservative **`+0.0414 /rad`** vs `>= +0.0573 /rad` (`0.001 /deg`); both sponsons add `-0.0093 /rad` (`18.3%` of body instability) | **Positive but below 0.0573 /rad target (flag for detail design)** |
| **3b. Pusher drive-shaft sizing** | PD-33 / PD-21 | At `450 shp / 2,030 rpm` (`13,971 in·lb`), all 3 materials meet `SF_shear >= 1.0`, `SF_buckling >= 1.5`, `N_cr1 >= 2.0x`: bare tube `0.99–4.28 lb` (`2.10 ft`) and `1.93–7.70 lb` (`3.78 ft`); installed (`+9 lb` couplings/bearings) `9.99–16.70 lb` vs PD-21 band `4.21–21.04 lb` | **Feasible (inside PD-21 band)** |
| **3c. Wing-LE `0.112 ft` offset** | `closure_state.json` | Neutral points agree to **`+0.0014 ft`** (`+0.0002 MAC`) at recorded wing `10.0675 ft`; `0.112 ft` stems solely from P4's boxed CG sitting `0.0641 ft` forward of Stage 1's fractional CG (`×1.79`). Both stations pass R13, envelope (`0/132`), and overturn (`< 63°`) | **Reconciled (no aero conflict)** |

## 2. Sponson Optical Masking of the Sensor Turret (Item 3a-1, PD-34)

Method: Vectorized Moller-Trumbore ray-triangle intersection against r2 loft.stl (sponson_left + sponson_right isolated from fuselage/wing/tails/spinner, turret excluded), cross-checked against closed-form analytical ray-ellipsoid intersection. Grid: `2°` azimuth × `1°` depression (`16,380` rays over the `2π` sr lower hemisphere).

| Optical Origin | Sponsons Occluded (%) | Sponsons Unique (%) | Other Airframe (%) | Total Occluded (%) | Clear Lower Hemisphere (%) | STL vs Analytic Ellipsoid Agreement |
|---|---:|---:|---:|---:|---:|---:|
| Turret centre `(2.83, 0.00, -1.77) ft` | 1.92% | 1.92% | 0.00% | 1.92% | **98.08%** | 99.99% (`-0.019` pp) |
| Bottom lens `(2.83, 0.00, -2.22) ft` | 0.37% | 0.37% | 0.00% | 0.37% | **99.63%** | 100.00% (`+0.000` pp) |

- **Starboard sponson blind zone (turret centre; port is symmetric):** azimuth `108°` to `158°` (side-aft), depression `0°` to `5°` (near-horizontal only).
- **Unobstructed operational sectors:** Full forward sector within **`±108°`** of nose is 100% clear of sponsons at all depressions; full `360°` nadir surveillance cone of **`±85°`** half-angle (`depression >= 5°`) is 100% clear of sponsons (and `±85°` clear of the entire airframe).

![Task 12 r2 sensor turret lower-hemisphere occlusion map](figures/2026-12-29_task12_r2_risks/turret_masking.png)

## 3. Lateral-Directional Static Stability with Forward Sponsons (Item 3a-2, PD-34)

Method: Two independent open-source routes: (1) USAF DATCOM (1978, Sec. 5.2.1.1 & 5.3.1.1, Figs. 5.3.1.1-22a/b/c for fuselage reflection and root-HT endplate A_v,eff) / Raymer Ch. 16 empirical build-up; (2) Munk slender-body / Lamb elliptic-section lateral apparent-mass integration on the lofted fuselage and both forward ellipsoid sponsons.

Geometry: `S_v = 33.01 ft²`, `h_v = 7.04 ft` (`A_v = 1.500`, `h_v/(2 r_1) = 2.98` at `x_vt = 25.85 ft`), DATCOM effective aspect ratio `A_v,eff = 2.17` (fuselage reflection only, `CLa_v = 2.668 /rad`) / `2.53` (fuselage + root-HT endplate, `CLa_v = 2.929 /rad`); fuselage side area `91.43 ft²`, volume `236.18 ft³` (`h_0.25/h_0.75 = 1.394`); each sponson side area `20.41 ft²`, volume `20.28 ft³` (ellipticity `c/b = 1.503`).

| Case | $x_{cg}$ (ft) | $V_v$ | $C_{n_\beta,v}$ (nom / cons) | $C_{n_\beta,\text{fus}}$ (DATCOM / Munk) | $C_{n_\beta,\text{sponsons}}$ (Munk ellip / DATCOM) | Total $C_{n_\beta}$ (nom / cons) | Without Sponsons (nom) | Target (`>=`) | Verdict (nom / cons) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| nominal_empty_cg | 12.882 | 0.0386 | +0.1063 / +0.0926 | -0.0412 / -0.0393 | -0.0093 / -0.0056 | **+0.0559 / +0.0422** | +0.0651 | +0.0573 | **FAIL / FAIL** |
| worst_payload_on_aft_cg | 12.966 | 0.0383 | +0.1056 / +0.0920 | -0.0413 / -0.0393 | -0.0093 / -0.0057 | **+0.0550 / +0.0414** | +0.0642 | +0.0573 | **FAIL / FAIL** |

- **Finding (genuine PD-34 action for detailed design):** Both independent fuselage methods agree closely (`-0.0413` DATCOM vs `-0.0393 /rad` Munk slender-body). Without the forward sponsons, `r2` clears the `0.0573 /rad` (`0.001 /deg`) Raymer / MIL-F-8785C minimum at worst aft CG (**`+0.0642 /rad`**). Adding the two forward-extended sponsons (`-0.0093 /rad`, `18.3%` of total body yaw instability) keeps `r2` statically weathercock-stable (`C_n_beta > 0`), **but pulls the aircraft below the `0.0573 /rad` target** (**`+0.0550 /rad`** nominal DATCOM, margin `-0.0023 /rad`; **`+0.0414 /rad`** conservative without HT endplate, margin `-0.0159 /rad`). Closing the shortfall at worst aft CG requires a modest vertical-tail growth of **`+2.2%` (`+0.7 ft²`)** for the nominal DATCOM route or **`+17.3%` (`+5.7 ft²`)** for the conservative bound (or an equivalent ventral fin), to be confirmed by 3D VLM/CFD in detailed design.

## 4. Pusher Drive-Shaft Preliminary Sizing (Item 3b, PD-33 / PD-21)

Operating point: **`450 shp`** at **`2030 rpm`** (`T_rated = 13,971.1 in·lb`; design torque `2.25×` = `31,435.1 in·lb`). Hardware allowance: **`+9.0 lb`** (2 flexible disc couplings (~2.5 lb each) + 2 bearing/housing blocks (~2.0 lb each)).

> **Length audit note:** PD-21 weighed only the fuselage extension length (2.104 ft x 5 lb/ft = 10.52 lb), whereas the physical span from the engine box aft face (26.80 ft) to the propeller plane (30.58 ft) is 3.781 ft. Both spans are sized here. PD-21 nominal mass: **`10.52 lb`** (`5 lb/ft`); PD-21 info-gap band: **`4.21–21.04 lb`** (`2–10 lb/ft`).

| Span Case | Material | $D_o \times t$ (in) | `SF_shear` | `SF_buckling` | $N_{cr,1}$ (rpm) | $N_{cr,1}/N_{op}$ | Bare Tube (lb) | Installed (`+9 lb`) | Within PD-21 Band (`<= 21.04 lb`)? |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| aft_extension_only (2.10 ft) | 4130 Normalized Steel (MMPDS / Shigley) | 3.00 × 0.065 | 1.19 | 3.14 | 30,894 | 15.22× | 4.28 | **13.28** | **yes** |
| aft_extension_only (2.10 ft) | 7075-T6 Aluminum (MMPDS / Shigley) | 2.75 × 0.083 | 1.21 | 1.71 | 27,814 | 13.70× | 1.77 | **10.77** | **yes** |
| aft_extension_only (2.10 ft) | CFRP 50/50 0/+-45 Hybrid (Raymer Table 14.4, verified PD-35) | 3.50 × 0.065 | 1.23 | 1.51 | 50,947 | 25.10× | 0.99 | **9.99** | **yes** |
| full_engine_to_prop_span (3.78 ft) | 4130 Normalized Steel (MMPDS / Shigley) | 3.00 × 0.065 | 1.19 | 2.35 | 9,564 | 4.71× | 7.70 | **16.70** | **yes** |
| full_engine_to_prop_span (3.78 ft) | 7075-T6 Aluminum (MMPDS / Shigley) | 2.50 × 0.095 | 1.11 | 1.81 | 7,767 | 3.83× | 3.29 | **12.29** | **yes** |
| full_engine_to_prop_span (3.78 ft) | CFRP 50/50 0/+-45 Hybrid (Raymer Table 14.4, verified PD-35) | 3.00 × 0.083 | 1.12 | 1.59 | 13,396 | 6.60× | 1.93 | **10.93** | **yes** |

- **Finding:** Every candidate shaft operates well below its first pinned-pinned critical whirling speed (`N_cr1 >= 7,767 rpm`, `>= 3.83×` operating `2,030 rpm` even across the full unsupported `3.78 ft` span without an intermediate pillow block). Bare tube mass is `0.99–4.28 lb` (`2.10 ft`) or `1.93–7.70 lb` (`3.78 ft`), and even with a conservative `+9.0 lb` coupling/bearing allowance, **all three materials sit comfortably inside PD-21's `21.04 lb` upper band** (`9.99–16.70 lb` installed). For detailed design, **7075-T6 aluminum (`2.50 × 0.095 in`, `12.29 lb` installed) or Table 14.4 CFRP (`3.00 × 0.083 in`, `10.93 lb` installed)** keeps the full `3.78 ft` driveline close to PD-21's `10.52 lb` nominal.

![Task 12 r2 pusher drive-shaft mass vs PD-21 band](figures/2026-12-29_task12_r2_risks/shaft_design.png)

## 5. Stage 1 vs P4 Wing-Root Leading-Edge `0.112 ft` Reconciliation (Item 3c)

In `runs/task12/pd/2026-12-27/r2_closure/closure_state.json`, Stage 1's recorded loft wing root leading edge is **`10.0675 ft`** whereas P4's re-placement route returns **`9.9555 ft`** (`Δ = 0.1120 ft` = `1.75%` MAC).

- **Exact mathematical decomposition at the recorded loft station (`10.0675 ft`):**
  - Neutral point: Stage 1 `x_np = 13.4849 ft` vs P4 Multhopp+(3.7) `x_np = 13.4835 ft` → difference **`+0.0014 ft` (`+0.0002 MAC`)** — aerodynamic agreement is exact.
  - Mean CG station: Stage 1 fractional build-up `12.8460 ft` vs P4 boxed-component build-up `12.7819 ft` → P4 CG sits **`0.0641 ft`** further forward.
  - Re-placement sensitivity: moving the wing shifts `x_np` at `d(x_np)/d(x_le) = 0.985` and shifts aircraft CG at `d(x_cg)/d(x_le) = 0.425`, giving amplification **`1.79×`** (`0.0641 × 1.79 ≈ 0.1120 ft`).

| Metric | Recorded Loft Station (`10.0675 ft`) | P4 Route Station (`9.9555 ft`) | Verdict |
|---|---:|---:|---|
| Static margin full / empty, Multhopp `(3.7)` | `0.1067` / `0.1130` | `0.0985` / `0.1015` | **BOTH PASS (R13)** |
| Static margin full / empty, `(3.7) + (3.10)` sensitivity | `0.0990` / `0.1053` | `0.0908` / `0.0938` | **BOTH PASS (R13)** |
| Payload-on CG loadings outside envelope | `0 / 132` | `0 / 132` | **BOTH PASS** |
| Worst payload-on overturn angle (limit `63°`) | `62.873°` | `62.899°` | **BOTH PASS** |
| Payload-off operating ballast | **`444 lb`** | `464 lb` | Loft is `20 lb` lighter |

- **Recommendation:** No aerodynamic contradiction: at the recorded loft station (10.0675 ft), Stage 1 and P4 Multhopp+(3.7) neutral points agree to 0.0014 ft (0.0002 MAC). The 0.112 ft delta arises solely because P4's boxed-component CG build-up sits 0.064 ft forward of Stage 1's fractional CG stations, amplified by ~1.7x when P4 shifts the wing to enforce mean SM = 0.100. Both stations pass R13 (even with (3.10)), CG envelope (0/132), and overturn (< 63 deg); keeping the recorded loft station (10.0675 ft) as CAD baseline provides +0.010 MAC higher stability margin and 20 lb less payload-off ballast (444 lb vs 464 lb).
