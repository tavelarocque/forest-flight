# M21 pre-registration: blank flights without noise

Written 2026-11-28, after milestone 20 was scored and before any policy of this milestone
was trained. Nothing below is edited after results exist. Results and any deviations go
in a separate file. This file and the script are committed to git before the run.

## The question

In milestone 20, a policy with both the velocity history and the wind input did better
when it was trained on the true wind (both_truth) than when it was trained on the
estimate (both_estimate), in every condition with an input: 5.5 to 7.5 points. This was
not predicted. both_estimate differed from both_truth in two ways at once: its wind input
held the estimate with a velocity error drawn between 0 and 0.05 m/s, and one training
flight in five had the input blank. This milestone separates the two. It trains one new
group on the true wind with one flight in five blank and no estimate.

## What changes in the code

Nothing in the environment or `scripts/train.py`. Blank flights with the true wind are
already an option (`--wind-blank` without `--wind-source estimate`), added and checked in
milestone 20. The new script is `scripts/blank_training.py`.

## Design, fixed in advance

- One new group of ten runs, truth_blank, seeds 13000 to 13900, 2.6 million steps, ten
  snapshots each, the recipe of milestone 20's both_truth (blocked beams, eight past
  commands, eight velocities shown, wind input shown, wind up to 15% of weight, motor lag
  30 to 130 ms) with one training flight in five blank from start to end.
- Every snapshot flies the validation flights of milestone 20, from seed 25,000,000, with
  the wind input filled by the estimate at 0.02 m/s. The staged rule of milestone 15
  keeps one snapshot per run.
- The kept snapshots fly the ten test cells of milestone 20 on the same test forests,
  from seed 26,000,000, 200 per cell. Nothing of milestone 20 is flown again: both_truth,
  both_estimate, the velocity history, the told group and the ordinary group are read from
  `results/both_inputs/` at the snapshots milestone 20 used.
- 300 validation cells and 10 test cells per run, 100 test cells in all. Run by
  `scripts/blank_training.py` on the Mac, about one and a half hours.
- No run is dropped. No rescue. Seeds 13000 to 13900 have never been used.

## Why the same forests

The test forests of milestone 20 are reused on purpose. Milestone 19 showed that the same
setting can move by about 3 points from one set of 200 forests to another, and this
milestone is about a gap of 6.5 points. On the same forests the new group is compared
with both_truth and both_estimate without that variation. The cost is that those forests
are not sealed: their results for the other groups are known. The new group has never
seen them, and nothing in its training or choice uses them.

## Already known when this was written

- All results of milestones 3 to 20, on these forests.
- The quantity most predictions use, the "average with an input": for each run, the mean
  of its success in four conditions at density 0.80 with the estimate at 0.02 m/s (calm,
  wind 10%, wind 20%, wind 10% with motors at 110 ms), then the mean over runs. both_truth
  73.1 (standard deviation over runs 9.2), both_estimate 66.6 (4.6), velocity history
  63.5 (8.6). The gap between the two milestone 20 groups is 6.5 with a standard error of
  3.3, and random deals of the runs produce gaps that large in each single condition
  between 900 and 2,700 times in 20,000. The gap itself may be partly chance.
- With ten runs per group, the standard error of a difference between two groups on this
  quantity is 2 to 4 points, depending on how much the runs of each group differ (2.1 to
  4.1 when milestone 20's groups stand in for the new one). A difference smaller than
  about 6 points cannot be told from chance. This milestone can end without an answer, and the readouts below say so.
- In milestone 20, a blank input in a 20% wind cost both_truth 22.1 points against the
  estimate, paired by policy (standard error 2.5), and both_estimate 15.2 (1.3).
- The script was not run end to end before this commit: the simulator is not installed in
  the environment where it was written. Its analysis was checked on synthetic results
  made from milestone 20's own rows, which were deleted. Tave runs a short trial on the
  Mac (`--tag trial`) before the real run, and that trial is deleted.

## Predictions

All at density 0.80 with 70 ms of lag and the estimate at 0.02 m/s unless stated.
"Average with an input" is defined above. Differences between groups are means, with the
standard error for two separate groups.

G1. truth_blank is at least 3 points above both_estimate on the average with an input.
That is, the blank flights are not the main cost.

G2. truth_blank is no more than 3 points below both_truth on the average with an input.

G3. With the wind input blank in a 20% wind, truth_blank is no more than 5 points above
both_truth. Milestone 20 suggests the velocity history already does that work.

G4. Blank flights teach the policy to lean less on the input: in a 20% wind, the paired
cost of a blank input against the estimate (mean of each policy's difference) is at least
3 points smaller for truth_blank than for both_truth.

G5. truth_blank is at least 8 points above the velocity history in a 20% wind.

G6. truth_blank is no more than 3 points below the velocity history in calm air.

G7. truth_blank keeps at least 97% in sparse forest with wind at 10%, and copes with the
left five beams blocked in that wind (90% of 200 flights) in at least 9 of 10 runs.

G8. Told the true wind in a 20% wind, truth_blank is no more than 3 points below
both_truth. Blank flights should not cost the skill of using a clean input.

## How the result will be read

All three readouts use the average with an input, the quantity the question is about.

- "The noise in the estimate, not the blank flights, is what cost both_estimate its
  skill" is supported only if truth_blank is at least 3 points above both_estimate and no
  more than 3 points below both_truth.
- "The blank flights are what cost it" is supported only if truth_blank is at least 3
  points below both_truth and no more than 3 points above both_estimate.
- If neither holds, the result is read as unresolved: either both changes cost something,
  or the differences are too small to split with ten runs. The report then gives the
  three averages and their standard errors and says which.
- Each readout's bars are about one standard error. A "supported" here is weak evidence,
  and will be described as such.

## Known limits, stated in advance

- Everything in the known limits of milestones 19 and 20 still holds: no air drag, a
  velocity error of a size chosen by hand and independent between readings, a blank input
  all or nothing for a whole flight, 21 forward beams.
- The test forests are reused and their results for the other groups are known.
- Ten runs. The milestone 20 groups are not retrained, so run-to-run variation in them is
  fixed at what milestone 20 drew.
- Training noise without blank flights (the fourth corner) is not trained. If this
  milestone is unresolved, that corner and more runs are the next step.
