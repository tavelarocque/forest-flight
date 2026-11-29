# Milestone 23: exploratory checks

Written after the results existed. None of this was pre-registered and none of it is a result of the milestone. Nothing was flown for it: every number comes from `results/lr_decay/results.jsonl` and `results/long_training/results.jsonl`.

## 1. The files

- 1068 distinct cells. Every flight ends in exactly one of success, crash, out of bounds or timeout: yes.
- Validation forests start at [17000000], test forests at [18000000].
- Snapshots kept by the staged rule: 20, 8, 17, 18, 19, 19, 13, 18, 20, 20.

## 2. Success by snapshot, 1 to 20 (density 0.80, mean of ten runs)

| Series | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| constant_lr, wind 10% | 0.6 | 7.2 | 13.7 | 22.1 | 27.9 | 34.2 | 45.4 | 56.0 | 55.6 | 56.3 | 60.9 | 55.5 | 57.2 | 57.0 | 55.8 | 59.6 | 57.9 | 55.5 | 55.8 | 53.1 |
| linear_lr, wind 10% | 1.0 | 5.7 | 12.8 | 24.4 | 32.2 | 40.2 | 47.4 | 52.0 | 54.1 | 58.4 | 61.1 | 64.5 | 61.5 | 64.7 | 64.4 | 65.0 | 66.0 | 67.7 | 70.5 | 70.3 |
| constant_lr, calm | 0.5 | 7.6 | 14.4 | 27.6 | 31.4 | 42.6 | 54.3 | 66.8 | 66.5 | 64.5 | 71.3 | 67.8 | 64.6 | 65.0 | 63.0 | 70.5 | 67.3 | 66.6 | 64.2 | 63.0 |
| linear_lr, calm | 0.9 | 7.6 | 15.4 | 30.4 | 41.2 | 49.9 | 56.5 | 62.1 | 64.5 | 69.7 | 70.5 | 75.1 | 74.5 | 72.5 | 74.8 | 75.0 | 77.8 | 78.2 | 80.0 | 81.8 |

## 3. Wander in snapshots 11 to 15 vs snapshots 16 to 20 (density 0.80, wind 10%)

Mean absolute step-to-step change and span, split into the third and fourth quarters of training.

| Group | Snapshots 11 to 15: |step| (SE) | Snapshots 11 to 15: span (SE) | Snapshots 16 to 20: |step| (SE) | Snapshots 16 to 20: span (SE) |
|---|---|---|---|---|
| constant_lr | 8.2 (1.2) | 18.0 (2.1) | 7.2 (0.9) | 17.9 (3.1) |
| linear_lr | 6.2 (0.6) | 13.0 (1.0) | 4.4 (0.6) | 10.6 (1.6) |

## 4. Are the differences between groups more than chance?

20,000 random deals of two groups of ten. Forests are held fixed, so this understates forest-to-forest variation.

| Quantity (linear_lr minus constant_lr) | Real difference | Random deals as large |
|---|---|---|
| Second-half |step change|, wind 10% | -2.7 | 53 of 20,000 |
| Second-half span (max-min), wind 10% | -8.9 | 218 of 20,000 |
| Final snapshot, wind 10% | +17.2 | 11 of 20,000 |
| Final snapshot, calm | +18.8 | 17 of 20,000 |
| Chosen snapshot, wind 10% | +4.2 | 4272 of 20,000 |
| Chosen snapshot, calm | +7.9 | 312 of 20,000 |
| Chosen minus last gap, wind 10% | -13.0 | 48 of 20,000 |
| Chosen snapshot, wind 20% | +4.8 | 1206 of 20,000 |
| Chosen snapshot, calm 110 ms | +4.8 | 3076 of 20,000 |

## 5. How flights end at density 0.80 (`linear_lr`)

Share of all 2,000 flights of the ten runs, in percent.

| Snapshot | Condition | Flights | Success | Crash | Out of bounds | Timed out |
|---|---|---|---|---|---|---|
| Chosen | density 0.80, wind 10% | 2000 | 70.6 | 29.4 | 0.0 | 0.0 |
| Chosen | density 0.80, no wind | 2000 | 83.5 | 16.5 | 0.1 | 0.0 |
| Chosen | density 0.80, wind 20% | 2000 | 48.4 | 51.6 | 0.0 | 0.0 |
| Last snapshot | density 0.80, wind 10% | 2000 | 70.3 | 29.6 | 0.0 | 0.0 |
| Last snapshot | density 0.80, no wind | 2000 | 81.8 | 18.1 | 0.1 | 0.0 |
| Last snapshot | density 0.80, wind 20% | 2000 | 48.0 | 52.0 | 0.0 | 0.0 |
