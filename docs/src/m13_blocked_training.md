# M13: Training with blocked beams

_forest-flight walkthrough, milestone 13. Milestone 12 showed that choosing among snapshots cannot supply a skill a training run never learned. This milestone changes the training: half the flights have a few range beams stuck on a short reading. Every run then learned to cope with a blocked sensor, the skill carried over to a fault no run trained on, and it cost nothing. All eight predictions held. One thing happened that was not predicted: the policies also got better in dense forest._

## The question

The last milestone ended on a limit. A rule that checks for blocked-sensor tolerance first and dense-forest skill second found a good snapshot in every run that had one. Four runs of ten had none. No way of choosing afterwards can fix that, so the change had to be to training.

Changing the training had been tried once and had failed. In milestone 9, policies were trained with dead beams and came out no more tolerant of dead beams than policies trained without. The explanation offered at the time was about what the policy can see. A dead beam reports "nothing there", which is exactly what open air reports. The policy has no memory, so from a single reading it cannot tell a broken beam from an empty direction, and there is nothing for training to teach.

A blocked beam is a different kind of fault. It reports an obstacle 20 cm away. When five neighbouring beams at the edge of the fan all report the same short distance and the rest of the fan sees open space, that is a pattern visible in one reading. If the milestone 9 explanation is right, this fault should be learnable where that one was not. If training with blocked beams also failed, the explanation would be in doubt.

So this milestone asked two things. Does training with blocked beams make every run learn to cope with them? And if it does, does choosing a snapshot afterwards finally give one policy that handles a blocked sensor and is good in dense forest?

## What was changed

One thing. Ten new runs used the same recipe, length and number of snapshots as the ten runs of milestone 12, except that on half of the training flights a block of 3 to 7 beams at the left or right edge of the forward fan was stuck on one reading between 0.1 and 0.3 m. Which side, how wide and what reading were drawn fresh for each flight.

The two test faults from milestone 12, five beams stuck at 0.2 m on the left or on the right, are members of that family. So testing on them asks whether the training took, and says nothing about whether the skill generalises. To ask that, one new fault was added that no run trains on: both edges blocked at the same time.

Both groups of runs flew the same forests. The milestone 12 runs serve as the baseline as they are, since their policies are fixed files and the simulator is deterministic. The pre-registration and the script were committed to git before the first new run started, and git confirms neither changed afterwards.

## Did the training take?

Yes, in every run.

| | Trained as before | Trained with blocked beams |
|---|---|---|
| Mature snapshots coping with the left sensor blocked | 42% | 98% |
| Coping with the right sensor blocked | 50% | 100% |
| Coping with each side on its own test | 20% | 98% |
| Runs with a snapshot passing both checks | 6 of 10 | 10 of 10 |

"Copes" means completing at least 90% of 200 test flights. Mature snapshots are numbers 8 to 20.

![Every snapshot of both groups of runs on the test forests. Colour shows which blocked sensors a snapshot copes with. The number is its success at density 0.80. A black box marks the snapshot the staged rule keeps.](docs/figures/m13_grids.png)

The top half of the figure is the patchwork from milestone 12: runs that hold one side or the other, and four runs with no green square at all. The bottom half is the same experiment with blocked beams in training. Every run turns green by its fifth snapshot, about 1.3 million steps in, and almost every snapshot after that is green.

The way flights fail shows what was learned. A policy trained as before, flying with its left sensor blocked, crashes in only 6% of flights. Its real problem is that it believes the phantom obstacle: in 17% of flights it steers out of the flight area and in another 17% it runs out of time. After training with blocked beams, all three failures nearly vanish, to under 1% each.

## Does it reach a fault that was never trained?

This is the more demanding test. No training flight ever had both edges blocked at once.

| | Trained as before | Trained with blocked beams |
|---|---|---|
| Mature snapshots coping with both edges blocked | 15% | 95% |
| Success of a typical mature snapshot | 29.3% | 96.3% |

With ten of its twenty-one forward beams reporting phantom obstacles, a policy trained as before completes fewer than a third of its flights. The blocked-trained policies complete 96%. The prediction was at least 60% of snapshots coping. So the policy did not learn two separate habits, one per side. It learned something closer to "a block of identical short readings at the edge of the fan is not an obstacle".

This is one fault outside the training family, and it is a near neighbour. A block in the middle of the fan, or a reading that changes during the flight, was not tested.

