# Milestone 25: exploratory checks

Written after the results existed. None of this was pre-registered and none of it is a result of the milestone. Nothing was flown for it: every number comes from `results/unified_recipe/results.jsonl`.

## 1. The files

- 970 distinct cells (600 validation + 370 test). Every flight ends in exactly one of success, crash, out of bounds or timeout: yes.
- Validation forests start at [29000000], sealed test forests start at [30000000].

## 2. Are the differences between groups more than chance?

20,000 random deals of two groups of ten. Forests are held fixed, so this understates forest-to-forest variation.

| Comparison | Condition | Real difference | Random deals as large |
|---|---|---|---|
| unified (last) against both, trained on the estimate (M20) | calm, drag, imu | +7.8 | 15 of 20,000 |
| unified (last) against both, trained on the estimate (M20) | wind 10%, drag, imu | +8.0 | 112 of 20,000 |
| unified (last) against both, trained on the estimate (M20) | wind 20%, drag, imu | +11.5 | 9 of 20,000 |
| unified (last) against both, trained on the estimate (M20) | wind 10%, drag, 110 ms, imu | +7.5 | 281 of 20,000 |
| unified (last) against both, trained on the estimate (M20) | avg4 | +8.7 | 19 of 20,000 |
| unified (last) against both, trained on the estimate (M20) | wind 20%, drag, blank | +2.8 | 6066 of 20,000 |
| unified (last) against both, trained on the truth (M20) | calm, drag, imu | +4.4 | 5185 of 20,000 |
| unified (last) against both, trained on the truth (M20) | wind 10%, drag, imu | +3.2 | 9319 of 20,000 |
| unified (last) against both, trained on the truth (M20) | wind 20%, drag, imu | +6.7 | 1960 of 20,000 |
| unified (last) against both, trained on the truth (M20) | wind 10%, drag, 110 ms, imu | +4.0 | 6692 of 20,000 |
| unified (last) against both, trained on the truth (M20) | avg4 | +4.6 | 5017 of 20,000 |
| unified (last) against both, trained on the truth (M20) | wind 20%, drag, blank | +1.6 | 13269 of 20,000 |
| unified (last) against velocity history (M18) | calm, drag, imu | +6.5 | 854 of 20,000 |
| unified (last) against velocity history (M18) | wind 10%, drag, imu | +10.0 | 50 of 20,000 |
| unified (last) against velocity history (M18) | wind 20%, drag, imu | +21.6 | 0 of 20,000 |
| unified (last) against velocity history (M18) | wind 10%, drag, 110 ms, imu | +11.8 | 42 of 20,000 |
| unified (last) against velocity history (M18) | avg4 | +12.5 | 6 of 20,000 |

## 3. Unified chosen snapshot minus last snapshot (paired across 10 runs)

| Condition | Last | Chosen | Chosen minus last (SE) | Better / same / worse | Sign patterns as large (of 1,024) |
|---|---|---|---|---|---|
| calm, drag, imu | 85.3 | 84.2 | -1.1 (1.3) | 2 / 1 / 7 | 416 of 1,024 |
| wind 10%, drag, imu | 80.8 | 81.8 | +1.0 (1.4) | 4 / 1 / 5 | 520 of 1,024 |
| wind 20%, drag, imu | 72.0 | 71.9 | -0.1 (1.2) | 4 / 2 / 4 | 992 of 1,024 |
| wind 10%, drag, 110 ms, imu | 77.3 | 75.7 | -1.6 (2.1) | 4 / 0 / 6 | 482 of 1,024 |
| avg4 | 78.8 | 78.4 | -0.5 (1.2) | 5 / 0 / 5 | 736 of 1,024 |
| wind 20%, drag, blank | 48.0 | 49.2 | +1.2 (1.4) | 6 / 0 / 4 | 438 of 1,024 |
| wind 20%, drag, flipped, monitored | 47.0 | 48.5 | +1.5 (1.4) | 6 / 0 / 4 | 310 of 1,024 |

## 4. Validation learning curve (density 0.50, 10% wind, drag, IMU)

- Mean by snapshot 1 to 20: 37.2, 55.2, 70.3, 79.0, 84.8, 88.2, 88.5, 90.7, 91.0, 88.3, 87.2, 92.5, 93.5, 93.0, 94.1, 92.4, 92.7, 94.8, 94.4, 95.0.
- Second-half validation wander (snapshots 11 to 20): mean abs(step change) 2.8 (SE 0.3), mean span 10.5 (SE 1.4).
- Quarter split: snapshots 11 to 15 mean abs(step change) 3.4, snapshots 16 to 20 2.4.

## 5. Spread across runs (lowest to highest, sd)

| Group | Calm | Wind 10% | Wind 20% | 4-cond avg | 20% blank | 20% flip+mon |
|---|---|---|---|---|---|---|
| unified (last) | 81.0 to 91.0 (sd 3.6) | 72.5 to 89.5 (sd 4.6) | 62.0 to 80.0 (sd 5.1) | 72.2 to 87.2 (sd 4.1) | 37.0 to 59.0 (sd 6.2) | 41.0 to 54.5 (sd 5.0) |
| unified (chosen) | 77.5 to 92.5 (sd 4.4) | 76.5 to 86.0 (sd 2.5) | 62.5 to 76.0 (sd 4.0) | 72.5 to 84.0 (sd 3.2) | 35.0 to 60.0 (sd 7.1) | 40.0 to 56.5 (sd 5.5) |
| both, trained on the estimate (M20) | 68.5 to 85.5 (sd 5.1) | 62.0 to 80.5 (sd 6.7) | 52.5 to 70.0 (sd 5.9) | 62.0 to 79.2 (sd 5.5) | 38.5 to 54.0 (sd 5.2) | 32.5 to 55.0 (sd 6.9) |
| both, trained on the truth (M20) | 54.0 to 93.0 (sd 10.8) | 51.5 to 90.0 (sd 11.9) | 39.5 to 78.0 (sd 11.1) | 49.0 to 86.2 (sd 11.0) | 26.0 to 59.5 (sd 9.3) | 25.5 to 61.0 (sd 9.2) |
| velocity history (M18) | 61.5 to 91.0 (sd 8.9) | 59.0 to 81.5 (sd 7.5) | 36.5 to 61.0 (sd 6.4) | 52.4 to 77.1 (sd 7.4) |  |  |

## 6. How flights end at density 0.80 (`unified`, last snapshot)

Share of all 2,000 flights of the ten `unified` last snapshots, in percent.

| Condition | Flights | Success | Crash | Out of bounds | Timed out |
|---|---|---|---|---|---|
| calm, drag, imu | 2000 | 85.3 | 14.4 | 0.0 | 0.2 |
| wind 10%, drag, imu | 2000 | 80.8 | 18.8 | 0.0 | 0.5 |
| wind 20%, drag, imu | 2000 | 72.0 | 27.6 | 0.1 | 0.3 |
| wind 10%, drag, 110 ms, imu | 2000 | 77.3 | 22.1 | 0.0 | 0.7 |
| wind 20%, drag, blank | 2000 | 48.0 | 52.0 | 0.1 | 0.0 |
| wind 20%, drag, flipped, monitored | 2000 | 47.0 | 53.0 | 0.1 | 0.0 |
