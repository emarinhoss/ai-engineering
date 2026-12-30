# Spec 007 Tasks

- [x] **T0 (Item 5 — Housekeeping):** Delete 15-min check-in cron trigger and kill 4 idle subagents.
- [x] **T1 (Environment):** Install OpenVSP 3.57.1 (.deb) and wire its Python 3.12 API into `.venv`.
- [x] **T2 (Part A — VSPAERO driver & diagnostics):** Implement `prelim/r2_cnbeta_vspaero.py`; diagnose wing-sponson intersection singularity (`sponson_dz_ft = -0.25 ft`) and open aft fuselage bulkhead artifact (`close_fuselage = True` through spinner tip).
- [x] **T3 (Part A — Full L1+L2 matrix & sizing report):** Run `prelim/r2_cnbeta.py` across buildup, mesh refinement (L1/L2), alpha sweep, and 5 tail/ventral sizing candidates; generate `cnbeta_vspaero.json`, figures, and `docs/validation/2026-12-30_task12_r2_cnbeta_sizing.md`.
- [x] **T4 (Part B — Carried risks module):** Implement and run `prelim/r2_carried_risks.py` covering PD-35 (CS-23 gust weight cost on r2), PD-14 (P3 Gate 8 OpenVSP CompGeom + diagnosis on r2), PD-32 (`CD0` independent second routes via OpenVSP `ParasiteDrag` + Hoerner/Torenbeek), and O-3/P6 (propeller audit + r2 sensitivity); generate `carried_risks.json`, figure, and `docs/validation/2026-12-30_task12_r2_carried_risks.md`.
- [x] **T5 (Tests):** Delegate unit tests (`tests/task12_pd/test_r2_cnbeta.py` and `tests/task12_pd/test_r2_carried_risks.py`) to a `flash` subagent; verify all new and existing `tests/task12_pd/` tests + `ruff check .` pass.
- [x] **T6 (Documentation & Handoff):** Write `specs/007-task12-r2-cnbeta-and-carried-risks/review.md` and update `handoff.md`; do NOT commit until user asks.
