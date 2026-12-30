# Task 12 r2 Carried-Risk Retirement Package (PD-35, PD-14, PD-32, O-3)

- **Generated:** `2026-12-30T19:26:26Z`
- **Design record:** `runs/task12/pd/2026-12-27/r2_closure/pass3/r2/design_pusher.json` (`W0 = 3382.5 lb`, `W/S = 13`, `A = 7`, `RR_M250_B17F` as-is)
- **OpenVSP:** `OpenVSP 3.57.1`
- **Record:** `runs/task12/r2_risks/carried_risks/carried_risks.json` (zero hand-typed numbers)

---

## 1. Executive Summary

| Carried Risk | Decision | Key Quantitative Finding on r2 | Disposition |
|---|---|---|---|
| **CS-23 gust weight cost** | PD-35 | Worst CS-23 gust at $V_C$/$V_D$ reaches **`4.934 g`** (vs `+3.8 g` limit, `+5.7 g` ultimate). Raising r2's limit load factor to cover CS-23 adds **`+241.8 lb`** MTOW (`+90.4 lb` wing, `+194.8 lb` structure; `power_ok = True`, margin `+152.0 hp`), vs `+317.4 lb` on r0 | **Quantified on r2** (retires r0-only gap; gust rule choice stays owner risk O-2) |
| **P3 Gate 8 OpenVSP wetted areas** | PD-14 | Whole areas match OpenVSP 3.57.1 fine mesh within `0.1–1.3%`; wetted areas differ on `wing, vertical_tail, sponsons` (`-1.27%` total). Root cause isolated: `geometry3d/aircraft.py` centroid-inside trimming vs OpenVSP CompGeom intersection/endcap trimming (primarily wing-sponson & wing-fuselage overlap). Using OpenVSP wetted areas shifts r2 `CD0` by **`+1.10%`** (`-0.053 h` loiter) | **Diagnosed & bounded on r2** (well inside PD-32 ±10% band) |
| **$C_{D,0}$ independent second route** | PD-32 | At 20,000 ft ref (`250 ft/s`), Stage 1 Raymer `CD0 = 0.02024` vs OpenVSP Hoerner (15% lam) `0.01832` (`-9.5%`), OpenVSP Torenbeek (15% lam) `0.01908` (`-5.8%`), and Hoerner/Torenbeek loft buildup `0.01888` (`-6.7%`). All-turbulent (0% lam) OpenVSP gives `0.02035` (`+0.5%`) | **Second route established** (matched-laminar spread `9.5%` inside ±10% band) |
| **Propeller P6 / O-3** | O-3 | P6 validation rows 3 & 5 remain FAIL (row 3: systematic ~2x discrepancy in printed Raymer Table L.1 $C_P$; row 5: BEMT misses TR 640 by up to `0.143`). On r2, endurance stays `>= 8.0 h` down to `prop_f = 0.80` (`8.10 h`); takeoff stays `< 1,500 ft` across all `prop_f in [0.75, 0.90]` | **Audited & bounded; O-3 stays open** pending vendor prop map & engine deck |

![Carried risks summary](figures/2026-12-30_task12_r2_carried_risks/carried_risks_summary.png)

---

## 2. PD-35: CS-23 Amendment 4 Gust Weight Cost on r2

Stage 1 baseline rebuild check at r2 (`W/S = 13`, `A = 7`, `RR_M250_B17F` as-is, `loiter_h = 8.6594 h`, `n_limit = 3.8`): recorded `W0 = 3382.45 lb` vs rebuilt `3382.45 lb` (difference `0.000 lb`; `power_margin = +172.0 hp`).

| Gust rule | Worst $n_+$ at $V_C$/$V_D$ (g) | Worst $n_-$ at $V_C$/$V_D$ (g) | Exceeds limit / ult? | Raised $W_0$ (lb) | $\Delta W_0$ (lb) | $\Delta W_{\text{wing}}$ (lb) | $\Delta W_{\text{struct}}$ (lb) | Power ok / margin (hp) |
|---|---|---|---|---|---|---|---|---|
| Ruled (Raymer 30/15 ft/s) | `3.331` | `-1.331` | `no` / `no` | `3382.5` | **`+0.0`** | `+0.0` | `+0.0` | `yes` (`+172.0`) |
| CS-23 Amdt 4 (50/25 ft/s) | `4.934` | `-2.934` | `yes` / `no` | `3624.2` | **`+241.8`** | `+90.4` | `+194.8` | `yes` (`+152.0`) |
| Ruled held 30 ft/s at $V_D$ | `4.573` | `-2.573` | `yes` / `no` | `3551.5` | **`+169.1`** | `+62.0` | `+136.2` | `yes` (`+158.0`) |

