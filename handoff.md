# Handoff: Task 12 preliminary design (P0 to P9b, Gate C, and r2 closure)

## 0c. Pipeline hardening, 450 shp decision study, real-450-shp r2 closure & O-1 audit (2026-12-27)

Executed under the Spec Kit workflow (`.specify/memory/constitution.md`, `specs/001..004-*`); all numbers below are read verbatim from the recorded JSONs and generated reports. No physical uncertainty band in `data/task12/ledger_r2.yaml` and no historical record under `runs/` prior to `2026-12-27` was modified.

- **Spec 001 (`001-pipeline-hardening`, commits `8d4634c`, `f0ebbb2`):** Hardened MCP Pydantic v2 multi-family schemas & queue telemetry; upgraded `surrogate/` (MAP GP + LOO conformal calibration, nonlinear `KernelFeasibility`, multi-fidelity GP); added Bertsimas–Sim budgeted and $L_2$ ellipsoidal info-gap sets (`measurement/info_gap_sets.py`), unified `AircraftState`/`DesignManifest` (`prelim/design_state.py`), and continuous surrogate sizing (`prelim/surrogate_sizing.py`); removed module-global monkey-patching; resolved all `ruff` findings and split CI into 5 parallel jobs (all green on `6834f17`).
- **Spec 002 (`002-task12-decision-study`, commit `6834f17`, report `docs/validation/2026-12-27_task12_decision_study.md`):**
  - Q1 (`runs/task12/pd/2026-12-27/decision_study/r1_sets.json`): Committed `r1` (450 shp, `W0 = 3690.0 lb`) fails Gate B under the 62-variable $L_\infty$ box (`R5 = 0.9668`) but passes Gate B and $h_T = 1.05$ on all 7 budgeted ($\Gamma \in \{3, 5, 8, 12\}$, `R5 = 2.2656..1.2012`) and ellipsoidal ($r \in \{1, 2, 3\}$, `R5 = 2.5000..1.2988`) sets.
  - Q2 (`resize_450.json`): Real 450 shp M250-B17F closes **7/7** `(W/S, A)` cells across all 6 budgeted and ellipsoidal sets, lightest at `(W/S = 13, A = 7)` (`3292.3 lb` through $\Gamma = 8$, `3361.9 lb` at $r = 3$).
  - Q3 (`surrogate_box.json`): Under the unchanged $L_\infty$ box rule, continuous surrogate search places minimum hypothetical photo-scaled power at **492.41 shp** (`4152.9 lb`) and minimum weight at **4012.7 lb** (`559.19 shp`), confirming no hidden low-weight valley exists under the box rule.
- **Spec 003 (`003-task12-r2-closure`, report `docs/validation/2026-12-27_task12_r2_closure.md`, records `runs/task12/pd/2026-12-27/r2_closure/`):**
  - Closed real-450-shp `r2` (`W/S = 13, A = 7`, M250-B17F as-is) under the $L_2$ ellipsoid ($r = 3$, $3\sigma$ RSS) ruling (`prelim/r2_ellipsoid_closure.py`, `prelim/r2_checks.py`): PD-26 3D loft measurement converged in **3 passes** to **`W0 = 3382.5 lb`**, `We = 1942.6 lb`, `fuel = 939.8 lb`, `L_sized = 8.6594 h`, `span = 42.68 ft`, `V_C = 110 kt EAS` (**307.5 lb lighter** and **4.98 ft shorter span** than `r1`).
  - Verification: `ellipsoid_r_3` `R5 = 1.0449` (within `h_tol = 0.01` of `1.05`), `cliff = 1.3867`, `R7 = 1.7383` (`budgeted_gamma_8`: `R5 = 1.1914`, `R7 = 1.7871`); NR-13 step-doubling `+0.0285%` / `+0.0282%` (< 0.5%); P3 gates G1–G6 & G9 pass; Gate 4 refined main-gear clearance `1.0182 in`; P4 overturn `62.90 deg` (pass) and static margin `0.0985 / 0.1015 MAC` (`0.0908 / 0.0938` with `(3.10)` sensitivity); P5 rows 1–3 pass; P7 spar `51.32 lb` (rows 1–4 pass); P8 EP-1..EP-9 8/8 pass; compliance matrix **36 pass, 0 failed, 13 not tested, 1 not run**; P9 acceptance **1 pass, 2 pass, 3 tabulated, 4 pass**.
