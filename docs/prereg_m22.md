# M22 pre-registration: air drag, an accelerometer wind estimate, and partial or wrong inputs

Written 2026-11-28, before any policy had flown with air drag or with the accelerometer
estimator on held-out forests. Nothing below is edited after results exist. Results and
any deviations go in a separate file. This file, the simulator change, the estimator and
the script are committed to git before the run.

## The question

Every wind-estimate result from milestones 19 to 21 carries two limits. First, the
simulator had no air drag, so the wind was the only outside force and the estimator was
exact by construction when velocity was exact. Second, the estimator worked by
differencing velocity readings rather than reading an on-board accelerometer, and the
only failure mode tested was a wind input blanked for the whole flight.

This milestone removes those shortcuts with no retraining. Linear aerodynamic drag is
added to the simulator (`drag=0.25 s^-1`, a Crazyflie-scale rotor-drag rate: at 2.5 m/s
it produces a deceleration of 0.625 m/s^2, about 6.4% of weight). A body-frame
accelerometer estimator (`AccelWindEstimator` in `forest_flight/estimator.py`) replaces
velocity differencing, with independent reading noise (`0.3 m/s^2` per axis) and a
constant per-flight bias (`0.2 m/s^2` per axis), smoothed over 0.2 s. Because the
accelerometer measures thrust plus wind plus drag, drag now confounds the wind estimate
even with an exact accelerometer. Finally, three new failure modes are tested in a 20%
wind with drag: the input going blank partway through a flight (at 1.5 s), freezing at
its 1.0 s reading, and flipping sign (actively wrong wind direction).

## What changes in the code

- `forest_flight/env.py` gains `drag: float = 0.0` (linear drag force `-m * drag * v`
  applied on every physics substep) and a `specific_force` property returning the true
  body-frame specific force `(thrust + external forces) / mass`. With `drag=0.0`, flights
  are unchanged bit for bit (checked by test).
- `forest_flight/estimator.py` gains `AccelWindEstimator`, which reads `specific_force`,
  adds repeatable per-step noise and per-flight bias, subtracts modelled motor thrust
  (assuming 70 ms lag), projects out the vertical component along `down`, and smooths.
- `scripts/drag_accel.py` runs the evaluation and writes `results/drag_accel/summary.md`.

## Design, fixed in advance

- No training. Four existing groups of ten policies, each at the snapshots chosen in
  their own milestones (no re-selection):
  - `history`: milestone 18 velocity-history policies (seeds 9000 to 9900), no wind input.
  - `both_truth`: milestone 20 policies trained on true wind (seeds 11000 to 11900).
  - `both_estimate`: milestone 20 policies trained on noisy velocity-differenced estimate
    with one blank flight in five (seeds 12000 to 12900).
  - `truth_blank`: milestone 21 policies trained on true wind with one blank flight in
    five (seeds 13000 to 13900).
- Sealed test forests: 200 per cell, from seed 27,000,000, never used before.
- Motor lag is 70 ms in every cell. Drag is `0.25 s^-1` unless the cell says `no drag`.
  The default accelerometer estimator (`imu`) uses `accel_noise=0.3 m/s^2`,
  `accel_bias=0.2 m/s^2`, `smoothing=0.2 s`, and assumes 70 ms motor lag.
- Each of the three both-input groups flies 10 cells (300 cells total):
  1. `dense, calm, drag` (`imu`)
  2. `dense, wind 10%, drag` (`imu`)
  3. `dense, wind 20%, drag` (`imu`)
  4. `dense, wind 20%, drag, exact accel` (`accel_noise=0`, `accel_bias=0`, `smoothing=0`:
     isolates drag confounding alone)
  5. `dense, wind 20%, no drag, imu` (isolates IMU noise and bias without drag)
  6. `dense, wind 20%, drag, mid-flight blank` (`imu` until 1.5 s, then 0.0)
  7. `dense, wind 20%, drag, frozen` (`imu` frozen at 1.0 s for the rest of the flight)
  8. `dense, wind 20%, drag, flipped` (`-imu` for the whole flight)
  9. `dense, wind 20%, drag, blank` (0.0 for the whole flight)
  10. `sparse, wind 10%, drag` (`imu`, density 0.15)
- `history` flies the 5 distinct physical conditions (50 cells total):
  `dense, calm, drag`, `dense, wind 10%, drag`, `dense, wind 20%, drag`,
  `dense, wind 20%, no drag`, and `sparse, wind 10%, drag`.
