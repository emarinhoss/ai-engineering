# Task Breakdown: `002-task12-decision-study`

- [x] T201 [main] Fix GitHub Actions CI (`fetch-depth: 0`, `-n 1` on `core` shard) in `.github/workflows/ci.yml`.
- [x] T202 [main] Implement `prelim/task12_decision_study.py` (`r1-sets`, `resize-450`, `surrogate-box`, `report`, `all`) using `measurement/info_gap_sets.py`, `prelim/surrogate_sizing.py`, and `prelim/design_state.py`.
- [x] T203 [main] Execute recorded Question 1 (`r1-sets`), Question 2 (`resize-450`), and Question 3 (`surrogate-box`) runs writing JSON records and logs to `runs/task12/pd/2026-12-27/decision_study/`.
- [x] T204 [main] Generate `docs/validation/2026-12-27_task12_decision_study.md` purely from the recorded JSON artifacts (zero typed numbers).
- [x] T205 [flash] Write unit & record-consistency tests in `tests/task12_pd/test_decision_study.py` verifying scoring functions, manifest SHA-256 checks, synthetic execution, and exact report-vs-JSON agreement.
- [x] T206 [main] Run `ruff check .`, `pytest` on all new + affected Task 12 tests, write `specs/002-task12-decision-study/review.md`, and mark all tasks complete.
