# forest-flight

An autonomous quadrotor navigation stack in MuJoCo, trained with reinforcement learning,
hardened for wind, motor lag, aerodynamic drag and sensor faults, ported to dependency-free
C++20, and run unchanged on the PX4 autopilot in software-in-the-loop with Gazebo, across 34
pre-registered milestones.

The vehicle is a Crazyflie-scale quadrotor that senses obstacles through a 21-beam forward
laser range fan (plus 5 side/rear beams and 1 downward beam) and flies to a goal 10 m away
through unseen random forests.

## System at a glance

Inside its training range (0 to 0.20 trees/m^2), a single PPO run already reaches 99%
success. The work in this repo is everything outside that range: 4x denser forests, real
70 ms motor lag, aerodynamic drag, 20% wind, noisy/drifting velocity estimates, mid-flight
sensor faults, and a verified C++20 flight stack.

| Capability (M25 `unified` last snapshot, 10 runs, 200 sealed forests/run) | Result | Range across 10 runs | Milestone |
| --- | --- | --- | --- |
| Dense forest (0.80 trees/m^2), calm, 70 ms lag, drag 0.25 s^-1, IMU wind est. | 85.3% | 81.0% to 91.0% | M25 |
| Dense forest (0.80), 10% wind / 20% wind (70 ms lag, drag, IMU) | 80.8% / 72.0% | 72.5% to 89.5% / 62.0% to 80.0% | M25 |
| Dense forest (0.80), 10% wind at 110 ms motor lag (beyond 70 ms nominal) | 77.3% | 72.2% to 87.2% (4-cond avg) | M25 |
| Sparse forest (0.15), 10% wind / left 5 range beams blocked | 99.5% / 99.1% | 10 of 10 runs >= 90% blocked | M25 |
| Zero-shot noisy + biased policy velocity (0.05 m/s noise + 0.10 m/s bias, 20% wind) | 65.6% | 56.5% to 73.5% | M26 |
| Three-way wind fault isolation (`isolate_v2`): false trips in normal air | 0.0% | 0.0% across 4,000 flights | M30 |
| `isolate_v2` mid-flight IMU flip (1.5 s) / ref flip (`-vel`) / dual fault | 67.0% / 63.9% / 49.9% | 60.5% to 73.5% / 59.0% to 70.0% / 42.0% to 56.5% | M30 |
| `isolate_v2` dual-fault end-of-flight wrong-latching (vs 27.7% M28 v1) | 6.8% | matches 50.2% blank floor | M30 |
| Zero-shot VIO boundaries (0.80, 20% wind): drift 0.05 / 0.20; 0.5 s freeze / zero | 72.2% / 50.4%; 61.1% / 18.2% | 62.0% to 83.0% / 39.5% to 58.5% | M32 |
| C++20 `unified` stack: differential tests, planted bugs caught, 50 Hz laptop step | 14/14, 14/14, 27.26 us mean / 44.17 us p99 | 0.22% of 20 ms (Apple Silicon laptop, not MCU) | M32 |
| Same C++20 stack in PX4 v1.18.0 SITL with Gazebo (x500, Froude scale s = 5, calm, no retraining), 0.15 / 0.30 trees/m^2 | 96% / 92% | 50 sealed forests each; MuJoCo 100% / 100%; gap pilot 98% / 86% | M34 |

![Side-by-side C++20 unified flight stack in a dense windy forest (0.80 trees/m^2, 20% wind, 70 ms lag, drag 0.25 s^-1) with a mid-flight IMU sign-flip at 1.5 s. Left: unmonitored, crashes after 2.1 s. Right: with M30 isolate_v2, trips at 1.60 s, isolates the healthy velocity-differenced reference, and reaches the goal after 3.9 s.](docs/figures/demo_unified.gif)

Single-flight illustration on seed `37,000,001` (picked as the first matching forest from
seed `37,000,000` via `python scripts/demo_unified.py --find 40`, using exported weights
`cpp/weights/unified_run_15000.bin`). One flight shows the mechanism; the aggregate rates
across 10 policies and 200 sealed forests per run are in the table above and in
`docs/m30_wind_isolation_v2.pdf`.

### What made it work

- **Unified training recipe (M13 to M25):** combining blocked-edge range beams, wide motor
  lag randomization (30 to 130 ms) with an 8-step command history, an 8-step velocity
  history (160 ms), clean wind input with 1 in 5 flights blank, linear aerodynamic drag
  (0.25 s^-1), and linear PPO learning-rate decay (3e-4 to 0 over 5.2M steps) produces a
  policy whose final snapshot matches checkpoint selection (`unified`, 85.3% calm and
  72.0% in 20% wind at 0.80 density under IMU estimation).
- **Dissimilar-sensor wind fault isolation (M24, M27, M28, M30):** a primary body-frame
  accelerometer wind estimator (`AccelWindEstimator`), an independent velocity-differenced
  reference (`WindEstimator`), and a third tilt-equilibrium arbiter (`TiltWindEstimator`)
  detect and isolate single-sensor faults with 0.0% false trips in normal flight, while
  continuous unlatching (`isolate_v2`) cuts simultaneous dual-fault wrong-latching to 6.8%.
- **Dependency-free C++20 flight stack (M6, M32):** `cpp/` implements the inner-loop rate
  controller, classical gap pilot, all three wind estimators, `WindConsistencyMonitor`
  with unlatching, `RangeMemoryFilter`, 96-float `UnifiedObsBuilder`, and MLP policy
  inference with zero dynamic allocation in the control loop. All 14 differential tests
  against Python pass (2e-16 N controllers, 1e-12 estimators/monitor, 1e-4 closed-loop
  policy) and all 14 planted bugs are caught (`scripts/planted_bugs.py`).

### What did not work (tested and documented)

Every negative result was tested the same way (10 runs, sealed forests, pre-registered
pass marks) and left in the record: a run-time brake monitor (M7), policy ensembles (M7),
selecting between finished runs (M8), training longer at a constant learning rate (M9,
M17), training with dead beams (M9), two-stage checkpoint selection when runs lacked the
skill (M12), appending a 27-float per-beam health flag (`-13.9` points clean dense OOD,
M29), stacking 4 past range frames on the `[128, 128]` MLP (`-33.4` points clean dense
OOD, M31), and zero-shot `RangeMemoryFilter` obstacle projection (`-4.25` points clean
dense flight, M32), and a recurrent LSTM policy on the same 96 inputs (`-11.5` points
clean dense OOD, M33). Dead range beams remain unsolved.

### Methodology and limits

- **Pre-registration and sealed evaluation:** every experiment from milestone 4 onward has
  its hypotheses and decision bars written in `docs/prereg_*.md` before running (and
  committed to git before running from milestone 13 onward). Test forests are never used
  for training or selection, post-hoc findings are labelled as such, and all 34 milestones
  have prose walkthroughs in `docs/m1_simulator.pdf` through `docs/m34_px4_sitl.pdf`.
- **Limits:** simulation only (MuJoCo, plus PX4 software-in-the-loop with Gazebo from milestone 34; vertical trunks on flat ground, 10 m goal), linear
  drag only (no quadratic body drag, ground effect or prop wash), navigation only, and a
  21-beam forward fan rather than the real Crazyflie's 5-direction wide-cone range deck
  (that sensor model and the hardware path are on hold until hardware is available). C++
  timings are single-threaded desktop Apple Silicon laptop measurements, not
  microcontroller or real-time guarantees.

### Foundation: ideal-simulator sensor and selection results (M1 to M13)

Before adding motor lag, wind, drag and VIO faults, milestones 1 to 13 established
checkpoint selection and blocked-beam training in the idealised simulator (10 runs per
row, 200 sealed forests per run; the 10-beam fault was never used in training):

| What is shipped (ideal simulator, M12 to M13) | Dense forest (0.80 trees/m^2) | Five beams blocked | Ten beams blocked | In training range |
| --- | --- | --- | --- | --- |
| Train once, keep the final policy | 61.0% | 61.2% | 31.1% | 99.3% |
| Choose the snapshot on a validation set | 81.9% | 61.0% | 18.4% | 99.8% |
| Train with blocked beams, keep the final policy | 72.0% | 98.5% | 90.5% | 99.2% |
| Both | 87.7% | 99.6% | 99.7% | 99.7% |

![Two policies flying the same forest with the same five range beams stuck. The one trained as before circles the goal until it runs out of time. The one trained with blocked beams flies straight to it.](docs/figures/demo_blocked.gif)

One forest, picked to show the usual failure. The policy on the left is the best
dense-forest policy of its batch on the validation forests, and completes a quarter of
flights with this fault. The full chronological record from milestone 1 to milestone 34
follows below.

## First results: in and near the training range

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

## Ten seeds

The same recipe trained ten times (seeds 0 to 9), each policy flown on the same 200
held-out forests per condition. Hypotheses were written first in `docs/prereg_m5.md`.
Full tables are in `results/census/summary.md` and the walkthrough is `docs/m5_census.pdf`.

| Condition | Lowest seed | Median | Highest seed | Range | Classical pilot | Seeds above classical |
| --- | --- | --- | --- | --- | --- | --- |
| Density 0.15 (in training range) | 98.0% | 99.0% | 100.0% | 2.0 | 97.0% | 10 of 10 |
| Density 0.30 | 95.5% | 97.2% | 99.0% | 3.5 | 91.0% | 10 of 10 |
| Density 0.50 | 77.5% | 92.8% | 97.5% | 20.0 | 66.5% | 10 of 10 |
| Density 0.80 | 38.5% | 68.5% | 89.5% | 51.0 | 25.0% | 10 of 10 |
| Left half of fan dead | 71.0% | 81.5% | 97.5% | 26.5 | 86.0% | 4 of 10 |
| Centre 5 beams dead | 71.0% | 79.0% | 91.5% | 20.5 | 80.0% | 4 of 10 |

- Inside the training conditions the ten policies are interchangeable. Outside them the
  spread grows steadily, to 51 points at four times the training density.
- Every seed beats the classical pilot in dense forest. That claim no longer depends on
  which seed was drawn.
- The apparent advantage with dead sensors in the stress tests above was two favourable
  seeds. Across ten, the learned policies are level with the classical pilot.
- Robustness to dense forest and robustness to a dead sensor are unrelated across seeds.
- Five of six pre-registered hypotheses held. The one that failed: success just outside
  the training range (density 0.30) did rank the seeds at 0.80, with a rank correlation
  of +0.83 on ten points. That is a lead, not a result.

## Flight code in C++

`cpp/` holds dependency-free C++20 ports of the classical pilot, both controllers, the
policy network's inference, and (as of milestone 32) the complete `unified` flight stack
(`WindEstimator`, `AccelWindEstimator`, `TiltWindEstimator`, `WindConsistencyMonitor`
with continuous unlatching, `RangeMemoryFilter`, and 96-float `UnifiedObsBuilder`) with
zero dynamic allocation in the control loop. The Python simulator loads the compiled
library and flies it, so the same forest can be flown by either implementation and
compared step by step (software-in-the-loop).

```bash
cmake -S cpp -B cpp/build && cmake --build cpp/build
pytest tests/test_native.py                              # 14 C++ vs Python differential tests
python scripts/planted_bugs.py                           # break the C++ 14 ways, check the tests notice
./cpp/build/ff_bench cpp/weights/unified_run_15000.bin   # benchmark the 96-obs unified stack
python scripts/demo_unified.py                           # render the C++20 mid-flight fault demo
```

- Controllers agree with the Python reference to 2e-16 N, wind estimators and monitor to
  1e-12, classical pilot flights to 3e-14 m, and closed-loop 96-obs `unified` policy
  flights within float32 tolerance (`1e-4`).
- All 14 planted bugs are caught (8 original + 6 unified-stack bugs).
- Per 50 Hz control step on an Apple silicon MacBook Air (200,000 calls, single thread):
  planning 2.02 us, `RangeMemoryFilter` 8.50 us, wind estimators + monitor + 96-obs
  assembly 0.09 us, 96-obs policy inference 21.11 us, full `unified` step 27.26 us mean
  / 44.17 us p99 (0.22% of a 20 ms step). These are desktop laptop figures, not
  microcontroller or real-time numbers.

## Run-time assurance

Two ways of making the ten census policies trustworthy at run time, with no retraining.
Neither improved on a typical single policy. Hypotheses are in `docs/prereg_m7.md`, tables
in `results/assurance/`, and the walkthrough is `docs/m7_assurance.pdf`.

**A safety monitor that brakes.** It watches the range beams, takes control when the
vehicle could no longer stop before an obstacle on its path, brakes to a near stop and
hands control back. Tuned on training forests with three policies, it lowered success in
all six settings tried (best case 91.3% to 85.7% at density 0.50). In one cell examined
flight by flight it rescued 4 flights and broke 18. It was dropped before the held-out
test, as the acceptance rule written in advance required.

**Flying all ten policies as one.** 200 fresh forests per condition (seeds from
2,000,000), each policy also flown alone on the same forests.

| Condition | Worst member | Median member | Best member | Actions averaged | Most central action |
| --- | --- | --- | --- | --- | --- |
| Density 0.15 (in training range) | 98.0% | 100.0% | 100.0% | 97.5% | 99.5% |
| Density 0.30 | 97.0% | 98.0% | 99.5% | 97.5% | 97.5% |
| Density 0.50 | 71.0% | 91.8% | 98.5% | 90.5% | 94.5% |
| Density 0.80 | 36.0% | 70.2% | 88.0% | 64.5% | 70.5% |
| Left half of fan dead | 70.0% | 84.2% | 98.5% | 85.0% | 89.0% |
| Centre 5 beams dead | 72.5% | 79.2% | 90.0% | 78.0% | 76.0% |

- An ensemble performs like a typical member. It removes the risk of drawing the worst
  policy and does not approach the best.
- Averaging actions was below the median member in five of six conditions, and inside the
  training range it was worse than every one of its members.
- At density 0.80 a majority of members succeed alone on 92.5% of forests, and the
  averaged ensemble succeeds on 64.5%. A flight is a chain of decisions, so combining
  actions step by step does not combine outcomes.
- Disagreement between members, averaged over a flight, appeared to predict failure
  (AUC 0.94 at density 0.80). A follow-up check showed that this was an artefact: failed
  flights were being scored partly on the crash itself. Using only the first second of
  each flight the figure is 0.48, a coin flip. The check is exploratory and is in
  `results/assurance/posthoc.md`.
- One of six pre-registered predictions held cleanly.
- The ranking of the ten policies at density 0.80 repeated on these fresh forests (rank
  correlation +0.92 with the census), so the spread belongs to the policies and not to the
  forests drawn.

```bash
python scripts/assurance.py --tune       # the brake monitor on training forests
python scripts/assurance.py              # the ensembles on fresh held-out forests
python scripts/assurance_posthoc.py      # the follow-up check on disagreement
```

## Selecting a policy with a cheap test

Ten new policies (seeds 10 to 19) were each flown on 200 selection forests just outside
the training range and on 200 separate test forests far outside it. The rule, fixed in
`docs/prereg_m8.md` before any of them was trained: keep the policy with the highest
selection score at density 0.50. Tables are in `results/selection/summary.md` and the
walkthrough is `docs/m8_selection.pdf`.

