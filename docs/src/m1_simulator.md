# M1: The simulator and the hand-written pilot

_forest-flight walkthrough, milestone 1. How a quadrotor is modelled as one rigid body and four forces, how a hand-written controller turns "go there" into rotor thrusts, how the vehicle senses trees, and how we know each piece does what it claims._

## What the project is

The goal of forest-flight is a small quadrotor that flies to a point 10 m away through a forest it has never seen, using only what it can sense on board. Later milestones train a policy to do that and compare it with classical pilots. None of that means anything unless the world underneath is right, so this milestone builds the world: the vehicle, the physics, the sensors, the trees, and a controller simple enough to reason about by hand.

Everything runs in MuJoCo, a physics simulator built for robotics. We chose it for a practical reason. The large simulators that run thousands of copies on a graphics card need NVIDIA hardware, and the development machine is an Apple silicon laptop. MuJoCo runs natively there, and a vehicle this simple steps fast enough on a CPU.

## A quadrotor is one body and four forces

The vehicle is modelled as a single rigid body with a mass and three moments of inertia, which say how hard it is to spin about each axis. The numbers approximate a Crazyflie 2.x, a palm-sized research drone: 27 grams, rotors 3.25 cm from the centre along each axis. We say "Crazyflie-scale" and not "a Crazyflie model", because nothing here was fitted to a real one.

Each rotor does two things. It pushes the body along the body's own up axis, and it twists the body about that same axis, because spinning a propeller one way pushes the airframe the other way. Neighbouring rotors spin in opposite directions so that at equal thrust the twists cancel. The model captures this with one number per rotor, its thrust in newtons, and a fixed ratio between thrust and twist.

That is the whole vehicle. There are no propeller dynamics, no air drag and no wind. A rotor produces whatever thrust it is told to, instantly, up to a limit of 0.15 N. The limit matters: four rotors at full power give 2.27 times the vehicle's weight, so it can accelerate hard but not without bound.

Two conventions are worth fixing in memory because every later piece depends on them. The world frame has x forward, y left and z up. The body frame is the same set of axes glued to the vehicle. Position and velocity are reported in the world frame. Spin rate is reported in the body frame, which is how MuJoCo stores it for a free-floating body and how a real gyroscope measures it.

## The mixer: from four thrusts to one push and three twists

A pilot does not think in rotor thrusts. It thinks "push this hard, and rotate like this". The mixer is the small piece of linear algebra that translates between the two.

Call the four rotor thrusts f1 to f4, in the order front-right, back-right, back-left, front-left. The total push is their sum.

```
T = f1 + f2 + f3 + f4
```

A rotor on the left side lifts the left side, which rolls the body about its forward axis. Each rotor contributes its thrust times its sideways distance y from the centre.

```
torque_x = y1*f1 + y2*f2 + y3*f3 + y4*f4
```

A rotor at the front lifts the nose, which pitches the body about its left axis in the negative direction. Each rotor contributes its thrust times its forward distance x, with a minus sign.

```
torque_y = -(x1*f1 + x2*f2 + x3*f3 + x4*f4)
```

Each rotor twists the body about the up axis by a fixed fraction c of its thrust, with sign s = +1 or -1 depending on which way it spins.

```
torque_z = c * (s1*f1 + s2*f2 + s3*f3 + s4*f4)
```

Those four lines are one 4 by 4 matrix A, with the wrench (T, torque_x, torque_y, torque_z) equal to A times the thrust vector. The controller needs the opposite direction, so it inverts A once at start-up and multiplies. With the default parameters A is:

```
[  1        1        1        1      ]
[ -0.0325  -0.0325   0.0325   0.0325 ]
[ -0.0325   0.0325   0.0325  -0.0325 ]
[  0.006   -0.006    0.006   -0.006  ]
```

The design choice to defend is that this matrix is built from the same arrays that generate the simulated rotor positions. There is one source of truth, so the controller's idea of the vehicle cannot quietly disagree with the simulated vehicle. A test checks the link from the other end: it asks for a pure yaw torque and confirms the simulated body turns the right way and does not roll or pitch.

## The cascaded controller

The hand-written pilot is a cascaded controller, which means an outer loop that feeds an inner loop. The reason for the split is physical. A quadrotor can only push along its own up axis. To move sideways it must first tilt, and only then does part of its thrust point sideways. So "go there" becomes "accelerate like this", which becomes "tilt like this", which becomes torques.

**The position loop** compares where the vehicle is with where it should be and asks for an acceleration. It is a PD law, proportional to the position error and to the velocity error, plus a constant that cancels gravity.

```
a_des = kp * (p_target - p) + kd * (v_target - v) + (0, 0, g)
```

The proportional term is a spring pulling toward the target, and the derivative term is a damper that stops it oscillating. Gravity is added as feedforward: we know it is there, so we cancel it directly instead of waiting for an error to build up. The sideways part of the request is then capped so that it never asks for more than 35 degrees of tilt.

**The attitude target** is the orientation that would deliver that acceleration. The body's up axis should point along the desired acceleration, and the nose should point at the requested heading. Those two requirements fix a full orientation, written as a rotation matrix.

