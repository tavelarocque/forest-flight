# Milestone 21: exploratory checks

Written after the results existed. None of this was pre-registered and none of it is a result of the milestone. Nothing was flown for it: every number comes from `results/blank_training/results.jsonl` and `results/both_inputs/results.jsonl`.

## 1. The files

- 400 distinct cells (pre-registered: 300 validation and 100 test). Every flight ends in exactly one of success, crash, out of bounds or timeout: yes.
- Validation forests start at [25000000], test forests at [26000000].
- Snapshots kept by the staged rule: 10, 9, 8, 8, 9, 9, 8, 6, 5, 6.

## 2. Validation, snapshot by snapshot

Validation forests at density 0.50 with wind at 10%, flown with the estimate at 0.02 m/s, mean over the ten runs. Passing means at least 90% on both blocked-sensor checks.

| Group | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| both, trained on the truth | 27.5 | 55.7 | 67.8 | 81.1 | 85.2 | 88.7 | 88.4 | 89.5 | 88.7 | 90.8 |
| both, trained on the truth with blank flights | 30.3 | 51.6 | 72.8 | 83.7 | 86.1 | 86.8 | 84.8 | 86.8 | 91.2 | 87.5 |
| both, trained on the estimate | 32.3 | 48.5 | 68.0 | 78.8 | 84.2 | 86.7 | 87.2 | 87.7 | 86.7 | 87.8 |
| both, trained on the truth, runs passing both checks | 0 | 6 | 8 | 8 | 10 | 10 | 10 | 10 | 10 | 10 |
| both, trained on the truth with blank flights, runs passing both checks | 0 | 3 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 |
| both, trained on the estimate, runs passing both checks | 0 | 2 | 9 | 9 | 10 | 10 | 10 | 10 | 10 | 10 |

## 3. Are the differences between groups more than chance?

The kept snapshots of two groups dealt into two random groups of ten, 20,000 times. The count is how often the random difference was at least as large as the real one, in either direction. Forests are held fixed, so this understates forest-to-forest variation.

| Comparison | Condition | Real difference | Random deals as large |
|---|---|---|---|
| both, trained on the truth with blank flights against both, trained on the estimate | average | +4.6 | 1108 of 20,000 |
| both, trained on the truth with blank flights against both, trained on the estimate | dense, calm | +4.9 | 700 of 20,000 |
| both, trained on the truth with blank flights against both, trained on the estimate | dense, wind 10% | +3.4 | 3765 of 20,000 |
| both, trained on the truth with blank flights against both, trained on the estimate | dense, wind 20% | +6.1 | 1035 of 20,000 |
| both, trained on the truth with blank flights against both, trained on the estimate | dense, wind 10%, motors at 110 ms | +3.8 | 2628 of 20,000 |
| both, trained on the truth with blank flights against both, trained on the estimate | dense, wind 20%, wind input blank | -0.3 | 18310 of 20,000 |
| both, trained on the truth with blank flights against both, trained on the truth | average | -1.9 | 11633 of 20,000 |
| both, trained on the truth with blank flights against both, trained on the truth | dense, calm | -0.6 | 17302 of 20,000 |
| both, trained on the truth with blank flights against both, trained on the truth | dense, wind 10% | -3.5 | 7692 of 20,000 |
| both, trained on the truth with blank flights against both, trained on the truth | dense, wind 20% | +0.1 | 19575 of 20,000 |
| both, trained on the truth with blank flights against both, trained on the truth | dense, wind 10%, motors at 110 ms | -3.8 | 4658 of 20,000 |
| both, trained on the truth with blank flights against both, trained on the truth | dense, wind 20%, wind input blank | +0.7 | 16380 of 20,000 |
| both, trained on the truth with blank flights against velocity history | average | +7.7 | 391 of 20,000 |
| both, trained on the truth with blank flights against velocity history | dense, calm | +4.2 | 4942 of 20,000 |
| both, trained on the truth with blank flights against velocity history | dense, wind 10% | +5.9 | 2452 of 20,000 |
| both, trained on the truth with blank flights against velocity history | dense, wind 20% | +14.7 | 2 of 20,000 |
| both, trained on the truth with blank flights against velocity history | dense, wind 10%, motors at 110 ms | +6.1 | 2159 of 20,000 |

## 4. Spread across runs

Kept snapshot of each run, success in percent: lowest to highest, and the standard deviation across runs.

| Group | Average with an input | Dense, calm | Dense, wind 20% | Dense, wind 20%, input blank |
|---|---|---|---|---|
| velocity history | 44.6 to 75.4 (sd 8.6) | 54.0 to 86.5 (sd 9.0) | 31.0 to 57.0 (sd 7.3) | 31.0 to 57.0 (sd 7.3) |
| both, trained on the truth | 52.2 to 83.8 (sd 9.2) | 60.5 to 91.0 (sd 8.9) | 40.5 to 76.0 (sd 10.3) | 25.5 to 52.5 (sd 7.7) |
| both, trained on the truth with blank flights | 66.0 to 81.0 (sd 5.2) | 72.0 to 88.5 (sd 5.5) | 56.5 to 77.0 (sd 6.6) | 35.0 to 49.0 (sd 4.3) |
| both, trained on the estimate | 59.9 to 74.1 (sd 4.6) | 67.0 to 80.0 (sd 4.1) | 48.0 to 66.5 (sd 6.4) | 33.0 to 53.0 (sd 6.3) |

## 5. Cost of the estimate and of a blank input, policy by policy

Dense forest, wind 20%: each condition minus the same policies told the true wind. Mean and standard error over ten runs.

| Group | Estimate 0.02 m/s | Estimate 0.05 m/s | Input blank | Wind 10%: blank minus estimate 0.02 m/s |
|---|---|---|---|---|
| both, trained on the truth | -5.2 (1.1) | -4.0 (1.3) | -27.4 (2.6) | -7.5 (1.0) |
| both, trained on the truth with blank flights | -4.2 (1.6) | -4.3 (1.3) | -25.8 (2.7) | -5.2 (1.3) |
| both, trained on the estimate | -5.1 (1.4) | -4.7 (1.0) | -20.4 (1.8) | -5.4 (1.0) |

## 6. Milestone 20's first reading, applied to truth_blank

Applied afterwards, with the same bars as milestone 20's first readout:

- Against the velocity history: +4.2 calm, +5.9 at 10%, +6.1 at 110 ms, +14.7 at 20%. Blank at 20%: 41.4% against 38.0% for the ordinary policy. Every bar met: yes.

## 7. How flights end at density 0.80

Share of all 2,000 flights of the ten kept snapshots of `truth_blank`, in percent.

| Condition | Flights | Success | Crash | Out of bounds | Timed out |
|---|---|---|---|---|---|
| dense, calm | 2000 | 79.0 | 21.1 | 0.0 | 0.0 |
| dense, wind 10% | 2000 | 73.6 | 26.4 | 0.0 | 0.0 |
| dense, wind 20% | 2000 | 63.0 | 36.9 | 0.1 | 0.0 |
| dense, wind 20%, wind input blank | 2000 | 41.4 | 58.4 | 0.2 | 0.0 |
