# M11 pre-registration: a validation set for sensor faults

Written 2026-11-25, before any snapshot was flown under a sensor fault on any forest
with a seed from 8,000,000 up. Nothing below is edited after results exist. Results and
any deviations go in a separate file.

## The question

Milestone 10 showed that keeping the snapshot which scores best just outside the
training range gives a much better policy far outside it. It also showed the limit:
the snapshot chosen for dense forest was no more reliable with a blocked sensor.

The claim left standing was that a validation set protects against the kind of failure
it resembles. This milestone tests both halves of that sentence. If the validation set
contains sensor faults, does selection then work for sensor faults? And how far does
the protection reach: to the same fault only, to other faults, to faults never
validated on?

## Design, fixed in advance

- No training. The 100 snapshots of milestone 10 are used as they are: ten independent
  runs, seeds 1000 to 1900, ten snapshots each.
- All faults are flown at density 0.15, inside the training range, as in every earlier
  milestone.
- Validation forests: seeds 8,000,000 to 8,000,199. Every snapshot flies them with the
  left half of the fan dead, with the centre five beams dead, and with the left five
  beams blocked.
- Test forests: seeds 9,000,000 to 9,000,199. Every snapshot flies them with those three
  faults, and with two faults that are never validated on: the centre five beams frozen
  after one second, and the right half of the fan dead.
- 800 cells of 200 forests, all reported. Run by `scripts/fault_validation.py` on the
  Mac.
- Scores from milestone 10 are reused and not flown again: validation at density 0.50,
  validation at density 0.15, and test at density 0.80.
- A rule keeps, within each run, the snapshot with the highest value of some validation
  score. A tie goes to the later snapshot. All ten snapshots are candidates. The rules:
  - one for each validated fault, using that fault's validation success
  - "all three faults", using the average of the snapshot's ranks on the three fault
    validations. Ranks are used because the blocked-beam score swings between 0 and 100
    and would otherwise decide the average alone
  - "density 0.50", the milestone 10 rule
  - "all four", the average of the ranks on density 0.50 and the three fault validations
  - "in range", using validation success at density 0.15
- Every rule is compared with keeping the last snapshot. "Best possible" is the best
  snapshot of the run on the test condition itself, which is flattered by luck.
- "Share of the gap" is the mean gain over the last snapshot divided by the mean gap
  between the last snapshot and the best possible. Where that gap is under 2 points
  there is nothing to recover and no share is computed.
- "Mature" snapshots are numbers 4 to 10. They are used for measuring drift and
  correlation and play no part in any rule.
- No run is dropped. No rescue.

## Already known when this was written

- All results of milestones 3 to 10.
- For these same 100 snapshots, success with the left five beams blocked on the
  milestone 10 test forests. It is nearly all-or-nothing: a snapshot either copes or
  flies out of the area, and a run flips between the two from one snapshot to the
  next. So the predictions about the blocked fault below are not blind, and that fault
  is expected to be the easy case.
- For these snapshots, nothing under any dead-beam or frozen-beam fault.
- From other policies in milestone 9: baseline policies averaged 87% with the left half
  dead and 80% with the centre beams dead, with spreads across policies of 9 and 6
  points.

## Predictions

S1. Fault tolerance drifts inside a run. For the left-half fault and for the centre
fault, the mature snapshots span more than 15 points in at least 7 of the 10 runs.

S2. Choosing by a fault works for that fault. "Works" means the rule recovers at least
half of the gap and its gain is more than twice its standard error. Prediction: it
works for at least two of the three validated faults, and one of them is the blocked
beams. The centre fault is the doubtful one, because its scores have varied least.

S3. Validation tracks test for the same fault. Across the 70 mature snapshots, the rank
correlation between validation and test success is at least +0.60 for at least two of
the three faults, including the blocked beams.

S4. Protection is specific. Choosing by one fault and testing on a different one
recovers, on average over the six such pairings, less than half the share that
choosing and testing on the same fault recovers.

S5. And weaker still for faults never validated on. The "all three faults" rule
recovers a smaller average share on the frozen-beam and right-half faults than on the
three faults it validated on.

S6. Choosing for dense forest does not help with faults. The "density 0.50" rule gains
no more than one standard error on any of the three validated faults. This repeats a
milestone 10 result on new forests and adds two faults.

S7. One rule for everything gives up something. The "all four" rule keeps at least
half of the single-purpose rule's gain on at least three of four targets: density
0.80, left half dead, centre dead, blocked. This is the least certain prediction.

S8. Dense-forest skill and fault tolerance are unrelated inside a run. Across mature
snapshots, the rank correlation between success at density 0.80 and success with the
centre beams dead, averaged over the runs, lies between -0.30 and +0.30. Milestone 8
saw a negative relationship across ten policies and milestone 9 did not confirm it.

## How the result will be read

- "A fault validation set works for the fault it contains" is supported only if S2
  holds.
- "It protects mainly against what it resembles" is supported only if S4 holds.
- If S1 fails for a fault, that fault's tolerance barely moves during training, so
  there is little to select between, and a failure of S2 for it is read as "nothing to
  select" and not as a failure of selection.
- A fault on which the last snapshot is already within 2 points of the best possible
  is reported as having nothing to recover.

## Known limits, stated in advance

- The snapshots are the ones milestone 10 used. This tests a new question on them. It
  is not a second, independent demonstration that skill drifts.
- Five faults, all dead, frozen or blocked beams in the forward fan, all at one forest
  density.
- Ten runs. Each gain is a mean of ten paired differences.
- The rules choose after training has finished. Nothing here is a stopping rule.
- Seven rules and six test conditions give 42 comparisons. Only the ones named in the
  predictions are tests. The rest of the table is description.
