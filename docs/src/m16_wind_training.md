# M16: Training with wind, and a wider range of motor lag

_forest-flight walkthrough, milestone 16. Wind was the effect that cost the finished policies most in dense forest, and nothing had been trained against it. This milestone puts wind into training, and separately widens the range of motor lag trained on. The main prediction failed: wind training on its own won back 17% of what a 10% wind costs, where I had set the bar at half. The wider lag range did what it was meant to and more, and the two together give the best policy so far for a simulator with both lag and wind: 63% of dense-forest flights in wind, against 52% before. Six of eight predictions held, and the one that mattered most is among the two that failed._

## The question

Two things were left open after milestone 15, both on the vehicle as it is simulated now, with its fan of 21 forward beams.

The first is wind. Milestone 14 flew the finished policies in a steady push with gusts on top, and a push of 10% of the vehicle's weight took 20 points off the dense-forest result. That was more than motor lag cost at the strength tested then. No policy in this project had ever trained in moving air.

The second is the edge of the lag range. The milestone 15 policy trained on motor time constants between 30 and 90 ms and flew well at 70. At 110 ms it fell from 76% to 51%. I had predicted a fall of no more than 15 points and was wrong.

A model of the range deck the real vehicle carries is deliberately left for later. There is no hardware to fly for now, and nothing learned here is lost when that model is added.

## What was changed

Three groups of ten runs, each with 2.6 million training steps and ten snapshots. All three train with blocked beams, with motor lag, and with the policy shown its last eight commands. They differ in one thing at a time.

- **No wind in training.** The ten lag-and-history runs of milestone 15, reused as they are.
- **Wind in training.** The same recipe, and every training flight has a wind drawn between 0 and 15% of the vehicle's weight, from a direction drawn for that flight, with gusts half the size of the steady part.
- **Wind and a wider lag range.** The same as the second group, with the motor time constant drawn between 30 and 130 ms instead of 30 and 90.

Every test flight has 70 ms of motor lag unless stated. The snapshot kept from each run was chosen on validation forests flown with wind at 10%, by the same rule for all three groups, so the group trained without wind also had the benefit of being chosen for it. Everything was then tested on a separate set of new forests.

One thing to hold on to throughout: the wind strengths are sizes I chose. I found no measurement of wind on a vehicle this small to calibrate them against. A push of 10% of weight is about 0.026 newtons on a 27 gram vehicle.

## In wind

| Trained with | Dense forest, wind 10% | Dense forest, calm | Sparse forest, wind 10% | Dense forest, wind 20% | Dense forest, calm, 110 ms |
|---|---|---|---|---|---|
| No wind | 51.9 | 74.8 | 97.8 | 18.8 | 46.0 |
| Wind | 55.8 | 69.4 | 98.4 | 34.8 | 52.1 |
| Wind and a wider lag range | 62.9 | 73.8 | 98.4 | 38.8 | 66.5 |

Success in percent on the test forests, the snapshot chosen from each run, mean of ten runs. Dense forest is density 0.80, sparse is 0.15.

![Left: the snapshot chosen from each run, in five conditions, with standard errors over ten runs. Right: success at density 0.80 for every snapshot during training, in wind (solid) and in calm air (dashed).](docs/figures/m16_wind.png)

**Wind costs what milestone 14 said it would.** The group trained without wind completes 74.8% of dense-forest flights in calm air and 51.9% in a 10% wind, a loss of 22.9 points. Adding lag to the simulator did not make wind any cheaper.

**Wind training alone barely moved the 10% result.** The second group scores 55.8% in that wind, 3.9 points better, with a standard error of 3.2. Dealing the twenty runs into two random groups gives a gap that large about a quarter of the time. That is no evidence of a gain. I had predicted that wind training would win back at least half of the 22.9 points, and it won back 17%.

The number that looks better is misleading on its own. Inside the second group, wind costs only 13.6 points, down from 22.9. But most of that narrowing comes from the wrong side: the group is 5.3 points worse in calm air and 3.9 better in wind. It did not so much learn to fly in wind as give up some of what it could do without it. The calm-air loss also crossed the bar of 5 points I had set, by 0.3, so that prediction failed too.

