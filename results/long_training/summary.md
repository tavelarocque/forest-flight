# Longer training results

10 new runs of 20 snapshots, the milestone 16 recipe unchanged. "Half budget" keeps a snapshot from the first 10 of each run and "full budget" from all 20, by the staged rule on validation flights with wind at 10%. 200 forests per cell, except the two blocked-sensor validation checks, which use 50. Success rate in percent. Every flight has 70 ms of motor lag unless stated. Wind is a share of the vehicle's weight.

## Chosen

| Kept from | density 0.80, wind 10% | density 0.80, no wind | density 0.15, wind 10% | density 0.80, wind 20% | left 5 blocked, wind 10% | density 0.80, no wind, lag 110 ms |
|---|---|---|---|---|---|---|
| New runs, half budget | 59.0 | 72.2 | 98.7 | 38.5 | 97.7 | 66.8 |
| New runs, full budget | 66.4 | 75.5 | 99.0 | 43.5 | 98.3 | 74.0 |
| M16 runs (half budget, other seeds) | 60.6 | 72.8 | 98.5 | 38.0 | 97.8 | 68.5 |

## Last snapshot

| Kept from | density 0.80, wind 10% | density 0.80, no wind | density 0.15, wind 10% | density 0.80, wind 20% | left 5 blocked, wind 10% | density 0.80, no wind, lag 110 ms |
|---|---|---|---|---|---|---|
| New runs, half budget | 56.3 | 64.5 | 98.3 | 36.0 | 97.5 | 59.8 |
| New runs, full budget | 53.1 | 63.0 | 98.1 | 35.0 | 96.2 | 57.1 |
| M16 runs (half budget, other seeds) | 59.2 | 71.0 | 98.2 | 37.4 | 98.0 | 66.0 |

## Full budget minus half budget, the same runs

Mean of the differences run by run, with its standard error.

| Kept | density 0.80, wind 10% | density 0.80, no wind | density 0.15, wind 10% | density 0.80, wind 20% | left 5 blocked, wind 10% | density 0.80, no wind, lag 110 ms |
|---|---|---|---|---|---|---|
| Chosen | +7.5 (2.5) | +3.4 (2.5) | +0.2 (0.4) | +5.0 (1.8) | +0.6 (1.0) | +7.2 (2.9) |
| Last snapshot | -3.1 (6.4) | -1.5 (7.6) | -0.2 (0.7) | -0.9 (4.1) | -1.4 (1.5) | -2.7 (6.8) |

At density 0.80 with wind, the full-budget choice is better in 6 runs, the same in 2 and worse in 2. Snapshot kept at half budget: 8, 10, 8, 10, 9, 9, 8, 8, 9, 8. At full budget: 15, 19, 13, 10, 19, 11, 19, 19, 18, 8.

## What wind costs

The chosen snapshot in calm air minus the same snapshot in wind at 10%, at density 0.80.

| Kept from | Calm | Wind 10% | Cost of wind |
|---|---|---|---|
| New runs, half budget | 72.2 | 59.0 | 13.2 (1.4) |
| New runs, full budget | 75.5 | 66.4 | 9.2 (2.1) |
| M16 runs | 72.8 | 60.6 | 12.2 (1.5) |

## Scorecard against docs/prereg_m17.md

| Prediction | Verdict | Measured |
|---|---|---|
| T1: twice the training adds at least 4 points at density 0.80 with wind at 10% | Held | +7.5 (2.5): 59.0% to 66.4% |
| T2: and at least 4 points at density 0.80 in calm air | Wrong | +3.4 (2.5): 72.2% to 75.5% |
| T3: at full budget, wind at 10% still costs at least 8 points at density 0.80 | Held | 9.2 (2.1); at half budget 13.2 (1.4) |
| T4: at full budget, at least 97% in the training range with wind, and the chosen snapshot copes with the left sensor blocked in wind in at least 9 of 10 runs | Held | 99.0%; 10 of 10 |
| T5: at full budget, no more than 10 points lost at 110 ms of lag | Held | 1.5 (1.3): 75.5% to 74.0% |
| T6: twice the training adds at least 3 points with wind at 20% | Held | +5.0 (1.8): 38.5% to 43.5% |
| T7: at half budget the new runs match the M16 runs within 8 points at density 0.80 with wind | Held | -1.6 (4.7): 59.0% against 60.6% |
| T8: at full budget, choosing the snapshot beats keeping the last one by at least 3 points at density 0.80 with wind | Held | +13.2 (4.7) |

The shortfall in wind was unfinished training (T1 holds, and wind costs no more than 5 points at full budget): no.
