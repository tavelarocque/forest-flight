# Motor-lag training: follow-up checks

Exploratory, run after the pre-registered results. Not pre-registered tests.

## The files

- 2400 cells. Starting seeds: validation [13000000], test [14000000].

## The chosen snapshot, run by run

Density 0.80 with 70 ms of motor lag.

- before: 64, 20, 86, 36, 41, 38, 70, 50, 65, 78 (mean 54.9, standard error 6.7)
- lag: 53, 72, 60, 76, 70, 66, 66, 85, 84, 57 (mean 68.9, standard error 3.4)
- lag+history: 79, 64, 82, 76, 84, 72, 78, 78, 78, 74 (mean 76.3, standard error 1.8)

## Are the differences between arms more than chance?

The twenty runs of two arms dealt into two random groups of ten, 20,000 times. The count is how often the random difference was at least as large as the real one, in either direction.

| Comparison | Condition | Real difference | Random deals as large |
|---|---|---|---|
| lag+history against before | density 0.80, lag 70 ms | +21.4 | 119 of 20,000 |
| lag+history against before | density 0.80, lag 110 ms | +46.9 | 1 of 20,000 |
| lag against before | density 0.80, lag 70 ms | +14.1 | 1569 of 20,000 |
| lag against before | density 0.80, lag 110 ms | +29.4 | 3 of 20,000 |
| lag+history against lag | density 0.80, lag 70 ms | +7.4 | 1368 of 20,000 |
| lag+history against lag | density 0.80, lag 110 ms | +17.5 | 177 of 20,000 |

## Was training finished?

Mean success at density 0.80 with 70 ms of lag, by snapshot.

| Arm | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| before | 3 | 11 | 31 | 48 | 42 | 35 | 28 | 35 | 38 | 28 |
| lag | 3 | 11 | 26 | 37 | 54 | 60 | 64 | 65 | 64 | 60 |
| lag+history | 1 | 9 | 17 | 29 | 49 | 63 | 70 | 68 | 71 | 68 |

The same in the ideal simulator (density 0.80, no lag).

| Arm | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| before | 2 | 12 | 31 | 54 | 70 | 78 | 78 | 81 | 79 | 82 |
| lag | 3 | 10 | 25 | 37 | 55 | 65 | 70 | 76 | 74 | 72 |
| lag+history | 1 | 9 | 18 | 29 | 48 | 66 | 76 | 74 | 79 | 74 |

Runs whose chosen snapshot is one of the last three: before 2, lag 8, lag+history 8 of 10.

## How flights end

The chosen snapshot, percent of flights.

| Condition | Arm | Reached the goal | Crashed | Left the area | Ran out of time |
|---|---|---|---|---|---|
| density 0.80, lag 70 ms | before | 54.9 | 44.4 | 0.5 | 0.2 |
| density 0.80, lag 70 ms | lag | 68.9 | 29.9 | 0.2 | 1.0 |
| density 0.80, lag 70 ms | lag+history | 76.3 | 23.4 | 0.1 | 0.1 |
| density 0.80, lag 110 ms | before | 4.3 | 72.5 | 23.2 | 0.0 |
| density 0.80, lag 110 ms | lag | 33.7 | 54.9 | 9.8 | 1.6 |
| density 0.80, lag 110 ms | lag+history | 51.2 | 42.1 | 6.3 | 0.4 |
| density 0.15, lag 70 ms | before | 98.6 | 1.4 | 0.0 | 0.0 |
| density 0.15, lag 70 ms | lag | 99.6 | 0.4 | 0.0 | 0.1 |
| density 0.15, lag 70 ms | lag+history | 99.5 | 0.4 | 0.0 | 0.1 |

## What choosing with lag in the validation set did to the before arm

- At density 0.80 with 70 ms: last snapshot 27.9, chosen 54.9. With no lag: last 82.0, chosen 68.0.
- So choosing for lag traded 14.0 points in the ideal simulator for 27.0 points at the measured lag.
- Mature snapshots of the before arm span 36.8 points at density 0.80 with 70 ms, and in the training range with 70 ms they run from 0% to 100%.

## The lag+history policy against the earlier headline

- At the measured lag: 76.3% at density 0.80, 99.5% in the training range, 99.2% with the left sensor blocked.
- With no lag: 82.0% at density 0.80. The milestone 13 policy, trained twice as long with no lag and chosen with no lag, scored 87.7% and 88.2% there on other forests.
