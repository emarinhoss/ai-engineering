# Spec 010 Review — Task 12 `r2` Post-PD-43 Unified 3D CAD Loft, Master Baseline Reconciliation & Renderings

**Date:** 2027-01-01 / 2027-01-02  
**Scope:** `prelim/r2_master_cad_vsp.py`, `prelim/r2_master_cad.py`, `runs/task12/r2_risks/master_cad/*`, `docs/validation/2027-01-01_task12_r2_master_cad.md`, `docs/validation/figures/2027-01-01_task12_r2_master_cad/*`, `tests/task12_pd/test_r2_master_cad.py`, and interactive HTML viewer artifact `task12_r2_pd43_design.html`.

---

## 1. Engineering & Geometric Verification

1. **Unified Post-PD-43 CAD Build (`r2_post_pd43.{vsp3,stp.gz,stl}`):**
   - Built natively in OpenVSP 3.57.1 incorporating all post-Gate-C owner rulings:
     - **PD-40:** `r2` closed baseline (`W/S = 13`, `A = 7`, `x_le = 10.0675 ft`, `S = 260.19 ft²`, `b = 42.68 ft`).
     - **PD-41:** `vt_span_p10` (`+10%` dorsal fin height to `7.7403 ft`, `S_v = 36.3108 ft²`, straight TE fixed at `x = 28.7688 ft`).
     - **PD-42:** `2.5°` linear outboard wing washout and `7075-T6` aluminum pusher drive shaft (`15.53 lb` installed BOM).
     - **PD-43:** `+2.0°` low-wing geometric dihedral and sized `SS_CONTROL` subsurfaces — ailerons (`0.65–0.95`, `c_a/c = 0.25`, `±20°`), elevator (`0.10–0.95`, `c_e/c_h = 0.35`, `-28°/+20°`), and rudder (`0.10–0.95`, `c_r/c_v = 0.40`, `±30°`).
   - **OpenVSP `ELLIPSOID` X-Origin Catch & Fix:** Visual audit of the first STL export and the 3D turret-masking ray-cast immediately caught OpenVSP's nose-origin convention for `ELLIPSOID` (`X_Rel_Location` sets the nose rather than center, which had shifted sponsons aft by `+5.80 ft` and turret by `+0.45 ft`). Corrected cleanly in `prelim/r2_master_cad_vsp.py` by offsetting `X_Rel_Location` by `-a` without modifying historical `geometry3d/openvsp_check.py`. Post-fix bounding boxes match `loft.stl` (`sponsons [3.91, 15.51] ft`, `turret [2.38, 3.28] ft`) and post-PD-43 STL turret masking (`1.94%` center / `0.37%` bottom) matches Spec 006 (`1.92%` / `0.37%`) within `0.02%`.
   - **STEP Compression:** Exported lossless STEP AP203 with `SplitSurfs=0`, `ToCubic=1`, `ToCubicTol=1e-4` and gzip-compressed to `r2_post_pd43.stp.gz` (`11.1 MB` vs `63.6 MB` raw, keeping git history lean and below GitHub's 50 MB warning threshold).

2. **Master Baseline Reconciliation (`master_baseline.json`):**
   - Combined empty-weight delta: **`+8.42 lb`** (`+3.41 lb` PD-41 `vt_span_p10` + `+5.01 lb` PD-42 `7075-T6` shaft BOM delta over `10.52 lb` nominal; `We`: `1,942.6 -> 1,951.0 lb`).
   - **Fixed-MTOW mode (`W0 = 3,382.5 lb`, fuel `931.4 lb`, `W/S = 13.00`):** aft ZF SM = `0.0863 MAC` (P4 Multhopp) / `0.1173 MAC` (Spec 009 VLM), min EP-9 payload-off ballast = `435.8 lb`, 20 kft loiter endurance = **`8.56 h`** (`-6.1 min`, `>= 8.0 h` **PASS**).
   - **Fixed-Fuel mode (`W0 = 3,390.9 lb`, fuel `939.8 lb`, `W/S = 13.03`):** 20 kft loiter endurance = **`8.60 h`** (`-3.4 min`, `>= 8.0 h` **PASS**).
   - **Matched Closed-Fuselage `CompGeom` & `ParasiteDrag`:** 5-part clean wetted area increases `+12.47 ft²` (`1,176.91 -> 1,189.37 ft²`: `vertical_tail +6.69 ft²`, `wing +2.27 ft²`, `sponson_left/right +1.77 ft²` each exposed as `+2.0°` dihedral lifts the wing `+2.06 in` above sponson top; `fuselage` and `turret` invariant to `0.00 ft²`). OpenVSP `ParasiteDrag` loiter delta is `+1.12%` (Hoerner) / `+1.11%` (Torenbeek), consistent with the `+0.55%` analytical PD-41 delta.
   - **3D Clearances:** `+2.0°` dihedral raises `10°`-bank crosswind wingtip ground clearance from `3.58 ft` to **`4.32 ft`** (`+8.94 in` tip lift, static tip clearance `8.03 ft`), tail TE clears the pusher prop plane by `1.81 ft` (`>= 1.00 ft`), and rotation prop ground clearance remains `16.5 in` (`>= 9.0 in`).

3. **Visual Audit & Rendering Quality:**
   - Inspected both `cad_orthographic_3view.png` and `cad_3d_beauty_renders.png` at full resolution after tightening 3D camera zoom (`zoom=1.55`) and Side Elevation margins (`xlim(-1.0, 38.5)`). Both figures are clean, legible, free of label clipping or overlaps, and faithfully render the forward sponsons, `+2.0°` wing dihedral, PD-41 `+10%` fin, PD-42 `7075-T6` shaft, and color-coded PD-43 control surfaces.
   - Built standalone interactive 3D HTML viewer artifact `task12_r2_pd43_design.html` with live 3D orbit/zoom, toggleable PD-41/PD-42/PD-43 highlights, orthographic blueprints, and reconciled specification cards.

---

## 2. Constitution & Hygiene Check

- **Zero hand-typed numbers:** `docs/validation/2027-01-01_task12_r2_master_cad.md` is byte-for-byte generated from `master_baseline.json` (verified by `test_report_reproducible_and_figures_present`).
- **Protected paths untouched:** `data/task12/ledger_r2.yaml`, `data/task12/o1_su2_polar_validation.yaml`, `data/task12/pd_r2_closure_rulings.yaml`, `runs/t12_o1_val/`, and `runs/task12/pd/` are unmodified.
- **Verification:** `ruff check .` clean; `tests/task12_pd/test_r2_master_cad.py` and affected Spec 007–009 test suites pass.
