# Checkpoint selection: follow-up checks

Exploratory, run after the pre-registered results. Not pre-registered tests.

## Could the gain be an accident?

- Validation cells used forests from seed 6,000,000 and test cells from 7,000,000. The two sets share no forest.
- Breaking the link by shuffling each run's validation scores among its snapshots and applying the same rule gives a mean of 59.7 at density 0.80. In 20,000 shuffles, 0 reached the real figure of 82.8.
- A randomly chosen mature snapshot averages 65.5. The last snapshots average 71.5, which a random mature pick reaches 8% of the time, so the last snapshots were a little lucky and the comparison against them is the harder one.
- Place of the chosen snapshot among the 10 in its own run, by test score: 1, 1, 1, 1, 1, 1, 2, 4, 1, 2. It was the best in 7 of 10 runs.
- Gain run by run: +6.5, +25.0, +6.0, +34.5, +9.0, +10.0, +0.0, +3.0, +19.5, +0.0.

## How much does skill move between snapshots?

- Between neighbouring mature snapshots, 0.52 million steps apart, success at density 0.80 changed by a median of 13.0 points, and by more than 10 points in 58% of steps.
- On separate forests, the change in validation success at 0.50 and the change in test success at 0.80 across those 60 steps have a correlation of +0.85 (rank +0.86).
- Mean success at density 0.80 by snapshot: 17.2, 50.0, 70.8, 71.2, 65.8, 64.3, 58.2, 63.6, 64.2, 71.5.

## Why did in-range validation do better than predicted?

| Run | In-range success of each snapshot | Snapshots tied at the top |
|---|---|---|
| 1000 | 97.5, 97.5, 100.0, 100.0, 99.0, 99.5, 95.0, 100.0, 99.5, 100.0 | 4 |
| 1100 | 69.0, 92.0, 99.0, 100.0, 99.5, 99.0, 98.0, 98.0, 99.5, 97.5 | 1 |
| 1200 | 92.0, 97.0, 98.5, 100.0, 100.0, 100.0, 99.5, 99.5, 99.5, 99.5 | 3 |
| 1300 | 84.5, 97.0, 100.0, 99.0, 95.5, 99.5, 99.5, 99.0, 99.0, 99.0 | 1 |
| 1400 | 90.5, 100.0, 98.0, 100.0, 99.0, 99.5, 100.0, 100.0, 99.0, 100.0 | 5 |
| 1500 | 87.5, 97.0, 99.5, 100.0, 99.5, 99.5, 99.5, 99.0, 99.5, 99.5 | 1 |
| 1600 | 98.5, 93.5, 98.0, 99.5, 99.5, 100.0, 99.5, 99.0, 99.0, 100.0 | 2 |
| 1700 | 69.5, 99.0, 97.5, 99.5, 99.5, 99.5, 100.0, 96.0, 98.5, 99.5 | 1 |
| 1800 | 92.0, 99.0, 100.0, 99.5, 100.0, 98.5, 99.0, 99.0, 99.0, 99.0 | 2 |
| 1900 | 85.0, 99.5, 99.5, 100.0, 100.0, 100.0, 100.0, 99.5, 100.0, 100.0 | 6 |

- With the tie-break (the later snapshot), the in-range rule's snapshots average 80.7 at density 0.80. Averaging over the tied snapshots instead gives 78.4, a gain of +6.9, or 56% of the gap.
- The near-range rule had no ties in any run.
- Inside single runs the in-range score and the far-range score have a mean rank correlation of +0.34. Small dips inside the range tend to coincide with large drops outside it.

## How many validation forests does the rule need?

The rule reapplied using random subsets of the 200 validation forests, 1,000 subsets per size.

| Validation forests | Mean success of the chosen snapshots at 0.80 | Gain over the last snapshot | Share of the gap |
|---|---|---|---|
| 10 | 72.6 | +1.1 | 9% |
| 25 | 76.5 | +5.1 | 41% |
| 50 | 79.2 | +7.8 | 63% |
| 100 | 81.1 | +9.6 | 78% |
| 200 | 82.8 | +11.3 | 92% |

## The unrelated fault, run by run

Success with the left 5 beams blocked.

| Run | 1000 | 1100 | 1200 | 1300 | 1400 | 1500 | 1600 | 1700 | 1800 | 1900 |
|---|---|---|---|---|---|---|---|---|---|---|
| Last snapshot | 99.0 | 97.5 | 0.5 | 92.5 | 0.0 | 25.5 | 0.5 | 91.5 | 2.0 | 0.0 |
| Chosen snapshot | 99.5 | 2.0 | 3.5 | 94.5 | 99.5 | 28.5 | 0.5 | 98.5 | 98.5 | 0.0 |
