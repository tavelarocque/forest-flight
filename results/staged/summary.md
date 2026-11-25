# Staged selection results

10 training runs, 20 snapshots each. 200 forests per cell, except the two blocked-sensor validation checks, which use 50. Success rate in percent. Faults are flown at density 0.15. Snapshots from number 8 on count as mature.

## Where each test condition stands

| Test condition | Average mature snapshot | Last snapshot | Best possible | Mean span of mature snapshots | Runs spanning more than 15 points |
|---|---|---|---|---|---|
| density 0.80 | 64.8 | 61.0 | 85.2 | 45.3 | 10 of 10 |
| left 5 blocked | 60.7 | 61.2 | 91.8 | 83.2 | 9 of 10 |
| right 5 blocked | 59.5 | 76.0 | 96.3 | 78.5 | 9 of 10 |
| left half dead | 86.2 | 87.8 | 95.2 | 19.1 | 6 of 10 |
| right half dead | 89.6 | 89.1 | 96.8 | 17.1 | 5 of 10 |

## What each rule keeps

Mean success on the test forests for the snapshot each rule keeps. The last three columns count runs in which that snapshot copes with a blocked sensor, meaning at least 90% of test flights completed.

| Rule | density 0.80 | left 5 blocked | right 5 blocked | left half dead | right half dead | Copes, left | Copes, right | Copes, both |
|---|---|---|---|---|---|---|---|---|
| Last snapshot | 61.0 | 61.2 | 76.0 | 87.8 | 89.1 | 3 | 8 | 3 |
| Best at density 0.50 | 81.9 | 61.0 | 76.7 | 86.3 | 87.5 | 5 | 7 | 3 |
| Staged, left check only | 72.2 | 89.8 | 68.8 | 86.5 | 87.0 | 9 | 5 | 5 |
| Staged, both checks | 69.6 | 86.2 | 92.2 | 88.5 | 87.5 | 7 | 7 | 6 |
| Staged, both checks, stopping early | 69.6 | 86.2 | 92.2 | 88.5 | 87.5 | 7 | 7 | 6 |
| Average mature snapshot | 64.8 | 60.7 | 59.5 | 86.2 | 89.6 | 4.2 | 5.0 | 2.0 |
| Best possible, each condition alone | 85.2 | 91.8 | 96.3 | 95.2 | 96.8 | 9 | 9 | 6 |

## The staged rule, run by run

| Run | Snapshots passing both checks | Snapshot kept | Density 0.80: last | best at 0.50 | staged | best possible | Staged with left blocked | with right blocked |
|---|---|---|---|---|---|---|---|---|
| 2000 | 1 of 20 | ck 20 | 68.5 | 86.0 (ck 5) | 68.5 | 86.0 | 98.0 | 99.0 |
| 2100 | 4 of 20 | ck 16 | 70.5 | 84.0 (ck 16) | 84.0 | 86.5 | 98.0 | 99.0 |
| 2200 | 4 of 20 | ck 11 | 68.0 | 69.5 (ck 11) | 69.5 | 79.0 | 99.5 | 99.0 |
| 2300 | 0 of 20 | ck 13 | 35.0 | 87.0 (ck 12) | 76.5 | 87.0 | 81.0 | 91.5 |
| 2400 | 0 of 20 | ck 8 | 67.5 | 84.0 (ck 7) | 85.5 | 85.5 | 71.5 | 78.0 |
| 2500 | 7 of 20 | ck 9 | 61.0 | 75.0 (ck 13) | 83.5 | 83.5 | 100.0 | 99.5 |
| 2600 | 1 of 20 | ck 20 | 72.5 | 92.5 (ck 12) | 72.5 | 92.5 | 97.5 | 94.0 |
| 2700 | 0 of 20 | ck 9 | 52.5 | 78.0 (ck 6) | 63.5 | 87.0 | 95.0 | 83.0 |
| 2800 | 0 of 20 | ck 2 | 50.0 | 81.5 (ck 10) | 11.0 | 81.5 | 25.5 | 80.0 |
| 2900 | 9 of 20 | ck 6 | 64.5 | 81.5 (ck 6) | 81.5 | 84.0 | 95.5 | 99.5 |
| **Mean** | 2.6 | | 61.0 | 81.9 | 69.6 | 85.2 | 86.2 | 92.2 |

