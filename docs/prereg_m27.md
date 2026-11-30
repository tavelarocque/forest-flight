# M27 pre-registration: reference-switching fallback for the wind consistency monitor

Written 2026-11-30, before any policy had flown with `WindConsistencyMonitor(fallback="reference")`
on held-out forests. Nothing below is edited after results exist. Results and any
deviations go in a separate file. This file, the monitor change and the script are
committed to git before the run.

## The question

Milestone 24 showed that `WindConsistencyMonitor` catches actively wrong accelerometer
wind estimates (`-imu`, `+0.30` bias, mid-flight flip) with 0.0% false trips in normal
flight. However, blanking the wind input to `0.0` on trip had three limits:

1. Recovery was capped at the whole-flight blank floor (41.2% for `both_estimate` in
   milestone 24; 48.0% for `unified` in milestone 25), leaving roughly 20 to 24 points
   below normal IMU flight.
2. Under a `+0.30` constant bias, unmonitored `both_estimate` was already near the blank
   floor (43.0%), so blanking yielded -2.3 points instead of a rescue.
3. Under a frozen sensor (at 1.0 s), blanking threw away useful mean-wind direction and
   cost 5.6 points (55.5% to 50.0%).

Because the monitor already computes a live, dissimilar velocity-differenced wind
estimate (`WindEstimator`) at every control step, this milestone tests switching the
policy's wind input to that reference estimate (`fallback="reference"`) instead of
blanking to zero (`fallback="blank"`), with no retraining. It also tests the honest
failure mode of switching: what happens when the *reference* sensor is the one that
fails (inverted reference) rather than the primary accelerometer, since a two-sensor
consistency check cannot tell which sensor is wrong.

## What changes in the code

- `forest_flight/estimator.py`: `WindConsistencyMonitor` gains `fallback: str = "blank"`
  (allowed values: `"blank"` or `"reference"`). With default `"blank"`, existing calls
  and flights are bit-for-bit unchanged. With `"reference"`, once tripped, `check`
  returns a copy of the live `reference` estimate on that step and every subsequent
  latched step.
- `scripts/wind_fallback.py` flies `unified` (M25 last snapshot, 10 policies) and
  `both_estimate` (M20 chosen snapshot, 10 policies) across normal flight, four primary
  accelerometer faults, a degraded-reference stress check (`0.05 m/s` velocity noise),
  and a reference-fault stress check (sign-flipped reference) on sealed forests, with no
  retraining.

## Design, fixed in advance

- No training. Two existing groups of ten policies:
  - `unified`: milestone 25 last snapshot (seeds 15000 to 15900), primary group under
    test.
  - `both_estimate`: milestone 20 chosen snapshot (seeds 12000 to 12900), continuity
    group from milestone 24.
- Sealed test forests: 200 per cell from seed 32,000,000, never used before.
- Density 0.80, 70 ms motor lag, linear drag `0.25 s^-1` in every cell. Primary
  estimator: `AccelWindEstimator(motor_lag=0.07, smoothing=0.2, accel_noise=0.3,
  accel_bias=0.2)`. Default reference estimator: `WindEstimator(motor_lag=0.07,
  smoothing=0.2, velocity_noise=0.02)`. Monitor: `threshold=0.15`, `trip_steps=5`,
  `warmup_steps=10`, `latch=True`.
- `unified` (10 policies) flies 18 cells (180 cells):
  1. `calm, imu, unmonitored` and `calm, imu, ref_fallback` (false-alarm check)
  2. `wind 20%, imu, unmonitored` and `wind 20%, imu, ref_fallback` (false-alarm check)
  3. `wind 20%, flipped, unmonitored`, `wind 20%, flipped, blank_fallback`, and
     `wind 20%, flipped, ref_fallback` (`-imu`)
  4. `wind 20%, large bias, unmonitored`, `wind 20%, large bias, blank_fallback`, and
     `wind 20%, large bias, ref_fallback` (`imu` + constant horizontal bias `0.30` of
     weight drawn per forest)
  5. `wind 20%, mid-flight flip, blank_fallback` and
     `wind 20%, mid-flight flip, ref_fallback` (`imu` until 1.5 s, then `-imu`)
  6. `wind 20%, frozen, unmonitored`, `wind 20%, frozen, blank_fallback`, and
     `wind 20%, frozen, ref_fallback` (`imu` frozen at 1.0 s)
  7. `wind 20%, flipped, noisy ref 0.05, ref_fallback` (`-imu`, reference uses
     `velocity_noise=0.05 m/s`)
  8. `wind 20%, ref flipped, blank_fallback` and `wind 20%, ref flipped, ref_fallback`
     (healthy `imu`, reference estimator sign-flipped `-vel`)
