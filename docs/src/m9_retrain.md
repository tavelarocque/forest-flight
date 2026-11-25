# M9: Changing the training

_forest-flight walkthrough, milestone 9. Two changes to training, each tested on its own. Training on sensor faults bought no fault tolerance at all, and the reason is worth more than the result. Training for longer left the spread between policies where it was and showed something nobody had asked about: a policy's skill outside the training range swings wildly from one point in training to the next._

## Where this picks up

Milestones 5 to 8 circled one problem. A single training recipe produces policies that are interchangeable inside the training conditions and very different outside them. A safety monitor and an ensemble did not fix that at run time. Picking a policy with a test just outside the range looked promising and missed its bar.

That leaves the training itself. This milestone makes two changes and keeps them apart so that each effect can be read on its own.

- **Arm F, train on the failures.** Ten new policies, seeds 20 to 29. On half of their training flights, 2 to 10 of the 21 forward range beams are dead for the whole flight.
- **Arm L, train for longer.** The ten policies from milestone 8, seeds 10 to 19, trained on to twice and then three times their original length.

Simulator realism, meaning motor lag and a shorter, slower range sensor, was planned for this milestone and taken out. It changes the task, so every earlier number would stop being comparable, and three changes made together cannot be separated afterwards.

Everything flew 200 fresh forests per condition, seeds from 5,000,000. The predictions were written in `docs/prereg_m9.md` before any training. After milestone 8 missed on a bar set in absolute points, every bar here is relative to the baseline measured in the same run.

## Arm F: training on faults

Four fault conditions were tested. Two are of the kind the policies trained on: the left half of the fan dead, and the centre five beams dead. Two are kinds they never saw: the centre beams freezing one second into the flight and repeating their last reading, and the left five beams reporting an obstacle 0.2 m away that is not there.

![Each dot is one policy. Blue is the unchanged recipe, orange is the recipe with dead beams in training. The short bars are group means and the dashed line is the hand-written classical pilot.](docs/figures/m9_faults.png)

| Condition | Baseline, 20 policies | Trained on faults, 10 policies | Classical pilot |
|---|---|---|---|
| Left half of fan dead | 87.1% | 85.5% | 87.5% |
| Centre 5 beams dead | 79.8% | 81.7% | 81.5% |
| Centre 5 beams frozen after 1 s | 82.9% | 82.2% | 85.5% |
| Left 5 beams blocked | 66.8% | 35.5% | 0.0% |
| Clean, density 0.15 (in range) | 99.5% | 99.3% | 98.0% |
| Clean, density 0.50 | 91.5% | 86.0% | 61.0% |
| Clean, density 0.80 | 70.3% | 64.0% | 20.0% |

**Fault training bought nothing.** Under the two faults the policies had trained on, they scored the same as policies that had never seen a fault: 85.5 against 87.1, and 81.7 against 79.8. The prediction was 96 and 95. It was the most confident prediction in the document and it was wrong.

**It cost something elsewhere.** The fault-trained policies were 5.5 points worse in clean forest at density 0.50 and 6.2 worse at 0.80. With the left beams blocked they collapsed: only 2 of 10 coped, against 12 of 20 baseline policies. The first and third of those differences would arise by chance about 2 and 3 percent of the time, the dense-forest one about 13 percent.

**No learned group beat the classical pilot under a dead or frozen sensor.** The hand-written pilot from milestone 3 scored 87.5, 81.5 and 85.5 on the first three faults, level with or above both groups of learned policies.

## Why training on a fault did not fix the fault

A result this far from the prediction gets the same treatment as one that looks too good: check for a mistake before believing it. Two checks were run afterwards. Both are exploratory and are recorded in `results/retrain/posthoc.md`.

First, was the fault training switched on at all? It was. During training the fault recipe's own success rate ran below the baseline's from start to finish, ending at 97.0 percent against 99.6.

Second, do the fault-trained policies at least cope better with the exact fault mix they trained on? They do not. Flown with a training-style fault on every flight, they scored 89.7 percent against 88.9 for policies that never saw a fault. The difference is smaller than its own margin of error.

So the policies were shown the faults for 2.6 million steps and learned nothing from them. The likely reason is simple once seen. A dead beam in this simulator reads "nothing there". So does a healthy beam pointing at open air, and in a thin forest most beams read "nothing there" most of the time. The policy looks at one instant of sensor readings and has no memory. Nothing in what it sees can tell it that a beam is dead. From its side, a faulty flight is an ordinary flight in which a tree sometimes appears from nowhere.