**Further out, wind training clearly helps.** With wind at 20%, past anything trained on, the second group completes 34.8% of flights against 18.8%. That is a gap of 16.0 points with a standard error of 2.5, and not one random deal in 20,000 reached it. Both numbers are poor. A vehicle that crashes two flights in three is not coping with that wind. But the direction is not in doubt.

**The wider lag range did better than the bar set for it, and helped in wind as well.** At 110 ms the third group loses 7.4 points from its own score at 70 ms, where the milestone 15 policy lost 25. It completes 66.5% of flights there against 46.0% for the first group, a gap random deals reach 74 times in 20,000. The part I did not predict is the first column. The third group scores 62.9% in the 10% wind, 11.0 points above the group trained without wind, a gap random deals reach 136 times in 20,000. And it gives up nothing in calm air: 73.8% against 74.8%.

I had expected the wider range to cost a little everywhere, on the reasoning that one small network was being asked to cover more. It cost nothing that I can measure.

## What I can and cannot say about why

Two questions follow from that table, and this milestone answers neither. Both explanations below are untested.

Why did wind training do so little at 10%? The right panel of the figure offers one reading. In calm air the group trained without wind has levelled off by the seventh snapshot, at about 69%. The two groups trained with wind are well behind it through the middle of training, 42% and 44% against 62% at the sixth snapshot, and are still climbing at the tenth. Wind makes the task harder to learn, and at this budget those runs were not finished. If that is right, some of the missing gain is simply training time. The other reading is the one I gave before the run: the policy has no memory, so in a single reading it cannot tell a steady push from its own momentum, and there may be a limit to how well it can lean into a wind it cannot estimate. The two readings call for different experiments, longer training for the first and a short history of the policy's own velocity for the second.

Why did a wider lag range help in wind? I do not know. It may be that practising on a wider spread of sluggish motors produces a more careful flier in general. It may also be partly chance: the third group beats the second by 7.1 points in the 10% wind, and random deals produce a gap that size about one time in ten. What is solid is the comparison of both wind-trained groups against the group trained without wind. Taken together, the twenty wind-trained runs score 7.5 points higher in the 10% wind, a gap random deals reach 538 times in 20,000.

## What choosing the snapshot did this time

In milestone 15, choosing the snapshot with lag in the validation set did half the work before any retraining. I checked whether the same happened with wind. It did not.

The first group's runs are the ones milestone 15 chose from with no wind in validation. Scored on this milestone's test forests, the snapshots milestone 15 kept complete 51.5% of dense-forest flights in the 10% wind. The snapshots chosen here, with wind in validation, complete 51.9%. The rule kept the same snapshot in seven runs of ten. Tolerance of lag wandered between snapshots, so there was something for selection to find. Tolerance of wind, among policies that never trained in it, does not vary enough to select on.

Selection still pays in the ordinary way. In each group the chosen snapshot beats the last one in wind, by 5.8, 5.0 and 3.8 points. And it is close to its ceiling: picking each run's best snapshot with hindsight on the test forests would give 53.0%, 59.5% and 63.6%, within about a point of what the rule got for the first and third groups and four for the second. Whatever is holding the wind result down, it is not the choice of snapshot.

## How flights end

Wind does not blow the vehicle out of the flight area. In the 10% wind nearly every failed flight is a crash: 47.6% of flights for the first group, 37.1% for the third, with under 1% lost any other way. Even at 20% the group trained without wind leaves the area in only 4.2% of flights and crashes in 77.0%. The vehicle has thrust to spare and holds its course well enough where there is room. What it loses is the margin it needs between trunks.

