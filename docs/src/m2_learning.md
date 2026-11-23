# M2: Teaching it to fly through trees

_forest-flight walkthrough, milestone 2. How the flying problem is posed as reinforcement learning, why the first sensor design failed and what replaced it, how the policy was trained, and how we know the result is measured on forests it never saw._

## The problem as a loop

Reinforcement learning needs a problem posed as a loop. An agent sees an observation, picks an action, the world moves one step, and the agent receives a reward, a single number saying how well that step went. Repeat until the episode ends. The agent's job is to find a rule, called a policy, that maps observations to actions so that the total reward over an episode is as large as possible. Nobody tells it how to fly. It is only told, after the fact, how well it did.

Here the policy is a small neural network: two hidden layers of 128 units. One episode is one flight. A new forest is generated, the vehicle starts hovering at the origin, and the episode ends when it reaches the goal, hits something, leaves the flight volume, or runs out of its 15 seconds.

Posing the problem means choosing three things: what the policy sees, what it controls, and what it is rewarded for. Each choice is a design decision, and most of what can go wrong in reinforcement learning goes wrong here.

## What the policy sees

The observation is 44 numbers.

- Its velocity, 3 numbers, expressed in the body frame: how fast it is moving forward, sideways and upward as the vehicle itself would feel it.
- Which way is down, 3 numbers, also in the body frame. This encodes roll and pitch without any angles.
- Its spin rate, 3 numbers.
- The direction to the goal in the body frame, 3 numbers, and the distance, 1 number.
- The 27 range readings.
- Its own previous action, 4 numbers.

Two principles sit behind the list. The first is that everything is in the vehicle's own frame. A policy that sees "the goal is ahead and slightly left" has the same problem whichever compass direction it is facing, so one lesson learned covers every heading. Fed world coordinates, it would have to learn the same skill separately for north, south, east and west. The second principle is that, apart from the goal direction, every input is something a small drone could measure on board. That keeps the door open to hardware later.

The previous action is included so the policy can be smooth. Without it the network cannot know what it commanded a moment ago, and the reward term that penalises jerky commands would be punishing something it cannot see.

## What the policy controls

The action is 4 numbers, sent 50 times a second: total thrust, and the rates at which the body should roll, pitch and yaw. This is the same interface a human pilot has in "acro" mode on a racing drone.

The policy does not command rotor thrusts directly. A small inner loop runs at the full physics rate of 500 times a second and turns "rotate at this rate" into four rotor thrusts, using the same mixer as milestone 1. Making a body spin at a requested rate is a job that simple feedback does almost perfectly, so there is no reason to make a network relearn it. The network is left with the part that is hard: deciding how to rotate and how hard to push.

The thrust command is centred on hover. An action of zero means thrust equal to weight, so a policy that outputs nothing hovers in place. That matters at the start of training, when the network's outputs are small and random: the vehicle wobbles around a hover instead of dropping out of the sky, and early episodes last long enough to teach something.

### An aside on speed

That inner loop runs ten times for every decision the policy makes, millions of times over a training run. Written the obvious way with NumPy it was the bottleneck, because for a handful of numbers NumPy's per-call overhead costs more than the arithmetic. Rewriting those few lines in plain floating-point operations took the environment from about 2,000 to about 7,000 steps per second on one core, as measured at the time with the first sensor. A fast rewrite of control code is a classic place to introduce a bug, so a test flies the same 40 actions through the fast loop and through the reference controller and requires the final state to agree to nine decimal places.

## What the policy is rewarded for

- Progress: one point for every metre closer to the goal. This is the main signal, and it is available at every step.
- Arriving: a bonus of 5 for getting within 0.4 m of the goal.
- Crashing or leaving the flight volume: a penalty of 10, and the episode ends.
- Small costs for exceeding the speed limit, for flying sideways, for jerky commands, for large rotation commands, and for passing within half a metre of an obstacle.

The structure to understand is the difference between dense and sparse reward. If the only reward were the bonus for arriving, a new policy would have to reach the goal by accident before it ever learned anything, which in a forest would essentially never happen. The progress term gives it a gradient to follow from the first step. The risk of a dense reward is that the policy optimises the proxy instead of the goal. Here the proxy is closing distance, and the fastest way to close distance is to fly flat out in a straight line. That is exactly what the first policy learned.

## The first sensor failed, and why

The first design used a ring of 8 beams spaced 45 degrees apart, matching the simple range decks sold for small drones. We trained a policy in an empty field, where it learned to cross at full throttle, then continued its training in forests. After 700,000 further steps its success rate sat between 51 and 62 percent. The blind straight-line pilot scores about 57 percent at the same density. The policy had sensors and was doing no better than a pilot without them.

The cause is geometry, and it is worth being able to derive.

Two neighbouring beams separated by an angle theta are a distance apart that grows with range. At range d the gap between them is approximately:

```
gap = d * theta        (theta in radians)
```

A trunk of radius r can sit entirely inside that gap, touching neither beam, whenever the gap is wider than the trunk:

