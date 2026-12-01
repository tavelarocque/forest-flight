# Pre-registration: milestone 28 (Three-way fault isolation with a tilt-equilibrium wind arbiter)

Written and committed before running `scripts/wind_isolation.py` on the sealed test forests.

## Context and question

Milestone 27 showed that switching `WindConsistencyMonitor` from blanking (`fallback="blank"`) to the live velocity-differenced reference (`fallback="reference"`) recovers near-normal `unified` performance across primary accelerometer faults (70.5% sign-flipped, 71.8% large bias, 69.5% mid-flight flip, 68.2% frozen, against 72.8% normal IMU) with 0.0% false trips. However, a two-sensor consistency check cannot isolate which sensor failed: when the reference itself was sign-flipped (`-vel`), `fallback="reference"` switched into the bad sensor and collapsed to 18.9% against 47.2% for blanking (-28.4, SE 2.3).

This milestone adds a third dissimilar cue, `TiltWindEstimator` in `forest_flight/estimator.py`, which estimates horizontal outside force from attitude (`down`, `spin`) and modelled thrust alone (using neither the accelerometer nor the velocity sensor, smoothed at `0.8 s`), and adds `fallback="isolate"` to `WindConsistencyMonitor`:

- Detection is unchanged (`||primary - reference|| > 0.15` for 5 consecutive steps after a 10-step warm-up, latched).
- Once tripped, the monitor fails safe to `blank` (`0.0`) until `step > 50` (1.0 s, letting takeoff acceleration settle) and one channel is within `isolate_max_err = 0.15` of the tilt arbiter while beating the other channel by at least `isolate_margin = 0.10` for `isolate_steps = 5` consecutive steps.
- Once confirmed, the monitor latches onto the isolated healthy channel (`"primary"` or `"reference"`). If neither channel meets the margin and error gate (for example, when both sensors are corrupted), it stays safely on `blank`.

Two questions, with no retraining:

1. Does three-way tilt-arbiter isolation (`fallback="isolate"`) eliminate M27's reference-fault collapse (recovering the healthy primary when the reference fails) while preserving near-normal recovery on primary accelerometer faults and 0.0% false alarms in normal flight?
2. When both primary and reference are corrupted simultaneously in dissimilar ways (`-imu` and `ref +0.30 bias`, so the residual check trips), does margin-gated isolation fail safe to the blank floor rather than latching onto a corrupted channel?

## Experimental design

- **No training.** Existing policies flown zero-shot:
  - Primary group: `unified` (M25 last snapshot, 10 policies, `run_15000_ck_20` to `run_15900_ck_20`).
  - Continuity group: `both_estimate` (M20 chosen snapshot, 10 policies).
- **Sealed test forests:** 200 forests per cell from seed `33,000,000` (fresh, never used in any earlier milestone). Density `0.80`, `70 ms` motor lag, linear drag `0.25 s^-1`.
- **Estimators and monitor:**
  - Primary: `AccelWindEstimator(motor_lag=0.07, smoothing=0.2, accel_noise=0.3, accel_bias=0.2)`.
  - Reference: `WindEstimator(motor_lag=0.07, smoothing=0.2, velocity_noise=0.02)`.
  - Arbiter: `TiltWindEstimator(motor_lag=0.07, smoothing=0.8)`.
  - Monitor: `threshold=0.15`, `trip_steps=5`, `warmup_steps=10`, `latch=True`; isolation parameters `isolate_margin=0.10`, `isolate_max_err=0.15`, `isolate_steps=5`, `isolate_warmup=50`.
