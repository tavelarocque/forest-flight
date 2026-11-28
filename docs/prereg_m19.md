# M19 pre-registration: a wind estimate in place of the true wind

Written 2026-11-27, before any policy had flown with an estimated wind. Nothing below
is edited after results exist. Results and any deviations go in a separate file. This
file, the estimator and the script are committed to git before the run.

## The question

Milestone 18 trained ten policies that are told the wind force on them exactly. A wind
of 10% of the vehicle's weight costs them 1.7 points in dense forest, against 9.9 for
policies that are told nothing. That was a diagnostic. No vehicle is told the wind, so
the 68% those policies scored in wind is an upper limit and not a result.

This milestone asks whether the limit can be reached with something a vehicle has. The
wind is worked out from the policy's own observation and put where the true wind was.
Nothing is retrained. The ten policies are the same files, flown again.

The estimator is in `forest_flight/estimator.py`. The vehicle's velocity changes for
three reasons: gravity, its own thrust, and whatever else pushes on it. The first two
are known, so the third is what is left over. It reads the velocity, the tilt, the spin
rate and the last thrust command from the observation, models the motor lag, and
returns the leftover force in the vehicle's frame as a share of weight. It never reads
the three wind entries.

In this simulator the answer to "can the wind be worked out" is nearly yes by
construction: the wind is the only force that is not gravity, thrust or contact, and
the velocity is exact. So the first comparison is a check that the plumbing works, and
the questions with content are the other three. How much does an error in the velocity
hurt? Does a wrong motor model hurt? And what do these policies do when the wind input
is simply left blank?

## Design, fixed in advance

- No training. Thirty policies that already exist, each at the snapshot milestone 18
  chose for it from validation flights, read from `results/sense_wind` by the script:
  - told: the ten policies trained with the wind as an input, seeds 10000 to 10900.
  - ordinary: the twenty policies of the base group, seeds 7000 to 7900 and 8000 to
    8900.
  - history: the ten policies that see 160 ms of their own velocity, seeds 9000 to
    9900.
- Each told policy flies every forest five times, with its three wind inputs filled
  five ways:
  - truth: the true wind, as in milestone 18.
  - exact: the estimate, from the exact velocity. No smoothing.
  - noise 2: the estimate, from a velocity with an independent error of 0.02 m/s
    (standard deviation, each axis, every reading). Smoothed over 0.2 s.
  - noise 5: the same with an error of 0.05 m/s. Smoothed over 0.4 s.
  - blank: zero.
- The velocity error is added only to what the estimator reads. The policy's own
  velocity input stays exact in every case, so the comparison isolates the wind input.
- The estimator always assumes a motor lag of 70 ms and the true mass.
- The ordinary and history policies fly the same forests once each, as they did in
  milestone 18. They are the reference for what a usable policy scores today.
- Five conditions, 200 forests each, from seed 22,000,000, never used before. Density
  0.80 in calm air, with wind at 10% of weight, and with wind at 20%. Density 0.80
  with wind at 10% and motors at 110 ms, where the estimator's motor model is wrong.
  Density 0.15 with wind at 10%. 70 ms of motor lag unless stated.
- 400 cells, all reported. Run by `scripts/estimate_wind.py` on the Mac, about 40
  minutes.
- No policy is dropped. No rescue.

## Already known when this was written

- All results of milestones 3 to 18. On the milestone 18 forests, at density 0.80, the
  told group scored 70.0% in calm air, 68.3% at 10% wind and 61.5% at 20%. The base
  group scored 69.3%, 59.5% and 38.2%. The history group scored 76.1%, 68.5% and 46.4%.
- How good the estimate is, measured before the run on training forests (seeds from
  5000) with an ordinary policy flying. Mean distance from the true wind, as a share
  of weight: 0.001 with an exact velocity. With an error of 0.02 m/s and 0.2 s of
  smoothing: 0.012 in calm air, 0.029 at 10% wind, 0.053 at 20%. With an error of 0.05
  m/s and 0.4 s of smoothing: 0.015, 0.039 and 0.071. The two smoothing times were
  chosen from these numbers. A wrong motor lag (30, 110 or 130 ms true, 70 assumed)
  barely changed the error.
- No told policy has flown with anything but the true wind in its wind input. Nothing
  is known about how these policies react to a wrong or missing wind input.
- The script was run end to end on tiny throwaway policies of 16,000 steps, with three
  forests a cell. Those policies cannot fly and the files were deleted.
