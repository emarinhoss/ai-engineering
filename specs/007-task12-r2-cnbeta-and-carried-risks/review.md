# Spec 007 Review & Verification Summary

- **Date:** 2026-12-30
- **Scope:** Backlog items 5 (housekeeping), 1 (PD-34 / PD-40 3D VSPAERO directional-stability verification & vertical-tail / ventral-fin sizing), and 4 (smaller carried risks on r2: PD-35 CS-23 gust weight cost, PD-14 P3 Gate 8 OpenVSP diagnosis, PD-32 independent `CD0` second routes, and O-3/P6 propeller audit & r2 sensitivity).

## 1. Key Findings & Deliverables

### Part A — 3D VSPAERO $C_{n_\beta}$ & Tail / Ventral-Fin Sizing (`prelim/r2_cnbeta.py`, `prelim/r2_cnbeta_vspaero.py`)
- **Record & Report:** `runs/task12/r2_risks/cnbeta/cnbeta_vspaero.json`, `docs/validation/2026-12-30_task12_r2_cnbeta_sizing.md`, figures `docs/validation/figures/2026-12-30_task12_r2_cnbeta/{buildup_and_mesh,sizing_trade}.{png,json}`.
- **Modeling diagnostics resolved:**
  1. `geometry3d/openvsp_check.fuselage()` left a finite 1.382-ft open base at the spinner junction (`Cn_beta = -0.0639 /rad`); closing the fuselage smoothly through the spinner tip (`L = 31.467 ft`) yields `-0.0373 /rad` (L2), agreeing with Spec 006 Munk (`-0.0393 /rad`) and DATCOM (`-0.0413 /rad`).
  2. Isolated thick-panel sponsons yield `-0.0094 /rad` (`CY_beta = +0.00001`), matching analytic Lamb/Munk (`-0.0093 /rad`) to `1.9%`. Clearing thick sponsons below the thin VLM wing camber sheet (`dz = -0.25 ft`, insensitive to `-0.50 ft` within `0.0004 /rad`) removes the wing-sponson singularity and yields a full-aircraft L2 sponson penalty of `-0.0090 /rad`.
- **Baseline r2 & alpha sensitivity:** At worst payload-on aft CG (`x_cg = 12.9663 ft`), baseline r2 with sponsons yields `+0.0623 /rad` at L2 (`alpha = 2 deg`), dropping to **`+0.0563 /rad`** at low-`alpha` cruise (`alpha = 0 deg`, L1 — below the `0.0573 /rad` floor) and rising monotonically to `+0.0826 /rad` at `alpha = 10 deg`.
- **Adopted sizing (`vt_span_p10`, owner ruling PD-41, 2026-12-30):**
  - Dorsal vertical-tail span `+10%` (`h_v = 7.7403 ft`, `S_v = 36.3108 ft²`, `A_v = 1.65`, fixed straight TE at `x_te = 28.7688 ft`) adopted by Éder as **PD-41** (`docs/specs/00_decisions.md`, `data/task12/pd_r2_detailed_design_rulings.yaml`), closing the carried PD-34/PD-40 directional-stability action. Raises 3D VSPAERO L2 `Cn_beta` (with added-weight ΔCG) from `+0.0623` to **`+0.0791 /rad`** (DATCOM nominal `+0.0733 /rad`, conservative `+0.0556 /rad`) for **`+3.41 lb`**, **`+0.55%` `CD0`**, **`-0.0028` `SM`**, and **`-3.3 min`** loiter.
  - Notably, `+15%` chord growth (`vt_chord_p15`, fixed TE) gives **`+0.0613 /rad`** (zero/negative gain due to lower `A_v = 1.30` and shorter moment arm) — proving why 3D VLM verification was essential.
  - Alternative (`ventral_fin_10` / `ventral_fin_15`, fixed dorsal height): reaches `+0.0695` / `+0.0796 /rad` while cutting roll-yaw coupling `|Cl_beta|` in half (`-0.0049` / `-0.0054` vs `-0.0185 /rad`), with `34.6` / `28.7 in` ground clearance at `10°` rotation and `19.2` / `13.4 in` at `15°` tipback (`z_tip` above the `-3.454 ft` prop tip), at `+4.65` / `+6.40 lb` and `-4.7` / `-6.4 min` loiter.

### Part B — Smaller Carried Risks on r2 (`prelim/r2_carried_risks.py`)
- **Record & Report:** `runs/task12/r2_risks/carried_risks/carried_risks.json`, `docs/validation/2026-12-30_task12_r2_carried_risks.md`, figure `docs/validation/figures/2026-12-30_task12_r2_carried_risks/carried_risks_summary.{png,json}`.
- **PD-35 (CS-23 gust weight cost on r2):** Rebuilt r2 matches recorded `W0 = 3382.45 lb` (`0.000 lb` diff). CS-23 Amendment 4 gusts peak at **`4.934 g`** (`-2.934 g` negative; above `+3.8 g` limit, below `+5.7 g` ultimate), adding **`+241.8 lb`** MTOW (`+90.4 lb` wing, `+194.8 lb` structure; `W0 = 3,624.2 lb`, `power_ok = True`, `+152.0 hp` margin) vs `+317.4 lb` on r0 (`A = 8`). Retires the r0-only gap; gust-rule selection stays an owner risk (O-2).
- **PD-14 (P3 Gate 8 OpenVSP on r2):** Whole areas match OpenVSP 3.57.1 fine mesh to `0.1–1.3%`; wetted areas differ on `wing (-3.12%)`, `vertical_tail (-2.71%)`, and `sponsons (+2.16%)` (`-1.27%` total), isolated to centroid-inside triangle culling vs OpenVSP intersection/endcap trimming. Using OpenVSP fine wetted areas shifts r2 `CD0` by **`+1.10%`** (`-0.053 h` loiter).
- **PD-32 (`CD0` independent second routes):** Evaluated with exact `Re_L` and `Mach` via OpenVSP 3.57.1 `ParasiteDrag` (`ATMOS_TYPE_MANUAL_RE_L`) and independent textbook Hoerner/Torenbeek/Prandtl-Schlichting buildup. Across all three flight conditions (20,000 ft ref `250 ft/s`, actual loiter `153 ft/s`, sea-level ref `180 ft/s`), all four matched-laminar (`15%` wing/tail) routes fall inside the ruled **`±10%`** PD-32 band (`4.3–9.5%` max spread).
- **O-3 / P6 (propeller):** P6 validation rows 3 & 5 remain `FAIL` (audited: ~`2×` Table L.1 $C_P$ discrepancy and `0.143` max TR 640 efficiency error). r2 BEMT (informational) gives implied `f = 0.859–0.876` on all four flight legs; Stage 1 sensitivity confirms `>= 8.0 h` loiter down to `prop_real_to_ideal = 0.80` (`8.10 h`) and takeoff `< 1,500 ft` across `[0.75, 0.90]`. O-3 stays honestly open pending vendor propeller map and engine deck.

## 2. Verification & Constraints Audit
- Protected paths untouched (`git status --porcelain -- runs/task12/pd/ data/task12/` clean).
- Zero hand-typed numbers in reports (verified byte-for-byte reproducible from JSON records).
- Unit tests (`tests/task12_pd/test_r2_cnbeta.py`, `tests/task12_pd/test_r2_carried_risks.py`) and existing `tests/task12_pd/` + `ruff check .` verified clean (see final check run).
