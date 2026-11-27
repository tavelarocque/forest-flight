# M18 pre-registration: can the policy sense the wind, and would it help if it could?

Written 2026-11-27, before any of the twenty training runs below existed. Nothing below
is edited after results exist. Results and any deviations go in a separate file. This
file and the script are committed to git before the run.

## The question

A wind of 10% of the vehicle's weight costs the best policy so far about 9 to 13 points
in dense forest. Milestone 16 showed that training in wind does not remove that cost.
Milestone 17 showed that training for longer does not either.

One explanation is left standing from before milestone 16. The policy has no memory. It
sees its velocity now and its last eight commands, and nothing that tells it the air is
moving. A steady push and its own momentum look alike in a single reading, so it can
only react to the drift the wind has already caused. In dense forest a little drift is
a crash.

That explanation has never been tested. It makes two separate claims, and this
milestone tests them separately.

1. Knowing the wind would help. Tested with a policy that is simply told the wind force
   on it, exactly. No real vehicle has this. It is a diagnostic that gives the upper
   limit: no way of sensing the wind can do better than being told it.
2. The policy can work the wind out from what a vehicle does have. Tested with a short
   history of its own velocity, the step named in advance in the milestone 17
   pre-registration.

If being told the wind does not help, the explanation is wrong and the cost of wind
lies somewhere else, most likely in the thin margins between trunks. If being told
helps and the history does not, sensing is the limit and a short history is not enough
to do it.

## Design, fixed in advance

- Three groups at the same training budget of 2.6 million steps and ten snapshots, all
  on the wind and wide-lag recipe of milestone 16, read from that script: blocked
  beams, the last eight commands shown, wind drawn between 0 and 15% of weight, motor
  lag drawn between 30 and 130 ms.
  - base: twenty runs that already exist. The ten wind+wide runs of milestone 16 (seeds
    7000 to 7900) and the first ten snapshots of the ten milestone 17 runs (seeds 8000
    to 8900), which are exactly what 2.6 million step runs with those seeds would have
    saved. Nothing is added to what the policy sees.
  - history: ten new runs, seeds 9000 to 9900. The policy also sees its own velocity at
    the seven control steps before the current one, 160 ms in all, each in the frame
    the vehicle had at that step. This matches the length of the command history.
  - shown: ten new runs, seeds 10000 to 10900. The policy also sees the wind force on
    it, steady part and gust, in its own frame, as a fraction of weight.
- The base group is twenty runs and the others ten. The standard error for a
  difference between two groups allows for the different sizes.
- Validation forests from seed 19,000,000 and test forests from 20,000,000. Both are
  new. The nine conditions are those of milestones 16 and 17. Every flight has 70 ms
  of motor lag unless stated.
- The snapshot kept from each run is chosen by the staged rule on validation flights
  with wind at 10%, the same for all three groups.
- 3,600 cells, all reported. Run by `scripts/sense_wind.py` on the Mac.
- No run is dropped. No rescue.

## Already known when this was written

- All results of milestones 3 to 17. In particular, on the milestone 17 forests the two
  halves of the base group scored 60.6% and 59.0% at density 0.80 with wind at 10%,
  72.8% and 72.2% in calm air, and 38.0% and 38.5% with wind at 20%. Wind cost them 12.2
  and 13.2 points.
- From milestone 17, found afterwards: on this recipe the average snapshot stops
  improving at about 2.1 million steps, and a run's success in wind moves by about 8
  points from one snapshot to the next. So 2.6 million steps is enough for this recipe,
  and differences between groups of ten are noisy.
- Not known: whether runs with more inputs learn at the same speed. If they are slower,
  the fixed budget counts against them.
- With the earlier settings, flights were checked to give the same observations and
  rewards as before the two new inputs were added. The new inputs were checked against
  the simulator: the history holds the previous velocities, and the shown wind equals
  the force applied.
- The script was run end to end on tiny throwaway runs of 16,000 steps. Those policies
  cannot fly and the files were deleted.
- The wind strengths are sizes I chose and are not calibrated to any measurement.
- Nothing about any policy trained with either new input.

## Predictions

V1. Told the wind, the policy gains at least 5 points at density 0.80 with wind at 10%,
against the base group.

V2. Told the wind, the wind costs it no more than half what it costs the base group.
The cost is the chosen snapshot in calm air minus the same snapshot in wind. My
reasoning: a policy that only reacts to drift must be drifting before it corrects, and
one that knows the force can lean into it first. I hold this with moderate confidence.
The case against is that the gusts change and the margins are thin whatever the policy
knows.

V3. A velocity history gains at least 3 points at density 0.80 with wind at 10%,
against the base group. I hold this with low confidence. 160 ms is short, and the
policy must learn to compare what it asked for with what happened.

V4. Being told the wind is at least as good as the velocity history at density 0.80
with wind at 10%.

V5. Told the wind, the policy gains at least 8 points with wind at 20%, against the
base group.

V6. Neither addition costs more than 4 points in calm air at density 0.80, against the
base group.

V7. Both new groups keep at least 97% in the training range with wind at 10%, and
their chosen snapshots cope with the left sensor blocked in wind (90% or more of test
flights) in at least 9 of 10 runs.

V8. The two halves of the base group agree within 8 points at density 0.80 with wind
at 10%. This is a check on pooling them.

## How the result will be read

- "Not being able to sense the wind is what holds the policy back in wind" is
  supported only if V1 and V2 both hold.
- "A velocity history is enough to sense it" is supported only if, in addition, the
  history gains at least half of what being told the wind gains. If V1 fails this is
  not scored.
- If V1 fails, the explanation is wrong. The next step is then to look at how flights
  in wind fail, for example how close they pass to trunks and how fast they fly,
  before changing the policy again.
- If V1 and V2 hold and the history falls short, the next step is a way of sensing
  that reaches further back: a longer history, or a policy with memory.
- If V8 fails, the two halves are reported separately and every comparison is made
  against each.
- A gain for the group that is told the wind is never a result about a vehicle. It
  will not be reported as a success rate the project has reached.

## Known limits, stated in advance

- Being told the wind exactly is not available in flight. It marks a limit only.
- The simulated wind is a horizontal force with slowly changing gusts, at strengths
  that are not calibrated. A policy that senses this wind has not been shown to sense
  real air.
- The velocity the policy sees is exact. A real vehicle estimates its velocity with
  error, and a wind signal read from small changes in velocity would be the first
  thing that error hides.
- Ten runs in each new group. Milestone 17 showed how much single runs vary.
- One history length and one budget.
- The range sensor is still a fan of 21 forward beams, and the simulated vehicle has
  more thrust to spare than figures reported for the real one.
