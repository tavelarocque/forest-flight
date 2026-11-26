# M16 pre-registration: training with wind, and a wider range of motor lag

Written 2026-11-26, before any of the twenty training runs below existed. Nothing
below is edited after results exist. Results and any deviations go in a separate file.
This file and the script are committed to git before the run.

## The question

Two things were left open on the vehicle as it is simulated now, with its fan of 21
forward beams.

Milestone 14 found that wind was the effect that cost the finished policies most in
dense forest: a steady push of 10% of the vehicle's weight took 20 points, more than
motor lag did. Nothing has been trained against wind.

Milestone 15 trained against motor lag and it worked at the measured value, but the
policy fell from 76% to 51% at 110 ms, just past the 30 to 90 ms it had trained on. I
predicted a smaller fall and was wrong.

This milestone takes both up, one change at a time. A model of the range deck the real
vehicle carries is deliberately left for later. There is no hardware to fly for now,
and none of this work is lost when that model is added.

## Design, fixed in advance

- Three arms at the same training budget of 2.6 million steps, ten snapshots each.
  All train with blocked beams, with motor lag, and with the policy shown its last
  eight commands.
  - base: the ten lag+history runs of milestone 15, seeds 5000 to 5900. No wind in
    training. Motor lag drawn between 30 and 90 ms.
  - wind: ten new runs, seeds 6000 to 6900. The same, and every training flight has a
    wind drawn between 0 and 15% of the vehicle's weight, in a direction drawn per
    flight, with gusts half the size of the steady part.
  - wind+wide: ten new runs, seeds 7000 to 7900. The same as "wind", with the motor
    lag drawn between 30 and 130 ms.
- Every flight in every cell has 70 ms of motor lag unless stated.
- Validation forests from seed 15,000,000 and test forests from 16,000,000. Both are
  new. Every snapshot of every arm flies:
  - validation at density 0.50 with wind at 10% (200 forests), and with the left and
    the right five beams blocked with wind at 10% (50 forests each);
  - test, 200 forests each: density 0.80 with wind at 10%, density 0.80 in calm air,
    density 0.15 with wind at 10%, density 0.80 with wind at 20%, the left five beams
    blocked with wind at 10%, and density 0.80 in calm air with 110 ms of lag.
- 2,700 cells, all reported. Run by `scripts/wind_training.py` on the Mac.
- The snapshot kept from each run is chosen by the staged rule on those validation
  flights, the same for all three arms. So the base arm is also chosen with wind in
  its validation set, which milestone 15 showed can do a good part of the work.
- Comparisons between arms are between separate groups of ten runs.
- No run is dropped. No rescue.

## Already known when this was written

- All results of milestones 3 to 15. In particular: the milestone 13 policies lost
  4.8, 20.4 and 55.8 points at density 0.80 to wind at 5, 10 and 20% of weight, with
  no lag, and 1.2 and 11.2 points in the training range at 10 and 20%. The base arm
  here scored 76.3% at density 0.80 with 70 ms of lag in calm air on other forests,
  and 51.2% at 110 ms.
- From milestone 15: choosing with the test condition in the validation set did about
  half the work before any retraining, and a pass mark written as a share of a cost
  can be inflated by a weak comparison. The share in W2 is measured on the base arm's
  own chosen snapshots, calm against windy, and the plain figures are reported beside
  it.
- The wind strengths are sizes I chose. No measurement of wind on a vehicle this size
  was found. They are the same sizes as in milestone 14.
- With fixed settings, flights were checked to be bit for bit what they were before
  the wind range was added.
- The script was run end to end on tiny throwaway runs of 16,000 steps. Those
  policies cannot fly and the files were deleted.
- Nothing about any policy trained with wind, or with motor lag past 90 ms.

## Predictions

W1. Wind at 10% of weight costs the base arm at least 10 points at density 0.80. The
cost is its chosen snapshot in calm air minus the same snapshot in wind.

W2. Wind training wins back at least half of that. The wind arm's chosen snapshot at
density 0.80 in wind, minus the base arm's, is at least half of the cost in W1. If
that cost is under 5 points, W2 is not scored. A policy with no memory can see its
own velocity, so it can learn to lean into a push, but it cannot tell a steady wind
from its own momentum in a single reading. I expect a real gain and not a full one.

W3. In the training range with wind at 10%, the wind arm keeps at least 95%.

W4. Wind training costs no more than 5 points in calm air at density 0.80.

W5. Blocked-sensor tolerance survives wind. The wind arm's chosen snapshot copes with
the left sensor blocked in wind (90% or more of test flights) in at least 9 of 10
runs.

W6. Past the trained range, with wind at 20%, the wind arm beats the base arm by at
least 10 points at density 0.80. Both will be poor there.

W7. Trained on lag up to 130 ms, the wind+wide arm loses no more than 15 points at
110 ms against its own score at 70 ms in calm air, and beats the wind arm at 110 ms
by at least 10 points. This is the prediction that failed in milestone 15, asked
again with 110 ms inside the trained range.

W8. The wider lag range costs no more than 5 points at density 0.80 with wind at 10%,
against the wind arm. This is the least certain: asking one small network to cover
more may cost it something everywhere.

## How the result will be read

- "The policy can be trained to hold its dense-forest result in wind" is supported
  only if W2 and W3 both hold.
- If W1 fails because the base arm, chosen with wind in validation, already copes,
  the reading is that selection and lag training were enough, and W2 is not scored.
- If W2 fails, the likely next step is to give the policy a short history of its own
  velocity so that it can sense a steady push.
- If W7 holds and W8 holds, the wider lag range becomes the default recipe.

## Known limits, stated in advance

- The wind is a horizontal force with slowly changing gusts. Real air near trees is
  turbulent and sheltered in ways this does not model.
- The wind strengths are not calibrated to anything.
- The simulated vehicle has a thrust-to-weight ratio of 2.27, and figures reported
  for the real vehicle are lower. A vehicle with less thrust to spare has less with
  which to fight wind, so these results flatter the real one.
- The range sensor is still a fan of 21 forward beams, which the real vehicle does
  not carry. Nothing here is a claim about a real Crazyflie.
- Half the training budget of milestone 13.
- Ten runs per arm, and the arms are different seeds. Milestone 15 showed that single
  steps of 7 to 14 points can sit within chance at this size.
