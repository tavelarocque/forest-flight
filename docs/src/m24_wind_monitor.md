# M24: A dissimilar-sensor consistency monitor for wind inputs

_forest-flight walkthrough, milestone 24. Milestone 22 showed that blank-input resilience does not protect against an actively wrong wind input: a sign-flipped accelerometer estimate (`-imu`) collapsed `both_estimate` to 23% and `both_truth` to 17%. This milestone tests a run-time fault-detection and isolation check (`WindConsistencyMonitor`) with no retraining, comparing the primary accelerometer wind estimate (`AccelWindEstimator`) against an independent velocity-differenced reference (`WindEstimator`) and latching the wind input to `0.0` when the two disagree by more than `0.15` of weight for 5 consecutive steps. Flown on 200 sealed forests per cell from seed 28,000,000 under linear drag (`0.25 s^-1`), seven of eight pre-registered predictions held. The monitor caused zero false trips in normal flight and rescued sign-flipped and mid-flight-flipped inputs by +19.1 and +17.6 points, while costing 5.6 points on a frozen sensor. One prediction (M5) missed because unmonitored `+0.30` bias (43.0%) was already slightly above the 41.2% blank floor, so blanking landed on the floor (40.8%) rather than rescuing it._

## The question

Milestone 22 established that a policy with a velocity history and a wind input survives a whole-flight blank wind input at 45% in a 20% wind with linear drag, and degrades smoothly under partial failures (59% frozen at 1.0 s, 51% mid-flight blank at 1.5 s), yet collapses to 23% (`both_estimate`) or 17% (`both_truth`) when fed a sign-flipped estimate (`-imu`).

This milestone tests whether a simple run-time consistency monitor can neutralise actively wrong wind inputs with no retraining and negligible cost in normal flight. `WindConsistencyMonitor` in `forest_flight/estimator.py` runs two dissimilar wind estimators in parallel at every 50 Hz control step:

- **Primary estimator:** `AccelWindEstimator` (body-frame specific force minus thrust, with `0.3 m/s^2` noise, `0.2 m/s^2` per-flight bias, `0.2 s` smoothing).
- **Independent reference:** `WindEstimator` (velocity differencing minus gravity and thrust, with `0.02 m/s` velocity noise, `0.2 s` smoothing).

Because both estimators see the same aerodynamic drag (`drag=0.25 s^-1`), drag cancels out of their disagreement, leaving sensor noise and genuine faults in the primary estimate. After a 10-step warm-up (0.20 s), if the Euclidean distance between the two estimates exceeds `0.15` of weight for 5 consecutive steps (0.10 s), the monitor trips, latches for the rest of the flight, and replaces the wind input with `0.0` so the policy falls back on its 160 ms velocity history. Threshold `0.15` was calibrated in advance on 20 training forests (seeds 5000 to 5019, density 0.15), where normal calm and 20% wind had median max residual `0.059` (0 of 20 trips) while flipped (`0.694`) and `+0.30` bias (`0.336`) tripped 20 of 20 times.

## What was flown

Nothing was trained. Three existing groups of ten policies flew 200 sealed test forests per cell from seed 28,000,000 (never used before), each at its chosen snapshot: `both_estimate` (milestone 20, primary group under test), `both_truth` (milestone 20), and `history` (milestone 18, no wind input, reference). Every cell ran at density 0.80, 70 ms motor lag, and linear drag `0.25 s^-1`.

Both wind-input groups flew 13 cells each: unmonitored and monitored pairs for normal calm, normal 20% wind, sign-flipped (`-imu`), large constant horizontal bias (`+0.30` of weight in a random direction per forest), mid-flight flip at 1.5 s, and frozen at 1.0 s, plus whole-flight blank (the ceiling for a blanking monitor). `history` flew normal calm and 20% wind, for 280 cells in all.

## What each group did

| Group | Condition | Unmonitored | Monitored | Difference (SE) | Trip rate (%) |
|---|---|---|---|---|---|
| Both, trained on the estimate | Calm, IMU | 77.7 | 77.7 | +0.0 (0.0) | 0.0 |
| Both, trained on the estimate | Wind 20%, IMU | 63.4 | 63.4 | +0.0 (0.0) | 0.0 |
| Both, trained on the estimate | Wind 20%, flipped (`-imu`) | 20.6 | 39.8 | +19.1 (1.4) | 99.8 |
| Both, trained on the estimate | Wind 20%, large bias (`+0.30`) | 43.0 | 40.8 | -2.3 (1.7) | 100.0 |
| Both, trained on the estimate | Wind 20%, mid-flight flip (1.5 s) | 28.3 | 46.0 | +17.6 (1.2) | 90.5 |
| Both, trained on the estimate | Wind 20%, frozen (1.0 s) | 55.5 | 50.0 | -5.6 (1.0) | 76.3 |
| Both, trained on the estimate | Wind 20%, blank (floor) | 41.2 | | | |
| Both, trained on the truth | Calm, IMU | 81.1 | 81.1 | +0.0 (0.0) | 0.0 |
| Both, trained on the truth | Wind 20%, IMU | 65.2 | 65.2 | +0.0 (0.0) | 0.0 |
| Both, trained on the truth | Wind 20%, flipped (`-imu`) | 15.6 | 39.8 | +24.2 (1.6) | 100.0 |
| Both, trained on the truth | Wind 20%, large bias (`+0.30`) | 38.8 | 39.5 | +0.8 (1.9) | 100.0 |
| Both, trained on the truth | Wind 20%, mid-flight flip (1.5 s) | 24.9 | 46.1 | +21.1 (1.8) | 90.0 |
| Both, trained on the truth | Wind 20%, frozen (1.0 s) | 54.5 | 48.6 | -5.9 (1.2) | 75.3 |
| Both, trained on the truth | Wind 20%, blank (floor) | 41.2 | | | |
| Velocity history (no wind input) | Calm | 76.5 | | | |
| Velocity history (no wind input) | Wind 20% | 50.8 | | | |