That fits the sparse-forest result, which did not move: all three groups complete about 98% of flights at density 0.15 in the 10% wind.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| W1: wind at 10% costs the group trained without it at least 10 points | Held | 22.9 points |
| W2: wind training wins back at least half of that | Wrong | 17%: +3.9, standard error 3.2 |
| W3: at least 95% in sparse forest with wind at 10% | Held | 98.4% |
| W4: wind training costs no more than 5 points in calm air | Wrong | 5.3 points, standard error 3.4 |
| W5: blocked-sensor tolerance survives wind | Held | 10 of 10 runs, in all three groups |
| W6: at 20% wind, wind training is worth at least 10 points | Held | +16.0, standard error 2.5 |
| W7: trained on lag up to 130 ms, no more than 15 points lost at 110 ms | Held | 7.4 lost, and +14.4 against the group trained to 90 ms |
| W8: the wider lag range costs no more than 5 points in wind | Held | it gained 7.1, standard error 4.0 |

Six of eight. The claim I set out to test, "the policy can be trained to hold its dense-forest result in wind", needed W2 and W3. W2 failed, so the claim is not supported.

W4 missed by 0.3 of a point with a standard error of 3.4. A bar set in advance and missed narrowly is still missed, and the same loss does not appear in the third group, so I would not read much into it either way. W8 held without being tested in the sense I meant: the worry was a cost and there was a gain.

Even the best group falls short of the W2 bar. It recovers 11.0 of the 22.9 points, which is 48%.

## Limits

- **The wind is not calibrated.** The strengths are sizes I chose, and the wind itself is a horizontal force with slowly changing gusts. Real air between trees is turbulent and sheltered in ways this does not model.
- **Training was not finished.** The two wind-trained groups were still improving at the last snapshot. The comparison is fair, since every group had the same budget, but it probably understates what wind training can do.
- **Still not the real vehicle.** The range sensor is a fan of 21 forward beams. The real one measures in five directions with one wide cone each.
- **The simulated vehicle is more agile than the real one.** Its thrust-to-weight ratio is 2.27 and figures reported for the real vehicle are lower. A vehicle with less thrust to spare has less to fight wind with, so these results flatter it.
- **Ten runs per group, different seeds.** The gap between the two wind-trained groups in the 10% wind is within what chance could produce.
- **The run took 6.4 hours.** I had estimated five and a half.

## What can be claimed now

- With 70 ms of motor lag and a wind of 10% of its weight, the best recipe so far completes 63% of dense-forest flights and 98% of sparse ones in simulation, against 52% and 98% for the same recipe trained without wind and on a narrower range of lag.
- Widening the trained range of motor lag to 130 ms removed the sharp fall just past the old range: 7 points lost at 110 ms where the earlier policy lost 25, at no measurable cost at 70 ms.
- Blocked-sensor tolerance carries over to wind in every run of every group.
- Wind training gives a clear gain in wind stronger than it trained on.

## What cannot be claimed

- That the policy has been trained to cope with wind. A 10% wind still costs the best group 11 points in dense forest, and the pre-registered bar was missed.
- That wind training on its own helps at 10%. A gain of 3.9 points is within chance.
- That a wider lag range is what helps in wind. The gap between the two wind-trained groups is within chance, and no mechanism was tested.
- Anything about real wind, or a real vehicle.

## Questions to be ready for

- **What does "10% of weight" mean?** A steady horizontal force equal to a tenth of the vehicle's weight, about 0.026 newtons, from a direction drawn for each flight, with gusts on top. It is a size I chose, the same one milestone 14 used. It is not derived from a wind speed.
- **Your main prediction failed. What did you learn?** That putting a disturbance into training is not enough by itself at a fixed budget. The wind-trained runs learned more slowly and gave up about as much in calm air as they gained in a 10% wind, with both shifts inside what chance could produce. The clear gain was further out, at twice the wind.
- **Why not just train longer?** That is the next experiment. The training curves suggest it, but I had fixed the budget in advance and did not extend it after seeing the result.
- **Why did selection help with lag and not with wind?** Policies trained with instant motors differed widely in how they coped with lag, so there was a tolerant snapshot to find. Policies trained in still air all cope with wind about equally badly.
- **What would you change next?** Double the training budget for the best recipe, to find out how much of the shortfall is unfinished training. If a gap remains, give the policy a short history of its own velocity so that it can sense a steady push.
