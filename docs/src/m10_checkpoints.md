# M10: Choosing the snapshot

_forest-flight walkthrough, milestone 10. Milestone 9 found that a policy's skill outside the training range drifts for as long as training continues. This milestone tests the obvious remedy: save snapshots, score each one just outside the range, keep the best. It worked. It is the first of six attempted fixes that did, and this document covers what was measured, how the result was checked, and what it still does not show._

## Where this picks up

The project has been circling one problem since milestone 5. One training recipe produces policies that are interchangeable inside the training conditions and very different in forest four times denser. Five attempts to fix that failed or fell short: a safety monitor, an ensemble, choosing between finished policies, training on faults and training for longer.

Milestone 9 changed the description of the problem. A policy's skill in dense forest moved by tens of points between snapshots of one training run, while its skill inside the range barely moved. Stopping training takes a photograph of that drift.

It also left a lead. Each time a policy was trained on, its score just outside the range and its score far outside it moved together. If that holds, the remedy is ordinary machine learning practice with one twist. Save snapshots during training, score each on a validation set, keep the best. The twist is that the validation set has to sit outside the training conditions.

## The setup

Ten training runs, each twice the usual length, each saving a snapshot every 0.52 million steps. That gives ten snapshots per run and a hundred in all.

Every snapshot flew two sets of forests. The validation forests are at density 0.50, just outside the training range of 0 to 0.20. The test forests are at density 0.80, far outside it. The two sets share no forest.

The rule, fixed in `docs/prereg_m10.md` before any training: within each run, keep the snapshot with the highest validation score. Nothing from the test forests enters the choice. The comparison is against doing what every earlier milestone did, which is keeping the last snapshot.

Three weaknesses in the earlier evidence were removed. Validation and test now use separate forests. The seeds are spaced so that no two runs share training forests. And each run is one uninterrupted piece of training.

## What happened

![Each panel is one training run. The solid line is success in dense forest, the dashed line is success just outside the training range. The square is the last snapshot. The circle is the snapshot the rule kept.](docs/figures/m10_runs.png)

Two things show in every panel. The solid line swings a long way, so the drift is real at this finer time scale. And the dashed line swings with it.

| Run | Last snapshot | Snapshot the rule kept | Best possible | Gain |
|---|---|---|---|---|
| 1000 | 74.0 | 80.5 | 80.5 | +6.5 |
| 1100 | 66.5 | 91.5 | 91.5 | +25.0 |
| 1200 | 67.5 | 73.5 | 73.5 | +6.0 |
| 1300 | 57.0 | 91.5 | 91.5 | +34.5 |
| 1400 | 77.0 | 86.0 | 86.0 | +9.0 |
| 1500 | 73.0 | 83.0 | 83.0 | +10.0 |
| 1600 | 84.5 | 84.5 | 87.5 | 0.0 |
| 1700 | 67.0 | 70.0 | 76.0 | +3.0 |
| 1800 | 67.5 | 87.0 | 87.0 | +19.5 |
| 1900 | 80.5 | 80.5 | 81.5 | 0.0 |
| **Mean** | 71.5 | 82.8 | 83.8 | +11.3 |

Success at density 0.80 on the test forests, in percent.

**The rule gained 11.3 points on average.** It was better than the last snapshot in eight runs, the same in two, and worse in none. In the two unchanged runs the rule kept the last snapshot because that one had the best validation score.

**It found nearly everything there was to find.** The best any rule could have done, choosing with the test forests themselves, is 83.8. The rule reached 82.8, which is 92 percent of the gap. In seven of ten runs the snapshot it kept was the best of that run's ten.

**The floor rose.** The worst last snapshot scored 57.0. The worst kept snapshot scored 70.0.

## Checking a result that looks this good

Milestone 7 had a result that looked excellent and turned out to be an artefact. So this one was checked before being believed. The checks are exploratory and are recorded in `results/checkpoints/posthoc.md`.