```
d * theta > 2 * r
```

Solving for d gives the range beyond which the trunk can be invisible:

```
d > 2 * r / theta
```

For the thinnest trunk in these forests, r = 0.08 m, and a 45 degree spacing, theta = 0.785 radians:

```
d > 2 * 0.08 / 0.785 = 0.20 m
```

So a thin trunk could hide between beams until it was 20 cm from the vehicle's centre. At several metres per second that is no warning at all. The policy was not failing to learn. It was being asked to avoid things it could not see.

![The same 16 cm trunk, 1.4 m ahead and 20 cm off the nose, squarely in the vehicle's path. The ring on the left misses it. The fan on the right catches it.](docs/figures/m2_beams.png)

The replacement is a forward fan: 21 beams across the forward 120 degrees, 6 degrees apart, plus 5 beams to the sides and rear and one pointing down. Running the same formula with theta = 6 degrees = 0.105 radians gives 1.5 m for the thinnest trunk. A test encodes the case in the figure.

Two task rules followed directly from the sensor. The beams reach 4 m, so there is a speed limit of 2.5 m/s, enforced as a cost that grows with the square of the excess. And because the dense beams face forward, there is a small cost for flying sideways or backward: flying nose-first is flying with eyes open.

This is the main lesson of the milestone. The failed run was cheap, and the temptation in that position is to train longer or adjust the learning algorithm. The evidence that pointed elsewhere was the comparison with the blind baseline. A policy that exactly matches a pilot with no sensors is not using its sensors, and the question becomes why not.

One consequence should be stated plainly. The fan is denser than the range deck on a stock Crazyflie. The earlier aim of matching off-the-shelf hardware was given up to make the task possible.

## Training

The algorithm is PPO, proximal policy optimization, from the Stable-Baselines3 library. In outline: run the current policy for a batch of steps and record what happened, estimate for each action whether it turned out better or worse than expected, and nudge the network to make the better actions more likely. The "proximal" part is a limit on how far one update may move the policy, which keeps a single bad batch from wrecking what has been learned. We used the library's implementation instead of writing our own because the algorithm is not the contribution here, and a well-tested implementation removes a whole class of bugs.

Every episode draws a new forest with a density chosen uniformly between 0 and 0.2 trees per square metre. Mixing empty fields with forests means the policy learns to fly and to avoid in the same run: the easy episodes teach basic flight early, and the hard ones are there as soon as it can use them.

![Success rate during training for the two seeds. Both pass 90% within the first million steps. The second seed is covered in milestone 3.](docs/figures/m2_training.png)

The run was 2.6 million steps on 4 parallel environments, about 21 minutes on 2 CPU cores.

## Measuring it honestly

A success rate measured on forests the policy trained on would be meaningless, because a network can memorise. The safeguard is built into the seeds. Forest seeds below 1,000,000 are for training and seeds from 1,000,000 upward are reserved for evaluation. The environment never draws a reserved seed on its own, and a test asserts that. Every number reported is on 200 reserved forests.

| Trees per m^2 | Blind straight line | Learned policy |
|---|---|---|
| 0.00 | 100.0% | 100.0% |
| 0.05 | 79.0% | 100.0% |
| 0.10 | 68.0% | 100.0% |
| 0.15 | 57.0% | 99.0% |
| 0.20 | 45.0% | 97.5% |
| 0.30 | 31.5% | 96.5% |

The last row is denser than anything in training, so it also tests whether the skill extends beyond the conditions it was learned in. It mostly does.

We also degraded the sensor at 0.15 trees per square metre. With noise of 0.2 m on every reading and 30 percent of beams returning nothing at each step, the policy still succeeded 99.5 percent of the time.

## What this milestone does not show

- The baseline is blind. Beating a pilot that cannot see is a low bar, and milestone 3 replaces it with a fair one.
- This is one training run. A second seed is in milestone 3.
- With 200 forests, a result near 97 percent is uncertain by roughly 2 points either way.
- The sensor noise is independent on every beam and every step, which averages out easily. A beam dead for a whole flight, or a constant bias, was not tested.
- There is no wind, drag or motor lag in the simulator.

## Questions to be ready for

- **Why reinforcement learning at all?** That is the right question, and milestone 3 takes it seriously by building the classical alternative and measuring both.
- **Why body-frame observations?** So that one learned behaviour applies at every heading, and so that the inputs are things the vehicle could measure.
- **Why thrust and body rates, not rotor thrusts or velocity commands?** Rotor thrusts make the network relearn a solved control problem. Velocity commands hide the vehicle's dynamics behind a controller and cap its agility. Thrust and rates sit between the two.
- **How did you know the first failure was the sensor and not the training?** The policy matched the blind baseline, and the gap formula showed a thin trunk was invisible beyond 20 cm.
- **How do you know it did not memorise the forests?** Evaluation seeds are disjoint from training seeds by construction, and the densest row is outside the training range.
- **What would you not claim?** That it would fly on hardware, that it is robust to sensor faults beyond the mild noise tested, or that one run proves the method.