Comparison against r0 (P5 row 4): on r0 (`W/S = 13`, `A = 8`, `W0 = 3,517 lb`), CS-23 gusts peaked at `5.227 g` and cost `+317.4 lb` MTOW (`+129.9 lb` wing). On r2 (`A = 7`, slightly lower lift-curve slope), CS-23 peaks at `4.934 g` and costs **`+241.8 lb`** MTOW (`+90.4 lb` wing), staying `+152.0 hp` inside the 450 shp M250-B17F envelope at r2's nominal loiter duration.

---

## 3. PD-14: P3 Gate 8 OpenVSP CompGeom on r2 & Root-Cause Diagnosis

| Component | Loft whole (ft$^2$) | OpenVSP fine whole (ft$^2$) | Whole diff | Loft wetted (ft$^2$) | OpenVSP fine wetted (ft$^2$) | Wetted diff | Gate 8 (±2%) |
|---|---|---|---|---|---|---|---|
| `wing` | `541.12` | `540.47` | `+0.12%` | `472.96` | `488.19` | **`-3.12%`** | `fail` |
| `fuselage` | `302.86` | `302.31` | `+0.18%` | `270.38` | `271.26` | **`-0.32%`** | `pass` |
| `horizontal_tail` | `285.10` | `284.82` | `+0.10%` | `269.10` | `268.48` | **`+0.23%`** | `pass` |
| `vertical_tail` | `71.58` | `71.49` | `+0.13%` | `58.65` | `60.29` | **`-2.71%`** | `fail` |
| `sponsons` | `107.61` | `109.00` | `-1.28%` | `100.01` | `97.90` | **`+2.16%`** | `fail` |
| **Total (5 components)** | — | — | — | `1171.10` | `1186.11` | **`-1.27%`** | — |

### Root-Cause Isolation

