# Milestone 22: exploratory checks

Written after the results existed. None of this was pre-registered and none of it is a result of the milestone. Nothing was flown for it: every number comes from `results/drag_accel/results.jsonl`.

## 1. The files

- 350 distinct cells (pre-registered: 350). Every flight ends in exactly one of success, crash, out of bounds or timeout: yes.
- Test forests start at [27000000], [200] forests per cell.

## 2. Effect of turning on drag in a 20% wind, across all four groups

Paired policy by policy on the same 200 forests: `dense, wind 20%, drag` minus `dense, wind 20%, no drag, imu`.

| Group | No drag | With drag (0.25 s^-1) | Drag minus no drag (SE) | Policies improved |
|---|---|---|---|---|
| velocity history | 47.9 | 53.8 | +5.9 (1.0) | 10 of 10 |
| both, trained on the estimate | 59.1 | 64.6 | +5.5 (0.8) | 10 of 10 |
| both, trained on the truth with blank flights | 63.5 | 68.7 | +5.2 (1.4) | 8 of 10 |
| both, trained on the truth | 67.6 | 70.8 | +3.2 (1.1) | 8 of 10 |

## 3. Failure modes in 20% wind with drag, across all three wind-input groups

Paired differences policy by policy against `dense, wind 20%, drag` (IMU) and against `blank`.

| Group | IMU | Mid-blank vs IMU | Frozen vs blank | Flipped vs blank | IMU vs blank |
|---|---|---|---|---|---|
| both, trained on the estimate | 64.6 | -13.3 (1.7) | +14.1 (1.5) | -22.1 (1.1) | +19.4 (1.7) |
| both, trained on the truth with blank flights | 68.7 | -15.6 (1.4) | +13.6 (1.5) | -27.1 (0.9) | +22.7 (1.9) |
| both, trained on the truth | 70.8 | -18.9 (1.8) | +13.3 (1.6) | -28.4 (1.9) | +24.9 (2.5) |

## 4. Are the differences between groups more than chance?

20,000 random deals of two groups of ten. Forests are held fixed, so this understates forest-to-forest variation.

| Comparison | Condition | Real difference | Random deals as large |
|---|---|---|---|
| both, trained on the estimate against velocity history | dense, calm, drag | -0.8 | 15893 of 20,000 |
| both, trained on the estimate against velocity history | dense, wind 10%, drag | +2.0 | 11159 of 20,000 |
| both, trained on the estimate against velocity history | dense, wind 20%, drag | +10.8 | 38 of 20,000 |
| both, trained on the estimate against velocity history | drag_avg | +4.0 | 3652 of 20,000 |
| both, trained on the truth against both, trained on the estimate | dense, calm, drag | +4.1 | 4433 of 20,000 |
| both, trained on the truth against both, trained on the estimate | dense, wind 10%, drag | +6.5 | 1358 of 20,000 |
| both, trained on the truth against both, trained on the estimate | dense, wind 20%, drag | +6.2 | 2307 of 20,000 |
| both, trained on the truth against both, trained on the estimate | drag_avg | +5.6 | 2141 of 20,000 |
| both, trained on the truth against both, trained on the estimate | dense, wind 20%, drag, flipped | -5.6 | 550 of 20,000 |
| both, trained on the truth with blank flights against both, trained on the estimate | dense, calm, drag | +1.5 | 10580 of 20,000 |
| both, trained on the truth with blank flights against both, trained on the estimate | dense, wind 10%, drag | +3.0 | 4634 of 20,000 |
| both, trained on the truth with blank flights against both, trained on the estimate | dense, wind 20%, drag | +4.1 | 3278 of 20,000 |
| both, trained on the truth with blank flights against both, trained on the estimate | drag_avg | +2.9 | 4651 of 20,000 |
| both, trained on the truth with blank flights against both, trained on the estimate | dense, wind 20%, drag, flipped | -4.2 | 1611 of 20,000 |

## 5. Spread across runs

Lowest to highest, and standard deviation across the ten policies of each group.

| Group | Calm, drag | Wind 20%, drag | Wind 20%, drag, blank | Wind 20%, drag, flipped |
|---|---|---|---|---|
| velocity history | 67.5 to 88.5 (sd 7.1) | 39.0 to 67.0 (sd 8.0) |  |  |
| both, trained on the estimate | 71.5 to 91.5 (sd 5.4) | 59.0 to 78.0 (sd 5.8) | 36.5 to 59.0 (sd 7.8) | 14.0 to 32.0 (sd 6.1) |
| both, trained on the truth with blank flights | 76.0 to 91.5 (sd 4.6) | 60.5 to 79.0 (sd 6.4) | 39.5 to 52.0 (sd 3.9) | 12.5 to 25.0 (sd 3.8) |
| both, trained on the truth | 63.0 to 93.0 (sd 8.5) | 49.5 to 82.5 (sd 10.1) | 29.5 to 60.5 (sd 8.0) | 13.0 to 25.5 (sd 3.8) |

## 6. How flights end at density 0.80 (`both_estimate`)

Share of all 2,000 flights of the ten `both_estimate` policies, in percent.

| Condition | Flights | Success | Crash | Out of bounds | Timed out |
|---|---|---|---|---|---|
| dense, calm, drag | 2000 | 79.4 | 20.6 | 0.1 | 0.0 |
| dense, wind 20%, drag | 2000 | 64.6 | 35.3 | 0.1 | 0.0 |
| dense, wind 20%, drag, mid-flight blank | 2000 | 51.3 | 48.6 | 0.1 | 0.0 |
| dense, wind 20%, drag, frozen | 2000 | 59.2 | 40.7 | 0.1 | 0.0 |
| dense, wind 20%, drag, blank | 2000 | 45.2 | 54.8 | 0.0 | 0.0 |
| dense, wind 20%, drag, flipped | 2000 | 23.1 | 75.7 | 1.3 | 0.0 |
