# Staged selection: follow-up checks

Exploratory, run after the pre-registered results. Not pre-registered tests.

## The forests

- Validation cells start at seed 10,000,000 and test cells at 11,000,000. Every cell of a kind used one starting seed: True.

## Is the repeat of checkpoint selection real?

- Choosing by density 0.50 reaches 81.9 at density 0.80. With each run's validation scores shuffled among its snapshots the same rule averages 59.0, and 0 of 20,000 shuffles reached the real figure.
- Against the last snapshot it was better in 10 runs, the same in 0 and worse in 0.
- The last snapshot was a poor draw this time (61.0 against 64.8 for the average mature snapshot). Against the average mature snapshot the gain is +17.1 points (standard error 2.5).

## Is coping with a blocked sensor one skill or two?

- Of 130 mature snapshots, 55 cope on the left (42%) and 65 on the right (50%). If the two were unrelated, 27.5 would cope with both. 26 do.
- Inside single runs the two go together with a mean correlation of +0.05 over the 8 runs where both vary.

| Run | 2000 | 2100 | 2200 | 2300 | 2400 | 2500 | 2600 | 2700 | 2800 | 2900 |
|---|---|---|---|---|---|---|---|---|---|---|
| Mature snapshots coping on the left | 2 | 5 | 4 | 5 | 8 | 8 | 8 | 5 | 0 | 10 |
| on the right | 10 | 12 | 12 | 3 | 0 | 9 | 1 | 1 | 7 | 10 |
| on both | 2 | 5 | 4 | 0 | 0 | 7 | 1 | 0 | 0 | 7 |
| All 20 snapshots passing both validation checks | 1 | 4 | 4 | 0 | 0 | 7 | 1 | 0 | 0 | 9 |

## Is a run with no snapshot that copes with both unlucky, or different?

- 31 of 200 snapshots cope with both sides on the test forests. 4 of 10 runs have none.
- If those snapshots were scattered across the runs at random, a run with none would be rare: the average number of empty runs is 0.28, and 0 of 20,000 random scatterings had 4 or more.

## The staged rule where it had something to choose from

| Runs | Number | Density 0.80: best at 0.50 | staged | Left blocked, staged | Right blocked, staged | Copes with both |
|---|---|---|---|---|---|---|
| At least one snapshot passes both checks | 6 | 81.4 | 76.6 | 98.1 | 98.3 | 6 of 6 |
| No snapshot passes both checks | 4 | 82.6 | 59.1 | 68.2 | 83.1 | 0 of 4 |

A snapshot that copes with both sides on the test forests exists in 6 of 10 runs. The staged rule found one in 6.

## What the rule falls back on when nothing passes

The pre-registered fallback kept the snapshot with the least bad check score, whatever else was true of it. In run 2800 that was snapshot 2, saved before the policy could fly dense forest at all. Two other fallbacks, devised after seeing that:

| Rule | Density 0.80 | Left blocked | Right blocked | Copes with both (runs) | Worst run at density 0.80 |
|---|---|---|---|---|---|
| Staged, as pre-registered | 69.6 | 86.2 | 92.2 | 6 | 11.0 |
| Staged, falling back on the best at density 0.50 | 79.0 | 72.5 | 83.3 | 6 | 68.5 |
| Staged, same fallback as pre-registered but mature snapshots only | 76.7 | 83.6 | 94.1 | 6 | 63.5 |
| Best at density 0.50, no checks | 81.9 | 61.0 | 76.7 | 3 | 69.5 |

## One snapshot out of all two hundred

Someone who trains ten runs ships one policy, not ten. Applying each rule across every snapshot of every run at once:

| Rule | Run and snapshot | Density 0.80 | Left blocked | Right blocked | Left half dead | Right half dead |
|---|---|---|---|---|---|---|
| Best at density 0.50 | run 2300, ck 12 | 87.0 | 25.0 | 92.5 | 96.5 | 90.0 |
| Staged, both checks | run 2900, ck 6 | 81.5 | 95.5 | 99.5 | 97.0 | 89.0 |

26 of 200 snapshots pass both checks. On the test forests they average 72.6 at density 0.80, against 64.8 for all mature snapshots, and 100% of them cope with both blocked sensors.

## When in training do good snapshots appear?

| Snapshots | 1 to 5 | 6 to 10 | 11 to 15 | 16 to 20 |
|---|---|---|---|---|
| Mean success at density 0.80 | 34.0 | 69.5 | 64.1 | 63.2 |
| Share coping with both blocked sensors | 2% | 20% | 20% | 20% |
| Runs whose best-at-0.50 snapshot falls here | 1 | 4 | 4 | 1 |

## A stopping rule on the plain density score

The pre-registered stopping rule could only stop once a snapshot had passed both checks, which never happened in 4 runs. The same patience rule (10 snapshots at least, then 6 without a better one) applied to the validation score at density 0.50 alone:

- stops early in 9 of 10 runs and uses 78% of the training
- keeps 81.9 at density 0.80 against 81.9 for choosing after the full run, a difference of +0.0 points (standard error 0.0)
- stops after snapshot: 11, 20, 17, 18, 13, 19, 18, 12, 16, 12

## How reliable is a 50-forest check?

- Left: 4 of 200 snapshots passed the check and did not cope on the test forests, 6 failed it and did cope.
- Right: 2 passed and did not cope, 8 failed and did cope.
- Of the 26 snapshots passing both checks, 26 cope with both on the test forests. Of the snapshots the staged rule kept in runs where something passed, 6 of 6 do.

## Both sets of runs together

Milestone 10 gained +11.3 points over the last snapshot and this milestone +20.9. Over all 20 runs the gain is +16.1 points (standard error 2.9), better in 18, the same in 2 and worse in 0.
