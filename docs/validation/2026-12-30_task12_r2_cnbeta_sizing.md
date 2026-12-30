# Task 12 r2 Detailed-Design Directional Stability ($C_{n_\beta}$) & Tail Sizing

- **Generated:** `2026-12-30T19:35:37Z`
- **Solver:** `OpenVSP 3.57.1` / `VSPAERO v.7.2.2` (Python `3.12.16`)
- **Design record:** `runs/task12/pd/2026-12-27/r2_closure/pass3/r2/design_pusher.json` (`W0 = 3382.5 lb`, `S_ref = 260.19 ft^2`, `b_ref = 42.68 ft`, `c_ref = 6.389 ft`)
- **Operating point:** Loiter Mach `0.1476`, reference CG `x_cg = 12.9663 ft` (worst payload-on aft CG), `beta = [-4.0, 0.0, 4.0] deg`
- **Governing decisions:** PD-34 (forward-sponson directional stability), PD-40 (detailed-design vertical-tail / ventral-fin sizing verified by 3D VLM/panel method)
- **Record:** `runs/task12/r2_risks/cnbeta/cnbeta_vspaero.json` (every figure and number below is generated from this file)

---

## 1. Executive Summary

1. **Root-cause modeling finding (open aft fuselage base):** `geometry3d/openvsp_check.fuselage()` overwrote OpenVSP's closing tail-point section with the finite-diameter spinner junction (`d = 1.382 ft` at `x = 30.431 ft`), leaving an open base that produced spurious panel-method yaw destabilization (`Cn_beta = -0.0639 /rad`). Closing the fuselage smoothly through the spinner tip (`L = 31.467 ft`) brings the 3D panel-method fuselage to **`-0.0373 /rad`** (L2), agreeing closely with Spec 006's Munk slender-body (`-0.0393 /rad`) and USAF DATCOM (`-0.0413 /rad`) estimates.
2. **3D sponson destabilization confirmed:** Isolated thick-panel sponsons yield `Cn_beta = -0.0094 /rad` (`CY_beta = +0.00001`), matching Spec 006's analytic Lamb elliptic-cylinder Munk integral (`-0.0093 /rad`) to **`1.9%`**. Clearing the thick sponsons below the thin VLM wing camber sheet (`dz = -0.25 ft`, verified insensitive to `dz = -0.50 ft` within `0.0004 /rad`) eliminates the wing-sponson singularity and gives a full-aircraft L2 sponson penalty of **`-0.0090 /rad`**.
3. **Baseline r2 margin verified in 3D:** At worst payload-on aft CG (`x_cg = 12.9663 ft`, `alpha = 2 deg`), baseline r2 with sponsons yields **`+0.0623 /rad`** at L2 (vs `+0.0602 /rad` at L1; without sponsons L2 is `+0.0712 /rad`). At low-`alpha` cruise (`alpha = 0 deg`, L1), `C_n_beta` drops to **`+0.0563 /rad`** (below the `0.0573 /rad` floor), and Spec 006 nominal/conservative DATCOM sit at `+0.0550` / `+0.0414 /rad`, leaving negligible viscous margin without tail growth.
4. **Recommended sizing action (`vt_span_p10`):** Lowest-weight option clearing both the 3D VSPAERO L2 inviscid margin target (`>= 0.0650 /rad`) and nominal DATCOM (`>= 0.0573 /rad`): raises L2 `C_n_beta` from `+0.0623` to **`+0.0791 /rad`** for `+3.41 lb`, `+0.55%` `CD0`, and `-3.3 min` loiter.

---

## 2. 3D VSPAERO Component Buildup, Modeling Checks & Mesh Convergence

