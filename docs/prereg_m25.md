# M25 pre-registration: unified recipe (linear LR decay, both inputs, and linear drag)

Written 2026-11-29, before any run with a seed of 15000 or above existed. Nothing below
is edited after results exist. Results and any deviations go in a separate file. This
file, the `--drag` training option and the script are committed to git before the run.

## The question

Milestones 13 to 24 established four separate improvements that have not yet been
trained together:

- **Blocked beams, wide motor lag (30 to 130 ms), 8-command history, and wind (0 to
  15%)** (milestones 13 to 16).
- **160 ms velocity history plus a wind input trained on clean wind with one flight in
  five blank** (milestones 18, 20 and 21, where estimate noise during training cost
  `both_estimate` skill against `truth_blank`).
- **Linear aerodynamic drag (`0.25 s^-1`) and a noisy body-frame accelerometer wind
  estimator** (milestone 22, flown zero-shot without retraining under drag).
- **Linear learning-rate decay (`3e-4` to `0` over 5.2 million steps)** (milestone 23,
  which lifted the final snapshot by +17.2 points in 10% wind and collapsed the
  chosen-minus-last gap from +13.2 to +0.2 points on the milestone 17 recipe).

This milestone combines all four into one training recipe (`unified`) and tests two
questions on sealed forests under linear drag (`0.25 s^-1`) with `AccelWindEstimator`:
(1) does the unified recipe beat `both_estimate` and `history` without needing
checkpoint selection, and (2) does it preserve blank-input fallback and compatibility
with `WindConsistencyMonitor` from milestone 24?

## What changes in the code

- `scripts/train.py` gains `--drag` (float, default `0.0` so existing runs are
  unchanged), passed to `ForestFlightEnv`.
- `scripts/unified_recipe.py` trains ten runs (`unified`, seeds 15000 to 15900), runs
  validation on sealed validation forests, and tests both `unified` (last and chosen
  snapshots) and the existing baselines (`both_estimate`, `both_truth`, `history`) on
  sealed test forests.

## Design, fixed in advance

- **New group (`unified`)**: 10 runs, seeds 15000 to 15900 (spaced 100 apart), 5,200,000
  steps, 20 snapshots each (one every 260,000 steps), 4 parallel environments:
  - `--density 0.0 0.2 --fault blocked_edge --motor-lag 0.03 0.13 --action-history 8`
  - `--wind 0.0 0.15 --velocity-history 8 --show-wind --wind-source truth --wind-blank 0.2`
  - `--drag 0.25 --lr-schedule linear` (`3e-4` decaying linearly to `0`)
- **Baselines (no retraining, existing chosen snapshots)**:
  - `both_estimate` (10 policies, milestone 20, seeds 12000 to 12900)
  - `both_truth` (10 policies, milestone 20, seeds 11000 to 11900)
  - `history` (10 policies, milestone 18, seeds 9000 to 9900, no wind input)
