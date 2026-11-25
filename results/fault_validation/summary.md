# Fault validation results

10 training runs, 10 snapshots each, 200 forests per cell, faults flown at density 0.15. Success rate in percent, mean over the runs, on the test forests.

## Where each test condition stands

| Test condition | Average mature snapshot | Last snapshot | Best possible | Mean span of mature snapshots | Runs spanning more than 15 points |
|---|---|---|---|---|---|
| left half dead | 90.2 | 93.4 | 97.2 | 14.5 | 5 of 10 |
| centre 5 dead | 77.7 | 76.8 | 82.6 | 9.2 | 0 of 10 |
| left 5 blocked | 58.4 | 42.0 | 97.0 | 85.8 | 9 of 10 |
| centre 5 frozen | 82.3 | 83.8 | 86.7 | 8.2 | 0 of 10 |
| right half dead | 87.2 | 84.5 | 93.8 | 16.2 | 4 of 10 |
| density 0.80 | 65.5 | 71.5 | 83.8 | 37.0 | 10 of 10 |

## Gain over the last snapshot

Rows are the validation score a rule chooses by. Columns are the test condition. Each entry is the mean gain in points with its standard error in brackets.

| Chosen by validation on | left half dead | centre 5 dead | left 5 blocked | centre 5 frozen | right half dead | density 0.80 |
|---|---|---|---|---|---|---|
| left half dead | +2.2 (1.6) | -1.2 (1.7) | +15.5 (16.9) | -0.9 (1.6) | -3.5 (2.2) | -10.2 (3.1) |
| centre 5 dead | -2.4 (2.2) | +4.1 (1.4) | +18.4 (15.3) | -1.1 (0.9) | +2.9 (3.2) | -10.4 (4.7) |
| left 5 blocked | -1.9 (1.4) | +3.1 (1.0) | +54.8 (14.5) | -0.1 (1.0) | +4.2 (3.4) | -4.0 (4.6) |
| all three faults | -1.4 (1.5) | +3.0 (1.2) | +46.0 (14.4) | +0.5 (0.9) | +3.2 (3.0) | -9.5 (5.0) |
| density 0.50 | -6.7 (3.1) | -0.9 (1.7) | +10.2 (17.4) | -1.9 (0.7) | +2.1 (1.3) | +11.3 (3.6) |
| all four | -2.3 (1.5) | +3.0 (1.0) | +47.4 (15.0) | +0.3 (0.6) | +4.5 (3.4) | -4.6 (4.6) |
| in range, density 0.15 | -4.0 (3.4) | +1.2 (0.9) | +0.7 (14.6) | -1.4 (0.9) | +2.8 (1.4) | +9.2 (3.8) |

## Share of the available gain recovered

The gain as a percentage of the gap between the last snapshot and the best possible. A dash means the gap was under 2 points, so there was nothing to recover.

| Chosen by validation on | left half dead | centre 5 dead | left 5 blocked | centre 5 frozen | right half dead | density 0.80 |
|---|---|---|---|---|---|---|
| left half dead | 59% | -22% | 28% | -32% | -38% | -82% |
| centre 5 dead | -63% | 71% | 33% | -40% | 31% | -84% |
| left 5 blocked | -52% | 53% | 100% | -4% | 45% | -32% |
| all three faults | -36% | 52% | 84% | 18% | 35% | -77% |
| density 0.50 | -177% | -16% | 19% | -68% | 23% | 92% |
| all four | -61% | 53% | 86% | 12% | 49% | -37% |
| in range, density 0.15 | -105% | 21% | 1% | -47% | 30% | 74% |

## Does validation track test for the same fault?

Separate forests. Rank correlation across mature snapshots.

| Fault | Pooled over all runs | Mean inside single runs |
|---|---|---|
| left half dead | +0.94 | +0.74 |
| centre 5 dead | +0.81 | +0.54 |
| left 5 blocked | +0.97 | +0.93 |

Inside single runs, success at density 0.80 and success with the centre 5 beams dead have a mean rank correlation of -0.12 across mature snapshots.

## Scorecard against docs/prereg_m11.md

| Prediction | Verdict | Measured |
|---|---|---|
| S1: fault tolerance drifts inside a run: mature snapshots span more than 15 points in at least 7 of 10 runs, for both dead-beam faults | Wrong | left half 5, centre 0 of 10 |
| S2: choosing by a fault works for that fault (half the gap, and more than twice the standard error) for at least two of the three, including the blocked beams | Held | works for: centre 5 dead, left 5 blocked |
| S3: validation tracks test for the same fault, rank correlation at least +0.60, for at least two of the three including the blocked beams | Held | left half dead +0.94, centre 5 dead +0.81, left 5 blocked +0.97 |
| S4: choosing by one fault helps another less than half as much as it helps its own | Held | own fault 76% of the gap, other faults -4% |
| S5: the three-fault rule recovers a smaller share on the two faults it never validated on | Held | validated 33%, never validated 26% |
| S6: choosing by density does not help any of the three faults by more than one standard error | Held | helps: none |
| S7: one rule for everything keeps at least half of each single-purpose gain, on at least three of four targets | Wrong | keeps half on: centre 5 dead, left 5 blocked |
| S8: dense-forest skill and centre-fault tolerance are unrelated inside a run, correlation between -0.30 and +0.30 | Held | -0.12 |

A fault validation set works for the fault it contains (S2): yes. It protects mainly against what it resembles (S4): yes.
