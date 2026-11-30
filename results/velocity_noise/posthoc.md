# Milestone 26: exploratory checks

Written after the results existed. None of this was pre-registered and none of it is a result of the milestone. Nothing was flown for it: every number comes from `results/velocity_noise/results.jsonl`.

## 1. The files

- 300 distinct cells (pre-registered: 300). Every flight ends in exactly one of success, crash, out of bounds or timeout: yes.
- Test forests start at [31000000], [200] forests per cell.

## 2. Paired changes relative to exact velocity (all three groups)

| Group | Regime | Diff vs exact (SE) | Better / same / worse | Sign patterns as large (of 1,024) |
|---|---|---|---|---|
| unified (M25 last, 8-vel + IMU) | calm, noise 0.05 | -0.1 (0.6) | 5 / 2 / 3 | 896 of 1,024 |
| unified (M25 last, 8-vel + IMU) | calm, noise 0.15 | -0.7 (0.6) | 4 / 0 / 6 | 372 of 1,024 |
| unified (M25 last, 8-vel + IMU) | calm, noise 0.30 | -2.9 (0.7) | 1 / 0 / 9 | 8 of 1,024 |
| unified (M25 last, 8-vel + IMU) | calm, noise 0.05 + bias 0.10 | -5.2 (1.1) | 0 / 0 / 10 | 2 of 1,024 |
| unified (M25 last, 8-vel + IMU) | wind 20%, noise 0.05 | +0.8 (0.4) | 7 / 1 / 2 | 104 of 1,024 |
| unified (M25 last, 8-vel + IMU) | wind 20%, noise 0.15 | -0.8 (0.7) | 3 / 1 / 6 | 364 of 1,024 |
| unified (M25 last, 8-vel + IMU) | wind 20%, noise 0.30 | -3.1 (1.0) | 1 / 1 / 8 | 16 of 1,024 |
| unified (M25 last, 8-vel + IMU) | wind 20%, noise 0.05 + bias 0.10 | -5.4 (1.0) | 0 / 0 / 10 | 2 of 1,024 |
| velocity history (M18, 8-vel) | calm, noise 0.05 | +0.7 (0.6) | 6 / 1 / 3 | 392 of 1,024 |
| velocity history (M18, 8-vel) | calm, noise 0.15 | -1.7 (1.0) | 2 / 0 / 8 | 130 of 1,024 |
| velocity history (M18, 8-vel) | calm, noise 0.30 | -3.2 (1.0) | 1 / 1 / 8 | 20 of 1,024 |
| velocity history (M18, 8-vel) | calm, noise 0.05 + bias 0.10 | -3.9 (1.6) | 2 / 0 / 8 | 48 of 1,024 |
| velocity history (M18, 8-vel) | wind 20%, noise 0.05 | -1.4 (0.5) | 2 / 0 / 8 | 36 of 1,024 |
| velocity history (M18, 8-vel) | wind 20%, noise 0.15 | -0.9 (1.3) | 5 / 0 / 5 | 558 of 1,024 |
| velocity history (M18, 8-vel) | wind 20%, noise 0.30 | -3.8 (1.1) | 2 / 0 / 8 | 14 of 1,024 |
| velocity history (M18, 8-vel) | wind 20%, noise 0.05 + bias 0.10 | -4.1 (1.7) | 3 / 0 / 7 | 52 of 1,024 |
| linear_lr (M23 last, 1-vel) | calm, noise 0.05 | -0.5 (0.6) | 4 / 1 / 5 | 540 of 1,024 |
| linear_lr (M23 last, 1-vel) | calm, noise 0.15 | -2.8 (0.7) | 1 / 0 / 9 | 8 of 1,024 |
| linear_lr (M23 last, 1-vel) | calm, noise 0.30 | -2.8 (0.9) | 1 / 0 / 9 | 18 of 1,024 |
| linear_lr (M23 last, 1-vel) | calm, noise 0.05 + bias 0.10 | -2.4 (0.9) | 2 / 1 / 7 | 28 of 1,024 |
| linear_lr (M23 last, 1-vel) | wind 20%, noise 0.05 | -1.3 (0.7) | 1 / 2 / 7 | 104 of 1,024 |
| linear_lr (M23 last, 1-vel) | wind 20%, noise 0.15 | -1.4 (0.9) | 3 / 0 / 7 | 164 of 1,024 |
| linear_lr (M23 last, 1-vel) | wind 20%, noise 0.30 | -3.8 (1.2) | 1 / 0 / 9 | 6 of 1,024 |
| linear_lr (M23 last, 1-vel) | wind 20%, noise 0.05 + bias 0.10 | -3.8 (0.7) | 1 / 0 / 9 | 4 of 1,024 |

