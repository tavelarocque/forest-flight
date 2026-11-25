# Retraining results

Success rate in percent, 200 fresh forests per cell (seeds from 5,000,000), the same forests for every pilot in a row.

## Every group, every condition

Mean across policies, with the lowest and highest policy in brackets.

| Condition | Classical | Baseline, 20 policies | Trained on faults, 10 policies | Trained 2x as long, 10 policies | Trained 3x as long, 10 policies |
|---|---|---|---|---|---|
| density 0.15 (in training range) | 98.0 | 99.5 (98.0 to 100.0) | 99.3 (98.0 to 100.0) | 98.7 (94.5 to 100.0) | 99.1 (98.0 to 100.0) |
| density 0.30 | 88.0 | 97.1 (94.5 to 99.5) | 96.7 (92.5 to 99.5) | 94.5 (88.5 to 100.0) | 96.6 (88.5 to 99.5) |
| density 0.50 | 61.0 | 91.5 (80.5 to 98.0) | 86.0 (64.5 to 97.0) | 84.4 (72.0 to 97.0) | 91.0 (76.5 to 96.5) |
| density 0.80 | 20.0 | 70.3 (34.0 to 88.5) | 64.0 (30.5 to 88.0) | 59.2 (34.5 to 77.0) | 73.0 (50.0 to 86.0) |
| left half of fan dead | 87.5 | 87.1 (71.5 to 99.5) | 85.5 (74.5 to 95.0) | 86.9 (66.0 to 99.0) | 89.8 (74.0 to 100.0) |
| centre 5 beams dead | 81.5 | 79.8 (70.0 to 90.0) | 81.7 (76.5 to 90.0) | 78.2 (72.0 to 87.0) | 77.2 (64.5 to 83.5) |
| centre 5 beams frozen after 1 s | 85.5 | 82.9 (74.0 to 91.5) | 82.2 (69.0 to 91.0) | 80.2 (73.5 to 88.5) | 80.0 (76.5 to 86.0) |
| left 5 beams blocked | 0.0 | 66.8 (0.0 to 100.0) | 35.5 (0.0 to 95.0) | 67.0 (0.5 to 99.0) | 69.0 (0.0 to 99.5) |

## Arm F: trained on faults, against the baseline

| Condition | Baseline mean | Fault-trained mean | Difference | Standard error of the difference | Baseline spread (sd) | Fault-trained spread (sd) | Worst fault-trained | Baseline median |
|---|---|---|---|---|---|---|---|---|
| density 0.15 (in training range) | 99.5 | 99.3 | -0.2 | 0.3 | 0.5 | 0.7 | 98.0 | 99.5 |
| density 0.30 | 97.1 | 96.7 | -0.4 | 0.8 | 1.5 | 2.3 | 92.5 | 97.2 |
| density 0.50 | 91.5 | 86.0 | -5.5 | 3.1 | 4.6 | 9.3 | 64.5 | 92.5 |
| density 0.80 | 70.3 | 64.0 | -6.2 | 5.9 | 13.1 | 16.1 | 30.5 | 73.5 |
| left half of fan dead | 87.1 | 85.5 | -1.6 | 2.8 | 9.5 | 5.6 | 74.5 | 87.8 |
| centre 5 beams dead | 79.8 | 81.7 | +2.0 | 2.1 | 6.8 | 4.4 | 76.5 | 79.8 |
| centre 5 beams frozen after 1 s | 82.9 | 82.2 | -0.7 | 2.5 | 4.4 | 7.3 | 69.0 | 83.8 |
| left 5 beams blocked | 66.8 | 35.5 | -31.3 | 14.9 | 42.6 | 36.1 | 0.0 | 95.8 |

Every fault-trained policy:

| Condition | s20 | s21 | s22 | s23 | s24 | s25 | s26 | s27 | s28 | s29 |
|---|---|---|---|---|---|---|---|---|---|---|
| density 0.15 (in training range) | 99.5 | 99.5 | 100.0 | 98.0 | 99.5 | 99.5 | 98.5 | 98.5 | 100.0 | 100.0 |
| density 0.30 | 96.0 | 96.5 | 98.5 | 92.5 | 94.0 | 96.5 | 98.0 | 96.0 | 99.5 | 99.5 |
| density 0.50 | 83.0 | 93.0 | 90.0 | 64.5 | 77.0 | 90.0 | 86.5 | 90.5 | 88.5 | 97.0 |
| density 0.80 | 55.0 | 82.0 | 65.5 | 30.5 | 53.5 | 74.5 | 63.0 | 63.5 | 65.0 | 88.0 |
| left half of fan dead | 90.0 | 74.5 | 90.0 | 82.0 | 85.5 | 87.0 | 84.5 | 95.0 | 82.0 | 84.5 |
| centre 5 beams dead | 80.0 | 81.0 | 78.5 | 80.0 | 79.5 | 88.0 | 76.5 | 84.5 | 90.0 | 79.0 |
| centre 5 beams frozen after 1 s | 85.0 | 83.5 | 74.5 | 77.5 | 69.0 | 86.0 | 77.0 | 89.5 | 91.0 | 89.0 |
| left 5 beams blocked | 43.5 | 11.5 | 6.0 | 8.0 | 0.0 | 44.5 | 1.5 | 54.0 | 95.0 | 91.0 |

