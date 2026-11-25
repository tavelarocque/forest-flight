# Selection test results

10 new policies. Selection forests start at seed 3,000,000, test forests at 4,000,000. Success rate in percent, 200 forests per cell.

## Every policy, every cell

| Cell | s10 | s11 | s12 | s13 | s14 | s15 | s16 | s17 | s18 | s19 |
|---|---|---|---|---|---|---|---|---|---|---|
| select 0.15 (in training range) | 99.5 | 99.5 | 100.0 | 98.0 | 100.0 | 100.0 | 99.5 | 99.0 | 100.0 | 100.0 |
| select 0.30 | 99.5 | 98.0 | 97.5 | 95.5 | 99.0 | 98.5 | 95.5 | 94.5 | 99.5 | 97.5 |
| select 0.50 | 89.0 | 95.5 | 92.0 | 84.5 | 94.5 | 92.0 | 85.0 | 79.0 | 96.0 | 87.5 |
| test 0.80 | 76.5 | 80.5 | 77.0 | 81.5 | 84.5 | 58.5 | 58.5 | 52.0 | 83.5 | 68.0 |
| test left half of fan dead, density 0.15 | 77.0 | 85.5 | 98.0 | 98.0 | 93.0 | 99.0 | 99.5 | 88.5 | 83.5 | 90.5 |
| test centre 5 beams dead, density 0.15 | 84.5 | 76.0 | 90.0 | 87.5 | 78.0 | 88.0 | 85.5 | 88.0 | 75.5 | 85.5 |
| last training log line, success % | 100.0 | 100.0 | 100.0 | 98.0 | 100.0 | 99.0 | 99.0 | 100.0 | 100.0 | 100.0 |

## The pick

Each rule looks only at the selection score at one density and takes the highest. The pre-registered rule breaks a tie by the higher score at 0.30, then by the lowest seed number. For the other two rules a tie is left as a tie, and the figure shown is the average over the tied policies.

| Selection rule | Policies at the top score | Success at 0.80 | Place among the 10 at 0.80 | Above the median (76.8) | Below the best (84.5) |
|---|---|---|---|---|---|
| select 0.15 (in training range) | s12, s14, s15, s18, s19 | 74.3 | - | -2.5 | 10.2 |
| select 0.30 | s10, s18 | 80.0 | - | +3.2 | 4.5 |
| select 0.50 (the pre-registered rule) | s18 | 83.5 | 2 | +6.8 | 1.0 |

Top three by the pre-registered rule: s18, s11, s14. Their mean at 0.80 is 82.8 against 67.4 for the other 7, a gap of +15.4. 2 of them are among the best three at 0.80 (s14, s18, s13).

## Does the selection score rank the policies?

Rank correlation across policies, with the chance that a shuffled pairing does at least as well.

| Selection score | Against | Rank correlation | Chance by luck | Range of the selection score |
|---|---|---|---|---|
| select 0.15 (in training range) | test 0.80 | +0.23 | 0.258 | 2.0 |
| select 0.30 | test 0.80 | +0.52 | 0.064 | 5.0 |
| select 0.50 | test 0.80 | +0.62 | 0.029 | 17.0 |
| select 0.50 | test left half of fan dead, density 0.15 | -0.32 | 0.825 | 17.0 |
| select 0.50 | test centre 5 beams dead, density 0.15 | -0.60 | 0.967 | 17.0 |

## Spread across the new policies

| Cell | Min | Median | Max | Range |
|---|---|---|---|---|
| select 0.15 (in training range) | 98.0 | 99.8 | 100.0 | 2.0 |
| select 0.30 | 94.5 | 97.8 | 99.5 | 5.0 |
| select 0.50 | 79.0 | 90.5 | 96.0 | 17.0 |
| test 0.80 | 52.0 | 76.8 | 84.5 | 32.5 |
| test left half of fan dead, density 0.15 | 77.0 | 91.8 | 99.5 | 22.5 |
| test centre 5 beams dead, density 0.15 | 75.5 | 85.5 | 90.0 | 14.5 |

## Scorecard against docs/prereg_m8.md

| Prediction | Verdict | Measured |
|---|---|---|
| P1: the pick is among the best three at 0.80 and at least 8 points above the median | Wrong | place 2, +6.8 |
| P2: the top three by selection beat the rest by at least 10 points at 0.80 | Held | +15.4 |
| P3: rank correlation of the 0.50 selection score with 0.80 is at least +0.60 | Held | +0.62 |
| P4: the in-range score cannot select: spread of 4 points or less, and a correlation at least 0.20 below the 0.50 score's | Held | spread 2.0, +0.23 against +0.62 |
| P5: the 0.50 score ranks better than the 0.30 score, and its pick does at least as well | Held | +0.62 against +0.52, picks 83.5 against 80.0 |
| P6: the selection score says nothing about sensor faults: both correlations below +0.50 | Held | -0.32 and -0.60 |
| P7: the lottery repeats: range at 0.80 of at least 25 points, median between 60 and 78 | Held | range 32.5, median 76.8 |

Supported only if P1, P2 and P3 all hold: no.
