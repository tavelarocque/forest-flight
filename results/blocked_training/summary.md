# Blocked-beam training results

10 baseline runs and 10 blocked-trained runs, 20 snapshots each. 200 forests per cell, except the two blocked-sensor validation checks, which use 50. Success rate in percent. Faults are flown at density 0.15. Snapshots from number 8 on count as mature. Both arms fly the same forests.

## Does every run learn to cope with a blocked sensor?

Share of mature snapshots that complete at least 90% of test flights, and runs with at least one snapshot passing both validation checks.

| Arm | Left 5 blocked | Right 5 blocked | Each side on its own test | Both edges at once | Runs with a snapshot passing both checks |
|---|---|---|---|---|---|
| baseline | 42% | 50% | 20% | 15% | 6 of 10 |
| blocked-trained | 98% | 100% | 98% | 95% | 10 of 10 |

Mature snapshots coping with each side on its own test, run by run:

- baseline: 2, 5, 4, 0, 0, 7, 1, 0, 0, 7 of 13
- blocked-trained: 11, 13, 13, 13, 13, 13, 13, 13, 13, 13 of 13

## A typical mature snapshot

Mean over runs of each run's average mature snapshot. The last column is the difference between the arms with its standard error.

| Test condition | baseline | blocked-trained | Difference |
|---|---|---|---|
| density 0.80 | 64.8 | 75.8 | +11.0 (3.2) |
| left 5 blocked | 60.7 | 98.8 | +38.1 (8.6) |
| right 5 blocked | 59.5 | 99.2 | +39.7 (10.3) |
| both edges blocked | 29.3 | 96.3 | +67.0 (7.2) |
| left half dead | 86.2 | 88.0 | +1.8 (2.8) |
| density 0.15, no fault | 99.3 | 99.3 | +0.0 (0.2) |

## What each rule keeps

Mean success on the test forests for the snapshot each rule keeps, and the number of runs in which that snapshot copes with each blocked sensor on its own test.

### baseline

| Rule | density 0.80 | left 5 blocked | right 5 blocked | both edges blocked | left half dead | density 0.15, no fault | Copes with each side |
|---|---|---|---|---|---|---|---|
| Last snapshot | 61.0 | 61.2 | 76.0 | 31.1 | 87.8 | 99.3 | 3 of 10 |
| Best at density 0.50 | 81.9 | 61.0 | 76.7 | 18.4 | 86.3 | 99.8 | 3 of 10 |
| Staged, both checks | 79.0 | 72.5 | 83.3 | 38.4 | 86.8 | 99.8 | 6 of 10 |
| Staged, as scored in milestone 12 | 69.6 | 86.2 | 92.2 | 47.6 | 88.5 | 97.8 | 6 of 10 |
| Best possible, each condition alone | 85.2 | 91.8 | 96.3 | 88.0 | 95.2 | 100.0 | 6 of 10 |

### blocked-trained

| Rule | density 0.80 | left 5 blocked | right 5 blocked | both edges blocked | left half dead | density 0.15, no fault | Copes with each side |
|---|---|---|---|---|---|---|---|
| Last snapshot | 72.0 | 98.5 | 98.9 | 90.5 | 87.2 | 99.2 | 10 of 10 |
| Best at density 0.50 | 87.7 | 99.6 | 99.8 | 99.7 | 88.5 | 99.7 | 10 of 10 |
| Staged, both checks | 87.7 | 99.6 | 99.8 | 99.7 | 88.5 | 99.7 | 10 of 10 |
| Staged, as scored in milestone 12 | 87.7 | 99.6 | 99.8 | 99.7 | 88.5 | 99.7 | 10 of 10 |
| Best possible, each condition alone | 91.0 | 100.0 | 100.0 | 100.0 | 97.4 | 100.0 | 10 of 10 |

## Checkpoint selection inside each arm

| Arm | Gain of the best at density 0.50 over the last snapshot, at density 0.80 | Share of the gap | Share of that gain the staged rule keeps | Mean span of mature snapshots |
|---|---|---|---|---|
| baseline | +20.9 (4.3) | 86% | 86% | 45.3 |
| blocked-trained | +15.7 (4.9) | 83% | 100% | 38.0 |

## Scorecard against docs/prereg_m13.md

| Prediction | Verdict | Measured |
|---|---|---|
| B1: blocked-beam training takes: at least 80% of mature snapshots cope with each side, and every run has a snapshot passing both checks | Held | 98%, 10 of 10 runs |
| B2: it does nothing for dead beams: with the left half dead a typical mature snapshot gains no more than twice the standard error of the difference | Held | +1.8 (2.8) |
| B3: it carries over to both edges blocked at once: at least 60% of mature snapshots cope, and at least 30 points more than the baseline | Held | 95% against 15% |
| B4: it costs little in dense forest: the best at density 0.50 is no more than 6 points below the baseline's at density 0.80 | Held | +5.8 (2.5) |
| B5: it costs nothing in the training range: no more than 2 points below the baseline with no fault | Held | -0.0 (0.1) |
| B6: checkpoint selection works in the blocked-trained runs too: at least half of the gap, and more than twice its standard error | Held | +15.7 of 18.9 points, standard error 4.9 |
| B7: the staged rule now delivers: copes with each side in at least 9 of 10 runs and keeps at least 80% of the dense-forest gain | Held | 10 of 10 runs, 100% |
| B8: the end result beats milestone 12: the staged snapshot is at least 5 points better at density 0.80 and copes in at least 3 more runs | Held | +18.1 (7.1), 10 against 6 runs |

A fault the policy can see can be trained in (B1): yes. Training plus staged selection gives one policy with both skills (B4 and B7): yes.