| Policy | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Selection score at 0.50 | 89.0 | 95.5 | 92.0 | 84.5 | 94.5 | 92.0 | 85.0 | 79.0 | 96.0 | 87.5 |
| Test at 0.80 | 76.5 | 80.5 | 77.0 | 81.5 | 84.5 | 58.5 | 58.5 | 52.0 | 83.5 | 68.0 |
| Test, centre 5 beams dead | 84.5 | 76.0 | 90.0 | 87.5 | 78.0 | 88.0 | 85.5 | 88.0 | 75.5 | 85.5 |

- By the bar set in advance the method is **not supported**. Three predictions had to
  hold. Two did. The third required the pick to beat the median by 8 points at density
  0.80, and it beat it by 6.8.
- The pick, policy 18, was second best of ten at density 0.80: 83.5% against a best of
  84.5% and an average of 72.0%. The three policies ranked highest by the selection test
  beat the other seven by 15.4 points.
- The selection score and the dense-forest score have a rank correlation of +0.62 across
  the ten. With ten policies the plausible range for that figure runs from about zero to
  one.
- The 8 point bar was badly designed: in this batch the best policy was only 7.7 points
  above the median, so no pick could have cleared it. The verdict is left as written.
- A test inside the training range cannot select: five policies scored 100% there and
  averaged below the median in dense forest.
- Selecting for dense forest does not select for sensor faults. The picked policy was the
  worst of the ten with the centre beams dead.
- Six of seven pre-registered predictions held.

```bash
python scripts/selection.py              # train ten new seeds, fly them, score the rule
python scripts/selection.py --analyze    # rebuild the summary from saved results
```

## Changing the training

Two changes to training, each tested on its own on 200 fresh forests per condition.
Hypotheses are in `docs/prereg_m9.md`, tables in `results/retrain/`, and the walkthrough
is `docs/m9_retrain.pdf`. Seven of twelve pre-registered predictions held.

**Training on sensor faults.** Ten new policies trained with 2 to 10 dead range beams on
half of their flights, against the twenty baseline policies.

| Condition | Baseline, 20 policies | Trained on faults, 10 policies | Classical pilot |
| --- | --- | --- | --- |
| Left half of fan dead | 87.1% | 85.5% | 87.5% |
| Centre 5 beams dead | 79.8% | 81.7% | 81.5% |
| Centre 5 beams frozen after 1 s | 82.9% | 82.2% | 85.5% |
| Left 5 beams blocked | 66.8% | 35.5% | 0.0% |
| Clean, density 0.50 | 91.5% | 86.0% | 61.0% |
| Clean, density 0.80 | 70.3% | 64.0% | 20.0% |

- Fault training bought no fault tolerance, including on the exact fault mix used in
  training (89.7% against 88.9% in a follow-up check). The prediction was 96%.
- The likely reason: a dead beam reads the same as open air and the policy has no memory,
  so nothing it observes separates a faulty flight from a normal one. The test that would
  confirm this, making the fault visible to the policy, has not been run.
- It cost about 5 points in clean forest at density 0.50 and made the blocked-beam fault
  much worse.
- Under dead or frozen beams, neither learned group beat the hand-written pilot.

**Training for longer.** The ten policies of the selection test, trained on to two and
three times their original length. Success at density 0.80:

| Policy | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | Mean | Spread (sd) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Original | 77.0 | 81.0 | 83.0 | 77.0 | 77.5 | 62.5 | 60.5 | 54.5 | 84.0 | 63.0 | 72.0 | 10.7 |
| Twice | 43.5 | 77.0 | 73.0 | 58.5 | 66.0 | 53.0 | 70.0 | 70.5 | 46.5 | 34.5 | 59.2 | 14.4 |
| Three times | 70.5 | 50.0 | 73.5 | 57.0 | 83.0 | 73.5 | 84.5 | 67.5 | 86.0 | 84.0 | 73.0 | 12.2 |

- More training did not close the spread or move the mean.
- Single policies moved a great deal: seven of ten changed by more than twice the
  measurement noise, and the ranking at the original length says almost nothing about the
  ranking at three times (rank correlation +0.08). Success inside the training range
  stayed at 98% or above throughout, with one snapshot at 94.5%.
- So a policy's skill outside the training range is not a fixed trait of its seed. It
  drifts for as long as training continues, and stopping takes a snapshot of that drift.
- A lead, not yet a claim: each time a policy was trained on, its score at density 0.50
  and at 0.80 moved together (correlation +0.90 over twenty steps). In this run those two
  sets of forests share their layouts, so it needs its own test.

One thing found while checking the training code: neighbouring seeds share three quarters
of their training forests. The runs differ in starting weights, exploration noise and one
stream of forests. This holds for the earlier milestones too.

```bash
python scripts/retrain.py              # train both arms, fly everything, score
python scripts/retrain_posthoc.py      # the follow-up checks
```

## Choosing the snapshot

The first fix that worked. Ten independent training runs of twice the usual length, each
saving ten snapshots. Every snapshot flew 200 validation forests just outside the
training range (density 0.50) and 200 separate test forests far outside it (density
0.80). The rule, fixed in `docs/prereg_m10.md` before training: within each run, keep
the snapshot with the best validation score. Tables are in `results/checkpoints/` and
the walkthrough is `docs/m10_checkpoints.pdf`.

| Success at density 0.80, mean of ten runs | |
| --- | --- |
| An average snapshot | 65.5% |
| The last snapshot, as in every earlier milestone | 71.5% |
| The snapshot with the best validation score | 82.8% |
| The best snapshot possible, chosen with the test forests | 83.8% |

- Keeping the best snapshot by validation gained 11.3 points over keeping the last one
  (standard error 3.6). It was better in eight runs, the same in two and worse in none,
  and it recovered 92% of the gap to the best possible.
- Both pre-registered conditions for calling the method supported held, and six of eight
  predictions overall.
- It works because the two scores move together during training: rank correlation +0.84
  across snapshots on separate forests, +0.82 inside single runs.
- Success in dense forest moved by a median of 13 points between snapshots half a million
  steps apart, in every run.
- Checked afterwards: validation and test share no forest, and shuffling each run's
  validation scores destroyed the effect in all 20,000 trials.
- Two predictions were wrong. Validation inside the training range helped more than
  predicted (small dips in range coincide with collapses outside it), though it ties too
  often to single out a snapshot. And selection did not narrow the spread between runs.
- Fifty validation forests per snapshot recover about two thirds of the gain.
- It did nothing reliable for an unrelated failure (a blocked sensor). A validation set
  protects against the kind of failure it resembles.
- The rule chooses after training has finished. It has not been tested as a rule for when
  to stop.

```bash
python scripts/checkpoints.py              # train with snapshots, fly them all, score the rule
python scripts/checkpoints_posthoc.py      # the follow-up checks
```

## A validation set for sensor faults

The other direction of the checkpoint selection test. No new training: the same 100
snapshots were flown under sensor faults on two fresh sets of forests. Rules chose
snapshots by a fault validation score, and were tested on that fault, on other faults,
and on two faults no rule validated on. Hypotheses are in `docs/prereg_m11.md`, tables
in `results/fault_validation/`, and the walkthrough is `docs/m11_fault_validation.pdf`.

| Fault | Last snapshot | Snapshot chosen by that fault | Best possible |
| --- | --- | --- | --- |
| Left 5 beams blocked | 42.0% | 96.8% | 97.0% |
| Centre 5 beams dead | 76.8% | 80.9% | 82.6% |
| Left half of fan dead | 93.4% | 95.6% | 97.2% |

- A fault validation set works for the fault it contains. It was pre-registered to count
  as working for two of the three faults, and did: the blocked beams and the dead centre
  beams. Six of eight predictions held.
- Protection is specific. Choosing by a fault recovered 76% of the gap on that fault and
  -4% on the others. Compared with a typical snapshot from the same run, a snapshot
  chosen for one condition was about as good as a random one on every other.