- **Cells (260 total):**
  - `unified` (20 cells x 10 policies = 200 cells):
    1. `calm, imu, unmonitored`
    2. `calm, imu, isolate`
    3. `wind 20%, imu, unmonitored`
    4. `wind 20%, imu, isolate`
    5. `wind 20%, flipped (-imu), blank_fallback`
    6. `wind 20%, flipped (-imu), ref_fallback`
    7. `wind 20%, flipped (-imu), isolate`
    8. `wind 20%, large bias (+0.30), blank_fallback`
    9. `wind 20%, large bias (+0.30), isolate`
    10. `wind 20%, mid-flight flip (1.5 s), blank_fallback`
    11. `wind 20%, mid-flight flip (1.5 s), isolate`
    12. `wind 20%, frozen (1.0 s), unmonitored`
    13. `wind 20%, frozen (1.0 s), isolate`
    14. `wind 20%, ref flipped (-vel), blank_fallback`
    15. `wind 20%, ref flipped (-vel), ref_fallback`
    16. `wind 20%, ref flipped (-vel), isolate`
    17. `wind 20%, ref large bias (+0.30), ref_fallback`
    18. `wind 20%, ref large bias (+0.30), isolate`
    19. `wind 20%, dual fault (-imu, ref +0.30), blank_fallback`
    20. `wind 20%, dual fault (-imu, ref +0.30), isolate`
  - `both_estimate` (6 continuity cells x 10 policies = 60 cells):
    1. `wind 20%, flipped (-imu), blank_fallback`
    2. `wind 20%, flipped (-imu), isolate`
    3. `wind 20%, ref flipped (-vel), blank_fallback`
    4. `wind 20%, ref flipped (-vel), ref_fallback`
    5. `wind 20%, ref flipped (-vel), isolate`
    6. `wind 20%, dual fault (-imu, ref +0.30), isolate`

## Pre-registered predictions and pass marks

All paired comparisons are means of per-policy differences across the 10 policies in the group, in percentage points.

- **I1 (Normal-flight safety):** On `unified`, `isolate` loses at most 1.0 point in calm air (`< 2%` trips) and at most 1.5 points in 20% wind (`< 5%` trips) relative to unmonitored.
- **I2 (Reference-flip rescue, primary M27 failure mode):** On `unified` under `ref flipped (-vel)`, `isolate` beats `ref_fallback` by at least 40.0 points AND beats `blank_fallback` by at least 15.0 points.
- **I3 (Reference large-bias rescue):** On `unified` under `ref large bias (+0.30)`, `isolate` beats `ref_fallback` by at least 15.0 points.
- **I4 (Primary-flip recovery preserved):** On `unified` under `flipped (-imu)`, `isolate` beats `blank_fallback` by at least 15.0 points AND stays within 6.0 points of `ref_fallback`.
- **I5 (Primary bias and mid-flight flip recovery preserved):** On `unified`, `isolate` beats `blank_fallback` by at least 15.0 points on `large bias (+0.30)` AND by at least 10.0 points on `mid-flight flip (1.5 s)`.
- **I6 (Frozen primary trade-off):** On `unified` under `frozen (1.0 s)`, `isolate` beats unmonitored frozen by at least 2.0 points.
- **I7 (Dual-fault fail-safe):** On `unified` under `dual fault (-imu, ref +0.30)`, `isolate` stays within 3.0 points of `blank_fallback` (mean difference >= -3.0) with wrong-channel isolation rate `< 10%`.
- **I8 (Continuity on `both_estimate`):** On `both_estimate`, `isolate` beats `blank_fallback` by at least 12.0 points on `flipped (-imu)` AND beats `ref_fallback` by at least 30.0 points and `blank_fallback` by at least 12.0 points on `ref flipped (-vel)`.

## Decision readouts

- **Readout 1 (Symmetric single-sensor fault isolation):** "Three-way tilt-arbiter isolation eliminates M27's reference-fault collapse while preserving primary-fault recovery at negligible normal-flight cost" is **yes** iff **I1, I2, I3, I4, and I5** all hold.
- **Readout 2 (Dual-fault fail-safe):** "When both sensors are corrupted simultaneously, margin-gated tilt-arbiter isolation fails safe to the blank floor" is **yes** iff **I7** holds.

## Scope and limits stated in advance

- Common-mode attitude/tilt or thrust-model faults (which corrupt all three channels together) are not tested here.
- Exact policy velocity is used (noisy policy velocity was tested separately in M26).
- Linear drag (`0.25 s^-1`), 21 forward beams, simulation only.
