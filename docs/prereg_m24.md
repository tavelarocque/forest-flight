# M24 pre-registration: a dissimilar-sensor consistency monitor for wind inputs

Written 2026-11-29, before any policy had flown with `WindConsistencyMonitor` on
held-out forests. Nothing below is edited after results exist. Results and any
deviations go in a separate file. This file, the monitor and the script are committed to
git before the run.

## The question

Milestone 22 showed that blank-input resilience does not protect against an actively
wrong wind input. Under linear aerodynamic drag (`0.25 s^-1`) in a 20% wind, a
sign-flipped accelerometer estimate (`-imu`) collapsed `both_estimate` from 64.6% to
23.1% (and `both_truth` from 70.8% to 17.4%), more than 22 points below a whole-flight
blank input (45.2%).

This milestone tests a run-time fault-detection and isolation (FDI) check with no
retraining. `WindConsistencyMonitor` in `forest_flight/estimator.py` compares two
dissimilar wind estimates at every control step: the primary body-frame accelerometer
estimate (`AccelWindEstimator`, noise `0.3 m/s^2`, per-flight bias `0.2 m/s^2`,
smoothing `0.2 s`) and an independent velocity-differenced reference (`WindEstimator`,
velocity noise `0.02 m/s`, smoothing `0.2 s`). After a 10-step warm-up (0.20 s), if the
two disagree by more than `0.15` of weight for 5 consecutive steps (0.10 s), the monitor
trips, latches for the rest of the flight, and blanks the wind input to `0.0` so the
policy falls back on its 160 ms velocity history.

Because both estimators see the same aerodynamic drag, drag cancels out of their
disagreement, leaving only sensor noise and genuine faults in the primary estimate.

## What changes in the code

- `forest_flight/estimator.py` gains `WindConsistencyMonitor(threshold=0.15,
  trip_steps=5, warmup_steps=10, latch=True)`.
- `scripts/wind_monitor.py` flies the existing policies with and without the monitor
  across normal air and four failure modes on sealed forests, recording both flight
  outcomes and monitor trip rates.

## Design, fixed in advance

- No training. Three existing groups of ten policies at their chosen snapshots:
  - `both_estimate`: milestone 20 policies (seeds 12000 to 12900), primary group under
    test.
  - `both_truth`: milestone 20 policies (seeds 11000 to 11900).
  - `history`: milestone 18 velocity-history policies (seeds 9000 to 9900), no wind
    input, reference.
- Sealed test forests: 200 per cell from seed 28,000,000, never used before.
- Density 0.80, 70 ms motor lag, linear drag `0.25 s^-1` in every cell. Primary
  estimator: `AccelWindEstimator(motor_lag=0.07, smoothing=0.2, accel_noise=0.3,
  accel_bias=0.2)`. Reference estimator: `WindEstimator(motor_lag=0.07, smoothing=0.2,
  velocity_noise=0.02)`. Monitor: `threshold=0.15`, `trip_steps=5`, `warmup_steps=10`,
  `latch=True`.
- `both_estimate` and `both_truth` (20 policies) each fly 13 cells (260 cells):
  1. `calm, imu, unmonitored` and `calm, imu, monitored` (false-alarm check)
  2. `wind 20%, imu, unmonitored` and `wind 20%, imu, monitored` (false-alarm check)
  3. `wind 20%, flipped, unmonitored` and `wind 20%, flipped, monitored` (`-imu`)
  4. `wind 20%, large bias, unmonitored` and `wind 20%, large bias, monitored` (`imu`
     plus a constant horizontal bias of `0.30` of weight in a direction drawn per forest)
  5. `wind 20%, mid-flight flip, unmonitored` and `wind 20%, mid-flight flip, monitored`
     (`imu` until 1.5 s, then `-imu`)
  6. `wind 20%, frozen, unmonitored` and `wind 20%, frozen, monitored` (`imu` frozen at
     1.0 s: checks whether the monitor hurts a benign stale-reading failure)
  7. `wind 20%, blank` (whole-flight blank floor, the ceiling for a blanking monitor)