- Tolerance of dead beams barely drifts during training (a spread of 9 to 15 points
  across a run's snapshots, against 37 for dense forest and 86 for the blocked beams),
  so there is little for selection to choose between. That prediction was wrong.
- Snapshots that handle a dead left half better handle a dead right half worse (rank
  correlation about -0.46 inside a run). Choosing for the left-half fault cost 6.3 points
  on the right-half fault. Found afterwards, not predicted.
- One rule that ranks snapshots on everything at once fixed the blocked beams and lost
  the dense-forest gain entirely (66.8% against 82.8% for the single-purpose rule). Even
  the best all-rounder chosen with the test forests reaches only 71.8% in dense forest:
  the skills move independently, and ten snapshots rarely include one that is best at
  several.
- A two-stage rule devised after seeing the results (pass the blocked-beam check, then
  take the best dense-forest validation score) gives 79.5% and 88.2%. It is a lead for
  the next test, not a result.
- The blocked-beam check needs five validation flights per snapshot. The dead-beam checks
  need fifty or more.

```bash
python scripts/fault_validation.py              # fly the saved snapshots under faults, score the rules
python scripts/fault_validation_posthoc.py      # the follow-up checks
```

## A staged rule on new runs

A test of the two-stage rule from the previous section on ten training runs that did not
exist when it was written (seeds 2000 to 2900, twenty snapshots each), with a mirror-image
blocked-sensor fault added so that both sides are checked. A snapshot must complete 90% of
50 validation flights with each side blocked, and the best validation score at density 0.50
among those is kept. Hypotheses are in `docs/prereg_m12.md`, tables in `results/staged/`,
and the walkthrough is `docs/m12_staged.pdf`.

| Rule | Density 0.80 | Left 5 blocked | Right 5 blocked | Runs coping with both |
| --- | --- | --- | --- | --- |
| Last snapshot | 61.0% | 61.2% | 76.0% | 3 of 10 |
| Best at density 0.50 | 81.9% | 61.0% | 76.7% | 3 of 10 |
| Staged, left check only | 72.2% | 89.8% | 68.8% | 5 of 10 |
| Staged, both checks | 69.6% | 86.2% | 92.2% | 6 of 10 |
| Best possible, each alone | 85.2% | 91.8% | 96.3% | 6 of 10 |

- Checkpoint selection repeated on the new runs: +20.9 points at density 0.80 over the last
  snapshot (standard error 4.3), 86% of the gap, better in all ten runs. With the earlier
  ten runs that makes twenty: a mean gain of 16.1 points, better in 18, the same in 2,
  worse in none.
- The staged rule did not deliver. It was pre-registered to cope with both blocked sensors
  in at least 7 runs and to keep at least half of the dense-forest gain. It coped in 6 and
  kept 41%. Five of eight predictions held.
- The follow-up checks point at training, not at the rule. A snapshot coping with both
  sides exists in only 6 of the 10 runs, and the rule found one in all 6. In the other 4,
  none of twenty snapshots coped with both.
- Coping on the left and coping on the right are separate skills: 42% and 50% of mature
  snapshots cope with one side, and 20% with both, which is what independence predicts.
  Each run tends to hold one side or the other for most of its training. Found
  afterwards, not predicted.
- Where something passed both checks (6 runs), every kept snapshot coped with both sides
  at 98%, for 4.8 points at density 0.80. Where nothing passed, the pre-registered
  fallback kept the least bad snapshot on the checks alone, in one run a snapshot too
  young to fly dense forest (11%). That fallback was a design mistake.
- A check on one side protects that side only: the left-only rule coped with the right
  sensor blocked in 5 runs, the same as a typical snapshot.
- Stopping early under the staged rule cost nothing and saved 8% of the training, against
  a bar of 10%. The same patience rule on the plain density score, run afterwards, stopped
  early in 9 of 10 runs, used 78% of the training and kept the same snapshot every time.

```bash
python scripts/staged.py              # train ten runs, fly every snapshot, score the rules
python scripts/staged_posthoc.py      # the follow-up checks
```

## Training with blocked beams

A change to training, after the previous section showed that selection cannot supply a
skill a run never learned. Ten new runs (seeds 3000 to 3900) are identical to the previous
ten except that on half the training flights 3 to 7 beams at one edge of the fan are stuck
on a reading between 0.1 and 0.3 m. Both groups fly the same forests, plus one fault no run
trains on: both edges blocked at once. Hypotheses are in `docs/prereg_m13.md`, committed
before the run. Tables are in `results/blocked_training/` and the walkthrough is
`docs/m13_blocked_training.pdf`.

| What is shipped | Density 0.80 | Left blocked | Right blocked | Both edges blocked | Left half dead | In range |
| --- | --- | --- | --- | --- | --- | --- |
| Trained as before, last snapshot | 61.0% | 61.2% | 76.0% | 31.1% | 87.8% | 99.3% |
| Trained as before, chosen | 81.9% | 61.0% | 76.7% | 18.4% | 86.3% | 99.8% |
| Blocked beams, last snapshot | 72.0% | 98.5% | 98.9% | 90.5% | 87.2% | 99.2% |
| Blocked beams, chosen | 87.7% | 99.6% | 99.8% | 99.7% | 88.5% | 99.7% |

- All eight predictions held.
- The training took in every run: 98% of mature snapshots cope with a blocked sensor on
  each side, against 20%, and all ten runs have snapshots that pass both checks, against
  six.
- It carried over to the fault no run trained on. With both edges blocked a typical mature
  snapshot succeeds in 96.3% of flights, against 29.3%.
- It did nothing for dead beams (+1.8 points, standard error 2.8), as predicted. A dead
  beam reads like open air and cannot be told apart in a single reading. A blocked beam
  can.
- It cost nothing in the training range. In dense forest it was predicted to cost up to 6
  points and instead a typical mature snapshot gained 11.0 (75.8% against 64.8%), with
  crashes down from 34% to 23% of flights. That gain was not predicted, is unlikely to be
  batch noise (86 of 20,000 random splits of the twenty runs), and is unexplained.
- Dense-forest skill still drifts inside a run (38 points across mature snapshots), so
  choosing the snapshot still matters: +15.7 points over the last snapshot. Across three
  experiments that is thirty runs, a mean gain of 16.0 points, better in 27, the same in
  2, worse in 1.
- The blocked-sensor checks never changed a choice. With the skill trained in, they are a
  confirmation that costs 100 flights per snapshot.
- Limits: the left and right faults are inside the training family, the both-edges fault
  is a close relative, and blocks in the middle of the fan or readings that change were
  not tested.

```bash
python scripts/blocked_training.py              # train ten runs, fly every snapshot, compare the arms
python scripts/blocked_training_posthoc.py      # the follow-up checks
```

## A less kind simulator

The finished policies flown, unchanged, in a simulator with five effects added: motor lag,
a slower range sensor, a shorter range sensor, wind, and extra mass the controller does
not know about. Each alone at three strengths and all together, on 200 new forests.
Nothing was retrained. The strengths are plausible sizes, not measurements of a real
vehicle. Hypotheses are in `docs/prereg_m14.md`, committed before the run. Tables are in
`results/realism/` and the walkthrough is `docs/m14_realism.pdf`.

| All five effects together | In range (0.15): learned | classical pilot | Dense forest (0.80): learned | classical pilot |
| --- | --- | --- | --- | --- |
| Ideal simulator | 99.7% | 98.5% | 88.2% | 21.0% |
| Low strength | 99.5% | 94.0% | 77.6% | 11.0% |
| Middle strength | 98.0% | 74.5% | 47.5% | 0.5% |
| High strength | 19.4% | 0.0% | 0.3% | 0.0% |

![Success against the strength of each effect, alone and together, in range and in dense forest.](docs/figures/m14_ladder.png)

- Five of eight predictions held. The one the headline rested on did not: with everything
  at the low strength the policy was to lose no more than 10 points in dense forest, and
  it lost 10.6 (standard error 0.8).
- Inside the training range almost nothing matters. The learned policy loses 1.7 points
  with everything at the middle strength. It breaks at 80 ms of motor lag (55%) and
  strong wind (88%).
- In dense forest the losses stack. At the middle strength, alone: wind 20.4 points, motor
  lag 12.4, sensor refresh 5.8, sensor range 2.2, extra mass 0.7. Together: 40.6.
- Predicted and wrong: that sensor range would cost the most. Halving it costs 2 points.
- Predicted and wrong: that the learned policy would be more brittle than the classical
  pilot. The classical pilot loses 24 points in range at the middle strength where the
  learned policy loses 1.7, and completes no flights at 80 ms of motor lag. Wind is the
  exception.
- Choosing the snapshot still gains 14.2 points in dense forest at the low strength and
  nothing at the middle strength.
- Found afterwards: tolerance of motor lag varies between snapshots from 8% to 97%, and
  the snapshots chosen for dense forest are 33 points worse at it than the last snapshots
  of the same runs.

```bash
python scripts/realism.py              # fly every pilot under every condition
python scripts/realism_posthoc.py      # the follow-up checks
```

## Training with motor lag

The motor time constant published for the Crazyflie is about 70 ms (0.072 s fitted from
flight data, about 0.073 s from the manufacturer's step response), close to the strength at
which the finished policies fell apart in the previous section. Three groups of ten runs
at the same training budget: trained without lag, trained with a lag drawn between 30 and
90 ms for every flight, and the same with the policy also shown its last eight commands.
Each run's snapshot is chosen on validation forests flown at 70 ms. Hypotheses are in
`docs/prereg_m15.md`, committed before the run. Tables are in `results/lag_training/` and
the walkthrough is `docs/m15_lag_training.pdf`.

| What is shipped | Dense forest (0.80), 70 ms | Sparse forest (0.15), 70 ms | Dense forest, 110 ms | Dense forest, no lag |
| --- | --- | --- | --- | --- |
| Trained without lag, last snapshot | 27.9% | 90.3% | 0.5% | 82.0% |
| Trained without lag, chosen with lag in validation | 54.9% | 98.7% | 4.3% | 68.0% |
| Trained with lag, chosen | 68.9% | 99.5% | 33.7% | 77.5% |
| Trained with lag and command history, chosen | 76.3% | 99.5% | 51.2% | 82.0% |

![The chosen snapshot of each group in four conditions, and success at the measured lag for every snapshot during training.](docs/figures/m15_lag.png)

- Six of eight predictions held. At the measured lag the full recipe completes 76% of
  dense-forest flights, against 28% for a policy trained with instant motors and kept as
  it finished. Blocked-sensor tolerance is intact in all ten runs.
- Predicted and wrong: that a policy trained without lag would stay under 50% however it
  was chosen. Choosing with lag in the validation set took it from 27.9% to 54.9%.
  Tolerance of lag drifts during training like the other out-of-range skills: it peaks at
  the fourth snapshot and then falls, so the final snapshot is close to the worst choice.
- The full recipe beats the group trained without lag by 21.4 points, a gap that random
  splits of the twenty runs reach 119 times in 20,000. The two steps inside it are less
  certain on their own: lag training adds 14.1 points and the command history 7.4, and
  chance produces gaps that size 8% and 7% of the time.
- The command history makes runs more alike (chosen policies between 64% and 84%, against
  53% to 85% without it) and helps clearly beyond the trained range (+17.5 points at
  110 ms).
- Predicted and wrong: that the policy would lose no more than 15 points at 110 ms,
  outside the range it trained on. It lost 25.
- Not yet a claim about the real vehicle: the simulated range sensor is a fan of 21
  forward beams, and the real one measures in five directions with one wide cone each.

```bash
python scripts/lag_training.py              # train twenty runs, fly every snapshot, compare the groups
python scripts/lag_training_posthoc.py      # the follow-up checks
```

## Training with wind

Wind cost the finished policies more than anything else in dense forest, and nothing had
been trained against it. Three groups of ten runs at the same training budget, all with
blocked beams, motor lag and the eight-command history: the motor-lag runs of the last
section as they are, the same recipe with a wind drawn between 0 and 15% of the vehicle's
weight for every training flight, and that with the motor lag drawn between 30 and 130 ms
instead of 30 and 90. Every test flight has 70 ms of motor lag unless stated, and each
run's snapshot is chosen on validation forests flown in a 10% wind. The wind strengths
are chosen sizes, not calibrated to a measurement. Hypotheses are in `docs/prereg_m16.md`,
committed before the run. Tables are in `results/wind_training/` and the walkthrough is
`docs/m16_wind_training.pdf`.

| Trained with | Dense forest (0.80), wind 10% | Dense forest, calm | Sparse forest (0.15), wind 10% | Dense forest, wind 20% | Dense forest, calm, 110 ms |
| --- | --- | --- | --- | --- | --- |
| No wind | 51.9% | 74.8% | 97.8% | 18.8% | 46.0% |
| Wind | 55.8% | 69.4% | 98.4% | 34.8% | 52.1% |
| Wind and a wider lag range | 62.9% | 73.8% | 98.4% | 38.8% | 66.5% |

![The chosen snapshot of each group in five conditions, and success in wind and in calm air for every snapshot during training.](docs/figures/m16_wind.png)

- Six of eight predictions held. The main one did not.
- Predicted and wrong: that wind training would win back at least half of what a 10% wind
  costs. Wind costs the group trained without it 22.9 points, and wind training on its
  own won back 3.9 (standard error 3.2), a gap that random splits of the twenty runs
  reach a quarter of the time. That group was also 5.3 points worse in calm air, which
  missed the bar of 5 set for it.
- Past the trained range the gain is clear: at 20% wind, 34.8% against 18.8%, a gap no
  random split in 20,000 reached. Both figures are poor.
- The wider lag range removed the fall just past the old range: 7.4 points lost at 110 ms
  where the earlier policy lost 25. Not predicted: it also helped in wind. The third
  group is 11.0 points above the first in a 10% wind (136 random splits in 20,000) and
  gives up nothing in calm air. Why is not known, and its lead over the second group
  (7.1 points) is within chance.
- Even the best group recovers 48% of what wind costs, under the bar. "The policy can be
  trained to hold its dense-forest result in wind" is not supported.
- Found afterwards: the two wind-trained groups were still improving at the last
  snapshot and learned more slowly throughout, so the budget may be part of the
  shortfall. The next section tests that reading and it does not hold. Choosing the snapshot with wind in the validation set did nothing for the
  group trained without wind (51.5% against 51.9%), unlike motor lag. Failed flights in
  wind are crashes, not flights blown out of the area.
- Blocked-sensor tolerance survives wind in all ten runs of every group.

```bash
python scripts/wind_training.py              # train twenty runs, fly every snapshot, compare the groups
python scripts/wind_training_posthoc.py      # the follow-up checks
```

## Training twice as long

After the last section it looked as if the wind-trained runs had still been improving
when they stopped. This tests that with one change: the best recipe, unchanged, trained
for 5.2 million steps instead of 2.6 million. Ten new runs of twenty snapshots, each
compared with itself: the snapshot chosen from its first ten against the one chosen from
all twenty. Hypotheses are in `docs/prereg_m17.md`, committed before the run. Tables are
in `results/long_training/` and the walkthrough is `docs/m17_long_training.pdf`.

| Snapshot kept | Dense forest (0.80), wind 10% | Dense forest, calm | Sparse forest (0.15), wind 10% | Dense forest, wind 20% | Dense forest, calm, 110 ms |
| --- | --- | --- | --- | --- | --- |
| Chosen from the first 2.6 million steps | 59.0% | 72.2% | 98.7% | 38.5% | 66.8% |
| Chosen from all 5.2 million steps | 66.4% | 75.5% | 99.0% | 43.5% | 74.0% |
| Last snapshot at 2.6 million steps | 56.3% | 64.5% | 98.3% | 36.0% | 59.8% |
| Last snapshot at 5.2 million steps | 53.1% | 63.0% | 98.1% | 35.0% | 57.1% |

![The snapshot chosen at half and at full budget in five conditions, and success in wind and in calm air for every snapshot of the longer runs.](docs/figures/m17_long.png)

- Seven of eight predictions held, including the one the milestone turned on: after
  twice the training, a 10% wind still costs 9.2 points in dense forest (75.5% calm,
  66.4% in wind). "The shortfall in wind was unfinished training" needed that cost to
  be 5 or less and is not supported.
- The shipped policy improved by 7.5 points in a 10% wind (standard error 2.5, better
  in six runs, the same in two, worse in two; 32 of the 1,024 ways of flipping the ten
  signs give a mean that large). Predicted and wrong: a gain of at least 4 points in
  calm air. It was 3.4.
- Found afterwards, and the main lesson: the gain is not more learning. Averaged over
  the ten runs, success in wind reaches 56% at the eighth snapshot and stays there to
  the twentieth. The last snapshot at 5.2 million steps is no better than at 2.6
  million. What the longer run adds is more snapshots to choose from, and they vary:
  within a run, success in wind moves by 7.7 points on average from one snapshot to the
  next. Choosing beats keeping the last snapshot by 13.2 points here, the largest value
  of selection measured in this project.
- So the reading at the end of the last section, that those runs were still improving,
  was wrong.
- At 110 ms of lag the policy now loses 1.5 points. Blocked-sensor tolerance holds in
  all ten runs.
- A fault during the run: for about an hour two copies of the script ran at once and
  saved snapshots under the same names. One run was retrained from nothing and all
  twenty of its snapshots matched the saved ones in every weight, so training is
  repeatable bit for bit and the results stand unchanged. See
  `results/long_training/deviations.md`. The script now refuses to run twice.

```bash
python scripts/long_training.py              # train ten runs, fly every snapshot, compare the budgets
python scripts/long_training_posthoc.py      # the follow-up checks
```

## Sensing the wind

Two sections left a 10% wind costing about 10 points in dense forest and ruled out
training time. The explanation still standing was that the policy cannot tell it is being
pushed. This tests it in two parts, at the same budget of 2.6 million steps: ten runs that
also see their own velocity at the last eight control steps (160 ms), and ten runs that
are told the wind force exactly. The second group is a diagnostic. No real vehicle has
that input, and it marks the upper limit on what any way of sensing the wind could give.
The baseline is twenty existing runs from the last two sections. Hypotheses are in
`docs/prereg_m18.md`, committed before the run. Tables are in `results/sense_wind/` and
the walkthrough is `docs/m18_sense_wind.pdf`.

| Added to what the policy sees | Dense forest (0.80), calm | Wind 10% | Wind 20% | What a 10% wind costs | What a 20% wind costs |
| --- | --- | --- | --- | --- | --- |
| Nothing (20 runs) | 69.3% | 59.5% | 38.2% | 9.9 | 31.2 |
| Velocity history | 76.1% | 68.5% | 46.4% | 7.5 | 29.8 |
| Told the wind (diagnostic) | 70.0% | 68.3% | 61.5% | 1.7 | 8.5 |

![Each group in calm air and in two winds, and success in wind for every snapshot during training.](docs/figures/m18_sense.png)

- Seven of eight predictions held.
- The explanation is right. Told the wind, the policy is no better in calm air and
  loses 1.7 points to a 10% wind where the ordinary policy loses 9.9 (a change that 4 of
  20,000 random splits reach), and 8.5 points to a 20% wind where the ordinary one loses
  31.2.
- The velocity history did something else. It is better in every dense-forest
  condition by about the same amount: +6.8 in calm air, +9.1 in a 10% wind, +8.2 in a
  20% wind, +8.0 at 110 ms of motor lag. Its cost of wind barely moved, 7.5 against 9.9,
  which random splits match one time in six. It made a better flier and did not learn to
  sense wind. Not predicted: it also learns much faster, 55% against 20% in wind after
  four snapshots. Why is untested.
- One pre-registered readout gave a misleading answer. "A velocity history is enough to
  sense the wind" was to be supported if the history gained at least half of what being
  told the wind gained, measured in wind. It gained 102%, so the rule says yes. The rule
  compared scores in wind only, and a gain that is as large in calm air is not sensing.
  On the cost of wind the history removes 24% and being told removes 83%.
- Predicted and wrong: that being told the wind would score at least as high as the
  history in a 10% wind. It was 0.2 points lower.
- The velocity history is now the best recipe a vehicle could use: 76% calm, 69% in a
  10% wind, 73% at 110 ms, at half the training budget of the last section.
- The 68% for the told group is an upper limit, never a result.
- The run was interrupted once by a restart and resumed. Every saved cell was checked
  complete and none was flown twice.

```bash
python scripts/sense_wind.py              # train twenty runs, fly every snapshot, compare the groups
python scripts/sense_wind_posthoc.py      # the follow-up checks
```

## Estimating the wind

The last section showed that a policy told the wind barely loses to it, and no vehicle
is told the wind. This one works the wind out from what the policy already sees: the
change in velocity over one control step, less gravity (from the tilt) and less its own
thrust (from its last command, through a model of the motor lag), leaves the outside
force. Nothing is retrained. The ten policies that were trained on the true wind fly new
forests with their wind input filled five ways. The estimator is
`forest_flight/estimator.py`. Hypotheses are in `docs/prereg_m19.md`, committed before
the run. Tables are in `results/estimate_wind/` and the walkthrough is
`docs/m19_estimate_wind.pdf`.

| Wind input of the told policies | Dense forest (0.80), calm | Wind 10% | Wind 20% |
| --- | --- | --- | --- |
| The true wind (a ceiling) | 69.5% | 67.0% | 59.8% |
| Estimate, exact velocity | 68.5% | 66.6% | 59.5% |
| Estimate, velocity error 0.02 m/s | 69.8% | 63.8% | 55.8% |
| Estimate, velocity error 0.05 m/s | 69.0% | 64.8% | 52.6% |
| Nothing | 69.5% | 49.9% | 22.5% |
| Ordinary policy, for reference | 68.5% | 60.9% | 37.5% |
| Velocity-history policy, for reference | 75.2% | 67.3% | 46.4% |

![Success against wind strength for each wind input, and what the estimate's error costs.](docs/figures/m19_estimate.png)

- Seven of eight predictions held.
- With an exact velocity the estimate is as good as the truth. This was expected: the
  simulator has no air drag, so the wind is the only force left over. It is a check on the
  plumbing, not evidence that the estimator would work in real air.
- With an error of 0.05 m/s on every velocity reading (independent each time, a size
  chosen by hand), the policies keep about four fifths of what the input is worth: 52.6%
  in a 20% wind, against 22.5% for the same policies told nothing and 37.5% for the
  ordinary policy. In calm air the noisy estimate costs half a point.
- Left blank, these policies are 15 points worse than a policy that never had the input
  (22.5% against 37.5% in a 20% wind). They trust the input completely. A policy that
  relies on an estimate has to be trained to expect it to fail.
- A wrong motor model (110 ms true, 70 assumed) makes the estimate five times less
  accurate and costs nothing in success. Why is untested.
- Predicted and wrong: that a 0.02 m/s error would lose no more than 3 points in a 10%
  wind. It lost 3.2. Flown again afterwards on new forests, the same setting lost 0.4, so
  the miss came from which forests were drawn. That check also found that in a 20% wind
  less smoothing is better: a filter slow enough to hide the velocity error cannot follow
  the gusts.
- Not the best recipe on its own. Against the velocity history it is 9.4 points better
  in a 20% wind and behind in calm air and a 10% wind (5.5 and 3.6 points, both within
  chance).

```bash
python scripts/estimate_wind.py              # fly the told policies with each wind input
python scripts/estimate_wind_posthoc.py      # the follow-up checks (--sweep flies the smoothing check)
```

## Both inputs together

Two inputs have helped, in different ways: a 160 ms history of the vehicle's own velocity
makes a better flier everywhere, and the wind estimate removes most of what a strong wind
costs but collapses when it goes blank. This milestone trains one policy with both, in two
groups of ten runs: once on the true wind, and once on the noisy estimate (a velocity error
of 0 to 0.05 m/s drawn per flight, and one flight in five with the input blank). Snapshots
are chosen and tested with the estimate, the input a vehicle would have. Hypotheses are in
`docs/prereg_m20.md`, committed before the run. Tables are in `results/both_inputs/` and the
walkthrough is `docs/m20_both_inputs.pdf`.

| Policy (wind input: the estimate, 0.02 m/s) | Dense forest (0.80), calm | Wind 10% | Wind 20% | Wind 20%, input blank |
| --- | --- | --- | --- | --- |
| Ordinary (20 runs) | 70.5% | 60.5% | 38.0% | (38.0%) |
| Velocity history (10) | 74.8% | 67.7% | 48.3% | (48.3%) |
| Wind input, trained on the true wind (10) | 70.6% | 66.3% | 53.1% | 22.0% |
| Both inputs, trained on the true wind (10) | 79.6% | 77.1% | 62.9% | 40.7% |
| Both inputs, trained on the estimate (10) | 74.0% | 70.2% | 56.9% | 41.7% |

Mean of the runs of each group, 200 forests per run, 70 ms of motor lag. Bracketed numbers
are groups with no wind input, which fly the blank condition as ordinary air. At density
0.80 single runs spread widely: the group trained on the estimate goes from 67% to 80% in
calm air and from 48% to 67% in a 20% wind.

![Each group in calm air and two winds, and the groups with a wind input in a 20% wind by what fills the input.](docs/figures/m20_both.png)

- Four of eight predictions held.
- Trained on the estimate, the policy is level with the velocity history in calm air, a 10%
  wind and with motors at 110 ms (differences of -0.8, +2.5 and +2.3, all within chance)
  and 8.6 points better in a 20% wind. The pre-registered readout for "one policy is now
  the best usable recipe in every condition tested" came out yes. Its "level" parts are
  absences of a measured difference.
- With the wind input blank in a 20% wind, both new groups complete about 41% of flights,
  against 22% for the policy with the wind input alone. Both predictions about this were
  wrong: the group trained with blank flights is 6.6 points behind the velocity history
  (bar: 5), and the group trained only on the true wind did not collapse (7.6 behind, bar:
  10). The two groups are 1.0 point apart, so the velocity history, not the blank training,
  is what removed the collapse.
- Not predicted: the group trained on the true wind did better than the group trained on
  the estimate in every condition with an input, by 5.5 to 7.5 points. Why is untested;
  the noisy input and the blank flights changed together. Found afterwards, so exploratory.
- Training on a noisy input bought no extra tolerance of noise (prediction wrong).
- The milestone 19 result that the told policies beat the velocity history by at least 5
  points in a 20% wind did not replicate on new forests: +4.85, against +9.4 before.
- Blocked-sensor tolerance unchanged: 10 of 10 runs cope, 97.5% to 100%.
- This simulator has no air drag, so the estimate is far easier than it would be in real
  air. The blank input is all or nothing for a whole flight; a wrong value was not tested.

```bash
python scripts/both_inputs.py              # train both groups, choose, test, summarise
python scripts/both_inputs_posthoc.py      # the follow-up checks, from the saved results
```

## Blank flights without noise

In the previous section, training on the noisy estimate with one blank flight in five
cost 5.5 to 7.5 points against training on the true wind wherever an input was present.
This milestone separates those two changes by training one new group of ten runs on the
true wind with one flight in five blank and no estimate noise (`truth_blank`, seeds 13000
to 13900). Snapshots are chosen and tested on milestone 20's validation and test forests
(reused on purpose to remove forest-to-forest variation, so not sealed) against milestone
20's saved results. Hypotheses are in `docs/prereg_m21.md`, committed before the run.
Tables are in `results/blank_training/` and the walkthrough is `docs/m21_blank_training.pdf`.

| Group (wind input: estimate 0.02 m/s) | Calm | Wind 10% | Wind 20% | Wind 10%, 110 ms | Average with an input | Wind 20%, blank |
| --- | --- | --- | --- | --- | --- | --- |
| Velocity history (10) | 74.8% | 67.7% | 48.3% | 63.0% | 63.5% | (48.3%) |
| Both, trained on the estimate (10) | 74.0% | 70.2% | 56.9% | 65.3% | 66.6% | 41.7% |
| Both, truth with blank flights (10) | 79.0% | 73.6% | 63.0% | 69.1% | 71.2% | 41.4% |
| Both, trained on the truth (10) | 79.6% | 77.1% | 62.9% | 72.8% | 73.1% | 40.7% |

Mean of ten runs per group on 200 reused test forests per cell, 70 ms of motor lag unless
stated. Across the ten `truth_blank` runs, success ranged from 72.0% to 88.5% in calm air,
56.5% to 77.0% in a 20% wind, 35.0% to 49.0% blank in a 20% wind, and 66.0% to 81.0% on
the average with an input.

![Four averaged conditions for the velocity history and the three both-input groups, and each run's average with an input.](docs/figures/m21_blank.png)

- Seven of eight predictions held.
- On the average with an input, `truth_blank` is 4.6 points above `both_estimate` (standard
  error 2.2) and 1.9 points below `both_truth` (3.4). The pre-registered readout that noise
  in the estimate, not blank flights, cost `both_estimate` its skill came out yes. Because
  each bar is about one standard error, this is weak evidence (1,108 of 20,000 random deals
  match the +4.6 gap).
- Predicted and wrong: that blank flights would reduce the paired cost of a missing input
  in a 20% wind by at least 3 points. It cost `truth_blank` 21.6 points against 22.1 for
  `both_truth` (+0.55, standard error 3.1). `both_estimate`'s smaller paired drop (15.2)
  came from its lower score with an input, not from flying better when blank.
- Sparse-forest and blocked-sensor skill stayed intact: 99.6% in sparse forest with 10%
  wind, 10 of 10 runs coping with the left five beams blocked.
- Found afterwards, exploratory: `truth_blank` had a tighter run-to-run spread (sd 5.2 on
  the average) than `both_truth` (sd 9.2).
- Limits: reused forests (not sealed), ten runs, no air drag in the simulator, and the
  fourth corner (noise without blank flights) was not trained.

```bash
python scripts/blank_training.py              # train truth_blank, choose, test, summarise
python scripts/blank_training_posthoc.py      # the follow-up checks, from the saved results
```

## Air drag and an accelerometer wind estimate

Milestones 19 to 21 ran without air drag, used velocity differencing instead of an
accelerometer, and tested only a whole-flight blank input as a failure mode. This
milestone adds linear aerodynamic drag (`0.25 s^-1`) to the simulator, replaces velocity
differencing with a body-frame accelerometer estimator (`AccelWindEstimator`, noise
`0.3 m/s^2`, per-flight bias `0.2 m/s^2`, smoothing `0.2 s`), and tests mid-flight blank
(1.5 s), frozen (1.0 s) and sign-flipped (`-imu`) failure modes on 200 sealed forests per
cell from seed 27,000,000 with no retraining. Hypotheses are in `docs/prereg_m22.md`,
committed before the run. Tables are in `results/drag_accel/` and the walkthrough is
`docs/m22_drag_accel.pdf`.

| Group | Calm, drag | Wind 10%, drag | Wind 20%, drag | Wind 20%, no drag | Wind 20%, frozen 1 s | Wind 20%, mid-blank 1.5 s | Wind 20%, blank | Wind 20%, flipped |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Velocity history (10) | 80.2% | 73.7% | 53.8% | 47.9% | (53.8%) | (53.8%) | (53.8%) | (53.8%) |
| Both, trained on the estimate (10) | 79.4% | 75.7% | 64.6% | 59.1% | 59.2% | 51.3% | 45.2% | 23.1% |
| Both, truth with blank flights (10) | 80.9% | 78.8% | 68.7% | 63.5% | 59.5% | 53.1% | 46.0% | 18.8% |
| Both, trained on the truth (10) | 83.5% | 82.2% | 70.8% | 67.6% | 59.2% | 51.9% | 45.9% | 17.4% |

Mean of ten policies per group on 200 sealed forests per cell, 70 ms of motor lag. Across
the ten `both_estimate` runs, success ranged from 71.5% to 91.5% calm with drag, 59.0% to
78.0% in 20% wind with drag, 36.5% to 59.0% blank, and 14.0% to 32.0% sign-flipped.

![Four groups with the IMU accelerometer estimate with and without drag, and failure modes in 20% wind with drag.](docs/figures/m22_drag_accel.png)

- Seven of eight predictions held.
- Even though drag confounds the accelerometer estimate by about 6% of weight, the
  estimate still earns its keep: in 20% wind with drag, `both_estimate` beats `history`
  by 10.9 points (standard error 3.1; 38 of 20,000 random deals) and beats itself with a
  blank input by 19.4 points (SE 1.7), while staying level with `history` in calm air
  (-0.8, SE 2.8). Pre-registered readout: yes.
- Predicted and wrong (opposite sign): turning on drag helped every group by 3 to 6
  points in 20% wind (`both_estimate` +5.45, SE 0.8; `history` +5.9, SE 1.0) rather than
  hurting them. Because `history` has no wind input, the gain is physical damping from
  linear drag rather than an estimator effect (untested explanation).
- Partial failures degrade smoothly (frozen at 1.0 s: 59.2%; mid-flight blank at 1.5 s:
  51.3%), while an actively wrong sign-flipped input collapses `both_estimate` to 23.1%
  (-22.2 below blank, SE 1.1). Pre-registered readout: yes.
- Sparse forest with 10% wind and drag stayed at 99.5%.
- Limits: linear drag only (no quadratic body drag, ground effect or prop wash), chosen
  IMU noise and bias sizes, exact policy velocity, and no retraining.

```bash
python scripts/drag_accel.py                  # fly all 350 sealed cells, summarise
python scripts/drag_accel_posthoc.py          # the follow-up checks, from the saved results
```

## A decaying learning rate

Across milestones 9 to 17, dense-forest skill wandered widely late in training while
average performance stayed flat, leaving the final snapshot 13.2 points below the chosen
snapshot in milestone 17. This milestone makes one change to milestone 17's 5.2-million-step
recipe: linearly decaying the PPO learning rate from `3e-4` to `0` (`--lr-schedule linear`).
Ten new runs (`linear_lr`, seeds 14000 to 14900, 20 snapshots each) are compared with
milestone 17's ten constant-LR runs on milestone 17's validation (17,000,000) and test
(18,000,000) forests (reused on purpose, so not sealed). Hypotheses are in
`docs/prereg_m23.md`, committed before the run. Tables are in `results/lr_decay/` and the
walkthrough is `docs/m23_lr_decay.pdf`.

| Group | Snapshot | Dense, wind 10% | Dense, calm | Dense, wind 20% | Dense, calm, 110 ms | Second-half span |
| --- | --- | --- | --- | --- | --- | --- |
| Constant LR (M17, 10) | Last snapshot | 53.1% | 63.0% | 35.0% | 57.1% | 26.1 |
| Constant LR (M17, 10) | Chosen | 66.4% | 75.5% | 43.5% | 74.0% | |
| Linear LR decay (10) | Last snapshot | 70.3% | 81.8% | 48.0% | 74.9% | 17.2 |
| Linear LR decay (10) | Chosen | 70.6% | 83.5% | 48.4% | 78.8% | |

Mean of ten runs per group on 200 reused test forests per cell, 70 ms of motor lag unless
stated. Across the ten `linear_lr` runs, final snapshots ranged from 60.5% to 82.0% in
10% wind and 73.0% to 93.5% in calm air.

![Mean dense-forest success across snapshots 1 to 20 for constant LR vs linear LR decay, and last vs chosen snapshots across four conditions.](docs/figures/m23_lr_decay.png)

- Seven of eight predictions held.
- The final snapshot jumped from 53.1% to 70.3% in a 10% wind (+17.2, SE 4.1; 11 of
  20,000 random deals) and from 63.0% to 81.8% in calm air (+18.8, SE 5.1), and the gap
  between chosen and final snapshots collapsed from +13.2 to +0.2 (SE 1.2). Pre-registered
  readout (removes the need for checkpoint selection): yes.
- Predicted and wrong (narrowly): R1 required second-half mean step-to-step change to
  drop by at least 3.0 points; it dropped by 2.70 points (5.0 vs 7.7, SE 0.8), so the
  first readout (a constant learning rate is a major cause of late-training wander) is
  strictly no even though second-half span fell by 8.95 points (17.2 vs 26.1, R2 held).
  Exploratory split: `linear_lr` was still climbing in snapshots 11 to 15 (`|step|=6.2`),
  then settled in snapshots 16 to 20 (`|step|=4.4` vs `7.2`).
- A 10% wind still costs `linear_lr`'s chosen snapshot 12.9 points against calm air
  (83.5% vs 70.6%), confirming sensing is still the wind bottleneck. Sparse-forest (99.0%)
  and blocked-sensor skill (10 of 10 runs) stayed intact.
- Limits: reused milestone 17 forests (not sealed), one schedule (`3e-4` to `0`) and one
  recipe (no velocity history, no wind input, no air drag).

```bash
python scripts/lr_decay.py                    # train linear_lr, fly, summarise
python scripts/lr_decay_posthoc.py            # the follow-up checks, from the saved results
```

## A dissimilar-sensor wind consistency monitor

Milestone 22 showed that blank-input resilience does not cover an actively wrong wind
estimate: a sign-flipped accelerometer input (`-imu`) collapsed `both_estimate` to 23%
under linear drag (`0.25 s^-1`). This milestone tests a run-time fault-detection and
isolation check with no retraining. `WindConsistencyMonitor` in
`forest_flight/estimator.py` compares the primary accelerometer estimate
(`AccelWindEstimator`, noise `0.3 m/s^2`, bias `0.2 m/s^2`, smoothing `0.2 s`) against
an independent velocity-differenced reference (`WindEstimator`, noise `0.02 m/s`,
smoothing `0.2 s`). After a 10-step warm-up (0.20 s), if the two disagree by more than
`0.15` of weight for 5 consecutive steps (0.10 s), the monitor latches and blanks the
wind input to `0.0`. `both_estimate` (10), `both_truth` (10) and `history` (10) flew 200
sealed forests per cell from seed 28,000,000 across normal air and four failure modes.
Hypotheses are in `docs/prereg_m24.md`, committed before the run. Tables are in
`results/wind_monitor/` and the walkthrough is `docs/m24_wind_monitor.pdf`.

| Condition (`both_estimate`, 10 runs) | Unmonitored | Monitored | Difference (SE) | Trip rate | Monitored range |
| --- | --- | --- | --- | --- | --- |
| Calm, IMU | 77.7% | 77.7% | +0.0 (0.0) | 0.0% | 68.0% to 83.0% |
| Wind 20%, IMU | 63.4% | 63.4% | +0.0 (0.0) | 0.0% | 57.0% to 78.5% |
| Wind 20%, flipped (`-imu`) | 20.6% | 39.8% | +19.1 (1.4) | 99.8% | 26.5% to 47.5% |
| Wind 20%, large bias (`+0.30`) | 43.0% | 40.8% | -2.3 (1.7) | 100.0% | 28.5% to 51.5% |
| Wind 20%, mid-flight flip (1.5 s) | 28.3% | 46.0% | +17.6 (1.2) | 90.5% | 34.0% to 53.5% |
| Wind 20%, frozen (1.0 s) | 55.5% | 50.0% | -5.6 (1.0) | 76.3% | 36.5% to 58.0% |
| Wind 20%, whole-flight blank (floor) | 41.2% | 41.2% | | | 32.0% to 49.5% |

Mean of ten policies on 200 sealed forests per cell, density 0.80, 70 ms motor lag,
linear drag `0.25 s^-1`. `both_truth` followed the same pattern (0.0% false trips in
calm at 81.1% and wind 20% at 65.2%; flipped 15.6% to 39.8%, +24.2 SE 1.6; mid-flight
flip 24.9% to 46.1%; large bias 38.8% to 39.5%; frozen 54.5% to 48.6%; blank floor
41.2%). `history` (no wind input) scored 76.5% calm and 50.8% in 20% wind.

![Unmonitored vs monitored success for both_estimate and both_truth across normal air and four fault modes, with trip rates and the blank floor.](docs/figures/m24_wind_monitor.png)

- Seven of eight predictions held.
- Zero false trips in normal flight: 0.0% trips and 0.0-point cost in both calm air and
  20% wind across all 4,000 normal flights per group (M1 and M2 held).
- Large rescues on sign flips: flipped wind rose from 20.6% to 39.8% (+19.1, SE 1.4;
  99.8% trips, within 1.5 points of the 41.2% blank floor; M3 and M4 held), and
  mid-flight flip at 1.5 s rose from 28.3% to 46.0% (+17.6, SE 1.2; M6 held).
  `both_truth` flipped rose from 15.6% to 39.8% (+24.2, SE 1.6; M8 held).
- Predicted and wrong (M5): large constant bias (`+0.30` of weight) tripped 100.0% of
  flights and landed on the blank floor (40.8%), but unmonitored `+0.30` bias was
  already 43.0% (range 26.5% to 51.5%), slightly above the blank floor (-2.3, SE 1.7).
  Because M5 missed, the pre-registered readout (neutralises actively wrong wind inputs
  at negligible cost in normal flight, requiring M1, M2, M3 and M5) is strictly no.
- Real trade-off on stale-sensor failures (M7 held, readout yes): on a frozen sensor at
  1.0 s, blanking tripped 76.3% of flights and cost 5.6 points (55.5% to 50.0%, SE 1.0).
- Limits: assumes the velocity observer is independent of the accelerometer fault
  (common-mode thrust or tilt faults affect both), exact policy velocity, linear drag
  only (`0.25 s^-1`), and blanking cannot exceed the 41% blank floor.

```bash
python scripts/wind_monitor.py                # fly all 280 sealed cells, summarise
python scripts/wind_monitor_posthoc.py        # the follow-up checks, from the saved results
```

## The unified recipe

Milestones 13 to 24 established four separate improvements that had not been trained
together: blocked-edge beams and wide motor lag (30 to 130 ms), a 160 ms velocity history
plus clean wind with one flight in five blank (`truth_blank`), linear aerodynamic drag
(`0.25 s^-1`), and linear learning-rate decay (`3e-4` to `0` over 5.2 million steps).
This milestone trains ten new runs (`unified`, seeds 15000 to 15900, 20 snapshots each)
combining all four ingredients, validates on sealed forests from seed 29,000,000, and
tests `unified` (last and chosen snapshots) alongside `both_estimate`, `both_truth` and
`history` on 200 sealed forests per cell from seed 30,000,000 under linear drag with
`AccelWindEstimator(0.3, 0.2, 0.2)`. Hypotheses are in `docs/prereg_m25.md`, committed
before the run. Tables are in `results/unified_recipe/` and the walkthrough is
`docs/m25_unified_recipe.pdf`.

| Group (drag 0.25 s^-1, IMU) | Calm | Wind 10% | Wind 20% | 10%, 110 ms | 4-cond avg | 20% blank | 20% flip+mon | Sparse 10% | Left blocked |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Unified, last snapshot (10) | 85.3% | 80.8% | 72.0% | 77.3% | 78.8% | 48.0% | 47.0% | 99.5% | 99.1% |
| Unified, chosen snapshot (10) | 84.2% | 81.8% | 71.9% | 75.7% | 78.4% | 49.2% | 48.5% | 99.5% | 99.1% |
| Both, trained on the estimate (M20, 10) | 77.5% | 72.8% | 60.5% | 69.8% | 70.2% | 45.2% | 44.9% | 99.2% | 99.2% |
| Both, trained on the truth (M20, 10) | 80.9% | 77.5% | 65.3% | 73.2% | 74.2% | 46.4% | 44.6% | 99.5% | 98.8% |
| Velocity history (M18, 10) | 78.8% | 70.8% | 50.4% | 65.5% | 66.4% | | | 99.3% | |

Mean of ten runs per group on 200 sealed forests per cell, density 0.80 (sparse and
blocked at 0.15), 70 ms lag unless stated. Across the ten `unified` last snapshots,
success ranged from 81.0% to 91.0% in calm air (sd 3.6), 72.5% to 89.5% in 10% wind,
62.0% to 80.0% in 20% wind (sd 5.1), 72.2% to 87.2% on the 4-condition average (sd 4.1),
37.0% to 59.0% blank, and 41.0% to 54.5% sign-flipped with monitor.

![Four drag+IMU conditions on sealed forests across history, both_estimate, both_truth, unified chosen and unified last, and 20% wind fallback and monitor compatibility.](docs/figures/m25_unified_recipe.png)

- All eight predictions held, and both pre-registered readouts came out yes.
- Shipping the final snapshot directly beats `both_estimate` by +7.8 points in calm air
  (SE 2.0; 15 of 20,000 random deals), +11.5 in 20% wind (SE 2.5; 9 of 20,000), and
  +8.7 on the 4-condition average, and beats `history` by +21.6 in 20% wind (SE 2.6;
  0 of 20,000).
- Checkpoint selection is no longer needed: `unified` chosen minus last is -0.1 points
  in 20% wind (SE 1.2) and -0.5 on the 4-condition average (SE 1.2).
- Blank-input fallback (48.0% vs 45.2% for `both_estimate`), monitor compatibility
  (47.0% on sign-flipped wind, -1.05 vs blank, 99.8% trips), sparse forest (99.5%) and
  blocked-sensor tolerance (99.1%, 10 of 10 runs) are all intact.
- Limits: combined intervention (four ingredients changed together relative to
  `both_estimate`), linear drag only (`0.25 s^-1`), chosen IMU noise/bias sizes, exact
  policy velocity, 21 forward beams, simulation only.

```bash
python scripts/unified_recipe.py              # train unified, validate, test, summarise
python scripts/unified_recipe_posthoc.py      # the follow-up checks, from the saved results
```

## Noisy and biased policy velocity

Across milestones 18 to 25, the policy's own body-frame velocity observation (and its
160 ms velocity history) stayed exact even when wind estimators saw noisy readings. This
milestone adds independent per-step Gaussian velocity noise (`velocity_noise`) and
constant per-flight Gaussian velocity bias (`velocity_bias`) to `forest_flight/env.py`
and flies `unified` (M25 last, 8-step velocity history + IMU), `history` (M18 chosen,
8-step velocity history) and `linear_lr` (M23 last, 1-step velocity control) zero-shot on
200 sealed forests per cell from seed 31,000,000 under linear drag (`0.25 s^-1`).
Hypotheses are in `docs/prereg_m26.md`, committed before the run. Tables are in
`results/velocity_noise/` and the walkthrough is `docs/m26_velocity_noise.pdf`.

| Group (density 0.80, drag 0.25 s^-1) | Calm exact | Calm 0.15 | Calm 0.30 | Calm 0.05 + bias 0.10 | Wind 20% exact | Wind 20% 0.15 | Wind 20% 0.30 | Wind 20% 0.05 + bias 0.10 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Unified (M25 last, 8-vel + IMU) | 84.3% | 83.7% | 81.5% | 79.0% | 71.0% | 70.2% | 67.8% | 65.6% |
| Velocity history (M18, 8-vel) | 77.2% | 75.5% | 74.0% | 73.3% | 51.1% | 50.2% | 47.3% | 47.0% |
| Linear LR (M23 last, 1-vel) | 83.7% | 81.0% | 81.0% | 81.3% | 54.9% | 53.5% | 51.1% | 51.0% |

Mean of ten policies per group on 200 sealed forests per cell, 70 ms motor lag. Across
the ten `unified` policies: calm `0.05 + bias 0.10` ran from 75.5% to 87.0% (sd 3.2),
and 20% wind `0.05 + bias 0.10` ran from 56.5% to 73.5% (sd 6.1).

![Calm air and 20% wind across exact, zero-mean velocity noise (0.05, 0.15, 0.30 m/s) and biased velocity (0.05 + bias 0.10 m/s) for unified, linear_lr and history.](docs/figures/m26_velocity_noise.png)

- Six of eight predictions held.
- `unified` holds up under realistic on-board velocity noise and bias without retraining
  (Readout 1: yes): it loses under 1 point up to `0.15 m/s` zero-mean noise (N1, N2 and
  N3 held), and 5.25 points calm / 5.35 points in 20% wind under `0.05 m/s` noise plus
  `0.10 m/s` bias (N5 and N8 held), staying +18.6 points above `history` (SE 3.1; N6
  held).
- Predicted and wrong (N4): harsh `0.30 m/s` zero-mean noise was predicted to cost at
  least 8 points in 20% wind, and cost only 3.15 points (SE 1.0). Exploratory check: for
  `unified`, `0.10 m/s` constant bias hurt 2.2 to 2.4 points more than `0.30 m/s`
  zero-mean noise (worse in 10 of 10 policies).
- Predicted and wrong (N7, Readout 2: no): an 8-step velocity history did not amplify
  per-step velocity noise relative to a 1-step velocity input (`history` lost 1.7 points
  vs 2.8 for `linear_lr` at `0.15 m/s` calm, -1.05 SE 1.2).
- Limits: simplified Gaussian noise + constant bias model (no correlated VIO drift or
  dropouts), chosen magnitudes, zero-shot only, linear drag only (`0.25 s^-1`), 21
  forward beams, simulation only.

```bash
python scripts/velocity_noise.py              # fly all 300 sealed cells, summarise
python scripts/velocity_noise_posthoc.py      # the follow-up checks, from the saved results
```

## Reference-switching wind fallback

Milestone 24's consistency monitor blanked the wind input to zero on a trip, capping
recovery at the 41% to 48% blank floor and costing 5.6 points on frozen sensors. This
milestone adds `fallback="reference"` to `WindConsistencyMonitor` in
`forest_flight/estimator.py` so a tripped monitor switches from the primary accelerometer
estimator (`AccelWindEstimator(0.3, 0.2, 0.2)`) to the independent velocity-differenced
reference (`WindEstimator(0.02, 0.2)`) instead of blanking. `unified` (M25 last, 10
policies) and `both_estimate` (M20 chosen, 10 policies) flew 260 sealed cells (200
forests per cell from seed 32,000,000, density 0.80, 70 ms lag, linear drag `0.25 s^-1`)
across normal air, four primary-estimator faults, a noisier reference (`0.05 m/s`), and a
reference-corrupted stress test (`-vel`). Hypotheses are in `docs/prereg_m27.md`,
committed before the run. Tables are in `results/wind_fallback/` and the walkthrough is
`docs/m27_wind_fallback.pdf`.

| Condition (`unified`, 10 runs, drag `0.25 s^-1`) | Unmonitored | Blank fallback | Reference fallback | Ref - Blank (SE) | Trip rate | Ref range |
| --- | --- | --- | --- | --- | --- | --- |
| Calm, IMU | 85.0% | | 85.0% | | 0.0% | 79.0% to 90.0% |
| Wind 20%, IMU | 72.8% | | 72.8% | | 0.0% | 66.0% to 77.5% |
| Wind 20%, flipped (`-imu`) | 18.8% | 47.0% | 70.5% | +23.5 (2.2) | 99.7% | 63.5% to 76.0% |
| Wind 20%, large bias (`+0.30`) | 44.6% | 46.0% | 71.8% | +25.8 (2.4) | 100.0% | 63.5% to 79.5% |
| Wind 20%, mid-flight flip (1.5 s) | | 53.3% | 69.5% | +16.2 (2.0) | 87.6% | 61.5% to 76.5% |
| Wind 20%, frozen (1.0 s) | 59.1% | 56.8% | 68.2% | +11.5 (1.0) | 72.8% | 60.0% to 73.5% |
| Wind 20%, flipped, noisy ref (`0.05 m/s`) | 18.8% | 47.0% | 69.7% | +22.6 (1.9) | 99.7% | 61.0% to 74.5% |
| Wind 20%, ref flipped (`-vel`) | 72.8% | 47.2% | 18.9% | -28.4 (2.3) | 99.8% | 13.5% to 24.5% |

Mean of ten policies on 200 sealed forests per cell. `both_estimate` (10 policies)
followed the same pattern: 61.5% normal 20% wind, flipped 41.8% blank to 60.5% ref
(+18.6, SE 2.0), large bias 39.6% blank to 61.1% ref (+21.6, SE 1.5), and frozen 54.1%
unmonitored to 58.8% ref.

![Unmonitored, blank fallback and reference fallback across primary faults and the reference-corrupted stress test on unified, plus continuity on both_estimate.](docs/figures/m27_wind_fallback.png)

- All eight predictions held, and both pre-registered readouts came out yes.
- Zero false trips in normal flight: 0.0% trips and 0.0-point cost in calm air (85.0%)
  and 20% wind (72.8%) across 4,000 normal flights (S1 held).
- Near-normal recovery across every primary fault (Readout 1: yes): flipped IMU rose from
  47.0% blank to 70.5% ref (+23.5, SE 2.2, within 2.3 points of normal; S2), large bias
  from 46.0% to 71.8% (+25.8, SE 2.4; S3), mid-flight flip from 53.3% to 69.5% (+16.2,
  SE 2.0; S4), and frozen from 56.8% blank / 59.1% unmonitored to 68.2% (+11.5 vs blank,
  +9.1 vs unmonitored, removing the frozen-sensor penalty; S5). Recovery held with a
  noisier `0.05 m/s` reference (69.7%, +22.6 vs blank; S6) and on `both_estimate` (S8).
- Severe failure mode when the reference itself is corrupted (S7, Readout 2: yes): with a
  sign-flipped reference (`-vel`), a two-sensor residual check cannot tell which sensor
  failed; switching into the bad reference dropped `unified` to 18.9% (-28.4 vs blanking
  at 47.2%, SE 2.3; worse in 10 of 10 policies).
- Limits: two-sensor residual cannot isolate primary vs reference faults, linear drag
  only (`0.25 s^-1`), exact policy velocity, 21 forward beams, simulation only.

```bash
python scripts/wind_fallback.py               # fly all 260 sealed cells, summarise
python scripts/wind_fallback_posthoc.py       # the follow-up checks, from the saved results
```

## Three-way wind fault isolation

Milestone 27's reference-switching fallback recovered near-normal performance on primary
accelerometer faults but collapsed to 19% when the reference velocity estimator failed,
because a two-sensor check cannot isolate which sensor is wrong. This milestone adds a
third dissimilar wind cue (`TiltWindEstimator`, using only body tilt, spin rate, and
modelled thrust, with neither accelerometer nor velocity sensor) and `fallback="isolate"`
to `WindConsistencyMonitor` in `forest_flight/estimator.py`. On trip, the monitor
immediately blanks the wind input until `isolate_warmup=50` (1.0 s), then latches onto
whichever channel beats the other by at least `0.10` and stays within `0.15` of the
arbiter for 5 consecutive steps (otherwise staying on blank). `unified` (M25 last, 10
policies) and `both_estimate` (M20 chosen, 10 policies) flew 260 sealed cells (200
forests per cell from seed 33,000,000, density 0.80, 70 ms lag, linear drag `0.25 s^-1`)
across normal air, four primary faults, two reference faults, and a simultaneous dual
fault. Hypotheses are in `docs/prereg_m28.md`, committed before the run. Tables are in
`results/wind_isolation/` and the walkthrough is `docs/m28_wind_isolation.pdf`.

| Condition (`unified`, 10 runs, drag `0.25 s^-1`) | Unmonitored | Blank | Ref fallback | Isolate | Iso - Blank (SE) | Isolation (P/R/B) | Isolate range |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Calm, IMU | 86.0% | | | 86.0% | | trips 0.0% | 80.5% to 90.0% |
| Wind 20%, IMU | 73.2% | | | 73.2% | | trips 0.0% | 65.0% to 81.5% |
| Wind 20%, flipped (`-imu`) | | 49.3% | 69.3% | 64.2% | +14.8 (1.7) | P:2% R:83% B:15% | 60.5% to 68.5% |
| Wind 20%, large bias (`+0.30`) | | 47.7% | | 65.7% | +17.9 (1.7) | P:1% R:86% B:13% | 55.0% to 73.0% |
| Wind 20%, mid-flight flip (1.5 s) | | 55.0% | | 68.8% | +13.8 (1.9) | P:1% R:86% B:2% | 63.0% to 75.5% |
| Wind 20%, frozen (1.0 s) | 60.4% | | | 64.1% | vs raw +3.7 (0.9) | P:12% R:42% B:20% | 57.5% to 74.5% |
| Wind 20%, ref flipped (`-vel`) | | 50.5% | 20.1% | 64.6% | +14.2 (2.0) | P:84% R:3% B:13% | 60.0% to 72.5% |
| Wind 20%, ref large bias (`+0.30`) | | | 42.0% | 65.5% | vs ref +23.5 (2.8) | P:85% R:2% B:13% | 60.5% to 74.0% |
| Wind 20%, dual fault (`-imu`, ref `+0.30`) | | 48.1% | | 46.0% | -2.2 (0.5) | P:14% R:10% B:74% | 38.0% to 51.5% |

Mean of ten policies on 200 sealed forests per cell. `both_estimate` (10 policies)
followed the same pattern: flipped 44.1% blank to 58.1% isolate (+14.0, SE 1.4; R:87%),
ref flipped 24.5% ref / 44.0% blank to 58.3% isolate (+33.8 vs ref, +14.3 vs blank;
P:88%), and dual fault 41.7% (P:14%, R:11%, B:74%).

![Left: unified across primary, reference and dual faults comparing blank, reference fallback, and three-way isolate. Right: arbiter isolation outcomes.](docs/figures/m28_wind_isolation.png)

- Five of eight predictions held; both pre-registered readouts came out strictly **no**.
- Zero false alarms in normal flight (I1 held: 0.0% trips and +0.00-point cost in calm
  and 20% wind) and reference-fault collapse eliminated: `-vel` jumped from 20.1% to
  64.6% (+44.5, SE 2.1; P:84%) and reference `+0.30` bias from 42.0% to 65.5% (+23.5,
  SE 2.8; P:85%; I3 held). Primary faults recovered to 64.1% to 68.8% (I5, I6 and I8
  held; 10 of 10 policies better in every single-fault cell except frozen at 9 of 10).
- Predicted and wrong (I2 and I4, Readout 1: no): start-of-flight isolation missed its
  `+15`-point bar over blanking by 0.85 points on `-vel` (+14.15) and 0.15 points on
  `-imu` (+14.85). Exploratory timing check: start-of-flight faults trip at 0.30 to
  0.33 s and sit on blank until 1.23 to 1.29 s (the 1.0 s warm-up), whereas mid-flight
  flips isolate in 0.18 s and reach 68.8%.
- Predicted and wrong (I7, Readout 2: no): on the simultaneous dual fault, `isolate`
  stayed within 2.2 points of blanking (46.0% vs 48.1%) and kept 74.5% of flights on
  blank, but wrong-latched on 23.9% of flights against a `<10%` bar.
- Limits: 1.0 s warm-up cost on start-of-flight faults, 23.9% dual-fault wrong-latching,
  common-mode attitude/thrust faults untested, linear drag only (`0.25 s^-1`), exact
  policy velocity, 21 forward beams, simulation only.

```bash
python scripts/wind_isolation.py              # fly all 260 sealed cells, summarise
python scripts/wind_isolation_posthoc.py      # the follow-up checks, from the saved results
```

## Dead range beams with a per-beam health flag

Dead range beams (reading `4.0 m` regardless of obstacles) remained unsolved after
milestones 9, 11 and 13, with observability as the standing explanation. This milestone
adds a 27-float per-beam health flag (`beam_health=True`, `1.0` healthy, `0.0` dead) and
a mixed fault training schedule (`fault="mixed_dead_blocked"`: 40% dead fan beams, 30%
blocked edge, 30% clean) to `forest_flight/env.py` and `scripts/train.py`. Two matched
ten-run arms trained for 2.6 million steps on the `unified` recipe with linear LR decay:
`dead_flagged` (seeds 16000 to 16900, with the health flag) and `dead_unflagged` (seeds
17000 to 17900, without it). Both flew alongside M25 `unified` (5.2M steps) on 200 sealed
forests per cell from seed 34,000,000 under 70 ms lag, linear drag `0.25 s^-1`, and
`AccelWindEstimator(0.3, 0.2, 0.2)` (280 cells total). Hypotheses are in
`docs/prereg_m29.md`, committed before the run. Tables are in `results/dead_beam_flag/`
and the walkthrough is `docs/m29_dead_beam_flag.pdf`.

| Condition (seed 34,000,000, drag `0.25 s^-1`) | dead_flagged (2.6M) | dead_unflagged (2.6M) | unified (M25, 5.2M) | Flagged - Unflagged (SE) | Flagged range |
| --- | --- | --- | --- | --- | --- |
| Left half dead, sparse 0.15, calm | 91.2% | 88.8% | 89.6% | +2.3 (2.8) | 76.0% to 97.0% |
| Right half dead, sparse 0.15, calm | 87.1% | 88.8% | 93.3% | -1.7 (3.3) | 77.0% to 98.5% |
| Centre 5 dead, sparse 0.15, calm | 74.3% | 71.7% | 73.2% | +2.6 (2.4) | 64.0% to 85.0% |
| Centre 5 dead, dense 0.50, wind 10% | 32.0% | 28.3% | 28.9% | +3.7 (2.8) | 23.5% to 42.5% |
| Left half dead, dense 0.50, wind 10% | 60.7% | 56.8% | 61.6% | +4.0 (5.4) | 31.5% to 73.5% |
| Centre 5 frozen (1.0 s), sparse 0.15, calm | 83.5% | 82.9% | 83.2% | +0.5 (1.4) | 79.0% to 93.0% |
| Left 5 blocked, sparse 0.15, wind 10% | 98.6% | 99.0% | 99.8% | -0.4 (0.5) | 96.0% to 99.5% |
| Clean, dense 0.80, calm | 59.4% | 73.3% | 84.3% | -13.9 (3.4) | 50.5% to 72.5% |
| Clean, dense 0.80, wind 20% | 47.6% | 57.5% | 69.2% | -9.9 (3.3) | 40.5% to 62.5% |
| Centre 5 dead, unflagged (`flag=1`), 0.15, calm | 71.5% | | | vs flagged -2.8 (0.9) | 64.0% to 82.0% |

![Left: dead, frozen and blocked range beams across dead_flagged, dead_unflagged and unified. Right: clean dense-forest OOD penalty and flag-honesty check.](docs/figures/m29_dead_beam_flag.png)

- Three of eight predictions held (`D4`, `D6`, `D7`); both pre-registered readouts came
  out strictly **no**.
- Observability alone did not unlock dead-beam tolerance (D1, D2 and D3 wrong): every
  dead-beam difference between `dead_flagged` and `dead_unflagged` was `-1.7` to `+4.0`
  points, all well within chance (4,042 to 12,740 of 20,000 random deals). Unflagged
  dead-beam training still stalled (`-2.27` vs `unified`; D4 held). Blocked-beam
  tolerance (`98.6%`, 10 of 10 runs; D6 held) and frozen-beam performance (`83.5%`; D7
  held) stayed intact.
- Unexpected clean dense-forest OOD penalty (D5 wrong): adding the 27-float health flag
  cost `-13.9` points in clean calm dense forest (`59.4%` vs `73.3%`, SE 3.4; 34 of
  20,000 deals) and `-9.9` points in 20% wind (`47.6%` vs `57.5%`, SE 3.3; 212 of
  20,000), even though `dead_flagged` converged slightly higher inside the training range
  (`96.5%` vs `95.8%` at 2.6M steps).
- Flag-honesty check (D8 wrong): forcing `flag=1` during `centre 5 dead` dropped
  `dead_flagged` by `-2.8` points paired (SE 0.9, worse in 8 of 10 runs; 12 of 1,024 sign
  patterns), showing the policy used the flag slightly but far below the 5-point bar.
- Limits: feedforward `[128, 128]` MLP with no range-reading memory, 2.6M steps vs 5.2M
  for `unified`, `R_LOOK` discourages yaw scanning, linear drag only (`0.25 s^-1`), exact
  policy velocity, 21 forward beams, simulation only. `unified` (M25 last) remains the
  best usable policy.

```bash
python scripts/dead_beam_flag.py              # train both arms, fly all 280 sealed cells, summarise
python scripts/dead_beam_flag_posthoc.py      # the follow-up checks, from the saved results
```

## Tightened three-way wind fault isolation with unlatching

Milestone 28's three-way tilt-equilibrium arbiter (`fallback="isolate"`, permanent latch)
eliminated milestone 27's reference-fault collapse, but permanently wrong-latched on
23.9% of simultaneous dual-sensor faults and paid a 1.0 s warm-up delay on start-of-flight
faults. This milestone adds optional continuous unlatching (`isolate_unlatch_err=0.20`,
`isolate_unlatch_steps=15`) and tightened confirmation (`isolate_warmup=25`,
`isolate_steps=15`, `isolate_max_err=0.13`, `isolate_margin=0.12`) to
`WindConsistencyMonitor` in `forest_flight/estimator.py` (with `isolate_unlatch_err=None`
as the default preserving M28), and tests `isolate_v2` head-to-head against M28
`isolate_v1`, `blank`, `reference` and unmonitored flight on 200 sealed forests per cell
from seed 35,000,000 (280 cells total, density 0.80, 70 ms lag, linear drag `0.25 s^-1`).
Hypotheses are in `docs/prereg_m30.md`, committed before the run. Tables are in
`results/wind_isolation_v2/` and the walkthrough is `docs/m30_wind_isolation_v2.pdf`.

| Condition (`unified`, 10 runs, drag `0.25 s^-1`) | Unmonitored | Blank | Ref | M28 v1 | M30 v2 | v2 - Blank (SE) | v2 End (P/R/B) | v2 range |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Calm, IMU | 85.5% | | | | 85.5% | | trips 0.0% | 80.5% to 90.0% |
| Wind 20%, IMU | 73.8% | | | | 73.8% | | trips 0.0% | 68.5% to 80.0% |
| Wind 20%, flipped (`-imu`) | | 50.7% | 71.8% | 65.3% | 63.9% | +13.2 (1.7) | P:1% R:71% B:27% | 59.5% to 70.5% |
| Wind 20%, large bias (`+0.30`) | | 50.0% | | | 65.0% | +14.9 (1.7) | P:1% R:74% B:25% | 57.5% to 72.0% |
| Wind 20%, mid-flight flip (1.5 s) | | 57.8% | | | 67.0% | +9.2 (1.1) | P:0% R:67% B:23% | 60.5% to 73.5% |
| Wind 20%, frozen (1.0 s) | 62.0% | | | | 62.8% | vs raw +0.7 (0.9) | P:1% R:23% B:50% | 56.5% to 71.5% |
| Wind 20%, ref flipped (`-vel`) | | 51.0% | 23.9% | 65.5% | 63.9% | +12.8 (1.5) | P:70% R:2% B:28% | 59.0% to 70.0% |
| Wind 20%, ref large bias (`+0.30`) | | | 40.8% | | 65.0% | vs ref +24.2 (2.2) | P:73% R:1% B:26% | 59.0% to 71.5% |
| Wind 20%, dual fault (`-imu`, ref `+0.30`) | | 50.2% | | 48.7% | 49.9% | -0.3 (0.4) | P:6% R:1% B:92% | 42.0% to 56.5% |

Mean of ten policies on 200 sealed forests per cell. `both_estimate` (10 policies)
followed the same pattern: flipped 43.7% blank to 57.9% v2 (+14.2, SE 1.8; R:76%),
ref flipped 25.4% ref to 58.5% v2 (+33.1, SE 1.7; P:75%), and dual fault 42.6% with
6.8% end-of-flight wrong-latching (`ever 19.3%`, `unlatched 13.1%`, `B:92%`).

![Left: unified across primary, reference and dual faults comparing blank, reference, M28 v1 and M30 v2. Right: head-to-head M28 v1 vs M30 v2 isolation outcomes and unlatch rates.](docs/figures/m30_wind_isolation_v2.png)

- Four of eight predictions held (`J1`, `J3`, `J7`, `J8`). Readout 2 (dual-fault
  fail-safe `<10%` wrong-latch) came out **yes**; Readout 1 (symmetric single-sensor
  isolation, J1 to J5) came out **no**.
- Dual-fault wrong-latching solved (`J7` and `J8` held): end-of-flight wrong-latching
  fell from 27.7% (M28 v1) to 6.8% (M30 v2; `ever 17.1%`, `unlatched 11.0%`), keeping
  dual-fault success on the blank floor (49.9% vs 50.2%, -0.3 SE 0.4; +1.20 SE 0.4 over
  M28 v1 in 9 of 10 policies) with 0.0% false trips in normal flight (`J1` held).
- Trade-off on single-sensor faults (`J2`, `J4`, `J5`, `J6` wrong): continuous unlatching
  also fired on 10% to 16% of healthy single-fault flights during agile dense-forest
  maneuvers, raising end-of-flight blank share from 13% to 14% (v1) to 25% to 28% (v2)
  and costing ~1.5 points against M28 v1 on `-imu` (63.9% vs 65.3%) and `-vel` (63.9% vs
  65.5%), while still eliminating M27's reference-fault collapse (+40.0 over 23.9% on
  `-vel`, +24.2 over 40.8% on reference bias).
- Operating choice: use M28 `isolate_v1` (`isolate_unlatch_err=None`) for slightly higher
  single-fault recovery, or M30 `isolate_v2` (`isolate_unlatch_err=0.20`) for dual-fault
  fail-safe operation (`<7%` wrong-latching).
- Limits: unlatching vs single-fault recovery trade-off, common-mode attitude/thrust
  faults untested, linear drag only (`0.25 s^-1`), exact policy velocity, 21 forward
  beams, simulation only.

```bash
python scripts/wind_isolation_v2.py           # fly all 280 sealed cells, summarise
python scripts/wind_isolation_v2_posthoc.py   # the follow-up checks, from the saved results
```

## Temporal range-reading memory for dead range beams

Milestone 29 refuted the observability-only hypothesis for dead range beams on this
feedforward `[128, 128]` MLP. This milestone tests whether short-term temporal range
memory (`range_history=5, range_history_stride=6`: current range frame plus 4 past
frames spanning `0.48 s`, `204` obs floats), without any external health flag, unlocks
dead-beam and frozen-beam tolerance without milestone 29's clean dense-forest penalty.
Ten new runs (`range_mem`, seeds `18000` to `18900`, `2.6M` steps, `mixed_dead_blocked`,
linear LR decay) flew alongside milestone 29's matched `dead_unflagged` control (`2.6M`
steps, `96` obs floats) and milestone 25's `unified` (`5.2M` steps, `96` obs floats) on
200 sealed forests per cell from seed `36,000,000` under `70 ms` lag, linear drag
`0.25 s^-1`, and `AccelWindEstimator(0.3, 0.2, 0.2)` (`280` cells total). Hypotheses are
in `docs/prereg_m31.md`, committed before the run. Tables are in
`results/dead_beam_memory/` and the walkthrough is `docs/m31_dead_beam_memory.pdf`.

| Condition (seed `36,000,000`, drag `0.25 s^-1`) | range_mem (2.6M) | dead_unflagged (2.6M) | unified (M25, 5.2M) | Mem - Unflagged (SE) | range_mem range |
| --- | --- | --- | --- | --- | --- |
| Left half dead, sparse 0.15, calm | 85.7% | 89.5% | 89.7% | -3.8 (2.3) | 79.0% to 94.0% |
| Right half dead, sparse 0.15, calm | 88.4% | 90.2% | 93.0% | -1.8 (2.3) | 84.0% to 93.5% |
| Centre 5 dead, sparse 0.15, calm | 74.2% | 74.0% | 73.7% | +0.2 (1.5) | 68.5% to 80.5% |
| Centre 5 dead, dense 0.50, wind 10% | 29.3% | 27.4% | 29.4% | +1.9 (2.5) | 17.5% to 40.0% |
| Left half dead, dense 0.50, wind 10% | 42.6% | 56.0% | 58.2% | -13.4 (4.4) | 36.0% to 50.5% |
| Centre 5 frozen (1.0 s), sparse 0.15, calm | 82.1% | 84.6% | 85.2% | -2.5 (1.2) | 79.5% to 87.0% |
| Left 5 blocked, sparse 0.15, wind 10% | 97.5% | 98.7% | 99.4% | -1.2 (0.5) | 94.5% to 99.5% |
| Clean, dense 0.80, calm | 40.1% | 73.5% | 84.7% | -33.4 (4.0) | 29.0% to 54.0% |
| Clean, dense 0.80, wind 20% | 31.5% | 58.9% | 70.6% | -27.4 (3.2) | 21.0% to 40.5% |
| Centre 5 dead, static history, 0.15, calm | 75.8% | | | vs real hist +1.6 (0.9) | 71.0% to 81.5% |

![Left: dead, frozen and blocked range beams across range_mem, dead_unflagged and unified. Right: clean dense-forest OOD collapse and real-vs-static history ablation.](docs/figures/m31_dead_beam_memory.png)

- Two of eight predictions held (`K6`, `K7`); both pre-registered decision readouts came
  out strictly **no**.
- Raw range frame-stacking did not help dead or frozen beams (`K1` to `K4` wrong): sparse
  `centre 5 dead` was flat (`+0.25`, SE `1.5`), sparse half-fan dead was `-2.75` (SE
  `1.3`), frozen centre beams were `-2.50` (SE `1.2`), and dense `left_half` dead dropped
  `-13.4` points (`42.6%` vs `56.0%`, SE `4.4`; `88` of `20,000` deals). Blocked-beam
  tolerance stayed intact (`97.5%`, `10` of `10` runs; `K6` held).
- Past frames were not used (`K8` wrong, opposite sign): overwriting the 4 past range
  frames with copies of the current frame (`static history`) scored `+1.6` points higher
  on `centre 5 dead` (`75.8%` vs `74.2%`, SE `0.9`; `7` better, `1` same, `2` worse).
- Severe clean dense-forest OOD collapse (`K5` wrong): `range_mem` dropped `-33.4` points
  calm (`40.1%` vs `73.5%`, SE `4.0`; `0` of `20,000` deals) and `-27.4` points in 20%
  wind (`31.5%` vs `58.9%`, SE `3.2`; `0` of `20,000` deals), despite converging to the
  exact same `95.8%` training-range score as `dead_unflagged`. Together with milestone 29
  (`+27` dims -> `-13.9` calm / `-9.9` wind 20%; `+108` dims -> `-33.4` / `-27.4`),
  widening the raw input of this `[128, 128]` MLP destroys dense-forest OOD generalization.
- Limits: raw frame-stacking on a `[128, 128]` MLP (not a recurrent policy or compact
  occupancy map), `2.6M` vs `5.2M` steps against `unified`, linear drag only
  (`0.25 s^-1`), exact policy velocity, 21 forward beams, simulation only. `unified`
  (M25 last) remains the best usable policy.

```bash
python scripts/dead_beam_memory.py            # train range_mem, fly all 280 sealed cells, summarise
python scripts/dead_beam_memory_posthoc.py    # the follow-up checks, from the saved results
```

## Unified stack hardening and C++20 port

Milestone 32 wraps three zero-training hardening tracks around the existing 10 Milestone
25 `unified` last snapshots (96-float observation, zero retraining), evaluated on 200
sealed forests per cell from seed `37,000,000` (`240` policy-cell rows across 24 cells,
`70 ms` motor lag, linear drag `0.25 s^-1`, `AccelWindEstimator(0.3, 0.2, 0.2)`).
Hypotheses are in `docs/prereg_m32.md`, committed before the run (`df83bea`). Tables are
in `results/m32_hardening/` and the walkthrough is `docs/m32_hardening.pdf`.

| Track A: `RangeMemoryFilter` (zero-shot) | No Mem mean (range) | Range Mem mean (range) | Paired Delta (SE) |
| --- | --- | --- | --- |
| Clean, dense 0.80, wind 20% | 73.3% (64.0 to 80.5) | 69.0% (58.0 to 75.5) | -4.25 (1.41) |
| Centre 5 dead, sparse 0.15, calm | 71.5% (65.0 to 82.5) | 72.7% (66.0 to 80.0) | +1.15 (0.89) |
| Centre 5 dead, dense 0.50, wind 10% | 30.1% (22.5 to 44.5) | 30.8% (23.0 to 39.0) | +0.65 (1.21) |
| Left half dead, dense 0.50, wind 10% | 63.9% (43.5 to 88.0) | 67.5% (49.5 to 83.5) | +3.70 (3.29) |
| Right half dead, dense 0.50, wind 10% | 70.3% (49.0 to 88.0) | 68.2% (44.5 to 87.5) | -2.10 (1.50) |
| Left 5 blocked, sparse 0.15, wind 10% | 99.4% (99.0 to 100.0) | 99.2% (98.0 to 100.0) | -0.15 (0.29) |

| Track B: VIO degradation (dense 0.80, wind 20%) | SR mean (range) | Delta vs Clean (SE) | Monitor (Trip / IsoP / IsoR) |
| --- | --- | --- | --- |
| Clean VIO + `isolate_v2` | 73.3% (64.0 to 80.5) | +0.00 (0.00) | 0.0% / 0.0% / 0.0% |
| Drift `0.05` / `0.10` / `0.20` m/s/sqrt(s) | 72.2% / 67.3% / 50.4% | -1.10 / -5.95 / -22.90 | |
| Scale `+15%` / `+30%` / `-15%` | 77.1% / 78.1% / 56.7% | +3.80 / +4.80 / -16.60 | |
| Freeze `0.5 s` (no monitor / `+ isolate_v2`) | 61.1% / 59.6% | -12.20 / -13.65 | 45.5% / 27.4% / 2.6% |
| Freeze `1.0 s` (`+ isolate_v2`) | 38.2% (29.0 to 51.5) | -35.05 (1.82) | 72.8% / 40.6% / 7.3% |
| Zero `0.5 s` (no monitor / `+ isolate_v2`) | 18.2% / 18.4% | -55.10 / -54.90 | 87.2% / 62.3% / 0.1% |

![Left: Track A zero-shot RangeMemoryFilter vs baseline across six scenarios. Right: Track B VIO drift, scale error, and velocity dropouts on dense 0.80 forests in 20% wind.](docs/figures/m32_hardening.png)

- Five of nine pre-registered predictions held (Track A: `1/3`, Track B: `1/3`, Track C:
  `3/3`).
- **Track C (C++20 `unified` stack, C1 to C3 held):** All six new C++20 components
  (`WindEstimator`, `AccelWindEstimator`, `TiltWindEstimator`, `WindConsistencyMonitor`
  with M30 unlatching, `RangeMemoryFilter`, and `UnifiedObsBuilder`) pass `14/14`
  differential tests against Python, catch `14/14` planted bugs, and run a full 50 Hz
  unified step in `27.26 us` mean / `44.17 us` p99 (`0.22%` of `20 ms`) single-threaded
  on an Apple Silicon MacBook Air (laptop figures only, not microcontroller timings).
- **Track A (`RangeMemoryFilter`, A2 held, A1 and A3 wrong):** Blocked-beam tolerance
  stayed intact (`99.2%` vs `99.4%`), but zero-shot obstacle projection regressed clean
  dense flight by `-4.25` points (`69.0%` vs `73.3%`, SE `1.41`, worse in `8/10` runs)
  and gave no reliable half-fan gain (`+3.70` left, `-2.10` right). Keep it off by
  default on `unified`.
- **Track B (VIO degradation, B1 held, B2 and B3 wrong):** Low drift (`0.05`) cost
  `-1.10` points while high drift (`0.20`) dropped `-22.90` points (`50.4%`). Scale error
  showed an unpredicted `20.4`-point asymmetry (`+15%` rose to `77.1%` in `10/10` runs;
  `-15%` dropped to `56.7%` in `10/10` runs). Zeroing velocity for `0.5 s` collapsed to
  `18.2%` (`80.3%` crashes) vs `61.1%` for a `0.5 s` freeze; `isolate_v2` had `0.0%`
  false trips in clean air and consistently isolated the healthy accelerometer during
  dropouts (`27.4%` vs `2.6%` on freeze, `62.3%` vs `0.1%` on zero; B3 missed strictly
  because `0.5 s` freeze tripped `45.5%` vs the `>50%` bar).
- Limits: zero-shot filter only, synthetic VIO fault magnitudes, Apple Silicon laptop
  timings, linear drag only (`0.25 s^-1`), 21 forward beams, simulation only.

```bash
python scripts/m32_hardening.py               # fly all 240 sealed cells, summarise
python scripts/m32_hardening_posthoc.py       # paired checks, scorecard and figure
```

## A recurrent policy for dead range beams

Milestones 29 and 31 made the policy's input larger to help with dead range beams, and
both lost clean dense-forest skill. This milestone keeps the exact 96-float `unified`
observation and replaces the feedforward `[128, 128]` MLP with a recurrent policy
(`RecurrentPPO` from sb3-contrib, `MlpLstmPolicy`, one LSTM layer of 128, then `[128]`
for policy and value). Ten new runs (`recurrent_mem`, seeds `19000` to `19900`, `2.6M`
steps, `mixed_dead_blocked`, linear LR decay, last snapshot) flew beside milestone 29's
matched `dead_unflagged` (same recipe, inputs and budget, no memory) and milestone 25's
`unified` on 200 sealed forests per cell from seed `38,000,000` under `70 ms` lag, linear
drag `0.25 s^-1` and `AccelWindEstimator(0.3, 0.2, 0.2)` (`280` cells). Hypotheses are in
`docs/prereg_m33.md`, committed before the run. Tables are in
`results/dead_beam_recurrent/` and the walkthrough is `docs/m33_dead_beam_recurrent.pdf`.

| Condition (seed `38,000,000`, drag `0.25 s^-1`) | recurrent_mem (LSTM, 2.6M) | dead_unflagged (MLP, 2.6M) | unified (M25, 5.2M) | Rec - Unflagged (SE) |
| --- | --- | --- | --- | --- |
| Left half dead, sparse 0.15, calm | 91.3% | 88.9% | 90.4% | +2.4 (2.6) |
| Right half dead, sparse 0.15, calm | 85.6% | 88.0% | 92.5% | -2.4 (2.8) |
| Centre 5 dead, sparse 0.15, calm | 72.2% | 74.2% | 73.8% | -1.9 (1.8) |
| Centre 5 dead, dense 0.50, wind 10% | 28.3% | 29.9% | 29.6% | -1.6 (2.8) |
| Left half dead, dense 0.50, wind 10% | 55.0% | 57.1% | 60.9% | -2.1 (4.8) |
| Centre 5 frozen (1.0 s), sparse 0.15, calm | 81.8% | 84.0% | 82.7% | -2.2 (1.0) |
| Left 5 blocked, sparse 0.15, wind 10% | 97.9% | 98.8% | 99.6% | -0.9 (0.4) |
| Clean, dense 0.80, calm | 63.8% | 75.2% | 86.3% | -11.5 (4.1) |
| Clean, dense 0.80, wind 20% | 47.3% | 61.5% | 73.3% | -14.2 (3.7) |
| Centre 5 dead, memory wiped every step, sparse 0.15, calm | 27.4% | | | vs kept -44.8 (8.4) |

![Left: dead, frozen and blocked range beams across recurrent_mem, dead_unflagged and unified. Right: clean dense forest, and recurrent_mem with its memory kept and wiped at every step, with dead beams and, in the follow-up check, without.](docs/figures/m33_dead_beam_recurrent.png)

- Three of eight predictions held (`L6`, `L7`, `L8`). Readout 1 (memory unlocks dead-beam
  tolerance without hurting clean flight) is **no**.
- Memory did not help dead or frozen beams (`L1` to `L4` wrong): every dead-beam
  condition is within about 2.4 points of the matched policy without memory, all within
  chance in 20,000 random deals. Blocked-beam tolerance stayed (`97.9%`, `10` of `10`).
- Clean dense forest got worse with the input the same size (`L5` wrong): `-11.5` points
  calm (`246` of `20,000` deals) and `-14.2` in 20% wind (`28` of `20,000`), although
  training-range success matched (`96.5%` vs `95.8%`). So the dense-forest losses of
  milestones 29, 31 and 33 are not only a cost of a larger input.
- `L8` held, but it does not show memory of dead beams. A follow-up check (not
  pre-registered, 200 forests per policy from seed `38,500,000`) flew the same policies in
  clean sparse forest with no dead beams: `98.2%` with the memory kept, `27.8%` wiped,
  the same level as wiped with the centre five dead (`27.4%`). The policy cannot fly
  without its memory at all (`results/dead_beam_recurrent/reset_check.md`).
- Limits: one LSTM size at `2.6M` steps (recurrent policies often need longer), training
  about six times slower than the MLP, no C++ port, linear drag only, exact policy
  velocity, 21 forward beams, simulation only. `unified` (M25 last) remains the best
  usable policy.

```bash
python scripts/dead_beam_recurrent.py              # train recurrent_mem, fly all 280 sealed cells, summarise
python scripts/dead_beam_recurrent_posthoc.py      # the follow-up checks, from the saved results
python scripts/dead_beam_recurrent_reset_check.py  # memory wiped without dead beams (exploratory)
```

## Both pilots on a real autopilot stack (PX4 software-in-the-loop)

Every earlier result came from forest-flight's own MuJoCo simulator. This milestone moved both
pilots, unchanged, onto PX4 v1.18.0 in software-in-the-loop with Gazebo Harmonic (gz-sim
8.10.0), so PX4's own EKF2 estimator and controllers sit between the pilot and the motors.
The vehicle is PX4's x500 (2 kg) with its 2D lidar moved over the body centre, flown under
Froude scaling `s = 5` (lengths x5, speeds and times x2.24, rates /2.24, thrust as a fraction
of hover), so both pilots see the PX4 world divided back into Crazyflie units. The gap
pilot's planner sends velocity setpoints; the C++20 `unified` stack (M25 policy,
`isolate_v2` monitor) sends body rates and thrust as `MPC_THR_HOVER * (1 + a0)`, both over
MAVLink offboard at 50 Hz model time. 240 scored flights (20 empty fields and 50 sealed
forests at each of two densities, per pilot, from seed `39,000,000`) were paired with the
same forests in MuJoCo. Hypotheses and three dated amendments are in `docs/prereg_m34.md`,
tables in `results/m34_px4/summary.md`, and the walkthrough is `docs/m34_px4_sitl.pdf`.

