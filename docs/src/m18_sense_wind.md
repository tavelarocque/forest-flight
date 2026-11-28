# M18: Can the policy sense the wind, and would it help if it could?

_forest-flight walkthrough, milestone 18. Two milestones left wind costing the policy about 10 points in dense forest, and ruled out training time as the cause. The explanation still standing was that the policy cannot tell it is being pushed. This milestone tested that with a policy that is simply told the wind, and it is right: told the wind, the policy loses 1.7 points to a 10% wind where the ordinary policy loses 9.9. The practical attempt, a short history of the vehicle's own velocity, did something different from what I asked of it. It made a better flier in every condition and left the cost of wind almost untouched. Seven of eight predictions held, and one of my own readouts gave a misleading yes._

## The question

A wind of 10% of the vehicle's weight costs the best policy about 10 points in dense forest. Milestone 16 showed that training in wind does not remove that cost, and milestone 17 showed that training for longer does not either.

The explanation left standing was about what the policy can know. It has no memory. It sees its velocity now and its last eight commands, and nothing that says the air is moving. So it can only react to drift the wind has already caused, and in dense forest a little drift is a crash.

That explanation makes two separate claims, and they need separate tests. The first is that knowing the wind would help. The second is that the policy can work the wind out from what a vehicle does have. If I had only tested the second and it had failed, I could not have said which claim was wrong.

## What was changed

Three groups on the same recipe and the same training budget of 2.6 million steps.

- **Nothing added.** Twenty runs that already existed, from milestones 16 and 17. This is the policy as it was.
- **Velocity history.** Ten new runs where the policy also sees its own velocity at the seven control steps before the current one, 160 ms in all.
- **Told the wind.** Ten new runs where the policy is given the wind force on it exactly. No real vehicle has this. It is a diagnostic that marks the upper limit: no way of sensing the wind can do better than being told it.

Using twenty existing runs as the baseline cost only flying time and halves the noise on that side of every comparison. The two halves of that baseline agree with each other, 61.0% and 58.0% in the 10% wind, so pooling them is sound.

## What each addition did

| Added to what the policy sees | Dense forest, calm | Wind 10% | Wind 20% | What a 10% wind costs | What a 20% wind costs |
|---|---|---|---|---|---|
| Nothing | 69.3 | 59.5 | 38.2 | 9.9 | 31.2 |
| Velocity history | 76.1 | 68.5 | 46.4 | 7.5 | 29.8 |
| Told the wind (diagnostic) | 70.0 | 68.3 | 61.5 | 1.7 | 8.5 |

Success in percent at density 0.80 on the test forests, the snapshot chosen from each run, 70 ms of motor lag. The cost of a wind is the calm-air score minus the windy one for the same snapshots.

![Left: each group in calm air, in a 10% wind and in a 20% wind, with standard errors over its runs. Right: success in the 10% wind for every snapshot during training.](docs/figures/m18_sense.png)

The two additions reach almost the same score in the 10% wind, 68.5% and 68.3%. They get there in completely different ways, and the table shows it once the calm-air column is read beside the windy one.

**Being told the wind removes the cost of wind.** In calm air this group is no better than the ordinary policy, 70.0% against 69.3%. In a 10% wind it barely drops. The cost falls from 9.9 points to 1.7, which is 83% of it gone, and dealing the thirty runs into random groups produced a change that large 4 times in 20,000. At 20% wind the difference is larger still: 61.5% against 38.2%, with the cost down from 31.2 points to 8.5. A policy that knows the push can lean into it before it drifts.

So the explanation is right. What holds the policy back in wind is that it does not know the wind.

**The velocity history makes a better flier, and does little about wind.** This group is 6.8 points better in calm air, 9.1 better in the 10% wind, 8.2 better in the 20% wind and 8.0 better at 110 ms of motor lag. It is better by about the same amount everywhere. Its cost of a 10% wind is 7.5 points against 9.9, a change that random deals match about one time in six. At 20% wind its cost is 29.8 against 31.2, which is nothing.

That is not what I built it for. I expected the history to let the policy feel a steady push. The numbers say it mostly did not learn to do that in 160 ms. What it did learn is to fly better in general, and the right panel of the figure shows a second thing I did not predict: it learns much faster. After one snapshot it completes 13% of dense-forest flights in wind where the others complete 1%, and after four it is at 55% against 20%.

I can say what probably explains that and I have not tested it. With several velocities in view the policy can see its own acceleration, which tells it how the vehicle is answering its commands through the motor lag. That would help in every condition, which is the pattern in the table.

## A readout that said yes and should not have

I wrote two readouts before the run. The first was "not being able to sense the wind is what holds the policy back", supported if the told group gained at least 5 points in wind and had at most half the wind cost. Both held, and that readout is sound.

The second was "a velocity history is enough to sense it", supported if the history gained at least half of what being told the wind gained, measured in the 10% wind. The history gained 9.1 and the told group 8.9, so by my own rule the answer is yes, at 102%.

