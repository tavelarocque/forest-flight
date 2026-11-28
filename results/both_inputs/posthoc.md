# Milestone 20: exploratory checks

Written after the results existed. None of this was pre-registered and none of it is a result of the milestone. Nothing was flown for it: every number comes from `results.jsonl`.

## 1. The files

- 1020 distinct cells (pre-registered: 600 validation and 420 test). Every flight ends in exactly one of success, crash, out of bounds or timeout: yes.
- Validation forests start at [25000000], test forests at [26000000].
- Snapshots kept by the staged rule: both, trained on the truth: 6, 10, 10, 3, 10, 6, 6, 8, 9, 10; both, trained on the estimate: 6, 4, 8, 10, 5, 7, 5, 6, 8, 6.

## 2. Validation, snapshot by snapshot

Validation forests at density 0.50 with wind at 10%, flown with the estimate at 0.02 m/s, mean over the ten runs. Passing means at least 90% on both blocked-sensor checks.

| Group | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| both, trained on the truth | 27.5 | 55.7 | 67.8 | 81.1 | 85.2 | 88.7 | 88.4 | 89.5 | 88.7 | 90.8 |
| both, trained on the estimate | 32.3 | 48.5 | 68.0 | 78.8 | 84.2 | 86.7 | 87.2 | 87.7 | 86.7 | 87.8 |
| both, trained on the truth, runs passing both checks | 0 | 6 | 8 | 8 | 10 | 10 | 10 | 10 | 10 | 10 |
| both, trained on the estimate, runs passing both checks | 0 | 2 | 9 | 9 | 10 | 10 | 10 | 10 | 10 | 10 |

## 3. Are the differences between groups more than chance?

The kept snapshots of two groups dealt into two random groups of the same sizes, 20,000 times. The count is how often the random difference was at least as large as the real one, in either direction. Forests are held fixed, so this understates forest-to-forest variation (milestone 19).

| Comparison | Condition | Real difference | Random deals as large |
|---|---|---|---|
| both, trained on the estimate against velocity history | dense, calm | -0.8 | 16810 of 20,000 |
| both, trained on the estimate against velocity history | dense, wind 10% | +2.5 | 9542 of 20,000 |
| both, trained on the estimate against velocity history | dense, wind 20% | +8.6 | 182 of 20,000 |
| both, trained on the estimate against velocity history | dense, wind 10%, motors at 110 ms | +2.3 | 11381 of 20,000 |
| both, trained on the truth against velocity history | dense, calm | +4.8 | 5107 of 20,000 |
| both, trained on the truth against velocity history | dense, wind 10% | +9.4 | 834 of 20,000 |
| both, trained on the truth against velocity history | dense, wind 20% | +14.6 | 50 of 20,000 |
| both, trained on the truth against velocity history | dense, wind 10%, motors at 110 ms | +9.8 | 799 of 20,000 |
| both, trained on the truth against both, trained on the estimate | dense, calm | +5.5 | 1887 of 20,000 |
| both, trained on the truth against both, trained on the estimate | dense, wind 10% | +6.9 | 1100 of 20,000 |
| both, trained on the truth against both, trained on the estimate | dense, wind 20% | +6.0 | 2700 of 20,000 |
| both, trained on the truth against both, trained on the estimate | dense, wind 10%, motors at 110 ms | +7.5 | 911 of 20,000 |
| both, trained on the truth against both, trained on the estimate | dense, wind 20%, wind input blank | -1.0 | 15400 of 20,000 |
| both, trained on the truth against wind input, trained on the truth | dense, calm | +9.0 | 456 of 20,000 |
| both, trained on the truth against wind input, trained on the truth | dense, wind 20% | +9.7 | 552 of 20,000 |
| wind input, trained on the truth against velocity history | dense, wind 20% | +4.9 | 3338 of 20,000 |
| both, trained on the estimate, input blank, against velocity history | dense, wind 20% | -6.6 | 927 of 20,000 |
| both, trained on the estimate, input blank, against ordinary | dense, wind 20% | +3.8 | 4630 of 20,000 |

## 4. Spread across runs

Kept snapshot of each run, success in percent: lowest to highest, and the standard deviation across runs.