**The attitude loop** compares the current rotation matrix with the desired one and produces torques. It follows the geometric controller of Lee, Leok and McClamroch from 2010. The point of that method is that it measures orientation error directly on rotation matrices. The more familiar approach uses roll, pitch and yaw angles, which break down when the vehicle pitches to 90 degrees. Rotation matrices have no such corner.

```
e_R    = 0.5 * vee(R_des^T R - R^T R_des)
torque = -k_R * e_R - k_w * w + w x (J w)
```

The first line turns the mismatch between the two orientations into a three-number error. The second is again a spring and a damper, on orientation and on spin rate, plus a term that cancels the gyroscopic coupling a spinning body feels.

**The gains** come from one idea: the inner loop must be much faster than the outer one, or the outer loop is steering something that has not responded yet. The attitude loop is tuned to a bandwidth of 25 radians per second and the position loop works out to roughly 2.5, a factor of ten apart. The attitude gains are not hand-picked numbers. They are computed from the inertia so that each axis behaves like the same second-order system: stiffness J times bandwidth squared, damping 2 times 0.9 times bandwidth times J.

![A 1 m step forward from hover. The vehicle tilts to 27 degrees, reaches 90% of the step in 1.2 s, overshoots by under half a percent, and altitude moves by less than 1 cm throughout.](docs/figures/m1_step.png)

## Seeing: the range beams

The vehicle senses the world through laser range beams. Each beam is a ray fixed to the body that reports the distance to the first thing it hits, up to 4 m. A beam that hits nothing reads 4 m. In MuJoCo this is a rangefinder sensor on a "site", a marker attached to the body, and it measures along the site's z axis.

Two properties matter later. First, the beams are fixed to the body, so when the vehicle tilts, they tilt. Pitched nose-down, the forward beams point at the ground and report it. Second, a beam measures from the vehicle's centre and ignores the vehicle's own body, so the reading is the distance from the centre to the obstacle's surface. A test places a trunk of radius 0.2 m exactly 2 m ahead and checks that the forward beam reads 1.8 m.

The layout of the beams turned out to be the most important design decision in the project, and the first choice was wrong. That story belongs to milestone 2, where the evidence appeared.

## The forest

A forest is a set of vertical cylinders scattered over a rectangle. The generator takes a seed and a density in trees per square metre, and uses rejection sampling: propose a random position and radius, and keep the tree only if it breaks no rule. The rules are a minimum gap of 0.6 m between any two trunks, so that a path always exists, and clear circles around the start and the goal.

The property to defend is determinism. The same seed always produces the same forest, and a test asserts it. That is what makes evaluation honest later: "forest 1,000,042" is a specific forest that anyone can regenerate, and a result on it can be reproduced exactly.

## What flying blind looks like

The controller in this milestone does not use the beams at all. Given a list of waypoints it flies straight lines between them. On an open route it is accurate: after each 3.5 second leg of the demo route it is within 0.15 cm of the waypoint. In a forest it gets through only when the straight lines happen to miss every trunk.

![The same fixed route through two random forests. The controller tracks the route precisely and has no idea the trees are there. Across forest seeds 0 to 8 it crashed in two, seeds 1 and 7.](docs/figures/m1_route.png)

That is the baseline for everything that follows. The control problem is solved well enough. What is missing is perception and a decision about where to go.

## One engineering decision: the integrator

A simulator advances time in small steps, here 2 milliseconds, and the integrator is the rule for each step. The first version used fourth-order Runge-Kutta, which evaluates the physics four times per step for extra accuracy. Milestone 2 needs millions of steps, so we measured the alternative. MuJoCo's implicitfast integrator was about three times faster per step, and over a 6 second test manoeuvre the flown path differed from the Runge-Kutta path by at most 3.6 mm. For a vehicle that keeps tens of centimetres from obstacles, that difference is irrelevant, so implicitfast became the default. The integrator is a parameter, so the comparison can be rerun.

## How we know it works

Sixteen behaviour tests cover this milestone, and each one checks a physical claim, not a line of code.

- Four rotors at hover thrust hold the vehicle still. This checks mass, gravity and thrust agree.
- A pure yaw torque turns the body the right way and nothing else. This checks the mixer against the simulated rotor layout.
- The controller holds a hover within 2 cm, recovers from a shove of over 1 m/s, and reaches a waypoint within 5 cm.
- Flying into a tree registers as a collision.
- Beams read the right distance, follow the configured angles, and read the maximum when nothing is there.
- The forest generator is deterministic and respects its gap and clear-zone rules.

## Questions to be ready for

- **Why a cascaded controller and not one big controller?** Because the physics is cascaded. Position responds to tilt, and tilt responds to torque. Separating the loops lets each be tuned as a simple second-order system, as long as the inner one is much faster.
- **Why rotation matrices and not Euler angles?** Euler angles have a singularity at 90 degrees of pitch. The geometric controller has no such point, and the error it computes is well defined for any pair of orientations short of exactly opposite.
- **What is missing from the physics?** Motor lag, air drag, wind, ground effect and sensor delay. A policy trained here would not transfer to hardware without adding and randomising those.
- **How do you know the controller matches the vehicle?** The mixer is generated from the same parameters as the model, and a test drives the simulated body through it and checks the direction of the response.
- **Why trust a 2 ms step with a cheap integrator?** We measured it against the expensive one on the same manoeuvre and the paths agreed to 3.6 mm.
