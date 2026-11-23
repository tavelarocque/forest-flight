# M3: The fair comparison

_forest-flight walkthrough, milestone 3. Why beating a blind pilot proves little, how a classical pilot that uses the same sensors was built and tuned without contaminating the test, what the four-way comparison shows, and exactly what can and cannot be claimed from it._

## Why milestone 2 was not enough

Milestone 2 ended with a learned policy at 96 to 100 percent success against a blind pilot at 31 to 100 percent. That comparison answers one question: does sensing help? It says nothing about whether learning helps, because the two pilots differ in two ways at once. One has sensors and the other does not. One was trained and the other was written by hand.

A comparison is only informative when it changes one thing. So this milestone adds the missing pilot: written by hand, with no training, reading exactly the same range beams as the policy. If that pilot does as well as the policy, then the work of milestone 2 was unnecessary, and it is better to find that out than to avoid looking.

## The classical pilot

The new pilot is a reactive planner in the family of gap-following and vector field histogram methods. "Reactive" means it has no map and no memory beyond its previous heading. It looks at the current beam readings, picks a direction, and repeats 50 times a second. It then hands that direction to the milestone 1 controller, so the flying itself is the same code as the blind pilot. The only difference between the two classical pilots is the decision about where to go.

Each planning step has four parts.

**Turn readings into obstacle points.** Every beam that hit something marks a point in space: a known direction and a measured distance. Beams that hit nothing are ignored.

**Reject the ground.** The beams are fixed to the body, so when the vehicle pitches forward to accelerate, the forward beams point downward and hit the ground. Untreated, the pilot would see a wall appear every time it sped up, brake, level out, see the wall vanish, and speed up again. The fix uses something the pilot already knows, its own tilt. A beam pointing downward at a known slope from a known height should meet flat ground at a predictable distance:

```
expected_ground_distance = height / (downward slope of the beam)
```

Any reading within 15 cm of that distance is treated as ground and discarded. A test pitches the vehicle 29 degrees nose-down over an empty field, confirms the forward beam does see the ground, and checks that the pilot still plans full speed ahead.

**Score candidate headings.** The pilot tests 25 headings across the forward 120 degrees, 5 degrees apart. For each one it asks how far it could travel in a straight line before any obstacle point came within 0.35 m of its centre. That margin is the vehicle's own radius plus room for error, and it is the standard trick of inflating obstacles so the vehicle can be treated as a point. A heading is "clear" if nothing blocks it for 2.5 m, or for the remaining distance to the goal if that is shorter.

**Choose and commit.** Among the clear headings, it takes the one closest to the direction of the goal, with a small preference for staying near its previous choice. That preference is hysteresis. Without it, a pilot facing a tree dead ahead can flip between "go left" and "go right" on alternate steps and fly straight into the trunk. If no heading is clear, it takes the least blocked one. Speed is set from the free distance ahead, so it slows as space runs out, and the nose is pointed along the chosen heading so the dense beams look where the vehicle is going.

The whole pilot is about a hundred lines. A test plants one trunk squarely on the line from start to goal and checks that the blind pilot crashes into it and the gap pilot goes around.

## Tuning without cheating

The pilot has two parameters that matter: the clearance margin and the planning horizon. Choosing them by trying values on the test forests and keeping the best would be the classical-pilot version of training on the test set. The reported number would be the best of several tries, which is biased upward.

So tuning used training forests only, seeds 0 to 99, at the hardest density of 0.3. Four settings were tried, scoring 89, 86, 85 and 81 percent. The first one tried was the best and was kept. The count matters and is reported for two reasons. It shows the classical pilot was not tuned against the held-out forests at all. It also shows it was tuned lightly. A pilot that had four settings tried is not a pilot at the limit of what classical methods can do.

## The second seed

Training a neural network involves randomness: the initial weights, the order of forests, the exploration noise. A single run that works might be a lucky draw. The cheapest check is to repeat the entire run with a different random seed and see whether the result holds. The second policy used the identical recipe with seed 1.

## Results

All four pilots flew the same 200 held-out forests at each density.

| Trees per m^2 | Blind | Classical gap pilot | Learned, seed 0 | Learned, seed 1 |
|---|---|---|---|---|
| 0.00 | 100.0% | 100.0% | 100.0% | 100.0% |
| 0.05 | 79.0% | 100.0% | 100.0% | 100.0% |
| 0.10 | 68.0% | 99.5% | 100.0% | 100.0% |
| 0.15 | 57.0% | 97.0% | 99.0% | 99.0% |
| 0.20 | 45.0% | 94.5% | 97.5% | 99.0% |
| 0.30 | 31.5% | 91.0% | 96.5% | 96.0% |

![Success against forest density for all four pilots. The shaded region is denser than any forest either learned policy trained on.](docs/figures/m3_density.png)

