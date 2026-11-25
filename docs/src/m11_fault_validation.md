# M11: A validation set for sensor faults

_forest-flight walkthrough, milestone 11. Milestone 10 found that keeping the snapshot which flies best just outside the training range gives a much better policy far outside it, and that this did nothing for a blocked sensor. This milestone puts sensor faults into the validation set and asks whether selection then works for faults, and how far the protection reaches. It works for the fault it contains and for almost nothing else._

## The question

Milestone 10 ended with a claim it had not tested: a validation set protects against the kind of failure it resembles. The evidence was one-sided. Choosing snapshots for dense forest helped in dense forest and did nothing for a blocked sensor. Nobody had tried the other direction.

This milestone does. No new training was needed. The hundred snapshots from milestone 10, ten runs of ten snapshots each, were flown again under sensor faults on two fresh sets of forests.

- **Validation forests:** each snapshot flown with the left half of the range fan dead, with the centre five beams dead, and with the left five beams blocked, meaning they report an obstacle that is not there.
- **Test forests:** the same three faults on different forests, plus two faults that no rule ever validates on: the centre beams freezing after one second, and the right half of the fan dead.

A rule keeps, for each run, the snapshot with the best score on some validation condition. The rules, the comparisons and the bars were fixed in `docs/prereg_m11.md` before any of this was flown.

## Does choosing by a fault work for that fault?

Yes, with a large difference in how much there is to gain.

| Fault | Last snapshot | Snapshot chosen by that fault | Best possible | Gain | Share of the gap |
|---|---|---|---|---|---|
| Left 5 beams blocked | 42.0 | 96.8 | 97.0 | +54.8 | 100% |
| Centre 5 beams dead | 76.8 | 80.9 | 82.6 | +4.1 | 71% |
| Left half of fan dead | 93.4 | 95.6 | 97.2 | +2.2 | 59% |

Success in percent on the test forests, mean of ten runs.

**The blocked beams are the dramatic case.** A snapshot either copes with a phantom obstacle or flies out of the area, and a run flips between the two as training goes on. The last snapshot copes in 4 of 10 runs. The chosen snapshot copes in 9, and in the tenth run it is that run's best snapshot, at 77.5 percent.

**The dead-beam faults gain a few points.** For the centre fault the gain is 4.1 points, nearly three times its standard error. For the left-half fault it is 2.2 points, which recovers more than half the gap and still falls short of the bar of twice its standard error. So by the definition written in advance, selection worked for two of the three faults, which is what was predicted.

One caution written into the pre-registration applies here. The blocked-beam scores of these same snapshots on other forests had already been seen, so that prediction was not blind. The dead-beam results were.

## Why the dead-beam gains are small

A prediction failed here, and it explains the table. Tolerance of dead beams was expected to drift during training the way dense-forest skill does. It barely does.

| Condition | How far a run's mature snapshots spread, on average |
|---|---|
| Density 0.80 | 37.0 points |
| Left 5 beams blocked | 85.8 points |
| Left half of fan dead | 14.5 points |
| Centre 5 beams dead | 9.2 points |
| Centre 5 beams frozen | 8.2 points |

Selection can only choose among what training produces. Dense-forest skill and blocked-beam behaviour swing widely from snapshot to snapshot, so there is a lot to choose from. Tolerance of dead or frozen beams is close to a fixed property of the recipe, so there is little. That fits milestone 9, where training on dead beams also failed to move it.

One of them does move in a steady direction. Success with the left half dead rose from 77 percent at the first snapshot to 93 at the last. That is why the last snapshot was already close to the best for that fault.

## How far does the protection reach?

This is the main result. The pre-registered comparison is against the last snapshot. The last snapshot happened to be a good draw on some conditions and a poor one on others, so the clearer picture comes from comparing each chosen snapshot with a typical snapshot from the same run. That comparison is exploratory and is recorded in `results/fault_validation/posthoc.md`.

![Rows are the validation condition a snapshot was chosen by. Columns are the condition it was tested on. Each number is how many points the chosen snapshot beats a typical snapshot from the same run. Colour shows how many standard errors that is.](docs/figures/m11_matrix.png)

Read along the diagonal first. Each rule clearly beats a typical snapshot on its own condition: 5.4 points for the left-half fault, 3.2 for the centre fault, 38.4 for the blocked beams, 17.3 for dense forest.

Now read off the diagonal. Almost everything is close to zero. A snapshot chosen for one condition is, on every other condition, about as good as a snapshot chosen at random.

By the pre-registered measure, choosing by a fault recovered 76 percent of the gap on that fault and minus 4 percent on the other faults. The prediction that protection is specific held with room to spare.

## The one place where choosing made things worse

One off-diagonal cell is clearly negative. Snapshots chosen for a dead left half were 6.3 points worse than typical with a dead right half.

