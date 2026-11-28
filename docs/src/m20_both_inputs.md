# M20: The velocity history and the wind input in one policy

_forest-flight walkthrough, milestone 20. Milestones 18 and 19 left two inputs with different strengths: a history of the vehicle's own velocity made a better flier everywhere, and a wind estimate removed most of what a strong wind costs, but collapsed when it went blank. This milestone trained one policy with both, once on the true wind and once on the noisy estimate with the input sometimes blank. Trained on the estimate, it is level with the velocity history in calm air and a mild wind and 8.6 points better in a 20% wind. With the input blank it no longer collapses, but the predictions about why were wrong: the velocity history removes the collapse, not the blank training. The group trained on the true wind did better than the one trained on the estimate in every condition with an input, which I did not predict. Four of eight predictions held._

## The question

Milestone 18 found that a 160 ms history of the vehicle's own velocity makes a better flier in every condition, and that a policy told the wind loses very little to it. Milestone 19 replaced the told wind with an estimate worked out from the policy's own observation and found that it keeps most of that gain, with one serious weakness: a policy trained on a clean wind input, given a blank one, did 15 points worse than a policy that never had the input.

Neither recipe was best everywhere. The velocity history was ahead in calm air and a 10% wind. The estimate was ahead in a 20% wind. So the question for this milestone was whether one policy could have both strengths and lose the weakness.

## What was trained

Two new groups of ten runs on the recipe of milestones 16 to 18 (blocked beams in training, eight past commands, wind up to 15% of weight, motor lag drawn between 30 and 130 ms, 2.6 million steps, ten snapshots each). Both see the velocity history and the wind input.

- **Both, trained on the truth** (seeds 11000 to 11900). The wind input holds the true wind in training, as in milestone 18.
- **Both, trained on the estimate** (seeds 12000 to 12900). The wind input holds the estimate in training. Each training flight draws a velocity error between 0 and 0.05 m/s for the estimator, and one flight in five has the input blank from start to end.

The second group is the recipe the milestone is about. The first is there so that two changes can be told apart: adding the velocity history, and training on the estimate.

Every snapshot of both groups flew the usual validation forests with the wind input filled by the estimate at 0.02 m/s, because that is the input a vehicle would have, and the staged rule of milestone 15 kept one snapshot per run. Every run had snapshots that passed both blocked-sensor checks. The kept snapshots then flew 200 new test forests per condition, beside three groups from milestone 18 at the snapshots chosen then: the ordinary policy (20 runs), the velocity history (10) and the policy trained on the true wind ("told", 10).

## What each group did

| Group | Calm | Wind 10% | Wind 20% | Wind 20%, error 0.05 m/s | Wind 20%, true wind | Wind 20%, input blank | Wind 10%, motors 110 ms |
|---|---|---|---|---|---|---|---|
| Ordinary (20) | 70.5 | 60.5 | 38.0 | | | (38.0) | |
| Velocity history (10) | 74.8 | 67.7 | 48.3 | | | (48.3) | 63.0 |
| Wind input, trained on the truth (10) | 70.6 | 66.3 | 53.1 | 53.5 | 62.4 | 22.0 | 60.9 |
| Both, trained on the truth (10) | 79.6 | 77.1 | 62.9 | 64.0 | 68.1 | 40.7 | 72.8 |
| Both, trained on the estimate (10) | 74.0 | 70.2 | 56.9 | 57.4 | 62.0 | 41.7 | 65.3 |

Success in percent at density 0.80, mean over the runs of each group, 200 forests per run per condition, 70 ms of motor lag unless stated. The wind input is the estimate from a velocity with 0.02 m/s of error unless the column says otherwise. Bracketed numbers belong to groups with no wind input, which fly a blank-input condition exactly as they fly the same air. In sparse forest with a 10% wind every group scored 98.7% to 99.2%.

Density 0.80 is outside the training range, and the runs of a group spread widely there. The group trained on the estimate went from 67.0% to 80.0% in calm air and from 48.0% to 66.5% in a 20% wind. The group trained on the truth went from 60.5% to 91.0% and from 40.5% to 76.0%. The velocity history went from 54.0% to 86.5% and from 31.0% to 57.0%. Every mean in this walkthrough is a mean of such a spread.

![Left: each group in calm air and two winds, with standard errors over its runs. Right: the three groups with a wind input in a 20% wind, by what fills the input, with the two groups that have no wind input as lines.](docs/figures/m20_both.png)

## Trained on the estimate: level where the wind is mild, better where it is strong

Against the velocity history, the group trained on the estimate is 0.8 points behind in calm air, 2.5 ahead in a 10% wind and 2.3 ahead with motors at 110 ms. All three are well inside chance: standard errors of 3 to 4 points, and random deals of the runs produced gaps that large between 9,500 and 16,800 times in 20,000. In a 20% wind it is 8.6 points ahead, which random deals matched 182 times in 20,000.

