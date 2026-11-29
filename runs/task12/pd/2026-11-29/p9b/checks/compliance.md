# Task 12: Stage 1 compliance table of the design record (ruling B-7)

Design `runs/task12/pd/2026-11-29/p9b/pass3/r1/design_pusher.json` (sha256 4a8cd75f8f0a), ledger copy `runs/task12/pd/2026-11-29/p9b/pass3/r1/ledger.yaml`. Record `runs/task12/pd/2026-11-29/p9b/checks/compliance.json`; commit d101315, git_dirty False. Command: `python -m measurement.stage1_compliance --design runs/task12/pd/2026-11-29/p9b/pass3/r1/design_pusher.json --out runs/task12/pd/2026-11-29/p9b/checks/compliance.json --report runs/task12/pd/2026-11-29/p9b/checks/compliance.md`.

The table is `conceptual/stage1.py` `compliance()`, the function behind every Stage 1 table, applied to the design rebuilt through Stage 1's own path from the record (not re-sized). The rebuild reproduces the record:

| Quantity | Record | Rebuilt | Relative difference |
|---|---|---|---|
| W0_lb | 3689.9776 | 3689.9666 | -3.0e-06 |
| We_lb | 2095.7691 | 2095.7646 | -2.2e-06 |
| fuel_lb | 1094.2064 | 1094.2042 | -2.0e-06 |
| bhp_sl | 450 | 450 | 0.0e+00 |
| ht_volume_scale | 1.6230315 | 1.6230314 | -7.5e-08 |
| n_gust | 3.4457946 | 3.4457954 | 2.5e-07 |
| n_negative_gust | -1.4457946 | -1.4457954 | 5.9e-07 |
| performance.takeoff_ft | 751.29717 | 751.29596 | -1.6e-06 |
| performance.landing_ft | 1359.65 | 1359.65 | -1.5e-09 |
| performance.roc_sl_fpm | 2232.3061 | 2232.3143 | 3.7e-06 |
| performance.service_ceiling_ft | 30183.67 | 30183.719 | 1.6e-06 |
| performance.V_stall_clean_kt | 54.85608 | 54.85608 | 0.0e+00 |

Tolerance 0.0001. Verdicts: 19 pass, 0 fail, 11 not tested (by construction, notes and flags the function does not test numerically).

| # | Requirement | Units | Value | Limit | Rule | Verdict |
|---|---|---|---|---|---|---|
| 1 | R1/R2 single turboprop, one engine | - | RR_M250_B17F |  | by construction | not tested |
| 2 | R4 payload | lb | 500 | 500 | by construction | not tested |
| 3 | R5 mission 200 nm + 10.8125 h + 200 nm | fuel lb | 1094 | 1094 | sized to it | not tested |
| 4 | R6 note: no starting (relight) envelope in our sources for this engine; an in-flight relight is not assessed (the TP100's envelope is not reused) | ft |  | 20,000 | note | not tested |
| 5 | R6 mission altitude 20,000 ft: no maximum operating altitude in our sources for this engine (not checked, none invented) | ft | 20,000 |  | note | not tested |
| 6 | R7 take-off over 50 ft | ft | 751.3 | 2500 | <= | pass |
| 7 | R7 landing over 50 ft | ft | 1360 | 2500 | <= | pass |
| 8 | R7 clean stall at W0, sea level | kt | 54.86 | 70 | <= | pass |
| 9 | R8 retractable tricycle gear | - | yes |  | by construction | not tested |
| 10 | R9 positive limit load (manoeuvre or gust, both weights) | - | 3.8 | 3.8 | >= | pass |
| 11 | R9 negative gust within the negative limit, with the round-4 margin | - | -1.446 | -1.7 | >= | pass |
| 12 | R10 6 % reserve and trapped fuel | - | 1.06 | 1.06 | by construction | not tested |
| 13 | R12 sea-level rate of climb | ft/min | 2232 | 1000 | >= | pass |
| 14 | R12 service ceiling (last altitude with 100 ft/min), with the round-4 margin | ft | 30,184 | 23,500 | ceiling | pass |
| 15 | R13 static margin, full fuel | MAC | 0.1093 | 0.05-0.15 | in band | pass |
| 16 | R13 static margin, empty fuel | MAC | 0.09073 | 0.05-0.15 | in band | pass |
| 17 | R14 no crew items in the weights | - | yes |  | by construction | not tested |
| 18 | R15 flight avionics 60 lb uninstalled | lb | 60 | 60 | by construction | not tested |
| 19 | R18 V_C placard covers the fastest cruise sub-step with 10 % margin (study margin) | kt EAS | 107.2 | 110 | <= | pass |
| 20 | R17 every mission sub-step at or above 1.3 V_stall (enforced in the speed choice) | - | yes |  | by construction | not tested |
| 21 | R19 both transit legs flown against a 25 kt headwind (air distance V/(V - V_w)) | kt | 25 | 25 | by construction | not tested |
| 22 | R16 sustained 30 deg bank at loiter (power) | hp | 247.3 | 450 | <= | pass |
| 23 | engine power meets every requirement (achieved margin 36.5%) | hp | 285.8 | 450 | <= | pass |
| 24 | fuel fits integral wing tanks | ft^3 | 21.83 | 73.49 | <= | pass |
| 25 | nose-wheel load, full fuel (p. 232-233; optimum 0.08-0.15) | - | 0.1549 | 0.05-0.20 | nose | pass |
| 26 | nose-wheel load, empty fuel | - | 0.1467 | 0.05-0.20 | nose | pass |
| 27 | main gear stows: sponsons at the 63 deg overturn track (p. 232; ruling round 3) | ft | 4.921 |  | stow | pass |
| 28 | propeller clearance at rotation (p. 222) | in | 16.61 | 8.95 | >= | pass |
| 29 | trim within tail CL limit, all mission legs | - | yes |  | flag | pass |
| 30 | nose rotation at 0.8 V_TO (p. 432-433), tail download | tail CL | 0.9316 | 1 | <= | pass |

Failed rows: none.

Limits are the record's ledger values with their Gate A margins (negative gust -1.8 plus 0.1 g, ceiling +500 ft, power margin 0). The R9 positive row compares n_limit, which Stage 1 sets to the larger of 3.8 and the gust load factor; the gust value itself is in the V-n check of the same design. Row 25 passes the 5-20 % limits but its value 0.1549 is above the 0.08-0.15 optimum named in its label. The Gate A items A1 to A12 are not re-checked here (a review task).
