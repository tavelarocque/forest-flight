# Milestone 24: exploratory checks

Written after the results existed. None of this was pre-registered and none of it is a result of the milestone. Nothing was flown for it: every number comes from `results/wind_monitor/results.jsonl`.

## 1. The files

- 280 distinct cells (pre-registered: 280). Every flight ends in exactly one of success, crash, out of bounds or timeout: yes.
- Test forests start at [28000000], [200] forests per cell.

## 2. Detection latency (mean trip step on tripped flights)

Control rate is 50 Hz (0.02 s per step). Warm-up is 10 steps (0.20 s) plus 5 consecutive steps (0.10 s), so the earliest possible trip is step 14 (0.28 s). Mid-flight flip begins at step 75 (1.50 s) and frozen begins at step 50 (1.00 s).

| Group | Condition | Trip rate (%) | Mean trip step | Mean trip time (s) |
|---|---|---|---|---|
| both, trained on the estimate | calm, imu | 0.0 | none | none |
| both, trained on the estimate | wind 20%, imu | 0.0 | none | none |
| both, trained on the estimate | wind 20%, flipped (-imu) | 99.8 | 15.5 | 0.31 |
| both, trained on the estimate | wind 20%, large bias (+0.30) | 100.0 | 15.0 | 0.30 |
| both, trained on the estimate | wind 20%, mid-flight flip (1.5 s) | 90.5 | 81.0 | 1.62 |
| both, trained on the estimate | wind 20%, frozen (1.0 s) | 76.3 | 112.3 | 2.25 |
| both, trained on the truth | calm, imu | 0.0 | none | none |
| both, trained on the truth | wind 20%, imu | 0.0 | none | none |
| both, trained on the truth | wind 20%, flipped (-imu) | 100.0 | 15.5 | 0.31 |
| both, trained on the truth | wind 20%, large bias (+0.30) | 100.0 | 15.0 | 0.30 |
| both, trained on the truth | wind 20%, mid-flight flip (1.5 s) | 90.0 | 81.0 | 1.62 |
| both, trained on the truth | wind 20%, frozen (1.0 s) | 75.3 | 110.4 | 2.21 |

## 3. Paired policy counts and exact sign-flip checks (1,024 sign patterns)

Each row compares monitored minus unmonitored across the ten policies of a group on the same 200 forests.

| Group | Condition | Diff (SE) | Better / same / worse | Sign patterns as large (of 1,024) |
|---|---|---|---|---|
| both, trained on the estimate | calm, imu | +0.0 (0.0) | 0 / 10 / 0 | 1024 of 1,024 |
| both, trained on the estimate | wind 20%, imu | +0.0 (0.0) | 0 / 10 / 0 | 1024 of 1,024 |
| both, trained on the estimate | wind 20%, flipped (-imu) | +19.1 (1.4) | 10 / 0 / 0 | 2 of 1,024 |
| both, trained on the estimate | wind 20%, large bias (+0.30) | -2.3 (1.7) | 4 / 0 / 6 | 230 of 1,024 |
| both, trained on the estimate | wind 20%, mid-flight flip (1.5 s) | +17.6 (1.2) | 10 / 0 / 0 | 2 of 1,024 |
| both, trained on the estimate | wind 20%, frozen (1.0 s) | -5.6 (1.0) | 0 / 0 / 10 | 2 of 1,024 |
| both, trained on the truth | calm, imu | +0.0 (0.0) | 0 / 10 / 0 | 1024 of 1,024 |
| both, trained on the truth | wind 20%, imu | +0.0 (0.0) | 0 / 10 / 0 | 1024 of 1,024 |
| both, trained on the truth | wind 20%, flipped (-imu) | +24.2 (1.6) | 10 / 0 / 0 | 2 of 1,024 |
| both, trained on the truth | wind 20%, large bias (+0.30) | +0.8 (1.9) | 5 / 0 / 5 | 738 of 1,024 |
| both, trained on the truth | wind 20%, mid-flight flip (1.5 s) | +21.1 (1.8) | 10 / 0 / 0 | 2 of 1,024 |
| both, trained on the truth | wind 20%, frozen (1.0 s) | -5.9 (1.2) | 0 / 1 / 9 | 4 of 1,024 |

## 4. Why M5 missed: unmonitored large bias (+0.30) against the blank floor

A blanking monitor cannot score higher than a whole-flight blank input when it trips immediately. Comparing unmonitored `+0.30` bias directly against the blank floor shows why blanking did not help:

| Group | Unmonitored +0.30 bias | Monitored +0.30 bias | Whole-flight blank | Unmonitored minus blank (SE) | Monitored minus blank (SE) |
|---|---|---|---|---|---|
| both, trained on the estimate | 43.0 | 40.8 | 41.2 | +1.8 (1.7) | -0.5 (0.9) |
| both, trained on the truth | 38.8 | 39.5 | 41.2 | -2.5 (1.9) | -1.8 (0.5) |

## 5. Spread across runs (lowest to highest, sd)

| Group | Calm, mon | Wind 20%, mon | Flipped, raw | Flipped, mon | Mid-flip, mon | Frozen, mon | Blank |
|---|---|---|---|---|---|---|---|
| both, trained on the estimate | 68.0 to 83.0 (sd 4.9) | 57.0 to 78.5 (sd 6.3) | 12.5 to 30.0 (sd 6.0) | 26.5 to 47.5 (sd 7.0) | 34.0 to 53.5 (sd 7.3) | 36.5 to 58.0 (sd 6.0) | 32.0 to 49.5 (sd 6.1) |
| both, trained on the truth | 58.0 to 92.5 (sd 10.2) | 41.5 to 81.0 (sd 11.5) | 5.5 to 26.0 (sd 5.6) | 21.0 to 56.0 (sd 9.0) | 24.0 to 58.0 (sd 9.4) | 28.0 to 55.5 (sd 8.2) | 22.0 to 53.5 (sd 8.3) |

## 6. How flights end at density 0.80 (`both_estimate`)

Share of all 2,000 flights of the ten `both_estimate` policies, in percent.

| Condition | Flights | Success | Crash | Out of bounds | Timed out |
|---|---|---|---|---|---|
| wind 20%, imu, unmonitored | 2000 | 63.4 | 36.6 | 0.0 | 0.0 |
| wind 20%, flipped, unmonitored | 2000 | 20.6 | 77.7 | 1.8 | 0.0 |
| wind 20%, flipped, monitored | 2000 | 39.8 | 60.1 | 0.1 | 0.0 |
| wind 20%, large bias, unmonitored | 2000 | 43.0 | 56.7 | 0.3 | 0.0 |
| wind 20%, large bias, monitored | 2000 | 40.8 | 59.1 | 0.1 | 0.0 |
| wind 20%, mid-flight flip, unmonitored | 2000 | 28.3 | 71.5 | 0.2 | 0.0 |
| wind 20%, mid-flight flip, monitored | 2000 | 46.0 | 54.0 | 0.0 | 0.0 |
| wind 20%, frozen, unmonitored | 2000 | 55.5 | 44.2 | 0.1 | 0.2 |
| wind 20%, frozen, monitored | 2000 | 50.0 | 50.0 | 0.1 | 0.0 |
| wind 20%, blank | 2000 | 41.2 | 58.7 | 0.1 | 0.0 |