| Case | Mesh (L1 / L2 panels) | VSPAERO L1 $C_{n_\beta}$ | VSPAERO L2 $C_{n_\beta}$ | L2 $C_{Y_\beta}$ | L2 $C_{l_\beta}$ | L2 $C_{L,0}$ / $C_{D,0}$ | Spec 006 Analytic |
|---|---|---|---|---|---|---|---|
| `fus_open_diag` | 640 / — | `-0.0639` | — | `+0.0321` (L1) | `+0.0001` (L1) | `-0.001` / `0.0023` | — |
| `fus_closed` | 656 / 1,968 | `-0.0376` | `-0.0373` | `+0.0068` | `+0.0001` | `-0.000` / `0.0023` | `-0.0413` DATCOM / `-0.0393` Munk |
| `vt_isolated` | 176 / 736 | `+0.0766` | `+0.0732` | `-0.2587` | `-0.0244` | `-0.000` / `0.0013` | — |
| `sp_thick_isolated` | 1,024 / — | `-0.0094` | — | `+0.0000` (L1) | `+0.0002` (L1) | `-0.000` / `0.0008` | `-0.0093` Lamb/Munk |
| `nosp` | 1,985 / 6,470 | `+0.0670` | `+0.0712` | `-0.3570` | `-0.0100` | `+0.360` / `0.0317` | `+0.0642` DATCOM nom |
| `baseline_spthick` | 3,009 / 8,774 | `+0.0602` | `+0.0623` | `-0.3523` | `-0.0112` | `+0.364` / `0.0316` | `+0.0550` nom / `+0.0414` cons |
| `baseline_spthick_dz050` | 3,009 / — | `+0.0598` | — | `-0.3471` (L1) | `-0.0072` (L1) | `+0.389` / `0.0457` | — |
| `baseline_spthin` | 3,021 / — | `+0.0627` | — | `-0.3650` (L1) | `+0.0194` (L1) | `+0.388` / `0.0454` | — |

Note on sponson modeling sensitivity (L1): thick-panel sponsons at `dz = -0.25 ft` give `+0.0602 /rad`; lowering further to `dz = -0.50 ft` gives `+0.0598 /rad` (difference `-0.0004 /rad`), proving the clearance offset has negligible aerodynamic bias. Modeling sponsons as thin crossed VLM plates (`baseline_spthin`) gives `+0.0627 /rad` because thin plates shed a trailing-edge Kutta sideforce that closed ellipsoids do not; therefore thick closed ellipsoids cleared below the thin wing sheet (`dz = -0.25 ft`) are used as the physically faithful baseline.

### Angle-of-Attack Sensitivity (Baseline r2, VSPAERO L1)

| $\alpha$ (deg) | $C_{L,\beta=0}$ | $C_{D,\beta=0}$ | $C_{n_\beta}$ (1/rad) | $C_{Y_\beta}$ (1/rad) | $C_{l_\beta}$ (1/rad) | Max fit residual |
|---|---|---|---|---|---|---|
| `0.0` | `+0.2030` | `0.04219` | **`+0.0563`** | `-0.3353` | `+0.0020` | `1.03e-05` |
| `3.3` | `+0.5204` | `0.04979` | **`+0.0630`** | `-0.3721` | `-0.0038` | `1.65e-05` |
| `6.7` | `+0.8351` | `0.06513` | **`+0.0701`** | `-0.3850` | `-0.0109` | `1.02e-05` |
| `10.0` | `+1.1483` | `0.08902` | **`+0.0826`** | `-0.4044` | `-0.0115` | `3.52e-05` |

![Component buildup and alpha sweep](figures/2026-12-30_task12_r2_cnbeta/buildup_and_mesh.png)

---

## 3. Tail-Growth & Ventral-Fin Sizing Trade Study

Every candidate preserves the straight vertical-tail trailing edge ahead of the pusher propeller plane (`x_te = 28.769 ft`, `1.81 ft` ahead of the propeller disk). CG shifts from the added tail/ventral weight (`Delta W` at `x_vt`) are folded back into `C_n_beta` via exact rigid-body moment transfer (`CY_beta * Delta x_cg / b_ref`) and into the aft static margin (`Delta SM`).

