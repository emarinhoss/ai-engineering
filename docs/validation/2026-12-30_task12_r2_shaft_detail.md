# Task 12 r2 Detailed Pusher Drive-Shaft Mechanical Design (PD-33)

- **Generated:** `2026-12-30T21:24:40Z`
- **Design record:** `runs/task12/pd/2026-12-27/r2_closure/pass3/r2/design_pusher.json` (`RR_M250_B17F`, `450 shp` at `2030 rpm`, rated torque `13,971.1 in·lb`, ultimate design torque `31,435.1 in·lb` at `1.5 × 1.5`)
- **Physical driveline span:** `3.781 ft` (`45.38 in`, engine box aft face `26.80 ft` to propeller plane `30.58 ft`; bearing-to-bearing span `35.4 in`, prop overhang `4.0 in`)
- **Record:** `runs/task12/r2_risks/shaft_detail/shaft_detail.json` (zero hand-typed numbers)

---

## 1. Executive Summary

1. **Recommended baseline assembly (`7075_t6_aluminum`):** `2.50 in OD × 0.095 in wall` 7075-T6 torque tube (`3.29 lb`) paired with a zero-backlash stainless disc-pack coupling (`k_c = 4.0e+05 in·lb/rad`, peak rating `35,000 in·lb`), a forward floating `6011` radial bearing, and an aft back-to-back `7211-B` DB angular-contact thrust bearing pair in a 7075-T6 bulkhead housing.
2. **Mass within PD-21 band:** Complete detailed BOM installed mass is **`15.53 lb`** (CFRP `14.77 lb`, 4130 steel `20.24 lb`), all comfortably inside PD-21's **`[4.21, 21.04] lb`** uncertainty band (and within `+5.01 lb` of PD-21's `10.52 lb` nominal).
3. **Torsional & lateral dynamics clear all excitations:** For 7075-T6, the first elastic torsional mode sits at **`24.79 Hz`** — **`26.7%` below 1P** (`33.83 Hz`, crossed cleanly during ground start-up at `1487 rpm`) and **`75.6%` below 3P blade-pass** (`101.50 Hz`). Coupled FEM lateral forward whirl with finite bearing stiffness and propeller gyroscopic stiffening sits at **`10,204 rpm`** (**`5.03×`** operating speed).
4. **Bearings & tail-cone structure:** The aft `7211-B` DB angular-contact pair achieves **`287,874 h`** ISO 281 `L10h` fatigue life under the r2 mission profile (**`27,036 h`** even at 100% continuous sea-level climb thrust!) and ISO 76 static safety factor **`s_0 = 8.85`** under simultaneous `5.7g` inertia, `2,218 lb` momentum thrust, and `4,335 in·lb` gyroscopic precession. Composite tail-cone skin (`0.060 in` nominal) retains shear SF **`56.8`** and axial/bending SF **`31.1`**.

---

## 2. Driveline Architecture, Couplings & Bearings (ISO 281 / ISO 76)

- **Forward coupling (at M250 gearbox flange, `x = 26.80 ft`):** Flexible stainless disc-pack coupling (Series 52 / Size 225 class, zero-backlash) — continuous rating `17,500 in·lb` (SF `1.25`), peak overload `35,000 in·lb` (SF `1.11` against `2.25×` ultimate torque), angular misalignment `0.75°` per pack (isolates tail-cone flight bending from the engine gearbox).
- **Propeller inertia & maneuver loads:** `D = 6.909 ft` (`3` blades), assembly mass `60 lb`, polar inertia `J_prop = 20.39 lb·in·s²`, M250-B17F reflected inertia `J_eng = 4.03 lb·in·s²` (`16.399:1`). Mission thrusts: climb `1082 lb`, cruise `221 lb`, loiter `219 lb`, cubic-mean `419 lb`, static momentum limit `2218 lb`. Peak gyroscopic precession at `1.0 rad/s` pitch/yaw rate: **`4,335 in·lb`**; ISO 1940 G2.5 imbalance: `3.25 lb`.

| Bearing Location | Designation | Mission $F_a$ / $F_r$ (lbf) | Mission $L_{10h}$ (h) | 100% Climb $L_{10h}$ (h) | Ultimate Static $s_0$ | Verdict |
|---|---|---|---|---|---|---|
| Aft thrust bulkhead (`x = 30.25 ft`) | 7211-B-TVP (DB matched pair, 40 deg contact angle) | `419` / `276` | **`287,874`** | `27,036` | `8.85` | `PASS` |
| Forward support (`x = 27.30 ft`) | 6011-2RS (floating radial support, deep-groove) | `0` / `22` | **`234,010,024`** | — (radial only) | `56.56` | `PASS` |

---

## 3. Coupled Torsional Vibration & Lateral Whirling Dynamics

