# Task 12 O-1 Low-Reynolds Relative Re-Scaling SU2 SST Sweep (PD-39)

- **Generated:** `2026-12-31T02:38:40Z`
- **Solver recipe:** Spec 004 Phase 2C steady 2D SU2 v8.2.0 Menter SST (`V2003m`, `MUSCL_TURB = YES`, `CFL_ADAPT_PARAM = (0.7, 1.15, 10.0, 100.0)`, `LINEAR_SOLVER_ITER = 40`, medium mesh)
- **PD-39 governance status:** Frozen `data/task12/o1_su2_polar_validation.yaml` tolerances untouched; 2026-12-02 absolute O-1 validation gate remains **FAIL**. Steady 2D SU2 SST is scoped strictly to attached linear polars/moments and relative Reynolds-number scaling anchored to NACA Report 824.
- **Records:** `runs/t12_o1_lowre/summary.json` (Re 3.0M & 1.8M) + `runs/t12_o1_diag_v2/` (Re 6.0M Phase 2C)

---

## 1. Executive Summary

1. **Attached linear polars & moments verified across Re (`6.0M → 3.0M → 1.8M`):** Lift-curve slope (`0°–8°` fit) stays tightly aligned with NACA Report 824 (`0.1022`, `0.0999`, `0.0980 /deg` vs NACA Set 1 `0.1019` / Set 2 `0.0970 /deg`), and quarter-chord moment `C_m,c/4` stays within `0.0099` of NACA 824 (`-0.0860`, `-0.0833`, `-0.0812` vs `-0.0901` / `-0.0911`).
2. **Relative scaling anchor (`6.0M → 3.0M`) vs NACA Report 824:** Raw steady 2D SU2 SST drops from `1.7475` (`6.0M`) to `1.6625` (`3.0M`), a relative shift of **`-0.0851`** (`0.9513×`) compared with NACA Report 824's measured **`-0.1521`** (`0.9031×`; difference `+0.0670`).
3. **Low-Reynolds wing-tip stall prediction (`Re = 1.8M`, r2 20 kft tip stall `1.77M`):** Raw SU2 SST shifts by **`-0.0671`** (`0.9596×`) from `3.0M` to `1.8M`. Anchored to NACA Report 824 Set 1 (`1.4178` at `3.0M`), NACA 4415 section $C_{l,\max}$ at `Re = 1.8M` is predicted at **`1.3506`** (additive anchor), **`1.3605`** (ratio anchor), **`1.2977`** (6M→3M slope-calibrated anchor), and `1.3057` (pure NACA log-Re extrapolation).
4. **Impact on Task 12 r2:** At r2's 20,000 ft stall condition, the mean aerodynamic chord sits at `Re = 2.99M` (directly covered by NACA Report 824 Set 1, `1.4178`, matching `ledger_r2.yaml` `airfoil_cl_max = 1.4178`), while the wing tip drops to `Re = 1.77M`. **All four NACA-anchored predictions** (`1.351` additive, `1.361` ratio, `1.298` slope-calibrated, `1.306` log-Re) remain **inside** the r2 ledger uncertainty band **`[1.23, 1.61]`**. Even so, the steeper calibrated / log-Re tip drop (`-0.120` / `-0.112` below `3.0M`) motivates modest outboard washout (`2°–3°`) or inboard stall strips in detailed wing lofting so stall initiates cleanly at the root.

![Low-Re polars and relative Re scaling](figures/2026-12-30_task12_o1_lowre/lowre_scaling.png)

---

## 2. Polar Summary Across Reynolds Numbers (NACA 4415, Medium Mesh)

| Reynolds | Source | Exit-0 / O-1 Kept | Slope `0–4°` (/deg) | Slope `0–8°` (/deg) | $C_l(0°)$ | $C_{m,c/4}$ (`0–4°`) | $C_d(0°)$ | Raw $C_{l,\max}$ @ $\alpha$ | Turned over? | Worst $y^+_{\max}$ |
|---|---|---|---:|---:|---:|---:|---:|---|---|---:|
| `6.0M (Phase 2C)` | SU2 SST v2 | `8/8` (`6` kept) | `0.1057` | `0.1022` | `0.4194` | `-0.0860` | `0.00791` | **`1.7475`** @ `16°` | `yes` | `1.664` |
| `3.0M (r2 MAC)` | SU2 SST v2 | `7/7` (`5` kept) | `0.1040` | `0.0999` | `0.4090` | `-0.0833` | `0.00884` | **`1.6625`** @ `16°` | `yes` | `1.584` |
| `1.8M (r2 tip)` | SU2 SST v2 | `7/7` (`3` kept) | `0.1027` | `0.0980` | `0.3992` | `-0.0812` | `0.01003` | **`1.5953`** @ `16°` | `yes` | `1.462` |
| `6.0M (Set 2)` | NACA 824 smooth | ref | `0.0970` | — | `0.4374` | `-0.0901` | `0.00662` (min) | **`1.5699`** @ `14.3°` | `yes` | — |
| `3.0M (Set 1)` | NACA 824 smooth | ref | `0.1019` | — | `0.4310` | `-0.0911` | `0.00741` (min) | **`1.4178`** @ `12.1°` | `yes` | — |

---