That answer is wrong, and the rule is why. It compared scores in wind only. A gain that is just as large in calm air is not evidence of sensing wind, and the rule could not tell the difference. The measure that does tell the difference is the cost of wind, and on that the history removes 24% where being told removes 83%.

I am reporting the pre-registered readout as it came out, because that is the discipline, and saying plainly that it does not mean what it says. This is the third time a rule I wrote in advance has given an answer that does not mean what it says: a fallback rule in milestone 12, a "share recovered" in milestone 15, and now this. The lesson is the same each time. State the pass mark on the quantity the claim is about.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| V1: told the wind, at least 5 points gained in dense forest with wind at 10% | Held | +8.9, standard error 3.6 |
| V2: told the wind, the wind costs no more than half what it costs the ordinary policy | Held | 1.7 against 9.9 |
| V3: the velocity history gains at least 3 points there | Held | +9.1, standard error 3.8 |
| V4: being told the wind is at least as good as the history there | Wrong | 0.2 below, standard error 4.0 |
| V5: told the wind, at least 8 points gained with wind at 20% | Held | +23.4, standard error 3.3 |
| V6: neither addition costs more than 4 points in calm air | Held | history +6.8, told +0.7 |
| V7: nothing lost in sparse forest or with a blocked sensor | Held | 98.7% and 98.9%, 10 of 10 runs in both groups |
| V8: the two halves of the baseline agree within 8 points | Held | 3.0 apart |

Seven of eight. V4 missed by a fifth of a point, with the two groups level. It is recorded as wrong.

V3 held for a reason other than the one I gave. I predicted the history would gain in wind because it would sense the wind. It gained in wind because it gained everywhere.

## Limits

- **The told group is a diagnostic.** Its scores are not something the project has reached. A real vehicle would have to estimate the wind, and nothing here says how well that can be done.
- **The simulated wind is easy to describe.** It is one horizontal force with slowly changing gusts. Being told that force is being told everything. Real air near trees is not one number.
- **The velocity the policy sees is exact.** A real vehicle estimates its velocity with error, and a history of small velocity changes is the first thing that error would blur. The gain from the history may not survive that.
- **One history length.** 160 ms did not sense the wind. A longer history might.
- **Why the history helps is untested.** The explanation above is a guess that fits the pattern.
- **Ten runs in each new group.** The history's gain in calm air, 6.8 points, is matched by random deals about one time in six. Its gain in wind is firmer, about one in thirty-five.
- **The run was interrupted.** The Mac restarted with 3,025 of 3,600 cells flown. The script resumed and flew only the missing 575. The results file was checked first: every saved cell was complete and none is repeated.
- **Still not the real vehicle.** 21 forward beams, more spare thrust than figures reported for the real one, and wind strengths chosen by hand.

## What can be claimed now

- Not knowing the wind is what costs the policy in wind. Given the wind force, it loses 1.7 points to a 10% wind in dense forest where the ordinary policy loses 9.9, and 8.5 points to a 20% wind where the ordinary policy loses 31.2.
- A 160 ms history of the vehicle's own velocity improves the policy in every dense-forest condition tested: 76% in calm air, 69% in a 10% wind, 46% in a 20% wind, 73% at 110 ms of lag. It also learns faster.
- That history is the best recipe so far that a vehicle could actually use, at half the training budget of milestone 17.

## What cannot be claimed

- That the policy can sense wind. The history removed about a quarter of the cost of a 10% wind, which is within chance, and none of the cost of a 20% wind.
- 68% in wind for the told group as a result. It is an upper limit from an input no vehicle has.
- That the history's gain would hold with a real velocity estimate.
- Anything about real wind, or a real vehicle.

## Questions to be ready for

- **Why test a policy that is told the wind, if no vehicle can have that?** To separate two questions. If knowing the wind had not helped, building a way to sense it would have been wasted work. It helped a lot, so the work is worth doing, and the told group now gives a ceiling to measure any estimator against.
- **The history scored the same as the told group in wind. Why is that not success?** Because it scored higher in calm air by nearly as much. It is a better policy that still loses about as many points to wind as before. Wind sensing shows up as a smaller gap between calm and windy, and that gap barely moved.
- **Why did the history help at all?** I have not tested it. My guess is that seeing several velocities lets the policy see its own acceleration, which helps it handle the motor lag.
- **One of your readouts was wrong. Which one, and what did you do about it?** The one about whether a history is enough. Its rule compared scores in wind only, so a gain in every condition passed it. I reported the rule's answer as it came out and then said why it does not mean what it says.
- **What would you change next?** Build an estimator of the wind from signals a vehicle has, and feed its estimate to the policies that were trained on the true wind, with no retraining. The told group shows what a perfect estimator is worth, so the experiment measures how much of that a real one keeps.