| Material Candidate | Tube $D_o \times t$ (in) | $f_{t,1}$ (Hz) | Sep. vs 1P (`33.83 Hz`) | Sep. vs 3P (`101.50 Hz`) | 1P Crossing (rpm) | FEM 1st Fwd Whirl (rpm) | Fwd Whirl Ratio | Dynamic Gate |
|---|---|---|---|---|---|---|---|---|
| `7075_t6_aluminum` | `2.50 × 0.095` | **`24.79`** | `26.7%` | `75.6%` | `1487` | `10,204` | `5.03×` | `PASS` |
| `cfrp_hybrid_table14_4` | `3.00 × 0.083` | **`28.19`** | `16.7%` | `72.2%` | `1691` | `11,478` | `5.65×` | `TUNE` |
| `4130_chromoly_steel` | `3.00 × 0.065` | **`38.18`** | `12.9%` | `62.4%` | `2291` | `12,850` | `6.33×` | `TUNE` |

**Key dynamic differentiator:** While CFRP saves `0.76 lb` in the complete BOM, its stiffer polar section (`3.00 × 0.083 in`, `k_shaft = 1.44e+05 in·lb/rad`) pushes $f_{t,1}$ to `28.19 Hz` (`16.7%` from 1P — requiring a slightly softer elastomeric/disc coupling to maintain ≥20% margin). By contrast, **`7075-T6` (`2.50 × 0.095 in`)** naturally places $f_{t,1}$ at **`24.79 Hz`** (`26.7%` below 1P, `75.6%` below 3P), avoids adhesive composite-to-metal torque-joint qualification, and remains 100% field-inspectable.

![Campbell diagram and coupling sensitivity](figures/2026-12-30_task12_r2_shaft_detail/campbell_and_whirl.png)

---

## 4. Tail-Cone Bulkhead Loads & Detailed Mass Rollup (vs PD-21)

At the mid-extension tail-cone check station `x = 29.0 ft` (`24.5 × 22.1 in` elliptical cross-section, enclosed area `425 in²`, nominal `0.060 in` CFRP skin):
- **Ultimate bulkhead reactions:** axial thrust `3,327 lb`, torque `31,435 in·lb`, `5.7g` vertical shear `342 lb`, gyroscopic moment `4,335 in·lb`, total bending moment at `x = 29.0 ft`: `10,824 in·lb`.
- **Tail-cone skin stresses:** torsional shear `616 psi` (SF `56.8`), combined bending + axial `1,607 psi` (SF `31.1`). Local ring-frame reinforcement is required only at the aft thrust-bearing bulkhead (`x = 30.25 ft`) and forward floating-bearing bulkhead (`x = 27.30 ft`) to diffuse concentrated bearing loads into the shell.

### Detailed Assembly BOM (Full 3.78 ft Span)

| BOM Item | 7075-T6 Al (lb) | CFRP Hybrid (lb) | 4130 Steel (lb) |
|---|---:|---:|---:|
| `bare_torque_tube` | `3.29` | `1.93` | `7.70` |
| `end_yokes_and_flanges` | `1.60` | `2.20` | `1.90` |
| `forward_disc_coupling` | `2.80` | `2.80` | `2.80` |
| `aft_7211B_DB_bearing_pair` | `2.70` | `2.70` | `2.70` |
| `forward_6011_support_bearing` | `0.84` | `0.84` | `0.84` |
| `bearing_housings_7075_machined` | `3.40` | `3.40` | `3.40` |
| `fasteners_locknuts_seals_shims` | `0.90` | `0.90` | `0.90` |
| **Total Installed Mass** | **`15.53`** | **`14.77`** | **`20.24`** |
| **Inside PD-21 band `[4.21, 21.04] lb`?** | `yes` | `yes` | `yes` |

![BOM rollup and margin summary](figures/2026-12-30_task12_r2_shaft_detail/assembly_and_loads.png)

---

## 5. Honest Scope & Hardware Verification Items

- **Closed analytically under PD-33:** Couplings, ISO 281/76 bearings, 3-DOF torsional vibration / Campbell separation, coupled FEM lateral whirling with propeller gyroscopic stiffening, tail-cone bulkhead reaction loads, and full BOM mass (`15.53 lb` for `7075_t6_aluminum` inside PD-21's `[4.21, 21.04] lb` band).
- **Supplier-dependent inputs carried to build/test:** Exact Rolls-Royce M250-B17F gearbox output spline/flange interface drawing, exact power-turbine reflected inertia `J_eng` (assumed `4.03 lb·in·s²` from typical M250 N2 rotor inertia), and supplier propeller polar inertia `J_prop` (estimated `20.39 lb·in·s²` for a `6.91 ft` 3-blade turboprop) — to be confirmed via a bench/ground torsional tap test prior to first flight.
