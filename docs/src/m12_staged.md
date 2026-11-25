# M12: A staged selection rule on new training runs

_forest-flight walkthrough, milestone 12. Milestone 11 ended with an idea it could not test: require a snapshot to pass the blocked-sensor check first, then pick the best dense-forest snapshot among those that pass. This milestone tests it on ten training runs that did not exist when the rule was written. Checkpoint selection itself repeated cleanly on the new runs. The staged rule did not deliver, and the reason is more interesting than the failure: in four runs of ten, training never produced a snapshot worth choosing._

## The question

Two results were standing after milestone 11. Keeping the snapshot that flies best just outside the training range gives a much better policy far outside it. And a validation set only protects against the kind of failure it contains, because the skills move independently while a policy trains.

That left a practical problem. Someone who wants a policy that is good in dense forest and also survives a blocked sensor cannot average the two scores, because milestone 11 showed that an averaged score gives up the dense-forest gain. The idea that came out of it was to treat the two differently. A blocked sensor is pass or fail: a policy either ignores the phantom obstacle or flies out of the area. So make it a gate. Throw away every snapshot that fails, then choose the best dense-forest snapshot from what is left.

On the old snapshots that looked promising. It was also invented on those snapshots, which is exactly the situation where a rule looks better than it is. So this milestone trained ten new runs and wrote eight predictions into `docs/prereg_m12.md` before any of them existed.

Three things changed from milestone 10. Each run saved twenty snapshots instead of ten, to give the gate more to choose from. A mirror-image fault was added, with the five rightmost beams blocked, because milestone 11 found that a lopsided validation set selects for a lopsided policy. And the validation set grew to match: 200 forests at density 0.50, plus 50 flights with each side blocked.

## Does checkpoint selection repeat?

Yes, and more strongly than the first time. This is the first independent repeat of the milestone 10 result, on runs with different seeds, a different number of snapshots and different forests.

| | Milestone 10 | New runs |
|---|---|---|
| Last snapshot, density 0.80 | 71.5 | 61.0 |
| Best snapshot at density 0.50 | 82.8 | 81.9 |
| Best possible | 83.8 | 85.2 |
| Gain | +11.3 | +20.9 |
| Share of the gap recovered | 92% | 86% |
| Runs where it was better, same, worse | 8, 2, 0 | 10, 0, 0 |

Success in percent on the test forests, mean of ten runs each.

The gain is 20.9 points with a standard error of 4.3. Part of that size is luck in the other direction: the last snapshot was a poor draw this time, at 61.0 against 64.8 for a typical mature snapshot. Against the typical snapshot the gain is still 17.1 points. As a check that nothing leaked, shuffling each run's validation scores among its snapshots gives 59.0 on average, and none of 20,000 shuffles reached the real figure.

Put the two sets of runs together and the picture is twenty runs, a mean gain of 16.1 points, better in eighteen, the same in two, worse in none. The left panel of the first figure below shows every one of them.

The drift that makes selection worth doing is also back. Inside a single run, mature snapshots span 45 points at density 0.80 on average, and more than 15 points in all ten runs. A policy's skill outside its training range is not a quantity that settles.

## Did the staged rule deliver?

No. Both predictions that the headline rested on failed.

| Rule | Density 0.80 | Left 5 blocked | Right 5 blocked | Runs coping with both |
|---|---|---|---|---|
| Last snapshot | 61.0 | 61.2 | 76.0 | 3 of 10 |
| Best at density 0.50 | 81.9 | 61.0 | 76.7 | 3 of 10 |
| Staged, left check only | 72.2 | 89.8 | 68.8 | 5 of 10 |
| Staged, both checks | 69.6 | 86.2 | 92.2 | 6 of 10 |
| Best possible, each alone | 85.2 | 91.8 | 96.3 | 6 of 10 |

The staged snapshot was predicted to cope with both blocked sensors in at least seven runs. It did in six. It was predicted to keep at least half of the dense-forest gain. It kept 41 percent: 8.6 points of 20.9. Against choosing for dense forest alone, the two checks cost 12.3 points at density 0.80.

So the rule bought real protection, from 61 and 77 percent with a blocked sensor to 86 and 92, and paid for it with most of the dense-forest advantage. By the reading fixed in advance, that is a rule that does not give one snapshot with both skills.

![Left: success at density 0.80 for the last snapshot and for the snapshot chosen on validation forests, in all twenty runs across two milestones. Right: what four rules keep in the ten new runs.](docs/figures/m12_rules.png)

## Why it failed: there was often nothing to choose