Three things stand out.

**Sensing is most of the story.** The gap between the blind pilot and either sensing pilot is tens of points. The gap between the two sensing approaches is a few points. A hundred lines of geometry with no training recovers most of what the learned policy achieves.

**The learned policies are ahead in dense forest, by a little.** Pooling the three densest rows gives 600 forests per pilot. The classical pilot succeeded on 94.2 percent, and the learned policies on 97.7 and 98.0 percent. They are also quicker, about 3.9 seconds against 4.3 for the same 10 m.

**The two seeds agree.** They are within 1.5 points of each other on every row, which is inside the noise of the measurement.

With degraded sensors the difference is larger. At 0.15 trees per square metre with 0.2 m of noise on every reading and 30 percent of beams dropping out at each step, the learned policy held at 99.5 percent and the classical pilot fell to 95.0. That fits how each one works. A dropped beam reads as empty space, and the classical pilot believes each reading literally, so a dropped beam can erase the one obstacle point that mattered. The policy was never trained with dropout either, but a network that blends 27 readings is less sensitive to any single one.

## How sure are these numbers

Each figure is a proportion out of 200, and a proportion measured on a finite sample has a margin of error. The usual estimate of the standard error is:

```
se = sqrt( p * (1 - p) / n )
```

For the classical pilot at density 0.30, p = 0.91 and n = 200:

```
se = sqrt( 0.91 * 0.09 / 200 ) = 0.020
```

So that 91 percent is really "91, give or take about 2 points for one standard error, 4 for two". By the same formula the learned policy's 96.5 is uncertain by about 1.3. A 5.5 point difference between two numbers with those errors is suggestive on its own row and not conclusive.

Pooling helps because n grows. Over 600 forests the classical pilot's 94.2 has a standard error of about 1.0, and the learned 97.7 about 0.6. The difference of 3.5 points is then roughly three times its own standard error:

```
se_diff = sqrt( 0.010^2 + 0.006^2 ) = 0.011
3.5 / 1.1 = about 3
```

That is enough to say the difference in dense forest is very likely real. It is not enough to rank the pilots on any single row below 0.15, where they are within a point of each other. Two caveats belong with this calculation. The pilots flew the same forests, so a paired analysis would be sharper than this unpaired one. And the three densities were chosen after seeing the table, so the pooled figure is a description of this data, not a pre-registered test.

## What the flights look like

![Four dense held-out forests. Red is blind, orange is the classical pilot, blue is the learned policy. A cross marks a crash.](docs/figures/m3_flights.png)

The paths show the difference in character. The classical pilot holds its line until something blocks it, then turns sharply. The learned policy tends to start drifting toward open space earlier and takes smoother lines. The classical pilot also slows down whenever the free distance ahead shrinks, by design, which accounts for at least part of its longer flight times. Forest 11 is the important panel: the classical pilot gets through and the learned policy does not. It commits to a gap that closes, and by the time the trunk appears it cannot turn away. The policy is not strictly better. It is better on average.

## What can be claimed

- A learned policy reaches 96 to 100 percent success on held-out random forests in simulation, including forests denser than it trained on.
- It is a few points ahead of one lightly tuned classical pilot in dense forest, consistently across two training seeds, and degrades less under the sensor noise tested.
- Most of the benefit over flying blind comes from sensing, not from learning.

## What cannot be claimed

- That reinforcement learning beats classical methods. One classical pilot had four settings tried. A planner with a short memory, or simply better tuning, could close a 3 to 5 point gap.
- That any of this holds on hardware. The simulator has no wind, drag, motor lag or sensor delay.
- That the policy is robust to sensor faults. Only independent, per-step noise and dropout were tested.
- That the result generalises beyond this kind of forest: vertical trunks on flat ground, a goal 10 m away.

## Questions to be ready for

- **Why build the classical pilot if the learned one already worked?** Because without it the result could not distinguish "learning helps" from "sensors help". It turned out sensors are most of it.
- **Is the comparison fair to the classical pilot?** Same sensor readings, same noise, same forests, same speed limit, same low-level flight code. It is unfair in one direction: the policy had 2.6 million steps of optimisation and the classical pilot had four settings.
- **How did you avoid tuning on the test set?** Evaluation forests come from a reserved range of seeds. The policy never trained on them and the classical pilot was tuned only on training seeds.
- **Is the difference statistically meaningful?** In dense forest, pooled over 600 forests, the gap is about three standard errors. On individual rows at lower density it is not distinguishable.
- **Where does the learned policy fail?** It sometimes commits to a gap that closes, as in forest 11. The classical pilot's failures have not been studied yet, and they should be.
- **What would you do next?** Push both until they break: raise the speed limit and the density and plot success against each, then test a beam that is dead for a whole flight.
