# M5: Ten seeds

_forest-flight walkthrough, milestone 5. What happens when the same training recipe is run ten times, why two runs were never enough, which earlier claims survived and which did not, and what the result means for trusting a learned controller._

## Why run the same thing ten times

Training a neural network involves chance: the starting weights, the order in which forests appear, the random exploration. The number that controls all of it is the seed. Change the seed and you get a different policy from the identical recipe.

Milestone 4 compared two seeds and found them 22.5 points apart in dense forest. Two runs can show that a difference exists. They cannot say how big the spread really is, because two points do not describe a distribution. Worse, any single comparison made with one or two runs might just be the luck of which seeds were drawn. Several of the milestone 4 conclusions rested on exactly that.

So this milestone trains ten policies, seeds 0 to 9, with nothing changed, and flies each one on the same 200 held-out forests under six conditions. The hypotheses were written down first in `docs/prereg_m5.md`. The whole run took 58 minutes on a laptop.

## The result in one picture

![Each dot is one of the ten policies. The line is their median and the square is the classical pilot. The unshaded column is inside the training conditions. Everything shaded is outside.](docs/figures/m5_census.png)

| Condition | Lowest seed | Median | Highest seed | Range | Classical pilot | Seeds above classical |
|---|---|---|---|---|---|---|
| Density 0.15 (in training range) | 98.0% | 99.0% | 100.0% | 2.0 | 97.0% | 10 of 10 |
| Density 0.30 | 95.5% | 97.2% | 99.0% | 3.5 | 91.0% | 10 of 10 |
| Density 0.50 | 77.5% | 92.8% | 97.5% | 20.0 | 66.5% | 10 of 10 |
| Density 0.80 | 38.5% | 68.5% | 89.5% | 51.0 | 25.0% | 10 of 10 |
| Left half of fan dead | 71.0% | 81.5% | 97.5% | 26.5 | 86.0% | 4 of 10 |
| Centre 5 beams dead | 71.0% | 79.0% | 91.5% | 20.5 | 80.0% | 4 of 10 |

For scale: each figure comes from 200 forests, so a single one is uncertain by a few points, at most about 7 near 50 percent. A range of 2 or 3.5 points is therefore mostly measurement noise. A range of 51 is not.

## What the ten seeds show

**Inside the training conditions the seeds are interchangeable.** All ten score between 98 and 100 percent. Nothing in that column distinguishes the best policy from the worst.

**Outside them the same ten policies fan out.** At four times the training density the best seed succeeds on 89.5 percent of forests and the worst on 38.5. These are the same recipe, the same data, the same code. The spread grows steadily with distance from the training range: 2, then 3.5, then 20, then 51 points.

**The advantage in dense forest is solid.** Every one of the ten policies beats the classical pilot at every density tested, including the worst seed at the hardest density. Across all ten seeds at density 0.80, there were 1,042 flights where the policy succeeded and the classical pilot failed on the same forest, against 142 the other way. This claim no longer depends on which seed was drawn.

**The advantage with dead sensors was luck.** Milestone 4 found both of its policies near 90 percent with the centre beams dead, against 80 for the classical pilot, and called it a promising lead. With ten seeds the median is 79 percent and only four of ten beat the classical pilot. The same holds for the half-fan fault. Forest by forest the two kinds of pilot are level: 289 against 305 with the centre beams dead, 215 against 255 with the left half dead. The earlier result was two favourable draws. This is exactly the error the census exists to catch, and it was caught in the project's own earlier write-up.

**Robustness is not one quantity.** The seeds that handle dense forest best are not the ones that handle a dead sensor best. The rank correlation between the two is +0.16, which is no relationship. Seed 8 is the best in dense forest and among the worst with the centre beams dead. There is no single "robust seed".

**No forest defeats every seed.** At density 0.80, where the typical policy fails about a third of the time, there was not one forest among the 200 that all ten policies failed. The failures belong to particular policies on particular forests, not to forests that are impossible. That is encouraging for the next milestone, because it means disagreement between policies carries information.

## How the predictions did

| Hypothesis | Verdict |
|---|---|
| H1: in range, all ten within 4 points | Held: range 2.0 |
| H2: spread grows with distance, at least 20 points at 0.80 | Held: 3.5, 20.0, 51.0 |
| H3: half-fan fault splits the seeds by 15 points or more | Held: 26.5 |
| H4: at least 9 of 10 beat classical at 0.50, all 10 at 0.80 | Held: 10 and 10 |
| H5: success at 0.30 does not predict success at 0.80 (correlation below 0.8) | Wrong: +0.83 |
| H6: dense-forest and sensor-fault robustness are unrelated | Held: +0.16 |

The point predictions for the mean were close for density (98, 96, 85 and 65 predicted against 99.1, 97.6, 90.9 and 70.0) and too optimistic for the faults (88 and 89 predicted against 84.0 and 79.2). The fault predictions were anchored on the two earlier seeds, which is the same mistake in a different place.

### The prediction that was wrong

H5 said that performance just outside the training range would not predict performance far outside it. The measured rank correlation between success at density 0.30 and at 0.80 is +0.83. Success at 0.15, inside the range, predicts nothing: +0.22.

If this holds, it is useful. It would mean a cheap test slightly beyond the training conditions can rank policies by how they will behave far beyond them, even though a test inside the conditions cannot.

It should be held loosely for three reasons. With ten seeds the uncertainty on a correlation is wide: a rough 95 percent interval runs from +0.42 to +0.96. The scores at 0.30 span only 3.5 points, which is close to their own measurement noise, so the ranking at 0.30 is partly noise. And the idea was not the hypothesis going in. It came out of a failed prediction, so it needs its own test on fresh seeds and fresh forests before it is used for anything.

## Seeds 0 and 1 did not reproduce

The pre-registration warned that retraining seeds 0 and 1 on a different machine would not reproduce the earlier policies, and it did not. At density 0.80 the earlier pair scored 76.0 and 53.5. The retrained pair scored 64.5 and 62.0. Floating-point arithmetic differs slightly between processors, and over millions of training steps those differences compound into a different policy. "Seed 0" is only reproducible on the same machine with the same software. This is one more reason to report distributions and not individual runs.

## What can be claimed now

- Inside its training conditions, the recipe reliably produces a policy at 98 percent or better.
- In forest denser than training, every policy from this recipe beat the classical pilot, but how well any one policy does is unpredictable from its in-range performance, with a 51 point spread at four times the density.
- With dead sensors, policies from this recipe are no better than the classical pilot on average, and vary widely.

## What cannot be claimed

- Anything about a single policy outside the training range without testing that policy there.
- That the spread is a property of reinforcement learning in general. It is a property of this recipe, which trains for far fewer steps than published flight policies. Under-training may be part of the cause and was not tested here.
- That performance near the range predicts performance far from it. That is a lead from one failed prediction and ten points.

## Questions to be ready for

- **Why are ten seeds necessary?** Because two seeds produced a conclusion about dead sensors that ten seeds overturned.
- **What is this phenomenon called?** Underspecification. The training conditions do not pin down behaviour outside them, so many different policies fit the training conditions equally well and differ elsewhere.
- **Why does it matter for flight software?** A team that validates a learned controller only under the conditions it trained in has learned nothing about which of these ten policies it is holding.
- **What did you get wrong?** The prediction that near-range performance would not predict far-range performance, and before that, reading a two-seed result as a property of the method.
- **What would you do next?** Wrap the policy in a monitor that detects when it is outside its competence and hands over to a fallback, and test whether training on a wider range of conditions closes the spread.