The scorecard says the rule fell short. The follow-up checks say where. They are exploratory and are recorded in `results/staged/posthoc.md`.

Look at the last row of the table above. A snapshot that copes with both blocked sensors exists in only six of the ten runs. The staged rule found one in six. It did not miss a single run where success was possible. The other four runs trained for 5.2 million steps, saved twenty snapshots each, and never once produced a policy that could handle both sides.

![Every snapshot of every new run on the test forests. Colour shows which blocked sensors the snapshot copes with. The number is its success at density 0.80. A black box marks the snapshot the staged rule kept and a red triangle the one that was best at density 0.50.](docs/figures/m12_grid.png)

Two facts explain the picture.

**Coping on the left and coping on the right are separate skills.** Of 130 mature snapshots, 42 percent cope with the left sensor blocked and 50 percent with the right. If the two had nothing to do with each other, 27.5 snapshots would cope with both. The count is 26. Inside single runs the correlation between them is +0.05. A policy that has learned to disbelieve a phantom obstacle on one side has learned nothing about the other.

**Each run settles into a habit.** Read the figure row by row. Run 2400 copes on the left in 8 mature snapshots and on the right in none. Run 2800 is the reverse: right in 7, left in none. Runs 2000 to 2200 lean right. Runs 2400, 2600 and 2700 lean left. If the 31 snapshots that cope with both were scattered across runs at random, a run with none would be rare, roughly one empty run in every three or four experiments of this size. Four empty runs did not occur once in 20,000 random scatterings. Which side a policy learns to distrust is largely decided by the run, which is the seed lottery from milestone 5 appearing again one level up.

This is the limit of selection stated plainly. Choosing among snapshots can only find what training produced. Dense-forest skill wanders up and down inside every run, so every run has good snapshots to find. Two-sided protection against a blocked sensor is something most runs either have or do not.

## Where it had something to choose from

Split the runs by whether anything passed both checks.

| Runs | Number | Density 0.80, best at 0.50 | Density 0.80, staged | Left blocked | Right blocked | Coping with both |
|---|---|---|---|---|---|---|
| Something passed | 6 | 81.4 | 76.6 | 98.1 | 98.3 | 6 of 6 |
| Nothing passed | 4 | 82.6 | 59.1 | 68.2 | 83.1 | 0 of 4 |

In the six runs where the gate had candidates, the rule did what it was designed to do. Every kept snapshot copes with both sides at 98 percent, and the price was 4.8 points at density 0.80. The 50-flight check was reliable: all 26 snapshots that passed both checks on validation forests coped with both on the test forests.

The damage is in the other four runs, and part of it is a design mistake of mine. The pre-registered fallback said: if nothing passes, keep the snapshot whose worse check score is highest. In run 2800 that was snapshot 2, saved 520,000 steps into training, which scores 11 percent in dense forest. The fallback looked only at the checks and never asked whether the policy could fly. Falling back on the best dense-forest snapshot instead would have given 79.0 at density 0.80 across the ten runs, against 69.6. That alternative was thought of after seeing the damage, so it is a lead and the pre-registered figure stands.

## One check or two

One prediction about the checks held, and it confirms the milestone 11 warning. The rule as first devised checked only the left side. Its snapshot copes with the left sensor blocked in nine runs and with the right in five, which is no better than a typical snapshot. Adding the right-side check raised that to seven. A check protects the side it tests.

On the two faults that no rule validated on, half the fan dead on either side, the staged snapshot was within noise of a typical snapshot: 2.4 points better on one and 2.2 worse on the other.

## Stopping early

The same snapshots were replayed in the order they were saved, to see what a rule that stops training would have kept. The pre-registered version waits for at least ten snapshots, a current choice that passes both checks, and six further snapshots that fail to replace it.

It cost nothing: the stopped rule kept the same snapshot as the full rule in every run. It also saved almost nothing. Training ended early in three runs and used 92 percent of the steps on average, against a bar of 90. The reason is the one above. In four runs nothing ever passed, so there was never permission to stop, and in two more the only passing snapshot was the last one.

The same patience rule applied to the plain density score behaves very differently. It stops early in nine of ten runs, uses 78 percent of the training, and keeps exactly the snapshot the full rule keeps in all ten. That was run after the results, so it is a lead. It also fits a pattern in the data: mean success at density 0.80 is 69.5 across snapshots 6 to 10 and 63.2 across snapshots 16 to 20. The second half of the training bought nothing in dense forest.

## One snapshot out of two hundred

