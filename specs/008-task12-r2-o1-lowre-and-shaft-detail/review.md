# Spec 008 Review — Task 12 r2 Detailed Pusher Drive-Shaft Design (PD-33) & O-1 Low-Re SU2 SST Sweep (PD-39)

- **Date:** 2026-12-30 / 2026-12-31 UTC
- **Spec:** `specs/008-task12-r2-o1-lowre-and-shaft-detail/spec.md`
- **Status:** Complete (all computational & test deliverables verified; awaiting owner commit approval)

## 1. Part A — Detailed Pusher Drive-Shaft Mechanical Design (PD-33)

- **Code & outputs:** `prelim/r2_shaft_detail.py`, `runs/task12/r2_risks/shaft_detail/shaft_detail.json`, `docs/validation/2026-12-30_task12_r2_shaft_detail.md`, `docs/validation/figures/2026-12-30_task12_r2_shaft_detail/{campbell_and_whirl,assembly_and_loads}.{png,json}`, `tests/task12_pd/test_r2_shaft_detail.py` (`14 passed`).
- **Key verified results (`RR_M250_B17F`, `450 shp`, `2,030 rpm`, `3.781 ft` full span):**
  - **Recommended baseline:** `7075_t6_aluminum` (`2.50 × 0.095 in` tube, `3.29 lb` bare tube) with forward zero-backlash stainless disc-pack coupling (`k_c = 4.0e+05 in·lb/rad`, `17,500` cont / `35,000 in·lb` peak vs `31,435 in·lb` ultimate), forward floating `6011` radial bearing, and aft back-to-back `7211-B` DB angular-contact thrust pair in a machined 7075-T6 bulkhead housing.
  - **Detailed BOM vs PD-21:** `15.53 lb` (`7075_t6_aluminum`), `14.77 lb` (`cfrp_hybrid_table14_4`), `20.24 lb` (`4130_chromoly_steel`) — all inside PD-21's `[4.21, 21.04 lb]` uncertainty band (`10.52 lb` nominal).
  - **Coupled dynamics:** 3-DOF torsional `f_t1 = 24.79 Hz` (`26.7%` below 1P `33.83 Hz`, `75.6%` below 3P `101.50 Hz`, 1P crossing during ground start-up at `1,487 rpm`). Coupled 12-element Euler-Bernoulli FEM lateral forward whirl (with finite bearing stiffness + propeller gyroscopic stiffening): `10,204 rpm` (`5.03×` operating speed). CFRP's stiffer polar section raises `f_t1` to `28.19 Hz` (`16.7%` from 1P, requiring a softer coupling), reinforcing 7075-T6 as the clean baseline.
  - **Bearings & tail-cone:** Aft `7211-B` DB achieves `L10h = 287,874 h` (mission) and `27,036 h` (100% SL climb), ISO 76 static `s_0 = 8.85` under `5.7g + 2,218 lb + 4,335 in·lb` gyroscopic load; forward `6011` `s_0 = 56.56`. Composite tail-cone skin (`0.060 in` nominal at `x = 29.0 ft`) has torsional shear SF `56.8` and combined axial/bending SF `31.1`.
- **Remaining hardware/supplier items:** Exact M250-B17F gearbox output spline/flange drawing, supplier `J_eng` and `J_prop`, and ground torsional tap test prior to first flight.

## 2. Part B — O-1 Low-Reynolds Relative Re-Scaling SU2 SST Sweep (PD-39)

