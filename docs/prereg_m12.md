# M12 pre-registration: a staged selection rule on new training runs

Written 2026-11-25, before any of the ten training runs below existed and before any
policy was flown with the right five beams blocked, apart from the throwaway trial
described under "Already known". Nothing below is edited after results exist. Results
and any deviations go in a separate file.

## The question

Milestone 10 showed that keeping the snapshot with the best score just outside the
training range gives a much better policy far outside it. Milestone 11 showed that a
validation set of sensor faults does the same for the fault it contains, and that the
skills move independently during training: no single averaged score found a snapshot
that was good at everything.

One idea came out of milestone 11 after its results were in. A blocked sensor is a
pass or fail condition: a snapshot either copes or flies out of the area. So do not
average it with anything. Require a pass first, then choose the best dense-forest
snapshot among those that passed. On the old snapshots that looked promising, but the
rule was invented on those same snapshots, so it does not count.

This milestone tests the staged rule on ten training runs that did not exist when the
rule was written. Because the runs are new, it is also the first independent repeat of
the milestone 10 result, and the saved snapshots can be replayed in order to see what
a rule that stops training early would have kept.

## Design, fixed in advance

- Ten new training runs with seeds 2000, 2100, up to 2900. No run shares a training
  forest with another or with any earlier run. The recipe is unchanged from milestone
  10: densities 0 to 0.2, no faults in training, 5.2 million steps without
  interruption. The one difference is twenty snapshots per run, one every 260,000
  steps, instead of ten.
- A new fault for testing only, the mirror image of the existing one: the five
  rightmost beams of the forward fan always read 0.2 m.
- Validation forests, seeds from 10,000,000. Every snapshot flies 200 of them at
  density 0.50, the first 50 with the left five beams blocked, and the same 50 with
  the right five beams blocked. Faults are flown at density 0.15 as in every earlier
  milestone.
- Test forests, seeds 11,000,000 to 11,000,199. Every snapshot flies them at density
  0.80, with the left five beams blocked, with the right five beams blocked, and with
  two faults that are never validated on: the left half of the fan dead and the right
  half dead.
- 1,600 cells, all reported. Run by `scripts/staged.py` on the Mac.
- A snapshot passes a blocked-sensor check when it completes at least 90% of the 50
  validation flights. It copes with a blocked sensor when it completes at least 90%
  of the 200 test flights.
- The rules. All twenty snapshots are candidates and a tie goes to the later one.
  - Last snapshot.
  - Best at density 0.50: the milestone 10 rule.
  - Staged, both checks: among the snapshots that pass the left and the right check,
    the best at density 0.50. If no snapshot in the run passes both, the snapshot
    whose worse check score is highest, with the density score breaking ties.
  - Staged, left check only: the same with the left check alone. This is the rule as
    first devised.
- The stopping rule replays a run's snapshots in the order they were saved and applies
  the staged rule to those that exist so far. Training stops at the first point where
  at least 10 snapshots exist, the current choice passes both checks, and the next 6
  snapshots have all failed to replace it. Otherwise it runs to the end. It keeps the
  choice it holds when it stops. A real run stopped this way would have produced
  exactly these snapshots up to that point, so replaying is equivalent to running it.
- "Mature" snapshots are numbers 8 to 20. They are used for measuring drift and as a
  baseline, and play no part in any rule.
- The gain of a rule is its mean success minus that of the last snapshot. The gap is
  the last snapshot against the best snapshot of each run on the test condition
  itself, which is flattered by luck, and more so with twenty snapshots than with ten.
- No run is dropped. No rescue.

## Already known when this was written

- All results of milestones 3 to 11.
- On the milestone 10 snapshots, with the left check on 200 validation forests, the
  staged rule scored 79.5% at density 0.80 against 82.8% for choosing by density alone
  and 71.5% for the last snapshot, and 88.2% with the left beams blocked.
- While testing this script I poured those old flights into its file format to check
  that the tables add up. That showed two things about the old snapshots. With the
  left check cut to 50 forests the staged rule scored 77.1% at density 0.80. With a
  second check added (a stand-in built from left-blocked flights on other forests, not
  a real right-side fault) only 3.5 snapshots of 10 passed on average, and it scored
  74.0%, which keeps 22% of the dense-forest gain. On the same stand-in data the
  stopping rule cost nothing and used 85% of the training. So a second check costs
  dense-forest skill when there are few snapshots to choose from. Twenty snapshots
  instead of ten is the planned answer, decided before that check was run.
- The script was run end to end on three throwaway runs of 32,000 steps. Those
  policies cannot fly, every score was zero, and the files were deleted.
- Nothing about any real policy with the right beams blocked. Nothing about the ten
  new runs.

## Predictions

P1. Dense-forest skill drifts in the new runs too. At density 0.80 the mature
snapshots span more than 15 points in at least 7 of the 10 runs.

P2. Checkpoint selection repeats. Keeping the best snapshot at density 0.50 recovers
at least half of the gap at density 0.80 and its gain is more than twice its standard
error. Same bars as milestone 10.

P3. Choosing for dense forest alone does not protect against a blocked sensor. Its
snapshot copes with both blocked sensors in at most two runs more than the last
snapshot does.

P4. The staged snapshot copes with both blocked sensors in at least 7 of the 10 runs.

P5. The staged rule keeps at least half of the dense-forest gain of choosing by
density alone. This is the least certain prediction. On the old snapshots the left
check alone kept between half and three quarters, and a second check cut it to under
a quarter. I expect twice as many snapshots to bring it back above half, narrowly.
If choosing by density alone gains under 2 points there is nothing to keep and P5 is
not scored.

P6. A check on one side leaves the other side open. The snapshot kept by the left
check only copes with the right beams blocked in at least two runs fewer than the
staged snapshot does. This is a guess: whether coping with one side comes with
coping with the other has never been measured.

P7. No gain and no loss on the faults the rule never saw. With the left half dead
and with the right half dead, the staged snapshot is within twice its standard error
of the average mature snapshot of its run.

P8. Stopping early costs little. The stopped rule is within 3 points of the full
staged rule at density 0.80, copes with both blocked sensors in at most one run
fewer, and uses at most 90% of the training on average.

## How the result will be read

- "Checkpoint selection repeats on new runs" is supported only if P2 holds.
- "A staged rule gives one snapshot that has both skills" is supported only if P4 and
  P5 both hold. If P4 holds and P5 fails, the reading is that protection against a
  pass or fail fault can be bought, and that it is paid for in dense-forest skill.
- If P1 fails there is little to select between, and a failure of P2 is read as
  "nothing to select" and not as a failure of selection.
- The number of runs in which no snapshot passes both checks is reported next to P4.
  P4 is scored on all ten runs whatever that number is.
- P6 failing because one-sided and two-sided checks protect equally would mean that
  coping with a blocked sensor is one skill and not two, which would be good news
  for the rule and is reported that way.

## Known limits, stated in advance

- Ten runs. Each comparison is a mean of ten paired differences.
- One kind of pass or fail fault, on two sides, at one forest density.
- The 90% bar and the 50-forest check were chosen from milestone 11 data.
- The staged rule is tested against choosing by density alone and against the last
  snapshot. It is not compared with other ways of combining scores.
- The stopping rule has two settings, 10 and 6, chosen without tuning. Other settings
  are not explored here.
- With twenty candidates the best possible snapshot is flattered by luck more than
  in milestone 10, which makes the gap larger and the share recovered look smaller.