| Pilot | Condition | MuJoCo | PX4 SITL | PX4 - MuJoCo | Paired exact McNemar p |
| --- | --- | --- | --- | --- | --- |
| Gap pilot (planner only) | empty field (20) | 20/20 | 20/20 | 0 | |
| Gap pilot (planner only) | 0.15 trees/m^2 (50) | 50/50 | 49/50 | -2 pts | 1.00 |
| Gap pilot (planner only) | 0.30 trees/m^2 (50) | 45/50 | 43/50 | -4 pts | 0.69 |
| C++20 `unified` stack | empty field (20) | 20/20 | 20/20 | 0 | |
| C++20 `unified` stack | 0.15 trees/m^2 (50) | 50/50 | 48/50 | -4 pts | 0.50 |
| C++20 `unified` stack | 0.30 trees/m^2 (50) | 50/50 | 46/50 | -8 pts | 0.12 |

![Success on the same 50 forests in MuJoCo and PX4 software-in-the-loop, with 95% Wilson intervals.](docs/figures/m34_px4.png)

- Five of eight predictions held (`P1` to `P4`, `P8`). Readout 1 (classical guidance carries
  over when PX4 flies) is **yes**. Readout 2 (the learned policy carries over zero-shot) is
  **yes**, more fully than predicted: `P5` (a drop of more than 10 points) and `P6` (learned
  below the gap pilot) failed because the drop did not come. In PX4 the two pilots were level
  within chance (`96%` vs `98%`, `92%` vs `86%`). `P7` failed at exactly half: 3 of the 6
  learned failures were tree collisions.
