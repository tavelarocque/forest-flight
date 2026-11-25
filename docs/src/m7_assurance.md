# M7: Two fixes that did not work

_forest-flight walkthrough, milestone 7. Two ways of making a learned pilot trustworthy at run time, without retraining it: a safety monitor that brakes, and flying ten policies as one. Neither improved on a typical single policy. This is what was tried, what the numbers say, why each idea failed, and one result that looked like a success until it was checked._

## The problem being attacked

Milestone 5 trained the same recipe ten times. Inside the training conditions the ten policies were interchangeable. In forest four times denser they spread from 38.5 to 89.5 percent, and nothing measured inside the training conditions said which policy would land where. Shipping one training run is buying a lottery ticket.

Retraining is the slow answer. This milestone asks for a fast one: take the ten policies exactly as they are and wrap something around them at run time. Aviation has a name for this pattern, run-time assurance. The part you cannot fully verify is called the complex function. A simple, checkable safety monitor watches it, and a recovery function takes over when the monitor objects. Two versions were built.

## Fix one: a monitor that brakes

The monitor reads the same range beams as the policy, looks along the direction the vehicle is actually moving, and compares the clear distance ahead with the distance needed to stop. When stopping is about to become impossible it takes control, brakes to a near stop with the classical controller from milestone 1, then hands control back.

It was tuned on training forests only, with three of the ten policies. Six settings were tried. Every one of them lowered success.

| Corridor width | Safety margin | Success at density 0.15 | Success at density 0.50 |
|---|---|---|---|
| no monitor | | 100.0% | 91.3% |
| 0.15 m | 0.10 m | 97.3% | 75.3% |
| 0.15 m | 0.30 m | 98.3% | 85.0% |
| 0.25 m | 0.10 m | 96.0% | 65.7% |
| 0.25 m | 0.30 m | 98.0% | 78.0% |
| 0.10 m | 0.00 m | 98.0% | 85.7% |
| 0.10 m | 0.10 m | 97.7% | 83.3% |

One cell was taken apart flight by flight. The monitor rescued 4 flights that would have failed and broke 18 that would have succeeded, 14 of them by crashing during or just after the braking manoeuvre.

The reason is worth understanding, because it is general. The policy's whole skill is passing close to trunks at speed. To a monitor that reasons "obstacle ahead inside stopping distance", a skilful near pass and an imminent crash look the same. So it interrupts good flights. And the recovery is not free: a hard stop in the middle of a dense forest leaves the vehicle slow, tilted and close to a trunk, and then hands it back to a policy that was never trained to start from that state. The monitor assumed that stopping is safe. In a forest, stopping is a manoeuvre with its own failure rate.

The rule set in advance was to carry the monitor forward only if some setting cost at most one point inside the training range. None did, so it was dropped before the held-out test. That decision is recorded in `docs/prereg_m7.md`, written before any ensemble flew.

## Fix two: fly all ten at once

The second idea came straight from milestone 5, which found that at the hardest density no forest defeated all ten policies. If the failures belong to particular policies on particular forests, combining the policies should cancel them out.

Two ways of combining were tested. The mean ensemble asks all ten policies for an action at every step and flies the average. The medoid ensemble flies the single action that is closest to all the others, so it never flies an action that no member proposed. Everything was flown on 200 fresh forests per condition that no earlier milestone had touched, with each of the ten policies flown alone on the same forests for comparison.

![Each dot is one policy flying alone. The line is their median. The diamond and triangle are the two ways of flying all ten together.](docs/figures/m7_ensemble.png)

| Condition | Worst member | Median member | Best member | Mean ensemble | Medoid ensemble |
|---|---|---|---|---|---|
| Density 0.15 (in training range) | 98.0% | 100.0% | 100.0% | 97.5% | 99.5% |
| Density 0.30 | 97.0% | 98.0% | 99.5% | 97.5% | 97.5% |
| Density 0.50 | 71.0% | 91.8% | 98.5% | 90.5% | 94.5% |
| Density 0.80 | 36.0% | 70.2% | 88.0% | 64.5% | 70.5% |
| Left half of fan dead | 70.0% | 84.2% | 98.5% | 85.0% | 89.0% |
| Centre 5 beams dead | 72.5% | 79.2% | 90.0% | 78.0% | 76.0% |