- **Sealed validation forests** (for choosing `unified`'s snapshot): 200 forests from
  seed 29,000,000 (density 0.50, 70 ms lag, `drag=0.25 s^-1`, 10% wind,
  `AccelWindEstimator(0.3, 0.2, 0.2)`), plus 50-forest left and right blocked-sensor
  gates at density 0.15, 10% wind, `drag=0.25 s^-1`, IMU. Chosen by the standard
  two-stage rule (`m15.choose`: pass both 90% blocked gates, then best density-0.50
  score).
- **Sealed test forests**: 200 forests per cell from seed 30,000,000 (never used
  before), `drag=0.25 s^-1`, 70 ms motor lag unless stated, `AccelWindEstimator(motor_lag=0.07,
  smoothing=0.2, accel_noise=0.3, accel_bias=0.2)`.
  - Eight test cells flown for `unified` (last snapshot and chosen snapshot),
    `both_estimate`, and `both_truth`:
    1. `calm, drag, imu` (density 0.80, 0% wind)
    2. `wind 10%, drag, imu` (density 0.80, 10% wind)
    3. `wind 20%, drag, imu` (density 0.80, 20% wind)
    4. `wind 20%, drag, blank` (density 0.80, 20% wind, whole-flight blank)
    5. `wind 20%, drag, flipped, monitored` (density 0.80, 20% wind, `-imu` with
       `WindConsistencyMonitor(threshold=0.15, trip_steps=5, warmup_steps=10, latch=True)`
       comparing against `WindEstimator(0.07, 0.2, 0.02)`)
    6. `wind 10%, drag, 110 ms, imu` (density 0.80, 10% wind, 110 ms motor lag)
    7. `sparse 10%, drag, imu` (density 0.15, 10% wind)
    8. `left blocked, sparse 10%, drag, imu` (density 0.15, 10% wind, left 5 beams
       blocked)
  - Five test cells flown for `history` (no wind input): `calm, drag`, `wind 10%, drag`,
    `wind 20%, drag`, `wind 10%, drag, 110 ms`, `sparse 10%, drag`.
- Run by `scripts/unified_recipe.py` on the Mac (~3.5 to 4 hours). No run is dropped. No
  rescue.

## Already known when this was written

- On milestone 22's sealed forests (seed 27,000,000, `drag=0.25 s^-1`, IMU), `both_estimate`
  scored 79.4% calm, 75.7% in 10% wind, 64.6% in 20% wind, and 45.2% blank; `both_truth`
  scored 83.5%, 82.2%, 70.8%, and 45.9%; `history` scored 80.2%, 73.7%, and 53.8%.
- On milestone 23's reused forests (no drag, no wind input), linear LR decay lifted the
  final snapshot by +17.2 points in 10% wind and collapsed chosen-minus-last to +0.2.
- On milestone 24's sealed forests (seed 28,000,000, `drag=0.25 s^-1`), `WindConsistencyMonitor`
  rescued sign-flipped `both_estimate` to 39.8% (within 1.5 points of the 41.2% blank
  floor, 99.8% trips).
- `scripts/unified_recipe.py` was checked end to end on a tiny trial (`--tag trial`, 2
  runs of 16,000 steps, 2 snapshots, 2 episodes, training seeds 5000 and 5100) and those
  trial files were deleted.

## Predictions

All at density 0.80 (except U7), 70 ms lag unless stated, `drag=0.25 s^-1`, IMU
estimator, on 200 sealed forests per cell from seed 30,000,000. Primary policy under
test is `unified` **last snapshot** (shipping the final snapshot directly without
checkpoint selection).

U1. In a 20% wind with drag and IMU, `unified` last snapshot beats `both_estimate`
(chosen) by at least 6 points.

U2. In calm air with drag and IMU, `unified` last snapshot beats `both_estimate`
(chosen) by at least 4 points.

U3. In a 20% wind with drag and IMU, `unified` last snapshot beats `history` (chosen)
by at least 15 points.

U4. On the 4-condition drag+IMU mean (calm, 10% wind, 20% wind, 10% wind at 110 ms),
`unified` last snapshot is no more than 3 points below `both_truth` (chosen).

U5. Checkpoint selection is no longer needed on the unified recipe: `unified` chosen
snapshot minus `unified` last snapshot in 20% wind with drag and IMU (paired) is no
more than 3 points.

U6. With a whole-flight blank wind input in 20% wind with drag, `unified` last snapshot
is no more than 4 points below `both_estimate` blank.

U7. In sparse forest (density 0.15, 10% wind, drag, IMU), `unified` last snapshot
scores at least 97%, and copes with the left five beams blocked (90% or more) in at
least 9 of 10 runs.

U8. Under a sign-flipped wind input (`-imu`) in 20% wind with drag,
`WindConsistencyMonitor` keeps `unified` last snapshot within 4 points of its own
whole-flight blank score (paired) and trips on at least 95% of flights.

## How the result will be read

- "The unified recipe (linear LR decay + both inputs + linear drag) is the new best
  usable policy without needing checkpoint selection" is supported if U1, U2, U5 and U7
  all hold.
- "The unified recipe preserves blank-input fallback and monitor compatibility" is
  supported if U6 and U8 both hold.

## Known limits, stated in advance

- Multiple ingredients change at once relative to `both_estimate` (budget 5.2M vs 2.6M,
  linear LR decay, clean wind with blank flights vs noisy estimate, and linear drag in
  training), so this milestone tests the combined recipe rather than isolating each
  ingredient (already isolated in milestones 17, 21, 22 and 23).
- Linear drag only (`0.25 s^-1`), chosen IMU noise/bias sizes, exact policy velocity,
  21 forward beams, ten runs per group, simulation only.
