# M14: A less kind simulator

_forest-flight walkthrough, milestone 14. Every result so far came from a simulator with instant motors, a perfect sensor and still air. This milestone flies the finished policies, unchanged, in one that is harsher. In sparse forest the learned policy shrugs off almost everything. In dense forest it does not: mild versions of all five effects together cost 10.6 points, just over the bar of 10 set in advance, and moderate versions cost 40. Wind and motor lag do the damage. Five of eight predictions held._

## The question

The project's headline is a policy that flies dense forest at 88% and ignores a blocked sensor. Both numbers were measured in a simulator that flatters the vehicle. Rotors give the thrust they are asked for at once. The range sensor refreshes fifty times a second and sees 4 m. There is no wind. The vehicle weighs exactly what its controller thinks it weighs.

None of that is true of hardware, and a flight engineer reading the result will ask how much of it is left when those assumptions go. This milestone answers that without changing the policies. Nothing was retrained and nothing was chosen again. The policies were flown as they are in a simulator with five effects added, so that if something breaks, the next step can be aimed at the thing that broke.

## What was changed

Five effects, each tried alone at three strengths and then all together.

| Effect | Low | Middle | High |
|---|---|---|---|
| Motor lag (time constant) | 20 ms | 40 ms | 80 ms |
| Sensor refresh | 25 a second | 17 a second | 10 a second |
| Sensor range | 3 m | 2 m | 1.5 m |
| Wind, as a share of the vehicle's weight, with gusts | 5% | 10% | 20% |
| Extra mass the controller does not know about | 5% | 10% | 20% |

These strengths are my choices of plausible sizes. They are not measurements of a real vehicle, so "low" is a label and not a claim about hardware.

Four pilots flew 200 new forests under every condition, at density 0.15 (inside the training range) and 0.80 (far outside): the ten policies the project would ship, the last snapshots of the same ten runs, the ten policies trained without blocked beams, and the classical gap-following pilot. Wind is set by the forest, so every pilot meets the same wind in the same forest.

Before any of this, flights with all five effects off were checked to be bit for bit identical to flights before the effects existed.

## In sparse forest, almost nothing matters

| Condition, density 0.15 | Final policy | Classical pilot |
|---|---|---|
| Ideal | 99.7 | 98.5 |
| Everything, low strength | 99.5 | 94.0 |
| Everything, middle strength | 98.0 | 74.5 |
| Everything, high strength | 19.4 | 0.0 |

Inside its training range the learned policy loses 0.2 points to the low strength and 1.7 to the middle one. Taken alone, a sensor refreshing five times slower costs 0.3 points, a sensor that sees 1.5 m instead of 4 m costs 1.5, and a vehicle 20% heavier than the controller believes costs nothing.

Two things do break it. At 80 ms of motor lag it completes 55% of flights, and with wind at 20% of its weight, 88%. With everything at the high strength it completes 19%.

I predicted the learned policy would be more brittle than the classical pilot. It is the other way round. With everything at the middle strength the classical pilot loses 24 points where the learned policy loses 1.7, and at 80 ms of motor lag the classical pilot completes no flights at all. Its controller was tuned by hand for instant motors, and it shows. The one exception is wind, where the classical pilot loses 3 points at the high strength and the learned policy 11. The likely reason is that a controller tracking a velocity command pushes back against a steady shove, and a policy that has never felt one does not. That was not tested.

## In dense forest, it adds up

![Success against the strength of each effect, alone and together. Top row: density 0.15. Bottom row: density 0.80.](docs/figures/m14_ladder.png)

| Condition, density 0.80 | Final policy | Points lost |
|---|---|---|
| Ideal | 88.2 | |
| Everything, low strength | 77.6 | 10.6 |
| Everything, middle strength | 47.5 | 40.6 |
| Everything, high strength | 0.3 | 87.8 |

The pre-registered bar for "survives a mildly realistic simulator" was no more than 10 points lost in dense forest with everything at the low strength. The loss was 10.6, with a standard error of 0.8. That is a miss, by a margin smaller than the measurement can resolve, and the verdict stays as written: not supported. The policy still flies 78% of dense forests under mild realism and that should be said alongside it.

At the middle strength the answer is not close. The policy loses 40 points and completes fewer than half its flights.

The single effects show where it goes.

| Effect at the middle strength | Points lost at density 0.80 |
|---|---|
| Wind, 10% of weight | 20.4 |
| Motor lag, 40 ms | 12.4 |
| Sensor refresh, 17 a second | 5.8 |
| Sensor range, 2 m | 2.2 |
| Extra mass, 10% | 0.7 |

These add up to 41.5, and everything together costs 40.6, so at this strength the effects simply stack. I predicted sensor range would cost the most. It costs nearly the least. A likely reason is that a policy flying at 2.5 m/s does not need to see 4 m ahead, and in dense forest most of what matters is closer than 2 m anyway.