**Could validation and test be leaking into each other?** The saved results confirm that validation flew forests from seed 6,000,000 and test from seed 7,000,000. No forest is in both.

**Could a rule that picks anything look this good?** The link was broken on purpose: each run's validation scores were shuffled among its snapshots and the same rule applied. That gives 59.7 percent on average. In 20,000 shuffles, none reached 82.8.

**Was the last snapshot an unfairly weak baseline?** The opposite. A randomly chosen mature snapshot averages 65.5, and the last snapshots averaged 71.5, so they were slightly lucky. Against a random snapshot the gain would be 17 points.

**Is the gain carried by one or two runs?** The two largest gains are 34.5 and 25.0, and they do pull the mean. But eight of ten runs gained and none lost, and the mean gain is more than three times its standard error.

Nothing in these checks weakens the result.

## Why it works

The rule can only work if the validation score tracks the test score. On separate forests, it does. Across the 70 mature snapshots the two scores have a rank correlation of +0.84. Inside single runs the average is +0.82, and the weakest run still shows +0.47. Step by step, the change in one and the change in the other have a correlation of +0.85.

That confirms the milestone 9 lead under fair conditions. Whatever it is that drifts during training, it moves a policy's skill at density 0.50 and at density 0.80 together. A policy that is having a bad stretch in dense forest is already showing it in forest half as dense.

And there is plenty to select between. Between neighbouring snapshots, half a million steps apart, success in dense forest changed by a median of 13 points. In every one of the ten runs the mature snapshots spanned more than 15 points, and on average they spanned 37.

## Two predictions that were wrong

**Validation inside the training range was predicted to be useless, and was not.** Choosing by success at density 0.15 gained 9.2 points, or 74 percent of the gap. Earlier milestones had found in-range scores useless for choosing between policies, because finished policies all scored between 98 and 100 percent there.

Inside a run the picture is different. In-range success is mostly flat, with occasional dips of a few points, and those dips line up with collapses outside the range. Run 1300's fifth snapshot scored 95.5 percent in range and 29.5 in dense forest. So an in-range test can at least tell you which snapshots to avoid.

It is a blunter tool, though. In six of ten runs several snapshots tied for the top in-range score, up to six at once, and the result then depends on which one the tie-break takes. Averaging over the tied snapshots, the gain falls to 6.9 points. The near-range rule had no ties in any run.

This also corrects a phrase from milestone 9, which said in-range skill stays flat. It stays nearly flat, and the small movements carry information.

**Selection was predicted to narrow the spread between runs, and did not.** The spread across the ten kept snapshots was 7.0 points against 8.0 for the last snapshots. Selection raised every run. It did not make the runs alike. Some runs simply have a better best snapshot than others.

## What it costs

The rule needs validation flights: every snapshot has to be scored. Reapplying the rule with fewer validation forests shows how the gain depends on that budget.

![Left: ten runs under five ways of choosing a snapshot. Right: how much of the available gain the rule recovers as the number of validation forests per snapshot grows.](docs/figures/m10_rules.png)

| Validation forests per snapshot | Gain over the last snapshot | Share of the gap |
|---|---|---|
| 10 | +1.1 | 9% |
| 25 | +5.1 | 41% |
| 50 | +7.8 | 63% |
| 100 | +9.6 | 78% |
| 200 | +11.3 | 92% |

Fifty forests per snapshot already recovers most of the gain. Ten is not enough to tell snapshots apart. For scale, 200 forests is about fifteen minutes of simulated flight, against the half million steps of training that separate two snapshots.

## What it does not fix

Selecting for dense forest did nothing reliable for an unrelated failure. With the left five beams blocked, the kept snapshots averaged 52.5 percent against 40.9 for the last ones, a difference well inside its own margin of error. Run by run it went both ways: run 1400 went from 0 to 99.5 percent, and run 1100 from 97.5 to 2.0.

