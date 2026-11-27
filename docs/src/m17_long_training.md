# M17: The same recipe, trained twice as long

_forest-flight walkthrough, milestone 17. Milestone 16 left a question: was the policy's shortfall in wind a real limit, or had training simply stopped too early? This milestone trains the best recipe for twice as long and changes nothing else. Seven of eight predictions held, including the one the milestone turned on: after twice the training a wind of 10% of the vehicle's weight still costs 9 points in dense forest. The shipped policy did get better, 59% to 66% in that wind. But the follow-up checks show it did not get better by learning more. The average snapshot stopped improving a fifth of the way before the old budget ended. The gain came from having twice as many snapshots to choose from._

## The question

Milestone 16 trained the policy with wind and with a wide range of motor lag, and its main prediction failed. A wind of 10% of weight still cost the best group 11 points in dense forest.

A check I made afterwards suggested one explanation. The wind-trained runs seemed to be still improving at their last snapshot. If so, the shortfall might be training time and nothing deeper. The other explanation was the one I had given before that run: the policy has no memory, so it cannot tell a steady push from its own momentum, and there is a limit to how well it can fly in a wind it cannot estimate.

The two explanations predict different things from one cheap experiment. Train the same recipe for twice as long. If wind stops costing much, it was time. If the gap stays, it was not.

## What was changed

Nothing in the recipe. Ten new runs with the wind and wide-lag settings of milestone 16, each trained for 5.2 million steps instead of 2.6 million, saving twenty snapshots instead of ten.

The comparison is inside each run. The learning rate is constant and a snapshot is only a saved copy, so the first ten snapshots of a long run are exactly what a short run with the same seed would have saved. "Half budget" is the snapshot the selection rule keeps from the first ten. "Full budget" is the one it keeps from all twenty. Comparing a run with itself removes the differences between seeds, which in this project are large, so ten runs go further than they would as two separate groups.

The ten wind and wide-lag runs of milestone 16 flew the new forests as well, as a check that the new runs at half budget behave like the old ones. They do: 59.0% against 60.6% in the 10% wind, well inside the 8 points I had allowed.

## What twice the training bought

| Snapshot kept | Dense forest, wind 10% | Dense forest, calm | Sparse forest, wind 10% | Dense forest, wind 20% | Dense forest, calm, 110 ms |
|---|---|---|---|---|---|
| Chosen from the first 2.6 million steps | 59.0 | 72.2 | 98.7 | 38.5 | 66.8 |
| Chosen from all 5.2 million steps | 66.4 | 75.5 | 99.0 | 43.5 | 74.0 |
| Difference, with its standard error | +7.5 (2.5) | +3.4 (2.5) | +0.2 (0.4) | +5.0 (1.8) | +7.2 (2.9) |

Success in percent on the test forests, mean of the ten runs, 70 ms of motor lag unless stated. Dense forest is density 0.80, sparse is 0.15.

![Left: the snapshot chosen from each run at half and at full budget, in five conditions, with standard errors over ten runs. Right: success at density 0.80 for every snapshot of the ten longer runs, in wind and in calm air, with the range from the lowest run to the highest.](docs/figures/m17_long.png)

In the 10% wind the shipped policy improves by 7.5 points. It is better in six runs, the same in two, where the rule kept a snapshot from the first half anyway, and worse in two. Flipping the signs of the ten differences in every possible way gives a mean that large in 32 of 1,024 patterns, about 3%. The gains at 20% wind and at 110 ms of lag are of the same kind. In calm air the gain is 3.4 points, under the 4 I predicted, and well within chance. That was the one prediction that failed.

Two results are better than I expected. At 110 ms of lag the full-budget policy loses 1.5 points from its score at 70 ms, so the fall-off that appeared in milestone 15 is gone. And nothing was lost where the policy was already good: 99.0% in sparse forest in wind, and blocked-sensor tolerance in all ten runs.

## Wind still costs 9 points

This was the prediction the milestone turned on. I said that after twice the training, a 10% wind would still cost at least 8 points in dense forest, and that if it cost 5 or fewer the shortfall had been unfinished training.

It costs 9.2 points: 75.5% in calm air and 66.4% in wind, for the same chosen snapshots. The prediction held, and by the rule I wrote down in advance the answer is that the shortfall was not mainly training time.

The cost did shrink. At half budget it is 13.2 points, so it fell by 4.1, with a standard error of 1.9 and a sign-flip count of 48 in 1,024. I would not lean on that. The snapshot is chosen on validation flights in wind, so being given more snapshots to choose from should help the windy score more than the calm one, whatever training is doing. That reading is untested.

## Where the gain came from

I expected the gain in the table to come from more learning. The follow-up checks say otherwise, and this is the most useful thing in the milestone.

The right panel of the figure shows every snapshot. Averaged over the ten runs, success in the 10% wind climbs to 56% at the eighth snapshot and then stops. Over the next twelve snapshots it reads 56, 56, 61, 55, 57, 57, 56, 60, 58, 56, 56, 53. Calm air does the same around 66%. The average policy at 5.2 million steps is no better than at 2.1 million. Keeping the twentieth snapshot instead of the tenth would have changed the result in wind by -3.1 points, with a standard error of 6.4: no gain at all.

So what I read into milestone 16 was wrong. Those runs were not still improving. Three rising points at the end of a noisy curve looked like a trend and were not one.

What the long runs do have is more spread to choose from. A single run does not sit still on that plateau. In the second half of training its success in wind moves by 7.7 points on average from one snapshot to the next, and its worst snapshot in that half is 26 points below its best. Run 8000 scores 84% at its fifteenth snapshot and 34% at its twentieth. The selection rule, looking at twenty candidates instead of ten, finds better ones. Choosing beats keeping the last snapshot by 13.2 points at full budget, the largest value of selection measured in this project.

