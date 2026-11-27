# Motor-lag training results

10 runs in each arm, 10 snapshots each, the same training budget in every arm. 200 forests per cell, except the two blocked-sensor validation checks, which use 50. Success rate in percent. Snapshots from number 4 on count as mature. "Chosen" is the snapshot kept by the staged rule on validation flights at 70 ms of motor lag.

## Chosen

| Arm | density 0.80, lag 70 ms | density 0.15, lag 70 ms | density 0.80, no lag | density 0.80, lag 110 ms | left 5 blocked, lag 70 ms |
|---|---|---|---|---|---|
| before | 54.9 | 98.7 | 68.0 | 4.3 | 97.8 |
| lag | 68.9 | 99.5 | 77.5 | 33.7 | 99.1 |
| lag+history | 76.3 | 99.5 | 82.0 | 51.2 | 99.2 |

## Last snapshot

| Arm | density 0.80, lag 70 ms | density 0.15, lag 70 ms | density 0.80, no lag | density 0.80, lag 110 ms | left 5 blocked, lag 70 ms |
|---|---|---|---|---|---|
| before | 27.9 | 90.3 | 82.0 | 0.5 | 92.3 |
| lag | 60.5 | 99.1 | 71.5 | 24.9 | 98.3 |
| lag+history | 68.0 | 99.1 | 73.8 | 42.5 | 98.5 |

## Typical mature snapshot

| Arm | density 0.80, lag 70 ms | density 0.15, lag 70 ms | density 0.80, no lag | density 0.80, lag 110 ms | left 5 blocked, lag 70 ms |
|---|---|---|---|---|---|
| before | 36.5 | 85.3 | 74.7 | 1.2 | 86.2 |
| lag | 57.7 | 98.6 | 64.1 | 34.3 | 97.2 |
| lag+history | 59.4 | 97.8 | 63.8 | 44.7 | 96.7 |

## Differences between arms, chosen snapshot

With the standard error for two separate groups of runs.

| Comparison | density 0.80, lag 70 ms | density 0.15, lag 70 ms | density 0.80, no lag | density 0.80, lag 110 ms | left 5 blocked, lag 70 ms |
|---|---|---|---|---|---|
| lag minus before | +14.1 (7.5) | +0.9 (0.5) | +9.5 (7.9) | +29.4 (5.4) | +1.2 (1.0) |
| lag+history minus before | +21.4 (6.9) | +0.8 (0.5) | +14.0 (7.7) | +46.9 (4.9) | +1.4 (1.0) |
| lag+history minus lag | +7.4 (3.8) | -0.0 (0.3) | +4.5 (2.9) | +17.5 (5.8) | +0.1 (0.6) |

## Inside each arm

| Arm | Chosen minus last at density 0.80, lag 70 ms | Mean span of mature snapshots there | Snapshots passing both blocked-sensor checks | Runs whose chosen snapshot copes with the left sensor blocked | Snapshot kept |
|---|---|---|---|---|---|
| before | +26.9 (5.9) | 36.8 | 5.4 of 10 | 10 of 10 | 5, 4, 5, 8, 4, 4, 5, 8, 3, 6 |
| lag | +8.4 (3.4) | 38.3 | 6.8 of 10 | 10 of 10 | 7, 8, 9, 6, 8, 10, 10, 9, 8, 10 |
| lag+history | +8.2 (4.1) | 48.9 | 6.4 of 10 | 10 of 10 | 9, 9, 8, 10, 10, 7, 8, 10, 7, 9 |

## Scorecard against docs/prereg_m15.md

| Prediction | Verdict | Measured |
|---|---|---|
| L1: trained without lag, the policy does not hold at the measured lag: under 50% at density 0.80 | Wrong | 54.9% with lag, 68.0% without |
| L2: training with lag and a command history recovers at least half of what the lag costs | Held | 163% (76.3%); with lag alone 107% (68.9%) |
| L3: the command history adds at least 5 points to lag training alone, at density 0.80 with lag | Held | +7.4 (3.8) |
| L4: in the training range with lag, both new arms keep at least 95% | Held | 99.5% and 99.5%; before 98.7% |
| L5: the cost in the ideal simulator is small: no more than 8 points below the before arm at density 0.80 with no lag | Held | +14.0 (7.7) |
| L6: blocked-sensor tolerance survives: the chosen snapshot copes with the left sensor blocked at 70 ms in at least 9 of 10 runs | Held | 10 of 10; lag alone 10, before 10 |
| L7: beyond the trained range, at 110 ms, it loses no more than 15 points against 70 ms | Wrong | 25.1 (3.4) |
| L8: choosing the snapshot still pays: chosen beats last by more than twice its standard error | Held | +8.2 (4.1) |

A policy can be trained to fly at the measured motor lag (L2 and L4): yes.
