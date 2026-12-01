# Milestone 27: exploratory checks

Written after the results existed. None of this was pre-registered and none of it is a result of the milestone. Nothing was flown for it: every number comes from `results/wind_fallback/results.jsonl`.

## 1. The files

- 260 distinct cells (pre-registered: 260). Every flight ends in exactly one of success, crash, out of bounds or timeout: yes.
- Test forests start at [32000000], [200] forests per cell.

## 2. Paired policy counts and exact sign-flip tests (`unified`)

| Comparison | Diff (SE) | Better / same / worse | Sign patterns as large (of 1,024) |
|---|---|---|---|
| flipped: ref minus blank | +23.5 (2.2) | 10 / 0 / 0 | 2 of 1,024 |
| flipped: ref minus normal IMU | -2.3 (1.0) | 1 / 1 / 8 | 24 of 1,024 |
| large bias: ref minus unmonitored | +27.1 (3.3) | 10 / 0 / 0 | 2 of 1,024 |
| large bias: ref minus blank | +25.8 (2.4) | 10 / 0 / 0 | 2 of 1,024 |
| mid-flight flip: ref minus blank | +16.2 (2.0) | 10 / 0 / 0 | 2 of 1,024 |
| frozen (1.0 s): ref minus blank | +11.5 (1.0) | 10 / 0 / 0 | 2 of 1,024 |
| frozen (1.0 s): ref minus unmonitored | +9.1 (1.1) | 10 / 0 / 0 | 2 of 1,024 |
| flipped, noisy ref 0.05: ref minus blank | +22.6 (1.9) | 10 / 0 / 0 | 2 of 1,024 |
| flipped: noisy ref 0.05 minus clean ref 0.02 | -0.8 (0.7) | 2 / 1 / 7 | 300 of 1,024 |
| ref flipped (-vel): ref minus blank | -28.4 (2.3) | 0 / 0 / 10 | 2 of 1,024 |
| both_estimate flipped: ref minus blank | +18.6 (2.0) | 10 / 0 / 0 | 2 of 1,024 |
| both_estimate large bias: ref minus blank | +21.6 (1.5) | 10 / 0 / 0 | 2 of 1,024 |
| both_estimate frozen: ref minus unmonitored | +4.6 (1.1) | 9 / 0 / 1 | 4 of 1,024 |

## 3. Monitor trip timing (`unified`, `ref_fallback`)

| Condition | Trip rate (%) | Mean trip step | Mean trip time (s) |
|---|---|---|---|
| calm, imu, ref_fallback | 0.0 | - | - |
| wind 20%, imu, ref_fallback | 0.0 | - | - |
| wind 20%, flipped, ref_fallback | 99.6 | 16.2 | 0.32 |
| wind 20%, large bias, ref_fallback | 100.0 | 15.0 | 0.30 |
| wind 20%, mid-flight flip, ref_fallback | 87.6 | 80.7 | 1.61 |
| wind 20%, frozen, ref_fallback | 72.8 | 110.8 | 2.22 |
| wind 20%, flipped, noisy ref 0.05, ref_fallback | 99.6 | 16.5 | 0.33 |
| wind 20%, ref flipped, ref_fallback | 99.8 | 16.0 | 0.32 |

## 4. How flights end at density 0.80 (`unified`, 2,000 flights per cell)

| Condition | Flights | Success | Crash | Out of bounds | Timed out |
|---|---|---|---|---|---|
| wind 20%, imu, unmonitored | 2000 | 72.8 | 26.8 | 0.0 | 0.5 |
| wind 20%, flipped, unmonitored | 2000 | 18.8 | 80.3 | 0.8 | 0.0 |
| wind 20%, flipped, blank_fallback | 2000 | 47.0 | 53.0 | 0.1 | 0.0 |
| wind 20%, flipped, ref_fallback | 2000 | 70.5 | 29.1 | 0.0 | 0.4 |
| wind 20%, large bias, unmonitored | 2000 | 44.6 | 55.2 | 0.2 | 0.0 |
| wind 20%, large bias, blank_fallback | 2000 | 46.0 | 54.0 | 0.1 | 0.0 |
| wind 20%, large bias, ref_fallback | 2000 | 71.8 | 27.9 | 0.0 | 0.3 |
| wind 20%, frozen, unmonitored | 2000 | 59.1 | 37.5 | 0.2 | 3.2 |
| wind 20%, frozen, blank_fallback | 2000 | 56.8 | 43.2 | 0.1 | 0.0 |
| wind 20%, frozen, ref_fallback | 2000 | 68.2 | 31.2 | 0.0 | 0.6 |
| wind 20%, flipped, noisy ref 0.05, ref_fallback | 2000 | 69.7 | 29.9 | 0.0 | 0.5 |
| wind 20%, ref flipped, blank_fallback | 2000 | 47.2 | 52.8 | 0.0 | 0.0 |
| wind 20%, ref flipped, ref_fallback | 2000 | 18.9 | 80.6 | 0.6 | 0.0 |
