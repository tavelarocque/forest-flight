# M14 pre-registration: a less kind simulator

Written 2026-11-25, before any real policy was flown with any of the effects below.
Nothing below is edited after results exist. Results and any deviations go in a
separate file. This file and the script are committed to git before the run.

## The question

Every number in this project comes from a simulator in which rotors deliver the thrust
they are asked for instantly, the range sensor refreshes as fast as the policy acts
and sees 4 m, the air is still, and the vehicle weighs exactly what the controller
believes. No real vehicle is like that. The first thing a flight engineer will ask is
how much of the result is left when those assumptions go.

This milestone does not retrain anything. It takes the policies as they are and flies
them in a simulator that is less kind, to find out which assumptions the result leans
on and how hard. If it breaks, the next milestone is to train with these effects.
Measuring first means that milestone can be designed around where it actually breaks.

## Design, fixed in advance

- Five effects, each off by default. With all of them off, flights are bit for bit
  what they were before the effects were added. That was checked before this was
  written.

  | Effect | Low | Middle | High |
  |---|---|---|---|
  | Motor lag (time constant) | 20 ms | 40 ms | 80 ms |
  | Sensor refresh | 25 a second | 17 a second | 10 a second |
  | Sensor range | 3 m | 2 m | 1.5 m |
  | Wind (steady push, as a share of weight, with gusts half that size) | 5% | 10% | 20% |
  | Extra mass the controller does not know about | 5% | 10% | 20% |

- Nineteen conditions: ideal, each effect alone at each strength, and all five
  together at each strength. When all are on together, range noise is added too
  (1, 2 and 4 cm).
- These strengths are my choices of plausible sizes. They are not measurements of any
  real vehicle.
- Two forest densities: 0.15, inside the training range, and 0.80, far outside it.
- Forests are new: seeds 12,000,000 to 12,000,199. Wind direction and gusts are set by
  the forest seed, so every pilot meets the same wind in the same forest.
- Four groups of pilots:
  - final: the snapshot chosen by the staged rule from each of the ten blocked-trained
    runs of milestone 13. This is the policy the project would ship.
  - last: the last snapshot of those same ten runs.
  - before: the snapshot chosen from each of the ten runs trained as before.
  - classical: the gap-following pilot.
- Which snapshots are "chosen" was settled by the validation flights of milestones 12
  and 13. This milestone chooses nothing and tunes nothing.
- 1,178 cells of 200 forests, all reported. Run by `scripts/realism.py` on the Mac.
- A loss is success in the ideal simulator minus success under a condition, on the
  same forests, run by run. Standard errors are over the ten runs.
- No run is dropped. No rescue.

## Already known when this was written

- All results of milestones 3 to 13.
- Milestone 4 tested range noise on its own on earlier policies. It is not repeated
  here as a single effect.
- The script was run end to end with one throwaway policy of 16,000 training steps
  standing in for every learned pilot, on one forest per cell. That policy cannot
  fly. The same run flew the classical pilot on one forest per condition at each
  density. At density 0.15 it reached the goal on that forest under every condition
  except motor lag at 80 ms and everything at the high strength. One forest is not a
  result, but it was seen. The files were deleted.
- Unit tests of each effect: a hovering vehicle drifts about half a metre in one
  second of 10% wind, sinks as expected when 20% heavier, and the rotor response
  follows the stated time constant.
- Nothing about any trained policy under any of these effects.

## Predictions

I have no measurements to base these on, so several are close to guesses. They are
written down so that they can be wrong.

T1. On new forests in the ideal simulator, the chosen snapshot beats the last
snapshot of the same runs at density 0.80 by more than twice its standard error.
This is the selection result again on a fourth set of forests.

T2. Everything at the low strength is survivable. The final policy keeps at least 90%
in range and loses no more than 10 points at density 0.80.

T3. Everything at the middle strength is not. The final policy loses more than 15
points at density 0.80.

T4. Choosing the snapshot still pays with everything at the low strength. Chosen
beats last at density 0.80 by more than twice its standard error.

T5. Of the five effects alone at the middle strength, a 2 m sensor range costs the
final policy the most at density 0.80. Reasoning: dense forest needs warning
distance, and a beam that returns nothing between 2 and 4 m is a reading the policy
has rarely seen with a tree actually there.

T6. Extra mass of 10% is nearly free: no more than 3 points lost in range and 5 at
density 0.80. Reasoning: the policy sees its vertical speed and its height above the
ground, so it can push harder without being told why.

T7. In range with everything at the middle strength, the final policy loses more
points than the classical pilot. This is a coin flip. A learned policy that has only
seen ideal dynamics may be brittle, and the classical pilot's controller was also
tuned for ideal dynamics.

T8. No effect helps. At its high strength, no single effect raises the final policy's
success at density 0.80 by more than twice its standard error. If one does, the first
suspect is a bug.

## How the result will be read

- "The result survives a mildly realistic simulator" is supported only if T2 holds.
- "Choosing the snapshot still pays there" is supported only if T4 holds.
- If T2 fails, the claim the project can make shrinks to "in an ideal simulator", and
  training with these effects becomes the next milestone, aimed at whichever effect
  cost the most.
- The table of single effects is the main output whatever the scorecard says. It
  shows what the policy depends on.
- T3 failing because the middle strength costs less than 15 points would be good news
  and is reported as such.

## Known limits, stated in advance

- The strengths are not calibrated to hardware. "Low" is not a claim about any real
  vehicle.
- First-order motor lag, a held sensor reading, a hard range cut-off, a horizontal
  force and a mass offset are simple models of effects that are more complicated in
  reality. Delay in the state estimate, ground effect, battery sag and beam width are
  not modelled.
- No retraining, so this says how brittle the existing policies are and nothing about
  how robust a policy could be made.
- Ten policies per group. One classical pilot, so its losses have no standard error
  across runs.
- Still a simulation. Passing this is not evidence about real flight.
