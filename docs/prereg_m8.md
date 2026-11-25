# M8 pre-registration: the selection test

Written 2026-11-23, before any policy with a seed from 10 to 19 was trained and before
any forest with a seed from 3,000,000 up was generated. Nothing below is edited after
results exist. Results and any deviations go in a separate file.

## The question

One training recipe produces policies that look identical inside the training
conditions and differ by up to 52 points in forest four times denser. Milestone 7
showed that neither a safety monitor nor an ensemble removes that lottery at run time.

The remaining cheap answer is selection: train several policies, fly each on a small
test just outside the training range, and keep the one that does best. This only works
if a near-range score ranks policies the way far-range performance does. That idea came
out of a failed prediction in milestone 5, on ten policies. It has never been tested on
policies it was not derived from. This milestone is that test.

## Already known when this was written

Everything below comes from the ten census policies (seeds 0 to 9). The idea was read
off these same policies, so these figures are where the hypothesis came from. They are
not evidence for it.

- Rank correlation across the ten policies between success at density 0.50 on the census
  forests and success at 0.80 on the milestone 7 forests: +0.89. For 0.30 it is +0.83.
  For 0.15, inside the training range, it is +0.46.
- Picking by the census score at 0.50 chooses seed 2, which scored 82.0% at 0.80 on the
  milestone 7 forests: third of ten and 11.8 points above the median. The top three by
  that score were the top three at 0.80.
- At 0.30, four policies tied for the top score. At 0.15, three did. The policies tied
  at the top in range averaged 79.8% at 0.80, which is 9.6 points above the median, so
  even the in-range score is not pure noise in that sample.
- Across the ten, the 0.50 score had rank correlations of +0.13 and +0.24 with the two
  sensor faults. The policy picked by it happened to place first and second under those
  faults anyway. That is why the fault prediction below is stated on the correlations
  and not on where one policy lands.
- Nothing about any policy with a seed above 9.

## Design, fixed in advance

- Ten new policies, seeds 10 to 19, the unchanged recipe (PPO, 2.6 million steps, 4
  parallel environments, densities 0 to 0.2, speed limit 2.5 m/s, clean sensors), trained
  on the Mac by `scripts/selection.py`, which calls the same training code as the census.
- Selection forests: seeds 3,000,000 to 3,000,199. Each policy flies them at density
  0.15, 0.30 and 0.50.
- Test forests: seeds 4,000,000 to 4,000,199. Each policy flies them at density 0.80,
  and at density 0.15 with the left half of the fan dead and with the centre five beams
  dead.
- Neither set of forests has been used by any earlier milestone. Selection and test use
  different forests so that a policy cannot look good on both by suiting particular
  forests.
- 60 cells, 200 forests each, all reported.
- The selection rule: take the policy with the highest success on the selection forests
  at density 0.50. A tie goes to the higher selection score at 0.30, then to the lowest
  seed number. Nothing measured on the test forests enters the rule.
- "Among the best three" means fewer than three policies scored strictly higher.
- No seed is dropped. A run whose last training log line shows success under 80% is
  reported as a failed run and stays in every table.
- No rescue. Nothing about the recipe, the rule or the forests is changed and rerun
  inside this milestone.

## Predictions

P1. The pick is good. The policy chosen by the rule is among the best three of the ten
at density 0.80 on the test forests, and scores at least 8 points above the median of
the ten. Point prediction for the pick: 80%.

P2. The ranking is good beyond one pick. The three policies with the highest selection
scores at 0.50 have a mean success at 0.80 at least 10 points above the mean of the
other seven.

P3. The selection score ranks the policies. The rank correlation between selection
success at 0.50 and test success at 0.80 is at least +0.60. Point prediction: +0.75.

P4. A test inside the training range cannot select. The ten selection scores at 0.15
span 4 points or less, and their rank correlation with 0.80 is at least 0.20 below the
0.50 score's.

P5. Harder is better than easier. The 0.50 score has a higher rank correlation with
0.80 than the 0.30 score does, and its pick scores at least as high at 0.80 as the
average of the policies tied for the top score at 0.30. This is the least certain
prediction: on the census forests alone the two were level.

P6. Selecting for dense forest does not select for sensor faults. The rank correlations
between the 0.50 selection score and success under each fault are both below +0.50.

P7. The lottery repeats on new seeds. At density 0.80 the ten new policies span at
least 25 points, with a median between 60% and 78%. Point prediction for the median:
69%.

## How the result will be read

- The method is supported only if P1, P2 and P3 all hold. If P3 fails, the method is
  not supported wherever the single pick lands, because one pick can be lucky.
- For scale: a policy picked at random is among the best three 30% of the time, and a
  shuffled ranking of ten reaches a rank correlation of +0.60 about 4% of the time. The
  summary reports that shuffled-ranking chance for the measured value.
- If the method is supported, the claim is limited to this recipe, this task, and the
  step from density 0.50 to 0.80.
- A pooled look at all twenty policies will be reported and labelled exploratory. The
  first ten generated the hypothesis and were flown on different forests.

## Known limits, stated in advance

- Ten policies. A rank correlation from ten points has a wide margin of error, and P1
  rests on a single pick.
- Selection reduces the lottery. It does not close it: the best policy available is
  still whatever the ten runs happened to produce.
- It costs ten training runs to ship one policy. On this recipe that is about an hour
  on a laptop. On a real training budget it may not be affordable.
- Sensor faults are outside what this selection can address if P6 holds.
- The far condition here is still the same kind of forest, only denser. Nothing is said
  about conditions that differ in kind.
