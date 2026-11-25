# M7 pre-registration: run-time assurance

Written 2026-11-23, before any ensemble was flown on any forest and before any arm was
flown on the forests used here. Nothing below is edited after results exist. Results and
any deviations go in a separate file.

## The question

Milestone 5 showed that ten policies from one recipe are interchangeable inside the
training conditions and spread by up to 51 points outside them, and that at the highest
density no forest defeated all ten. A system that depends on one training run is taking
a lottery ticket. Can the lottery be removed at run time, with no retraining?

Two ideas were considered. One was rejected before this file was written, and that is
recorded here because it is a result.

## Already known when this was written

- The milestone 5 census results, on forest seeds 1,000,000 to 1,000,199.
- A brake monitor was built and tuned on training forests (seeds 0 to 99, policies 0, 1
  and 2, 100 forests per cell). It watches the range beams and the vehicle's velocity,
  takes control when the vehicle could no longer stop before an obstacle on its path,
  brakes to a near stop with the classical controller, and hands control back. Six
  settings were tried. All six lowered success:

  | Corridor (m) | Margin (m) | Success at density 0.15 | Success at density 0.50 |
  |---|---|---|---|
  | no monitor | | 100.0% | 91.3% |
  | 0.15 | 0.10 | 97.3% | 75.3% |
  | 0.15 | 0.30 | 98.3% | 85.0% |
  | 0.25 | 0.10 | 96.0% | 65.7% |
  | 0.25 | 0.30 | 98.0% | 78.0% |
  | 0.10 | 0.00 | 98.0% | 85.7% |
  | 0.10 | 0.10 | 97.7% | 83.3% |

  In one cell examined closely (policy 0, density 0.50, corridor 0.15, margin 0.30) the
  monitor rescued 4 flights that would have failed and broke 18 that would have
  succeeded, 14 of them by crashing during or after the braking manoeuvre. The policy's
  skill is threading gaps at speed, and the monitor interrupts exactly that.

  The acceptance rule was: carry the monitor forward only if some setting costs at most 1
  point at density 0.15. None did. The monitor is rejected and is not flown on the
  held-out forests. It has not been tested there, so its failure is established on
  training forests with three policies only.
- Nothing about ensembles. No ensemble has been flown anywhere.

## Design, fixed in advance

- Forests: seeds 2,000,000 to 2,000,199. Never used for training, tuning, or any earlier
  milestone. 200 per cell, the same forests for every arm.
- The ten census policies, frozen, loaded through the C++ inference code.
- Arms: each of the ten policies alone, an ensemble that averages the ten actions
  ("mean"), and an ensemble that flies the action of the member closest to all the others
  ("medoid"). The same six conditions as the census. 72 cells, all reported.
- The ten single-policy arms are flown again on these forests so that every comparison
  is on shared forests.
- No rescue. Nothing is changed and rerun inside this milestone.

## Hypotheses and predictions

E1. An ensemble is at least as good as a typical member in dense forest. Prediction: at
densities 0.50 and 0.80 the mean ensemble scores at or above the median single policy.
Point prediction at 0.80: 78%.

E2. An ensemble is not better than the best member. Prediction: at 0.80 the mean ensemble
scores at least 3 points below the best single policy.

E3. Ensembling costs nothing inside the range. Prediction: at 0.15 and 0.30 the mean
ensemble is within 1.5 points of the median single policy.

E4. Sensor faults. Prediction: with the left half of the fan dead, the mean ensemble
beats the median single policy by at least 5 points. With the centre beams dead it is
within 5 points of the median, because no member can see ahead.

E5. Mean against medoid. Prediction: within 5 points of each other in every condition.
This is exploratory. Averaging can steer between two members' choices and into the tree
they were both avoiding, and the medoid cannot, so a difference would be informative.

E6. Disagreement between members is a warning signal. Prediction: the spread of the
members' actions, averaged over a flight, rises with density (0.15 below 0.30 below 0.50
below 0.80) and is higher under each fault than at clean 0.15. At density 0.80, flights
that fail have higher disagreement than flights that succeed, with an AUC of at least
0.60.

## Known limits, stated in advance

- The ten members come from one recipe and one machine. An ensemble of them can only
  average over what that recipe varies.
- Ten times the inference cost. That is affordable here (about 16 microseconds per
  member on a laptop) and unmeasured on a small processor.
- The ensemble's members are the same ten policies it is compared against, so "beats the
  median member" is partly built in. The informative comparisons are against the best
  member and across conditions.
- A warning signal that predicts failure is not a mitigation. Nothing here acts on it.