The gain is real in the sense that matters. The snapshot is chosen on one set of forests and scored on another, and validation and test agree reasonably well over those last ten snapshots, with a rank correlation of 0.67. But it should be described accurately. Twice the training bought more draws from a policy that wanders. It did not buy a policy that knows more.

## A fault during the run

For about an hour of the night two copies of the experiment script were running at once, and they wrote into the same working folders. The first had been started in the background at 23:16. A second was started in a terminal at 23:41 and stopped with an error at 00:35, which is the error on screen in the morning. The script had no guard against a second copy. That was a gap in how I wrote it.

Each copy restarted the training runs it found unfinished, so for runs 8200 to 8500 two trainings with the same seed were saving snapshots under the same names. Reading the file times afterwards, one run, 8300, ended with snapshots 1 to 11 saved by one copy and 12 to 20 by the other. Run 8200 came entirely from the second copy and every other run entirely from the first. All flights were flown later by the first copy alone, on the finished files.

Whether this matters depends on one thing: is training repeatable exactly, so that two trainings with one seed save identical snapshots? I checked directly. Every one of the 200 snapshot files records the right seed and the right step count. And I retrained run 8300 on its own from nothing and compared each of its twenty snapshots with the ones the experiment used, weight by weight. All twenty are identical in all 52,361 weights. Training on this machine is repeatable bit for bit, so it makes no difference which copy saved a snapshot, and the results stand as they are. Nothing was re-flown and no result was changed.

The details are in `results/long_training/deviations.md`. The script now refuses to start if a copy is already running.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| T1: twice the training adds at least 4 points in dense forest with wind at 10% | Held | +7.5, standard error 2.5 |
| T2: and at least 4 points in calm air | Wrong | +3.4, standard error 2.5 |
| T3: wind at 10% still costs at least 8 points at full budget | Held | 9.2 points |
| T4: nothing lost in sparse forest or with a blocked sensor | Held | 99.0%, and 10 of 10 runs |
| T5: no more than 10 points lost at 110 ms | Held | 1.5 lost |
| T6: at least 3 points gained with wind at 20% | Held | +5.0, standard error 1.8 |
| T7: the new runs at half budget match the milestone 16 runs within 8 points | Held | 1.6 apart |
| T8: choosing beats keeping the last snapshot by at least 3 points | Held | +13.2, standard error 4.7 |

Seven of eight. "The shortfall in wind was unfinished training" needed wind to cost no more than 5 points at full budget. It costs 9.2, so that claim is not supported.

T1 needs a note. It held, and for a reason other than the one I had in mind. I predicted a gain because I thought the runs were still learning. They were not. The gain is a selection effect. A prediction that comes true for the wrong reason should not be counted as understanding.

## Limits

- **One recipe, one longer budget.** This says the average snapshot stops improving at about 2.1 million steps with a constant learning rate. It does not say what a decaying learning rate or a different algorithm setting would do.
- **The comparison is not two independent groups.** The half-budget and full-budget choices come from the same runs, and in two runs they are the same snapshot.
- **The wind is not calibrated.** The strengths are sizes I chose, and the wind is a horizontal force with slowly changing gusts.
- **Still not the real vehicle.** The range sensor is a fan of 21 forward beams, and the simulated vehicle has more thrust to spare than figures reported for the real one.
- **Two copies of the script ran together for an hour.** Checked and found harmless, as described, but it is a departure from the plan and is recorded as one.
- **The run took 4.6 hours.** I had estimated six and a half.

## What can be claimed now

- With 70 ms of motor lag and a wind of 10% of its weight, the policy completes 66% of dense-forest flights and 99% of sparse ones in simulation, and 76% of dense-forest flights in calm air.
- It holds that at 110 ms of lag: 74% in calm air, 1.5 points below its score at 70 ms.
- Doubling the training budget improved the shipped policy by 7.5 points in wind, and all of that came through snapshot selection. Without selection the longer run was no better.
- A wind of 10% of weight still costs 9 points in dense forest after twice the training.

## What cannot be claimed

- That the policy learns more with more training. The average snapshot is flat from 2.1 million steps on.
- That wind is solved, or that the remaining 9 points are a hard limit of a policy without memory. That explanation survived this test. It has not itself been tested.
- That the smaller cost of wind at full budget reflects better flying in wind. It may be a by-product of choosing on windy validation flights.
- Anything about real wind, or a real vehicle.

## Questions to be ready for

- **Did training longer help?** The policy you would ship got 7.5 points better in wind. The policy at the end of training did not get better at all. The difference is selection: a longer run offers more snapshots, they vary a lot, and a validation set finds the good ones.
- **Why does the policy wander so much late in training?** I have not tested that. The learning rate is constant, so the policy keeps taking full-sized steps after it has stopped improving, and the conditions scored here are outside what it trains on, where nothing in training holds it steady. A decaying learning rate is the obvious thing to try.
- **You said in the last milestone that training was unfinished. Were you wrong?** Yes. I read a trend into three points. I labelled it exploratory and untested at the time, then tested it, and it did not hold.
- **What happened with the two copies of the script?** A second copy was started while the first was running and both saved snapshots under the same names. I retrained the one affected run from nothing and its twenty snapshots matched the saved ones in every weight, so the results were not affected. The script now refuses to run twice.
- **What would you change next?** Give the policy a short history of its own velocity so it can sense a steady push, which is the step I committed to in advance if the gap survived. After that, a decaying learning rate, to see whether the best of the plateau can become the norm.
