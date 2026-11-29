# M23 pre-registration: a decaying learning rate and late-training wander

Written 2026-11-28, before any policy with a decaying learning rate was trained. Nothing
below is edited after results exist. Results and any deviations go in a separate file.
This file, the training-script change and the experiment script are committed to git
before the run.

## The question

Across milestones 9, 10, 12, 13 and 17, a policy's skill outside the training range
wandered up and down as training continued, even after average performance flattened out.
In milestone 17 (5.2 million steps, twenty snapshots, constant learning rate `3e-4`),
mean dense-forest success in a 10% wind plateaued at 56% from the eighth snapshot onward,
while single runs moved by 7.7 points on average from one snapshot to the next in the
second half of training (snapshots 11 to 20) and spanned 26.1 points from their lowest
to their highest snapshot. Keeping the last snapshot gave 53.1%, 13.2 points below the
snapshot chosen by validation (66.4%).

A standing guess in the project notes is that the constant learning rate causes that
wander. This milestone tests that guess directly with one single change: linearly
decaying the PPO learning rate from `3e-4` to `0` over the 5.2 million steps.

## What changes in the code

- `scripts/train.py` gains `--lr-schedule` with choices `constant` (default) and
  `linear` (`lr * progress_remaining`). With the default `constant`, `learning_rate` is
  unchanged bit for bit.
- `scripts/lr_decay.py` trains the ten new runs, evaluates them, and compares them with
  milestone 17's ten constant-LR runs read from `results/long_training/results.jsonl`.

## Design, fixed in advance

- One new group of ten runs, `linear_lr`, seeds 14000 to 14900, 5.2 million steps, twenty
  snapshots (one every 260,000 steps), using the exact milestone 17 recipe (blocked beams,
  eight past commands, wind drawn from 0 to 15% of weight, motor lag drawn from 30 to 130
  ms) plus `--lr-schedule linear`.
- Comparison group: milestone 17's ten constant-LR runs (`constant_lr`, seeds 8000 to
  8900), read from `results/long_training/results.jsonl` without re-flying.
- Validation forests (from seed 17,000,000) and test forests (from seed 18,000,000, 200
  per test cell, 50 per blocked-sensor validation gate) are reused from milestone 17 on
  purpose so the comparison is free of forest-to-forest variation. As in milestone 21,
  these forests are not sealed (milestone 17's scores on them are already known), while
  the new runs never see them during training.
- Every one of the 200 new snapshots flies the three validation cells (`density 0.50` in
  10% wind, plus left and right blocked-sensor gates) and the two primary dense-forest
  test cells (`density 0.80` in 10% wind and in calm air), so late-training wander is
  measured on every snapshot 1 to 20 (1,000 cells).
- Each run's chosen snapshot (by the staged rule of milestone 15) and its last snapshot
  (snapshot 20) also fly the remaining four milestone 17 test cells (`sparse wind 10%`,
  `dense wind 20%`, `left 5 blocked wind 10%`, `dense calm 110 ms`), up to 80 more cells.
- About 1,060 to 1,080 cells total. Run by `scripts/lr_decay.py` on the Mac, about 2.5 to
  3 hours. No run is dropped. No rescue. Seeds 14000 to 14900 have never been used.

## Already known when this was written

- All milestone 17 figures on these forests for `constant_lr` (seeds 8000 to 8900),
  density 0.80, 70 ms lag:
  - Chosen snapshot: 66.4% in 10% wind, 75.5% calm, 43.5% in 20% wind, 74.0% calm at 110
    ms, 99.0% sparse 10% wind, 10 of 10 runs coping with left 5 blocked.
  - Last snapshot (snapshot 20): 53.1% in 10% wind, 63.0% calm, 35.0% in 20% wind, 57.1%
    at 110 ms.
  - Chosen minus last in 10% wind: +13.2 points (SE 4.7).
  - Second-half wander (snapshots 11 to 20) in 10% wind: mean absolute step-to-step
    change 7.7 points, mean max-minus-min span 26.1 points.
- No policy in this project has ever been trained with a decaying learning rate.
- `scripts/lr_decay.py` was checked end to end on a tiny trial (`--tag trial`, 2 runs of
  16,000 steps, 4 snapshots, 3 forests per cell) and those trial files were deleted.

## Predictions

All at density 0.80 with 70 ms of motor lag unless stated. "Second half" means snapshots
11 to 20 (2.86 to 5.20 million steps). Differences between `linear_lr` and `constant_lr`
are means with the standard error for two separate groups of ten runs.

R1. In the second half of training, mean absolute step-to-step change between
neighbouring snapshots in 10% wind is at least 3 points smaller for `linear_lr` than for
`constant_lr`.

R2. In the second half of training, mean within-run span (max minus min across snapshots
11 to 20) in 10% wind is at least 8 points smaller for `linear_lr` than for
`constant_lr`.

R3. The final snapshot (snapshot 20) of `linear_lr` beats the final snapshot of
`constant_lr` by at least 6 points in 10% wind.

R4. The selection gap (`chosen minus last`) in 10% wind is at least 5 points smaller for
`linear_lr` than for `constant_lr`.

R5. The chosen snapshot of `linear_lr` is no more than 3 points below `constant_lr`'s
chosen snapshot in 10% wind. (Taming wander should not cap peak performance.)

R6. The final snapshot of `linear_lr` beats `constant_lr`'s final snapshot by at least 5
points in calm air.

R7. At the chosen snapshot, `linear_lr` keeps at least 97% in sparse forest with 10% wind
and copes with the left five beams blocked in that wind (90% of 200 flights) in at least
9 of 10 runs.

R8. Even with a decaying learning rate, a 10% wind still costs `linear_lr`'s chosen
snapshot at least 6 points against calm air (paired by run).

## How the result will be read

Each reading is written on the quantity it is about.

- "A constant learning rate is a major cause of late-training wander" is supported only if
  R1 and R2 both hold.
- "Linear learning-rate decay removes the need for checkpoint selection" is supported
  only if R3 holds and `linear_lr`'s `chosen minus last` gap in 10% wind is no more than
  3 points.
- If R1 and R2 hold while R5 fails, decaying the learning rate to zero settled the policy
  too early, trading away peak dense-forest skill for stability.

## Known limits, stated in advance

- Reused forests from milestone 17 (not sealed), so comparison is paired on the same
  forests while milestone 17's numbers were already known.
- Only one schedule (linear decay from `3e-4` to `0` over 5.2 million steps) is tested;
  cosine decay, non-zero floors and shorter budgets are not tested.
- Tested on the milestone 17 recipe (no velocity history, no wind input, no air drag) so
  it compares directly against milestone 17's 20-snapshot baseline.
- Ten runs per group, 21 forward beams, simulation only.
