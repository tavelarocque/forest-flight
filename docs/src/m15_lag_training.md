# M15: Training with motor lag

_forest-flight walkthrough, milestone 15. The motor lag published for the real vehicle is about 70 ms, near the strength at which the finished policies fell apart in milestone 14. This milestone puts that lag into training and shows the policy its own recent commands. At the measured lag the result in dense forest goes from 28% for a policy trained and kept the old way to 76%, with nothing lost in sparse forest or with a blocked sensor. Six of eight predictions held. Part of the gain came from somewhere I did not predict: choosing the snapshot with lag in the validation set did half the work before any retraining._

## The question

Milestone 14 tested the finished policies against motor lag at 20, 40 and 80 ms, strengths I chose without a measurement. A research pass afterwards found one. System identification of the Crazyflie puts its motor time constant at 0.072 s from flight data and about 0.073 s from the manufacturer's step response, with 0.065 s in earlier work. I checked those figures in the paper itself.

That lands the real vehicle near the top of the range milestone 14 tested, where the shipped policy completed 17% of dense-forest flights and 55% of sparse ones. A motor time constant of 70 ms means that when the policy asks for more thrust, the rotors are about a quarter of the way there after one control step and close to settled only after ten. A policy trained with instant motors has never had to wait.

The published fix on this airframe has two parts. Put the lag in the simulator while training. And show the policy its own recent commands, because with lag the thrust the rotors are giving right now depends on what was asked for over the last few tenths of a second. This milestone tests each part.

## What was changed

Three groups of ten runs, all with the same training budget of 2.6 million steps and ten snapshots. That is half the budget of milestone 13, chosen so that both new groups could train in a morning.

- **Trained without lag.** The first ten snapshots of the milestone 13 runs, as they are.
- **Trained with lag.** The same recipe, with a motor time constant drawn between 30 and 90 ms for every training flight.
- **Trained with lag and a command history.** The same again, and the policy sees its last eight commands (160 ms) instead of its last one.

The snapshot kept from each run was chosen on validation forests flown at 70 ms. The same rule was applied to all three groups, so the group trained without lag also had the benefit of being chosen for it. Everything was then tested on a separate set of new forests.

## At the measured lag

| What is shipped | Dense forest, 70 ms | Sparse forest, 70 ms | Left sensor blocked, 70 ms |
|---|---|---|---|
| Trained without lag, last snapshot | 27.9 | 90.3 | 92.3 |
| Trained without lag, chosen with lag in validation | 54.9 | 98.7 | 97.8 |
| Trained with lag, chosen | 68.9 | 99.5 | 99.1 |
| Trained with lag and command history, chosen | 76.3 | 99.5 | 99.2 |

Success in percent on the test forests, mean of ten runs. Dense forest is density 0.80, sparse is 0.15.

The first row is what the project had been doing: train with instant motors, keep the final policy. At the real vehicle's lag that policy completes 28% of dense-forest flights. The last row is 76%. In sparse forest it goes from 90% to 99.5%, and blocked-sensor tolerance is intact in all ten runs.

![Left: the snapshot chosen from each run, in four conditions, with standard errors over ten runs. Right: success at density 0.80 with 70 ms of lag for every snapshot during training.](docs/figures/m15_lag.png)

The gain came in three steps, and they are not equally certain.

**Choosing with lag in the validation set: 28% to 55%.** This was the surprise. I predicted the group trained without lag would stay under 50% however it was chosen, and it reached 54.9%. Tolerance of lag turns out to be one more skill that wanders during training. Among mature snapshots of this group, success in sparse forest at 70 ms runs from 0% to 100%. The right panel of the figure shows the pattern in dense forest on average: tolerance peaks at the fourth snapshot and then falls as training goes on. A policy trained with instant motors gets steadily worse at coping with real ones, and the final snapshot is close to the worst choice. Selection found the tolerant ones. It paid for that in the ideal simulator, giving up 14 points there to gain 27 at the measured lag.

**Lag in training: 55% to 69%.** A gain of 14.1 points over choosing alone. Dealing the twenty runs into two random groups gives a difference that large about 8% of the time, so this step on its own is suggestive and not established. Further from the trained conditions it is clear: at 110 ms the group trained without lag completes 4% of flights and this group 34%.

**The command history: 69% to 76%.** A gain of 7.4 points, which met the bar of 5 I set in advance. Its standard error is 3.8, and random deals produce a gap that size about 7% of the time, so the same caution applies. Two things make me think it is real. At 110 ms the history adds 17.5 points, a gap random deals produce under 1% of the time. And the runs with a history are far more alike: their ten chosen policies score between 64% and 84%, against 53% to 85% without the history and 20% to 86% for the group trained without lag.

Taken together the comparison is solid. The full recipe beats the group trained without lag by 21.4 points, a gap random deals reach 119 times in 20,000.

