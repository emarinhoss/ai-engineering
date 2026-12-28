# Spec 003 Review: `003-task12-r2-closure`

**Status:** Complete & Verified
**Date:** 2026-12-27
**Base Commit:** `6834f17b6d`

## 1. Deliverables Audited

| Artifact | Purpose | Status |
|---|---|---|
| `prelim/r2_checks.py` | Parameterized `--root`/`set_root` + `--allow-dirty` + sized-ledger `changed_entries`; exercised all 6 real `r2_checks` commands on converged `r2` | Verified |
| `prelim/p8_envelope.py`, `prelim/p9_study.py` | Fixed latent `EP-9` crash when `lowest_altitude_limited_below_V_C_ft is None` (lighter `r2` stays >= $V_C$ at all altitudes) + optional `allow_dirty=False` | Verified |
| `prelim/r2_ellipsoid_closure.py` | Full iterative PD-26 loft-converged sizing (`passes`), Gate B + P3–P8 + robustness + `r2_checks` (`checks`), and report generator (`report`) | Verified |
| `runs/task12/pd/2026-12-27/r2_closure/` | Passes 1–3, `reruns`, `p8_r2`, `checks`, `robustness`, `clearance`, `stability`, `built`, `gatea`, `compliance_matrix`, `summary`, `manifest.yaml` | Verified |
| `docs/validation/2026-12-27_task12_r2_closure.md` | Validation report rendered strictly from recorded JSON files (byte-for-byte reproducible) | Verified |
| `tests/task12_pd/test_r2_closure.py` | Unit & record-consistency tests (authored by `flash` subagent) | Verified |

## 2. Key Quantitative Results (Verbatim from Recorded JSONs)

- **Converged real-450-shp `r2` (`W/S = 13, A = 7`, RR M250-B17F as-is, zero physical bands narrowed):**
  - Converged in **3 PD-26 passes**: `W0 = 3382.5 lb`, `We = 1942.6 lb`, `fuel = 939.8 lb`, `L_sized = 8.6594 h`, `span = 42.68 ft`, `V_C = 110 kt EAS`, `inputs_unchanged = True`, `padded_ok = True` (**307.5 lb lighter** and **4.98 ft shorter span** than `r1`).
- **Robustness & NR-13:**
  - Ruled `ellipsoid_r_3`: `R5 = 1.0449` (lower bracket of `h_tol = 0.01` around `1.05`; `hours at h=1` = `3.709 h`), `cliff = 1.3867`, `R7 = 1.7383` -> **Gate B PASS**.
  - Cross-checks: `budgeted_gamma_8` (`R5 = 1.1914`, `R7 = 1.7871`), `budgeted_gamma_5` (`R5 = 1.5625`, `R7 = 1.9238`), `ellipsoid_r_2` (`R5 = 1.4551`, `R7 = 1.9531`) -> all **PASS**.
  - NR-13 step-doubling: `+0.0285%` (`cruise_and_loiter`) and `+0.0282%` (`cruise_loiter_and_climb`), both well below the `0.5%` limit.
- **Preliminary Design & Gate C Verifications:**
  - Stage 1 compliance: `0` failed of `30` rows; V-n worst error `1.204e-7`; Stage 3 perf `0` failed of `22` rows.
  - P3 Gates G1–G6 & G9: all **pass**; Gate 4 refined main-gear clearance `1.0182 in >= 1.0 in`.
  - P4: overturn `62.90 deg <= 63 deg` (**pass**); tipback `15.00 deg`; static margin with `(3.7)` = `0.0985 / 0.1015 MAC` (and `0.0908 / 0.0938 MAC` with `(3.7)+(3.10)` sensitivity — both inside `[0.05, 0.15]`).
  - P5 loads: rows 1–3 **pass**; P7 spar: `51.32 lb` (`13.6%` of wing weight), rows 1–4 **pass**; P8 envelope protection: **8/8 pass**.
  - Compliance matrix: **50 rows (`36 pass, 13 not tested, 1 not run on r2, 0 failed`)**.
  - P9 Acceptance: **1 pass, 2 pass, 3 tabulated, 4 pass**.

## 3. Defects Caught & Fixed During Real-Record Execution
1. **`prelim/p8_envelope.py` EP-9 `TypeError`:** `lowest_altitude_limited_below_V_C_ft` is `None` on the lighter `r2` because no altitude drops below $V_C$; guarded cleanly without altering existing `r0`/`r1` behavior.
2. **`prelim/r2_checks.py` draft activation:** Added `--root` / `set_root` + `changed_entries(ledger_path)` ignoring sizing outputs (`loiter_h`, `vc_placard_*`) so all 6 draft commands ran cleanly on real `r2` records for the first time.

## 4. Open Items Preserved Honestly
- O-1 SU2 CFD polars remain FAIL (Phase 2A fixes & diagnostic batch completed in Spec 004; Phase 2B awaits SU2 compute).
- P3 Gate 8 (OpenVSP) not run in this container.
- Legacy 62-variable $L_\infty$ box fails on `r2` (`R5 = 0.8008`); closure rests on adopting the $L_2$ ellipsoid ($r = 3$) or Bertsimas–Sim ($\Gamma = 8$) ruling.
