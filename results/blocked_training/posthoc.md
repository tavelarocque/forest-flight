# Blocked-beam training: follow-up checks

Exploratory, run after the pre-registered results. Not pre-registered tests.

## The forests and the files

- 2200 new cells: 200 blocked-trained snapshots on 9 cells each and 200 baseline snapshots on 2 cells each.
- Validation cells all start at seed 10,000,000 and test cells at 11,000,000: True. Forests per cell: 200, 50.

## Is the gain in dense forest more than batch noise?

This gain was not predicted. The pre-registration expected a cost.

Each run's average mature snapshot at density 0.80:

- baseline: 61, 69, 65, 73, 63, 70, 66, 52, 63, 66 (mean 64.8)
- blocked-trained: 55, 67, 82, 76, 76, 81, 81, 78, 81, 81 (mean 75.8)
- Difference +11.0 points. With the twenty runs dealt into two groups of ten at random, 86 of 20,000 deals gave a difference this large in either direction.
- For scale, the milestone 10 runs, a third untreated batch on different forests, average 65.5. The two untreated batches are 0.7 points apart.

| Snapshots | 1 to 5 | 6 to 10 | 11 to 15 | 16 to 20 |
|---|---|---|---|---|
| baseline, density 0.80 | 34.0 | 69.5 | 64.1 | 63.2 |
| blocked-trained, density 0.80 | 33.8 | 79.7 | 76.3 | 72.0 |

## How flights end

Mature snapshots, percent of flights.

| Condition | Arm | Reached the goal | Crashed | Left the area | Ran out of time |
|---|---|---|---|---|---|
| density 0.80 | baseline | 64.8 | 34.2 | 0.6 | 0.4 |
| density 0.80 | blocked-trained | 75.8 | 23.3 | 0.2 | 0.7 |
| left 5 blocked | baseline | 60.7 | 5.8 | 16.5 | 16.9 |
| left 5 blocked | blocked-trained | 98.8 | 0.9 | 0.0 | 0.3 |
| both edges blocked | baseline | 29.3 | 12.9 | 29.6 | 28.1 |
| both edges blocked | blocked-trained | 96.3 | 1.4 | 0.8 | 1.5 |
| left half dead | baseline | 86.2 | 13.8 | 0.0 | 0.0 |
| left half dead | blocked-trained | 88.0 | 12.0 | 0.0 | 0.0 |

## Selection inside the blocked-trained runs

- Choosing by density 0.50 reaches 87.7 at density 0.80. With validation scores shuffled among each run's snapshots the same rule averages 67.9, and 0 of 20,000 shuffles reached the real figure.
- Against the last snapshot it was better in 9 runs, the same in 0 and worse in 1. Against the run's average mature snapshot the gain is +11.9 points (standard error 3.5).
- Snapshots passing both blocked-sensor checks, run by run: 14, 14, 17, 18, 16, 17, 17, 18, 18, 19 of 20. The snapshot with the best density score passed both checks in 10 of 10 runs, so the checks never changed the choice.
- Snapshot kept in each run: 7, 18, 7, 18, 9, 7, 13, 14, 17, 19.

## When the skill appears

Share of snapshots coping, by position in training.

| Snapshots | 1 to 5 | 6 to 10 | 11 to 15 | 16 to 20 |
|---|---|---|---|---|
| blocked-trained, left blocked | 50% | 100% | 98% | 98% |
| blocked-trained, both edges at once | 38% | 98% | 94% | 94% |
| baseline, left blocked | 4% | 50% | 40% | 38% |
| baseline, both edges at once | 4% | 18% | 22% | 6% |

First snapshot coping with each side, run by run in the blocked-trained arm: 4, 4, 4, 4, 5, 4, 3, 3, 2, 2.

## Dead beams

- With the left half of the fan dead, each run's average mature snapshot: baseline 86.2 (runs from 71 to 96), blocked-trained 88.0 (runs from 83 to 94).

## One snapshot out of each arm's two hundred

| Arm | Kept | density 0.80 | left 5 blocked | right 5 blocked | both edges blocked | left half dead | density 0.15, no fault |
|---|---|---|---|---|---|---|---|
| baseline | run 2900, ck 6 | 81.5 | 95.5 | 99.5 | 59.0 | 97.0 | 99.5 |
| blocked-trained | run 3600, ck 13 | 92.0 | 99.5 | 100.0 | 99.5 | 94.0 | 100.0 |
