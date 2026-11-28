# M19: A wind estimate in place of the true wind

_forest-flight walkthrough, milestone 19. Milestone 18 showed that a policy told the wind loses almost nothing to it, and that no vehicle can be told the wind. This milestone works the wind out from what the policy already senses and gives that estimate to the same policies, with no retraining. With an exact velocity the estimate is as good as the truth, which this simulator makes nearly certain. With a velocity that is wrong by 0.05 m/s on every reading, the policies keep most of the gain: 53% of dense-forest flights in a 20% wind, against 38% for the ordinary policy. Left blank, the same policies fall to 23%, well below a policy that was never given the input. Seven of eight predictions held._

## The question

In milestone 18, ten policies were trained with the wind force on them as an extra input. A 10% wind cost them 1.7 points in dense forest where it cost the ordinary policy 9.9. That settled what holds the policy back in wind: it does not know the wind. It did not give anything a vehicle could use, because nothing tells a vehicle the wind.

This milestone asks how much of that gain survives when the input is an estimate. It keeps the ten policies exactly as they were and changes only what goes into their wind input.

## How the estimate works

The vehicle's velocity changes for three reasons: gravity, its own thrust, and anything else pushing on it. The policy's observation already holds everything needed for the first two. The tilt gives the direction of gravity in the vehicle's frame. The last thrust command, passed through a model of how slowly the motors respond, gives the thrust. The spin rate says how far the frame turned during the step. Subtract gravity and thrust from the change in velocity over one 20 ms control step, and what is left is the outside force. The code is about a hundred lines in `forest_flight/estimator.py`, and it never reads the wind entries of the observation.

This is a standard disturbance observer. Its weak point is that it takes the difference of two velocities 20 ms apart, so a small error in each reading becomes a large error in the estimate. A smoothing filter trades that error for delay.

One thing has to be said before any result. In this simulator the wind is the only force that is not gravity, thrust or contact, and there is no air drag. So with an exact velocity, the leftover is the wind, almost exactly. That part of the test was close to certain to pass, and the pre-registration said so. The parts that could fail were the others: an error in the velocity, a wrong motor model, and a blank input.

## What was flown

Nothing was trained. Each of the ten told policies flew 200 new forests in each condition five times, with its wind input filled five ways:

- **The truth.** As in milestone 18. This is the ceiling.
- **The estimate, from an exact velocity.**
- **The estimate, from a velocity with an error of 0.02 m/s** on each axis at every reading, smoothed over 0.2 s.
- **The estimate, from a velocity with an error of 0.05 m/s**, smoothed over 0.4 s.
- **Nothing.** The input left at zero.

The error is added only to what the estimator reads. The policy's own velocity input stays exact, so any change comes from the wind input alone. The twenty ordinary policies and the ten velocity-history policies from milestone 18 flew the same forests for reference. The estimator always assumes 70 ms of motor lag.

## What the policies did with each input

| Wind input | Dense, calm | Wind 10% | Wind 20% | Wind 10%, motors at 110 ms | Cost of a 10% wind | Cost of a 20% wind |
|---|---|---|---|---|---|---|
| The truth (ceiling) | 69.5 | 67.0 | 59.8 | 60.6 | 2.5 | 9.8 |
| Estimate, exact velocity | 68.5 | 66.6 | 59.5 | 60.6 | 1.9 | 9.0 |
| Estimate, velocity error 0.02 m/s | 69.8 | 63.8 | 55.8 | 58.9 | 6.0 | 13.9 |
| Estimate, velocity error 0.05 m/s | 69.0 | 64.8 | 52.6 | 57.4 | 4.3 | 16.4 |
| Nothing | 69.5 | 49.9 | 22.5 | 45.2 | 19.7 | 47.0 |
| Ordinary policy, for reference | 68.5 | 60.9 | 37.5 | 55.4 | 7.5 | 31.0 |
| Velocity history, for reference | 75.2 | 67.3 | 46.4 | 63.0 | 7.9 | 28.9 |

Success in percent at density 0.80, mean over the policies of each group, 200 forests per policy per cell, 70 ms of motor lag unless stated. In sparse forest with a 10% wind every input scored between 96.4% and 98.8%.

![Left: success against wind strength for each input and the two reference groups. Right: how far each estimate was from the true wind, against what it cost in success, for the same policies on the same forests.](docs/figures/m19_estimate.png)

**The estimate from an exact velocity is as good as the truth.** It is within half a point at both wind strengths. That was expected, for the reason given above.

