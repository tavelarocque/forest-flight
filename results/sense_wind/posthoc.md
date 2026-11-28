# Sensing the wind: follow-up checks

Exploratory, run after the pre-registered results. Not pre-registered tests.

## The files

- 3600 cells. Starting seeds: validation [19000000], test [20000000].

## The chosen snapshot, run by run

Density 0.80 with wind at 10% of weight and 70 ms of motor lag.

- nothing added: 78, 46, 67, 56, 69, 53, 64, 64, 62, 50, 76, 52, 60, 70, 55, 58, 58, 58, 31, 61 (mean 59.5, standard error 2.4)
- velocity history: 68, 83, 68, 62, 80, 70, 65, 49, 68, 72 (mean 68.5, standard error 3.0)
- wind shown: 79, 53, 70, 63, 60, 80, 69, 75, 64, 70 (mean 68.3, standard error 2.7)

## Are the differences between groups more than chance?

The runs of two groups dealt into two random groups of the same sizes, 20,000 times. The count is how often the random difference was at least as large as the real one, in either direction.

| Comparison | Measure | Real difference | Random deals as large |
|---|---|---|---|
| velocity history against nothing added | density 0.80, wind 10% | +9.1 | 572 of 20,000 |
| velocity history against nothing added | density 0.80, no wind | +6.8 | 3177 of 20,000 |
| velocity history against nothing added | density 0.80, wind 20% | +8.2 | 360 of 20,000 |
| velocity history against nothing added | density 0.80, no wind, lag 110 ms | +8.0 | 2274 of 20,000 |
| velocity history against nothing added | what a 10% wind costs | -2.3 | 3559 of 20,000 |
| velocity history against nothing added | what a 20% wind costs | -1.4 | 12789 of 20,000 |
| wind shown against nothing added | density 0.80, wind 10% | +8.9 | 572 of 20,000 |
| wind shown against nothing added | density 0.80, no wind | +0.7 | 17784 of 20,000 |
| wind shown against nothing added | density 0.80, wind 20% | +23.4 | 0 of 20,000 |
| wind shown against nothing added | density 0.80, no wind, lag 110 ms | +0.1 | 19900 of 20,000 |
| wind shown against nothing added | what a 10% wind costs | -8.2 | 4 of 20,000 |
| wind shown against nothing added | what a 20% wind costs | -22.7 | 0 of 20,000 |
| wind shown against velocity history | density 0.80, wind 10% | -0.2 | 19411 of 20,000 |
| wind shown against velocity history | density 0.80, no wind | -6.0 | 2507 of 20,000 |
| wind shown against velocity history | density 0.80, wind 20% | +15.2 | 4 of 20,000 |
| wind shown against velocity history | density 0.80, no wind, lag 110 ms | -7.9 | 908 of 20,000 |
| wind shown against velocity history | what a 10% wind costs | -5.8 | 53 of 20,000 |
| wind shown against velocity history | what a 20% wind costs | -21.2 | 0 of 20,000 |

## Two different kinds of gain

The cost of wind is the chosen snapshot in calm air minus the same snapshot in wind, at density 0.80.

| Added | Calm | Wind 10% | Wind 20% | Cost of a 10% wind | Cost of a 20% wind | Calm against base | Cost of 10% wind against base |
|---|---|---|---|---|---|---|---|
| nothing added | 69.3 | 59.5 | 38.2 | 9.9 (1.0) | 31.2 (1.8) |  |  |
| velocity history | 76.1 | 68.5 | 46.4 | 7.5 (1.1) | 29.8 (2.1) | +6.8 (4.1) | -2.3 (1.5) |
| wind shown | 70.0 | 68.3 | 61.5 | 1.7 (1.2) | 8.5 (1.5) | +0.7 (3.7) | -8.2 (1.6) |

Share of the base group's cost of a 10% wind that each addition removes: velocity history 24%, wind shown 83%. The pre-registered readout compared gains in wind only, and by that measure the history scored 102% of what being told the wind gives. Most of the history's gain is also there in calm air.

