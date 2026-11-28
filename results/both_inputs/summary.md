# The velocity history and the wind input together: results

Two new groups of 10 runs, 10 snapshots each, the snapshot of each run chosen by the staged rule on validation forests flown with the wind estimate. Three groups from milestone 18 at the snapshots it chose. 200 test forests per cell. Success in percent, mean over the runs of a group. 70 ms of motor lag unless stated. Wind is a share of the vehicle's weight. The wind input is the estimate from a velocity with 0.02 m/s of error unless the condition says otherwise; the estimate is smoothed over 0.2 s and assumes 70 ms of motor lag. Policies without a wind input fly the conditions that only change that input exactly as they fly the same air without it, so those cells repeat their score in brackets.

## Success

| Group | dense, calm | dense, wind 10% | dense, wind 20% | dense, wind 20%, velocity error 0.05 m/s | dense, wind 20%, told the true wind | dense, wind 20%, wind input blank | dense, wind 10%, wind input blank | sparse, wind 10% | sparse, left 5 blocked, wind 10% | dense, wind 10%, motors at 110 ms |
|---|---|---|---|---|---|---|---|---|---|---|
| ordinary (20) | 70.5 | 60.5 | 38.0 | (38.0) | (38.0) | (38.0) | (60.5) |  |  |  |
| velocity history (10) | 74.8 | 67.7 | 48.3 | (48.3) | (48.3) | (48.3) | (67.7) | 98.7 | 98.9 | 63.0 |
| wind input, trained on the truth (10) | 70.6 | 66.3 | 53.1 | 53.5 | 62.4 | 22.0 | 49.8 | 98.7 | 97.5 | 60.9 |
| both, trained on the truth (10) | 79.6 | 77.1 | 62.9 | 64.0 | 68.1 | 40.7 | 69.5 | 99.2 | 98.9 | 72.8 |
| both, trained on the estimate (10) | 74.0 | 70.2 | 56.9 | 57.4 | 62.0 | 41.7 | 64.7 | 99.2 | 98.8 | 65.3 |

## Differences between groups

With the standard error for two separate groups of runs.

| Comparison | dense, calm | dense, wind 10% | dense, wind 20% | dense, wind 20%, velocity error 0.05 m/s | dense, wind 20%, told the true wind | dense, wind 20%, wind input blank | dense, wind 10%, wind input blank | sparse, wind 10% | sparse, left 5 blocked, wind 10% | dense, wind 10%, motors at 110 ms |
|---|---|---|---|---|---|---|---|---|---|---|
| both, trained on the estimate minus velocity history | -0.8 (3.1) | +2.5 (3.1) | +8.6 (3.1) | +9.1 (2.9) | +13.8 (2.7) | -6.6 (3.1) | -3.0 (3.4) | +0.5 (0.4) | -0.1 (0.5) | +2.3 (3.9) |
| both, trained on the estimate minus both, trained on the truth | -5.5 (3.1) | -6.9 (3.4) | -6.0 (3.8) | -6.6 (3.2) | -6.0 (3.6) | +1.0 (3.1) | -4.8 (3.7) | -0.0 (0.2) | -0.1 (0.6) | -7.5 (3.4) |
| both, trained on the truth minus wind input, trained on the truth | +9.0 (3.6) | +10.8 (3.9) | +9.7 (4.0) | +10.5 (3.8) | +5.7 (4.3) | +18.7 (3.1) | +19.8 (4.3) | +0.5 (0.3) | +1.5 (0.9) | +11.9 (3.8) |
| both, trained on the estimate minus wind input, trained on the truth | +3.5 (2.5) | +3.9 (2.6) | +3.8 (3.1) | +3.9 (3.1) | -0.3 (3.1) | +19.7 (2.8) | +14.9 (3.3) | +0.5 (0.3) | +1.3 (0.8) | +4.4 (3.4) |
| wind input, trained on the truth minus velocity history | -4.2 (3.6) | -1.4 (3.7) | +4.9 (3.3) | +5.2 (3.5) | +14.1 (3.6) | -26.3 (3.0) | -17.9 (4.0) | +0.0 (0.4) | -1.5 (0.8) | -2.1 (4.3) |
| both, trained on the estimate minus ordinary | +3.5 (3.0) | +9.7 (2.7) | +18.9 (2.8) | +19.4 (2.5) | +24.1 (2.4) | +3.8 (2.8) | +4.2 (3.0) |  |  |  |

