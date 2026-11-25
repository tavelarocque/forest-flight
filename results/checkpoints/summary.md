# Checkpoint selection results

10 training runs, 10 snapshots each, 200 forests per cell. Success rate in percent. Snapshots from number 4 on count as mature.

## Far outside the range: test forests at density 0.80

| Run | ck 1 | ck 2 | ck 3 | ck 4 | ck 5 | ck 6 | ck 7 | ck 8 | ck 9 | ck 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| 1000 | 41.0 | 42.0 | 55.5 | 57.5 | 44.5 | 61.0 | 48.0 | 68.0 | 80.5 | 74.0 |
| 1100 | 3.5 | 29.0 | 90.0 | 91.5 | 77.5 | 61.0 | 46.0 | 59.5 | 65.5 | 66.5 |
| 1200 | 8.5 | 17.0 | 63.5 | 73.5 | 67.0 | 68.5 | 51.5 | 61.0 | 62.5 | 67.5 |
| 1300 | 10.5 | 52.0 | 91.5 | 61.5 | 29.5 | 56.5 | 80.0 | 87.5 | 67.5 | 57.0 |
| 1400 | 18.0 | 71.5 | 74.5 | 63.5 | 86.0 | 79.0 | 63.5 | 78.0 | 76.5 | 77.0 |
| 1500 | 10.5 | 39.0 | 64.5 | 83.0 | 67.5 | 55.5 | 20.5 | 23.5 | 73.0 | 73.0 |
| 1600 | 45.0 | 38.5 | 55.5 | 66.0 | 74.5 | 87.5 | 56.0 | 55.5 | 58.5 | 84.5 |
| 1700 | 7.0 | 57.5 | 54.5 | 70.0 | 74.5 | 39.0 | 76.0 | 72.0 | 39.0 | 67.0 |
| 1800 | 20.5 | 87.0 | 87.0 | 71.5 | 80.0 | 71.5 | 72.0 | 50.0 | 52.5 | 67.5 |
| 1900 | 8.0 | 66.5 | 72.0 | 73.5 | 57.0 | 64.0 | 69.0 | 81.5 | 66.0 | 80.5 |

## Just outside the range: validation forests at density 0.50

| Run | ck 1 | ck 2 | ck 3 | ck 4 | ck 5 | ck 6 | ck 7 | ck 8 | ck 9 | ck 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| 1000 | 73.0 | 73.5 | 85.0 | 92.0 | 80.0 | 80.5 | 67.0 | 85.0 | 94.5 | 93.0 |
| 1100 | 24.0 | 60.0 | 96.5 | 98.0 | 95.5 | 86.0 | 87.0 | 87.0 | 91.0 | 87.5 |
| 1200 | 41.5 | 64.0 | 84.0 | 94.5 | 92.0 | 90.5 | 83.5 | 93.5 | 88.0 | 90.5 |
| 1300 | 34.5 | 81.5 | 96.0 | 87.0 | 60.5 | 84.0 | 93.5 | 91.5 | 90.5 | 85.0 |
| 1400 | 39.0 | 91.5 | 81.5 | 89.0 | 98.0 | 92.5 | 86.5 | 94.0 | 90.5 | 92.5 |
| 1500 | 39.0 | 80.5 | 87.0 | 97.0 | 91.0 | 87.5 | 65.5 | 70.5 | 92.0 | 92.5 |
| 1600 | 84.5 | 70.5 | 83.5 | 87.5 | 93.5 | 95.5 | 87.5 | 79.0 | 80.5 | 96.0 |
| 1700 | 24.0 | 87.5 | 85.0 | 92.5 | 91.0 | 81.5 | 90.5 | 85.5 | 71.5 | 91.0 |
| 1800 | 44.5 | 95.5 | 98.0 | 87.0 | 96.0 | 94.0 | 91.5 | 76.0 | 86.0 | 85.5 |
| 1900 | 25.5 | 88.5 | 94.5 | 95.0 | 85.0 | 92.5 | 94.0 | 94.5 | 92.0 | 96.0 |

## What each rule gets, run by run

