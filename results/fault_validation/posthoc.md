# Fault validation: follow-up checks

Exploratory, run after the pre-registered results. Not pre-registered tests.

Validation cells used forests from seed 8,000,000 and test cells from 9,000,000.

## Against a typical snapshot instead of the last one

Each entry is the chosen snapshot's success minus the average of that run's mature snapshots, in points, with its standard error in brackets. A rule that knows nothing about a condition should score about zero.

| Chosen by validation on | left half dead | centre 5 dead | left 5 blocked | centre 5 frozen | right half dead | density 0.80 |
|---|---|---|---|---|---|---|
| left half dead | +5.4 (1.7) | -2.1 (1.2) | -0.9 (11.2) | +0.7 (0.9) | -6.3 (2.4) | -4.2 (3.1) |
| centre 5 dead | +0.8 (2.0) | +3.2 (1.0) | +2.0 (11.5) | +0.4 (0.9) | +0.1 (2.2) | -4.5 (4.5) |
| left 5 blocked | +1.2 (1.2) | +2.2 (0.7) | +38.4 (6.3) | +1.5 (1.0) | +1.4 (1.4) | +1.9 (4.0) |
| density 0.50 | -3.5 (2.5) | -1.8 (1.3) | -6.1 (12.6) | -0.4 (0.7) | -0.6 (2.3) | +17.3 (2.4) |
| all four | +0.9 (1.1) | +2.2 (0.8) | +31.0 (7.1) | +1.9 (0.9) | +1.8 (1.6) | +1.3 (4.2) |

## Could the same-fault gains be an accident?

- left half dead: the rule reaches 95.6. With each run's validation scores shuffled among its snapshots it averages 88.0, and 1 of 20,000 shuffles reached the real figure.
- centre 5 dead: the rule reaches 80.9. With each run's validation scores shuffled among its snapshots it averages 77.1, and 8 of 20,000 shuffles reached the real figure.
- left 5 blocked: the rule reaches 96.8. With each run's validation scores shuffled among its snapshots it averages 51.3, and 0 of 20,000 shuffles reached the real figure.

## Which skills move together during training?

Rank correlation between two test conditions across the mature snapshots of a run, averaged over the runs.

| | left half dead | centre 5 dead | left 5 blocked | centre 5 frozen | right half dead | density 0.80 |
|---|---|---|---|---|---|---|
| left half dead | 1 | +0.11 | +0.13 | +0.19 | -0.46 | -0.02 |
| centre 5 dead | +0.11 | 1 | +0.13 | +0.26 | +0.02 | -0.12 |
| left 5 blocked | +0.13 | +0.13 | 1 | +0.36 | -0.04 | -0.06 |
| centre 5 frozen | +0.19 | +0.26 | +0.36 | 1 | -0.11 | -0.15 |
| right half dead | -0.46 | +0.02 | -0.04 | -0.11 | 1 | -0.01 |
| density 0.80 | -0.02 | -0.12 | -0.06 | -0.15 | -0.01 | 1 |

## Mean success by snapshot

| Test condition | ck 1 | ck 2 | ck 3 | ck 4 | ck 5 | ck 6 | ck 7 | ck 8 | ck 9 | ck 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| left half dead | 77.5 | 84.5 | 86.2 | 88.8 | 85.8 | 92.1 | 89.5 | 90.0 | 92.2 | 93.4 |
| centre 5 dead | 73.2 | 76.1 | 77.8 | 77.6 | 75.7 | 79.0 | 78.3 | 77.2 | 79.3 | 76.8 |
| left 5 blocked | 17.6 | 35.1 | 50.6 | 45.4 | 65.0 | 73.8 | 56.0 | 73.5 | 53.3 | 42.0 |
| centre 5 frozen | 74.5 | 82.9 | 82.0 | 82.0 | 81.1 | 82.5 | 82.6 | 81.7 | 82.2 | 83.8 |
| right half dead | 76.8 | 84.7 | 88.6 | 86.5 | 87.5 | 87.6 | 90.8 | 88.0 | 85.9 | 84.5 |
| density 0.80 | 17.2 | 50.0 | 70.8 | 71.2 | 65.8 | 64.3 | 58.2 | 63.6 | 64.2 | 71.5 |

## Is any one snapshot good at everything?

| Snapshot kept | density 0.80 | left half dead | centre 5 dead | left 5 blocked |
|---|---|---|---|---|
| The last one | 71.5 | 93.4 | 76.8 | 42.0 |
| Best possible for that condition alone | 83.8 | 97.2 | 82.6 | 97.0 |
| Best all-rounder, chosen with the test forests | 71.8 | 92.2 | 80.5 | 89.1 |
| The pre-registered all-four rule | 66.8 | 91.1 | 79.8 | 89.4 |
| A two-stage rule thought of afterwards | 79.5 | 86.1 | 77.0 | 88.2 |

The two-stage rule: among the snapshots that reach 90% with the blocked beams on the validation forests, keep the one with the best validation score at density 0.50. It was devised after seeing these results, so its figures are a lead for a future test and not a result.

## The blocked-beam fault

- Mature snapshots that cope (90% or more), run by run: 4, 4, 3, 4, 5, 2, 2, 7, 2, 0 of 7.
- The last snapshot copes in 4 of 10 runs. The snapshot chosen by the blocked-beam validation copes in 9.
- 21% of mature snapshots score between 10% and 90%. The rest are near one end or the other.

## How many validation forests does each fault need?

Gain over the last snapshot when the rule sees only a random subset of the validation forests.

| Validation forests | left 5 blocked | centre 5 dead | left half dead |
|---|---|---|---|
| 5 | +52.9 | +1.5 | +0.1 |
| 10 | +53.4 | +1.9 | +0.5 |
| 25 | +53.9 | +2.7 | +1.4 |
| 50 | +54.3 | +3.6 | +2.1 |
| 100 | +54.5 | +4.2 | +2.4 |
| 200 | +54.8 | +4.1 | +2.2 |
