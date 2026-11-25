# M9 pre-registration: two changes to training

Written 2026-11-23, before any policy named here was trained and before any forest with
a seed from 5,000,000 up was generated. Nothing below is edited after results exist.
Results and any deviations go in a separate file.

## The question

One recipe produces policies that differ widely outside the training conditions.
Run-time fixes did not remove that (milestone 7). Selection helped only for the one
condition it tested, and the selected policy was the worst of ten with a dead centre
sensor (milestone 8). What is left is to change the training itself.

Two changes are tested, each on its own so that an effect can be attributed.

- Arm F, train on the failures. Does showing the policy sensor faults during training
  buy fault tolerance, does that tolerance extend to faults it was not shown, and what
  does it cost in dense forest?
- Arm L, train for longer. Is the dense-forest lottery a symptom of stopping training
  too early?

## What this milestone deliberately leaves out

The plan agreed before this file was to add motor lag and realistic sensor range and
rate in the same retrain. That is not done here. Changing the vehicle and the sensor
changes the task, so every earlier number would stop being comparable, and three
changes made at once cannot be told apart afterwards. Simulator realism is its own
milestone.

## Already known when this was written

- All results of milestones 3 to 8.
- The two new test faults were tried once, on 60 training forests (seeds 0 to 59) at
  density 0.15 with census policies 0, 1 and 2, to check that they were neither trivial
  nor impossible. Centre beams frozen after one second: 80.0%, 75.0% and 90.0%, with the
  classical pilot at 88.3%. Left five beams blocked: 0.0%, 91.7% and 100.0%, with the
  classical pilot at 0.0%. The blocked fault splits policies into ones that cope and
  ones that fly out of the area. Its settings were not adjusted after this look.
- Across the twenty baseline policies on earlier forests: mean 71% with a spread
  (standard deviation) of 13 points at density 0.80, 88% with the left half dead, 82%
  with the centre beams dead.
- Nothing about any policy trained with faults, and nothing about any policy trained
  past 2.6 million steps.

## Design, fixed in advance

Arm F. Ten new policies, seeds 20 to 29, the unchanged recipe with one difference: on
half of the training flights, 2 to 10 of the 21 forward beams are dead for the whole
flight. Half of those faults are one contiguous block at a random position and half are
scattered beams. A dead beam reads "nothing there", as in every earlier milestone.
Compared with the twenty baseline policies: census seeds 0 to 9 and selection seeds 10
to 19.

Arm L. The ten selection policies, seeds 10 to 19, are trained on from their saved
state for another 2.6 million steps, saved, and trained on for 2.6 million more. That
gives each policy at one, two and three times the original training. Nothing else
changes. The continuation uses new forests, not a replay of the ones already seen.

Evaluation. Forest seeds 5,000,000 to 5,000,199, never used before, the same forests for
every pilot. Eight conditions:

1. density 0.15, inside the training range
2. density 0.30
3. density 0.50
4. density 0.80
5. left half of the fan dead, density 0.15 (inside the arm F training family)
6. centre five beams dead, density 0.15 (inside the arm F training family)
7. centre five beams frozen: they work for one second, then repeat their last reading
   for the rest of the flight. A different kind of fault on beams the policy was trained
   to lose.
8. left five beams blocked: they read 0.2 m throughout, a close obstacle that is not
   there. Unlike anything in training.

Fifty policies and the classical pilot: 408 cells, all reported. No policy is dropped. A
run whose last training log line shows success under 80% is reported as a failed run and
stays in every table. No rescue.

## How the bars are written

Milestone 8 failed on a bar set in absolute points from an earlier batch. Every bar
below is written relative to the baseline measured in this same run, on these same
forests.

- "Shortfall" under a fault is the baseline's mean at clean density 0.15 minus its mean
  under that fault.
- "Spread" is the standard deviation across the policies in a group.
- The standard error of a difference between two group means is computed from the two
  spreads and group sizes.

## Predictions for arm F

F1. Trained faults are fixed. Under the left-half fault and under the centre fault, the
fault-trained mean recovers at least half of the baseline's shortfall. Point
predictions: 96% and 95%.

F2. Reliably. Under each of those two faults the worst of the ten fault-trained
policies scores above the median of the twenty baseline policies.

F3. No cost in range. At density 0.15 the fault-trained mean is within 1.5 points of
the baseline mean.

F4. A cost in dense forest. At density 0.80 the fault-trained mean is below the
baseline mean by more than one standard error. If the difference is within one standard
error either way, the result is recorded as not resolved. This follows up the
milestone 8 lead that dense-forest skill and fault tolerance pull against each other.
It is the least certain prediction, and with spreads of about 13 points this comparison
can only resolve a difference of roughly 5 points or more. Point prediction: 66%
against a baseline near 71%.

F5. Tolerance carries to a related fault. With the centre beams frozen, the
fault-trained mean recovers at least a third of the baseline's shortfall.

F6. Tolerance does not carry to an unrelated fault. With the left beams blocked, the
fault-trained mean is not above the baseline mean by more than one standard error.

F7. The dense-forest lottery survives fault training. The spread of the ten
fault-trained policies at density 0.80 is at least half the baseline's.

## Predictions for arm L

L1. More training does not close the spread. At density 0.80 the spread of the ten
policies at three times the training is at least 0.6 of their spread at the original
length. Point prediction: 0.9.

L2. The mean barely moves. At density 0.80 the mean of the ten changes by less than
half of the original spread.

L3. Single policies drift. At least 3 of the 10 policies change by more than 10 points
at density 0.80 between the original length and three times. If this holds, where a
policy lands outside the training range depends on when training was stopped, as well
as on the seed.

L4. The ranking partly survives. The rank correlation between a policy's score at
density 0.80 at the original length and at three times is at least +0.40.

L5. Nothing changes in range. Every one of the thirty snapshots scores at least 97% at
density 0.15.

Decision for arm L: under-training explains the lottery at this scale only if the
spread at three times is at most half the original spread and the mean rises by at
least half the original spread. The prediction is that it does not.

## Known limits, stated in advance

- Ten policies per arm. A spread measured on ten policies is itself uncertain by
  roughly a factor of two either way, so only a large change in spread can be seen.
- Three times a short training run is still short. Published flight policies train for
  far longer. Arm L can say that tripling does not help. It cannot say that no amount
  would.
- Training on from a saved policy is close to, and not identical with, one
  uninterrupted run.
- The two trained-fault test conditions are possible draws from the training family, so
  F1 and F2 test whether training on a fault fixes that fault. F5 and F6 are the tests
  of whether the tolerance generalises.
- The arm F policies see clean sensors on half as many flights as the baseline. A cost
  in dense forest could come from that and not from the faults as such.
- One fault rate (half of flights) and one family. Nothing is said about others.
