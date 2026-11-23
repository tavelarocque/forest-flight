# forest-flight

A quadrotor that learns to fly through forests it has never seen, in simulation.

The vehicle is a Crazyflie-scale quadrotor in MuJoCo. It senses the world through a fan of
laser range beams, a coarse lidar. A policy trained with reinforcement learning reads
those ranges and flies to a goal 10 m away through randomly generated forests, and is
scored against a classical baseline on forests neither has seen.

## Results so far

Success rate over 200 held-out forests per row. Success means reaching the goal without
touching a tree or the ground. Every pilot flies the same 200 forests. The two learned
policies are the same training recipe with different random seeds, trained on densities
from 0 to 0.2.

| Trees per m^2 | Blind straight line | Classical gap pilot | Learned, seed 0 | Learned, seed 1 |
| --- | --- | --- | --- | --- |
| 0.00 | 100.0% | 100.0% | 100.0% | 100.0% |
| 0.05 | 79.0% | 100.0% | 100.0% | 100.0% |
| 0.10 | 68.0% | 99.5% | 100.0% | 100.0% |
| 0.15 | 57.0% | 97.0% | 99.0% | 99.0% |
| 0.20 | 45.0% | 94.5% | 97.5% | 99.0% |
| 0.30 (denser than training) | 31.5% | 91.0% | 96.5% | 96.0% |

Pooled over the three densest rows (600 forests): classical 94.2%, learned 97.7% and
98.0%. The learned policies also arrive sooner: about 3.9 s against 4.3 s for 10 m.

With degraded sensors at 0.15 trees per m^2 (200 forests each):

| Range noise (std) | Beam dropout | Classical gap pilot | Learned, seed 0 |
| --- | --- | --- | --- |
| 0.05 m | 0% | 98.5% | 99.0% |
| 0 m | 10% | 97.0% | 99.0% |
| 0.20 m | 30% | 95.0% | 99.5% |

Reproduce with:

```bash
python scripts/evaluate.py --model policies/forest_v1.zip policies/forest_v2.zip --density 0 0.05 0.1 0.15 0.2 0.3
python scripts/evaluate.py --model policies/forest_v1.zip --density 0.15 --noise 0.2 --dropout 0.3
```

### How to read this

- Sensing is what matters most. Either pilot that uses the range beams is far ahead of
  the blind one.
- The learned policy is ahead of the classical pilot by a few points in dense forest,
  and the two seeds agree with each other inside the training range. Outside it they do
  not: see the stress tests below. Below 0.15 trees per m^2 the two pilots are too close
  to separate with 200 forests.
- The classical pilot is about 100 lines with no training. It was tuned lightly: 4
  parameter settings tried, on training forests only. A better-tuned classical pilot
  might close the gap.

### What these numbers do not show

- With 200 forests, a result near 97% is uncertain by roughly 2 points either way.
- The noise is independent on every beam and every step, which is the easy kind. A beam
  that fails for a whole flight, or a constant bias, has not been tested.
- Every forest is the same kind: vertical trunks on flat ground, goal 10 m away.
- Simulation only, with no wind and no air drag. Nothing here has flown on hardware.

## Stress tests

The hypotheses and cells for these were written down before any flight, in
`docs/prereg_m4.md`. All 33 cells are reported in `docs/m4_stress.pdf`. The headline rows:

Denser forests (training covered 0 to 0.2):

| Trees per m^2 | Blind | Classical gap pilot | Learned, seed 0 | Learned, seed 1 |
| --- | --- | --- | --- | --- |
| 0.4 | 26.0% | 79.0% | 95.0% | 90.0% |
| 0.5 | 13.5% | 66.5% | 88.5% | 83.5% |
| 0.6 | 9.0% | 53.0% | 85.0% | 74.5% |
| 0.8 | 3.0% | 25.0% | 76.0% | 53.5% |

Beams dead for a whole flight, at 0.15 trees per m^2:

| Fault | Classical gap pilot | Learned, seed 0 | Learned, seed 1 |
| --- | --- | --- | --- |
| 5 random fan beams | 97.0% | 97.0% | 93.5% |
| Left half of the fan | 86.0% | 77.5% | 97.0% |
| 5 centre beams | 80.0% | 90.0% | 89.0% |

Higher speed, one separately trained policy per speed limit:

| Speed limit | Trees per m^2 | Classical gap pilot | Learned |
| --- | --- | --- | --- |
| 3.5 m/s | 0.15 | 93.5% | 98.0% |
| 3.5 m/s | 0.30 | 79.0% | 98.0% |
| 5.0 m/s | 0.15 | 95.5% | 95.0% |
| 5.0 m/s | 0.30 | 74.0% | 85.0% |

What they show:

- The learned policies degrade far more gracefully than the classical pilot as forests
  get denser, and policies trained for speed fly faster in dense forest with fewer crashes.
- Two policies from the identical recipe, within 1.5 points of each other inside the
  training range, differ by 22.5 points at 0.8 trees per m^2 and by 19.5 points with half
  the fan dead. Numbers outside the training range describe one training run, not the
  method, and need several seeds before they mean more than that.
- Four of the seven pre-registered predictions were wrong as stated. The scorecard is in
  the walkthrough.