The first readout I wrote in advance asked for exactly this pattern, with tighter bars than the predictions: no more than 2 points behind in calm air, at least level in a 10% wind and at 110 ms, at least 5 ahead in a 20% wind, and with the input blank still at least as good as the ordinary policy. Every bar was met and the readout says yes. Unlike the milestone 18 readout, each bar is on the quantity the claim is about, a success rate in the named condition, so I think the yes means what it says. It needs one qualification. Three of its parts are "level with", and a level result inside a standard error of 3 points is an absence of a measured difference, not a measured equality.

The fault skill came through untouched. In sparse forest with the left five beams blocked and a 10% wind, every one of the ten runs completed between 97.5% and 100% of flights.

## The blank input: the collapse is gone, and the predictions about why were wrong

With the wind input blank in a 20% wind, the policies told the wind in milestone 18 complete 22.0% of flights. Both new groups complete about 41%: 41.7% trained on the estimate, 40.7% trained on the truth. That is above the ordinary policy (38.0%, within chance) and below the velocity history (48.3%).

I made two predictions here, and both missed, in opposite directions. F4 said the group trained with blank flights would be no more than 5 points behind the velocity history. It is 6.6 behind. F5 said the group trained on the true wind, never shown a blank input, would collapse again, at least 10 points behind the velocity history. It is 7.6 behind, nowhere near the milestone 18 policies' 26.3.

Read together they say the same thing. The two groups are 1.0 point apart with the input blank, and the readout that asked for at least 10 says no. Training with one flight in five blank did almost nothing. What took the collapse away is the velocity history: a policy that can see its own velocity over the last 160 ms has something to fly on when the wind input says nothing. I did not test that explanation directly, but it is the only difference between the milestone 18 told policies and the group trained on the truth here.

The new policies still use the input. Inside each group, on the same forests, a blank input costs the group trained on the truth 22.1 points against the estimate in a 20% wind, and the group trained on the estimate 15.2. So the blank flights in training did teach the second group to lean a little less on the input, but not enough to change its score when the input is missing.

## Not predicted: training on the estimate cost skill

The group trained on the true wind and flown with the estimate did better than the group trained on the estimate in every condition with an input: 5.5 points in calm air, 6.9 in a 10% wind, 6.0 in a 20% wind and 7.5 with motors at 110 ms. Random deals matched those gaps between 900 and 2,700 times in 20,000, so each is suggestive rather than firm, but all four point the same way. With the input blank the two are level.

Applied afterwards to the group trained on the truth, the first readout's bars are all met, by wider margins: 4.8 ahead of the velocity history in calm air, 9.4 in a 10% wind, 9.8 at 110 ms and 14.6 in a 20% wind. This is exploratory. The readout was written for the group trained on the estimate, and choosing the better of two groups after seeing both is the kind of choice the pre-registration exists to prevent.

I do not know why training on the estimate cost skill, and the design cannot say, because two things changed together: the noise in the input and the blank flights. One in five training flights had no wind information at all, and the rest had a wind input that was wrong by a varying amount. Either could have made training on the wind slower or harder. The validation curves agree with "slower or lower": the two groups rise together, and the group trained on the estimate levels off about 3 points lower on the validation forests (87.8% against 90.8% at the last snapshot).

One thing went the other way. The runs trained on the estimate are much more alike. Their standard deviation across runs is 4.1 points in calm air against 8.9 for the group trained on the truth, and their worst run is 6.5 points better. I have not tested whether that is a real effect of the noisy input or chance in ten runs.

## Noise in the input: no extra tolerance

F6 said that going from the true wind to the estimate at 0.05 m/s would cost the group trained on the estimate at least 3 points less than the group trained on the truth, because only the first had seen a noisy input in training. It cost them 4.7 and 4.0 points: no difference, and the prediction is wrong. I marked it as low confidence in advance, because the training noise reached 0.05 m/s only at the top of its range.

Both new groups lose less to the estimate than the milestone 18 told policies, about 4 to 5 points against 9. The estimate at 0.05 m/s did slightly better than at 0.02 m/s for all three groups, by 0.4 to 1.1 points. Milestone 19 showed that differences of a few points between estimate settings move with the forests, so I do not read anything into that.

## A replication that missed by a sixth of a point

F8 asked whether the milestone 19 result would hold on new forests: the told policies, flown with the estimate, at least 5 points above the velocity history in a 20% wind. They are 4.85 points above, so F8 is wrong.

The same snapshots flew the milestone 19 forests and these. On those forests the gap was 9.4 points. Here the velocity history did 1.9 points better and the told group 2.7 worse. The ordinary group and the velocity history agree within 2 points across the two forest sets in every condition, and the told group within 2.7. So F8 missed because a gap measured on one set of 200 forests per run shrank on another. This is the forest-to-forest variation that milestone 19 found and that the standard errors here do not include.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| F1: trained on the estimate, no more than 3 points below the velocity history in calm air | Held | -0.8 (3.1): 74.0% against 74.8% |
| F2: at least 8 points above the velocity history in a 20% wind | Held | +8.6 (3.1): 56.9% against 48.3% |
| F3: at least as good as the velocity history in a 10% wind | Held | +2.5 (3.1): 70.2% against 67.7% |
| F4: input blank in a 20% wind, no more than 5 points below the velocity history | Wrong | -6.6 (3.1): 41.7% |
| F5: trained on the truth, input blank, at least 10 points below the velocity history in a 20% wind | Wrong | -7.6 (3.4): 40.7% |
| F6: the 0.05 m/s estimate costs the group trained on the estimate at least 3 points less than the group trained on the truth, 20% wind | Wrong | -0.6 (1.7): costs 4.7 and 4.0 |
| F7: trained on the estimate, at least 97% in sparse forest with wind, and copes with a blocked left sensor in 9 of 10 runs | Held | 99.2%, 10 of 10 |
| F8: told policies with the estimate at least 5 points above the velocity history, 20% wind | Wrong | +4.85 (3.3) |

