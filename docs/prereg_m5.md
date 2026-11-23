# M5 pre-registration: the seed census

Written 2026-11-23, before any census policy was trained. Nothing below is edited after
results exist. Results and any deviations go in a separate file.

## The question

Milestone 4 found that two policies trained by the identical recipe scored within 1.5
points of each other inside the training conditions, and 22.5 and 19.5 points apart
outside them. Two seeds show that a difference exists. They cannot show how large the
spread is, whether it grows steadily with distance from the training conditions, or
whether anything measurable inside the training conditions predicts it. Ten seeds can
start to.

## What is already known when this was written

- The two-seed results from milestones 3 and 4, trained and scored on Linux. These
  informed every prediction below, so the predictions are not independent of them.
- Nothing about seeds 2 to 9. Nothing about any seed trained on the Mac.

## Design, fixed in advance

- Ten policies, seeds 0 to 9, the unchanged milestone 2 recipe: PPO, 2.6 million steps,
  4 parallel environments, densities 0 to 0.2, speed limit 2.5 m/s, clean sensors.
- All ten are trained fresh on the same machine by `scripts/census.py`. Seeds 0 and 1 are
  retrained and are not expected to reproduce the earlier Linux policies number for
  number, because floating-point results differ between machines.
- Six conditions, 200 held-out forests each (forest seeds 1,000,000 to 1,000,199), the
  same forests for every pilot:
  1. density 0.15, inside the training range
  2. density 0.30
  3. density 0.50
  4. density 0.80
  5. left half of the fan dead for the whole flight, density 0.15
  6. centre five beams dead for the whole flight, density 0.15
- The classical gap pilot, frozen at its milestone 3 settings, flies each condition once
  as a reference. That makes 66 cells, and all 66 are reported.
- No seed is dropped. A run whose last training log line shows success under 80% is
  reported as a failed run and stays in every table.
- No rescue: nothing about the recipe, the pilots or the evaluation is changed and rerun
  inside this milestone.
- No seed is ever chosen as "the good one" using these forests.

## Analysis, fixed in advance

- Per cell: success rate with a 95% Wilson interval.
- Per condition across seeds: minimum, median, maximum, range, standard deviation, and
  the mean with a 95% percentile bootstrap interval over seeds.
- Rank correlation (Spearman) across seeds between pairs of conditions.
- Against the classical pilot: forest-by-forest counts of which pilot succeeded where
  the other failed.
- Ten seeds can only reveal large effects. A rank correlation from ten points has a wide
  margin of error, roughly plus or minus 0.6, so only strong correlations mean anything.

## Hypotheses and predictions

H1. Inside the training range the seeds are indistinguishable. Prediction: at density
0.15 all ten score between 96% and 100%, a range of 4 points or less.

H2. The spread grows with distance from the training conditions. Prediction: the range
across seeds is larger at 0.50 than at 0.30, and larger at 0.80 than at 0.50. At 0.80 the
range is at least 20 points.

H3. The half-fan fault splits the seeds. Prediction: the range under the left-half fault
is at least 15 points.

H4. The learned policies as a group stay ahead of the classical pilot in dense forest.
Prediction: at least 9 of 10 seeds beat it at 0.50, and all 10 beat it at 0.80.

H5. Performance near the training range does not predict performance far from it.
Prediction: the rank correlation between success at 0.30 and success at 0.80 is below
0.8. This is the weakest prediction. If it is 0.8 or above, then a cheap near-range test
would identify the robust seeds, which would be a useful result in itself.

H6. Robustness to dense forest and robustness to a sensor fault are different things.
Prediction: the rank correlation between success at 0.80 and success under the left-half
fault is between -0.5 and +0.5.

Point predictions for the mean across seeds: 98% at 0.15, 96% at 0.30, 85% at 0.50, 65%
at 0.80, 88% with the left half dead, 89% with the centre beams dead.

## Known limits, stated in advance

- Ten seeds is a small sample. It can bound the spread roughly. It cannot characterise
  its shape.
- The policies train for 2.6 million steps, far fewer than published flight policies of
  the same kind. Part of the spread could be under-training. This milestone does not
  test that, and the write-up must say so.
- One recipe. Nothing here says whether a different recipe would have a smaller spread.
  That is the next question, not this one.
