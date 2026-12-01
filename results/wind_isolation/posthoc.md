# Milestone 28: exploratory checks

Written after the results existed. None of this was pre-registered and none of it is a result of the milestone. Nothing was flown for it: every number comes from `results/wind_isolation/results.jsonl`.

## 1. The files

- 260 distinct cells (pre-registered: 260). Every flight ends in exactly one of success, crash, out of bounds or timeout: yes.
- Test forests start at [33000000], [200] forests per cell.

## 2. Paired policy counts and exact sign-flip tests

| Comparison | Diff (SE) | Better / same / worse | Sign patterns as large (of 1,024) |
|---|---|---|---|
| ref flipped (-vel): isolate minus ref_fallback | +44.5 (2.1) | 10 / 0 / 0 | 2 of 1,024 |
| ref flipped (-vel): isolate minus blank_fallback | +14.2 (2.0) | 10 / 0 / 0 | 2 of 1,024 |
| ref large bias (+0.30): isolate minus ref_fallback | +23.5 (2.8) | 10 / 0 / 0 | 2 of 1,024 |
| flipped (-imu): isolate minus blank_fallback | +14.8 (1.7) | 10 / 0 / 0 | 2 of 1,024 |
| flipped (-imu): isolate minus ref_fallback | -5.2 (1.1) | 1 / 0 / 9 | 6 of 1,024 |
| large bias (+0.30): isolate minus blank_fallback | +17.9 (1.7) | 10 / 0 / 0 | 2 of 1,024 |
| mid-flight flip (1.5 s): isolate minus blank_fallback | +13.8 (1.9) | 10 / 0 / 0 | 2 of 1,024 |
| frozen (1.0 s): isolate minus unmonitored | +3.7 (0.9) | 9 / 1 / 0 | 4 of 1,024 |
| dual fault (-imu, ref +0.30): isolate minus blank_fallback | -2.2 (0.5) | 0 / 1 / 9 | 4 of 1,024 |
| both_estimate flipped (-imu): isolate minus blank_fallback | +14.0 (1.4) | 10 / 0 / 0 | 2 of 1,024 |
| both_estimate ref flipped (-vel): isolate minus ref_fallback | +33.8 (1.8) | 10 / 0 / 0 | 2 of 1,024 |
| both_estimate ref flipped (-vel): isolate minus blank_fallback | +14.3 (1.5) | 10 / 0 / 0 | 2 of 1,024 |

## 3. Trip and isolation timing (`unified`, `isolate`)

| Condition | Trip rate (%) | Mean trip (s) | Mean isolate (s) | Primary (%) | Reference (%) | Blank (%) | No trip (%) |
|---|---|---|---|---|---|---|---|
| calm, imu, isolate | 0.0 | - | - | 0.0 | 0.0 | 0.0 | 100.0 |
| wind 20%, imu, isolate | 0.0 | - | - | 0.0 | 0.0 | 0.0 | 100.0 |
| wind 20%, flipped, isolate | 99.8 | 0.33 | 1.27 | 2.1 | 83.0 | 14.8 | 0.2 |
| wind 20%, large bias, isolate | 100.0 | 0.30 | 1.23 | 1.4 | 85.9 | 12.7 | 0.0 |
| wind 20%, mid-flight flip, isolate | 88.9 | 1.62 | 1.80 | 0.7 | 86.2 | 2.0 | 11.1 |
| wind 20%, frozen, isolate | 73.3 | 2.34 | 2.76 | 11.9 | 42.0 | 19.5 | 26.7 |
| wind 20%, ref flipped, isolate | 100.0 | 0.33 | 1.29 | 84.1 | 2.9 | 13.0 | 0.0 |
| wind 20%, ref large bias, isolate | 100.0 | 0.30 | 1.24 | 84.6 | 2.2 | 13.2 | 0.0 |
| wind 20%, dual fault, isolate | 98.4 | 0.35 | 2.07 | 14.2 | 9.8 | 74.5 | 1.6 |

## 4. How flights end at density 0.80 (`unified`, 2,000 flights per cell)

| Condition | Flights | Success | Crash | Out of bounds | Timed out |
|---|---|---|---|---|---|
| wind 20%, imu, unmonitored | 2000 | 73.2 | 26.1 | 0.1 | 0.7 |
| wind 20%, flipped, blank_fallback | 2000 | 49.3 | 50.6 | 0.1 | 0.0 |
| wind 20%, flipped, ref_fallback | 2000 | 69.3 | 30.0 | 0.1 | 0.5 |
| wind 20%, flipped, isolate | 2000 | 64.2 | 35.4 | 0.1 | 0.3 |
| wind 20%, large bias, blank_fallback | 2000 | 47.7 | 52.3 | 0.0 | 0.0 |
| wind 20%, large bias, isolate | 2000 | 65.7 | 33.9 | 0.0 | 0.5 |
| wind 20%, mid-flight flip, blank_fallback | 2000 | 55.0 | 45.0 | 0.1 | 0.0 |
| wind 20%, mid-flight flip, isolate | 2000 | 68.8 | 30.4 | 0.2 | 0.7 |
| wind 20%, frozen, unmonitored | 2000 | 60.4 | 36.2 | 0.2 | 3.2 |
| wind 20%, frozen, isolate | 2000 | 64.1 | 34.6 | 0.0 | 1.3 |
| wind 20%, ref flipped, blank_fallback | 2000 | 50.5 | 49.5 | 0.0 | 0.0 |
| wind 20%, ref flipped, ref_fallback | 2000 | 20.1 | 79.1 | 0.8 | 0.0 |
| wind 20%, ref flipped, isolate | 2000 | 64.6 | 34.9 | 0.1 | 0.5 |
| wind 20%, ref large bias, ref_fallback | 2000 | 42.0 | 57.7 | 0.3 | 0.0 |
| wind 20%, ref large bias, isolate | 2000 | 65.5 | 34.0 | 0.1 | 0.5 |
| wind 20%, dual fault, blank_fallback | 2000 | 48.1 | 51.8 | 0.1 | 0.0 |
| wind 20%, dual fault, isolate | 2000 | 46.0 | 54.0 | 0.1 | 0.0 |
