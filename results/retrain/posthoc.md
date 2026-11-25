# Retraining: follow-up checks

Exploratory, run after the pre-registered results. Not pre-registered tests.

## Was the fault training switched on?

Success rate during training itself, averaged over ten runs of each recipe. Faults on half the flights should pull it down.

| Part of training | Baseline recipe | Fault recipe |
|---|---|---|
| 0.6 to 1.3 million steps | 96.8 | 91.8 |
| 1.4 to 2.1 million steps | 99.5 | 96.5 |
| 2.2 to 2.6 million steps | 99.6 | 97.0 |

## Do fault-trained policies cope better with the faults they trained on?

Ten census policies against the ten fault-trained ones, 150 training forests at density 0.15.

| Sensor condition | Baseline mean (lowest to highest) | Fault-trained mean (lowest to highest) | Difference | Standard error |
|---|---|---|---|---|
| clean sensors | 99.6 (98.7 to 100.0) | 99.6 (98.7 to 100.0) | +0.0 | 0.2 |
| the training faults, on every flight | 88.9 (84.0 to 94.0) | 89.7 (83.3 to 93.3) | +0.9 | 1.3 |
| five scattered beams dead | 96.6 (94.0 to 99.3) | 96.2 (91.3 to 98.7) | -0.4 | 0.8 |
| left half of fan dead | 85.0 (69.3 to 98.7) | 86.9 (74.7 to 94.7) | +1.9 | 3.7 |
| centre 5 beams dead | 78.3 (71.3 to 89.3) | 80.3 (72.7 to 88.0) | +2.1 | 2.5 |

## How much did single policies move?

Success at density 0.80 on the same 200 forests. A change is counted as beyond noise when it is more than twice its own standard error, computed forest by forest.

| Step | Mean change | Policies that moved more than 10 points | Rank correlation before and after |
|---|---|---|---|
| 1x to 2x | -12.8 | 6 of 10 | +0.09 |
| 2x to 3x | +13.7 | 7 of 10 | -0.44 |
| 1x to 3x | +0.9 | 6 of 10 | +0.08 |

Between 1x and 3x, 7 of 10 policies changed by more than twice the standard error of their own change. The median change was 12.0 points.

## Does the near-range score move with the far-range score?

Both scores here come from forests with the same seeds, and the forest at density 0.50 is the forest at 0.80 with trees removed, so the two share their layouts. Milestone 8 used separate forests. Read these as a lead.

- Across the 20 steps (ten policies, two steps each), the change in success at density 0.50 and the change at 0.80 have a correlation of +0.90 (rank correlation +0.88, shuffled-pairing chance under 0.001).
- Across the 30 snapshots, success at 0.50 and at 0.80 have a rank correlation of +0.83.
- The snapshot with the highest score at 0.50 (97.5) scored 84.0 at 0.80, place 3 of 30. The 30 snapshots average 68.1 at 0.80.
