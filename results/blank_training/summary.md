# Blank flights without noise: results

One new group of 10 runs, 10 snapshots each, the snapshot of each run chosen by the staged rule on milestone 20's validation forests flown with the wind estimate, then flown on milestone 20's test forests. The other groups are milestone 20's, read from results/both_inputs/ at the snapshots it used. 200 test forests per cell from seed 26,000,000. Success in percent, mean over the runs of a group. 70 ms of motor lag unless stated. The wind input is the estimate from a velocity with 0.02 m/s of error unless the condition says otherwise. Policies without a wind input repeat their score in brackets where only the input changes.

## Success

| Group | dense, calm | dense, wind 10% | dense, wind 20% | dense, wind 20%, velocity error 0.05 m/s | dense, wind 20%, told the true wind | dense, wind 20%, wind input blank | dense, wind 10%, wind input blank | sparse, wind 10% | sparse, left 5 blocked, wind 10% | dense, wind 10%, motors at 110 ms | average with an input |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ordinary (20) | 70.5 | 60.5 | 38.0 | (38.0) | (38.0) | (38.0) | (60.5) |  |  |  |  |
| velocity history (10) | 74.8 | 67.7 | 48.3 | (48.3) | (48.3) | (48.3) | (67.7) | 98.7 | 98.9 | 63.0 | 63.5 |
| wind input, trained on the truth (10) | 70.6 | 66.3 | 53.1 | 53.5 | 62.4 | 22.0 | 49.8 | 98.7 | 97.5 | 60.9 |  |
| both, trained on the truth (10) | 79.6 | 77.1 | 62.9 | 64.0 | 68.1 | 40.7 | 69.5 | 99.2 | 98.9 | 72.8 | 73.1 |
| both, trained on the estimate (10) | 74.0 | 70.2 | 56.9 | 57.4 | 62.0 | 41.7 | 64.7 | 99.2 | 98.8 | 65.3 | 66.6 |
| both, trained on the truth with blank flights (10) | 79.0 | 73.6 | 63.0 | 62.9 | 67.2 | 41.4 | 68.4 | 99.6 | 99.5 | 69.1 | 71.2 |

Average with an input: each run's mean over dense calm, wind 10%, wind 20% and wind 10% with motors at 110 ms, all with the estimate.

## Spread across runs of the new group

- dense, calm: 72.0 to 88.5, standard deviation 5.5
- dense, wind 20%: 56.5 to 77.0, standard deviation 6.6
- dense, wind 20%, wind input blank: 35.0 to 49.0, standard deviation 4.3
- average: 66.0 to 81.0, standard deviation 5.2

## Differences between groups

With the standard error for two separate groups of runs.

| Comparison | dense, calm | dense, wind 10% | dense, wind 20% | dense, wind 20%, velocity error 0.05 m/s | dense, wind 20%, told the true wind | dense, wind 20%, wind input blank | dense, wind 10%, wind input blank | sparse, wind 10% | sparse, left 5 blocked, wind 10% | dense, wind 10%, motors at 110 ms | average with an input |
|---|---|---|---|---|---|---|---|---|---|---|---|
| both, trained on the truth with blank flights minus both, trained on the truth | -0.6 (3.3) | -3.5 (3.8) | +0.1 (3.9) | -1.1 (3.4) | -0.9 (4.1) | +0.7 (2.8) | -1.1 (3.6) | +0.4 (0.3) | +0.6 (0.5) | -3.8 (3.0) | -1.9 (3.4) |
| both, trained on the truth with blank flights minus both, trained on the estimate | +4.9 (2.2) | +3.4 (2.5) | +6.1 (2.9) | +5.5 (2.6) | +5.2 (2.8) | -0.3 (2.4) | +3.7 (2.4) | +0.4 (0.2) | +0.8 (0.4) | +3.8 (2.4) | +4.6 (2.2) |
| both, trained on the truth with blank flights minus velocity history | +4.2 (3.3) | +5.9 (3.6) | +14.7 (3.1) | +14.6 (3.0) | +18.9 (3.3) | -6.9 (2.7) | +0.7 (3.3) | +0.9 (0.4) | +0.6 (0.5) | +6.1 (3.5) | +7.7 (3.2) |
| both, trained on the truth minus both, trained on the estimate | +5.5 (3.1) | +6.9 (3.4) | +6.0 (3.8) | +6.6 (3.2) | +6.0 (3.6) | -1.0 (3.1) | +4.8 (3.7) | +0.0 (0.2) | +0.1 (0.6) | +7.5 (3.4) | +6.5 (3.3) |

## Inside each group: what a blank input costs

Dense forest, wind 20%: the estimate at 0.02 m/s minus the input blank, policy by policy, mean and standard error.

- both, trained on the truth with blank flights: +21.6 (1.9)
- both, trained on the truth: +22.1 (2.5)
- both, trained on the estimate: +15.2 (1.3)

## Faults, and which snapshots were kept

- Sparse forest with wind 10%: 99.6% (98.5 to 100.0).
- Runs that cope with the left five beams blocked in that wind (at least 90% of flights): 10 of 10.
- Snapshot kept in each run: 10, 9, 8, 8, 9, 9, 8, 6, 5, 6.

## Scorecard against docs/prereg_m21.md

| Prediction | Verdict | Measured |
|---|---|---|
| G1: truth_blank at least 3 points above both_estimate on the average with an input | Held | +4.56 (2.2) |
| G2: truth_blank no more than 3 points below both_truth on the average with an input | Held | -1.94 (3.4) |
| G3: input blank in a 20% wind, truth_blank no more than 5 points above both_truth | Held | +0.70 (2.8) |
| G4: the paired cost of a blank input at 20% wind at least 3 points smaller for truth_blank than for both_truth | Wrong | +0.55 (3.1): 21.6 against 22.1 |
| G5: truth_blank at least 8 points above the velocity history in a 20% wind | Held | +14.70 (3.1) |
| G6: truth_blank no more than 3 points below the velocity history in calm air | Held | +4.15 (3.3) |
| G7: at least 97% in sparse forest with wind, copes with the left sensor blocked in at least 9 of 10 runs | Held | 99.6%, 10 of 10 |
| G8: told the true wind in a 20% wind, truth_blank no more than 3 points below both_truth | Held | -0.90 (4.1) |

The noise in the estimate, not the blank flights, is what cost both_estimate its skill (truth_blank at least 3 above both_estimate and no more than 3 below both_truth, on the average with an input): yes. +4.6 and -1.9.
The blank flights are what cost it (truth_blank at least 3 below both_truth and no more than 3 above both_estimate): no. -1.9 and +4.6.
Unresolved: no.
Averages with an input: truth_blank 71.2 (1.6), both_truth 73.1 (2.9), both_estimate 66.6 (1.5). Each readout's bars are about one standard error.