## Arm L: the same ten policies, trained on

Success at density 0.80 for each policy at its original length, at twice and at three times.

| Policy | s10 | s11 | s12 | s13 | s14 | s15 | s16 | s17 | s18 | s19 | Mean | Spread (sd) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1x | 77.0 | 81.0 | 83.0 | 77.0 | 77.5 | 62.5 | 60.5 | 54.5 | 84.0 | 63.0 | 72.0 | 10.7 |
| 2x | 43.5 | 77.0 | 73.0 | 58.5 | 66.0 | 53.0 | 70.0 | 70.5 | 46.5 | 34.5 | 59.2 | 14.4 |
| 3x | 70.5 | 50.0 | 73.5 | 57.0 | 83.0 | 73.5 | 84.5 | 67.5 | 86.0 | 84.0 | 73.0 | 12.2 |
| change, 1x to 3x | -6.5 | -31.0 | -9.5 | -20.0 | +5.5 | +11.0 | +24.0 | +13.0 | +2.0 | +21.0 | +0.9 | |

| Condition | Mean at 1x | Mean at 2x | Mean at 3x | Spread at 1x | Spread at 2x | Spread at 3x |
|---|---|---|---|---|---|---|
| density 0.15 (in training range) | 99.6 | 98.7 | 99.1 | 0.4 | 1.7 | 0.6 |
| density 0.30 | 97.1 | 94.5 | 96.6 | 1.4 | 3.7 | 3.0 |
| density 0.50 | 91.0 | 84.4 | 91.0 | 4.6 | 7.1 | 5.9 |
| density 0.80 | 72.0 | 59.2 | 73.0 | 10.7 | 14.4 | 12.2 |
| left half of fan dead | 89.8 | 86.9 | 89.8 | 8.7 | 10.2 | 8.3 |
| centre 5 beams dead | 81.7 | 78.2 | 77.2 | 7.0 | 5.0 | 6.1 |
| centre 5 beams frozen after 1 s | 83.0 | 80.2 | 80.0 | 5.2 | 4.1 | 2.9 |
| left 5 beams blocked | 63.0 | 67.0 | 69.0 | 45.3 | 40.6 | 46.8 |

Under-training explains the lottery at this scale only if the spread at 3x is at most half the spread at 1x and the mean rises by at least half the 1x spread: no.

## Scorecard against docs/prereg_m9.md

| Prediction | Verdict | Measured |
|---|---|---|
| F1: fault training closes at least half of the baseline's shortfall under each trained fault | Wrong | left half 85.5 against a bar of 93.3, centre 81.7 against 89.6 |
| F2: the worst fault-trained policy beats the baseline median under each trained fault | Wrong | left half 74.5 against 87.8, centre 76.5 against 79.8 |
| F3: no cost inside the training range: within 1.5 points of the baseline at 0.15 | Held | -0.2 |
| F4: a cost in dense forest: fault-trained mean at 0.80 below the baseline by more than one standard error | Held | -6.2, standard error 5.9 |
| F5: helps with a fault of a different kind on the same beams (frozen): closes at least a third of the shortfall | Wrong | 82.2 against a bar of 88.4 |
| F6: does not help with a fault unlike anything trained (blocked): no gain beyond one standard error | Held | -31.3, standard error 14.9 |
| F7: the dense-forest lottery remains: fault-trained spread at 0.80 at least half the baseline's | Held | sd 16.1 against 13.1, ratio 1.22 |
| L1: more training does not close the spread: sd at 0.80 at 3x is at least 0.6 of the sd at 1x | Held | 12.2 against 10.7, ratio 1.14 |
| L2: the mean at 0.80 moves by less than half the 1x spread | Held | +1.0 against a bar of 5.4 |
| L3: single policies drift: at least 3 of 10 change by more than 10 points at 0.80 | Held | 6 of 10 |
| L4: the ranking partly survives: rank correlation between 1x and 3x at 0.80 of at least +0.40 | Wrong | +0.08 |
| L5: nothing changes in range: every snapshot at least 97% at 0.15 | Wrong | lowest 94.5 |
