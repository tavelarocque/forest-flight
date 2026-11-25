# M13 pre-registration: training with blocked beams

Written 2026-11-25, before any of the ten training runs below existed and before any
policy had been trained with blocked beams. Nothing below is edited after results
exist. Results and any deviations go in a separate file. This file and the script are
committed to git before the run, so the history shows the order.

## The question

Milestone 12 found that choosing among snapshots cannot supply a skill a run never
learned. In four runs of ten, no snapshot out of twenty coped with a blocked sensor on
both sides, and coping on the left turned out to be unrelated to coping on the right.
The staged rule found a good snapshot wherever one existed. The shortage was in what
training produced.

So the next change has to be to training. Milestone 9 tried that for a different
fault and it failed: training with dead beams bought no tolerance of dead beams. The
explanation offered then was that a dead beam reads "nothing there", which is exactly
what open air reads, so a policy with no memory cannot tell the difference and has
nothing to learn from.

A blocked beam is different. It reports an obstacle 20 cm away, and several
neighbouring beams reporting the same short distance while the rest of the fan sees
open space is a pattern the policy can see in a single reading. If the milestone 9
explanation is right, this fault should be trainable where that one was not.

Two questions, then. Does training with blocked beams make every run learn to cope
with them? And if it does, does choosing a snapshot afterwards finally give one
policy that copes with blocked sensors and is good in dense forest?

## Design, fixed in advance

- Two arms, compared on the same forests.
  - Baseline: the ten milestone 12 runs, seeds 2000 to 2900, twenty snapshots each,
    used as they are.
  - Blocked-trained: ten new runs, seeds 3000 to 3900. Same recipe and length, twenty
    snapshots each. The one difference: on half of the training flights, 3 to 7 beams
    at the left or the right edge of the forward fan are stuck on one reading between
    0.1 and 0.3 m for the whole flight. Side, width and reading are drawn per flight.
- The two test faults from milestone 12, left five beams and right five beams stuck at
  0.2 m, are members of that training family. One new fault is not: both edges
  blocked at once. No run trains on that.
- Forests are the ones the baseline flew in milestone 12: validation from seed
  10,000,000, test from 11,000,000. The new runs have never flown them. Every snapshot
  of the new arm flies: validation at density 0.50 (200 forests) and with each side
  blocked (50 forests each), and on the test forests density 0.80, left blocked, right
  blocked, both edges blocked, left half of the fan dead, and density 0.15 with no
  fault (200 forests each). Faults are flown at density 0.15.
- Baseline scores that exist are reused. Its policies are fixed files and the
  simulator is deterministic, so flying them again would give the same numbers. The
  baseline flies only the two conditions that are new: both edges blocked, and
  density 0.15 with no fault.
- 2,200 new cells, all reported. Run by `scripts/blocked_training.py` on the Mac.
- A snapshot passes a check at 90% of 50 validation flights and copes at 90% of 200
  test flights, as in milestone 12. "Copes with each side" means it copes with the
  left fault on its test and with the right fault on its test.
- Rules, with all twenty snapshots as candidates and ties going to the later one:
  last snapshot, best at density 0.50, and staged. The staged rule keeps the best
  snapshot at density 0.50 among those passing both checks. Its fallback is changed
  from milestone 12: if nothing passes, it keeps the best snapshot at density 0.50.
  The old fallback kept a policy that could not fly in one run.
- Comparisons between the arms are between two separate groups of ten runs. The
  standard error of a difference is computed for two independent groups.
- "Mature" snapshots are numbers 8 to 20.
- No run is dropped. No rescue.

## Already known when this was written

- All results of milestones 3 to 12, including every baseline score reused here. On
  these forests the baseline's mature snapshots cope with each side in 20% of cases,
  6 of 10 runs have a snapshot passing both checks, the best at density 0.50 scores
  81.9% at density 0.80, and the staged rule as scored in milestone 12 scores 69.6%
  and copes in 6 runs.
- The new fallback was chosen after seeing milestone 12 fail with the old one. With
  it the baseline's staged rule scores 79.0% at density 0.80 and copes in 6 runs.
  That figure was computed after the fact and is not a result.
- From milestone 9: policies trained with dead beams were 6 points worse at density
  0.80 than the baseline and worse with a blocked sensor (35.5% against 66.8%).
- While testing this script I poured old flights into its layout to check the tables.
  That showed that two untreated batches of runs, on different forests, differed by
  4.1 points with the left half dead, with a standard error of 3.0. So a difference
  of that size between arms can be batch noise. The bar in B2 is set with that in
  mind.
- The script was run end to end on tiny throwaway runs of 32,000 steps. Those
  policies cannot fly and the files were deleted.
- Nothing about any policy trained with blocked beams. Nothing about any policy with
  both edges blocked at once.

## Predictions

B1. Blocked-beam training takes. At least 80% of the blocked-trained arm's mature
snapshots cope with each side, and every one of its ten runs has a snapshot passing
both checks. I was confident about the equivalent prediction in milestone 9 and it
was wrong. The difference claimed here is that this fault can be seen.

B2. It does nothing for dead beams. With the left half of the fan dead, a typical
mature snapshot of the blocked-trained arm is not better than the baseline's by more
than twice the standard error of the difference.

B3. It carries over to both edges blocked at once. At least 60% of the blocked-trained
arm's mature snapshots cope with that fault, and the share is at least 30 points
above the baseline's. This is uncertain: the policy may learn each side as a separate
habit.

B4. It costs little in dense forest. The blocked-trained arm's best snapshot at
density 0.50 is no more than 6 points below the baseline's at density 0.80. Milestone
9 saw a 6 point cost from fault training, so this could go either way.

B5. It costs nothing where the policy was trained. With no fault at density 0.15, the
same snapshot is no more than 2 points below the baseline's.

B6. Checkpoint selection works in the blocked-trained runs too. Keeping the best at
density 0.50 recovers at least half of the gap at density 0.80, with a gain of more
than twice its standard error. This would be the third repeat, and the first on a
different training recipe.

B7. The staged rule now delivers. In the blocked-trained arm its snapshot copes with
each side in at least 9 of the 10 runs and keeps at least 80% of the dense-forest
gain of choosing by density alone. If that gain is under 2 points, B7 is not scored
on the second part.

B8. The end result beats milestone 12. The blocked-trained arm's staged snapshot is
at least 5 points better at density 0.80 than the baseline's staged snapshot as
scored in milestone 12 (69.6%), and copes with each side in at least 3 more runs.

## How the result will be read

- "A fault the policy can see can be trained in" is supported only if B1 holds.
- If B1 and B2 both hold, that fits the milestone 9 explanation: a fault that shows
  in a single reading can be learned, and one that looks like open air cannot. It
  does not prove it, because the two faults differ in other ways.
- If B1 fails, the explanation is in doubt and the next step is a policy with memory
  or an explicit health flag.
- "Training plus staged selection gives one policy with both skills" is supported
  only if B4 and B7 both hold.
- B1 is a test inside the training family. Only B3 asks whether the skill reaches a
  fault that was never trained.

## Known limits, stated in advance

- Ten runs per arm, and the arms are different seeds. A difference between arms has a
  standard error of about 3 points on most conditions.
- The baseline was flown earlier. The forests are not fresh for it, and the changed
  fallback was chosen with its results in view. No prediction rests on the baseline's
  staged score under the new fallback.
- One family of visible fault: edge blocks stuck at a short reading. Blocks in the
  middle of the fan, and readings that change during the flight, are not tested.
- Whether a real range sensor fails this way is outside what a simulation can say.
- A health flag and a policy with memory are not tested here.
