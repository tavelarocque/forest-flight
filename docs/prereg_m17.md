# M17 pre-registration: the same recipe, trained twice as long

Written 2026-11-26, before any of the ten training runs below existed. Nothing below is
edited after results exist. Results and any deviations go in a separate file. This file
and the script are committed to git before the run.

## The question

Milestone 16 trained the policy with wind and with a wide range of motor lag. Its main
prediction failed. A wind of 10% of the vehicle's weight still cost the best group 11
points in dense forest, and wind training won back less than the half I had set as the
bar.

A check made afterwards offered one explanation. The wind-trained runs learned more
slowly than runs trained in still air, and at the last snapshot they were still
improving. If that is the whole story, the shortfall is training time and more of it
closes the gap. The other explanation is the one I gave before milestone 16: a policy
with no memory cannot tell a steady push from its own momentum, so there is a limit to
how well it can fly in a wind it cannot estimate, however long it trains.

This milestone separates the two by changing one thing. The best recipe of milestone
16 is trained, unchanged, for twice as long.

## Design, fixed in advance

- Ten new runs, seeds 8000 to 8900, of 5.2 million steps with twenty snapshots, one
  every 260,000 steps. The training settings are those of the wind+wide group of
  milestone 16, read from that script: blocked beams, the last eight commands shown to
  the policy, wind drawn between 0 and 15% of weight, motor lag drawn between 30 and
  130 ms.
- The learning rate is constant and a snapshot is only a saved copy, so the first ten
  snapshots of each run are exactly what a 2.6 million step run with that seed would
  have saved. Each run is therefore compared with itself. "Half budget" is the snapshot
  the staged rule keeps from the first ten. "Full budget" is the snapshot it keeps from
  all twenty. Differences are taken run by run, and their standard error is over the
  ten differences.
- The full-budget choice can fall in the first ten snapshots. That is part of what
  twice the training would ship, so it counts. The last snapshots at each budget, the
  tenth and the twentieth, are reported beside the chosen ones.
- The ten wind+wide runs of milestone 16 (seeds 7000 to 7900) fly the new forests too.
  They are used only to check that the new runs at half budget behave like the old
  ones.
- Validation forests from seed 17,000,000 and test forests from 18,000,000. Both are
  new. The nine conditions are those of milestone 16: validation at density 0.50 with
  wind at 10% (200 forests) and with the left and the right five beams blocked in that
  wind (50 forests each); test, 200 forests each, at density 0.80 with wind at 10%,
  density 0.80 in calm air, density 0.15 with wind at 10%, density 0.80 with wind at
  20%, the left five beams blocked with wind at 10%, and density 0.80 in calm air with
  110 ms of lag. Every flight has 70 ms of motor lag unless stated.
- 2,700 cells, all reported. Run by `scripts/long_training.py` on the Mac.
- No run is dropped. No rescue.

## Already known when this was written

- All results of milestones 3 to 16. In particular, for the wind+wide group at 2.6
  million steps on other forests: 62.9% at density 0.80 with wind at 10%, 73.8% in calm
  air, 38.8% with wind at 20%, 66.5% at 110 ms, 98.4% in the training range with wind.
- Found after milestone 16 and exploratory: that group's mean success over all ten runs
  at the last three snapshots was 52, 57 and 59% in wind and 60, 67 and 70% in calm air.
  The curves were rising and slowing.
- From earlier milestones: in the ideal simulator at density 0.80, the milestone 13
  runs scored about 82% at their tenth snapshot (2.6 million steps) and about 88% with
  a snapshot chosen from all 5.2 million, on different forests.
- The wind strengths are sizes I chose and are not calibrated to any measurement.
- The script was run end to end on tiny throwaway runs of 32,000 steps. Those policies
  cannot fly and the files were deleted.
- Nothing about any policy trained on this recipe past 2.6 million steps.

## Predictions

T1. Twice the training adds at least 4 points at density 0.80 with wind at 10%: the
full-budget choice minus the half-budget choice, mean over the ten runs.

T2. It adds at least 4 points at density 0.80 in calm air, measured the same way.

T3. At full budget, wind at 10% still costs at least 8 points at density 0.80: the
chosen snapshot in calm air minus the same snapshot in wind. I expect both scores to
rise together and the gap between them to stay. This is the prediction the milestone
turns on, and I hold it with moderate confidence only.

T4. Nothing is lost where the policy was already good. At full budget it keeps at least
97% in the training range with wind at 10%, and the chosen snapshot copes with the left
sensor blocked in wind (90% or more of test flights) in at least 9 of 10 runs.

T5. At full budget the policy loses no more than 10 points at 110 ms of lag, against
its own score at 70 ms in calm air.

T6. Twice the training adds at least 3 points with wind at 20%. This is the least
certain. That curve was flattening.

T7. At half budget the new runs match the milestone 16 runs: their chosen snapshots at
density 0.80 with wind at 10% differ by no more than 8 points, on the same forests.

T8. At full budget, choosing the snapshot beats keeping the last one by at least 3
points at density 0.80 with wind at 10%.

## How the result will be read

- "The shortfall in wind was unfinished training" is supported only if T1 holds and
  wind costs no more than 5 points at full budget. That would mean T3 failed.
- If T3 holds, the shortfall is not mainly training time, whatever T1 shows. The next
  step is then to let the policy sense a steady push, with a short history of its own
  velocity.
- A cost of wind between 5 and 8 points settles neither. It will be reported as
  unresolved.
- If T7 fails, the new runs are not comparable with milestone 16 and levels from the
  two must not be mixed. The comparison inside the new runs still stands.
- If T1 and T2 both fail, 2.6 million steps was enough and the earlier budget stands.

## Known limits, stated in advance

- The half-budget and full-budget choices come from the same runs and overlap. This
  measures what more training would ship. It is not two independent groups.
- The wind is a horizontal force with slowly changing gusts, with strengths that are
  not calibrated to anything.
- The simulated vehicle has a thrust-to-weight ratio of 2.27, and figures reported for
  the real vehicle are lower.
- The range sensor is still a fan of 21 forward beams, which the real vehicle does not
  carry. Nothing here is a claim about a real Crazyflie.
- Ten runs. One budget beyond the old one. If the curves are still rising at 5.2
  million steps, this does not say where they stop.