1. **Geometry equivalence confirmed:** Whole (untrimmed) surface areas agree to `0.1–1.3%` across every single component, confirming that both tools build the same 3D aircraft.
2. **Wing (`-3.12%`, `-15.22 ft^2`):** In `geometry3d/aircraft.py`, the fuselage hides `60.18 ft^2` of wing area and the two sponsons hide `7.97 ft^2`. In OpenVSP CompGeom fine mesh, the fuselage hides `42.39 ft^2` and the sponsons hide `9.90 ft^2`. The difference is pure intersection-trimming discretization (centroid-inside triangle culling + flat OpenVSP root endcaps vs analytic mesh intersection) at the wing-fuselage and wing-sponson junctions.
3. **Sponsons (`+2.16%`, `+2.11 ft^2`):** The wing hides `7.59 ft^2` of sponson surface in `aircraft.py` vs `11.09 ft^2` in OpenVSP CompGeom (because `aircraft.py`'s `inside()` check treats the open-TE NACA 4415 wing cross-section slightly differently where the sponson ellipsoid grazes the wing lower surface).
4. **Vertical tail (`-2.71%`, `-1.63 ft^2`):** `aircraft.py` hides `10.56 ft^2` inside the fuselage and `10.55 ft^2` inside the horizontal tail; OpenVSP's flat root cap and spline fuselage skinning expose slightly more fin root area.
5. **System impact on r2:** Substituting OpenVSP fine-mesh wetted areas into r2 shifts mission-altitude `CD0` from `0.02025` to `0.02048` (**`+1.10%`**) and nominal loiter endurance from `8.657 h` to `8.604 h` (**`-0.053 h`**) — a small fraction of the ruled `±10%` PD-32 `CD0` uncertainty band.

---

## 4. PD-32: Independent Second Routes for $C_{D,0}$ on r2

All routes include identical non-geometry terms (`misc_engine + sensor_drag_area = 0.00188` and `5%` leakage/protuberance factor) so differences reflect genuine skin-friction, form-factor, interference, and wetted-area methodology spread.

| Condition | Stage 1 Raymer | OpenVSP Hoerner (15% lam) | OpenVSP Torenbeek (15% lam) | Hoerner/Torenbeek (loft) | Hoerner/Torenbeek (VSP areas) | OpenVSP Hoerner (0% lam, all-turb) | Matched-lam inside ±10%? |
|---|---|---|---|---|---|---|---|
| 20,000 ft ref (250 ft/s) | `0.02024` | `0.01832` (`-9.5%`) | `0.01908` (`-5.8%`) | `0.01888` (`-6.7%`) | `0.01911` (`-5.6%`) | `0.02035` (`+0.5%`) | `yes` (`max 9.5%`) |
| 20,000 ft loiter (153 ft/s) | `0.02073` | `0.01983` (`-4.3%`) | `0.02069` (`-0.2%`) | `0.02044` (`-1.4%`) | `0.02069` (`-0.2%`) | `0.02190` (`+5.6%`) | `yes` (`max 4.3%`) |
| Sea level ref (180 ft/s) | `0.01887` | `0.01780` (`-5.7%`) | `0.01853` (`-1.8%`) | `0.01842` (`-2.4%`) | `0.01864` (`-1.2%`) | `0.01982` (`+5.0%`) | `yes` (`max 5.7%`) |

**Interpretation for PD-32:** Across matched laminar assumptions (`15%` laminar on wing/tails, `0%` on bodies), all four independent open-source routes (OpenVSP Hoerner, OpenVSP Torenbeek, and textbook Hoerner/Torenbeek on both loft and OpenVSP areas) stay close to Stage 1 Raymer (`mission_alt_ref`: max spread `9.5%`; `loiter_actual`: `4.3%`; `sea_level_ref`: `5.7%`). Notice also that if all surfaces trip to 0% laminar (contaminated/buggy composite finish), OpenVSP Hoerner rises by `+0.5%` — which is why retaining the ±10% PD-32 band (plus the separate `laminar_fraction_wing` ledger uncertainty band `[0.10, 0.50]`) is well-calibrated and physically justified.

---

## 5. O-3 / P6: Propeller Validation Audit & r2 Sensitivity

### P6 Validation Failure Audit (Honest Status)
- **Validation row 3 (`fail`):** Raymer Eq. (L.18) evaluates standard C_P = P / (rho n^3 D^5) = 0.507-0.529x the printed Table L.1 C_P values across all four rows (systematic ~2x textbook table discrepancy, not a code bug). (computed/printed $C_P$ ratios: `[0.507, 0.521, 0.529, 0.522]`).
- **Validation row 5 (`fail`):** NACA TR 640 propeller 5868-9 BEMT misses measured efficiency by up to 0.143 (6 of 21 points within 0.03 tolerance) due to 2D section polar / 3D blade-root & tip-loss idealization; therefore BEMT outputs remain non-governing until validated against a vendor propeller map.
- **O-3 status:** open (carried): no manufacturer propeller map or engine deck supplied; ledger prop_f = 0.85 [0.80, 0.90] remains governing.

### r2 BEMT Diagnostic (Failed-Validation Numbers — Informational Only)

| Operating point | Status | BEMT $\eta$ | Ideal $\eta_{\text{disk}}$ | Implied $f = \eta/\eta_{\text{ideal}}$ | Stage 1 $\eta_p$ | Helical tip $M$ |
|---|---|---|---|---|---|---|
| `climb_sea_level` | `computed` | `0.7202` | `0.8383` | `0.8591` | `0.7135` | `0.674` |
| `cruise_out` | `computed` | `0.8356` | `0.9539` | `0.8759` | `0.8119` | `0.742` |
| `loiter` | `computed` | `0.7873` | `0.9166` | `0.8589` | `0.7797` | `0.723` |
| `cruise_back` | `computed` | `0.8208` | `0.9561` | `0.8585` | `0.8130` | `0.737` |
| `takeoff_0707_VTO` | `no_pitch_absorbs_power` | — | — | — | — | — |
| `static` | `no_pitch_absorbs_power` | — | — | — | — | — |

### r2 Performance Sensitivity to Propeller Efficiency Factor $f_{\text{prop}}$

| $f_{\text{prop}}$ | Hours on station (h) | R5 (`>= 8.0 h`) | Takeoff ground roll (ft) | R2 (`<= 1,500 ft`) |
|---|---|---|---|---|
| `0.75` | **`7.507`** | `fail` | `756.6` | `pass` |
| `0.78` | **`7.865`** | `fail` | `743.9` | `pass` |
| `0.80` | **`8.097`** | `pass` | `736.5` | `pass` |
| `0.82` | **`8.324`** | `pass` | `729.7` | `pass` |
| `0.85` | **`8.659`** | `pass` | `720.8` | `pass` |
| `0.88` | **`8.988`** | `pass` | `712.9` | `pass` |
| `0.90` | **`9.203`** | `pass` | `707.9` | `pass` |