## 3. Case-by-Case Low-Reynolds Sweep Results (`runs/t12_o1_lowre/`)

| Re | Case ID | $\alpha$ (deg) | O-1 State | Iters | $C_l$ | $C_d$ | $C_{m,c/4}$ (nose-up) | `cd_drift_%` | $y^+_{\max}$ | Wall (s) |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| `3.0M` | `airfoil2d-a8fb2276f8` | `0` | `kept` | `3680/8000` | `0.4090` | `0.00884` | `-0.0856` | `0.2830` | `0.692` | `1402.8` |
| `3.0M` | `airfoil2d-a6cff138b3` | `4` | `kept` | `8000/8000` | `0.8250` | `0.01147` | `-0.0811` | `0.1746` | `0.825` | `3025.5` |
| `3.0M` | `airfoil2d-7d78251949` | `8` | `kept` | `4207/8000` | `1.2081` | `0.01594` | `-0.0735` | `0.2994` | `1.044` | `1770.1` |
| `3.0M` | `airfoil2d-071fedbdbb` | `12` | `kept` | `9321/10000` | `1.5132` | `0.02444` | `-0.0601` | `0.2873` | `1.314` | `3580.9` |
| `3.0M` | `airfoil2d-8ce6e4346d` | `14` | `kept` | `5482/10000` | `1.6199` | `0.03196` | `-0.0524` | `0.4766` | `1.441` | `2243.3` |
| `3.0M` | `airfoil2d-4c51ac0d76` | `16` | `budget_capped` | `10000/10000` | `1.6625` | `0.04488` | `-0.0449` | `0.3415` | `1.533` | `3779.3` |
| `3.0M` | `airfoil2d-f804dda2f6` | `18` | `budget_capped` | `10000/10000` | `1.6313` | `0.06649` | `-0.0419` | `0.2958` | `1.584` | `3734.2` |
| `1.8M` | `airfoil2d-5f83984f67` | `0` | `kept` | `8000/8000` | `0.3992` | `0.01003` | `-0.0838` | `0.0511` | `0.747` | `3320.8` |
| `1.8M` | `airfoil2d-d823087a9d` | `4` | `budget_capped` | `8000/8000` | `0.8099` | `0.01268` | `-0.0786` | `0.2315` | `0.826` | `3292.9` |
| `1.8M` | `airfoil2d-0209ad92d1` | `8` | `kept` | `8000/8000` | `1.1829` | `0.01760` | `-0.0701` | `0.1869` | `1.035` | `3356.8` |
| `1.8M` | `airfoil2d-12ea114d29` | `12` | `kept` | `7016/10000` | `1.4742` | `0.02713` | `-0.0566` | `0.2341` | `1.242` | `2844.6` |
| `1.8M` | `airfoil2d-f09ebb5eb0` | `14` | `budget_capped` | `10000/10000` | `1.5647` | `0.03611` | `-0.0491` | `0.2167` | `1.318` | `4106.6` |
| `1.8M` | `airfoil2d-ea6e7bd1c4` | `16` | `budget_capped` | `10000/10000` | `1.5953` | `0.05092` | `-0.0432` | `0.3378` | `1.418` | `3850.4` |
| `1.8M` | `airfoil2d-445216dc65` | `18` | `budget_capped` | `10000/10000` | `1.5476` | `0.07565` | `-0.0425` | `0.3071` | `1.462` | `3951.1` |

---

## 4. Relative Reynolds-Number Scaling & Honest Limitations (PD-39)

| Anchor / Extrapolation Route | $\Delta C_{l,\max}(6\text{M} \to 3\text{M})$ | $\Delta C_{l,\max}(3\text{M} \to 1.8\text{M})$ | Predicted $C_{l,\max}(1.8\text{M})$ | Inside r2 Band `[1.23, 1.61]`? |
|---|---:|---:|---:|---|
| Raw steady 2D SU2 SST (unanchored, FAILS O-1 absolute gate) | `-0.0851` | `-0.0671` | `1.5953` | n/a (unanchored) |
| NACA 824 Set 1 + SU2 additive shift | `-0.1521` (exp) | `-0.0671` (SU2) | **`1.3506`** | `yes` |
| NACA 824 Set 1 × SU2 ratio | `0.9031×` (exp) | `0.9596×` (SU2) | **`1.3605`** | `yes` |
| NACA 824 Set 1 + 6M→3M slope-calibrated SU2 shift | `-0.1521` (matched) | `-0.1200` (cal) | **`1.2977`** | `yes` |
| Pure NACA 824 log-Re extrapolation (no CFD) | `-0.1521` (exp) | `-0.1121` (log) | `1.3057` | `yes` |

- **Honest limitation (PD-39):** Fully turbulent steady 2D RANS (`transition = NONE`) omits laminar-separation-bubble formation and natural boundary-layer transition, which typically steepen the real experimental $C_{l,\max}(\text{Re})$ drop below `3M` relative to fully turbulent RANS. Accordingly, the uncalibrated SU2 additive/ratio shifts represent an optimistic upper bound on low-Re retention, while the `6M → 3M` slope-calibrated anchor and NACA log-Re extrapolation provide the conservative lower bound for outboard wing stall detailing. Absolute stall on r2 remains anchored to NACA Report 824 and `ledger_r2.yaml` per PD-39.
