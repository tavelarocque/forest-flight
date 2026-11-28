# M20 pre-registration: the velocity history and the wind input together

Written 2026-11-28, before any policy of this milestone was trained. Nothing below is
edited after results exist. Results and any deviations go in a separate file. This file,
the environment change and the script are committed to git before the run.

## The question

Two inputs have helped. A history of the vehicle's own velocity, 160 ms of it, made a
better flier in every condition in milestone 18: 75.2% of dense-forest flights in calm
air on the milestone 19 forests, against 68.5% for the ordinary policy. A wind input
removes most of what wind costs, and in milestone 19 an estimate worked out from the
policy's own observation kept most of that: with 0.02 m/s of velocity error, 55.8% in a
20% wind against 46.4% for the velocity history. But no single policy has both, and the
policy with the wind input was trained on the true wind. Left blank, it fell to 22.5% in
a 20% wind, 15 points below the ordinary policy.

This milestone asks whether one policy can have the strengths of both and lose the
weakness. It trains a policy that sees both inputs, once on the true wind and once on
the estimate, with the input sometimes blank in training.

## What changes in the code

The environment can now fill the wind input itself, with the estimate from
`forest_flight/estimator.py` (option `wind_source="estimate"`), with a velocity error
drawn per flight (`estimate_noise`), and blank for a whole flight with a given
probability (`wind_blank`). With these options off the environment is unchanged bit for
bit, checked on three settings and two forests. Flown with the environment's own
estimate, a milestone 19 policy reproduces its milestone 19 flights exactly, checked on
twelve forests in three conditions.

## Design, fixed in advance

- Two new groups of ten runs, 2.6 million steps each, ten snapshots per run, the recipe
  of milestones 16 to 18 (blocked beams, eight past commands, wind up to 15% of weight,
  motor lag 30 to 130 ms), plus:
  - both_truth, seeds 11000 to 11900: the velocity history and the wind input, trained
    on the true wind.
  - both_estimate, seeds 12000 to 12900: the same, trained on the estimate. Every
    training flight draws a velocity error between 0 and 0.05 m/s, and one flight in
    five has the wind input blank from start to end.
- The estimate is always smoothed over 0.2 s and always assumes 70 ms of motor lag.
- Three groups that already exist, each at the snapshot milestone 18 chose, flown on the
  same test forests: the ordinary policy (20 runs), the velocity history (10) and the
  wind input trained on the truth (10, "told").
- Every snapshot of the new groups flies the validation flights of milestones 15 to 18
  (density 0.50 with wind at 10%, 200 forests; five blocked beams on the left and on the
  right in that wind, 50 forests each), from seed 25,000,000, with the wind input filled
  by the estimate at 0.02 m/s of error. That is the input a vehicle would have, so it is
  also the input the snapshot is chosen on, for both new groups. The staged rule of
  milestone 15 keeps one snapshot per run.
- The kept snapshots fly test forests from seed 26,000,000, 200 per cell, 70 ms of lag
  unless stated, with the estimate at 0.02 m/s unless the condition says otherwise:
  density 0.80 in calm air, with wind at 10% and at 20%; density 0.80 with wind at 10%
  and motors at 110 ms; density 0.15 with wind at 10%; density 0.15 with the left five
  beams blocked and wind at 10%. For the groups with a wind input, four more at density
  0.80: wind 20% with the estimate at 0.05 m/s, wind 20% told the true wind, wind 20%
  with the input blank, wind 10% with the input blank. The ordinary policy flies only
  the three dense-forest conditions without faults or extra lag.
- 600 validation cells and 420 test cells, all reported. Run by
  `scripts/both_inputs.py` on the Mac, about five hours.
- No run is dropped. No rescue. Seeds 11000 to 12900 and forests from 25,000,000 have
  never been used.

## Already known when this was written

- All results of milestones 3 to 19. The numbers above are from the milestone 19
  forests (from 22,000,000), not the forests of this milestone.
- On those forests at density 0.80, the told policies with the estimate at 0.02 m/s:
  69.8% calm, 63.8% with wind at 10%, 55.8% at 20%. With the input blank at 20%: 22.5%.
  The velocity history: 75.2%, 67.3%, 46.4%. The ordinary policy: 68.5%, 60.9%, 37.5%.