## 3. Constant per-flight bias (0.10 m/s) vs harsh zero-mean noise (0.30 m/s)

Paired difference `noise 0.05 + bias 0.10` minus `noise 0.30` (negative means bias hurts more than 0.30 m/s zero-mean noise):

| Group | Calm: bias minus 0.30 noise (SE) | Wind 20%: bias minus 0.30 noise (SE) |
|---|---|---|
| unified (M25 last, 8-vel + IMU) | -2.4 (0.9) | -2.2 (1.1) |
| velocity history (M18, 8-vel) | -0.6 (1.3) | -0.3 (1.4) |
| linear_lr (M23 last, 1-vel) | +0.3 (1.2) | -0.1 (0.8) |

## 4. Are the differences between groups more than chance?

20,000 random deals of two groups of ten. Forests are held fixed.

| Comparison | Condition | Real difference | Random deals as large |
|---|---|---|---|
| unified (M25 last, 8-vel + IMU) against velocity history (M18, 8-vel) | calm, exact | +7.0 | 434 of 20,000 |
| unified (M25 last, 8-vel + IMU) against velocity history (M18, 8-vel) | calm, noise 0.05 + bias 0.10 | +5.7 | 1288 of 20,000 |
| unified (M25 last, 8-vel + IMU) against velocity history (M18, 8-vel) | wind 20%, exact | +19.8 | 0 of 20,000 |
| unified (M25 last, 8-vel + IMU) against velocity history (M18, 8-vel) | wind 20%, noise 0.30 | +20.5 | 3 of 20,000 |
| unified (M25 last, 8-vel + IMU) against velocity history (M18, 8-vel) | wind 20%, noise 0.05 + bias 0.10 | +18.5 | 2 of 20,000 |
| unified (M25 last, 8-vel + IMU) against linear_lr (M23 last, 1-vel) | calm, exact | +0.6 | 16777 of 20,000 |
| unified (M25 last, 8-vel + IMU) against linear_lr (M23 last, 1-vel) | calm, noise 0.05 + bias 0.10 | -2.2 | 6890 of 20,000 |
| unified (M25 last, 8-vel + IMU) against linear_lr (M23 last, 1-vel) | wind 20%, exact | +16.1 | 0 of 20,000 |
| unified (M25 last, 8-vel + IMU) against linear_lr (M23 last, 1-vel) | wind 20%, noise 0.30 | +16.7 | 1 of 20,000 |
| unified (M25 last, 8-vel + IMU) against linear_lr (M23 last, 1-vel) | wind 20%, noise 0.05 + bias 0.10 | +14.5 | 0 of 20,000 |

## 5. Spread across runs (lowest to highest, sd)

| Group | Calm exact | Calm 0.30 | Calm bias | Wind 20% exact | Wind 20% 0.30 | Wind 20% bias |
|---|---|---|---|---|---|---|
| unified (M25 last, 8-vel + IMU) | 79.0 to 91.5 (sd 4.2) | 76.0 to 90.5 (sd 4.2) | 75.5 to 87.0 (sd 3.2) | 61.5 to 77.0 (sd 6.2) | 55.0 to 76.5 (sd 7.3) | 56.5 to 73.5 (sd 6.1) |
| velocity history (M18, 8-vel) | 64.0 to 91.5 (sd 7.7) | 59.5 to 82.5 (sd 7.6) | 56.0 to 86.0 (sd 8.6) | 38.5 to 65.0 (sd 7.4) | 37.0 to 59.0 (sd 7.2) | 30.5 to 58.5 (sd 7.7) |
| linear_lr (M23 last, 1-vel) | 74.5 to 94.5 (sd 7.5) | 70.0 to 94.0 (sd 8.4) | 71.5 to 90.5 (sd 6.5) | 48.0 to 58.5 (sd 3.5) | 46.0 to 55.0 (sd 3.4) | 45.0 to 56.0 (sd 3.6) |

## 6. How flights end at density 0.80 (`unified`, last snapshot)

Share of all 2,000 flights of the ten `unified` policies, in percent.

| Condition | Flights | Success | Crash | Out of bounds | Timed out |
|---|---|---|---|---|---|
| calm, exact | 2000 | 84.3 | 15.4 | 0.1 | 0.2 |
| calm, noise 0.30 | 2000 | 81.5 | 18.2 | 0.1 | 0.2 |
| calm, noise 0.05 + bias 0.10 | 2000 | 79.0 | 20.4 | 0.1 | 0.3 |
| wind 20%, exact | 2000 | 71.0 | 28.2 | 0.1 | 0.8 |
| wind 20%, noise 0.30 | 2000 | 67.8 | 31.4 | 0.2 | 0.6 |
| wind 20%, noise 0.05 + bias 0.10 | 2000 | 65.6 | 33.2 | 0.1 | 1.1 |