## Inside each group with a wind input

Same policies and forests, dense forest with wind at 20%, against the same policies told the true wind. Mean of the differences policy by policy, with its standard error.

| Group | Estimate, 0.02 m/s | Estimate, 0.05 m/s | Input blank | Wind 10%: input blank against the estimate |
|---|---|---|---|---|
| wind input, trained on the truth | -9.2 (1.0) | -8.8 (1.2) | -40.4 (2.8) | -16.5 (2.4) |
| both, trained on the truth | -5.2 (1.1) | -4.0 (1.3) | -27.4 (2.6) | -7.5 (1.0) |
| both, trained on the estimate | -5.1 (1.4) | -4.7 (1.0) | -20.4 (1.8) | -5.4 (1.0) |

## Faults, and which snapshots were kept

| Group | Sparse, wind 10% | Runs that cope with the left sensor blocked in wind | Snapshot kept |
|---|---|---|---|
| velocity history | 98.7 | 10 of 10 | chosen in milestone 18 |
| wind input, trained on the truth | 98.7 | 10 of 10 | chosen in milestone 18 |
| both, trained on the truth | 99.2 | 10 of 10 | 6, 10, 10, 3, 10, 6, 6, 8, 9, 10 |
| both, trained on the estimate | 99.2 | 10 of 10 | 6, 4, 8, 10, 5, 7, 5, 6, 8, 6 |

## Scorecard against docs/prereg_m20.md

| Prediction | Verdict | Measured |
|---|---|---|
| F1: both inputs, trained on the estimate, no more than 3 points below the velocity history in calm air | Held | -0.8 (3.1): 74.0% against 74.8% |
| F2: at least 8 points above the velocity history with wind at 20% | Held | +8.6 (3.1): 56.9% against 48.3% |
| F3: at least as good as the velocity history with wind at 10% | Held | +2.5 (3.1): 70.2% against 67.7% |
| F4: with the wind input blank in a 20% wind, no more than 5 points below the velocity history | Wrong | -6.6 (3.1): 41.7% |
| F5: trained on the truth instead, the blank input leaves it at least 10 points below the velocity history in a 20% wind | Wrong | -7.6 (3.4): 40.7% |
| F6: going from the true wind to the estimate at 0.05 m/s costs the group trained on the estimate at least 3 points less than the group trained on the truth, in a 20% wind | Wrong | -0.6 (1.7): -4.7 against -4.0 |
| F7: trained on the estimate, it keeps at least 97% in sparse forest with wind and copes with the left sensor blocked in at least 9 of 10 runs | Held | 99.2%, 10 of 10 |
| F8: replication: the wind input trained on the truth, flown with the estimate, is at least 5 points above the velocity history with wind at 20% | Wrong | +4.9 (3.3) |

One policy is now the best usable recipe in every condition tested (trained on the estimate: no more than 2 points below the velocity history in calm air, at least as good with wind at 10% and with motors at 110 ms, at least 5 points better with wind at 20%, and with its wind input blank still at least as good as the ordinary policy in a 20% wind): yes. Against the velocity history: -0.8 calm, +2.5 at 10%, +2.3 at 110 ms, +8.6 at 20%. Blank at 20%: 41.7% against 38.0% for the ordinary policy.
Training on the estimate with the input sometimes blank removes the collapse (with the input blank in a 20% wind, at least 10 points above the same recipe trained on the truth): no. +1.0 (3.1).
The velocity history adds to the wind input (trained on the truth and flown with the estimate, at least 3 points above the wind input alone in calm air and no worse with wind at 20%): yes. +9.0 (3.6) calm, +9.7 (4.0) at 20%.