| Candidate | Added area (ft$^2$) | $\Delta W$ (lb) | $\Delta C_{D,0}$ (%) | $\Delta SM_{\text{aft}}$ | $\Delta t_{\text{loiter}}$ (min) | VSPAERO L1 $C_{n_\beta}$ | VSPAERO L2 $C_{n_\beta}$ (with $\Delta$CG) | L2 $C_{l_\beta}$ | DATCOM nom / cons |
|---|---|---|---|---|---|---|---|---|---|
| `baseline_spthick` | `+0.00` | `+0.00` | `+0.00%` | `-0.0000` | `-0.0` | `+0.0602` | **`+0.0623`** | `-0.0112` | `+0.0550` / `+0.0414` |
| `vt_span_p10` | `+3.30` | `+3.41` | `+0.55%` | `-0.0028` | `-3.3` | `+0.0757` | **`+0.0791`** | `-0.0185` | `+0.0733` / `+0.0556` |
| `vt_span_p20` | `+6.60` | `+6.90` | `+1.10%` | `-0.0057` | `-6.7` | `+0.0933` | **`+0.0971`** | `-0.0268` | `+0.0930` / `+0.0705` |
| `vt_chord_p15` | `+4.95` | `+2.05` | `+0.80%` | `-0.0017` | `-3.2` | `+0.0599` | **`+0.0613`** | `-0.0118` | `+0.0621` / `+0.0439` |
| `ventral_fin_10` | `+4.86` | `+4.65` | `+0.81%` | `-0.0038` | `-4.7` | `+0.0667` | **`+0.0695`** | `-0.0049` | `+0.0572` / `+0.0432` |
| `ventral_fin_15` | `+6.69` | `+6.40` | `+1.12%` | `-0.0053` | `-6.4` | `+0.0711` | **`+0.0796`** | `-0.0054` | `+0.0602` / `+0.0457` |

### Ventral-Fin Ground-Rotation & Propeller-Arc Clearance

| Ventral candidate | Exposed depth (ft) | Lowest $z_{\text{tip}}$ (ft) | Static clearance (in) | Clearance at 10° rotation (in) | Clearance at 15° tipback (in) | Above prop tip (`z = -3.454 ft`)? |
|---|---|---|---|---|---|---|
| `ventral_fin_10` | `1.00` | `-2.269` | `64.4` | `34.6` | `19.2` | `yes` |
| `ventral_fin_15` | `1.50` | `-2.769` | `58.4` | `28.7` | `13.4` | `yes` |

![Sizing trade-off](figures/2026-12-30_task12_r2_cnbeta/sizing_trade.png)

---

## 4. Engineering Recommendation & Proposed Owner Ruling

- **Primary recommendation:** **`vt_span_p10`** (Dorsal vertical tail span +10% (h_v = 7.74 ft, S_v = 36.31 ft^2, A_v = 1.65, fixed TE)).
  - 3D VSPAERO L2 `C_n_beta` at worst payload-on aft CG (including added tail weight CG shift): **`+0.0791 /rad`** (margin `+0.0218 /rad` above the `0.0573 /rad` floor, and `+0.0141 /rad` against the `0.0650 /rad` inviscid-to-viscous target).
  - Nominal / conservative DATCOM cross-check: **`+0.0733` / `+0.0556 /rad`**.
  - System cost: **`+3.41 lb`**, **`+0.55%` `CD0`**, aft static-margin shift **`-0.0028`**, fixed-MTOW loiter endurance impact **`-3.3 min`**.
- **Alternative (hangar-height / roll-coupling constrained):** **`ventral_fin_10`** — Baseline dorsal VT + 1.00 ft exposed ventral fin (S_ventral = 4.86 ft^2 exposed, fixed TE): reaches L2 `C_n_beta = +0.0695 /rad` (DATCOM nom `+0.0572 /rad`) for `+4.65 lb` and `-4.7 min` loiter, keeping dorsal height unchanged with `34.6 in` clearance at 10° rotation and `19.2 in` at 15° tipback.
- **Limitations (honest scope):** VSPAERO is inviscid potential flow (surface panels + vortex lattice); it does not model aft-fuselage boundary-layer thickening, sponson viscous wakes, or pusher-propeller inflow/slipstream suction on the vertical tail (which typically adds a modest stabilizing increment in power-on climb/cruise). Requiring `>= +0.065 /rad` in inviscid L2 VSPAERO (and verifying positive conservative DATCOM margin) provides a ~0.008–0.015 /rad buffer for viscous wake losses prior to detailed-design RANS / wind-tunnel testing.