A person who trains ten runs ships one policy, not ten. Applying each rule across all two hundred snapshots at once gives two different answers.

| Rule | Kept | Density 0.80 | Left blocked | Right blocked | Left half dead | Right half dead |
|---|---|---|---|---|---|---|
| Best at density 0.50 | run 2300, snapshot 12 | 87.0 | 25.0 | 92.5 | 96.5 | 90.0 |
| Staged, both checks | run 2900, snapshot 6 | 81.5 | 95.5 | 99.5 | 97.0 | 89.0 |

The first is the best dense-forest policy in the batch and fails three flights in four with its left sensor blocked. The second gives up 5.5 points in dense forest and has no weak condition among the five tested. This is one snapshot each, so it shows how the rule is meant to be used and proves nothing. It does suggest where the staged rule belongs: across runs, where there is always something that passes, and not inside a single run, where often there is not.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| P1: dense-forest skill drifts in the new runs | Held | spans over 15 points in 10 of 10 runs, mean 45.3 |
| P2: choosing by density 0.50 works again | Held | +20.9 of 24.2 points, standard error 4.3 |
| P3: choosing for dense forest alone does not protect against blocked sensors | Held | copes with both in 3 runs, same as the last snapshot |
| P4: the staged snapshot copes with both in at least 7 runs | Wrong | 6 of 10 |
| P5: the staged rule keeps at least half the dense-forest gain | Wrong | 41% |
| P6: a check on one side leaves the other side open | Held | right side: 5 runs against 7 |
| P7: no gain or loss on faults never validated on | Held | +2.4 and -2.2 points, both within noise |
| P8: stopping early costs little and saves at least 10% of training | Wrong | no cost, 8% saved |

Five of eight. "Checkpoint selection repeats on new runs" is supported. "A staged rule gives one snapshot that has both skills" is not.

## Limits

- **Ten runs.** Every comparison is a mean of ten paired differences. The split into six and four runs is smaller still.
- **One kind of pass or fail fault.** Blocked beams on two sides, at one forest density.
- **The explanation is exploratory.** That the two sides are separate skills and that runs settle into habits was found after the results. Both are large effects in this data and neither was predicted. One prediction, P6, was a guess that happened to point the same way.
- **The better fallbacks and the density stopping rule were devised afterwards.** Their figures are leads.
- **With twenty candidates, "best possible" is flattered by luck** more than in milestone 10, so the share of the gap recovered is not directly comparable.

## What can be claimed now

- Checkpoint selection on a validation set just outside the training range has now worked on twenty independent training runs across two experiments, with a mean gain of 16 points far outside the range and no run made worse.
- A pass or fail check before selection protects against the failure it checks, when a snapshot that passes exists. In those runs every kept snapshot coped with both blocked sensors, at a cost of about 5 points in dense forest.
- In four runs of ten, no snapshot out of twenty coped with both blocked sensors. Selection inside a run cannot supply a skill that the run never learned.
- Coping with a blocked sensor on one side says nothing about the other side.

## What cannot be claimed

- That the staged rule works as a way to get both skills from a single training run. It missed both of its bars.
- That stopping early saves meaningful training under the staged rule. It saved 8 percent.
- That choosing across runs solves the problem. One example looked good.
- That the reason some runs never learn one side is understood. It is measured and unexplained.

## Questions to be ready for

- **Your own rule failed. What did you learn?** That the rule was not the weak point. It found a snapshot coping with both sides in every run that had one. Four runs had none, so the next thing to fix is training, and no way of choosing afterwards will do it.
- **Why not just lower the bar or change the fallback?** Because the bars and the fallback were written before the runs existed. The fallback was badly designed, and the walkthrough says so and reports the pre-registered number. The better fallback is listed as something to test.
- **What is the strongest result here?** The repeat. A method that worked once on ten runs has now worked on twenty, with new seeds, twice as many snapshots and new forests, and the shuffle check shows the gain disappears when validation scores are scrambled.
- **Why are left and right separate skills?** Not known. The measurement is that they are statistically independent across snapshots and that a run tends to hold one or the other. A policy with no memory cannot tell a blocked beam from a real obstacle, so what it learns is closer to a habit about one side of its view than a general rule about sensor faults.
- **What would you do next?** Change what the policy can learn. Either train with blocked sensors on both sides so every run acquires the skill, or give the policy a way to see that a beam is unreliable. Selection then has something to choose from in every run.
- **How would you ship a policy today?** Train several runs, save snapshots, apply the gate and then the dense-forest score across all of them, and fly the result on forests it has never seen before trusting it.