## Dead beams: nothing, as predicted

With the left half of the fan dead, a typical snapshot scores 86.2% trained as before and 88.0% trained with blocked beams. The difference of 1.8 points has a standard error of 2.8.

Put the two milestones side by side. Training with a fault the policy cannot see in a single reading bought nothing (milestone 9). Training with a fault it can see worked in every run (this milestone), and did nothing for the fault it cannot see. That fits the explanation. It does not prove it, because the two faults differ in other ways too, and the two experiments used different training lengths.

## The cost that was not there

The pre-registration expected fault training to cost something in dense forest, because it had in milestone 9. The bar was set at no more than 6 points lost.

Nothing was lost. The snapshot chosen from a blocked-trained run scores 87.7% at density 0.80 against 81.9% for the baseline, a difference of +5.8 points with a standard error of 2.5. In the training range with no fault the two are level, at 99.7% and 99.8%.

A typical mature snapshot shows a larger difference: 75.8% against 64.8% at density 0.80, a gain of 11.0 points.

![Left: a typical mature snapshot from each group on every test condition, with standard errors over ten runs. Right: the snapshot that would be shipped, for the last snapshot and for the chosen one.](docs/figures/m13_conditions.png)

That gain was not predicted, so it gets treated as a lead and checked, not announced. Three checks, all exploratory:

- **Is it batch noise?** Dealing the twenty runs into two random groups of ten gives a difference this large in 86 of 20,000 deals. For scale, the two untreated batches this project has trained, in milestones 10 and 12, sit 0.7 points apart, though on different forests.
- **What changed?** Crashes. At density 0.80 a typical baseline snapshot crashes in 34.2% of flights and a blocked-trained one in 23.3%.
- **Is it there throughout training?** Yes, from the sixth snapshot on: 79.7, 76.3 and 72.0 against 69.5, 64.1 and 63.2 across the last three quarters of training.

Why it happens is not known. One guess is that blocked beams fill the policy's training with very short readings, which sparse forest rarely produces, so it arrives in dense forest having already learned to keep flying with something apparently close. That is a guess, and it would take its own experiment to test.

## Selection is still needed

Training with blocked beams fixed the blocked sensor. It did not stop dense-forest skill from wandering. Inside a blocked-trained run, mature snapshots still span 38 points at density 0.80. Run 3000 in the figure reaches 95% at its seventh snapshot and 34% at its eighteenth.

So checkpoint selection was tested a third time, now on a different training recipe. Keeping the best snapshot at density 0.50 gained 15.7 points over the last snapshot, 83% of the gap, better in nine runs and worse in one. Shuffling the validation scores gives 67.9 on average, and none of 20,000 shuffles reached the real 87.7.

Across all three experiments that is thirty training runs: a mean gain of 16.0 points with a standard error of 2.5, better in twenty-seven runs, the same in two, worse in one.

The staged rule had nothing to do. Between 14 and 19 of each run's twenty snapshots passed both blocked-sensor checks, and the snapshot with the best dense-forest score passed in all ten runs. The checks never changed a choice. That is what a gate should look like when training has done its job: a confirmation, with no cost.

## The end result

| What is shipped | Density 0.80 | Left blocked | Right blocked | Both edges blocked | Left half dead | In range |
|---|---|---|---|---|---|---|
| Trained as before, last snapshot | 61.0 | 61.2 | 76.0 | 31.1 | 87.8 | 99.3 |
| Trained as before, chosen | 81.9 | 61.0 | 76.7 | 18.4 | 86.3 | 99.8 |
| Blocked beams, last snapshot | 72.0 | 98.5 | 98.9 | 90.5 | 87.2 | 99.2 |
| Blocked beams, chosen | 87.7 | 99.6 | 99.8 | 99.7 | 88.5 | 99.7 |

Success in percent on the test forests, mean of ten runs.

The first row is what the project produced before milestone 10: train once, keep the final policy. The last row is two changes later. One changed what the policy trains on, the other changed which snapshot is kept, and each fixed what the other could not. Selection alone left the blocked sensor at 61 and 77%. Blocked-beam training alone left dense forest at 72%. Together they give 88% in dense forest and over 99% under every blocked-sensor condition tested, with no loss in the training range.

