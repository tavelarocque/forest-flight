# M26: Noisy and biased policy velocity (zero-shot)

_forest-flight walkthrough, milestone 26. Across milestones 18 to 25, every policy read an exact on-board velocity at every control step even when wind estimators saw noisy readings. This milestone adds per-step Gaussian velocity noise (`velocity_noise`) and constant per-flight velocity bias (`velocity_bias`) to the policy's own body-frame velocity observation (and its entire 160 ms velocity history) in `forest_flight/env.py`, and flies `unified` (M25 last), `history` (M18 chosen) and `linear_lr` (M23 last, 1-step velocity control) zero-shot on 200 sealed forests per cell from seed 31,000,000 under linear drag (`0.25 s^-1`). Six of eight pre-registered predictions held. `unified` held up under realistic velocity noise and bias without retraining (Readout 1: yes), losing less than 1 point up to `0.15 m/s` zero-mean noise and only 3.1 points at `0.30 m/s` (missing N4 because it was far tougher than predicted), while `0.10 m/s` constant bias cost 5.2 to 5.4 points. Contrary to N7, the 8-step velocity history did not amplify per-step velocity noise relative to a 1-step velocity input (Readout 2: no)._

## The question

Every policy from milestone 18 through milestone 25 carried one persistent simulation shortcut: the policy's own body-frame velocity (`obs[:3]` and its seven past readings in the 160 ms velocity history) was exact. On a real Crazyflie-scale quadrotor running optical flow or visual-inertial odometry, velocity estimates carry both high-frequency measurement noise and a slow per-flight bias.

This milestone tests two questions zero-shot (with no retraining):

1. Does the `unified` policy (milestone 25, last snapshot) hold up in dense forest under realistic on-board velocity noise and bias, or does its 160 ms velocity history break when fed noisy readings?
2. Does an 8-step velocity history (`history`, milestone 18) amplify per-step velocity noise relative to a single-step velocity policy (`linear_lr`, milestone 23)?

## What was flown

Nothing was trained. `forest_flight/env.py` gained `velocity_noise` (per-step independent Gaussian noise in m/s) and `velocity_bias` (constant per-flight Gaussian bias in m/s drawn from an independent RNG stream `forest_seed + 654321`), leaving default flights bit-for-bit unchanged. Because `_vel_past` records the observed velocity, the full 160 ms history sees the same noisy, biased stream.

Three existing groups of ten policies flew 200 sealed forests per cell from seed 31,000,000 at density 0.80, 70 ms motor lag, and linear drag `0.25 s^-1`: `unified` (M25 last snapshot, 8-step velocity history + `AccelWindEstimator(0.3, 0.2, 0.2)`), `history` (M18 chosen snapshot, 8-step velocity history, no wind input), and `linear_lr` (M23 last snapshot, 1-step velocity only, no wind input). Each group flew ten cells: exact, `0.05`, `0.15`, `0.30 m/s` noise, and `0.05 m/s` noise plus `0.10 m/s` bias, in both calm air and 20% wind (300 cells total).

## What each group did

### Calm air (density 0.80, drag 0.25 s^-1)

| Group | Exact | Noise 0.05 | Noise 0.15 | Noise 0.30 | Noise 0.05 + bias 0.10 |
|---|---|---|---|---|---|
| unified (M25 last, 8-vel + IMU) | 84.3 | 84.2 | 83.7 | 81.5 | 79.0 |
| velocity history (M18, 8-vel) | 77.2 | 77.9 | 75.5 | 74.0 | 73.3 |
| linear_lr (M23 last, 1-vel) | 83.7 | 83.2 | 81.0 | 81.0 | 81.3 |

### Wind 20% (density 0.80, drag 0.25 s^-1)