- **Code & outputs:** `analysis/task12_o1_lowre_sweep.py`, `runs/t12_o1_lowre/{DONE.json,summary.json,batch.json,run.log}` (14 archived cases), `docs/validation/figures/2026-12-30_task12_o1_lowre/lowre_scaling.{png,json}`, `docs/validation/2026-12-30_task12_o1_lowre_sweep.md`, `tests/task12_pd/test_o1_lowre_sweep.py`.
- **PD-39 governance preserved:** `data/task12/o1_su2_polar_validation.yaml`, `runs/t12_o1_val/`, and `runs/task12/pd/` strictly untouched; 2026-12-02 absolute O-1 gate remains **FAIL**.
- **Key verified results (`14/14` exit-0, `0` timeouts, `14/14` wall `y+` populated with worst `y+_max = 1.584`, clean stall turnover on all 3 Re):**
  - **Attached linear polars & moments (`6.0M → 3.0M → 1.8M`):** `0–8°` lift-curve slope `0.1022 / 0.0999 / 0.0980 /deg` (vs NACA 824 `0.0970 / 0.1019 /deg`); `C_m,c/4` `-0.0860 / -0.0833 / -0.0812` (within `0.0099` of NACA 824 `-0.0901 / -0.0911`); `C_d(0°)` monotonically increases `0.00791 → 0.00884 → 0.01003`.
  - **Relative `6.0M → 3.0M` anchor vs NACA Report 824:** Raw SU2 SST shifts `-0.0851` (`1.7475 → 1.6625`, `0.9513×`) vs NACA 824's measured `-0.1521` (`1.5699 → 1.4178`, `0.9031×`) — steady fully turbulent RANS under-predicts the experimental Re-sensitivity slope because it omits transition / laminar separation bubbles.
  - **Low-Re wing-tip stall prediction (`Re = 1.8M`, r2 20 kft tip `1.77M`):** Raw SU2 shifts `-0.0671` (`0.9596×`) from `3.0M` to `1.8M`. Anchored to NACA 824 Set 1 (`1.4178`): **`1.3506`** (additive), **`1.3605`** (ratio), **`1.2977`** (6M→3M slope-calibrated), and `1.3057` (pure NACA log-Re extrapolation). **All four routes remain inside r2's `ledger_r2.yaml` band `[1.23, 1.61]`** (`[1.2287, 1.6068]`), while the steeper calibrated / log-Re tip drop (`-0.120` / `-0.112` below `3.0M`) motivates `2°–3°` outboard washout or inboard stall strips in detailed wing lofting.

## 3. Owner Rulings Recorded (PD-42, 2026-12-31)

Logged in `docs/specs/00_decisions.md` and `data/task12/pd_r2_detailed_design_rulings.yaml`:
- **O-2 / PD-35 (closed):** Keep STANAG 4671 ruled gusts (`30/15 fps`, peak `3.33 g`); `r2` stays at `3,382.5 lb` with no structural re-size (declining civil CS-23 `+241.8 lb`).
- **PD-33 (closed analytically):** Adopt `7075-T6` aluminum drive-shaft baseline (`15.53 lb` BOM, `26.7%` 1P margin) with mandatory bench/ground torsional tap-test gate before first flight.
- **O-1 / PD-39 (closed computationally):** Specify `2°–3°` outboard washout in detailed wing lofting; frozen absolute O-1 gate stays `FAIL`.
- **O-3 (vendor RFQ gate):** Carry strictly as a procurement/RFQ gate (supplier propeller map, M250-B17F engine deck, gearbox spline/inertia drawings) prior to PDR/CDR freeze.

## 4. Verification Summary

- Zero hand-typed numbers in both generated reports (verified by byte-for-byte `render_report()` tests).
- Protected historical paths (`data/task12/ledger_r2.yaml`, `data/task12/o1_su2_polar_validation.yaml`, `runs/t12_o1_val/`, `runs/task12/pd/`) strictly untouched.
- `.venv/bin/ruff check .`: All checks passed.
- `.venv/bin/pytest` across all 11 Task 12 suites (`test_r2_shaft_detail.py`, `test_o1_lowre_sweep.py`, `test_r2_cnbeta.py`, `test_r2_carried_risks.py`, `test_r2_risk_checks.py`, `test_r2_report.py`, `test_p10_report.py`, `test_r2_record.py`, `test_r2_closure.py`, `test_gatec_actions.py`, `test_gate_close_out.py`): `140 passed`.