- No timeouts. Every out-of-bounds flight sank below the height floor. All three learned
  collisions came within about 1 s of the policy taking over from PX4's hover, at nearly the
  same spot: a lead on the handover, not tested here.
- Check 1 (Gazebo lidar against forest-flight's beams) failed three times before passing
  (`260/260` tree hits within 5 cm, `967/967` open beams); the fixes (centre-mounted
  1083-ray lidar, one seam ray, grazing beams reported not scored) are Amendment 1. The gap
  pilot's MuJoCo baseline runs without motor lag (Amendment 2), and 5 flights where the
  harness failed before the pilot took control were re-flown (Amendment 3).
- Deviations found while writing up: outcomes are judged on Gazebo's true pose with
  forest-flight's own rules, not Gazebo contact as pre-registered, and the open-loop rate
  step check was not run. Real-time factor `0.978` to `0.993` on every flight (MacBook Pro,
  Apple M5 Pro).
- Limits: software-in-the-loop only, nothing flew on hardware. The x500 is not a Crazyflie
  and Froude scaling does not scale drag, rotor response or sensor rate. Calm air, two
  densities, 50 forests each.

```bash
python scripts/px4_conversion_check.py   # check 1: Gazebo lidar against forest-flight's beams
python scripts/px4_mujoco_baseline.py    # the paired MuJoCo flights
python scripts/px4_flight.py --pilot learned --density 0.15 --seeds 39000000:39000050 --out results/m34_px4/flights.jsonl
python scripts/px4_score.py --check      # rebuild the summary and compare byte for byte
```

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
`m2_learning.pdf`, `m3_comparison.pdf`, `m4_stress.pdf`, `m5_census.pdf`, `m6_cpp_port.pdf`,
`m7_assurance.pdf`, `m8_selection.pdf`, `m9_retrain.pdf`, `m10_checkpoints.pdf`,
`m11_fault_validation.pdf`, `m12_staged.pdf`, `m13_blocked_training.pdf`, `m14_realism.pdf`, `m15_lag_training.pdf`, `m16_wind_training.pdf`, `m17_long_training.pdf`, `m18_sense_wind.pdf`, `m19_estimate_wind.pdf`, `m20_both_inputs.pdf`, `m21_blank_training.pdf`, `m22_drag_accel.pdf`, `m23_lr_decay.pdf`, `m24_wind_monitor.pdf`, `m25_unified_recipe.pdf`, `m26_velocity_noise.pdf`, `m27_wind_fallback.pdf`, `m28_wind_isolation.pdf`, `m29_dead_beam_flag.pdf`, `m30_wind_isolation_v2.pdf`, `m31_dead_beam_memory.pdf`, `m32_hardening.pdf`, `m33_dead_beam_recurrent.pdf` and `m34_px4_sitl.pdf`.

## Quickstart

Needs Python 3.11 or newer (the simulator requires it). On macOS the built-in `python3`
is older than that, so install a current one first, for example `brew install python@3.12`.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -e ".[train,dev]"

pytest                                                    # 136 tests (14 need the C++ library built)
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
  estimator.py   wind estimators (velocity-differenced, IMU accelerometer, tilt arbiter) and consistency monitor
  evaluate.py    scoring harness
  pilots.py      classical pilots: blind straight line, and gap-seeking sense-and-avoid
  policy.py      load a trained policy
  stats.py       intervals, rank correlation, permutation test and paired counts for reporting
  native.py      load the C++ library and fly it inside the simulator
  assurance.py   ensembles of policies, and a brake monitor with a recovery controller
cpp/             C++20 flight code: controllers, classical pilot, unified stack, benchmark, weights (`unified_run_15000.bin`)
scripts/
  train.py       train a policy
  evaluate.py    score pilots on held-out forests
  compare.py     plot the policy and both classical pilots flying the same forests
  view.py        3D viewer
  demo.py        milestone 1 demo: hand-written controller on a fixed route
  demo_blocked.py  animate two policies flying one forest with the same blocked beams
  demo_unified.py  animate the C++20 unified stack surviving a mid-flight IMU flip
  census.py      train the same recipe with many seeds and measure the spread (resumable)
  assurance.py   run-time assurance experiment: brake monitor tuning and the ensemble test
  assurance_posthoc.py  follow-up check on whether disagreement warns of failure
  selection.py   train ten new seeds and test whether a near-range check picks the robust ones
  retrain.py     two changes to training, each on its own: sensor faults in training, and longer training
  retrain_posthoc.py  follow-up checks on the retraining results
  checkpoints.py  save snapshots during training and test choosing one by a near-range check
  checkpoints_posthoc.py  follow-up checks on the checkpoint selection result
  fault_validation.py  fly the saved snapshots under sensor faults and test choosing by a fault validation set
  fault_validation_posthoc.py  follow-up checks on the fault validation result
  staged.py      ten new runs of twenty snapshots, and a two-stage rule for choosing one
  staged_posthoc.py  follow-up checks on the staged selection result
  blocked_training.py  ten runs trained with blocked beams, compared with the staged runs
  blocked_training_posthoc.py  follow-up checks on the blocked-beam training result
  realism.py     the finished policies in a harsher simulator, no retraining
  realism_posthoc.py  follow-up checks on the realism result
  lag_training.py  twenty runs trained with motor lag, with and without a command history
  lag_training_posthoc.py  follow-up checks on the motor-lag result
  wind_training.py  twenty runs trained with wind, with and without a wider range of motor lag
  wind_training_posthoc.py  follow-up checks on the wind result
  long_training.py  ten runs of the best recipe trained twice as long, each compared with itself
  long_training_posthoc.py  follow-up checks on the longer-training result
  long_training_integrity.py  compare a retrained run with its saved snapshots, weight for weight
  sense_wind.py  a velocity history, and a diagnostic policy that is told the wind, against twenty existing runs
  sense_wind_posthoc.py  follow-up checks on the wind-sensing result
  estimate_wind.py  the told policies flown with a wind estimate in place of the true wind
  estimate_wind_posthoc.py  follow-up checks on the wind estimate, and a check of the smoothing time
  both_inputs.py  the velocity history and the wind input in one policy, trained on the truth and on the estimate
  both_inputs_posthoc.py  follow-up checks on the both-inputs result
  blank_training.py  ten runs trained on the true wind with one blank flight in five, no estimate noise
  blank_training_posthoc.py  follow-up checks on the blank-training result
  drag_accel.py  air drag, body-frame accelerometer wind estimate, and partial or wrong inputs (no retraining)
  drag_accel_posthoc.py  follow-up checks on the drag and accelerometer result
  lr_decay.py    ten runs of 5.2 million steps with linear learning-rate decay against milestone 17
  lr_decay_posthoc.py  follow-up checks on the learning-rate decay result
  wind_monitor.py  dissimilar-sensor wind consistency monitor across normal air and four fault modes
  wind_monitor_posthoc.py  follow-up checks on the wind consistency monitor result
  unified_recipe.py  ten runs of 5.2M steps combining linear LR decay, both inputs (truth_blank) and linear drag
  unified_recipe_posthoc.py  follow-up checks on the unified recipe result
  velocity_noise.py  zero-shot noisy and biased policy velocity stress test across unified, history and linear_lr
  velocity_noise_posthoc.py  follow-up checks on the velocity-noise result
  wind_fallback.py  reference-switching vs blanking fallback for WindConsistencyMonitor
  wind_fallback_posthoc.py  follow-up checks on the reference-switching fallback result
  wind_isolation.py  three-way fault isolation with TiltWindEstimator arbiter
  wind_isolation_posthoc.py  follow-up checks on the three-way fault isolation result
  dead_beam_flag.py  two-arm dead-beam experiment with and without a per-beam health flag
  dead_beam_flag_posthoc.py  follow-up checks on the dead-beam health-flag result
  wind_isolation_v2.py  tightened three-way fault isolation with continuous unlatching (M30)
  wind_isolation_v2_posthoc.py  follow-up checks on the tightened wind isolation result
  dead_beam_memory.py  strided range-reading history dead-beam experiment (M31)
  dead_beam_memory_posthoc.py  follow-up checks on the dead-beam memory result
  m32_hardening.py  unified stack hardening (RangeMemoryFilter, VIO drift/scale/dropouts, M32)
  m32_hardening_posthoc.py  paired analysis, scorecard and figure for M32
  dead_beam_recurrent.py  recurrent (LSTM) policy dead-beam experiment (M33)
  dead_beam_recurrent_posthoc.py  follow-up checks on the recurrent-policy result
  dead_beam_recurrent_reset_check.py  memory wiped without dead beams, an exploratory control for M33
  export_policy.py  write a policy's network to the binary file the C++ code loads
  planted_bugs.py   break the C++ on purpose and check the tests catch it
  figures.py     regenerate the figures in docs/figures from the simulator and saved logs
  walkthrough.py render docs/src/*.md to the PDFs in docs/ (needs reportlab and DejaVu fonts)
policies/
  forest_v1.zip, forest_v2.zip   trained policies, seeds 0 and 1, 2.5 m/s limit
  forest_v3_speed35.zip, forest_v4_speed50.zip   policies trained at 3.5 and 5.0 m/s
  census/seed_0.zip ... seed_9.zip   the ten census policies and their training logs
  selection/seed_10.zip ... seed_19.zip   the ten policies of the selection test
  retrain/        ten fault-trained policies, and the selection policies at 2x and 3x training
  checkpoints/    ten runs of ten snapshots each
  staged/         ten more runs of twenty snapshots each
  blocked_training/  ten runs of twenty snapshots trained with blocked beams
  lag_training/   twenty runs of ten snapshots trained with motor lag
  wind_training/  twenty runs of ten snapshots trained with wind
  long_training/  ten runs of twenty snapshots trained twice as long
  sense_wind/     twenty runs of ten snapshots with a velocity history or the wind as input
  both_inputs/    twenty runs of ten snapshots with both inputs
  blank_training/ ten runs of ten snapshots trained on the true wind with blank flights
  lr_decay/       ten runs of twenty snapshots trained with linear learning-rate decay
  unified_recipe/ ten runs of twenty snapshots combining linear LR decay, both inputs and drag
  dead_beam_flag/ twenty runs (10 flagged, 10 unflagged) trained with mixed dead/blocked beams
  dead_beam_memory/ ten runs trained with strided range-reading history (`range_history=5, stride=6`)
                  (snapshot files are left out of git, about 1.33 GB. The scripts rebuild
                  them, their training logs are here and results/ holds every outcome)
  *.train.log                    their training logs
  eval_*.log                     raw evaluation output behind the results tables
docs/
  m1_simulator.pdf ... m32_hardening.pdf                 prose walkthrough of each milestone
  prereg_m4.md, m5, m7 to m32                            hypotheses written before the runs
  src/, figures/                                         their sources
results/         saved per-forest outcomes and summaries from larger runs
tests/           136 tests: behaviour, statistics, selection rules, run-time assurance, and C++ against Python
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

1. Dead range beams, handled outside the policy: a fault detector that spots a beam stuck
   at its maximum reading and fills it from its neighbours or from memory, as the wind
   monitor does for the wind sensor. Milestones 29, 31 and 33 showed that a health flag,
   stacked range frames and a recurrent memory inside the policy all cost clean
   dense-forest skill without solving the blind spot, and milestone 32's range memory
   filter needs its 4.25-point dense-forest cost fixed first.
2. Replace the 21-beam fan with a model of the range deck the real vehicle carries: five
   directions, one wide cone each, nearest return. This is the largest remaining gap
   between the simulation and the hardware, and a policy for it will probably need memory.
   On hold, with the hardware path, until there is hardware to check it against.
3. Measure or source the rest of the vehicle's numbers (thrust-to-weight ratio, sensor
   timing, wind, velocity estimation error) so the realism strengths stop being guesses.
4. Extend the PX4 software-in-the-loop test: the handover from PX4's hover to the policy
   (where all three learned collisions in milestone 34 happened), wind, sensor faults and
   denser forest, and a smaller Froude scale to test how much the slower time scale helped.