You cannot train a policy to respond to something it cannot observe. The fix would be to make the fault visible: a health flag for each beam, a dead beam that reads differently from clear air, or a policy with memory that can notice a beam never changing. That is a testable prediction and it has not been tested here.

The honest reading of the costs is weaker. Half of the training flights punished the policy at random for something it could not see, and that may be what degraded it in dense forest. The data do not show why.

## Arm L: training for longer

The question was whether the spread between policies is a symptom of stopping too early. Each of the ten policies from milestone 8 was trained on, with nothing changed, and measured at one, two and three times the original 2.6 million steps.

![Left: each line is one policy's success in dense forest as it is trained on. Right: for each training step, how much the policy's score changed just outside the training range and far outside it.](docs/figures/m9_drift.png)

| Policy | Original length | Twice | Three times | Change, original to three times |
|---|---|---|---|---|
| 10 | 77.0 | 43.5 | 70.5 | -6.5 |
| 11 | 81.0 | 77.0 | 50.0 | -31.0 |
| 12 | 83.0 | 73.0 | 73.5 | -9.5 |
| 13 | 77.0 | 58.5 | 57.0 | -20.0 |
| 14 | 77.5 | 66.0 | 83.0 | +5.5 |
| 15 | 62.5 | 53.0 | 73.5 | +11.0 |
| 16 | 60.5 | 70.0 | 84.5 | +24.0 |
| 17 | 54.5 | 70.5 | 67.5 | +13.0 |
| 18 | 84.0 | 46.5 | 86.0 | +2.0 |
| 19 | 63.0 | 34.5 | 84.0 | +21.0 |
| **Mean** | 72.0 | 59.2 | 73.0 | +1.0 |
| **Spread** | 10.7 | 14.4 | 12.2 | |

Success at density 0.80. Spread is the standard deviation across the ten.

**More training did not close the spread.** At three times the training the ten policies averaged 73.0 percent with a spread of 12.2. They started at 72.0 with a spread of 10.7. By the rule set in advance, under-training does not explain the lottery at this scale.

**The policies did not stay where they were.** This is the real finding of the milestone. Look along the rows. Policy 11 went from 81.0 to 50.0. Policy 19 went from 63.0 down to 34.5 and back up to 84.0. Policy 16 climbed from 60.5 to 84.5. Seven of the ten changed by more than twice the measurement noise of their own change. The ranking of the ten at the original length says almost nothing about their ranking at three times: the rank correlation is +0.08.

All of this happened while performance inside the training range sat still. Every snapshot but one scored 98 percent or better at density 0.15, and the exception was 94.5.

With the blocked-beam fault the swings were total. Policy 19 scored 100 percent, then 0, then 100. Policy 11 scored 28, then 98, then 4.

## What that changes

Milestone 5 called this a seed lottery: train ten times, get ten different policies. Milestone 7 found the ranking of ten fixed policies repeated on new forests, and described the gap between a good and a bad policy as a stable property of those policies.

Both statements hold for a policy frozen at one moment. Arm L shows what they left out. A policy's skill outside the training range is not a trait of the seed. It is a snapshot of something that keeps moving for as long as training continues. The training objective only rewards behaviour inside the range, so it holds performance there steady and leaves everything outside free to drift. Stopping training is taking a photograph of that drift.

That is a more useful description than "lottery", because it says where the randomness lives and where it does not.

## A lead for what to do about it

One pattern in the same data points at a remedy. It is exploratory and has a known weakness, stated below.

Every time a policy was trained on, its score at density 0.50 and its score at 0.80 moved together. Across the twenty training steps the two changes have a correlation of +0.90. The right-hand panel of the figure shows it. When a policy got worse in dense forest, it had got worse just outside the range as well.

So the near-range test that half-worked in milestone 8 for choosing between seeds may work better for a different job: watching one policy during training and keeping the snapshot that scores best just outside the range. In machine learning that is ordinary practice, known as choosing a checkpoint on a validation set. The twist here is that the validation set has to sit outside the training conditions, because inside them every snapshot looks the same.