- The estimator has four tests: it matches the applied wind, reads none in calm air,
  gives the same errors for the same seed, and its frame rotation is a rotation.
- The two sizes of velocity error are numbers I chose. They are not measurements of
  any vehicle's velocity estimate.

## Predictions

E1. The estimate from an exact velocity matches the true wind: within 2 points at
density 0.80 with wind at 10%, and within 2 points with wind at 20%. Mean of the
differences over the ten policies, same forests. High confidence. A failure here means
a fault in the estimator or the script, and it will be found before anything else is
read.

E2. With the wind input blank, the told policies lose at least 15 points at 20% wind
against themselves told the truth. They were trained to rely on it.

E3. With the wind input blank, they are no more than 5 points above the ordinary
policies at 20% wind. That is, the gain of milestone 18 comes from the input and not
from the training run being different. Moderate confidence. They could also fall below
the ordinary policies, because a zero input in a strong wind is a lie they were never
trained on. That would not break this prediction.

E4. With a velocity error of 0.02 m/s, the estimate is no more than 3 points below the
true wind at 10% wind and no more than 5 below at 20%.

E5. With a velocity error of 0.05 m/s, the estimate still puts the told policies at
least 10 points above the ordinary policies at 20% wind.

E6. With a velocity error of 0.05 m/s, the estimate costs no more than 4 points in calm
air, against the same policies told the truth, which in calm air is zero. Low
confidence. This is the case I am least sure of: the policy has only ever seen a clean
wind input, and here it gets a small one that wanders.

E7. With motors at 110 ms and 70 ms assumed, the exact-velocity estimate is within 3
points of the true wind.

E8. Replication on new forests: told the true wind, these policies beat the ordinary
policies by at least 15 points at 20% wind, and lose no more than 5 points to a 10%
wind.

## How the result will be read

Each reading is written on the quantity it is about. Three rules written in advance in
earlier milestones turned out to measure something else.

- "The wind input can be worked out from what the policy already senses" is supported
  if E1 holds. This is a statement about this simulator with an exact velocity.
- "The estimate is still worth having with a velocity error of 0.05 m/s" is supported
  only if, at 20% wind, the noisy estimate keeps the told policies at least 10 points
  above what the same policies score with the input blank, and E6 holds. It is scored
  on success, same policies, same forests. It is not scored on the cost of wind, which
  can shrink because calm air got worse.
- "The estimator recipe replaces the velocity history as the best usable recipe" is
  supported only if, with a velocity error of 0.02 m/s, the told policies are at least
  as good as the history policies at 10% wind and no more than 3 points below them in
  calm air. I expect this to fail in calm air: in milestone 18 the told group was 6
  points below the history group there. If it fails that way, the next step is the
  one already on the roadmap, a policy trained with both the velocity history and the
  wind input, flown with the estimate.
- If E1 fails, nothing else is read until the fault is found.
- If E2 fails, the told policies do not rely on the wind input as much as milestone 18
  suggested, and the gain there needs another explanation.
- If E4 or E5 fails, the estimate is too fragile to use as it is. The next step is
  then a policy trained on the estimate, noise included, in place of the truth.
- A score with the true wind is still never a result about a vehicle. A score with the
  estimate is a result about this simulator's wind, with the limits below.

## Known limits, stated in advance

- The simulated wind is one horizontal force, and the simulator has no air drag. So
  everything that is not gravity or thrust is the wind, and the estimator recovers it
  almost exactly. In real air the same leftover would also hold drag, ground effect,
  prop wash off the trunks and every error in the thrust model. This run cannot say
  how well the estimate would work there.
- The estimator knows the mass exactly and the thrust curve exactly. Only the motor
  lag is tested wrong.
- The velocity error is independent from one reading to the next. For an estimator
  that takes differences this is the worst case: an error of the same size that
  drifts slowly would do far less harm. A real velocity estimate has both kinds, and
  its own lag, which is not modelled.
- A real vehicle has an accelerometer, which measures thrust plus outside forces
  directly. That is the more natural route and it is not tested. This estimator
  differences velocity because velocity is what the policy's observation holds.
- The policy's own velocity input stays exact. A noisy velocity would also hurt the
  flying itself, and that is not measured here.
- The policies were trained on the true wind, never on an estimate.
- Ten told policies. Wind strengths chosen by hand, not calibrated. The range sensor
  is still a fan of 21 forward beams, and the simulated vehicle has more thrust to
  spare than figures reported for the real one.
