# M22: Air drag, an accelerometer wind estimate, and partial or wrong inputs

_forest-flight walkthrough, milestone 22. Milestones 19 to 21 all ran in a simulator with no air drag, using a wind estimator that differenced velocity readings, and testing only a whole-flight blank input as a failure mode. This milestone added linear aerodynamic drag (0.25 s^-1) to the simulator, replaced velocity differencing with a body-frame accelerometer estimator (noise 0.3 m/s^2, per-flight bias 0.2 m/s^2, smoothing 0.2 s), and tested mid-flight blank, frozen and sign-flipped failure modes on sealed forests with no retraining. Seven of eight predictions held. The accelerometer estimate still earns its keep under drag (+10.9 points over the velocity history in a 20% wind, level in calm air), and a sign-flipped input collapses performance by 22 points below a blank input. The one prediction that missed went the opposite way: turning on drag helped every group by 3 to 6 points rather than hurting them._

## The question

Every wind-estimate result from milestones 19 to 21 carried two major caveats. First, the simulator had no air drag, so wind was the only non-thrust, non-gravity force and the estimator was exact by construction whenever velocity was exact. Second, the estimator worked by differencing velocity readings rather than reading an accelerometer, and the only failure mode tested was a wind input blanked for the entire flight.

This milestone tests those gaps directly with no retraining. Linear aerodynamic drag (`drag=0.25 s^-1`, a Crazyflie-scale rotor-drag rate producing about 6.4% of weight at 2.5 m/s) is turned on in the simulator. A body-frame accelerometer estimator (`AccelWindEstimator` in `forest_flight/estimator.py`) reads specific force directly, with independent reading noise (`0.3 m/s^2` per axis) and a constant per-flight bias (`0.2 m/s^2` per axis), smoothed over 0.2 s. Because the accelerometer measures thrust plus wind plus drag, drag now confounds the wind estimate by about 6% of weight even with a noiseless accelerometer. Three new failure modes are also tested in a 20% wind with drag: going blank partway through a flight (at 1.5 s), freezing at its 1.0 s reading, and flipping sign (`-imu`, an actively wrong wind direction).

## What was flown

Nothing was trained. Four existing groups of ten policies flew 200 sealed test forests per cell from seed 27,000,000 (never used before), each at the snapshots chosen in its own milestone: `history` (milestone 18, no wind input), `both_estimate` (milestone 20, the primary recipe under test), `truth_blank` (milestone 21) and `both_truth` (milestone 20). Motor lag was 70 ms throughout.

Each of the three wind-input groups flew ten cells (calm+drag, wind 10%+drag, wind 20%+drag, wind 20%+drag exact accel, wind 20% no-drag IMU, mid-flight blank, frozen, sign-flipped, whole-flight blank, and sparse 10%+drag), and `history` flew the five distinct physical conditions, for 350 cells in all.

## What each group did

| Group | Calm, drag | Wind 10%, drag | Wind 20%, drag | Wind 20%, drag, exact accel | Wind 20%, no drag, IMU | Wind 20%, mid-blank | Wind 20%, frozen | Wind 20%, flipped | Wind 20%, blank | Drag+IMU mean |
|---|---|---|---|---|---|---|---|---|---|---|
| Velocity history (10) | 80.2 | 73.7 | 53.8 | (53.8) | 47.9 | (53.8) | (53.8) | (53.8) | (53.8) | 69.2 |
| Both, trained on the estimate (10) | 79.4 | 75.7 | 64.6 | 69.3 | 59.1 | 51.3 | 59.2 | 23.1 | 45.2 | 73.2 |
| Both, truth with blank flights (10) | 80.9 | 78.8 | 68.7 | 72.1 | 63.5 | 53.1 | 59.5 | 18.8 | 46.0 | 76.1 |
| Both, trained on the truth (10) | 83.5 | 82.2 | 70.8 | 75.0 | 67.6 | 51.9 | 59.2 | 17.4 | 45.9 | 78.8 |

Success in percent at density 0.80, mean over ten policies per group on 200 sealed forests per cell (seed 27,000,000), 70 ms of motor lag. In sparse forest (density 0.15) with 10% wind and drag, every group scored 99.5% to 99.6%.

Because density 0.80 is outside the training range, individual runs spread widely. Across the ten `both_estimate` runs: calm with drag ran from 71.5% to 91.5% (sd 5.4), 20% wind with drag from 59.0% to 78.0% (sd 5.8), mid-flight blank from 41.5% to 64.5% (sd 7.7), frozen from 51.5% to 72.5% (sd 6.3), whole-flight blank from 36.5% to 59.0% (sd 7.8), and sign-flipped from 14.0% to 32.0% (sd 6.1).