- `both_estimate` (10 policies) flies 8 continuity cells (80 cells):
  - `wind 20%, imu, unmonitored`
  - `wind 20%, flipped, blank_fallback` and `wind 20%, flipped, ref_fallback`
  - `wind 20%, large bias, unmonitored`, `wind 20%, large bias, blank_fallback`, and
    `wind 20%, large bias, ref_fallback`
  - `wind 20%, frozen, unmonitored` and `wind 20%, frozen, ref_fallback`
- 260 cells total, all reported. Run by `scripts/wind_fallback.py` on the Mac (~20 to 30
  minutes). No policy is dropped. No rescue.

## Already known when this was written

- Milestone 24 (seed 28,000,000, `drag=0.25 s^-1`): `both_estimate` had 0.0% false trips
  in normal calm (77.7%) and 20% wind (63.4%), flipped 20.6% -> 39.8% (blank), large bias
  43.0% -> 40.8% (blank), mid-flight flip 28.3% -> 46.0% (blank), frozen 55.5% -> 50.0%
  (blank).
- Milestone 25 (seed 30,000,000, `drag=0.25 s^-1`): `unified` last snapshot scored 85.3%
  calm, 72.0% wind 20% with IMU, 48.0% whole-flight blank, and 47.0% flipped with blank
  monitor (99.8% trips).
- `scripts/wind_fallback.py` was checked end to end on a tiny trial (`--tag trial`, 2
  episodes, 2 policies per group, training seed 5000) and those trial files were deleted.

## Predictions

All at density 0.80, 70 ms lag, `drag=0.25 s^-1`, on 200 sealed forests per cell from
seed 32,000,000. Primary group is `unified`; `both_estimate` is reported alongside. All
within-group comparisons are paired policy by policy on the same 200 forests.

S1. In normal flight with drag and IMU, `ref_fallback` costs `unified` no more than 1.0
point in calm air (trips < 2%) and no more than 1.5 points in 20% wind (trips < 5%),
paired against `unmonitored`.

S2. Under a sign-flipped primary input (`-imu`) in 20% wind, `ref_fallback` beats
`blank_fallback` on `unified` by at least 15 points (paired) and recovers to within 5
points of normal unmonitored IMU (`ref_fallback flipped` minus `wind 20%, imu,
unmonitored`, paired).

S3. Under a large constant bias (`+0.30` of weight) in 20% wind, `ref_fallback` beats
both `unmonitored` and `blank_fallback` on `unified` by at least 15 points each (paired).

S4. Under a mid-flight sign-flip (at 1.5 s) in 20% wind, `ref_fallback` beats
`blank_fallback` on `unified` by at least 10 points (paired).

S5. Under a frozen primary input (at 1.0 s) in 20% wind, `ref_fallback` beats
`blank_fallback` on `unified` by at least 8 points and beats `unmonitored` frozen by at
least 2 points (paired), removing milestone 24's frozen-sensor trade-off.

S6. Under a sign-flipped primary input (`-imu`) in 20% wind with a noisier reference
(`velocity_noise=0.05 m/s`), `ref_fallback` still beats `blank_fallback` on `unified` by
at least 12 points (paired).

S7. When the *reference* sensor is sign-flipped (`-vel`) while the primary accelerometer
is healthy, `ref_fallback` loses at least 15 points against `blank_fallback` on `unified`
(paired), exposing the failure mode of switching to an unverified backup sensor.

S8. On `both_estimate` in 20% wind, `ref_fallback` beats `blank_fallback` by at least 15
points under both sign-flipped (`-imu`) and large bias (`+0.30`) faults (paired).

## How the result will be read

- "Switching to the dissimilar reference estimate on monitor trip recovers near-normal
  performance across primary accelerometer faults, removing the blank-floor ceiling and
  the frozen-sensor trade-off" is supported if S1, S2, S3, S4 and S5 all hold.
- "Switching to an unverified reference carries a severe failure mode when the reference
  itself is the faulty sensor" is supported if S7 holds.

## Known limits, stated in advance

- A two-sensor consistency monitor cannot isolate which of two disagreeing sensors
  failed; switching to the reference helps only when the primary sensor is the faulty
  one (tested directly by S7). True fault isolation requires a third independent check
  or single-sensor plausibility tests.
- The policy's own velocity observation stays exact in this test (noisy policy velocity
  was tested separately in milestone 26); only the reference `WindEstimator` receives
  `0.02` or `0.05 m/s` velocity noise.
- Linear drag only (`0.25 s^-1`), ten policies per group, 21 forward beams, simulation
  only.
