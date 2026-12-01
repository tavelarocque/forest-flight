# Milestone 30 exploratory checks (post-hoc)

Computed solely from `results/wind_isolation_v2/results.jsonl` (nothing new flown).

## 1. Head-to-head paired comparisons: M30 `isolate_v2` vs M28 `isolate_v1` (`unified`)

| Condition | M28 v1 | M30 v2 | v2 - v1 (SE) | Better / Same / Worse | Sign-flip (of 1,024) |
|---|---|---|---|---|---|
| wind 20%, flipped (-imu) | 65.3 | 63.9 | -1.45 (0.8) | 2 / 0 / 8 | 100 of 1,024 |
| wind 20%, ref flipped (-vel) | 65.5 | 63.9 | -1.55 (0.6) | 2 / 1 / 7 | 44 of 1,024 |
| wind 20%, dual fault (-imu, ref +0.30) | 48.7 | 49.9 | +1.20 (0.4) | 9 / 0 / 1 | 6 of 1,024 |

## 2. Paired sign-flip checks vs failure baselines (`unified`)

| Comparison | Mean diff (SE) | Better / Same / Worse | Sign-flip (of 1,024) |
|---|---|---|---|
| flipped: v2 vs blank | +13.15 (1.7) | 10 / 0 / 0 | 2 of 1,024 |
| large bias: v2 vs blank | +14.95 (1.7) | 10 / 0 / 0 | 2 of 1,024 |
| mid-flight flip: v2 vs blank | +9.25 (1.1) | 10 / 0 / 0 | 2 of 1,024 |
| frozen: v2 vs unmonitored | +0.70 (0.9) | 5 / 0 / 5 | 548 of 1,024 |
| ref flipped: v2 vs ref_fallback | +40.00 (1.8) | 10 / 0 / 0 | 2 of 1,024 |
| ref flipped: v2 vs blank | +12.85 (1.5) | 10 / 0 / 0 | 2 of 1,024 |
| ref large bias: v2 vs ref_fallback | +24.25 (2.2) | 10 / 0 / 0 | 2 of 1,024 |
| dual fault: v2 vs blank | -0.30 (0.4) | 5 / 1 / 4 | 556 of 1,024 |

## 3. Timing, ever-isolated, and unlatch rates (`unified`)

| Cell | Trip time (s) | Isolate time (s) | Ever isolated (%) | Unlatched (%) | End P / R / B (%) |
|---|---|---|---|---|---|
| wind 20%, flipped, isolate_v1 | 0.32 | 1.30 | 85.8 | 0.0 | 1.3 / 84.5 / 14.0 |
| wind 20%, flipped, isolate_v2 | 0.32 | 1.35 | 81.6 | 13.1 | 1.4 / 71.1 / 27.3 |
| wind 20%, large bias, isolate_v2 | 0.30 | 1.36 | 83.2 | 12.0 | 0.9 / 74.5 / 24.6 |
| wind 20%, mid-flight flip, isolate_v2 | 1.62 | 2.16 | 75.5 | 10.2 | 0.2 / 67.1 / 22.6 |
| wind 20%, frozen, isolate_v2 | 2.18 | 3.09 | 28.9 | 5.8 | 1.1 / 22.8 / 49.7 |
| wind 20%, ref flipped, isolate_v1 | 0.32 | 1.30 | 86.5 | 0.0 | 84.5 / 2.0 / 13.3 |
| wind 20%, ref flipped, isolate_v2 | 0.32 | 1.33 | 83.1 | 16.4 | 70.0 / 1.8 / 28.1 |
| wind 20%, ref large bias, isolate_v2 | 0.30 | 1.31 | 83.8 | 16.2 | 73.3 / 0.8 / 25.8 |
| wind 20%, dual fault, isolate_v1 | 0.38 | 1.99 | 27.7 | 0.0 | 17.6 / 10.1 / 71.0 |
| wind 20%, dual fault, isolate_v2 | 0.38 | 1.68 | 17.1 | 11.0 | 5.6 / 1.2 / 91.8 |

## 4. Crash shares (`unified`)

| Cell | Success (%) | Crash (%) | Out of bounds (%) | Timeout (%) |
|---|---|---|---|---|
| wind 20%, imu, unmonitored | 73.8 | 25.8 | 0.1 | 0.4 |
| wind 20%, flipped, blank_fallback | 50.7 | 49.2 | 0.1 | 0.0 |
| wind 20%, flipped, ref_fallback | 71.8 | 27.9 | 0.0 | 0.3 |
| wind 20%, flipped, isolate_v1 | 65.3 | 34.5 | 0.0 | 0.1 |
| wind 20%, flipped, isolate_v2 | 63.8 | 36.0 | 0.0 | 0.1 |
| wind 20%, ref flipped, blank_fallback | 51.1 | 48.9 | 0.0 | 0.0 |
| wind 20%, ref flipped, ref_fallback | 23.9 | 75.4 | 0.7 | 0.0 |
| wind 20%, ref flipped, isolate_v1 | 65.5 | 34.3 | 0.0 | 0.2 |
| wind 20%, ref flipped, isolate_v2 | 63.9 | 36.0 | 0.0 | 0.1 |
| wind 20%, dual fault, blank_fallback | 50.2 | 49.7 | 0.1 | 0.1 |
| wind 20%, dual fault, isolate_v1 | 48.7 | 51.2 | 0.1 | 0.0 |
| wind 20%, dual fault, isolate_v2 | 49.9 | 50.0 | 0.0 | 0.1 |
