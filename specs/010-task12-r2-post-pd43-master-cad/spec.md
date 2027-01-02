# Spec 010 — Task 12 r2 Post-PD-43 Unified 3D CAD Loft, Master Baseline Reconciliation & Renderings

- **Date:** 2027-01-01
- **Baseline:** Task 12 `r2` (`W/S = 13`, `A = 7`, `W0 = 3,382.5 lb`, `RR_M250_B17F` `450 shp`, Gate C `PD-40`) unified with all post-Gate-C owner rulings:
  - **PD-41:** `vt_span_p10` (`+10%` dorsal vertical-tail span to `7.7403 ft`, `S_v = 36.3108 ft²`, `A_v = 1.65`, fixed straight TE at `x_te = 28.7688 ft`, `+3.41 lb`).
  - **PD-42:** STANAG 4671 `30/15 fps` gusts (`+3.8 / -1.8 g`), `7075-T6` aluminum pusher drive shaft (`15.53 lb` BOM, `+5.01 lb` over PD-21 nominal), and `2.5°` linear outboard wing washout (root `0°` to tip `-2.5°` about `c/4`).
  - **PD-43:** `+2.0°` low-wing geometric dihedral, resized elevator (`eta 0.10–0.95`, `c_e/c_h = 0.35`, `-28°/+20°`), resized rudder (`eta 0.10–0.95`, `c_r/c_v = 0.40`, `±30°`), and baseline ailerons (`eta 0.65–0.95`, `c_a/c = 0.25`, `±20°`).
- **Protected paths (read-only):** `data/task12/ledger_r2.yaml`, `data/task12/o1_su2_polar_validation.yaml`, `data/task12/pd_r2_closure_rulings.yaml`, `runs/t12_o1_val/`, `runs/task12/pd/`.

## Goals
1. **Unified Post-PD-43 Parametric CAD Export (`prelim/r2_master_cad_vsp.py`):**
   - Build the single unified OpenVSP 3.57.1 airframe containing all PD-40 through PD-43 geometry updates (closed fuselage through spinner tip, `+2.0°` dihedral and `2.5°` washout wing with aileron `SS_CONTROL`, horizontal tail with `0.35` elevator `SS_CONTROL`, `vt_span_p10` vertical tail with `0.40` rudder `SS_CONTROL`, twin forward sponsons, and nose EO/IR turret).
   - Export native `.vsp3`, CAD-interchange **STEP** (`.stp`), and fine-mesh multi-part **STL** (`.stl`) under `runs/task12/r2_risks/master_cad/`.
   - Run OpenVSP `CompGeom` (default & fine mesh) and `ParasiteDrag` (20 kft loiter & sea level) to capture exact wetted areas and drag shifts relative to Gate C `r2`.
2. **Master Baseline Reconciliation (`prelim/r2_master_cad.py`):**
   - Reconcile combined mass & balance (`+3.41 + 5.01 = +8.42 lb` empty-weight delta) under both **fixed-MTOW** (`3,382.5 lb`, fuel `931.4 lb`) and **fixed-fuel** (`3,390.9 lb`, fuel `939.8 lb`) accounting, reporting CG travel, static margin, payload-off ballast (`EP-9`), `CD0`, and mission loiter endurance (`>= 8.0 h` check).
   - Re-verify 3D clearances directly on the post-PD-43 STL: 16,380-ray Möller–Trumbore lower-hemisphere EO/IR turret optical occlusion, wing-to-sponson vertical clearance gain from `+2.0°` dihedral, wingtip ground clearance at `10°` crosswind bank, tail-to-propeller clearance, and rotation propeller clearance.
3. **Publication-Grade Renderings & Interactive 3D Viewer:**
   - Render a dimensioned 4-panel orthographic CAD drawing (`cad_orthographic_3view.png`) and a 4-angle shaded 3D studio render (`cad_3d_beauty_renders.png`) directly from the real OpenVSP STL triangles, with JSON sidecars and zero hand-typed numbers in `docs/validation/2027-01-01_task12_r2_master_cad.md`.
   - Deliver an updated interactive 3D HTML viewer artifact (`task12_r2_pd43_design.html`) showcasing all PD-41/PD-42/PD-43 geometry and reconciled specifications.
4. **Tests & Review:**
   - Add `tests/task12_pd/test_r2_master_cad.py` covering exported `.vsp3`/`.stp`/`.stl` integrity, mass/CG/endurance reconciliation, turret occlusion, report byte-for-byte reproducibility, `--reuse-cad` standalone rebuild, and protected-path invariance; verify `ruff check .` and `pytest`.