- The classical pilot was frozen at settings chosen for sparse forest. Its fixed safety
  margin is what makes it stall in dense forest, and that was deliberately left unfixed.

## What was learned on the way

The first sensor was a ring of 8 beams, 45 degrees apart. A policy trained with it did no
better than the blind baseline. The reason is geometric: a 16 cm trunk fits in the gap
between two neighbouring beams until it is 20 cm away, so the vehicle could not see what
it was about to hit. The current sensor is a forward fan of 21 beams across 120 degrees
(6 degree spacing), plus 5 beams to the sides and rear, and one pointing down. Two task
rules came with it: a 2.5 m/s speed limit, because the beams only reach 4 m, and a small
cost for flying sideways, because the dense beams face forward.

## Walkthroughs

Each milestone has a prose walkthrough in `docs/` that explains the design choices, the
evidence for them, and what can and cannot be claimed: `m1_simulator.pdf`,
`m2_learning.pdf`, `m3_comparison.pdf` and `m4_stress.pdf`.

## Quickstart

Needs Python 3.11 or newer (the simulator requires it). On macOS the built-in `python3`
is older than that, so install a current one first, for example `brew install python@3.12`.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -e ".[train,dev]"

pytest                                                    # 37 tests
mjpython scripts/view.py --model policies/forest_v1.zip   # watch the policy fly
mjpython scripts/view.py --pilot gap                      # watch the classical pilot
mjpython scripts/view.py                                  # watch the blind baseline
python scripts/compare.py --model policies/forest_v1.zip  # top-down plot, compare.png
python scripts/train.py --density 0.0 0.2 --steps 2600000 --out runs/forest   # retrain
```

On macOS the viewer needs `mjpython`. On Linux and Windows use `python`. Add
`--density 0.3 --seed 5` to the viewer to pick a denser forest or a different one.

## How it works

- **Observation (44 numbers):** velocity, tilt, spin rate, direction and distance to the
  goal, the 27 range readings, and the previous command. All in the vehicle's own frame,
  and all things a small drone could measure on board apart from the goal direction.
- **Action (4 numbers, 50 times a second):** total thrust and roll, pitch and yaw rates.
  A fast inner loop turns the rate command into four rotor thrusts.
- **Reward:** distance closed toward the goal, a bonus for arriving, a penalty for
  crashing or leaving the flight volume, and small costs for speeding, flying sideways,
  jerky commands and passing close to obstacles.
- **Training:** PPO from Stable-Baselines3, 2.6 million steps, a new forest every episode
  with density drawn between 0 and 0.2.
- **Evaluation:** forest seeds from 1,000,000 up are never used in training. Every
  reported number is on those.

## Layout

```
forest_flight/
  model.py       physical parameters and sensor layout, generates the MuJoCo model
  controller.py  position and attitude controller (baseline), rate controller (inner loop)
  sim.py         step the physics, read state, ranges, collisions
  forest.py      seeded random forest generator
  env.py         the Gymnasium environment: observation, action, reward, episode rules
  evaluate.py    scoring harness
  pilots.py      classical pilots: blind straight line, and gap-seeking sense-and-avoid
  policy.py      load a trained policy
  stats.py       intervals, rank correlation and paired counts for reporting
scripts/
  train.py       train a policy
  evaluate.py    score pilots on held-out forests
  compare.py     plot the policy and both classical pilots flying the same forests
  view.py        3D viewer
  demo.py        milestone 1 demo: hand-written controller on a fixed route
  census.py      train the same recipe with many seeds and measure the spread (resumable)
  figures.py     regenerate the figures in docs/figures from the simulator and saved logs
  walkthrough.py render docs/src/*.md to the PDFs in docs/ (needs reportlab and DejaVu fonts)
policies/
  forest_v1.zip, forest_v2.zip   trained policies, seeds 0 and 1, 2.5 m/s limit
  forest_v3_speed35.zip, forest_v4_speed50.zip   policies trained at 3.5 and 5.0 m/s
  *.train.log                    their training logs
  eval_*.log                     raw evaluation output behind the results tables
docs/
  m1_simulator.pdf ... m4_stress.pdf                     prose walkthrough of each milestone
  prereg_m4.md, prereg_m5.md                             hypotheses written before the runs
  src/, figures/                                         their sources
results/         saved per-forest outcomes and summaries from larger runs
tests/           37 behaviour tests
```

## Conventions

- World frame: x forward, y left, z up. Body frame is the same when level.
- `pos` and `vel` are in the world frame. `omega` is in the body frame.
- `rot` is the 3x3 rotation matrix from body frame to world frame.
- Rotor order is front-right, back-right, back-left, front-left.
- Beam angles are measured from the nose, positive to the left. The down beam is last.
  A beam that hits nothing reads the maximum range (4 m).
- Parameters approximate a Crazyflie 2.x. The sensor is denser than a stock Crazyflie
  range deck.

## Roadmap

1. Several seeds per condition, so results outside the training range come with a spread.
2. Train with dead beams and denser forests in the mix, and see whether the spread closes.
3. A classical pilot whose safety margin shrinks in tight spaces, as a stronger baseline.
4. Paired statistics, since every pilot flies the same forests.