Success in percent at density 0.80, mean over ten policies per group on 200 sealed forests per cell (seed 28,000,000), 70 ms motor lag, linear drag `0.25 s^-1`.

Because density 0.80 is outside the training range, individual runs spread widely. Across the ten `both_estimate` runs: monitored calm ran from 68.0% to 83.0% (sd 4.9), monitored 20% wind from 57.0% to 78.5% (sd 6.3), unmonitored flipped from 12.5% to 30.0% (sd 6.0), monitored flipped from 26.5% to 47.5% (sd 7.0), unmonitored large bias from 26.5% to 51.5% (sd 7.6), monitored large bias from 28.5% to 51.5% (sd 7.9), monitored mid-flight flip from 34.0% to 53.5% (sd 7.3), monitored frozen from 36.5% to 58.0% (sd 6.0), and whole-flight blank from 32.0% to 49.5% (sd 6.1).

![Unmonitored vs monitored success for both_estimate and both_truth across normal air and four fault modes, with trip rates and the blank floor.](docs/figures/m24_wind_monitor.png)

## Zero false alarms and clean rescues on sign flips

Across all 4,000 normal flights per group (2,000 calm and 2,000 in 20% wind), the monitor tripped 0 times (0.0% false alarms) and changed success by exactly 0.0 points in both `both_estimate` and `both_truth`. Drag cancellation between the two estimators worked as intended: even with 0.3 m/s^2 accelerometer noise, 0.2 m/s^2 bias, and 0.02 m/s velocity noise, normal residual never stayed above `0.15` for 5 consecutive steps.

Under a full-flight sign flip (`-imu`), the monitor tripped on 99.8% of `both_estimate` flights (mean trip step 15.5, or 0.31 s, right after the earliest possible trip at step 14 / 0.28 s) and lifted success from 20.6% to 39.8% (+19.1, SE 1.4; better in 10 of 10 policies, 2 of 1,024 sign patterns). That recovered to within 1.45 points (SE 0.8) of the 41.2% whole-flight blank floor. On `both_truth`, the rescue was even larger (+24.2, SE 1.6, from 15.6% to 39.8%, 100.0% trips), matching monitored `both_estimate` within 0.05 points (SE 3.6).

Under a mid-flight sign flip starting at 1.50 s (step 75), the monitor tripped on 90.5% of `both_estimate` flights at a mean step of 81.0 (1.62 s, 0.12 s after fault onset; the remaining ~10% of flights had already ended before 1.62 s) and lifted success from 28.3% to 46.0% (+17.6, SE 1.2; better in 10 of 10 policies). `both_truth` showed the same recovery (+21.1, SE 1.8, from 24.9% to 46.1%).

## Why M5 missed, and the trade-off on frozen sensors

M5 was the only prediction that missed, and the exploratory breakdown explains why cleanly. I predicted that a `+0.30` constant horizontal bias would collapse unmonitored `both_estimate` far enough below the blank floor that tripping the monitor would rescue at least 10 points. In fact, the monitor detected the bias 100.0% of the time (mean trip step 15.0, or 0.30 s) and landed right on the blank floor at 40.8% (-0.5 vs blank, SE 0.9), but unmonitored `+0.30` bias scored 43.0% (+1.8 vs blank, SE 1.7) for `both_estimate` and 38.8% (-2.5 vs blank, SE 1.9) for `both_truth`. Because a blanking monitor cannot score higher than a whole-flight blank input when it trips immediately, blanking could not improve on a fault whose unmonitored score was already near or above the blank floor. Because M5 missed, the first pre-registered readout ("neutralises actively wrong wind inputs at negligible cost in normal flight", requiring M1, M2, M3 and M5) is strictly **no**.