| Group | Exact | Noise 0.05 | Noise 0.15 | Noise 0.30 | Noise 0.05 + bias 0.10 |
|---|---|---|---|---|---|
| unified (M25 last, 8-vel + IMU) | 71.0 | 71.7 | 70.2 | 67.8 | 65.6 |
| velocity history (M18, 8-vel) | 51.1 | 49.8 | 50.2 | 47.3 | 47.0 |
| linear_lr (M23 last, 1-vel) | 54.9 | 53.5 | 53.5 | 51.1 | 51.0 |

Success in percent at density 0.80, mean over ten policies per group on 200 sealed forests per cell (seed 31,000,000), 70 ms motor lag, linear drag `0.25 s^-1`.

Because density 0.80 is outside the training range, runs spread around the mean. Across the ten `unified` policies: calm exact ran from 79.0% to 91.5% (sd 4.2), calm `0.30 m/s` noise from 76.0% to 90.5% (sd 4.2), calm `0.05 + bias 0.10` from 75.5% to 87.0% (sd 3.2), 20% wind exact from 61.5% to 77.0% (sd 6.2), 20% wind `0.30 m/s` noise from 55.0% to 76.5% (sd 7.3), and 20% wind `0.05 + bias 0.10` from 56.5% to 73.5% (sd 6.1).

![Left: calm air across exact, zero-mean velocity noise (0.05, 0.15, 0.30 m/s) and biased velocity (0.05 + bias 0.10 m/s) for unified, linear_lr and history. Right: 20% wind across the same five regimes.](docs/figures/m26_velocity_noise.png)

## Resilient to zero-mean noise; constant bias is the real cost

`unified` proved far more resilient to zero-mean per-step velocity noise than predicted:

- **Mild and moderate noise (`0.05` and `0.15 m/s`):** `unified` lost only -0.15 points (SE 0.6) in calm air and +0.75 (SE 0.4) in 20% wind at `0.05 m/s` (N1 and N2 held), and -0.75 points (SE 0.7) in 20% wind at `0.15 m/s` (N3 held).
- **Harsh zero-mean noise (`0.30 m/s`):** N4 predicted a drop of at least 8 points in 20% wind, and `unified` lost only 3.15 points (SE 1.0, 71.0% to 67.8%; 16 of 1,024 sign patterns), so N4 missed because the policy held up much better than expected.
- **Constant per-flight bias (`0.05 noise + 0.10 m/s bias`):** Bias hurt consistently across 10 of 10 `unified` policies (2 of 1,024 sign patterns), costing 5.25 points (SE 1.1) in calm air (84.3% to 79.0%, N8 held) and 5.35 points (SE 1.0) in 20% wind (71.0% to 65.6%, N5 held). Exploratory comparison: for `unified`, `0.10 m/s` constant bias hurt 2.2 to 2.4 points more than `0.30 m/s` harsh zero-mean noise. Even under bias, `unified` still beat `history` by +18.55 points (SE 3.1; 2 of 20,000 random deals, N6 held) and `linear_lr` by +14.5 points (0 of 20,000 deals) in 20% wind.

All four parts of Readout 1 held (N1, N2, N5 and N8), so the readout says **yes**: `unified`'s dense-forest result holds up under realistic on-board velocity noise and bias without retraining.

## The 8-step velocity history did not amplify per-step noise