![Left: the four groups with the IMU accelerometer estimate across calm, 10% wind, 20% wind with drag, and 20% wind without drag. Right: the three wind-input groups across estimator failure modes in 20% wind with drag, with the velocity history as a dashed line.](docs/figures/m22_drag_accel.png)

## The accelerometer estimate still earns its keep under drag

Even though linear drag confounded the wind estimate by 5.7% to 5.8% of weight on average (mean error 0.058 in calm air, 0.065 in 10% wind and 0.082 in 20% wind with IMU noise and bias), the accelerometer wind estimate still paid off clearly.

In a 20% wind with drag, `both_estimate` scored 64.6% against 53.8% for `history`, a gain of +10.85 points (standard error 3.1; 38 of 20,000 random deals). In calm air with drag, `both_estimate` was level with `history` at 79.4% against 80.2% (-0.80, SE 2.8; 15,893 of 20,000 deals). Against itself with a whole-flight blank input in 20% wind with drag (45.2%), the IMU estimate added +19.4 points (SE 1.7, paired). All three parts of the first pre-registered readout held, so the readout says yes: the accelerometer wind estimate still earns its keep when air drag is in the simulator.

IMU noise (`0.3 m/s^2`) and constant per-flight bias (`0.2 m/s^2`) cost `both_estimate` 4.75 points (SE 0.8, paired) under drag in 20% wind (64.6% against 69.3% with an exact accelerometer), clearing D4's 5-point bar narrowly.

## The surprise: drag helped every group

D3 was the only prediction that missed, and it missed in the opposite direction. I predicted that turning on `drag=0.25 s^-1` in a 20% wind with the IMU estimate would cost `both_estimate` at least 3 points because of drag confounding the wind estimate. Instead, drag improved `both_estimate` by +5.45 points (SE 0.8, paired, better in 10 of 10 policies: 64.6% with drag against 59.1% without).

The exploratory breakdown across all four groups shows the same pattern everywhere: `history` gained +5.9 (SE 1.0, 10 of 10 policies), `truth_blank` gained +5.2 (SE 1.4, 8 of 10), and `both_truth` gained +3.2 (SE 1.1, 8 of 10). Because `history` has no wind input at all and still gained +5.9 points, the gain is a physical effect of linear drag rather than anything in the estimator. A likely explanation is that linear drag damps lateral velocity and trims peak speed slightly in dense forest, making tight obstacle avoidance more forgiving and outweighing the 6% confounding in the wind estimate. That explanation is untested and exploratory.

## Partial failures degrade smoothly; an actively wrong input collapses

The three new failure modes in 20% wind with drag behaved cleanly as predicted:

- **Frozen at 1.0 s (D6 held):** `both_estimate` scored 59.2%, beating whole-flight blank (45.2%) by +14.05 points (SE 1.5, paired). Because the steady wind direction stays constant over a flight, a stale reading from 1.0 s is still far more useful than zero.
- **Mid-flight blank at 1.5 s (D5 held):** `both_estimate` scored 51.3%, landing between whole-flight IMU (-13.30, SE 1.7) and whole-flight blank (+6.10, SE 1.2).
- **Sign-flipped `-imu` (D7 held):** `both_estimate` collapsed to 23.1%, losing 22.15 points (SE 1.1, paired) below whole-flight blank, with crashes jumping to 75.7% of flights. The second pre-registered readout says yes: an actively wrong wind input is a failure mode that blank-input resilience does not cover.

In exploratory checks, `both_truth` (17.4%, -28.4 vs blank) and `truth_blank` (18.8%, -27.1 vs blank) collapsed slightly further under a sign-flipped input than `both_estimate` (23.1%), which is suggestive (550 and 1,611 of 20,000 random deals) but not pre-registered.

## Clean-wind training's lead under drag and IMU noise

The third pre-registered readout asked whether both `both_truth` and `truth_blank` would stay at least 3 points ahead of `both_estimate` on the 3-condition drag+IMU mean (calm, 10% wind, 20% wind). `both_truth` was +5.6 (SE 3.3, 78.8% vs 73.2%) and `truth_blank` was +2.9 (SE 2.3, 76.1% vs 73.2%), missing the 3.0 bar by 0.1 points, so the readout says no. Both clean-wind groups still sit above `both_estimate` in every condition with an input, and below it only when the input is sign-flipped.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| D1: `both_estimate` at least 5 points above `history` in 20% wind with drag and IMU | Held | +10.85 (3.1): 64.6% vs 53.8% |
| D2: `both_estimate` no more than 4 points below `history` in calm air with drag and IMU | Held | -0.80 (2.8): 79.4% vs 80.2% |
| D3: drag costs `both_estimate` at least 3 points in 20% wind with IMU (paired) | Wrong | +5.45 (0.8) |
| D4: IMU noise and bias cost `both_estimate` no more than 5 points under drag in 20% wind (paired) | Held | -4.75 (0.8) |
| D5: mid-flight blank lands at least 5 below IMU and at least 5 above whole-flight blank (paired) | Held | -13.30 (1.7) vs IMU, +6.10 (1.2) vs blank |
| D6: frozen at 1.0 s beats whole-flight blank by at least 5 points in 20% wind with drag (paired) | Held | +14.05 (1.5) |
| D7: sign-flipped input is at least 15 points below whole-flight blank in 20% wind with drag (paired) | Held | -22.15 (1.1) |
| D8: sparse forest with 10% wind and drag stays at least 97% | Held | 99.5% |

