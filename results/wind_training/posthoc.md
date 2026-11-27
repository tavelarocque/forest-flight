# Wind training: follow-up checks

Exploratory, run after the pre-registered results. Not pre-registered tests.

## The files

- 2700 cells. Starting seeds: validation [15000000], test [16000000].

## The chosen snapshot, run by run

Density 0.80 with wind at 10% of weight and 70 ms of motor lag.

- base: 56, 52, 50, 62, 52, 48, 50, 44, 58, 46 (mean 51.9, standard error 1.8)
- wind: 73, 56, 56, 56, 57, 57, 53, 38, 55, 57 (mean 55.8, standard error 2.7)
- wind+wide: 79, 49, 70, 60, 70, 55, 64, 68, 62, 51 (mean 62.9, standard error 3.0)

## Are the differences between arms more than chance?

The runs of two arms dealt into two random groups of the same sizes, 20,000 times. The count is how often the random difference was at least as large as the real one, in either direction.

| Comparison | Condition | Real difference | Random deals as large |
|---|---|---|---|
| wind against base | density 0.80, wind 10% | +3.9 | 5029 of 20,000 |
| wind against base | density 0.80, no wind | -5.3 | 2594 of 20,000 |
| wind against base | density 0.80, wind 20% | +16.0 | 0 of 20,000 |
| wind against base | density 0.80, no wind, lag 110 ms | +6.1 | 7734 of 20,000 |
| wind+wide against base | density 0.80, wind 10% | +11.0 | 136 of 20,000 |
| wind+wide against base | density 0.80, no wind | -0.9 | 16993 of 20,000 |
| wind+wide against base | density 0.80, wind 20% | +20.0 | 0 of 20,000 |
| wind+wide against base | density 0.80, no wind, lag 110 ms | +20.5 | 74 of 20,000 |
| wind+wide against wind | density 0.80, wind 10% | +7.1 | 1929 of 20,000 |
| wind+wide against wind | density 0.80, no wind | +4.4 | 6233 of 20,000 |
| wind+wide against wind | density 0.80, wind 20% | +4.0 | 4097 of 20,000 |
| wind+wide against wind | density 0.80, no wind, lag 110 ms | +14.4 | 818 of 20,000 |
| both wind arms together (20 runs) against base | density 0.80, wind 10% | +7.5 | 538 of 20,000 |
| both wind arms together (20 runs) against base | density 0.80, no wind | -3.1 | 7576 of 20,000 |
| both wind arms together (20 runs) against base | density 0.80, wind 20% | +18.0 | 0 of 20,000 |

## Where the smaller cost of wind comes from

The cost of wind inside an arm is its chosen snapshot in calm air minus the same snapshot in wind, at density 0.80.

| Arm | Calm | Wind 10% | Cost of wind | Against base in calm | Against base in wind |
|---|---|---|---|---|---|
| base | 74.8 | 51.9 | 22.9 (2.6) |  |  |
| wind | 69.4 | 55.8 | 13.6 (1.5) | -5.3 (3.4) | +3.9 (3.2) |
| wind+wide | 73.8 | 62.9 | 11.0 (1.4) | -0.9 (4.4) | +11.0 (3.5) |

## Was training finished?

Mean success at density 0.80 with wind at 10%, 70 ms of lag, by snapshot.

| Arm | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| base | 1 | 6 | 11 | 20 | 33 | 40 | 44 | 43 | 49 | 46 |
| wind | 1 | 5 | 12 | 16 | 26 | 36 | 47 | 45 | 50 | 51 |
| wind+wide | 0 | 7 | 10 | 18 | 28 | 36 | 45 | 52 | 57 | 59 |

## By snapshot: density 0.80 in calm air

Mean success at density 0.80 in calm air, 70 ms of lag, by snapshot.

| Arm | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| base | 1 | 8 | 15 | 29 | 46 | 62 | 69 | 67 | 71 | 69 |
| wind | 2 | 9 | 14 | 19 | 33 | 42 | 54 | 54 | 61 | 59 |
| wind+wide | 1 | 12 | 11 | 24 | 34 | 44 | 55 | 60 | 67 | 70 |