## Dense forest

- Keeping the best snapshot at density 0.50 changes the mean at density 0.80 by +20.9 points against the last snapshot (standard error 4.3), 86% of the gap to the best possible (24.2 points).
- The staged rule changes it by +8.6 points (standard error 6.6), which keeps 41% of that gain.
- Against choosing for dense forest alone, passing both checks first changes the mean at density 0.80 by -12.3 points (standard error 7.1).

## The two blocked-sensor faults

- Of 130 mature snapshots on the test forests: 26 cope with both sides, 29 with the left only, 39 with the right only, 36 with neither.
- Runs with no snapshot at all passing both validation checks: 4 of 10.
- The 50-forest validation check and the 200-forest test agree on pass or fail for 95% of snapshots on the left and 95% on the right.

## Faults the rule never validated on

The staged snapshot's success minus the average of that run's mature snapshots.

- left half dead: +2.4 points (standard error 1.5).
- right half dead: -2.2 points (standard error 2.5).

## Stopping early

The snapshots are replayed in the order they were saved. Training stops once at least 10 snapshots exist, the current staged choice passes both checks, and the next 6 snapshots have all failed to replace it.

| Run | Stops after snapshot | Keeps | Density 0.80: stopped | full staged rule | Copes with both: stopped | full |
|---|---|---|---|---|---|---|
| 2000 | 20 of 20 | ck 20 | 68.5 | 68.5 | yes | yes |
| 2100 | 20 of 20 | ck 16 | 84.0 | 84.0 | yes | yes |
| 2200 | 17 of 20 | ck 11 | 69.5 | 69.5 | yes | yes |
| 2300 | 20 of 20 | ck 13 | 76.5 | 76.5 | no | no |
| 2400 | 20 of 20 | ck 8 | 85.5 | 85.5 | no | no |
| 2500 | 15 of 20 | ck 9 | 83.5 | 83.5 | yes | yes |
| 2600 | 20 of 20 | ck 20 | 72.5 | 72.5 | yes | yes |
| 2700 | 20 of 20 | ck 9 | 63.5 | 63.5 | no | no |
| 2800 | 20 of 20 | ck 2 | 11.0 | 11.0 | no | no |
| 2900 | 12 of 20 | ck 6 | 81.5 | 81.5 | yes | yes |
| **Mean** | 18.4 (92% of the training) | | 69.6 | 69.6 | 6 | 6 |

## Scorecard against docs/prereg_m12.md

| Prediction | Verdict | Measured |
|---|---|---|
| P1: dense-forest skill drifts in the new runs: mature snapshots span more than 15 points in at least 7 of 10 | Held | 10 of 10, mean span 45.3 |
| P2: choosing by density 0.50 works again: at least half of the gap, and a gain of more than twice its standard error | Held | +20.9 of 24.2 points, standard error 4.3 |
| P3: choosing for dense forest alone does not protect against blocked sensors: copes with both in at most two runs more than the last snapshot | Held | 3 against 3 of 10 |
| P4: the staged snapshot copes with both blocked sensors in at least 7 of 10 runs | Wrong | 6 of 10 |
| P5: the staged rule keeps at least half of the dense-forest gain | Wrong | 41%, +8.6 of +20.9 points |
| P6: a check on the left side only leaves the right side open: its snapshot copes with the right sensor blocked in at least two runs fewer than the staged snapshot | Held | 5 against 7 of 10 |
| P7: no gain and no loss on the two faults never validated on, each within twice its standard error of the average mature snapshot | Held | left half dead +2.4 (1.5), right half dead -2.2 (2.5) |
| P8: stopping early costs little: within 3 points at density 0.80, at most one run fewer coping with both, and at most 90% of the training used on average | Wrong | +0.0 points against the full rule, 6 against 6 runs, 92% of the training, early in 3 of 10 runs |

Checkpoint selection repeats on new runs (P2): yes. A staged rule gives one snapshot that has both skills (P4 and P5): no.