Success at density 0.80 on the test forests for the snapshot each rule keeps.

| Run | Last snapshot | Best by validation at 0.50 (snapshot) | Best by in-range validation (snapshot) | Average mature snapshot | Best possible | Spread of mature snapshots (max minus min) |
|---|---|---|---|---|---|---|
| 1000 | 74.0 | 80.5 (ck 9) | 74.0 (ck 10) | 61.9 | 80.5 | 36.0 |
| 1100 | 66.5 | 91.5 (ck 4) | 91.5 (ck 4) | 66.8 | 91.5 | 45.5 |
| 1200 | 67.5 | 73.5 (ck 4) | 68.5 (ck 6) | 64.5 | 73.5 | 22.0 |
| 1300 | 57.0 | 91.5 (ck 3) | 91.5 (ck 3) | 62.8 | 91.5 | 58.0 |
| 1400 | 77.0 | 86.0 (ck 5) | 77.0 (ck 10) | 74.8 | 86.0 | 22.5 |
| 1500 | 73.0 | 83.0 (ck 4) | 83.0 (ck 4) | 56.6 | 83.0 | 62.5 |
| 1600 | 84.5 | 84.5 (ck 10) | 84.5 (ck 10) | 68.9 | 87.5 | 32.0 |
| 1700 | 67.0 | 70.0 (ck 4) | 76.0 (ck 7) | 62.5 | 76.0 | 37.0 |
| 1800 | 67.5 | 87.0 (ck 3) | 80.0 (ck 5) | 66.4 | 87.0 | 30.0 |
| 1900 | 80.5 | 80.5 (ck 10) | 80.5 (ck 10) | 70.2 | 81.5 | 24.5 |
| **Mean** | 71.5 | 82.8 | 80.7 | 65.5 | 83.8 | 37.0 |
| **Spread across runs (sd)** | 8.0 | 7.0 | 7.3 | 5.1 | 6.1 | |

Keeping the best snapshot by validation at 0.50 changes the mean by +11.3 points against keeping the last one (standard error 3.6), which is 92% of the gap to the best possible (12.3 points). It was better in 8 runs, worse in 0 and the same in 2.

## Do the near-range and far-range scores move together?

Separate forests for the two scores. Mature snapshots only.

- Across all 70 mature snapshots: rank correlation +0.84 (shuffled-pairing chance under 0.001).
- Inside single runs: mean rank correlation +0.82 over 10 runs (lowest +0.47, highest +0.99).
- In-range validation score against the far-range score, all mature snapshots: +0.41.

The one snapshot with the highest validation score of all (98.0, run 1400 ck 5) scored 86.0 at density 0.80. The 80th percentile of mature snapshots is 77.1.

## An unrelated condition: left 5 beams blocked

Last snapshot 40.9, snapshot chosen by validation at 0.50 52.5, difference +11.6 (standard error 17.3).

## Scorecard against docs/prereg_m10.md

| Prediction | Verdict | Measured |
|---|---|---|
| C1: far-range skill drifts inside a run: mature snapshots span more than 15 points in at least 7 of 10 runs | Held | 10 of 10, mean span 37.0 |
| C2: the chosen snapshot recovers at least half of the gap between the last snapshot and the best possible | Held | +11.3 of 12.3 points, 92% |
| C3: the gain over the last snapshot is more than twice its standard error | Held | +11.3, standard error 3.6 |
| C4: choosing by in-range validation recovers less than a quarter of the gap | Wrong | +9.2 points, 74% |
| C5: selection narrows the spread across runs to at most 0.7 of the last-snapshot spread | Wrong | 7.0 against 8.0, ratio 0.88 |
| C6: near-range and far-range scores move together on separate forests: at least +0.60 pooled and +0.40 inside runs | Held | +0.84 pooled, +0.82 inside runs |
| C7: no gain on the unrelated fault beyond one standard error | Held | +11.6, standard error 17.3 |
| C8: the single best snapshot by validation is above the 80th percentile at 0.80 | Held | 86.0 against 77.1 |

Supported only if C2 and C3 both hold: yes.