## By snapshot: density 0.80 with wind at 20%

Mean success at density 0.80 with wind at 20%, 70 ms of lag, by snapshot.

| Arm | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| base | 0 | 2 | 5 | 7 | 12 | 14 | 16 | 17 | 18 | 19 |
| wind | 0 | 3 | 6 | 10 | 15 | 20 | 26 | 27 | 34 | 32 |
| wind+wide | 0 | 2 | 5 | 7 | 14 | 20 | 28 | 30 | 35 | 37 |

Runs whose chosen snapshot is one of the last three: base 8, wind 7, wind+wide 10 of 10.
The best snapshot of each run at density 0.80 with wind, picked with hindsight on the test forests (an upper limit, not a result): base 53.0, wind 59.5, wind+wide 63.6.

## How flights end

The chosen snapshot, percent of flights.

| Condition | Arm | Reached the goal | Crashed | Left the area | Ran out of time |
|---|---|---|---|---|---|
| density 0.80, wind 10% | base | 51.9 | 47.6 | 0.5 | 0.1 |
| density 0.80, wind 10% | wind | 55.8 | 44.2 | 0.0 | 0.0 |
| density 0.80, wind 10% | wind+wide | 62.8 | 37.1 | 0.1 | 0.0 |
| density 0.80, no wind | base | 74.8 | 24.9 | 0.0 | 0.4 |
| density 0.80, no wind | wind | 69.4 | 30.4 | 0.2 | 0.0 |
| density 0.80, no wind | wind+wide | 73.9 | 26.1 | 0.1 | 0.0 |
| density 0.80, wind 20% | base | 18.8 | 77.0 | 4.2 | 0.0 |
| density 0.80, wind 20% | wind | 34.8 | 65.3 | 0.0 | 0.0 |
| density 0.80, wind 20% | wind+wide | 38.8 | 61.1 | 0.1 | 0.0 |
| density 0.80, no wind, lag 110 ms | base | 45.9 | 48.2 | 5.6 | 0.3 |
| density 0.80, no wind, lag 110 ms | wind | 52.1 | 42.8 | 5.2 | 0.0 |
| density 0.80, no wind, lag 110 ms | wind+wide | 66.5 | 33.3 | 0.2 | 0.0 |
| density 0.15, wind 10% | base | 97.8 | 2.1 | 0.0 | 0.1 |
| density 0.15, wind 10% | wind | 98.4 | 1.6 | 0.0 | 0.0 |
| density 0.15, wind 10% | wind+wide | 98.4 | 1.6 | 0.0 | 0.0 |

## Easy and hard forests

The 200 test forests at density 0.80 split at the median of the base arm's success in calm air. Success with wind at 10%.

| Arm | Easier half | Harder half |
|---|---|---|
| base | 57.6 | 45.1 |
| wind | 60.6 | 50.1 |
| wind+wide | 68.8 | 55.9 |

## What choosing with wind in the validation set did to the base arm

The base arm's runs are the lag+history runs of milestone 15, which kept a snapshot chosen with no wind. Both choices, scored on this milestone's test forests.

- Snapshot kept in milestone 15: 9, 9, 8, 10, 10, 7, 8, 10, 7, 9. Kept here: 9, 5, 9, 10, 10, 9, 8, 10, 7, 9. The same in 7 of 10 runs.
- Density 0.80 with wind at 10%: milestone 15 choice 51.5, this choice 51.9.
- Density 0.80 in calm air: milestone 15 choice 77.8, this choice 74.8.
- Milestone 15 measured its choice at 76.3% in calm air at 70 ms and 51.2% at 110 ms on other forests. Here the base arm scores 74.8% and 46.0%.

## The wind+wide policy against the earlier headlines

- At 70 ms of lag: 62.9% at density 0.80 with wind at 10%, 73.8% in calm air, 98.4% in the training range with wind, 98.5% with the left sensor blocked in wind, 38.8% with wind at 20%.
- At 110 ms in calm air: 66.5%, against 46.0% for the base arm.
- The milestone 13 policy, in the ideal simulator with no lag and no wind, scored 87.7% and 88.2% at density 0.80 on other forests.