| Group | Dense, calm | Dense, wind 10% | Dense, wind 20% | Dense, wind 10%, motors at 110 ms |
|---|---|---|---|---|
| ordinary | 36.0 to 90.5 (sd 12.3) | 27.0 to 77.0 (sd 10.8) | 18.0 to 53.5 (sd 8.5) |  |
| velocity history | 54.0 to 86.5 (sd 9.0) | 48.5 to 82.5 (sd 9.1) | 31.0 to 57.0 (sd 7.3) | 45.0 to 81.0 (sd 10.5) |
| wind input, trained on the truth | 57.5 to 80.0 (sd 6.9) | 50.5 to 79.0 (sd 7.4) | 39.0 to 68.0 (sd 7.4) | 42.0 to 73.0 (sd 8.5) |
| both, trained on the truth | 60.5 to 91.0 (sd 8.9) | 54.0 to 91.0 (sd 10.0) | 40.5 to 76.0 (sd 10.3) | 54.0 to 83.0 (sd 8.7) |
| both, trained on the estimate | 67.0 to 80.0 (sd 4.1) | 66.0 to 76.5 (sd 3.7) | 48.0 to 66.5 (sd 6.4) | 58.0 to 74.0 (sd 6.5) |

## 5. The first reading, applied to the group trained on the truth

The pre-registered reading named the group trained on the estimate. Applied afterwards, with the same bars, to the group trained on the truth and flown with the estimate:

- Against the velocity history: +4.8 calm, +9.4 at 10%, +9.8 at 110 ms, +14.6 at 20%. Blank at 20%: 40.7% against 38.0% for the ordinary policy. Every bar met: yes.

## 6. How flights end at density 0.80

Share of all flights of the kept snapshots, in percent.

| Group | Condition | Flights | Success | Crash | Out of bounds | Timed out |
|---|---|---|---|---|---|---|
| ordinary | dense, calm | 4000 | 70.5 | 29.4 | 0.1 | 0.0 |
| velocity history | dense, calm | 2000 | 74.8 | 25.1 | 0.1 | 0.0 |
| wind input, trained on the truth | dense, calm | 2000 | 70.6 | 29.1 | 0.0 | 0.2 |
| both, trained on the truth | dense, calm | 2000 | 79.6 | 20.4 | 0.1 | 0.0 |
| both, trained on the estimate | dense, calm | 2000 | 74.0 | 25.8 | 0.1 | 0.0 |
| ordinary | dense, wind 20% | 4000 | 38.0 | 61.8 | 0.2 | 0.0 |
| velocity history | dense, wind 20% | 2000 | 48.3 | 51.5 | 0.1 | 0.1 |
| wind input, trained on the truth | dense, wind 20% | 2000 | 53.1 | 46.6 | 0.2 | 0.1 |
| both, trained on the truth | dense, wind 20% | 2000 | 62.9 | 37.0 | 0.1 | 0.0 |
| both, trained on the estimate | dense, wind 20% | 2000 | 56.9 | 43.0 | 0.1 | 0.0 |
| wind input, trained on the truth | dense, wind 20%, wind input blank | 2000 | 22.0 | 76.5 | 1.5 | 0.0 |
| both, trained on the truth | dense, wind 20%, wind input blank | 2000 | 40.7 | 58.5 | 0.8 | 0.0 |
| both, trained on the estimate | dense, wind 20%, wind input blank | 2000 | 41.7 | 58.2 | 0.1 | 0.0 |

## 7. What the velocity history does for a blank input

Dense forest, wind 20%. A blank input against the velocity-history group, and against the same policies with the estimate.

| Group | Blank | Blank minus velocity history | Estimate 0.02 minus blank, same policies |
|---|---|---|---|
| wind input, trained on the truth | 22.0 | -26.3 (3.0) | +31.1 (2.3) |
| both, trained on the truth | 40.7 | -7.6 (3.4) | +22.1 (2.5) |
| both, trained on the estimate | 41.7 | -6.6 (3.1) | +15.2 (1.3) |

## 8. The same old snapshots on two sets of forests

Milestone 19 forests (from 22,000,000) against this milestone's (from 26,000,000). Same snapshots, same settings.

| Group | Calm, m19 | Calm, m20 | Wind 10%, m19 | Wind 10%, m20 | Wind 20%, m19 | Wind 20%, m20 |
|---|---|---|---|---|---|---|
| ordinary | 68.5 | 70.5 | 60.9 | 60.5 | 37.5 | 38.0 |
| velocity history | 75.2 | 74.8 | 67.3 | 67.7 | 46.4 | 48.3 |
| wind input, trained on the truth, estimate 0.02 m/s | 69.8 | 70.6 | 63.8 | 66.3 | 55.8 | 53.1 |

F8's quantity, the told group with the estimate minus the velocity history at 20%: +9.4 on the milestone 19 forests, +4.9 on these.

