# M10 pre-registration: checkpoint selection

Written 2026-11-23, before any policy with a training seed of 1000 or above was trained
and before any forest with a seed from 6,000,000 up was generated. Nothing below is
edited after results exist. Results and any deviations go in a separate file.

## The question

Milestone 9 found that a policy's skill outside the training range is not fixed. It
moved by tens of points between snapshots of the same training run, while skill inside
the range stayed flat. Whoever stops training takes whatever the policy happens to be
doing at that moment.

The same data suggested a remedy. Each time a policy was trained on, its score just
outside the range and its score far outside it moved together. If that holds, the fix
is ordinary practice with one change: save snapshots during training, score each one on
a validation set, keep the best. The change is that the validation set sits just
outside the training conditions, because inside them every snapshot looks the same.

This milestone tests that, with the weaknesses of the earlier evidence removed.

## What is different from the evidence so far

- Separate forests. In milestone 9 the near and far scores came from forests that share
  their layouts. Here validation and test use different forests.
- Independent runs. Earlier seeds shared three quarters of their training forests. Here
  the seeds are 100 apart and each run uses four streams, so no run shares a forest
  stream with another.
- One uninterrupted run per policy. Milestone 9 trained on from saved policies in
  stages.
- Bars written relative to quantities measured in this run, as in milestone 9.

## Already known when this was written

- All results of milestones 3 to 9, including: across 20 training stages in milestone
  9, the change in success at density 0.50 and at 0.80 had a correlation of +0.90 on
  forests with shared layouts. Across ten policies on separate forests in milestone 8
  the rank correlation was +0.62.
- Between stages 2.6 million steps apart, single policies moved by a median of 12
  points at density 0.80. How much they move between snapshots 0.52 million steps apart
  is not known.
- Nothing about any policy from these seeds or any forest in these ranges.

## Design, fixed in advance

- Ten training runs, seeds 1000, 1100, up to 1900. The unchanged recipe, clean sensors,
  5.2 million steps each, which is twice the usual length, without interruption.
- Ten snapshots per run, one every 0.52 million steps. The last snapshot is the policy
  at 5.2 million steps.
- Validation forests: seeds 6,000,000 to 6,000,199. Every snapshot flies them at density
  0.50 and at density 0.15.
- Test forests: seeds 7,000,000 to 7,000,199. Every snapshot flies them at density 0.80,
  and at density 0.15 with the left five beams blocked.
- 100 snapshots, 400 cells, 200 forests each, all reported. Run by
  `scripts/checkpoints.py` on the Mac.
- The rule: within each run, keep the snapshot with the highest validation success at
  density 0.50. A tie goes to the later snapshot. All ten snapshots are candidates.
  Nothing from the test forests enters the choice.
- The comparison rule: within each run, keep the snapshot with the highest validation
  success at density 0.15, inside the training range, with the same tie-break.
- "Mature" snapshots are numbers 4 to 10, from 2.08 million steps on. Mature snapshots
  are used for measuring drift and correlation. They play no part in the rule.
- "Best possible" for a run is its snapshot with the highest test score. It is chosen
  with the test forests themselves, so it is flattered by luck. That makes every bar
  written against it harder to clear.
- No run is dropped. No rescue.

## Predictions

C1. Skill far outside the range drifts inside a single run. In at least 7 of the 10
runs, the mature snapshots span more than 15 points at density 0.80. A single score
here has a standard error of about 3 points, so 15 is well clear of noise.

C2. Selection works. Averaged over the ten runs, the snapshot chosen by the rule
recovers at least half of the gap between the last snapshot and the best possible, at
density 0.80 on the test forests. Point predictions: last snapshot 70%, chosen 78%,
best possible 84%.

C3. And the gain is more than noise. The mean gain of the chosen snapshot over the last
one, run by run, is more than twice its own standard error.

C4. Validation inside the training range does not work. The snapshot chosen by success
at density 0.15 recovers less than a quarter of that gap.

C5. Selection narrows the lottery. The spread across the ten runs of the chosen
snapshots' scores at density 0.80 is at most 0.7 of the spread of the last snapshots'
scores. A spread measured on ten runs is uncertain, so this is a weak test.

C6. The two scores move together on separate forests. Across the 70 mature snapshots
the rank correlation between validation success at 0.50 and test success at 0.80 is at
least +0.60, and the mean of the rank correlations inside single runs is at least
+0.40. Point prediction for the pooled figure: +0.65.

C7. Selecting for density does nothing for an unrelated fault. With the left five beams
blocked, the chosen snapshots do not beat the last snapshots by more than one standard
error.

C8. The single snapshot with the highest validation score of all 100 scores above the
80th percentile of mature snapshots at density 0.80.

## How the result will be read

- The method is supported only if C2 and C3 both hold.
- If C1 fails, there is little drift at this time scale, so there is little for
  selection to do, and the result is read as "nothing to select between" and not as a
  failure of selection.
- If C6 fails while C2 holds, the gain is treated as unexplained and not claimed.
- A supported result is limited to this recipe, this task, and the step from density
  0.50 to 0.80.

## Known limits, stated in advance

- Ten runs. The gain is measured as a mean over ten paired differences.
- The rule looks back over the whole run. It is checkpoint selection after the fact. It
  is not a rule for when to stop.
- Selection costs flights: ten snapshots of 200 flights each per run. That is cheap
  here and is still a cost.
- The validation condition was chosen because it is on the way to the test condition.
  For a failure of a different kind, C7 predicts it does not help.
- 200 validation forests give each validation score a standard error of about 2 points,
  so two snapshots within a few points of each other cannot be told apart.
