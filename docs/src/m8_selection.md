# M8: Picking a policy with a cheap test

_forest-flight walkthrough, milestone 8. If one training recipe produces good and bad policies that look identical in training, can a small test just outside the training range tell them apart? Ten new policies, a rule fixed in advance, and a result that misses its own bar by 1.2 points while pointing in the predicted direction._

## The idea being tested

Milestone 5 found the seed lottery: ten policies from one recipe, interchangeable inside the training conditions, up to 51 points apart in dense forest. Milestone 7 tried to remove the lottery at run time and failed twice.

The cheapest remaining answer is selection. Train several policies, fly each on a small test that is a little harder than training, and keep the winner. This works only if a policy's score just outside the training range ranks it the way its far-range performance would. That idea first appeared as a failed prediction in milestone 5. On the ten census policies it looked very good, but those are the policies the idea was read off, so they could not test it.

This milestone trains ten policies nobody has seen, seeds 10 to 19, and tests the idea on them. The rule and the bar for success were written in `docs/prereg_m8.md` before any of them was trained.

## The setup

Each new policy flew two separate sets of forests. The selection forests are the cheap test: 200 forests each at density 0.15, which is inside the training range, at 0.30, and at 0.50. The test forests are the real exam: 200 forests at density 0.80, plus two sensor faults. The two sets share no forests, so a policy cannot look good on both by happening to suit particular terrain.

The rule: pick the policy with the highest selection score at density 0.50. Nothing from the test forests enters the choice.

## What happened

| Policy | Selection at 0.15 | Selection at 0.50 | Test at 0.80 | Test, left half dead | Test, centre beams dead |
|---|---|---|---|---|---|
| 10 | 99.5 | 89.0 | 76.5 | 77.0 | 84.5 |
| 11 | 99.5 | 95.5 | 80.5 | 85.5 | 76.0 |
| 12 | 100.0 | 92.0 | 77.0 | 98.0 | 90.0 |
| 13 | 98.0 | 84.5 | 81.5 | 98.0 | 87.5 |
| 14 | 100.0 | 94.5 | 84.5 | 93.0 | 78.0 |
| 15 | 100.0 | 92.0 | 58.5 | 99.0 | 88.0 |
| 16 | 99.5 | 85.0 | 58.5 | 99.5 | 85.5 |
| 17 | 99.0 | 79.0 | 52.0 | 88.5 | 88.0 |
| **18** (picked) | 100.0 | 96.0 | 83.5 | 83.5 | 75.5 |
| 19 | 100.0 | 87.5 | 68.0 | 90.5 | 85.5 |

The rule picked policy 18. At density 0.80 it scored 83.5 percent, second best of the ten and one point behind the best. A policy chosen at random would average 72.0.

![Each blue dot is one new policy. Left: its score inside the training range tells you nothing about dense forest. Right: its score at density 0.50 does, imperfectly. The hollow dots are the earlier ten policies, shown for comparison only.](docs/figures/m8_selection.png)

## The verdict, by the rule set in advance

The pre-registration said the method counts as supported only if three predictions all hold.

| Prediction | Verdict | Measured |
|---|---|---|
| P1: the pick is among the best three at 0.80, and at least 8 points above the median | Wrong | second of ten, but 6.8 above the median |
| P2: the top three by selection beat the other seven by at least 10 points | Held | 82.8 against 67.4, a gap of 15.4 |
| P3: the selection score and the 0.80 score rank the policies alike, correlation at least +0.60 | Held | +0.62 |
| P4: a test inside the training range cannot select | Held | five policies tied at 100%, correlation +0.23 |
| P5: the 0.50 test beats the 0.30 test | Held | +0.62 against +0.52 |
| P6: selecting for dense forest says nothing about sensor faults | Held | correlations of -0.32 and -0.60 |
| P7: the lottery repeats on new seeds | Held | 52.0 to 84.5 at density 0.80 |

Six of seven held. P1 did not, so by the rule written beforehand **the method is not supported**. That verdict stands. The rest of this document explains what the numbers show, and none of it changes the verdict.

## Why P1 failed, and what it teaches

P1 had two parts. The pick had to be among the best three, and it was second. It also had to beat the median by 8 points, and it beat it by 6.8.

Look at why. In this batch the best policy of all ten was only 7.7 points above the median. No policy could have passed. The 8 point bar came from the earlier ten, where the best policy sat 17.8 points above the median. The new batch simply had a stronger middle: its median was 76.8 against 70.2.

The lesson is about how to write a prediction. A bar in absolute points quietly assumes the spread of results you have not seen yet. A bar that travels with the data would have been better: where the pick places, or how much of the gap between the median and the best it captures. Here that share was 87 percent. That is a better-designed measure, and it was thought of after the result, so it does not count. It goes into the next pre-registration.