![Left: each dot is one snapshot. Its position shows how it compares with its own run's average on the two mirror-image faults. Right: success in dense forest and with the blocked beams, under six ways of keeping one snapshot.](docs/figures/m11_tradeoffs.png)

The left panel shows why. Within a run, the snapshots that handle a dead left half better tend to handle a dead right half worse. The rank correlation between the two is about minus 0.46.

The likely reading is that a policy copes with losing one side by leaning on the other. Some snapshots favour the left, some the right, and whichever side a snapshot favours is the side it cannot afford to lose. This is a reasoned account of a pattern found after the fact. It has not been tested directly.

It is also a warning about validation sets. A set containing only left-side faults does not just fail to protect against right-side faults. It selects against them.

## Is any one snapshot good at everything?

The pre-registration included a rule that ranks snapshots on dense forest and all three faults together and keeps the best all-rounder. The prediction that it would keep at least half of each single-purpose gain was wrong.

| Snapshot kept | Density 0.80 | Left half dead | Centre 5 dead | Left 5 blocked |
|---|---|---|---|---|
| The last one | 71.5 | 93.4 | 76.8 | 42.0 |
| Best possible for that condition alone | 83.8 | 97.2 | 82.6 | 97.0 |
| The pre-registered all-round rule | 66.8 | 91.1 | 79.8 | 89.4 |
| Best all-rounder possible, chosen with the test forests | 71.8 | 92.2 | 80.5 | 89.1 |

The all-round rule fixed the blocked beams and lost the dense-forest gain entirely. The last row shows that this is not a failure of validation. Even choosing the best all-rounder with the test forests themselves gives 71.8 percent in dense forest, no better than the last snapshot.

The reason is in the figure above. These skills move independently during training. Inside a run, dense-forest success has almost no relationship with tolerance of any fault, with correlations between minus 0.15 and zero. With only ten snapshots per run, the one that is best in dense forest is rarely also among the best with a blocked sensor. Averaging ranks over four conditions, three of them faults, simply lets the faults outvote the forest.

A different way of combining them does better, and it has to be labelled for what it is. After seeing these results, a two-stage rule was tried: first discard every snapshot that fails the blocked-beam validation, then keep the best of the rest by the dense-forest validation. It gives 79.5 percent in dense forest and 88.2 with the blocked beams, close to the best any rule could do for those two together. It was devised after the results, so it is a lead for the next test. It is not a result.

## What it costs

| Validation forests per snapshot | Left 5 blocked | Centre 5 dead | Left half dead |
|---|---|---|---|
| 5 | +52.9 | +1.5 | +0.1 |
| 25 | +53.9 | +2.7 | +1.4 |
| 50 | +54.3 | +3.6 | +2.1 |
| 200 | +54.8 | +4.1 | +2.2 |

Gain over the last snapshot when the rule sees only that many validation forests.

The blocked-beam check is almost free. Five flights per snapshot are enough, because the behaviour is all or nothing. The dead-beam checks need fifty or more to find gains of a few points.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| S1: tolerance of dead beams drifts during a run | Wrong | spans of 14.5 and 9.2 points, against 37 for dense forest |
| S2: choosing by a fault works for that fault, for at least two of three | Held | centre dead and blocked beams |
| S3: validation tracks test for the same fault | Held | +0.94, +0.81 and +0.97 |
| S4: choosing by one fault helps another less than half as much | Held | 76% of the gap on its own fault, -4% on others |
| S5: weaker still on faults never validated on | Held, weakly | 33% against 26% |
| S6: choosing for dense forest does not help with faults | Held | no gain on any of the three |
| S7: one all-round rule keeps half of each single-purpose gain | Wrong | kept it on two of four targets |
| S8: dense-forest skill and fault tolerance are unrelated in a run | Held | -0.12 |

Six of eight held. Both statements the milestone set out to test are supported: a fault validation set works for the fault it contains, and it protects mainly against what it resembles.

## Limits

- **The same hundred snapshots as milestone 10.** This is a new question asked of them. It is not a second, independent demonstration.
- **The blocked-beam prediction was not blind.** Those snapshots' blocked-beam scores on other forests were already known.
- **The clearest table is exploratory.** The comparison with a typical snapshot was added after the results, because the last snapshot turned out to be an uneven baseline. The pre-registered comparison points the same way.
- **Five faults, all in the forward beams, all at one forest density.**
- **Ten snapshots per run.** Whether a snapshot good at everything exists may depend on how many are saved.
- **The mirror-fault trade-off and the two-stage rule are leads.** Neither was predicted.

## What can be claimed now

- Choosing a snapshot with a blocked-sensor validation set raised success with a blocked sensor from 42 to 97 percent, on forests the choice never saw.
- The same method gained 4 points for one dead-beam fault and 2 for another, because tolerance of dead beams barely changes during training.
- Protection is specific. A snapshot chosen for one condition was about as good as a random snapshot on every other.
- Dense-forest skill and sensor-fault tolerance move independently during training.
- A single rule that averages over conditions gave up the dense-forest gain entirely.

## What cannot be claimed

- That one validation set makes a policy robust. Each kind of failure needed its own.
- That a snapshot good at everything exists and merely has to be found. With ten snapshots per run it usually did not.
- That the two-stage rule works. It was devised after seeing the data.
- That policies trade left-side tolerance for right-side tolerance. The pattern is clear in these runs and its cause is untested.

## Questions to be ready for

- **What does this add to milestone 10?** It tests the other direction. Choosing for dense forest did nothing for faults, and choosing for a fault does nothing for dense forest or for other faults. Selection is specific to what the validation set contains.
- **Why did selection gain 55 points on one fault and 2 on another?** Selection chooses among what training produces. Blocked-beam behaviour flips between coping and failing from snapshot to snapshot, so there is a great deal to choose from. Dead-beam tolerance hardly moves.
- **Can you get one policy that is good at everything?** Not with a rule that averages across conditions, in this test. The skills are independent, so the best snapshot for one is rarely the best for another. Requiring a pass on one condition and then optimising the other looked promising, and that still has to be tested properly.
- **What surprised you?** Two things. Dead-beam tolerance does not drift, so it is closer to a property of the training recipe than of the snapshot. And snapshots that tolerate losing the left side tolerate losing the right side worse.
- **What does that mean for building a validation set?** Cover both sides of anything that has a mirror image, and expect to need a separate check for each kind of failure you care about. A lopsided validation set selects for a lopsided policy.
- **How much of this was planned?** The eight predictions and both headline statements. The comparison with a typical snapshot, the mirror-fault pattern and the two-stage rule came afterwards and are labelled exploratory.