Each figure is from 200 forests, so a single number carries an uncertainty of a few points, up to about 7 near the middle of the scale.

**Averaging made things slightly worse.** The mean ensemble was below the median member in five of six conditions and never clearly above it. Inside the training range it was worse than every one of its ten members: it crashed 5 times in 200 flights, where the members alone crashed 6 times in 2,000.

**The medoid matched a typical member.** It sat at or a little above the median in dense forest and with half the fan dead, and a little below it near the training range and with the centre beams dead. It beat five of the ten members at density 0.80.

**Neither came near the best member.** At density 0.80 the best single policy scored 88.0 percent. The ensembles scored 64.5 and 70.5.

So what an ensemble buys is narrow. It removes the worst draw. Nobody who flies the ensemble gets the 36 percent policy. They get roughly the median one, at ten times the inference cost. That is insurance against bad luck, not an improvement.

## Why averaging actions does not average outcomes

Here is the number that explains the result. At density 0.80, a majority of the ten members succeeded alone on 92.5 percent of the forests. If the ensemble behaved like a vote on outcomes it would score about that. It scored 64.5. Even on the 88 forests where at least eight of ten members succeeded alone, the mean ensemble succeeded on only 75 percent.

The mistake in the reasoning is treating a flight as one decision. A flight is about 220 decisions in a row, each made from wherever the previous ones left the vehicle. A member succeeds on a forest because of its own line through the trees: it commits to a gap early and everything after follows from that. The ensemble does not fly any member's line. At every step it asks each member "what would you do from here", where "here" is a place most of them would never have put themselves. Ten good pilots each asked for one stick input at a time do not add up to a good pilot.

Averaging has a second problem on top. If four members want to pass a trunk on the left and six on the right, the average is close to straight ahead, into the trunk. The medoid avoids that, which is probably why it did better in four of six conditions. The head-to-head evidence is thin though: at density 0.80 there were 29 forests where only the medoid succeeded and 17 where only the mean did. That leans one way without settling it.

The milestone 5 finding, that no forest defeats every policy, held again here: on these fresh forests there was still not one that all ten failed. The finding was right. The inference drawn from it was wrong. It says that some policy can fly each forest. It does not say that a blend of policies can.

## The result that looked like a success

The pre-registration included one more prediction. If the ten members disagree about what to do, perhaps that disagreement is a warning. The measure was the spread of the ten actions, averaged over each flight, and the test was whether failed flights score higher than successful ones. The scale is called AUC: 0.5 means the measure is a coin flip, 1.0 means it separates failures perfectly. The prediction was at least 0.60 at density 0.80.

It came back at 0.94, and between 0.90 and 0.99 in every condition. That is far too good, and a result that is far too good is a reason to look for the flaw before believing it.

![Left: disagreement in the last two seconds of flights at density 0.80. Right: how well disagreement separates failures when averaged over the whole flight, and when only the first second of each flight is used.](docs/figures/m7_disagreement.png)

The flaw is in the measure. A successful flight ends in open air at the goal, where all ten members agree, and that calm stretch pulls its average down. A failed flight ends at the crash, so it has no calm stretch, and its last half second, where the members scatter, pulls its average up. The left panel shows both effects. Up to about one second before the end, the two kinds of flight are indistinguishable. The average was not predicting the crash. It was recording it.

A fair version uses only the first second of every flight, the same stretch for all of them. On that measure the separation is between 0.42 and 0.56 across the six conditions: a coin flip. Early disagreement says nothing about how a flight will end.

This check was added after the results, so it is exploratory and labelled that way in `results/assurance/posthoc.md`. It overturns a prediction that held as written. The pre-registration protects against moving the goalposts after a miss. It does not protect against a badly chosen goalpost, and only reading the result sceptically caught this one.