The weakness: in this run the forests at density 0.50 and 0.80 share their seeds, and the sparser forest is the denser one with trees removed. Milestone 8 used separate forests and got a weaker relationship on ten policies. This needs its own test on separate forests before it is a claim.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| F1: fault training recovers at least half the shortfall under each trained fault | Wrong | 85.5 against a bar of 93.3, and 81.7 against 89.6 |
| F2: the worst fault-trained policy beats the baseline median under each trained fault | Wrong | 74.5 against 87.8, and 76.5 against 79.8 |
| F3: no cost inside the training range | Held | 0.2 points lower |
| F4: a cost in dense forest of more than one standard error | Held, narrowly | 6.2 lower, standard error 5.9 |
| F5: tolerance carries to the frozen-beam fault | Wrong | 82.2 against a bar of 88.4 |
| F6: tolerance does not carry to the blocked-beam fault | Held | 31.3 lower |
| F7: the dense-forest lottery survives fault training | Held | spread 16.1 against 13.1 |
| L1: more training does not close the spread | Held | 12.2 against 10.7 |
| L2: the mean in dense forest barely moves | Held | 1.0 higher |
| L3: single policies drift by more than 10 points | Held | 6 of 10 |
| L4: the ranking partly survives, correlation at least +0.40 | Wrong | +0.08 |
| L5: nothing changes in range, every snapshot at least 97% | Wrong | one snapshot at 94.5 |

Seven of twelve held. The pattern in the misses matters more than the count. Every prediction that assumed training on a fault would teach tolerance was wrong, and the two predictions that assumed some stability over training time were wrong. The predictions that held were mostly the pessimistic ones.

## Limits

- **The ten seeds are less independent than they look.** Checking the training code for this milestone showed that neighbouring seeds share three quarters of their training forests: each run uses four streams of forests, and seed 11 reuses three of seed 10's. What differs between seeds is the starting weights, the exploration noise and one stream. This applies to every earlier milestone too. It does not weaken the finding that policies diverge, and arguably sharpens it, but "ten independent training runs" would be the wrong description.
- **The dip at twice the training is unexplained.** All ten policies fell together at that stage and recovered together. They also shared most of their forests in that stage, so the dip may belong to those forests. One extra stage cannot settle it.
- **Three times a short run is still short.** Published flight policies train far longer.
- **One kind of trained fault, one fault rate.** A dead beam that reads "nothing there" is the hardest kind to learn from. Nothing is said about faults a policy can see.
- **The explanation for arm F is a reasoned account supported by one check.** The test that would confirm it, making the fault visible, has not been run.

## What can be claimed now

- Training on dead range beams, in a setup where a dead beam looks like open air, produced no gain under those faults, including the exact fault mix used in training.
- It cost about 5 points in clean forest at density 0.50 and made one unrelated fault much worse.
- Tripling the training left the mean and the spread in dense forest unchanged.
- A single policy's success in dense forest changed by more than twice the measurement noise for seven of ten policies as training continued, while its success inside the training range stayed at 98 percent or above.
- Under dead or frozen beams, the learned policies were no better than the hand-written pilot.

## What cannot be claimed

- That fault training does not work. It did not work when the fault was invisible to the policy.
- That more training never helps. Three times was tested.
- That a near-range test can pick the best snapshot. The pattern is strong in this run and rests on forests that share their layouts.
- That the drop in dense forest for fault-trained policies is caused by the faults. It is one standard error.

## Questions to be ready for

- **You trained on sensor faults and it did nothing. Why?** A dead beam read the same as open air, and the policy had no memory, so nothing it observed distinguished a faulty flight from a normal one. There was no signal to learn from. I confirmed the fault training was active and that the policies were no better even on their own training faults.
- **How would you fix that?** Make the fault observable: a health flag per beam, a distinct reading for a dead beam, or a policy with memory. Then rerun the same test.
- **What was the most important result?** That out-of-range performance drifts during training while in-range performance stays flat. One policy went from 63 to 34 to 84 percent in dense forest across three snapshots with no visible change in training.
- **Why does that happen?** The training objective only measures behaviour inside the training range. It pins that down and leaves the rest unconstrained, so the rest moves freely as the weights keep changing.
- **Does that undo the earlier milestones?** It reframes them. The spread between policies is real at any frozen moment. What was called a seed lottery is better described as a snapshot of drift.
- **What would you do next?** Test checkpoint selection properly: save snapshots during training, score each one just outside the training range on its own set of forests, keep the best, and test it far outside the range on a third set.
- **Your seeds shared training forests. Is that a bug?** It is a property of how the runs were seeded that I had not checked until now. The runs still differ in weights and exploration. I disclosed it and would space the seeds apart in any new experiment.