## What the ranking actually did

Leaving the verdict aside, here is how well the cheap test worked.

**It was right about the top.** The three policies with the highest selection scores, 18, 11 and 14, all scored above 80 percent in dense forest. Two of them were the best two.

**It was right about the bottom, mostly.** Policy 17 had the lowest selection score and the lowest test score. Policy 16 was near the bottom of both.

**It made two clear mistakes.** Policy 15 tied for fourth on the selection test and then scored 58.5 percent in dense forest, tied for second worst. Policy 13 ranked ninth on the selection test and was third best in dense forest. Anyone using the rule to throw away the bottom half would have thrown away a good policy and kept a bad one.

**The evidence is thin.** The rank correlation is +0.62 and the bar was +0.60. A shuffled ranking of ten policies does that well about 3 percent of the time. Resampling the ten policies gives a range for the correlation from about zero to one. Ten points cannot say more than "probably a real relationship, of unknown strength".

Pooling all twenty policies gives +0.75. That figure is exploratory: the first ten are where the idea came from, and they flew different forests.

## Two things that held firmly

**A test inside the training range is useless for this.** Five of the ten policies scored a perfect 100 percent at density 0.15. Those five averaged 74.3 percent in dense forest, slightly below the median of the whole group. They include policy 15, one of the worst. This is the milestone 5 finding again on new policies: in-range performance does not distinguish them.

**The lottery is real.** Ten fresh policies again spread widely in dense forest, from 52.0 to 84.5 percent. The spread was 32.5 points this time against 51 in the census, with no policy as bad as the census's worst.

## The catch: sensor faults

The pre-registration predicted that selecting for dense forest would say nothing about sensor faults. That held, and the detail is worse than "nothing".

The policy the rule picked, policy 18, was the worst of the ten with the centre beams dead and the second worst with the left half of the fan dead. Across the ten, the policies that scored higher on the selection test tended to score lower with the centre beams dead, with a correlation of -0.60.

That negative relationship should be held loosely. With ten policies it would arise by chance about 7 percent of the time, it is one of several correlations examined, and on the earlier ten the same relationship was weakly positive. Pooled over twenty it is -0.29. It is a lead, and what it would mean if real is that the skill of threading dense forest and the skill of flying with part of the sensor missing pull against each other in this recipe.

What is not in doubt is the practical point. A test at density 0.50 selects for one kind of robustness. It gave no protection against the other kind, and in this batch the winner on one was the loser on the other.

## Where the predictions were off

The point predictions were mixed. The pick was predicted at 80 percent and scored 83.5. The correlation was predicted at +0.75 and came in at +0.62, which is the shrinkage you expect when an idea is tested on data it did not come from. The median at density 0.80 was predicted at 69 and was 76.8.

## What can be claimed now

- On ten new policies, a 200-forest test at density 0.50 picked the second best policy for density 0.80, one point behind the best and 11.5 points above the average of the ten.
- The three policies it ranked highest were all above 80 percent in dense forest, and beat the other seven by 15.4 points on average.
- The test fixed in advance for calling the method supported was not met, because the pick's margin over the median was 6.8 points against a bar of 8.
- A test inside the training range cannot tell these policies apart.
- Selecting for dense forest does not select for robustness to dead sensors.

## What cannot be claimed

- That the selection method works. The rule written beforehand says not supported, and the honest summary is "promising and unproven on ten policies".
- That it reliably avoids bad policies. One of the three worst tied for fourth on it.
- That dense-forest skill trades off against fault tolerance. That is one sample of ten, contradicted in direction by the earlier ten.
- Anything beyond this recipe, this task, and the step from density 0.50 to 0.80.
- That selection is cheap in general. It cost ten training runs to ship one policy. Here that is an hour on a laptop.

## Questions to be ready for

- **Did the method work?** By the bar set in advance, no, by 1.2 points on one of three conditions. In practice the pick was second best of ten. Both statements are true and the first one is the verdict.
- **Why not call it a success, since the pick was nearly the best?** Because the rule for success was fixed before the data existed so that it could not be adjusted afterwards. A near miss that gets reclassified as a hit is how unreliable results are made.
- **Was the bar badly designed?** Yes. It was set in absolute points using an earlier batch, and in this batch no policy could have cleared it. A relative bar would have been better. That is a lesson for the next test and not a reason to rescore this one.
- **How confident are you in the +0.62?** Not very. With ten policies the plausible range runs from about zero to one. It would take more policies to pin down.
- **What is the most useful thing this milestone showed?** That one robustness test is not enough. The policy that won on dense forest was the worst with a dead centre sensor. A selection process needs a test for each kind of failure it cares about.
- **So what would you actually do about the seed lottery?** Fix it where it starts, in training. Selection helps for the condition you test and nothing else, and run-time fixes did not help at all.