That matches milestone 8, where the policy chosen for dense forest was the worst of ten with a dead centre sensor. A validation set protects against the kind of failure it resembles. A different kind of failure needs its own validation set.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| C1: skill far outside the range drifts inside a run | Held | all 10 runs spanned more than 15 points, mean 37.0 |
| C2: the kept snapshot recovers at least half the gap to the best possible | Held | 92% |
| C3: the gain is more than twice its standard error | Held | +11.3, standard error 3.6 |
| C4: in-range validation recovers less than a quarter of the gap | Wrong | 74% |
| C5: selection narrows the spread across runs | Wrong | 7.0 against 8.0 |
| C6: near-range and far-range scores move together on separate forests | Held | +0.84 pooled, +0.82 inside runs |
| C7: no gain on an unrelated fault | Held | +11.6, standard error 17.3 |
| C8: the single best snapshot by validation is in the top fifth at 0.80 | Held | 86.0, eighth of 100 |

Six of eight held, and the two that had to hold for the method to count as supported both did. The point predictions were close on the baseline and too cautious on the gain: the last snapshots were predicted at 70 and scored 71.5, the kept snapshots at 78 and scored 82.8.

## Limits

- **Ten runs, one recipe, one task.** The claim is that this worked here, for the step from density 0.50 to 0.80.
- **The rule looks back.** It chooses after training has finished. It is not a rule for when to stop, and a version that has to decide as it goes has not been tested.
- **The validation condition was chosen with the test in mind.** Density 0.50 lies on the way to 0.80. In practice the hard part is knowing which nearby condition resembles the failure you fear. For the blocked beam, this one did not.
- **Selection does not explain the drift.** It works around it. Why a policy's skill outside its training range wanders is still not understood.
- **The gain depends on how lucky the baseline was.** Against the last snapshot it is 11 points here. Another batch could give more or less.

## What can be claimed now

- In ten independent training runs, keeping the snapshot with the best success at density 0.50 raised success at density 0.80 from 71.5 to 82.8 percent, on forests the choice never saw.
- That was 92 percent of the best possible, and the rule was never worse than keeping the last snapshot.
- Success just outside the training range and far outside it move together during training, with a rank correlation of +0.84 on separate forests.
- Within one training run, success in dense forest moved by a median of 13 points between snapshots half a million steps apart.
- Fifty validation forests per snapshot recover about two thirds of the gain.

## What cannot be claimed

- That this works for any failure. It did nothing reliable for the blocked-beam fault.
- That it removes the difference between runs. The spread between runs was unchanged.
- That it works as a stopping rule during training. It was tested as a choice made afterwards.
- That it carries to other recipes, tasks or real hardware.

## Questions to be ready for

- **What finally worked, in one sentence?** Saving snapshots during training and keeping the one that flew best in forest slightly denser than the training range, which raised success in much denser forest from 71.5 to 82.8 percent.
- **Why does validation have to sit outside the training range?** Because inside it nearly every snapshot scores 98 to 100 percent, so there is little to tell them apart. The differences only open up outside.
- **How do you know it is not an artefact?** Validation and test used separate forests, confirmed from the saved results. Shuffling the validation scores destroyed the effect in 20,000 out of 20,000 trials. And the baseline was, if anything, lucky.
- **Isn't this just early stopping?** It is the same idea, checkpoint selection on a validation set. What is specific here is the finding that in-distribution validation is too blunt, and that a set just outside the distribution tracks behaviour far outside it.
- **Which of your predictions were wrong?** Two. In-range validation helped more than predicted, because small dips inside the range coincide with collapses outside it. And selection did not narrow the spread between runs.
- **What does it not solve?** Failures of a different kind. The policy chosen for dense forest was no more reliable with a blocked sensor. Each kind of failure needs its own validation set.
- **What would you do next?** Either build a validation set for sensor faults and test whether the same method works there, or test the rule as a live stopping rule that decides during training.