Seven of eight. Readouts: the accelerometer wind estimate still earns its keep when air drag is in the simulator, **yes**; an actively wrong wind input is a failure mode blank-input resilience does not cover, **yes**; training on the true wind keeps its lead over `both_estimate` under drag and IMU noise, **no** (`both_truth` +5.6, `truth_blank` +2.9 against a bar of +3.0 for both).

## Checks on the numbers

`results/drag_accel/results.jsonl` holds 350 distinct cells, 200 sealed forests each from seed 27,000,000, with every flight ending in exactly one of success, crash, out of bounds or timeout. The run finished cleanly in about 35 minutes (around 17:40 to 18:15 on Nov 28). Rebuilding `summary.md` with `scripts/drag_accel.py --analyze` matched the saved file byte for byte, and an independent rescoring script matched every figure and verdict in the scorecard to the last digit. 95 of 95 tests pass.

## Limits

- **Linear drag only.** `drag=0.25 s^-1` is a single chosen linear rotor-drag rate. Quadratic body drag, ground effect and prop wash off trunks are not modelled.
- **Chosen IMU parameters.** Accelerometer noise (`0.3 m/s^2`) and constant per-flight bias (`0.2 m/s^2`) are chosen sizes, not measured from a real flight log.
- **Exact policy velocity.** Only the wind estimator saw IMU noise and bias; the policy's own velocity input stayed exact.
- **No retraining.** Every policy flew zero-shot under drag and with the accelerometer estimator.
- **Same platform limits.** Ten policies per group, 21 forward beams, more spare thrust than figures reported for the real vehicle, simulation only.

## What can be claimed now

- In simulation with linear aerodynamic drag (`0.25 s^-1`), a body-frame accelerometer wind estimator with `0.3 m/s^2` reading noise and `0.2 m/s^2` per-flight bias still earns its keep even though drag confounds the estimate by about 6% of weight: `both_estimate` completes 64.6% of dense-forest flights in a 20% wind (59.0% to 78.0% across ten runs) against 53.8% for `history` (39.0% to 67.0%) and 45.2% with its input blank (36.5% to 59.0%), while staying level with `history` in calm air (79.4% against 80.2%).
- Mid-flight blanking (51.3%) and a frozen reading at 1.0 s (59.2%) degrade smoothly, whereas an actively wrong sign-flipped wind input collapses `both_estimate` to 23.1% (14.0% to 32.0%), 22 points below whole-flight blank.

## What cannot be claimed

- That real aerodynamic drag helps real quadrotors fly through forests. The +3 to +6 point gain from linear drag is a property of this simplified linear damping model and was not predicted.
- That the policy is safe against a bad estimator. A wrong sign causes a severe collapse (17% to 23% across all three wind-input groups), showing that blank-input resilience does not protect against bad values.
- Anything about real hardware or real flight controllers. This is navigation in simulation, with a sensor richer than the real vehicle's.

## Questions to be ready for

- **Why did air drag help instead of hurting?** Linear drag damps lateral drift and trims peak speed slightly, which helped even `history` (+5.9 points) with no wind input at all. That physical damping outweighed the 6% drag confounding in the wind estimate.
- **Does the accelerometer estimator solve the "no drag" caveat from milestones 19 to 21?** It removes the exact-by-construction shortcut: with drag on, the exact accelerometer has a 6% error rather than 0.04%, and the estimate still gains +19 points over blank in a 20% wind. Real air still has quadratic drag, prop wash and thrust-model error that are not modelled here.
- **What does the sign-flipped collapse mean?** A policy that survives a blank input still trusts a non-zero input strongly. If a real estimator can output a wrong sign or large garbage bias, you would need a consistency check or training on wrong inputs, not just blank ones.
- **What is next?** A decaying learning rate to test whether it stops the late-training snapshot wander (roadmap item 1), or a consistency/anomaly check against wrong wind inputs. The five-direction range deck model and hardware path remain on hold.