One thing survives. In the last half second before a crash, disagreement does rise sharply, from about 0.18 to about 0.25. Whether that is usable as a last-moment alarm is untested: half a second at 2.5 metres per second is a little over a metre, and the brake monitor already showed that an emergency stop in a forest is not automatically safe.

## How the predictions did

| Prediction | Verdict |
|---|---|
| E1: mean ensemble at or above the median member at 0.50 and 0.80, with 78% at 0.80 | Wrong: 90.5 against 91.8, and 64.5 against 70.2 |
| E2: mean ensemble at least 3 points below the best member at 0.80 | Held: 64.5 against 88.0 |
| E3: ensembling costs nothing in range (within 1.5 points at 0.15 and 0.30) | Wrong at 0.15: 97.5 against 100.0. Held at 0.30 |
| E4: beats the median by 5 with half the fan dead, within 5 with the centre dead | Wrong on the first: +0.8. Held on the second: 1.2 below |
| E5: mean and medoid within 5 points everywhere | Wrong at 0.80, where the medoid led by 6.0. Held elsewhere |
| E6: disagreement rises with density, is higher under faults, and predicts failure | Rose with density as predicted. Lower, not higher, with half the fan dead. The failure prediction held on paper and was an artefact |

One prediction of six held cleanly, and it was the pessimistic one. Counting everything tried in this milestone: six monitor settings, two ensemble types, and one follow-up analysis.

## A free replication

Flying the ten policies alone on fresh forests repeated the milestone 5 measurement on new terrain. The ranking of the ten policies at density 0.80 matched the earlier one closely, with a rank correlation of +0.92, and no policy moved by more than 6 points. So the gap between a 36 percent policy and an 88 percent policy is a stable property of those policies. It is not an accident of which forests were drawn.

## What can be claimed now

- A brake-and-hand-back safety monitor lowered success in every setting tried, on training forests with three policies. The recovery manoeuvre caused more crashes than it prevented.
- Combining ten policies at run time gives roughly the performance of a typical member. It removes the risk of drawing the worst policy and does not approach the best.
- Averaging actions is worse than flying the most central action inside the training range, and probably worse elsewhere.
- Disagreement between members, measured early in a flight, does not predict whether the flight will fail.

## What cannot be claimed

- That run-time assurance does not work. One simple monitor and two simple ensembles were tested. A monitor that steers instead of stopping, or a policy trained to recover from a stop, was not.
- That the monitor fails on held-out forests. It was rejected at the tuning stage and never flown there.
- That disagreement is useless. The rise in the last half second is real and untested as an alarm.
- Anything about ensembles of policies from different recipes. These ten differ only in their seed.
- The cost of flying ten networks on a small processor. Ten times 16 microseconds is arithmetic from a laptop measurement, not a measurement.

## Questions to be ready for

- **Why did the safety monitor make the vehicle less safe?** It treated stopping as a safe state. In a dense forest a hard stop is a risky manoeuvre, and the policy was never trained to resume from one. A monitor is only as good as its recovery function.
- **Why is an ensemble not better than its members, when it usually is in machine learning?** Ensembles help when errors are independent and the output is a single prediction. A flight is a chain of decisions where each depends on the last, so the ensemble flies a path that none of its members would have chosen.
- **What is the difference between the mean and the medoid?** The mean can produce an action nobody proposed, such as flying straight when half want left and half want right. The medoid always flies some member's actual choice.
- **How did you catch the disagreement artefact?** The score was implausibly high, so the same question was asked using only the first second of each flight. The signal vanished. Failed flights were being scored partly on the crash itself.
- **Was the follow-up check pre-registered?** No, and it is labelled exploratory. It makes the result weaker, which is the direction in which an unplanned check is least suspect.
- **So how would you deal with the seed lottery?** Not at run time, on this evidence. The live options are fixing it in training, or training several policies and choosing between them with a test just outside the training range, which milestone 5 suggested can rank them.