- **Spec 004 (`004-task12-o1-su2-audit`, report `docs/validation/2026-12-27_task12_o1_su2_root_cause.md`):**
  - Audited the 2026-12-02 O-1 **FAIL** (`runs/t12_o1_val/`): early Cauchy stop (`1E-5 / 200 elems`, leaving `cd_drift_pct = 0.86%–5.44%`), first-order `MUSCL_TURB = NO`, plain `SA` stall delay, and dropped-`E` Tecplot `ValueError` hiding `y+` on `airfoil2d-c94675f17f`.
  - Phase 2A complete (`ce508ee`): wired opt-in fully turbulent `SST` (`cases/templates/inc_sst_airfoil.cfg`), `muscl_turb`, and `conv_residual_minval` with zero default-hash drift; hardened `postprocess/tecplot.py` and `postprocess/metrics.py`; staged validated 8-case diagnostic batch (`designs/task12_o1_diagnostic_batch.json`, 8/8 schema- and SU2-key-valid).
  - Phase 2B complete (`06ee176`, `analysis/task12_o1_diagnostic.py`, `runs/t12_o1_diag/`, report `docs/validation/2026-12-27_task12_o1_diagnostic_results.md`): executed all 8 Re 6M `SST + MUSCL_TURB=YES` diagnostic cases with official `SU2_CFD` v8.2.0 (`2` kept, `5` budget-capped, `1` timeout at `7,200 s`). Linear aero moved inside O-1 gates (`CL(0°) = 0.4197`, `cl_alpha = 0.1063 / 0.1026 /deg`, `Cm,c/4 = -0.0863`), `12°–16°` $C_L$ dropped `-0.081` to `-0.113` vs SA (`1.7511` vs `1.8640` at `16°`), `8°` mesh drag tightened to `-3.73%` (diagnostic), and `y+` populated on `7/7` exit-0 runs (`y+max <= 1.583`). Two newly isolated bottlenecks remained: pinned `cfl_max = 20.0` and `0°` medium-vs-fine drag `-5.76%`.
  - Phase 2C complete (`f99646e`, `runs/t12_o1_diag_v2/`, report `docs/validation/2026-12-28_task12_o1_diagnostic_v2_results.md`): added opt-in `linear_solver_iter`, `n_normal`, and `cfl_adapt_{down,up,min}` (`None`-defaulted, zero default-config/mesh drift) and ran 10 Re 6M `SST V2003m + MUSCL_TURB=YES` cases (`0°–20°` medium + `0°, 8°` fine) with `CFL_ADAPT_PARAM=(0.7, 1.15, 10.0, 100.0)` and `LINEAR_SOLVER_ITER=40`. Achieved **`8/10` O-1 `kept`** (`0` timeouts; ~2x wall-time speedup; only deep post-stall `18°` and `20°` medium budget-capped at `10,000` iters with `exit_code = 0`), **`10/10` wall $y^+$** (`y_plus_mean <= 0.6180`, `y_plus_max <= 1.6642`, `notes = []`), **3/3 PASS on gated `8°` mesh check** (`ΔCL = -0.0002`, `ΔCD = -3.99%`, `ΔCm = +0.0002`), and passing linear aero (`cl_alpha = +3.70% / +0.27%`, `CL(0°) = -0.0116`, `Cm,c/4 = +0.0041`). Two honest failures remain under frozen `data/task12/o1_su2_polar_validation.yaml` gates: `0°` medium-vs-fine drag (`-5.67%` vs `±5.0%`, traced by factorial probes to `first_cell()` `d0` scaling shifting `CD_p` by ~`+5` counts) and steady-RANS $C_{L,\max}$ (`1.7475` at `16°` with clean turnover `1.7374 @ 18° → 1.6428 @ 20°`, `+0.1777` vs NACA 824 `1.5699`, `±0.10` gate — 40% less overshoot than SA's `+0.2941`, reflecting the steady 2D RANS stall-delay floor).
- **Spec 005 (`005-task12-r2-p10-gatec-package`, 2026-12-29):**
  - Logged owner rulings **PD-38** (`r2` closure at `W/S = 13, A = 7`, real 450 shp `RR_M250_B17F`, `ellipsoid_r_3` with `box` horizon reported alongside) and **PD-39** (O-1 frozen tolerances untouched / absolute gate `FAIL`; steady 2D SU2 SST scoped to attached linear polars/moments and relative Re-scaling anchored to NACA Report 824) in `docs/specs/00_decisions.md` and `data/task12/pd_r2_closure_rulings.yaml`.
  - Generated clean-tree `r2` 3D loft at clean commit `f99646e` (`runs/task12/pd/2026-12-29/r2_p10/loft/{loft.stl,loft.json,loft.log}`, wetted check `0.0e+00 <= 1e-9` **pass**, `50/50` clean PD records under `runs/task12/pd/`) and rendered all 5 matplotlib figures + SHA-256 sidecars (`docs/validation/figures/2026-12-29_task12_preliminary_design_r2/`).
  - Adapted & CI-tested `prelim/r2_report.py` (`--closure`, `tests/task12_pd/test_r2_report.py`) and generated the formal `r2` P10 preliminary design report (`docs/validation/2026-12-29_task12_preliminary_design_r2.md`) and Gate C brief (`docs/reviews/2026-12-29_task12_gateC_r2.md`), byte-for-byte reproducible from committed records with zero modifications to `r1`'s P10 files or historical records.
- **Spec 006 (`006-task12-r2-risk-retirement-and-gatec-review`, 2026-12-29):**
  - **Gate C closure & independent audit:** Recorded clean-tree `pytest` JUnit report at Spec 005 commit `cc86ee7` (`runs/task12/pd/2026-12-29/r2_p10/pytest/`: **`1065 passed, 1 xfailed, 0 failed, 0 errors, 3 skipped`**, `exit 0`, `dirty_lines_outside_this_folder 0`) and regenerated `docs/reviews/2026-12-29_task12_gateC_r2.md` so Entry Criterion 3 is now **`yes`**. Published verbatim independent read-only Gate C review at `cc86ee7` (`docs/reviews/2026-12-29_task12_gateC_r2_independent_review.md`): **24/24** report spot-checks match raw records; verdict **"Pass with actions"** with `AC-1` closed and three remaining hygiene/sign-off actions (`AC-2` `gateA.json` multi-set schema `KeyError` on `A1`/`A7`, `AC-3` owner confirmation of `R5_guarantee = 1.0449` vs `h_T = 1.05` and `0.112 ft` wing-LE delta, `AC-4` stale labels + C14 provenance documentation on the 8 `r2_ellipsoid_closure.py` JSON files).
  - **Open-risk retirement (`prelim/r2_risk_checks.py`, `runs/task12/r2_risks/risk_checks.json`, report `docs/validation/2026-12-29_task12_r2_risk_retirement.md`, figures `docs/validation/figures/2026-12-29_task12_r2_risks/`):**
    - **3a-1 Sponson turret masking (PD-34):** 3D Möller–Trumbore ray-triangle scan on `loft.stl` (`16,380` rays) agrees `99.99%` / `100.00%` with closed-form analytical ray-ellipsoid intersection. Sponsons occlude only **`1.92%`** of the lower hemisphere from turret centre (`0.37%` from bottom lens), all in side-aft near-horizontal strips (`108°–158°` azimuth, `0°–5°` depression); **`98.08%`** clear, `±108°` forward sector and `±85°` nadir cone 100% clear.
    - **3a-2 Directional stability $C_{n_\beta}$ (PD-34 — genuine detail-design flag):** Independent DATCOM (`-0.0413 /rad`) and Munk slender-body (`-0.0393 /rad`) fuselage terms agree within 5%. Without sponsons, `r2` clears `0.0573 /rad` at worst aft CG (`+0.0642 /rad`). Adding both forward sponsons (`-0.0093 /rad`, `18.3%` of body yaw instability) keeps `r2` statically weathercock-stable (`C_{n_\beta} > 0`) **but pulls it below `0.0573 /rad`**: **`+0.0550 /rad`** nominal DATCOM (`-0.0023 /rad`, closed by `+2.2%` / `+0.7 ft²` `S_v`) and **`+0.0414 /rad`** conservative without HT endplate (`-0.0159 /rad`, closed by `+17.3%` / `+5.7 ft²` `S_v` or an equivalent ventral fin).
    - **3b Pusher drive shaft (PD-33 / PD-21):** At `450 shp / 2,030 rpm` (`13,971 in·lb`), all 3 materials (4130 steel, 7075-T6 Al, Raymer Table 14.4 CFRP) pass `SF_shear >= 1.0`, `SF_buckling >= 1.5`, `N_cr1 >= 3.83×` (`>= 7,767 rpm`) at both `2.10 ft` and the full `3.78 ft` engine-to-propeller span; installed mass (`+9 lb` couplings/bearings) is `9.99–16.70 lb`, comfortably inside PD-21's `4.21–21.04 lb` band (`7075-T6` `2.50 × 0.095 in` = `12.29 lb`, `CFRP` `3.00 × 0.083 in` = `10.93 lb` vs `10.52 lb` nominal).
    - **3c Wing-LE `0.112 ft` offset:** At `10.0675 ft`, Stage 1 and P4 Multhopp+`(3.7)` neutral points agree to **`+0.0014 ft` (`+0.0002 MAC`)**; the `0.112 ft` delta arises solely from P4's boxed CG sitting `0.0641 ft` forward of Stage 1's fractional CG (`×1.79`). Both stations pass R13, envelope (`0/132`), and overturn (`< 63°`); keeping `10.0675 ft` gives `+0.010 MAC` higher stability margin and `20 lb` less payload-off ballast (`444 lb` vs `464 lb`).
  - **Gate C close-out (`PD-40`, `AC-1` to `AC-4` closed):** Logged owner ruling **PD-40** in `docs/specs/00_decisions.md` and `data/task12/pd_r2_closure_rulings.yaml` (accepting `R5_guarantee = 1.0449` vs `h_T = 1.05` without re-size, keeping `10.0675 ft` loft wing station as CAD baseline, and carrying `+2.2%` to `+17.3%` vertical-tail or ventral-fin growth for forward-sponson $C_{n_\beta}$ into detailed design). Added multi-set `info_gap.json` support to `postprocess/task12_gateA_recheck.py` (`runs/task12/r2_risks/gatea/gateA.json`, `0` read errors across `A1`–`A12`), dynamic `W/S`/`A` titles in `prelim/p8_report.py` (`runs/task12/r2_risks/p8_r2/requirement_r2.md` → `W/S 13, A 7`), and explicit C14 provenance auditing across the 50 standard PD records + 8 `r2_ellipsoid_closure.py` partial-metadata files in regenerated `docs/validation/2026-12-29_task12_preliminary_design_r2.md` and `docs/reviews/2026-12-29_task12_gateC_r2.md`.
- **Spec 007 (`007-task12-r2-cnbeta-and-carried-risks`, 2026-12-30):**
  - **Housekeeping & environment:** Deleted 15-min check-in cron trigger, closed idle subagents, and installed OpenVSP 3.57.1 (`VSPAERO v.7.2.2`) wired into `.venv`.
  - **3D VSPAERO $C_{n_\beta}$ & tail/ventral sizing (PD-34, PD-40 → **PD-41** — `prelim/r2_cnbeta.py`, `prelim/r2_cnbeta_vspaero.py`, `runs/task12/r2_risks/cnbeta/cnbeta_vspaero.json`, report `docs/validation/2026-12-30_task12_r2_cnbeta_sizing.md`, ruling `data/task12/pd_r2_detailed_design_rulings.yaml`):** Isolated two modeling effects (open aft fuselage base in `openvsp_check.fuselage` adding `-0.025 /rad` spurious instability; wing-sponson thin/thick grazing cured cleanly by clearing thick sponsons `dz = -0.25 ft`, insensitive to `-0.50 ft` within `0.0004 /rad`). Closed-fuselage L2 (`-0.0373 /rad`) and isolated thick sponsons (`-0.0094 /rad`) match Spec 006 Munk/DATCOM (`-0.0393 / -0.0413` and `-0.0093 /rad`). Baseline r2 yields `+0.0623 /rad` at L2 (`alpha = 2°`), dropping to `+0.0563 /rad` at `alpha = 0°` (below `0.0573 /rad` floor). **Owner ruling PD-41 adopted `vt_span_p10`** (`+10%` dorsal height to `7.7403 ft`, `S_v = 36.3108 ft²`, `A_v = 1.65`, fixed straight TE at `28.7688 ft`), raising L2 $C_{n_\beta}$ (with ΔCG) to **`+0.0791 /rad`** (DATCOM nominal `+0.0733 /rad`) for `+3.41 lb`, `+0.55%` `CD0`, `-0.0028` `SM`, and `-3.3 min` loiter (`vt_chord_p15` gave `+0.0613 /rad` — zero gain due to lower `A_v` and shorter arm; ventral-fin alternatives recorded for reference).
  - **Smaller carried risks on r2 (PD-35, PD-14, PD-32, O-3 — `prelim/r2_carried_risks.py`, `runs/task12/r2_risks/carried_risks/carried_risks.json`, report `docs/validation/2026-12-30_task12_r2_carried_risks.md`):**
    - **PD-35 (CS-23 gusts on r2):** `4.934 g` peak gust at $V_C$/$V_D$ costs **`+241.8 lb`** MTOW (`+90.4 lb` wing, `+194.8 lb` structure; `power_ok = True`, `+152.0 hp` margin; vs `+317.4 lb` on r0).
    - **PD-14 (P3 Gate 8 OpenVSP on r2):** Whole areas agree `0.1–1.3%`; wetted differences (`wing -3.12%`, `vertical_tail -2.71%`, `sponsons +2.16%`, total `-1.27%`) isolated to centroid-inside triangle culling vs OpenVSP intersection/endcap trimming; OpenVSP areas shift r2 `CD0` by **`+1.10%`** (`-0.053 h` loiter).
    - **PD-32 (`CD0` second routes):** OpenVSP `ParasiteDrag` (Hoerner & Torenbeek, exact `Re_L`/`Mach`) and textbook Hoerner/Torenbeek buildups all fall inside the ruled `±10%` PD-32 band across 20,000 ft ref (`9.5%` max spread), actual loiter (`4.3%`), and sea level (`5.7%`).
    - **O-3 / P6 (propeller):** Audited P6 validation failures (`~2×` Table L.1 $C_P$ discrepancy; `0.143` max TR 640 error); r2 holds `>= 8.0 h` down to `prop_real_to_ideal = 0.80` (`8.10 h`) and takeoff `< 1,500 ft` across `[0.75, 0.90]`; O-3 remains honestly open pending vendor propeller map and engine deck.
- **Spec 008 (`008-task12-r2-o1-lowre-and-shaft-detail`, 2026-12-30):**
  - **Part A — Detailed pusher drive-shaft mechanical design (PD-33 — `prelim/r2_shaft_detail.py`, `runs/task12/r2_risks/shaft_detail/shaft_detail.json`, report `docs/validation/2026-12-30_task12_r2_shaft_detail.md`, figures `docs/validation/figures/2026-12-30_task12_r2_shaft_detail/`):** Recommended `7075_t6_aluminum` (`2.50 × 0.095 in` tube, `3.781 ft` full span) with forward stainless disc-pack coupling (`k_c = 4.0e+05 in·lb/rad`), forward floating `6011` radial bearing, and aft `7211-B` DB angular-contact thrust pair. Complete BOM = **`15.53 lb`** (CFRP `14.77 lb`, 4130 steel `20.24 lb`), all inside PD-21's `[4.21, 21.04 lb]` band. Coupled 3-DOF torsional `f_t1 = 24.79 Hz` (`26.7%` below 1P `33.83 Hz`, `75.6%` below 3P `101.50 Hz`, 1P crossing at `1,487 rpm`; CFRP `28.19 Hz` sits `16.7%` from 1P and needs softer coupling); 12-element FEM lateral forward whirl (finite bearings + prop gyroscopic stiffening) = **`10,204 rpm`** (`5.03×` operating speed); aft `7211-B` DB `L10h = 287,874 h` (mission) / `27,036 h` (100% SL climb), static `s_0 = 8.85`; composite tail-cone skin (`0.060 in`) shear SF `56.8`, axial/bending SF `31.1`.
  - **Part B — O-1 low-Reynolds relative Re-scaling SU2 SST sweep (PD-39 — `analysis/task12_o1_lowre_sweep.py`, `runs/t12_o1_lowre/summary.json`, report `docs/validation/2026-12-30_task12_o1_lowre_sweep.md`, figure `docs/validation/figures/2026-12-30_task12_o1_lowre/lowre_scaling.png`):** Executed all 14 medium-mesh Phase 2C SST v2 cases at `Re = 3.0M` (r2 20 kft MAC `2.99M`) and `Re = 1.8M` (r2 20 kft tip `1.77M`) across `alpha = 0–18°` (`14/14` exit-0, `0` timeouts, `14/14` wall $y^+$ populated with worst $y^+_{\max} = 1.584$, clean stall turnover at `16° → 18°` on all three Re). Frozen `data/task12/o1_su2_polar_validation.yaml` untouched and 2026-12-02 absolute O-1 gate remains **FAIL**. Attached linear slopes (`0.1022 / 0.0999 / 0.0980 /deg`) and `C_m,c/4` (`-0.0860 / -0.0833 / -0.0812`) agree tightly with NACA Report 824. Raw SU2 SST shifts `-0.0851` (`6.0M → 3.0M`, vs NACA 824 `-0.1521`) and `-0.0671` (`3.0M → 1.8M`), yielding NACA-824-anchored `Re = 1.8M` section $C_{l,\max}$ predictions of **`1.3506`** (additive), **`1.3605`** (ratio), **`1.2977`** (6M→3M slope-calibrated), and `1.3057` (NACA log-Re) — all four inside r2's `ledger_r2.yaml` band `[1.23, 1.61]` (`[1.2287, 1.6068]`), with the `-0.120 / -0.112` calibrated/log-Re tip drop motivating `2°–3°` outboard washout or inboard stall strips in detailed wing lofting.
  - **Owner ruling PD-42 (`docs/specs/00_decisions.md`, `data/task12/pd_r2_detailed_design_rulings.yaml`, 2026-12-31):** (a) **O-2 / PD-35 closed:** kept STANAG 4671 ruled gusts (`30/15 fps`, `r2` stays `3,382.5 lb`, declining CS-23 `+241.8 lb`); (b) **PD-33 closed analytically:** adopted `7075-T6` aluminum drive-shaft baseline (`15.53 lb` BOM, `26.7%` 1P margin) with bench/ground torsional tap-test gate before first flight; (c) **O-1 / PD-39 closed computationally:** specified `2°–3°` outboard washout in detailed wing lofting; (d) **O-3:** carried strictly as a vendor RFQ gate (propeller map, M250-B17F deck, gearbox spline/inertia drawing).
- **Spec 009 (`009-task12-r2-6dof-flying-qualities`, 2027-01-01 — `prelim/r2_flight_dynamics_vspaero.py`, `prelim/r2_flight_dynamics.py`, `runs/task12/r2_risks/flight_dynamics/flight_dynamics.json`, report `docs/validation/2027-01-01_task12_r2_flight_dynamics.md`, figures `docs/validation/figures/2027-01-01_task12_r2_flight_dynamics/`):**
  - **3D mass/inertia & hybrid VSPAERO derivatives (`r2` + PD-41 `vt_span_p10` + PD-42 `2.5°` washout & `7075-T6` shaft + `+2.0°` low-wing dihedral):** `W0 = 3,390.9 lb`, `(I_xx, I_yy, I_zz, I_xz) = (3,259, 4,693, 7,746, +220.6) slug·ft²` at takeoff (`1,869, 4,633, 6,287, +222.1` zero-fuel). L2 thin-VLM `-stab` (`L1`/`L2` deltas `0.27%–4.55%`) + matched-mesh thick+thin body interference (`full Cn_beta = +0.0737 /rad`, `L2_full` `+0.0841 /rad` vs Spec 007 `0°`-dihedral `+0.0791 /rad`; `L2_full Cl_beta = -0.0586 /rad`; `dCm_alpha = +0.1739 /rad`, aft-CG SM `0.114–0.117`) + Etkin/Roskam `alpha_dot` lag (`Cm_adot = -7.13 /rad`) and `0.85` viscous control knock-down.
  - **MIL-STD-1797A bare-airframe flying qualities (`8` condition × CG points, `0°` vs `+2.0°` vs `+2.5°` dihedral trade):** At **`+2.0°` dihedral**, bare-airframe achieves **`8/8` Level 1 across all five modes (`40/40` checks)** — short period (`ζ_sp = 0.79–0.97`, `CAP = 0.71–1.42`), phugoid (`ζ_ph = 0.064–0.160`), Dutch roll (`ω_n,dr = 1.37–2.25 rad/s`, `ζ_dr = 0.112–0.244`, min `ζ_dr ω_n,dr = 0.153 rad/s`, no yaw damper needed), roll subsidence (`τ_r = 0.071–0.271 s`), and spiral (`T_2 = 16.7–16.8 s` approach Cat C, `46.0–46.2 s` loiter Cat B, `110.5–117.0 s` cruise/`V_C`). Beats both the `0°` pre-adjustment baseline (`4/8` overall L1; spiral `T_2 = 9.0 / 18.9 s`) and the `+2.5°` trade (`5/8` overall L1; loiter TO Dutch roll `ζ_dr ω_n,dr = 0.146 < 0.150`).
  - **Controls, crosswind & EP-4 dive arrest (`0.85` viscous factor):** Ailerons (`eta 0.65–0.95`, `c_a/c = 0.25`, `±20°`) pass Level 1 `t_30` across all 4 conditions (`1.19 s` approach, `0.88 s` loiter, `0.58–0.64 s` cruise/`V_C`). Resized elevator (`eta 0.10–0.95`, `c_e/c_h = 0.35`, `-28°/+20°`) trims within `5.0°`, improves `41.3 kt` takeoff rotation from `-24.1°` (`+0.9°` margin) to **`-22.3°` (`+5.7°` margin)**, and arrests EP-4's `-45°` dive from `V_C = 110 kt` in **`2.23 s`** (`V_peak = 120.3 kt` vs `V_D = 165 kt`, `183 ft` lost, `-2.2°` elevator). Resized rudder (`eta 0.10–0.95`, `c_r/c_v = 0.40`, `±30°`) raises steady `90°` wing-low approach crosswind capability from `19.5 kt` to **`28.9 kt`** (`rudder_30deg`), cleanly clearing `25 kt` (`+25.7°` rudder, `-4.3°` aileron, `+5.9°` bank).
  - **Owner ruling PD-43 (`docs/specs/00_decisions.md`, `data/task12/pd_r2_detailed_design_rulings.yaml`, 2027-01-01):** Adopted `+2.0°` low-wing geometric dihedral (declining `+2.5°`), resized elevator (`c_e/c_h = 0.35`, `-28°/+20°`), resized rudder (`c_r/c_v = 0.40`, `±30°` on PD-41 `vt_span_p10`), and baseline ailerons (`c_a/c = 0.25`, `±20°`) as the detailed-design flying-qualities and control-surface baseline (`8/8` bare-airframe MIL-STD-1797A Level 1 across all 5 modes).
- **Spec 010 (`010-task12-r2-post-pd43-master-cad`, 2027-01-01/02 — `prelim/r2_master_cad_vsp.py`, `prelim/r2_master_cad.py`, `runs/task12/r2_risks/master_cad/`, report `docs/validation/2027-01-01_task12_r2_master_cad.md`, figures `docs/validation/figures/2027-01-01_task12_r2_master_cad/`):**
  - **Unified post-PD-43 3D CAD exports:** Built in OpenVSP 3.57.1 combining PD-40 (`r2`, `x_le = 10.0675 ft`), PD-41 (`vt_span_p10`, `7.7403 ft` dorsal fin), PD-42 (`2.5°` washout, `7075-T6` shaft), and PD-43 (`+2.0°` low-wing dihedral, `c_e/c_h = 0.35`, `c_r/c_v = 0.40`, `c_a/c = 0.25` `SS_CONTROL` subsurfaces); exported `r2_post_pd43.vsp3` (`1.03 MB`), lossless STEP AP203 `r2_post_pd43.stp.gz` (`11.1 MB` compressed / `63.6 MB` raw), and 7-solid `r2_post_pd43.stl` (`32,976` triangles, with OpenVSP `ELLIPSOID` `-a` X-origin alignment matching `loft.stl`).
  - **Master baseline reconciliation (`master_baseline.json`):** Combined empty-weight delta **`+8.42 lb`** (`+3.41 lb` PD-41 fin + `+5.01 lb` PD-42 `7075-T6` shaft BOM delta; `We`: `1,942.6 -> 1,951.0 lb`). Fixed-MTOW (`W0 = 3,382.5 lb`, fuel `931.4 lb`): aft ZF SM `0.0863 MAC` (P4) / `0.1173 MAC` (Spec 009 VLM), min EP-9 ballast `435.8 lb`, loiter **`8.56 h`** (`-6.1 min`, **PASS**); Fixed-Fuel (`W0 = 3,390.9 lb`, fuel `939.8 lb`): loiter **`8.60 h`** (`-3.4 min`, **PASS**). Matched closed-fuselage `CompGeom` fine wetted area `+12.47 ft²` (`1,176.91 -> 1,189.37 ft²`: `VT +6.69`, `wing +2.27`, `sponsons +1.77` each exposed by `+2.06 in` dihedral lift; `fuselage`/`turret` `0.00`), OpenVSP `ParasiteDrag` loiter `+1.12%` Hoerner / `+1.11%` Torenbeek.
  - **3D clearances, turret masking & renderings:** `+2.0°` dihedral lifts wingtips `+8.94 in`, raising `10°`-bank crosswind landing tip ground clearance `3.58 -> 4.32 ft` (`8.03 ft` static); straight tail TE clears prop plane by `1.81 ft` (`16.5 in` rotation clearance); 16,380-ray STL turret masking is `1.94%` center / `0.37%` bottom (`98.06%` clear hemisphere, matching Spec 006 within `0.02%`). Rendered `cad_orthographic_3view.png` and `cad_3d_beauty_renders.png` plus interactive 3D HTML viewer `task12_r2_pd43_design.html`.

## 0b. Task 12 O-1 SU2 validation batch (2026-12-02)

Generated by `python -m analysis.task12_polar_validation --date 2026-12-02` from `runs/t12_o1_val`. All numbers are in `docs/validation/2026-12-02_task12_o1_su2_polars.md`.

- **Verdict: FAIL.** At least one gated row fails. By spec P2 row 5 the SU2 polars are not used, and the low-Reynolds batch is not staged.
- **Cases:** 31 in the batch; 31 kept, 0 dropped, 0 failed, 0 without a record.
- **Failures / Deviations:** Lift-curve slope at Re 3M (0.1104 vs 0.1019 ref, tol 0.050) and Re 6M (0.1119 vs 0.1019 ref, tol 0.050); maximum lift at Re 3M (1.7866 vs 1.4178 ref, tol 0.100) and Re 6M (1.8640 vs 1.5699 ref, tol 0.100); rough-set drag at Re 6M (deviation 0.2156, tol 0.200); medium-vs-fine drag at 0 deg (-0.0502, tol 0.050) and 8 deg (-0.0629, tol 0.050).
- **Notes:** y+ missing on one Re 3M case (`airfoil2d-c94675f17f`); low-Re batch not staged.

## 0a. Status block of the return to Stage 1 (2026-12-01). Read this first, then section 0

Owner ruling of 2026-11-30 (PD-37): "back to the Stage 1 grid" (spec P9, "If 1 or 2 fails"). All numbers are in the
generated report `docs/validation/2026-12-01_task12_stage1_return.md` and its summary record
`runs/task12/pd/2026-12-01/stage1_return/summary/summary.json`; none is typed here.

- **Code:** `prelim/stage1_return.py` (commands `screen`, `cells`, `study`), `prelim/stage1_return_report.py`
  (`summary`, `report`), tests `tests/task12_pd/test_stage1_return.py`. `prelim/p9_r1.size_cell` takes a cell, start
  corner sets and a folder name (defaults are r1's). `measurement/robust_sizing.photo_scaled` is the chosen engine
  photo-scaled, off by default.
- **Done and committed (each from a clean tree):**
  - `runs/task12/pd/2026-11-30/stage1_return/screen`: Gate B's 20 cells at 450 shp with r2's ledger. No cell has a design.
  - `.../screen_ws9_12`: W/S 9 to 12 at 450 shp. No cell has a design; the least short cell is inside the grid.
  - `.../screen_power`: the 20 cells at 475, 500, 550 shp with the M250 photo-scaled (a hypothetical engine). None
    holds the start corners at 475; some do at 500 and 550.
  - `runs/task12/pd/2026-12-01/stage1_return/cells`: eight of those cells sized with their own worst points and R7.
  - `.../summary` and the report.
- **Full study of W/S 13, A 7 (PD-4):** done at 550 shp, `runs/task12/pd/2026-12-01/stage1_return/study_P550_ws13_a7/`
  (it meets the Gate B threshold and h_T 1.05; numbers in the report's section 5). At 450 shp that cell has no
  design, so there is nothing to study there.
- **Not done, by choice (run time):** the other cells that hold the start corners at 550 shp were not sized with
  their own worst points; no cliff-horizon scan per cell; no loft measurement or preliminary-design check on any cell.
- **Runs lost:** the first power screen was killed by the tool's 30-minute limit (re-run complete); a first `cells`
  run of all cells was stopped by the agent; the first full study died with the session at the usage limit during
  its info-gap study. None left a committed record. Long runs must be started detached (`setsid nohup ... &`).
- **No cell was chosen.** The owner's question is in the report's section 7: with the ruled engine, bands and target
  there is no cell; the feasible cells all need an engine that does not exist.
- **Nothing of this task is left running.** Next is the owner's choice (report section 7). Last recorded test run:
  `runs/task12/pd/2026-12-01/stage1_return/pytest/` (its `tree.txt` and `pytest.log` give the commit and the counts).

## 0. Status block (2026-11-30, after the owner's Gate C rulings). Read this first

All numbers are copied from the committed records named.

- **Gate C on r1: "pass with actions"** (Éder, 2026-11-30). The rulings are PD-31 to PD-36 in
  `docs/specs/00_decisions.md` section 9; as data in `data/task12/pd_r2_rulings.yaml` and, as words,
  `data/task12/pd_gatec_outcome.yaml`. The action was one re-size to a new design of record, r2.
- **The re-size was run and found no design. There is no r2. r1 is unchanged and stays the design on record.**
  - Code: `prelim/r2_resize.py` (pass 0 on r1, the ledger `data/task12/ledger_r2.yaml`, the sizing pass).
  - Record: `runs/task12/pd/2026-11-30/r2/pass1/pass.json` (clean tree at f0c6735). W/S 13, A 8, 450 shp, h_T 1.05.
  - Iteration 1 sized 9.8125 h, W0 3,552.5 lb against the start corners. Its worst points at h_T, with the rulings'
    bands acting: 2.352 h on station against 3.5 h, and a transit power ratio of 1.0033 (not flyable).
  - Iteration 2, with both points added: no sized loiter works. An endurance corner is short below 9.66 h
    (2.301 h at 9.6562 h); the cliff corner cannot be flown from 9.69 h up.
  - Diagnosis (`runs/task12/pd/2026-11-30/r2/diagnose/diagnose.json`, `prelim/r2_diagnose.py`): on iteration 1's
    design, the endurance point gives 2.925 h with `cd0_factor` alone put back to 1, 2.484 h with the section
    maximum lift alone put back to r1's band end, 2.402 h with the shaft alone, 3.060 h with all three.
  - P9's acceptance on r2: row 1 fail; rows 2 to 4 not judged, not tabulated, not run (no r2).
    Summary `runs/task12/pd/2026-11-30/r2/summary/summary.json`; report
    `docs/validation/2026-11-30_task12_pd_p9_r2.md`.
- **Stopped by the stop rule** (PD-36 item g, and the task's instruction): nothing was loosened, no other cell or
  engine was sized, and none of the checks on r2 was made (P3, P4, P5, P7, P8, the compliance matrix, the info-gap
  study, step doubling, the CD0 sensitivity).
- **P10's report and the Gate C brief were not made again for r2.** r1's two documents were generated again
  (`python -m prelim.p10_report report` and `gatec`) with a section "Outcome of Gate C" that gives the rulings and
  the result of the action, the closed page check, and the new states of actions A-1, A-2, A-3, A-6 and A-7.
- **GC-8 / F-2 / A-7 closed:** owner's check against the printed page, and the main session's comparison with the
  owner's photographs of pp. 368–369, 2026-11-30: all nine values match. Recorded in PD-35 and
  `data/task12/pd_p7_page_check.yaml`; P7's report was generated again. `data/task12/pd_p7_choices.yaml` was not
  edited, because P7's record holds its sha256. The photographs and the table's text are not committed.
- **O-1, SU2 polars:** `designs/task12_pd_su2_polars.json` (`python -m designs.make_task12_polars`) holds 50 job
  specs in the queue's airfoil2d format. **None passes the queue's schema as it stands** (Reynolds number bounded
  to 8e4 to 5e5, angle of attack to -4 to 16 deg), so nothing is staged or submitted. Widening the bounds is the
  owner's decision, with a mesh and convergence check at the new Reynolds numbers. The main session was told.
- **Drafts that never ran:** `prelim/r2_checks.py` and `prelim/r2_report.py` (the checks and documents on r2) were
  written before the pass. No command of theirs has run on a record and no test covers them. Their first line says
  so. They are for a re-size that succeeds; expect to debug them.
- **New ledger entries, both defaulting to the old behaviour:** `cd0_factor` (conceptual/uav._polar) and
  `sponson_pitch_term` (prelim/p4_methods.stability, through prelim/p9_r1.p4_base_layout). Older records rebuild
  unchanged; tests in `tests/task12_pd/test_r2_resize.py`.
- **Known small defect in a record:** `pass0/inputs.json` has `p4_route.sponsons_moment: null`; P4's evaluation
  did not hand the term on when pass 0 ran (it does now). The term itself is in the record's ratio.
- **Noticed, not fixed (r1's records):** `built.json`'s faired-peak row at r1's worst endurance point shows no
  effect because that point sets `airfoil_cl_max` itself; and `prelim/p9_r1.start` writes the command as
  `python -m prelim.p9_r1 ...` whichever module ran.
- **What is next is the owner's** (spec P9, "If 1 or 2 fails"; report section 6): return to Stage 1's grid with
  r2's ledger and the full study of W/S 13, A 7 (PD-4); or change a ruling (CD0 band width, the section band, the
  target h_T); or change the configuration (power, the fixed faired gear); or keep r1 with the CD0 risk named.
- **Last recorded test run:** `runs/task12/pd/2026-11-30/r2/pytest/`, at commit 745bdc6 from a clean tree:
  `tests/task12` and `tests/task12_pd` gave 873 passed, 1 xfailed, exit 0.

The sections below are the handoff as written before Gate C's rulings; they are kept. Where they say "Gate C is
waiting for the owner", read this block instead.

Branch `claude/dazzling-edison-2q0tb7`, pushed; HEAD `4ff4c2a`. The tree was clean before this file was added.
Written 2026-11-30. All numbers below are copied from the committed run records and reports cited.

## 1. Goals of the session

- Carry the Task 12 drone design (Raymer method, Gate B cell W/S 13, A 8, design r0) through the preliminary design
  packages P0 to P10 of `docs/specs/task12_preliminary_design.md`.
- End with a closing re-record **r1**: every accepted finding applied, re-sized for an R5 guarantee horizon of 1.05
  (ruling B-2b), and every Gate B check repeated. Then P10 (report and Gate C).
- Standing owner instruction: "Continue with the design. Make common sense assumptions and document your choices. Only
  prompt for my input if absolutely necessary."
- Repository rules in force (see `CLAUDE.md`):
  - open data only;
  - no invented numbers;
  - failed validations are reported, not tuned away;
  - every run is recorded from a clean committed tree (`prelim/record.tree_state`);
  - anything where a wrong number can pass silently gets a Fable review.

## 2. Current state

- **P0 to P9b are done and pushed.** r1 exists and passes all four P9 acceptance rows.
- **P5, P7, P8, P9 and P9b ran on Opus 5.5, not Fable**, because the Fable usage limit was spent (owner rulings PD-22,
  PD-25, PD-28). They are marked "not yet Fable-reviewed".
- **A scheduled task (`trig_019RsSk8Goo6riKEfQaYqEn5`) fires 2026-11-30 17:15 UTC in this session.** It runs the Fable
  review of P5, P7, P8, P9 and P9b into `docs/reviews/<date>_task12_pd_p5_p9b_review.md`. If r1 still passes after the
  review, it runs P10 on Fable.
- **Last recorded test run:** at commit 28ad9c4, `tests/task12` and `tests/task12_pd` gave 812 passed, 1 xfailed.

- **Fable review done, 2026-11-30:** `docs/reviews/2026-11-30_task12_pd_p5_p9b_review.md` (P5, P7, P8, P9, P9b; PD-23 to
  PD-29). r1 still passes P9's four acceptance rows. No number changed and nothing was re-recorded. No blocking finding.
  Four must-fix items before Gate C:
  - F-1: candidate c3 was eligible only "at its limit", and r1 fails P3 gate 4 and P4's overturn row by the same
    convergence tolerance (0.9961 in against 1.0 in; 63.0006 deg against 63). This needs an owner ruling or a fourth
    pass, and a dated note on PD-29. By the plain gates c1 would have been chosen.
  - F-2: Table 14.4 is still not checked against the printed page (the book could not be opened).
  - F-3: PD-29's sponsons reach about 5.7 ft ahead of the wing. Their pitch term is not in P4's neutral point, and they
    sit beside the sensor turret.
  - F-4: the r1 report said "gate 3 pass" without naming the comparison. Fixed in the generator; the report was
    regenerated from the same summary record.
- **P10 done, 2026-11-30 (Fable), under owner ruling PD-30** ("Run P10 now with F-1 as a Gate C item"; no fourth sizing
  pass was made):
  - Report: `docs/validation/2026-11-30_task12_preliminary_design.md`, generated by `python -m prelim.p10_report report`.
    It does not decide Gate C.
  - Gate C brief: `docs/reviews/2026-11-30_task12_gateC.md`, generated by `python -m prelim.p10_report gatec`: entry
    criteria, checklist C1 to C14 answered from the records, and ten decisions for the owner (GC-1 to GC-10). It is the
    brief, written by the session that wrote the report. It is not the independent review the spec asks for, and the
    outcome is the owner's.
  - One new run: r1's loft built again for the renders (`runs/task12/pd/2026-11-30/p10/loft/`), from a clean tree.
  - Recorded test run at f5b9b31: `runs/task12/pd/2026-11-30/p10/pytest/` (827 passed, 1 skipped, 1 xfailed).
  - Words on each carried item and each decision: `data/task12/pd_p10_dispositions.yaml`.
- **Independent Gate C review, 2026-11-30:** `docs/reviews/2026-11-30_task12_gateC_independent_review.md` recommends
  "pass with actions" (A-1 to A-8; findings N-1 to N-8; report errors E-1 to E-6).
- **Gate C actions closed, 2026-11-30 (owner approved A-1's run, A-4, A-5, A-6 and A-8).** Code `prelim/gatec_actions.py`,
  tests `tests/task12_pd/test_gatec_actions.py`, records under `runs/task12/pd/2026-11-30/gatec/`. r1 is unchanged and no
  verdict changed. Numbers below are copied from those records.
  - A-1 (`a1_clearance/clearance.json`): gate 4's own inside test at exactly 1.0 in on r1's loft finds both main-wheel
    boxes inside; the clearance refined to 1e-9 ft is 1.0055 in. The gate's recorded 0.9961 in is the lower end of the
    bracket 0.9961 to 1.0078 in. Gate 4's recorded verdict (fail) is not rewritten; the ruling is the owner's (GC-1). The
    overturn miss (63.0006 deg against 63) stays.
  - A-4 (`a4_a6_stability/stability.json`): static margin by P4's neutral point with the wing held at r1's recorded
    10.261 ft: 0.1096 full, 0.1101 empty, R13 pass; 0.0774 to 0.1241 over the 132 payload-on loadings. P4's route
    re-places the wing to 10.147 ft, where the mean is 0.10 by placement (0.1015 / 0.0985).
  - A-6 (same record): the forward sponsons' term by Multhopp's method for nacelles (NACA TM 1036, (3.7) and (3.10),
    printed p. 12-13). At the recorded position: 0.1037 / 0.1043 with (3.7); 0.0966 / 0.0971 with (3.7) and (3.10).
    R13 passes in each case. The payload-off ballast by P4b's rule rises with the term (471 lb to 481 and 495 lb on
    P4's route); EP-9 keeps 471 lb. Turret masking and directional stability were not run (reasons in the record).
  - A-5 (`a5_compliance/compliance_matrix.json`): compliance matrix on r1, 49 rows with value, limit, margin and
    evidence class; no blank cell; R1 to R19 all named. Two rows fail as their records have them (gate 4's clearance as
    the gate records it; the overturn row). R3's rubber-engine design is not run on r1 (the integrated climb needs an
    engine table).
  - A-8: E-1 to E-6 corrected in the generators; the report and the Gate C brief were generated again (report section
    12 and brief section 8 give each action's state). `p8_r1/requirement_r1.md` was written again from its unchanged
    record, and `gatea/gateA.json` was made again with notes written for r1.
  - Recorded test run at 5df6cd5: `runs/task12/pd/2026-11-30/gatec/pytest/` (850 passed, 1 xfailed, 0 skipped).
  - Still open: A-2 (confirm PD-1 to PD-30, O-1 to O-3), A-3 (a CD0 band), A-7 (Raymer Table 14.4 against the page), and
    the owner's rulings on GC-1 to GC-10. These commits are not pushed.
- **Gate C is waiting for the owner.** Nothing else is in progress. The Fable review and P10 (section 6, steps 1 and 2) are done; section 6's
  step 3 is now the Gate C brief's GC-1 to GC-10. The commits after `4ff4c2a` (the review, PD-30, P10) are not pushed.

**r1 against r0** (`docs/validation/2026-11-29_task12_pd_p9_r1.md`):

| | r0 | r1 |
|---|---|---|
| W0 | 3,517.3 lb | 3,690.0 lb |
| Fuel | 1,098.7 lb | 1,094.2 lb |
| Sized loiter | 11.000 h | 10.8125 h |
| Span | 46.52 ft | 47.65 ft |
| R5 guarantee / R7 horizon | 1.0501 / 1.2845 | 1.0508 / 1.1561 |
| Power margin | 0.3753 | 0.3649 |
| Service ceiling | 30,439 ft | 30,184 ft |
| Static margin full / empty (P4's route) | 0.0607 / 0.0374 | 0.1015 / 0.0985 |
| Payload-off ballast | 474 lb | 471 lb |

**r1's acceptance rows:**
1. R5 guarantee 1.0508 and R7 1.1561, both at least 1: pass.
2. Compliance: 0 of 30 rows fail (19 pass, 11 not tested): pass.
3. r1 minus r0: tabulated.
4. Step doubling: +0.032 % W0, under the 0.5 % limit: pass.

**Re-runs of the earlier packages on r1:** P5 rows 1 to 3, P7 rows 1 to 4 and P8 rows 1 to 8 pass.

## 3. Files created (by package)

| Package | Main files | Report |
|---|---|---|
| P0 baseline re-record | `prelim/p0_baseline.py`, `prelim/record.py`, `data/task12/m250_table.json`, `runs/task12/pd/2026-11-27/p0/r0/` | `docs/validation/2026-11-27_task12_pd_p0.md` |
| P1 mission/climb | `prelim/p1_package.py`, `data/task12/pd_p1_judgements.yaml` | `..._p1.md` |
| P2 wing section (NACA TR-824) | `prelim/p2_section.py`, `prelim/p2_figure_read.py`, `data/task12/tr824_digitized/142.ALL`, `data/task12/pd_p2_section_source.yaml`, `runs/.../p2b` | `..._p2.md` |
| P3 3-D loft | `geometry3d/`, `prelim/p3_loft.py`, `data/task12/pd_p3_*.yaml`, `runs/.../p3/` | `..._p3.md` |
| P4 stability layout | `runs/.../p4/p4.json`, `data/task12/pd_p4_sources.yaml` | `..._p4.md` |
| P4b tail/aft-body trade | `prelim/p4b_trade.py`, `data/task12/pd_p4b_choices.yaml`, `runs/task12/pd/2026-11-28/p4b/` | `2026-11-28_..._p4b.md` |
| P5 loads (CS-23 gusts) | `prelim/p5_loads.py`, `data/task12/pd_p5_sources.yaml`, `runs/.../2026-11-28/p5/` | `..._p5.md` |
| P6 propeller (BEM) | `prelim/bem.py`, `prelim/p6_propeller.py` | `2026-11-27_..._p6.md` |
| P7 wing spar | `prelim/p7_spar.py`, `data/task12/pd_p7_choices.yaml`, `runs/.../2026-11-28/p7/` | `..._p7.md` |
| P8 envelope protection | `docs/specs/task12_envelope_protection.md`, `prelim/p8_envelope.py`, `data/task12/pd_p8_choices.yaml` | `..._p8.md` |
| P9 closing re-record (failed) | `prelim/p9_r1.py`, `prelim/p9_study.py`, `prelim/p9_report.py`, `data/task12/pd_p9_findings.yaml`, `data/task12/ledger_r1.yaml`, `runs/task12/pd/2026-11-28/p9/` | `2026-11-28_..._p9.md` |
| P9b gear stowage + P9 re-run | `prelim/p9b_gear.py`, `prelim/p9b_report.py`, `prelim/p9r1_report.py`, `data/task12/ledger_r1b.yaml`, `runs/task12/pd/2026-11-29/p9b/` (r1 in `pass3/r1/`) | `2026-11-29_..._p9b.md`, `2026-11-29_..._p9_r1.md` |

All reports are in `docs/validation/`. Tests for every package are in `tests/task12_pd/`.

## 4. Changes to existing files and decisions

- **`docs/specs/00_decisions.md` section 9** gained PD-start and PD-18 to PD-29:
  - PD-18: propeller blade.
  - PD-19: nose packaging.
  - PD-20: tail clear of the propeller disc. Superseded in part by PD-21, because PD-20 left the tail at 0.61 of the wing
    area, close-coupled.
  - PD-21: tail and aft-body layout. The tail keeps r0's arm; the aft fuselage is lengthened 1.976 ft with a 5 lb/ft shaft.
  - PD-22, PD-25, PD-28: owner rulings (Opus ahead of Fable; rework gear stowage).
  - PD-23: spar idealisation.
  - PD-24: envelope protection choices.
  - PD-26: how the findings enter r1.
  - PD-27: uniformly scaled sponson. Superseded by PD-29.
  - PD-29: re-shaped sponson, plus the 63° overturn rule applied at P4's positions.
- **Shared code** now reads optional r1 ledger entries: `conceptual/uav.py` (Stage 1), the info-gap rebuild, `geometry3d/`
  and P8. Every new entry defaults to its old value, so r0 and earlier records rebuild unchanged.
- **P0 and P1 field tests** accept one new record field, the sponson width.
- **Environment:** `ntrs.nasa.gov` was added to the Default environment's allowed hosts (owner approved). It was used for
  open NACA/NASA reports:
  - TR-824 (NACA 4415 section);
  - TR-586, TR-460, TR-640, TR-259;
  - TM 1036 (Multhopp);
  - WR L-25 (Ribner);
  - TR-1206 (gust alleviation).

  CS-23 Amdt 4 came from EASA. The PDFs stayed in the scratchpad and are not committed.

## 5. What failed and why

- **P6 propeller validation (V5) failed:** only 6 of 21 points were within tolerance against TR-640. Its numbers are not
  used in r1.
- **P1:** the integrated (stepped) climb at the worst corner gives 3.36 h against 3.5 h. This first showed that Stage 1's
  two-point climb was optimistic.
- **P2:** the measured wing C_L,max is 1.276 against the assumed 1.35, and C_m is −0.0911. Both were applied in r1.
- **P3:**
  - the main gear did not fit the original sponson;
  - the tail sat inside the propeller disc;
  - the payload and avionics stations had to move aft.
- **P4:** R13 failed on r0 as arranged (static margins 0.061 / 0.037). PD-20's fix was unsound, so P4b redid the layout
  (PD-21).
- **P9 acceptance 1 failed (first attempt):**
  - No re-size of W/S 13, A 8 reached horizon 1; the lightest design gave R5 0.693.
  - Cause: at cliff corner C2 the aircraft could not climb to 20,000 ft with the integrated climb.
  - The main driver was PD-27's sponson, scaled ×1.472 to hold the gear: it alone took the rate of climb at 20,000 ft at
    h = 1 to −136 ft/min.
  - Fixed by P9b, which re-shaped the sponson as long and slender with lower drag (PD-29).
- **P9b candidates rejected:**
  - Gear in the fuselage or the wing: does not fit.
  - Fixed faired gear: climbs best, but R8 and PD-3 require retractable gear.
  - Shorter legs with a re-shaped sponson: did not converge, and fails overturn at 63.034°.
- **Open near-misses on r1** (reported, not tuned):
  - The P3 main-wheel box clearance is 0.996 in against 1.0 in.
  - The P4 overturn angle is 63.0006° against 63°.
- **Thin margin:** with CD0 +10 % (a labelled sensitivity, not a band), r1's R5 guarantee falls to 0.9818, below 1.
- **Process issues:**
  - Two agents hit usage limits; one P5 attempt was lost and re-run on Opus.
  - Table 14.4 in P7 was read from library notes, not the book page. Fable should check it.
  - The message of commit 10ac34a names the wrong commit; the summary was run at fbb99ae.
  - `tests/task10` has a pre-existing import error.

## 6. What is next

1. **Fable review** (scheduled 2026-11-30 17:15 UTC):
   - P5 `790c110..c7e9c94`, P7 `f4cee47..79f4a33`, P8 `8786785..bac055e`, P9 `780e87e..79c803d`, P9b `79c803d..4ff4c2a`;
   - PD-23 to PD-29;
   - the Table 14.4 page check;
   - the P9b candidate choice;
   - every r1 number against its record.

   If a number changes, fix it and re-record.
2. **P10** (Fable): the final report and Gate C, only if r1 still passes after the review.
3. **Gate C items for the owner:**
   - the CD0 band (r1 fails at +10 %);
   - P1's five band proposals;
   - the O-2 gust rule (CS-23 gusts cost +317 lb);
   - the ballast operating limit (about 471 lb payload-off);
   - the shaft design;
   - whether to relax R8 and PD-3 to allow fixed faired gear;
   - the two near-miss rows.
4. **Not run yet:** the weight cost of P5 row 4 (left to O-2), P3 gates 7 and 10, and a successful P6 propeller validation.
5. **If r1 fails after the review:** report to the owner. The spec's fallback is Stage 1 with W/S 13, A 7 (PD-4).
6. **Carried items:**
   - fix the `tests/task10` import error;
   - offer to add OpenVSP 3.57.1 to the environment setup script (VSPAERO was not converged in P4).