What costs the most is anything that moves the vehicle somewhere the policy did not send it. Wind pushes it sideways. Motor lag makes it arrive late at every turn. In sparse forest there is room to absorb that. In dense forest the gaps are narrow, and the failure is a crash: with wind at 10% of weight, crashes go from 11.5% of flights to 31.8%.

## Does choosing the snapshot still pay?

On these new forests in the ideal simulator, the chosen snapshot beats the last snapshot of the same runs by 16.1 points at density 0.80. That is the selection result on a fourth set of forests.

With everything at the low strength the advantage is 14.2 points, so the answer to the pre-registered question is yes. With everything at the middle strength it is 2.4 points with a standard error of 5.3, which is nothing. A snapshot that was better at threading dense forest in an ideal simulator is not better once the vehicle is being blown about.

One follow-up check found something sharper, and it is exploratory. With 80 ms of motor lag in the training range, the ten chosen snapshots score between 8% and 97%, and the last snapshots of the same runs score between 60% and 98%. The chosen snapshots are 33 points worse on average. Tolerance of motor lag is another skill that varies between snapshots, nobody selected for it, and selecting for dense forest appears to have selected against it. This is the lesson of milestone 11 again: a validation set protects against what it contains.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| T1: selection holds on new forests in the ideal simulator | Held | +16.1, standard error 4.9 |
| T2: everything at low strength is survivable | Wrong | 99.5% in range, 10.6 points lost in dense forest against a bar of 10 |
| T3: everything at middle strength is not | Held | 40.6 points lost |
| T4: selection still pays at low strength | Held | +14.2, standard error 5.6 |
| T5: sensor range costs the most | Wrong | wind 20.4, motor lag 12.4, sensor rate 5.8, range 2.2, mass 0.7 |
| T6: 10% extra mass is nearly free | Held | 0.1 and 0.7 points |
| T7: the learned policy is more brittle than the classical pilot | Wrong | 1.7 points lost against 24.0 |
| T8: no effect helps | Held | none |

Five of eight. Two of the three misses were predictions about which thing would be worst, and both were wrong in an informative direction. The third is the headline, and it missed by 0.6 points.

## Limits

- **The strengths are not calibrated.** Without measurements from a real vehicle, nothing here says whether hardware sits nearer "low" or "middle". That one unknown decides how to read the whole milestone.
- **Simple models.** A first-order lag, a held reading, a hard range cut-off, a horizontal force and a mass offset. Delay in state estimation, ground effect, battery sag and beam width are not modelled.
- **No retraining.** This measures how brittle these policies are. It says nothing about how robust a policy trained with these effects could be.
- **One classical pilot,** so its losses have no standard error across runs.
- **The motor-lag finding about chosen snapshots is exploratory.**
- **Still a simulation.** Passing this would not have been evidence about real flight, and failing it is not either.

## What can be claimed now

- Inside its training range the learned policy is robust to every effect tested at low and middle strength, losing under 2 points with all five together, and it is far more robust than the classical pilot except to wind.
- Sensor range, sensor refresh rate and unknown extra mass matter little. Halving the sensor's range costs about 2 points in dense forest.
- The dense-forest result depends on the vehicle going where it is sent. Wind and motor lag at moderate strength take 20 and 12 points from it, and all five effects together take 40.
- Choosing the snapshot still gains 14 points under mild realism and gains nothing under moderate realism.

## What cannot be claimed

- That the 88% dense-forest figure would hold on hardware, or in any simulator with wind and motor lag.
- That the result "survives a mildly realistic simulator". It missed the bar set for that.
- That these policies are robust to disturbances. They were never trained with any.

## Questions to be ready for

- **Would this fly on a real Crazyflie?** Unknown, and this milestone is the reason I can say what it would depend on. In open space, probably the policy copes: it loses under 2 points to moderate versions of every effect. In dense forest it would depend on wind and motor response, and it has been trained against neither.
- **What surprised you?** That sensor range barely matters and that the learned policy is tougher than the classical pilot. I predicted the opposite of both.
- **Why does wind hurt the learned policy more than the classical pilot?** Probably because the classical pilot tracks a velocity command, so a steady push gets corrected, while the learned policy outputs thrust and turn rates with no memory and nothing in its training ever pushed it. I have not tested that explanation.
- **You missed your own bar by 0.6 points. Why not call it a pass?** Because the bar was written before the run so that I could not do that. The honest summary is both halves: it missed, and narrowly.
- **What is the fix?** Train with wind and motor lag varied from flight to flight, and put those conditions in the validation set. Both lessons come from earlier milestones: a visible disturbance can be trained in, and a validation set protects against what it contains.
- **Why measure before retraining?** Because I would have aimed at the wrong thing. I expected sensor range to matter most and would have spent the training on it.