- `history` (10 policies) flies `calm` and `wind 20%` (20 cells).
- 280 cells total, all reported. Run by `scripts/wind_monitor.py` on the Mac, about 25
  to 35 minutes. No policy is dropped. No rescue.

## Already known when this was written

- Milestone 22 results on seed 27,000,000 (drag `0.25 s^-1`, 20% wind): `both_estimate`
  scored 64.6% with IMU, 59.2% frozen at 1.0 s, 45.2% blank and 23.1% sign-flipped;
  `both_truth` scored 70.8% IMU, 59.2% frozen, 45.9% blank and 17.4% sign-flipped.
- Threshold calibration on 20 training forests (seeds 5000 to 5019, density 0.15, drag
  `0.25 s^-1`, ordinary policy `run_7000_ck_10`, `trip_steps=5`, `warmup_steps=10`):
  - `calm` normal: median max residual 0.059, 0 of 20 trips at `threshold=0.15`.
  - `wind 20%` normal: median max residual 0.059, 0 of 20 trips at `threshold=0.15`.
  - `wind 20%` sign-flipped: median max residual 0.694, 20 of 20 trips.
  - `wind 20%` `+0.30` bias: median max residual 0.336, 20 of 20 trips.
  - `wind 20%` frozen at 1.0 s: median max residual 0.209, 15 of 20 trips.
- `scripts/wind_monitor.py` was checked end to end on a tiny trial (`--tag trial`, 2
  episodes, 2 policies per group, training seed 5000) and those trial files were deleted.

## Predictions

All at density 0.80, 70 ms lag, `drag=0.25 s^-1`. Primary group under test is
`both_estimate`, with `both_truth` reported beside it. Within-group comparisons are
paired policy by policy on the same 200 forests.

M1. In normal calm air with drag and IMU, the monitor costs `both_estimate` no more than
1 point (`monitored` minus `unmonitored`, paired) and trips on fewer than 2% of flights.

M2. In normal 20% wind with drag and IMU, the monitor costs `both_estimate` no more than
1.5 points (`monitored` minus `unmonitored`, paired) and trips on fewer than 5% of
flights.

M3. Under a sign-flipped input (`-imu`) in 20% wind, the monitor rescues `both_estimate`
by at least 15 points (`monitored` minus `unmonitored`, paired) and trips on at least 95%
of flights.

M4. Under a sign-flipped input, monitored `both_estimate` recovers to within 4 points of
its whole-flight blank score (`monitored flipped` minus `blank`, paired).

M5. Under a large constant bias (`+0.30` of weight) in 20% wind, the monitor rescues
`both_estimate` by at least 10 points (`monitored` minus `unmonitored`, paired) and trips
on at least 95% of flights.

M6. Under a mid-flight sign-flip (at 1.5 s) in 20% wind, the monitor rescues
`both_estimate` by at least 8 points (`monitored` minus `unmonitored`, paired).

M7. Under a frozen input (at 1.0 s) in 20% wind, monitoring costs `both_estimate` at
least 3 points (`monitored` minus `unmonitored`, paired), because blanking a stale but
roughly correct wind direction throws away useful mean-wind information when gusts drift.

M8. Under a sign-flipped input, the monitor rescues `both_truth` by at least 20 points
(`monitored` minus `unmonitored`, paired), matching `both_estimate`'s monitored level
within 4 points.

## How the result will be read

- "A dissimilar-sensor consistency monitor neutralises actively wrong wind inputs at
  negligible cost in normal flight" is supported only if M1, M2, M3 and M5 all hold.
- "Monitoring carries a real trade-off on mild stale-sensor failures" is supported if M7
  holds.

## Known limits, stated in advance

- Assumes the reference velocity observer is not corrupted by the same fault as the
  accelerometer (common-mode failures in thrust model or tilt would affect both
  estimators together).
- The velocity observer uses `0.02 m/s` independent velocity noise while the policy's own
  velocity input stays exact.
- Linear drag only (`0.25 s^-1`), ten policies per group, 21 forward beams, simulation
  only.