## Outside the trained range

The policies trained with lag saw time constants up to 90 ms. At 110 ms the full recipe drops from 76.3% to 51.2%, a loss of 25 points where I predicted no more than 15. That prediction was wrong. The policy handles the lag it trained on and degrades quickly beyond it. If the real vehicle's lag is worse than published, for example on a tired battery, this recipe as trained would not cover it, and the training range should be wider.

## What it cost

In the ideal simulator with no lag, the full recipe scores 82.0% in dense forest. The policy from milestone 13, trained twice as long with instant motors and chosen with instant motors, scored about 88% there. So being ready for real motors costs roughly 6 points of performance in a simulator without them, with the caveat that the two were trained for different lengths and tested on different forests.

The comparison inside this milestone points the other way, 82.0% against 68.0% for the group trained without lag. That is because that group's chosen snapshots were picked for lag tolerance and were weak in the ideal simulator. It is not evidence that lag training helps without lag.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| L1: trained without lag, under 50% in dense forest at the measured lag | Wrong | 54.9% |
| L2: lag and history recover at least half of what lag costs | Held | 76.3% against 54.9% |
| L3: the history adds at least 5 points | Held | +7.4, standard error 3.8 |
| L4: at least 95% in sparse forest at the measured lag | Held | 99.5% and 99.5% |
| L5: no more than 8 points lost in the ideal simulator | Held | +14.0 against the group trained without lag |
| L6: blocked-sensor tolerance survives | Held | 10 of 10 runs |
| L7: no more than 15 points lost at 110 ms | Wrong | 25.1 points lost |
| L8: choosing the snapshot still pays | Held | +8.2, standard error 4.1 |

Six of eight. "A policy can be trained to fly at the measured motor lag" is supported.

Three of the six need a note. L2 was scored as a share of "what lag costs", and the script reports 163%. That figure is inflated: the cost was measured on the group trained without lag, whose chosen snapshots were weak without lag too, so the denominator was small. The plain numbers are the ones to quote. L5 held for the reason given in the last section, which makes it a poor test of what it was meant to test. L8 held with a gain of almost exactly twice its standard error, which is as marginal as a pass gets.

## Limits

- **Still not the real vehicle.** The range sensor is a fan of 21 forward beams, and the real one measures in five directions with one wide cone each. Nothing here is a claim about a real Crazyflie until that changes.
- **A simple lag.** One first-order time constant for all four rotors. Real rotors spin up faster than they spin down, and the lag changes with battery voltage.
- **70 ms was not measured here.** It is a published figure for one vehicle type.
- **The simulated vehicle is more agile than the real one.** Its thrust-to-weight ratio is 2.27 and figures reported for the real vehicle are lower. That was not changed.
- **No wind.** Milestone 14 found wind cost more than lag in dense forest.
- **Half the training budget of milestone 13.** Success had levelled off by the seventh snapshot in both new groups, so more training may not have helped, but that was not tested.
- **Ten runs per group, different seeds.** Two of the three steps are within what chance could produce on their own.

## What can be claimed now

- At the motor lag published for the real vehicle, a policy trained with lag and shown its recent commands completes 76% of dense-forest flights and 99.5% of sparse ones, in simulation, against 28% and 90% for a policy trained with instant motors and kept as it finished.
- Tolerance of motor lag drifts during training like every other out-of-range skill measured in this project, and choosing the snapshot with lag in the validation set recovered about half of the gap without retraining.
- The command history makes runs more consistent and helps clearly beyond the trained range.

## What cannot be claimed

- That the policy would fly on a real vehicle. The sensor model is not that vehicle's.
- That lag training alone, or the history alone, is established at the measured lag. Each step is within chance on its own. The combination is not.
- That the policy tolerates lag in general. It lost 25 points at 110 ms.

## Questions to be ready for

- **Where did 70 ms come from?** Published system identification of the Crazyflie: 0.072 s fitted from flight data, about 0.073 s read from the manufacturer's step response, 0.065 s in earlier work. I did not measure it.
- **Why show the policy its own commands?** With lag, the thrust the rotors are producing is a blend of what was asked for over the last few tenths of a second. The policy has no memory, so without that history it cannot know what its rotors are doing now. Work on the real vehicle found it essential. Here it added 7 points at the measured lag and 17 beyond it.
- **What surprised you?** That selection did half the work. A policy trained with instant motors becomes less tolerant of real ones the longer it trains, and the usual practice of keeping the final policy picks nearly the worst one.
- **Is 76% good?** It is 12 points below the ideal-simulator figure and nearly three times what the old recipe manages at this lag. It is also a number from a simulator with the wrong sensor, so the comparison between rows means more than the level.
- **What would you change next?** Widen the trained lag range, since performance fell off sharply past it. Then replace the range sensor with a model of the one the vehicle really carries, which is the larger gap.