N7 predicted that `history` (8-step velocity history) would lose at least 3 points more than `linear_lr` (1-step velocity only) at `0.15 m/s` noise in calm air. Instead, `history` lost 1.7 points against 2.8 points for `linear_lr` (-1.05, SE 1.2), so N7 missed and Readout 2 says **no**. Rather than differentiating noisy consecutive readings, an 8-step window likely lets the network average zero-mean noise across recent steps (untested explanation), whereas constant bias cannot be averaged out across steps.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| N1: calm, noise 0.05 costs `unified` <= 3 pts (paired) | Held | -0.15 (0.6) |
| N2: wind 20%, noise 0.05 costs `unified` <= 3 pts (paired) | Held | +0.75 (0.4) |
| N3: wind 20%, noise 0.15 costs `unified` <= 8 pts (paired) | Held | -0.75 (0.7) |
| N4: wind 20%, noise 0.30 costs `unified` >= 8 pts (paired) | Wrong | -3.15 (1.0) |
| N5: wind 20%, noise 0.05 + bias 0.10 costs `unified` <= 8 pts (paired) | Held | -5.35 (1.0) |
| N6: wind 20%, noise 0.05 + bias 0.10 `unified` beats `history` by >= 15 pts | Held | +18.55 (3.1): 65.6% vs 47.0% |
| N7: calm, noise 0.15 costs `history` >= 3 pts more than `linear_lr` | Wrong | -1.05 (1.2): 1.7 vs 2.8 |
| N8: calm, noise 0.05 + bias 0.10 costs `unified` <= 8 pts (paired) | Held | -5.25 (1.1) |

Six of eight predictions held. Readouts: `unified`'s dense-forest result holds up under realistic on-board velocity noise and bias without retraining (N1, N2, N5 and N8), **yes**; an 8-step velocity history amplifies per-step velocity noise relative to a single-step velocity input (N7), **no** (-1.1, SE 1.2).

## Checks on the numbers

`results/velocity_noise/results.jsonl` holds 300 distinct cells, 200 sealed forests each from seed 31,000,000, with every flight ending in exactly one of success, crash, out of bounds or timeout. Rebuilding `summary.md` with `scripts/velocity_noise.py --analyze` matched the saved file byte for byte (`sha256: bff2c7d44be1`). Exploratory checks in `results/velocity_noise/posthoc.md` were computed solely from the saved results file. 105 of 105 tests pass.

## Limits

- **Simplified error model.** Independent per-step Gaussian noise plus a constant per-flight Gaussian bias does not model correlated VIO drift, scale error, or lighting-dependent optical-flow dropouts.
- **Chosen magnitudes.** Noise (`0.05` to `0.30 m/s`) and bias (`0.10 m/s`) sizes are chosen values, not measured from a flight log.
- **Zero-shot only.** No policy was retrained with velocity noise or bias.
- **Same platform limits.** Linear drag only (`0.25 s^-1`), ten policies per group, 21 forward beams, simulation only.

## What can be claimed now

- In simulation with linear aerodynamic drag (`0.25 s^-1`) and `AccelWindEstimator`, the `unified` policy (milestone 25, last snapshot) holds up zero-shot under on-board velocity noise and bias: losing under 1 point up to `0.15 m/s` zero-mean noise, 2.9 to 3.1 points at `0.30 m/s`, and 5.2 to 5.4 points under `0.05 m/s` noise plus `0.10 m/s` constant bias (79.0% calm, 75.5% to 87.0% across ten runs; 65.6% in 20% wind, 56.5% to 73.5%, still +18.6 points above `history`).
- An 8-step velocity history does not amplify zero-mean per-step velocity noise relative to a 1-step velocity input.

## What cannot be claimed

- That the policy is safe against arbitrary VIO failures (such as optical-flow dropouts, scale errors or larger drift biases), or anything about real flight hardware.

## Questions to be ready for

- **Why did `0.10 m/s` constant bias hurt more than `0.30 m/s` zero-mean noise?** Zero-mean noise fluctuates independently every 20 ms and can be smoothed out by the network across the 8-step velocity history and the vehicle's inertia. A constant bias shifts all eight history slots in the same direction for the entire flight, systematically biasing steering and braking.
- **Does `unified` need to be retrained with velocity noise?** Probably not for zero-mean noise (under 1 point lost up to `0.15 m/s`). Training with per-flight velocity bias could recover part of the 5-point bias loss if needed.
- **What is next?** Switching `WindConsistencyMonitor` to fall back to the velocity-differenced reference instead of blanking to zero (Option 1), or dead range beams with a health flag. The five-direction range deck model and hardware path remain on hold.
