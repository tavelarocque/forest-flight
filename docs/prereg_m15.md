# M15 pre-registration: training with motor lag

Written 2026-11-26, before any of the twenty training runs below existed. Nothing
below is edited after results exist. Results and any deviations go in a separate file.
This file and the script are committed to git before the run.

## The question

Milestone 14 flew the finished policies in a harsher simulator and found that motor
lag was one of the two effects that broke them. The strengths used there were guesses.
One of them no longer has to be. Published system identification of the Crazyflie puts
the motor time constant at 0.072 s from flight data and about 0.073 s from the
manufacturer's step response, with an earlier estimate of 0.065 s (Eschmann, Albani
and Loianno, "Data-Driven System Identification of Quadrotors Subject to Motor
Delays"). I read those figures from the paper itself.

So the real vehicle sits near what milestone 14 called the high strength, 80 ms, where
the shipped policy completed 55% of flights in sparse forest and 17% in dense forest.
The honest reading of milestone 14 is that the policy as trained would not fly on the
hardware it is modelled on.

The same line of work reports what fixes this on the real vehicle: put the motor lag
in the simulator during training, and show the policy its own recent commands, since
with lag the thrust the rotors are giving depends on what was asked for over the last
few tenths of a second and not on the last command alone. This milestone tests both,
one at a time.

## Design, fixed in advance

- Three arms at the same training budget of 2.6 million steps, ten snapshots each.
  - before: the first ten snapshots of the ten blocked-trained runs of milestone 13,
    seeds 3000 to 3900. No motor lag in training. Those runs used a constant learning
    rate, so their state at 2.6 million steps is what a run of that length gives.
  - lag: ten new runs, seeds 4000 to 4900. The same recipe, and every training flight
    has a motor time constant drawn between 30 and 90 ms.
  - lag+history: ten new runs, seeds 5000 to 5900. The same as "lag", and the policy
    is shown its last eight commands (160 ms) instead of its last one.
- The training budget is half of milestone 13's so that both new arms train in a
  morning. Milestone 12 found dense-forest skill no better in the second half of
  training than in the first.
- Blocked-beam training stays on in every arm.
- Validation forests from seed 13,000,000 and test forests from 14,000,000. Both are
  new. Every snapshot of every arm flies:
  - validation at density 0.50 with 70 ms of lag (200 forests), and with the left and
    the right five beams blocked at 70 ms (50 forests each);
  - test, 200 forests each: density 0.80 with 70 ms, density 0.15 with 70 ms, density
    0.80 with no lag, density 0.80 with 110 ms, and the left five beams blocked with
    70 ms.
- 2,400 cells, all reported. Run by `scripts/lag_training.py` on the Mac.
- The snapshot kept from each run is chosen by the staged rule of milestone 13 on the
  validation flights above: among the snapshots passing both blocked-sensor checks,
  the best at density 0.50, falling back on the best at density 0.50 if none pass.
  The same rule is applied to all three arms, so the before arm is also chosen with
  lag in its validation set.
- Comparisons between arms are between separate groups of ten runs.
- "Mature" snapshots are numbers 4 to 10.
- No run is dropped. No rescue.

## Already known when this was written

- All results of milestones 3 to 14. In particular, for the snapshots milestone 13
  chose: 88.2% at density 0.80 with no lag, 75.7% at 40 ms and 16.6% at 80 ms, and
  54.9% in the training range at 80 ms. Tolerance of 80 ms varied between policies
  from 8% to 97%, and the last snapshots of the same runs were more tolerant than the
  chosen ones.
- A research report read today, which summarised the published work. Its figure for
  the motor time constant was checked against the paper. Its account of the fix
  (lag in training plus a command history) comes from Eschmann et al., "Learning to
  Fly in Seconds", which I have not read in full.
- With the new options at their defaults, flights were checked to be bit for bit what
  they were.
- The script was run end to end on tiny throwaway runs of 16,000 steps. Those
  policies cannot fly and the files were deleted.
- Nothing about any policy trained with motor lag or shown more than one past command.

## Predictions

L1. Trained without lag, the policy does not hold at the measured lag. The before
arm's chosen snapshot scores under 50% at density 0.80 with 70 ms. Choosing with lag
in the validation set may help it, which is why this is not certain.

L2. Training with lag and a command history recovers at least half of what the lag
costs. The cost is the before arm's chosen snapshot at density 0.80 with no lag minus
the same with 70 ms. The lag+history arm's chosen snapshot with 70 ms closes at least
half of that. If the cost is under 5 points, L2 is not scored.

L3. The command history adds at least 5 points to lag training alone, at density 0.80
with 70 ms. This is the least certain prediction. The published evidence is from real
flights, where the history mattered a great deal. In this simulator the policy can
already see its spin rate and velocity, which may be enough.

L4. In the training range with 70 ms of lag, both new arms keep at least 95%.

L5. The cost in the ideal simulator is small. At density 0.80 with no lag, the
lag+history arm's chosen snapshot is no more than 8 points below the before arm's.

L6. Blocked-sensor tolerance survives. The lag+history arm's chosen snapshot copes
with the left sensor blocked at 70 ms (90% or more of test flights) in at least 9 of
10 runs.

L7. Beyond the trained range, at 110 ms, the lag+history arm's chosen snapshot loses
no more than 15 points against 70 ms at density 0.80.

L8. Choosing the snapshot still pays. In the lag+history arm, chosen beats last at
density 0.80 with 70 ms by more than twice its standard error. With ten snapshots
instead of twenty there is less to choose from, so this is uncertain.

## How the result will be read

- "A policy can be trained to fly at the measured motor lag" is supported only if L2
  and L4 both hold.
- If L2 holds and L3 fails, lag in training is enough in this simulator and the
  command history is not shown to matter here. That would not contradict the
  published result, which is about real hardware.
- If L1 fails because the before arm holds up once it is chosen with lag in its
  validation set, the reading is that selection alone handled it, and that is
  reported as the finding.
- If L2 fails, the next step is a longer history or a policy with memory.

## Known limits, stated in advance

- A first-order lag with one time constant for all four rotors. Real rotors spin up
  and down at different rates and the lag changes with battery voltage.
- 70 ms is a published figure for one vehicle type. It was not measured here.
- The simulated vehicle has a thrust-to-weight ratio of 2.27. Figures reported for the
  real vehicle are lower. That is not changed in this milestone and makes the
  simulated vehicle more agile than the real one.
- The range sensor is still a fan of 21 forward beams. The real vehicle's range deck
  measures in five directions with one wide cone each. That is the next milestone,
  and until then nothing here is a claim about a real Crazyflie.
- No wind. Milestone 14 found wind cost more than lag in dense forest.
- Half the training budget of milestone 13.
- Ten runs per arm, and the arms are different seeds.
- The lag+history policies take a larger input, so the C++ port does not run them
  without changes.