The one column that neither change moved is the dead-beam fault.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| B1: blocked-beam training takes, in every run | Held | 98% of mature snapshots, 10 of 10 runs |
| B2: it does nothing for dead beams | Held | +1.8 points, standard error 2.8 |
| B3: it carries over to both edges blocked at once | Held | 95% against 15% |
| B4: no more than 6 points lost in dense forest | Held | +5.8, standard error 2.5 |
| B5: nothing lost in the training range | Held | 0.0 |
| B6: checkpoint selection works in these runs too | Held | +15.7 of 18.9 points, standard error 4.9 |
| B7: the staged rule delivers both skills | Held | 10 of 10 runs, 100% of the gain kept |
| B8: the end result beats milestone 12 | Held | +18.1 at density 0.80, 10 runs against 6 |

Eight of eight. Both headline claims are supported: a fault the policy can see can be trained in, and training plus selection gives one policy with both skills.

Two of these were easier than they look. B4 predicted a small cost and got a gain, so it held by a wide margin for a reason the prediction did not anticipate. B7 held because the gate never had to act.

## The checks a clean result gets

- **The order of events.** The pre-registration and script were committed at 4:27 pm. The first new snapshot was saved at 5:05 pm. Git shows no change to either file since.
- **The fault was on.** Every one of the ten training logs records the training fault on its first line. Training success ended at 99% in both groups, so the fault did not make training harder to complete.
- **The forests.** All validation cells start at seed 10,000,000 and all test cells at 11,000,000, read back from the saved results.
- **The baseline.** The reused baseline figures match the milestone 12 summary to the decimal.
- **Selection.** The shuffle check above.

## Limits

- **The main test is inside the training family.** Left and right blocks at 0.2 m are faults the runs trained on. Only the both-edges fault is outside it, and it is a close relative.
- **One kind of visible fault.** Edge blocks stuck on a short constant reading. Blocks in the middle of the fan, longer readings and readings that change were not tested.
- **The two groups are different seeds.** Differences between them carry a standard error of about 3 points on most conditions.
- **The dense-forest gain is exploratory.** It was not predicted and its cause is unknown.
- **The forests were not fresh for the baseline.** It flew them in milestone 12. No prediction depended on a baseline figure that could have been tuned.
- **Simulation.** Whether a real range sensor fails by reporting a constant short distance is outside what this can say.

## What can be claimed now

- Training with blocked beams made every one of ten runs tolerant of a blocked sensor on either side, where 6 of 10 runs trained as before had any snapshot that was.
- The skill carried over to both edges blocked at once, which no run trained on: 96% success against 29%.
- It cost nothing in the training range or in dense forest.
- Checkpoint selection has now worked in three experiments and thirty runs, with a mean gain of 16 points far outside the training range and one run made worse.
- The two changes together give 87.7% at density 0.80 and over 99% with a blocked sensor, against 61.0% and 61 to 76% for the original way of training and keeping a policy.

## What cannot be claimed

- That the policy is robust to sensor faults in general. Dead-beam tolerance did not move.
- That blocked-beam training improves dense-forest flying. It did here, by an amount unlikely to be chance, and that was found after the fact.
- That the reason dead beams could not be trained in and blocked beams could is proven to be visibility. The evidence fits and other differences were not controlled.
- Anything about real hardware.

## Questions to be ready for

- **Isn't training on the test fault trivial?** It would be, except that the same move failed in milestone 9 for a different fault. The prediction was that it would work this time for a stated reason, and that it would not help dead beams. Both parts held. The fault that was never trained on is the less trivial evidence.
- **Why did it also help in dense forest?** Not known. Crashes fell from 34% to 23% of flights. A guess is that blocked beams expose the policy to very short readings that sparse training forests rarely produce. That needs its own test.
- **If training fixed it, why keep selecting snapshots?** Because dense-forest skill still drifts by 38 points inside a run. The last snapshot of a blocked-trained run scores 72% in dense forest and the chosen one 88%.
- **What did the staged rule add in the end?** Here, nothing, and that is the right outcome. It is a check that costs 100 flights per snapshot and confirms the skill is present before a policy is kept.
- **What is still broken?** Dead beams. Nothing tried in this project has moved them: fault training, longer training, selection, and now blocked-beam training. The remaining idea is to let the policy see that a beam is unreliable, with a health flag or with memory.
- **How confident are you in an eight of eight result?** More than in the number itself. The order of events is in git, the fault is recorded in the training logs, the forests are confirmed from the saved results, and the selection gain disappears when validation scores are shuffled. Two predictions held for reasons that were easier than expected, and the walkthrough says which.
