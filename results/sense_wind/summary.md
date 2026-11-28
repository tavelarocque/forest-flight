# Sensing the wind: results

20 base runs and 10 new runs in each of the other two groups, 10 snapshots each, the same training budget and recipe. 200 forests per cell, except the two blocked-sensor validation checks, which use 50. Success rate in percent. Every flight has 70 ms of motor lag unless stated. Wind is a share of the vehicle's weight. "Chosen" is the snapshot kept by the staged rule on validation flights with wind at 10%. "Wind shown" is a diagnostic: no real vehicle is told the wind.

## Chosen

| Added to what the policy sees | density 0.80, wind 10% | density 0.80, no wind | density 0.15, wind 10% | density 0.80, wind 20% | left 5 blocked, wind 10% | density 0.80, no wind, lag 110 ms |
|---|---|---|---|---|---|---|
| nothing added | 59.5 | 69.3 | 98.5 | 38.2 | 98.6 | 64.5 |
| velocity history | 68.5 | 76.1 | 98.7 | 46.4 | 98.8 | 72.5 |
| wind shown | 68.3 | 70.0 | 98.9 | 61.5 | 98.0 | 64.6 |

## Last snapshot

| Added to what the policy sees | density 0.80, wind 10% | density 0.80, no wind | density 0.15, wind 10% | density 0.80, wind 20% | left 5 blocked, wind 10% | density 0.80, no wind, lag 110 ms |
|---|---|---|---|---|---|---|
| nothing added | 57.4 | 66.0 | 98.6 | 36.3 | 98.1 | 62.1 |
| velocity history | 65.4 | 74.5 | 98.6 | 46.4 | 98.8 | 68.5 |
| wind shown | 59.9 | 64.3 | 98.4 | 54.6 | 98.4 | 57.5 |

## Differences between groups, chosen snapshot

With the standard error for two separate groups of runs.

| Comparison | density 0.80, wind 10% | density 0.80, no wind | density 0.15, wind 10% | density 0.80, wind 20% | left 5 blocked, wind 10% | density 0.80, no wind, lag 110 ms |
|---|---|---|---|---|---|---|
| velocity history minus nothing added | +9.1 (3.8) | +6.8 (4.1) | +0.1 (0.5) | +8.2 (3.1) | +0.2 (0.5) | +8.0 (4.2) |
| wind shown minus nothing added | +8.9 (3.6) | +0.7 (3.7) | +0.4 (0.5) | +23.4 (3.3) | -0.6 (0.8) | +0.1 (3.9) |
| wind shown minus velocity history | -0.2 (4.0) | -6.0 (3.7) | +0.2 (0.6) | +15.2 (3.5) | -0.8 (0.7) | -7.9 (3.6) |

## Inside each group

| Added | Calm, density 0.80 | Wind 10%, density 0.80 | What the wind costs | Runs whose chosen snapshot copes with the left sensor blocked in wind | Snapshot kept |
|---|---|---|---|---|---|
| nothing added | 69.3 | 59.5 | 9.9 (1.0) | 20 of 20 | 10, 9, 10, 10, 8, 9, 10, 9, 10, 9, 10, 10, 10, 10, 10, 10, 9, 7, 10, 10 |
| velocity history | 76.1 | 68.5 | 7.5 (1.1) | 10 of 10 | 8, 10, 6, 10, 8, 6, 10, 8, 10, 10 |
| wind shown | 70.0 | 68.3 | 1.7 (1.2) | 10 of 10 | 10, 8, 10, 8, 10, 8, 7, 10, 8, 9 |

## Scorecard against docs/prereg_m18.md

| Prediction | Verdict | Measured |
|---|---|---|
| V1: told the wind, the policy gains at least 5 points at density 0.80 with wind at 10% | Held | +8.9 (3.6): 68.3% against 59.5% |
| V2: told the wind, the wind costs it no more than half what it costs the base group | Held | 1.7 (1.2) against 9.9 (1.0) |
| V3: a velocity history gains at least 3 points at density 0.80 with wind at 10% | Held | +9.1 (3.8): 68.5% |
| V4: being told the wind is at least as good as the velocity history there | Wrong | -0.2 (4.0) |
| V5: told the wind, the policy gains at least 8 points with wind at 20% | Held | +23.4 (3.3): 61.5% against 38.2% |
| V6: neither addition costs more than 4 points in calm air at density 0.80 | Held | history +6.8 (4.1), shown +0.7 (3.7) |
| V7: both new groups keep at least 97% in the training range with wind, and cope with the left sensor blocked in wind in at least 9 of 10 runs | Held | history 98.7%, 10 of 10; shown 98.9%, 10 of 10 |
| V8: the two halves of the base group agree within 8 points at density 0.80 with wind at 10% | Held | +3.0 (4.8) |

Not being able to sense the wind is what holds the policy back in wind (V1 and V2): yes.
A velocity history is enough to sense it (at least half of what being told the wind gives): yes, 102%.
