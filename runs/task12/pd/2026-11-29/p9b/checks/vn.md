# Task 12: V-n check of the design record (ruling B-4)

Record: `runs/task12/pd/2026-11-29/p9b/checks/vn.json`; design `runs/task12/pd/2026-11-29/p9b/pass3/r1/design_pusher.json` (sha256 4a8cd75f8f0a); commit d101315, git_dirty False. Command: `python -m measurement.vn_check --design runs/task12/pd/2026-11-29/p9b/pass3/r1/design_pusher.json --out runs/task12/pd/2026-11-29/p9b/checks/vn.json --report runs/task12/pd/2026-11-29/p9b/checks/vn.md`.

Stage 1's own loads code (`conceptual/raymer_loads.py`), the design rebuilt from its record, not re-sized. W0 3690.0 lb, fuel 1094.2 lb, W/S 13, clean CL_max 1.27599.

## Speeds and limits

- V_C 110.0 kt EAS, V_D 165.0 kt EAS (1.5 V_C), corner speed 106.9 kt EAS.
- Level top speed: 188.6 kt EAS at sea level, 123.2 kt EAS at 20,000 ft.
- Limits (ledger): positive 3.8; negative -1.8 with a 0.1 g margin, so the negative gust must stay at or above -1.7.

Reproduction of the record: at V_C and V_D the check reproduces the record's `vn` and `gusts` entries; worst relative difference 1.3e-07 (test `tests/task12/test_vn_check.py`, limit 1e-5).

## Load factors

Gust load factor with the lift slope at the speed's own Mach number (the value the structure was sized with, the record's `gusts`); the record's `vn` entries use the slope at the sizing Mach and differ slightly (both are in the record). U_de 30 ft/s up to V_C, falling to 15 ft/s at V_D and 15 ft/s above (Raymer p. 339). Manoeuvre: aerodynamic limit q CL_max/(W/S), capped at the structural limit 3.8. The last two columns are a sensitivity, not the rule: U_de held at 30 ft/s at every speed.

| Altitude | Speed | V EAS (kt) | U_de (ft/s) | Weight | n gust + | n gust - | n manoeuvre (aero) | n manoeuvre (capped) | exceeds | n gust + (U_de 30) | n gust - (U_de 30) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| sea_level | V_C | 110.0 | 30.0 | takeoff | 2.564 | -0.564 | 4.021 | 3.800 | no | 2.564 | -0.564 |
| sea_level | V_C | 110.0 | 30.0 | zero_fuel | 2.945 | -0.945 | 5.716 | 3.800 | no | 2.945 | -0.945 |
| sea_level | V_D | 165.0 | 15.0 | takeoff | 2.184 | -0.184 | 9.047 | 3.800 | no | 3.368 | -1.368 |
| sea_level | V_D | 165.0 | 15.0 | zero_fuel | 2.471 | -0.471 | 12.861 | 3.800 | no | 3.941 | -1.941 |
| sea_level | level_top_speed | 188.6 | 15.0 | takeoff | 2.360 | -0.360 | 11.820 | 3.800 | no | 3.721 | -1.721 |
| sea_level | level_top_speed | 188.6 | 15.0 | zero_fuel | 2.688 | -0.688 | 16.803 | 3.800 | no | 4.377 | -2.377 |
| mission_altitude | V_C | 110.0 | 30.0 | takeoff | 2.878 | -0.878 | 4.021 | 3.800 | no | 2.878 | -0.878 |
| mission_altitude | V_C | 110.0 | 30.0 | zero_fuel | 3.446 | -1.446 | 5.716 | 3.800 | no | 3.446 | -1.446 |
| mission_altitude | V_D | 165.0 | 15.0 | takeoff | 2.444 | -0.444 | 9.047 | 3.800 | no | 3.888 | -1.888 |
| mission_altitude | V_D | 165.0 | 15.0 | zero_fuel | 2.876 | -0.876 | 12.861 | 3.800 | no | 4.752 | -2.752 |
| mission_altitude | level_top_speed | 123.2 | 26.4 | takeoff | 2.860 | -0.860 | 5.044 | 3.800 | no | 3.114 | -1.114 |
| mission_altitude | level_top_speed | 123.2 | 26.4 | zero_fuel | 3.421 | -1.421 | 7.170 | 3.800 | no | 3.752 | -1.752 |

## Result

Points that exceed a limit under the design gust rule: none (every gust load factor above is inside +3.8 and the negative limit with margin).

Points that would exceed a limit if U_de stayed at 30 ft/s at every speed (sensitivity, not the rule; positive / negative): sea_level, V_D, zero_fuel_weight (3.941 / -1.941); sea_level, level_top_speed, takeoff_weight (3.721 / -1.721); sea_level, level_top_speed, zero_fuel_weight (4.377 / -2.377); mission_altitude, V_D, takeoff_weight (3.888 / -1.888); mission_altitude, V_D, zero_fuel_weight (4.752 / -2.752); mission_altitude, level_top_speed, zero_fuel_weight (3.752 / -1.752).

The structure is sized at V_C 110 kt EAS (the per-design rule, ruling B-4) and V_D 165 kt EAS. The sea-level level top speed (188.6 kt EAS) is above V_D: the structure is not cleared to it. Envelope protection (the autopilot holding the aircraft at or below V_C, and below V_D at sea level) is a preliminary-design requirement per ruling B-4. No negative manoeuvre load factor is computed: the record has no negative CL_max.