- From the exploratory checks of milestone 19: the same estimate setting lost 3.2
  points against the truth on one set of 200 forests and 0.4 on another, so differences
  of a few points between estimate settings are not reliable. In a 20% wind, less
  smoothing did better; 0.2 s is kept here so that this milestone can be compared with
  the last one.
- The environment change and the script were run end to end on tiny throwaway policies
  of 16,000 steps, with three forests a cell. Those files were deleted.
- No policy has ever been trained with an estimated or a blanked wind input, or with
  both the velocity history and the wind input.

## Predictions

All at density 0.80 with 70 ms of lag. "Trained on the estimate" is both_estimate, at its
chosen snapshots, with the estimate at 0.02 m/s unless stated. Differences between two
groups of runs are means, with the standard error for two separate groups.

F1. Trained on the estimate, both inputs together are no more than 3 points below the
velocity history in calm air.

F2. They are at least 8 points above the velocity history with wind at 20%.

F3. They are at least as good as the velocity history with wind at 10%.

F4. With the wind input blank in a 20% wind, they are no more than 5 points below the
velocity history in that wind. Training with the input sometimes blank should teach the
policy to fly on its velocity history when the input says nothing.

F5. Trained on the true wind instead (both_truth), the blank input leaves the policy at
least 10 points below the velocity history in a 20% wind. That is, the collapse of
milestone 19 comes back when the training never shows a missing input.

F6. Going from the true wind to the estimate at 0.05 m/s in a 20% wind costs
both_estimate at least 3 points less than it costs both_truth. Each group's cost is the
mean of its policies' paired differences. Low confidence: the training error reaches
0.05 m/s only at the top of its range.

F7. Trained on the estimate, the policy keeps at least 97% in sparse forest with wind
at 10%, and copes with the left five beams blocked in that wind (90% of 200 flights) in
at least 9 of 10 runs.

F8. Replication of milestone 19 on new forests: the told group, flown with the estimate
at 0.02 m/s, is at least 5 points above the velocity history with wind at 20%.

## How the result will be read

Each reading is written on the quantity it is about.

- "One policy is now the best usable recipe in every condition tested" is supported only
  if, trained on the estimate, both inputs together are no more than 2 points below the
  velocity history in calm air, at least as good with wind at 10% and with motors at 110
  ms, at least 5 points better with wind at 20%, and, with the wind input blank in a 20%
  wind, still at least as good as the ordinary policy there. Every part is a success
  rate in the named condition. This is a stricter test than F1 to F4 together, on
  purpose.
- "Training on the estimate, with the input sometimes blank, removes the collapse" is
  supported only if, with the input blank in a 20% wind, both_estimate is at least 10
  points above both_truth.
- "The velocity history adds to the wind input" is supported only if both_truth, flown
  with the estimate, is at least 3 points above the told group in calm air and no worse
  with wind at 20%.
- If F2 fails while F1 holds, training on the estimate with blanks taught the policy to
  lean on its history and mostly ignore the wind input. The tables will show it as a
  small gap between the estimate and the blank input inside both_estimate.
- If F4 fails, one blank flight in five in training is not enough to stop the collapse.
- If F7 fails, adding inputs cost the fault skill, and that matters more than the wind.
- A score with the true wind is never a result about a vehicle. A score with the
  estimate is a result about this simulator's wind, which has no drag, with a velocity
  error of a size chosen by hand.

## Known limits, stated in advance

- Everything in the known limits of milestone 19 still holds. The simulator has no air
  drag, so the wind is the only force that is not gravity, thrust or contact, and the
  estimate is nearly exact when the velocity is. The velocity error is independent from
  reading to reading, which is the worst case for differencing. The policy's own
  velocity inputs stay exact. A real vehicle would use an accelerometer.
- The blank input in training is all or nothing for a whole flight. A real estimator can
  also fail partway through a flight, or give a wrong value rather than none. Neither is
  tested.
- The snapshots of the two new groups are chosen with the estimate, while the old groups
  keep the snapshots milestone 18 chose with the true wind or with no wind input. The
  old groups' choice was made on their own terms and is not redone here.
- Ten runs per new group. Wind strengths and velocity errors chosen by hand. Still 21
  forward beams and more spare thrust than figures reported for the real vehicle.
