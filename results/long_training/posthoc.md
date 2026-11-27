# Longer training: follow-up checks

Exploratory, run after the pre-registered results. Not pre-registered tests.

## The files

- 2700 cells. Starting seeds: validation [17000000], test [18000000].

## Run by run

Density 0.80 with wind at 10% of weight and 70 ms of motor lag.

| Run | Kept at half budget | Score | Kept at full budget | Score | Snapshot 10 | Snapshot 20 |
|---|---|---|---|---|---|---|
| 8000 | 8 | 76 | 15 | 84 | 76 | 34 |
| 8100 | 10 | 48 | 19 | 62 | 48 | 55 |
| 8200 | 8 | 52 | 13 | 64 | 64 | 48 |
| 8300 | 10 | 65 | 10 | 65 | 65 | 68 |
| 8400 | 9 | 55 | 19 | 73 | 54 | 66 |
| 8500 | 9 | 56 | 11 | 68 | 60 | 53 |
| 8600 | 8 | 64 | 19 | 63 | 42 | 50 |
| 8700 | 8 | 68 | 19 | 65 | 53 | 61 |
| 8800 | 9 | 39 | 18 | 56 | 28 | 52 |
| 8900 | 8 | 66 | 8 | 66 | 71 | 44 |

## Are the paired differences more than chance?

Full budget minus half budget in the same run, chosen snapshot. Under no effect each difference is as likely to be negative as positive, so every one of the 1,024 ways of flipping the ten signs is tried. The count is how many give a mean at least as far from zero as the real one.

| Condition | Mean difference | Sign patterns as extreme |
|---|---|---|
| density 0.80, wind 10% | +7.5 | 32 of 1,024 |
| density 0.80, no wind | +3.4 | 232 of 1,024 |
| density 0.80, wind 20% | +5.0 | 32 of 1,024 |
| density 0.80, no wind, lag 110 ms | +7.2 | 40 of 1,024 |
| what a 10% wind costs at density 0.80 (half budget minus full) | +4.1 | 48 of 1,024 |

The cost of wind fell from 13.2 to 9.2, a paired change of 4.1 with standard error 1.9.

## By snapshot: density 0.80 with wind at 10%

Mean of the ten new runs, then the lowest and highest run.

| Snapshot | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mean | 1 | 7 | 14 | 22 | 28 | 34 | 45 | 56 | 56 | 56 | 61 | 55 | 57 | 57 | 56 | 60 | 58 | 56 | 56 | 53 |
| Lowest run | 0 | 2 | 2 | 9 | 10 | 16 | 24 | 33 | 39 | 28 | 43 | 42 | 26 | 40 | 44 | 52 | 45 | 42 | 46 | 34 |
| Highest run | 2 | 14 | 34 | 36 | 56 | 50 | 64 | 76 | 72 | 76 | 79 | 68 | 70 | 76 | 84 | 74 | 77 | 70 | 73 | 68 |

## By snapshot: density 0.80 in calm air

Mean of the ten new runs, then the lowest and highest run.

| Snapshot | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mean | 0 | 8 | 14 | 28 | 31 | 43 | 54 | 67 | 66 | 64 | 71 | 68 | 65 | 65 | 63 | 70 | 67 | 67 | 64 | 63 |
| Lowest run | 0 | 1 | 2 | 8 | 11 | 20 | 26 | 44 | 47 | 32 | 56 | 56 | 30 | 51 | 49 | 60 | 50 | 52 | 48 | 33 |
| Highest run | 2 | 20 | 42 | 52 | 64 | 62 | 90 | 81 | 76 | 88 | 88 | 81 | 75 | 84 | 86 | 80 | 86 | 88 | 80 | 82 |

## By snapshot: density 0.80 with wind at 20%

Mean of the ten new runs, then the lowest and highest run.

| Snapshot | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mean | 0 | 2 | 8 | 12 | 19 | 24 | 29 | 36 | 37 | 36 | 39 | 38 | 38 | 39 | 36 | 39 | 37 | 35 | 38 | 35 |
| Lowest run | 0 | 1 | 4 | 2 | 8 | 12 | 18 | 22 | 26 | 18 | 28 | 24 | 19 | 25 | 27 | 32 | 30 | 26 | 31 | 24 |
| Highest run | 2 | 5 | 17 | 20 | 33 | 34 | 40 | 48 | 46 | 46 | 50 | 50 | 48 | 48 | 52 | 48 | 48 | 44 | 48 | 44 |

In the second half of training, success at density 0.80 with wind changes by 7.7 points on average from one snapshot to the next within a run, and by 24 at most. Each run's lowest snapshot in that half is on average 26.1 points below its highest.
Snapshot 20 is below snapshot 10 in 4 runs of 10 at density 0.80 with wind.

## How much of what is there does the rule find?

- The best snapshot of each run at density 0.80 with wind, picked with hindsight on the test forests (an upper limit, not a result): 62.0 from the first ten, 69.0 from all twenty. The rule got 59.0 and 66.4.
- Validation score (density 0.50, wind 10%) of the snapshot kept: 84.3 at half budget, 87.3 at full budget.
- Rank correlation between validation and test (density 0.80, wind 10%) over the last ten snapshots, mean of the ten runs: 0.67.

## How flights end

The chosen snapshot, percent of flights.

| Condition | Kept from | Reached the goal | Crashed | Left the area | Ran out of time |
|---|---|---|---|---|---|
| density 0.80, wind 10% | half budget | 58.9 | 41.0 | 0.1 | 0.0 |
| density 0.80, wind 10% | full budget | 66.4 | 33.4 | 0.2 | 0.0 |
| density 0.80, no wind | half budget | 72.2 | 27.8 | 0.0 | 0.0 |
| density 0.80, no wind | full budget | 75.5 | 24.3 | 0.1 | 0.0 |
| density 0.80, wind 20% | half budget | 38.6 | 61.0 | 0.4 | 0.0 |
| density 0.80, wind 20% | full budget | 43.5 | 56.4 | 0.1 | 0.0 |
| density 0.80, no wind, lag 110 ms | half budget | 66.9 | 33.1 | 0.1 | 0.0 |
| density 0.80, no wind, lag 110 ms | full budget | 74.1 | 25.9 | 0.1 | 0.0 |

## The milestone 16 runs on two sets of forests

The wind and wide-lag runs of milestone 16, chosen and tested there on forests from 15,000,000 and 16,000,000, and here on forests from 17,000,000 and 18,000,000.

| Forests | density 0.80, wind 10% | density 0.80, no wind | density 0.15, wind 10% | density 0.80, wind 20% | left 5 blocked, wind 10% | density 0.80, no wind, lag 110 ms |
|---|---|---|---|---|---|---|
| Milestone 16 | 62.9 | 73.8 | 98.4 | 38.8 | 98.5 | 66.5 |
| This milestone | 60.6 | 72.8 | 98.5 | 38.0 | 97.8 | 68.5 |

The rule kept the same snapshot on both validation sets in 7 runs of 10.

## The full-budget policy against the earlier headlines

- At 70 ms of lag: 66.4% at density 0.80 with wind at 10%, 75.5% in calm air, 99.0% in the training range with wind, 98.3% with the left sensor blocked in wind, 43.5% with wind at 20%. At 110 ms in calm air: 74.0%.
- The milestone 13 policy, in the ideal simulator with no lag and no wind, scored 87.7% and 88.2% at density 0.80 on other forests.