**Left blank, these policies are worse than a policy that never had the input.** In a 20% wind they complete 22.5% of flights, against 37.5% for the ordinary policy. They have learned to lean into whatever the input says, and a zero in a strong wind tells them the air is still. Most of those flights end in a crash, and a few, 2.2%, are blown out of the area altogether, which almost never happens with any other input. This is the most useful finding for anyone building such a system. A policy trained on a clean signal trusts it completely. If the estimator stops working, the policy does not fall back to ordinary flying. It does worse.

**With an error in the velocity, most of the gain survives.** With 0.05 m/s of error, the policies complete 52.6% of flights in a 20% wind. Measured against the same policies told nothing, on the same forests, that is 30.1 of the 37.3 points the input is worth, about four fifths. In a 10% wind it keeps 14.9 of 17.1. In calm air the noisy estimate costs half a point, which is nothing. Every one of the ten policies does worse with the noisy estimate than with the truth at 20% wind, and every one still does better than the ordinary group's average.

**The error of the estimate predicts what it costs, mostly.** The right panel of the figure shows it: the larger the error, the more points lost. The exception is the wrong motor model. With motors at 110 ms and the estimator assuming 70, the exact-velocity estimate is five times further from the truth than with the right model, 0.019 of weight against 0.004, and it costs nothing. I have not tested why. One possibility is that the motor-model error comes only while the thrust is changing and is gone a few steps later, where velocity error is there at every step.

## Is this the best recipe a vehicle could use?

Not on its own. Against the velocity-history policies, the policies fed the estimate with 0.02 m/s of error are 9.4 points better in a 20% wind, with a standard error of 2.7. They are 3.6 points worse in a 10% wind and 5.5 worse in calm air, both within chance. So the two recipes have different strengths. The history makes a better flier in ordinary conditions. The estimate is what helps when the wind is strong.

I wrote a readout in advance for this, and it says no. I expected that, because the told policies were already 6 points below the history policies in calm air in milestone 18, and an estimate cannot fix that. The pre-registration named the next step for this case: a policy trained with both the velocity history and the wind input.

## A prediction that missed by a fifth of a point

E4 said that with a velocity error of 0.02 m/s, the estimate would lose no more than 3 points against the truth in a 10% wind. It lost 3.2, with a standard error of 1.3. That is recorded as wrong.

The more interesting thing is beside it. In the 10% wind, the larger error of 0.05 m/s lost less, 2.3 points. The two cases differ in two ways, the size of the error and the smoothing, and the larger error had twice the smoothing. So the smoothing time I chose for the smaller error may have been too short for a 10% wind. I checked that afterwards on forests never used before.

## The check afterwards: it was the forests, not the smoothing

On 200 new forests per policy, from a seed never used before, I flew the ten policies again with the 0.02 m/s error and three smoothing times, and with the truth for a paired comparison. Nothing here was pre-registered.

| Smoothing | Wind 10% | Wind 20% | Estimate error at 10% | Estimate error at 20% |
|---|---|---|---|---|
| 0.1 s | -2.4 (0.9) | -5.6 (0.9) | 0.031 | 0.048 |
| 0.2 s, the setting used | -0.4 (1.2) | -7.0 (1.3) | 0.031 | 0.060 |
| 0.4 s | -1.5 (1.3) | -9.7 (1.1) | 0.039 | 0.080 |

Points against the truth, same policies and forests, with standard errors over the ten policies.

My guess was wrong. On these forests the setting I used loses 0.4 points in a 10% wind, not 3.2, and no smoothing time is clearly better there. So the miss on E4 came from which forests were drawn, not from the smoothing. In a 20% wind the pattern is clear and runs the other way: the less smoothing the better, because a filter slow enough to hide the velocity error is too slow to follow the gusts.

The check also shows something about the standard errors in this milestone. The same setting lost 3.2 points on one set of 200 forests and 0.4 on another, and 4.0 and 7.0 in the strong wind. The standard errors in the tables come from how the ten policies differ, with the forests held fixed, so they understate how much a result moves when the forests change. A difference of a few points between estimate settings should not be read as real.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| E1: the exact-velocity estimate within 2 points of the truth at 10% and 20% wind | Held | -0.4 and -0.2 (standard errors 1.0 and 0.8) |
| E2: told nothing, at least 15 points lost at 20% wind | Held | -37.3 (1.6) |
| E3: told nothing, no more than 5 points above the ordinary policy at 20% wind | Held | 15.0 below (2.4) |
| E4: error 0.02 m/s, within 3 points at 10% wind and 5 at 20% | Wrong | -3.2 (1.3) and -4.0 (1.4) |
| E5: error 0.05 m/s, at least 10 points above the ordinary policy at 20% wind | Held | +15.2 (3.0) |
| E6: error 0.05 m/s, no more than 4 points lost in calm air | Held | -0.5 (1.1) |
| E7: motors at 110 ms with 70 assumed, exact-velocity estimate within 3 points | Held | -0.0 (0.9) |
| E8: told the truth, at least 15 points above the ordinary policy at 20% wind and no more than 5 lost to a 10% wind | Held | +22.3 (3.0), cost 2.5 (1.7) |