## The two halves of the base group

| Half | density 0.80, wind 10% | density 0.80, no wind | density 0.15, wind 10% | density 0.80, wind 20% | left 5 blocked, wind 10% | density 0.80, no wind, lag 110 ms | Cost of a 10% wind |
|---|---|---|---|---|---|---|---|
| M16 runs | 61.0 | 71.7 | 98.4 | 40.8 | 99.0 | 67.7 | 10.7 |
| M17 runs, first ten snapshots | 58.0 | 67.0 | 98.7 | 35.6 | 98.2 | 61.4 | 9.1 |

## By snapshot: density 0.80 with wind at 10%

Mean over the runs of each group, 70 ms of lag.

| Added | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| nothing added | 1 | 7 | 12 | 20 | 27 | 36 | 47 | 53 | 54 | 57 |
| velocity history | 13 | 28 | 40 | 55 | 54 | 61 | 59 | 64 | 58 | 65 |
| wind shown | 1 | 10 | 16 | 23 | 36 | 46 | 55 | 57 | 62 | 60 |

## By snapshot: density 0.80 in calm air

Mean over the runs of each group, 70 ms of lag.

| Added | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| nothing added | 1 | 9 | 14 | 23 | 35 | 43 | 55 | 64 | 66 | 66 |
| velocity history | 19 | 36 | 46 | 62 | 60 | 70 | 68 | 73 | 69 | 74 |
| wind shown | 1 | 12 | 18 | 24 | 36 | 49 | 56 | 60 | 64 | 64 |

## By snapshot: density 0.80 with wind at 20%

Mean over the runs of each group, 70 ms of lag.

| Added | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| nothing added | 0 | 3 | 6 | 11 | 16 | 21 | 26 | 32 | 35 | 36 |
| velocity history | 6 | 17 | 27 | 36 | 37 | 42 | 42 | 44 | 42 | 46 |
| wind shown | 0 | 6 | 14 | 21 | 31 | 40 | 46 | 53 | 55 | 55 |

Mean of snapshots 7 to 10, where the base recipe has levelled off: nothing added 52.8 in wind and 62.9 calm; velocity history 61.7 in wind and 70.9 calm; wind shown 58.2 in wind and 60.9 calm.
What a 10% wind costs over those snapshots: nothing added 10.1, velocity history 9.2, wind shown 2.7.

## How flights end

The chosen snapshot, percent of flights.

| Condition | Added | Reached the goal | Crashed | Left the area | Ran out of time |
|---|---|---|---|---|---|
| density 0.80, wind 10% | nothing added | 59.5 | 40.4 | 0.1 | 0.0 |
| density 0.80, wind 10% | velocity history | 68.5 | 31.4 | 0.0 | 0.0 |
| density 0.80, wind 10% | wind shown | 68.3 | 31.4 | 0.1 | 0.1 |
| density 0.80, no wind | nothing added | 69.3 | 30.7 | 0.0 | 0.0 |
| density 0.80, no wind | velocity history | 76.1 | 23.9 | 0.0 | 0.0 |
| density 0.80, no wind | wind shown | 70.0 | 29.6 | 0.1 | 0.2 |
| density 0.80, wind 20% | nothing added | 38.2 | 61.7 | 0.1 | 0.0 |
| density 0.80, wind 20% | velocity history | 46.3 | 53.6 | 0.1 | 0.0 |
| density 0.80, wind 20% | wind shown | 61.5 | 38.2 | 0.1 | 0.1 |

## Choosing the snapshot

- Chosen minus last snapshot at density 0.80 with wind: nothing added +2.0 (1.1), velocity history +3.1 (1.8), wind shown +8.4 (2.8).
- The best snapshot of each run with hindsight on the test forests (an upper limit, not a result): nothing added 61.5, velocity history 70.2, wind shown 69.5.