The frozen-sensor trade-off (M7) behaved as predicted. When the accelerometer estimate froze at 1.0 s (step 50), gust drift eventually pushed the residual above `0.15` on 76.3% of `both_estimate` flights (mean trip step 112.3, or 2.25 s). Blanking the stale reading threw away useful mean-wind direction and cost 5.6 points (55.5% down to 50.0%, SE 1.0; worse in 10 of 10 policies, 2 of 1,024 sign patterns), with the same -5.9-point drop on `both_truth` (54.5% to 48.6%, SE 1.2). The second pre-registered readout ("carries a real trade-off on mild stale-sensor failures") is **yes**.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| M1: normal calm costs <= 1 pt and trips < 2% (`both_estimate`) | Held | +0.00 (0.0), trips 0.0% |
| M2: normal 20% wind costs <= 1.5 pts and trips < 5% (`both_estimate`) | Held | +0.00 (0.0), trips 0.0% |
| M3: sign-flipped rescued >= 15 pts and trips >= 95% (`both_estimate`) | Held | +19.15 (1.4), trips 99.8% |
| M4: monitored sign-flipped within 4 pts of blank (`both_estimate`) | Held | -1.45 (0.8) |
| M5: large bias (`+0.30`) rescued >= 10 pts and trips >= 95% (`both_estimate`) | Wrong | -2.25 (1.7), trips 100.0% |
| M6: mid-flight flip (1.5 s) rescued >= 8 pts (`both_estimate`) | Held | +17.65 (1.2) |
| M7: frozen (1.0 s) costs >= 3 pts when monitored (`both_estimate`) | Held | -5.55 (1.0) |
| M8: `both_truth` sign-flipped rescued >= 20 pts and within 4 pts of `both_estimate` | Held | +24.25 (1.6), vs be +0.05 (3.6) |

Seven of eight. Readouts: a dissimilar-sensor consistency monitor neutralises actively wrong wind inputs at negligible cost in normal flight (M1, M2, M3 and M5), **no** (strictly because M5 missed); monitoring carries a real trade-off on mild stale-sensor failures (M7), **yes** (-5.6, SE 1.0).

## Checks on the numbers

`results/wind_monitor/results.jsonl` holds 280 distinct cells, 200 sealed forests each from seed 28,000,000, with every flight ending in exactly one of success, crash, out of bounds or timeout. Rebuilding `summary.md` with `scripts/wind_monitor.py --analyze` matched the saved file byte for byte, and an independent rescoring script matched every figure and verdict in the scorecard to the last digit. Exploratory checks in `results/wind_monitor/posthoc.md` were computed solely from the saved results file. 100 of 100 tests pass.

## Limits

- **Independent reference assumption.** The monitor assumes the velocity-differenced reference is not corrupted by the same fault as the accelerometer. Common-mode failures in the thrust model, motor lag or attitude estimate would bias both estimators together.
- **Blanking ceiling.** Latching to `0.0` caps recovery at the whole-flight blank floor (~41%), below `history` (50.8%) and far below normal wind-informed flight (63.4%). Switching to the reference estimator instead of blanking could beat the blank floor, but was not tested here.
- **Exact policy velocity.** Only the reference estimator saw `0.02 m/s` velocity noise; the policy's own velocity input stayed exact.
- **Same platform limits.** Linear drag only (`0.25 s^-1`), ten policies per group, 21 forward beams, simulation only.

## What can be claimed now

- In simulation with linear aerodynamic drag (`0.25 s^-1`), a dissimilar-sensor consistency monitor comparing `AccelWindEstimator` against `WindEstimator` causes 0.0% false trips and 0.0-point cost in normal calm air and 20% wind, while rescuing sign-flipped wind inputs from 20.6% to 39.8% (+19.1, SE 1.4; 26.5% to 47.5% across ten runs) and mid-flight flips at 1.5 s from 28.3% to 46.0% (+17.6, SE 1.2; 34.0% to 53.5%) with no retraining.
- A blanking monitor has a hard ceiling at the whole-flight blank floor (41.2%): it reliably detects a `+0.30` bias (100% trips) without improving on it (43.0% unmonitored vs 40.8% monitored), and carries a real trade-off on stale frozen readings (-5.6 points, SE 1.0).

## What cannot be claimed

- That the monitor neutralises all actively wrong wind inputs (the first pre-registered readout is strictly no because M5 missed on `+0.30` bias).
- That the monitor protects against common-mode failures affecting both the accelerometer and the velocity observer, or anything about real flight hardware.

## Questions to be ready for

- **Why did `+0.30` bias not collapse like a sign flip?** A sign flip puts the estimated wind 180 degrees opposite the true wind on every flight, doubling the error along the wind axis. A random-direction `+0.30` bias still retains the true wind signal underneath and sometimes aligns partially with it, leaving unmonitored success at 43% (near the blank floor).
- **Could you beat the 41% blank floor?** Yes, in principle: when the monitor trips, handing the policy the velocity-differenced reference instead of `0.0` could keep wind-informed flight around 55% to 63%, provided the reference itself is healthy. That is untested.
- **What is next?** Combining linear learning-rate decay (milestone 23) with the both-inputs recipe and linear aerodynamic drag (milestone 22) in a unified training run. The five-direction range deck model and hardware path remain on hold.