- 350 cells in all, all reported. Run by `scripts/drag_accel.py` on the Mac, about 1 to
  1.3 hours. No policy is dropped. No rescue.

## Already known when this was written

- All results of milestones 3 to 21, with no air drag.
- Calibration of `AccelWindEstimator` on 20 training forests (seeds 5000 to 5019, density
  0.15, ordinary policy `run_7000_ck_10`): mean distance from true wind as a share of
  weight:
  - `drag=0.00`, `exact`: 0.0004 in calm air, 10% wind and 20% wind.
  - `drag=0.00`, `imu` (`noise=0.3`, `bias=0.2`, `smoothing=0.2`): 0.026 calm, 0.040 at
    10% wind, 0.063 at 20% wind.
  - `drag=0.25`, `exact`: 0.061 calm, 0.060 at 10% wind, 0.058 at 20% wind (drag alone
    confounds the estimate by about 6% of weight).
  - `drag=0.25`, `imu`: 0.061 calm, 0.066 at 10% wind, 0.081 at 20% wind.
- No policy has ever flown with `drag=0.25`, with `AccelWindEstimator`, or with
  mid-flight blank, frozen or sign-flipped wind inputs.
- `scripts/drag_accel.py` was checked end to end on a tiny trial (`--tag trial`, 3
  forests per cell, 2 policies per group) and those trial files were deleted.

## Predictions

All at density 0.80 with 70 ms of motor lag unless stated. Primary recipe under test is
`both_estimate` (the pre-registered recipe of milestone 20), with `both_truth` and
`truth_blank` reported alongside it. Differences between groups are means with the
standard error for two separate groups; within-group comparisons are paired policy by
policy on the same forests.

D1. With drag and the IMU estimate in a 20% wind, `both_estimate` is still at least 5
points above `history`.

D2. In calm air with drag, `both_estimate` with the IMU estimate is no more than 4 points
below `history`. (Drag creates an apparent headwind of about 6% of weight in calm air.)

D3. Turning on drag (`0.25 s^-1`) in a 20% wind with the IMU estimate costs
`both_estimate` at least 3 points (`dense, wind 20%, drag` minus `dense, wind 20%, no
drag, imu`, paired by policy).

D4. Under drag in a 20% wind, adding IMU noise and bias (`dense, wind 20%, drag` minus
`dense, wind 20%, drag, exact accel`, paired by policy) costs `both_estimate` no more
than 5 points.

D5. Mid-flight estimator failure (`mid-flight blank` at 1.5 s in 20% wind with drag)
lands between whole-flight `imu` and whole-flight `blank` for `both_estimate`: at least 5
points below `imu` and at least 5 points above `blank` (paired by policy).

D6. A frozen estimator (stuck at its 1.0 s reading in 20% wind with drag) beats a
whole-flight blank input for `both_estimate` by at least 5 points (paired by policy),
because the steady wind component stays right even when gusts change.

D7. An actively wrong sign-flipped input (`-imu` in 20% wind with drag) scores at least
15 points below a whole-flight blank input for `both_estimate` (paired by policy).

D8. In sparse forest (density 0.15) with 10% wind and drag, `both_estimate` keeps at
least 97% success.

## How the result will be read

Each reading is written on the quantity it is about.

- "The accelerometer wind estimate still earns its keep when air drag is in the
  simulator" is supported only if D1 and D2 both hold, and in 20% wind with drag
  `both_estimate` with `imu` beats itself with `blank` by at least 10 points (paired).
- "An actively wrong wind input is a failure mode that blank-input resilience does not
  cover" is supported if D7 holds.
- "Training on the true wind (`both_truth` and `truth_blank`) keeps its lead over
  `both_estimate` under drag and IMU noise" is supported only if both `both_truth` and
  `truth_blank` are at least 3 points above `both_estimate` on the mean of the three
  dense drag+IMU conditions (calm, 10% wind, 20% wind).

## Known limits, stated in advance

- Linear drag (`drag=0.25 s^-1`) is a single chosen coefficient approximation to Crazyflie
  rotor drag; quadratic body drag, ground effect and prop wash off trunks are not
  modelled.
- The accelerometer noise (`0.3 m/s^2`) and constant bias (`0.2 m/s^2`) are chosen sizes,
  not measured from a specific flight controller log.
- The policy's own velocity input stays exact; only the wind estimator sees IMU noise and
  bias.
- No policy is retrained with drag or with the accelerometer estimator. If drag costs a
  large share of dense-forest skill, retraining with drag is a separate later milestone.
- Ten policies per group, 21 forward beams, and more spare thrust than figures reported
  for the real vehicle.