Seven of eight. E3 held with a margin I did not expect: I wrote that the blank policies might fall below the ordinary ones, and they fell 15 points below.

## Two checks on the numbers

The same policies flew new forests in this milestone. On the milestone 18 forests and on these, the three groups agree within 1.7 points in every condition: the told group 70.0 then 69.5 in calm air and 61.5 then 59.8 in a 20% wind, the ordinary group 38.2 then 37.5 in a 20% wind, the history group 46.4 both times. So those numbers are not an accident of one set of forests.

In calm air the true wind is zero, so a policy told nothing sees exactly what it sees when told the truth. All 2,000 of those flights came out identical, forest by forest, which says the plumbing is right. The same comparison also shows how fragile single flights are. In calm air the exact-velocity estimate is off by 0.003 of the vehicle's weight, a push far too small to see, and it changed how 270 of the 2,000 flights ended. They went both ways and the success rate moved by a point. Dense forest is a knife edge for many flights, which is why every comparison here is made on the same forests and over hundreds of them.

## Limits

- **The simulator makes the estimate easy.** There is no air drag and the wind is one horizontal force, so with an exact velocity the leftover force is the wind. In real air the same leftover would also hold drag, ground effect, air thrown off the trunks, and every error in the thrust model. Nothing here says how well this estimator would work in real air.
- **The velocity errors are chosen by hand.** They are not measurements of any vehicle's velocity estimate. They are independent from one reading to the next, which is the worst case for an estimator that takes differences. A real velocity estimate also drifts and lags, and neither is modelled.
- **A vehicle has a better route.** An accelerometer measures thrust plus outside forces directly. That is what a real system would use, and it is not tested. This estimator works from velocity because velocity is what the policy's observation holds.
- **The estimator knows the mass and the thrust curve exactly.** Only the motor lag was tested wrong.
- **The policy's own velocity input stays exact.** A noisy velocity would also hurt the flying itself.
- **The policies were trained on the true wind.** None has seen an estimate during training.
- **Ten told policies.** Still 21 forward beams, more spare thrust than figures reported for the real vehicle, and wind strengths chosen by hand.

## What can be claimed now

- In this simulator, the wind can be worked out from the vehicle's own velocity, tilt, spin and thrust command, and an estimate from an exact velocity is as good as being told the wind.
- With 0.05 m/s of independent error on every velocity reading, that estimate keeps policies trained on the true wind at 53% of dense-forest flights in a 20% wind, against 38% for the ordinary policy and 46% for the velocity-history policy. It costs nothing in calm air.
- A policy trained to rely on such an input does worse than an ordinary policy when the input is missing: 23% against 38% in a 20% wind.

## What cannot be claimed

- That the estimator would work in real wind. The simulator has no drag and one force.
- That the recipe is the best one. It is best in a strong wind and behind the velocity history in calm air and a mild wind.
- That the policy is robust to a failing estimator. It is the opposite.
- The truth row as a result. It is a ceiling from an input no vehicle has.

## Questions to be ready for

- **Isn't the estimate trivially right in your simulator?** With an exact velocity, yes, and I said so before the run. The test with content was how much error it tolerates, whether a wrong motor model breaks it, and what the policy does with no input. Those could have failed.
- **Why work from velocity and not an accelerometer?** Because velocity is what the policy already sees, so it needed no new sensor model. A real system would use the accelerometer, and that is a fair next step if this moves toward hardware.
- **What is the most important thing you found?** That a policy trained on a clean signal trusts it completely. Blanking the input made it 15 points worse than a policy that never had it. In a real system the estimator will sometimes be wrong, so a policy has to be trained to expect that.
- **Why didn't the larger velocity error do worse in a 10% wind?** I guessed it was the extra smoothing and checked on new forests. The guess was wrong: the gap came from which forests were drawn. What the check did show is that in a strong wind, less smoothing is better.
- **What would you change next?** Train one policy with both the velocity history and the wind input, and train it on the noisy estimate rather than the truth, with the input sometimes wrong or missing. That should keep the history's calm-air flying, the estimate's strong-wind gain, and stop the collapse when the estimate fails.