Four of eight. Standard errors in brackets are for the difference between two separate groups of runs. F2 held by 0.6 points and F8 missed by 0.15, both well inside a standard error, so either could have gone the other way on other forests. The three readouts: one policy is now the best usable recipe in every condition tested, yes; training on the estimate with the input sometimes blank removes the collapse, no (+1.0 against a bar of 10); the velocity history adds to the wind input, yes (+9.0 in calm air and +9.7 in a 20% wind for the group trained on the truth against the told policies).

## Two checks on the numbers

The results file holds 1,020 cells, the 600 validation and 420 test cells planned, each distinct, with 200 forests per test cell and every flight ending in exactly one way. The twenty training logs all reach 2.6 million steps and record the inputs each group was meant to have. The pre-registration, environment and script are unchanged since the setup commit, which was on GitHub before the run started. The scorecard was rebuilt from the per-flight records twice: by the committed script, whose summary matched the run's byte for byte, and by a separate short script that redoes the staged choice and every prediction from the pre-registration text. Both agree with the table above to the last digit. No flight was flown again for this check.

The run took 2 hours 57 minutes against the five I estimated: training from 09:41 to 11:41 and flying until 12:38. It was not interrupted, and the lock would have refused a second copy.

## Limits

- **Everything in milestone 19's limits still holds.** The simulator has no air drag, so with an exact velocity the leftover force is the wind and the estimate is nearly exact. The velocity error is independent from reading to reading, its size is chosen by hand, and the policy's own velocity inputs stay exact. A real vehicle would use an accelerometer.
- **A blank input is all or nothing for a whole flight.** A real estimator can fail partway through a flight, or give a wrong value rather than none. Neither was tested.
- **The old groups were chosen differently.** Their snapshots were chosen in milestone 18 with the true wind or with no wind input. The new groups were chosen with the estimate. Each choice was made on its own terms.
- **Two changes in one group.** The group trained on the estimate differs from the group trained on the truth in both the noisy input and the blank flights, so neither can be blamed alone for the lower scores.
- **Ten runs per new group.** Standard errors come from the runs with the forests held fixed, and understate how much a result moves with the forests. Still 21 forward beams, more spare thrust than figures reported for the real vehicle, and wind strengths chosen by hand.

## What can be claimed now

- In simulation, a policy that sees both its 160 ms velocity history and a wind estimate, trained on the noisy estimate, completes 57% of dense-forest flights in a 20% wind (48% to 67% across ten runs) against 48% for the velocity-history policy (31% to 57%), and is level with it in calm air and a 10% wind. The simulator has no air drag.
- With its wind input blank, such a policy no longer collapses: 42% in a 20% wind (33% to 53% across runs) against 22% for a policy trained on the wind input alone (14% to 32%), and 38% for the ordinary policy (18% to 54%).
- The velocity history, not training with a blank input, is what removed the collapse. A policy with both inputs trained only on the true wind does just as well with the input blank.

## What cannot be claimed

- That training on the estimate is the better recipe. The group trained on the true wind did better wherever there was an input, and that comparison was not pre-registered in that direction.
- That the policy is robust to a failing estimator. A blank input still costs 15 to 22 points against the estimate in a strong wind, and a wrong value was never tested.
- That training on a noisy input made the policy more tolerant of noise. F6 says it did not.
- Anything about real wind or a real vehicle. This is navigation in simulation, with a sensor richer than the real vehicle's.

## Questions to be ready for

- **So which recipe would you ship?** On these numbers, the policy with both inputs, flown with the estimate. Which training is better is open: the group trained on the truth scored higher, but that was found afterwards, and the group trained on the estimate is the one the pre-registration tested and the more consistent of the two.
- **Why did training with blank flights not help with the blank input?** Because the velocity history had already done most of that work. A policy that can see its recent velocity has something to fly on when the wind input says nothing. One in five blank flights moved the result by a point.
- **Why do you think training on the estimate cost skill?** I don't know yet. The noise and the blank flights changed together. Separating them is one run of ten: train on the true wind with blank flights and no noise.
- **Four of eight is your worst score in a while. Does it bother you?** The four misses are informative. Two of them say the same thing about the velocity history, one says noisy training bought no noise tolerance, and one missed by 0.15 points on a gap that moves by several points between forest sets. The headline readout held on bars stricter than the predictions.
- **What would you do next?** Separate the two training changes, as above. After that, an accelerometer in place of differenced velocity, with drag in the simulator so the estimate is no longer exact by construction.
