# M26 pre-registration: noisy and biased policy velocity (zero-shot)

Written 2026-11-30, before any policy had flown with `velocity_noise` or `velocity_bias`
on held-out forests. Nothing below is edited after results exist. Results and any
deviations go in a separate file. This file, the environment change and the script are
committed to git before the run.

## The question

Across milestones 18 to 25, every policy that used a 160 ms velocity history (`history`,
`both_estimate`, `both_truth`, `truth_blank` and `unified`) read an exact on-board
velocity at every control step. Even when wind estimators received noisy velocity or
noisy accelerometer readings, the policy's own velocity observation (`obs[:3]` and its
seven past velocities) stayed exact.

On a real Crazyflie-scale vehicle using optical flow or visual-inertial odometry,
on-board velocity carries both per-step measurement noise and a slow per-flight bias.
This milestone tests whether the new `unified` policy (milestone 25, last snapshot) holds
up zero-shot when its own body-frame velocity observation is corrupted by independent
Gaussian noise (`velocity_noise`) and a constant per-flight Gaussian bias
(`velocity_bias`), and tests whether an 8-step velocity history amplifies per-step noise
relative to a 1-step velocity policy (`linear_lr`, milestone 23).

## What changes in the code

- `forest_flight/env.py` gains `velocity_noise: float = 0.0` (m/s, independent per-step
  per-axis Gaussian error on the observed body-frame velocity) and `velocity_bias: float
  = 0.0` (m/s, constant per-flight per-axis Gaussian bias drawn at `reset` from an
  independent RNG stream `forest_seed + 654321`). Because `_vel_past` stores the observed
  velocity, the entire 160 ms velocity history sees the same noisy, biased readings. With
  defaults `0.0`, existing flights are bit-for-bit unchanged.
- `scripts/velocity_noise.py` flies three existing groups of ten policies across exact,
  noisy and biased velocity in calm air and 20% wind on sealed forests, with no
  retraining.

## Design, fixed in advance

- No training. Three existing groups of ten policies:
  - `unified`: milestone 25 last snapshot (seeds 15000 to 15900, 8-step velocity history
    + `AccelWindEstimator(0.3, 0.2, 0.2)`), primary group under test.
  - `history`: milestone 18 chosen snapshot (seeds 9000 to 9900, 8-step velocity history,
    no wind input).
  - `linear_lr`: milestone 23 last snapshot (seeds 14000 to 14900, 1-step velocity only,
    no wind input), control group without a velocity history.
- Sealed test forests: 200 per cell from seed 31,000,000, never used before.
- Density 0.80, 70 ms motor lag, linear drag `0.25 s^-1` in every cell. For `unified`,
  wind input comes from `AccelWindEstimator(motor_lag=0.07, smoothing=0.2,
  accel_noise=0.3, accel_bias=0.2)`, which does not read the policy's velocity
  observation, isolating the effect of velocity error on the policy itself.
- Every group (30 policies) flies 10 cells (300 cells total):
  - Calm air (`wind=0.0`):
    1. `calm, exact` (`velocity_noise=0.0`, `velocity_bias=0.0`)
    2. `calm, noise 0.05` (`velocity_noise=0.05 m/s`, `velocity_bias=0.0`)
    3. `calm, noise 0.15` (`velocity_noise=0.15 m/s`, `velocity_bias=0.0`)
    4. `calm, noise 0.30` (`velocity_noise=0.30 m/s`, `velocity_bias=0.0`)
    5. `calm, noise 0.05 + bias 0.10` (`velocity_noise=0.05 m/s`, `velocity_bias=0.10 m/s`)
  - 20% wind (`wind=0.20`):
    6. `wind 20%, exact`
    7. `wind 20%, noise 0.05`
    8. `wind 20%, noise 0.15`
    9. `wind 20%, noise 0.30`
    10. `wind 20%, noise 0.05 + bias 0.10`
- Noise and bias levels are chosen sizes spanning plausible optical-flow / VIO regimes
  (`0.05 m/s` mild, `0.05 + 0.10` biased, `0.15 m/s` degraded, `0.30 m/s` harsh), not
  measurements from a flight log.
- Run by `scripts/velocity_noise.py` on the Mac (~25 to 35 minutes). No policy is
  dropped. No rescue.

## Already known when this was written

- On milestone 25's sealed forests (seed 30,000,000, `drag=0.25 s^-1`, exact velocity),
  `unified` last snapshot scored 85.3% calm and 72.0% in 20% wind; `history` scored 78.8%
  calm and 50.4% in 20% wind.
- On milestone 23's reused forests (no drag, exact velocity), `linear_lr` last snapshot
  scored 81.8% calm and 48.0% in 20% wind.
- `scripts/velocity_noise.py` was checked end to end on a tiny trial (`--tag trial`, 2
  episodes, 2 policies per group, training seed 5000) and those trial files were deleted.

## Predictions

All at density 0.80, 70 ms lag, `drag=0.25 s^-1`, on 200 sealed forests per cell from
seed 31,000,000. Within-group comparisons are paired policy by policy on the same 200
forests.

N1. At mild velocity noise (`0.05 m/s`) in calm air, `unified` loses no more than 3
points against exact velocity (`noise 0.05` minus `exact`, paired).

N2. At mild velocity noise (`0.05 m/s`) in 20% wind, `unified` loses no more than 3
points against exact velocity (`noise 0.05` minus `exact`, paired).

N3. At moderate velocity noise (`0.15 m/s`) in 20% wind, `unified` loses no more than 8
points against exact velocity (`noise 0.15` minus `exact`, paired).

N4. At harsh velocity noise (`0.30 m/s`) in 20% wind, `unified` loses at least 8 points
against exact velocity (`noise 0.30` minus `exact`, paired).

N5. Under realistic noise plus bias (`0.05 m/s` noise + `0.10 m/s` bias) in 20% wind,
`unified` loses no more than 8 points against exact velocity (paired).

N6. Under `0.05 m/s` noise + `0.10 m/s` bias in 20% wind, `unified` still beats `history`
(under the same noisy, biased velocity) by at least 15 points.

N7. At moderate velocity noise (`0.15 m/s`) in calm air, `history` (8-step velocity
history) loses at least 3 points more than `linear_lr` (1-step velocity only) relative to
each group's own exact baseline (`(history exact - history 0.15) - (linear_lr exact -
linear_lr 0.15)` >= 3).

N8. Under `0.05 m/s` noise + `0.10 m/s` bias in calm air, `unified` loses no more than 8
points against exact velocity (paired).

## How the result will be read

- "The unified policy's dense-forest result holds up under realistic on-board velocity
  noise and bias without retraining" is supported if N1, N2, N5 and N8 all hold.
- "An 8-step velocity history amplifies per-step velocity noise relative to a single-step
  velocity input" is supported if N7 holds.

## Known limits, stated in advance

- Independent per-step Gaussian noise plus a constant per-flight Gaussian bias is a
  simplified state-estimation error model (real VIO / optical flow has correlated drift,
  scale error and lighting-dependent dropouts).
- Noise and bias magnitudes are chosen sizes, not measured from a real flight log.
- Linear drag only (`0.25 s^-1`), ten policies per group, 21 forward beams, simulation
  only, zero-shot (no retraining with velocity noise).
