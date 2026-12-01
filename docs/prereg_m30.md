# Pre-registration: milestone 30 (Tightened three-way wind fault isolation with unlatching)

Written and committed before running `scripts/wind_isolation_v2.py` on the sealed test forests.

## Context and question

Milestone 28 showed that three-way fault isolation with `TiltWindEstimator(smoothing=0.8)` eliminated milestone 27's reference-fault collapse (`64.6%` vs `20.1%` on `-vel`, `+44.5` SE `2.1`; `65.5%` vs `42.0%` on ref `+0.30` bias, `+23.5` SE `2.8`) with `0.0%` false alarms in normal flight. However, both pre-registered readouts came out strictly no for two specific reasons:

1. Holding `isolate_warmup = 50` (1.0 s) delayed start-of-flight isolation to `1.23 to 1.29 s`, causing `I2` (`+14.15` vs blank) and `I4` (`+14.85` vs blank) to narrowly miss their `+15`-point bars.
2. Confirming isolation on only `isolate_steps = 5` (0.10 s) with permanent latching let `23.9%` of dual-fault flights (`-imu`, `ref +0.30`) wrong-latch onto a corrupted channel when a brief maneuver brought one bad channel within `0.15` of the lagged tilt arbiter (missing `I7`'s `<10%` bar).

This milestone tests a tightened isolation gate (`isolate_v2`) in `WindConsistencyMonitor` with no retraining, calibrated strictly on 40 training forests (`5000..5039`, density `0.80`, `run_15000_ck_20`):

- Shorter arbiter warm-up: `isolate_warmup = 25` (0.50 s instead of 1.0 s).
- Stricter confirmation gate: `isolate_steps = 15` (0.30 s instead of 0.10 s), `isolate_max_err = 0.13` (down from `0.15`), `isolate_margin = 0.12` (up from `0.10`).
- Continuous unlatching: `isolate_unlatch_err = 0.20`, `isolate_unlatch_steps = 15` (0.30 s). If a latched channel later diverges from the tilt arbiter by more than `0.20` of weight for 15 consecutive steps, the monitor unlatches back to `blank` (`0.0`).

Two questions, with no retraining:

1. Does tightened, unlatchable three-way isolation (`isolate_v2`) clear the single-sensor recovery bars (`>= +15` over blanking on both `-vel` and `-imu` and `>= +40` over `ref_fallback` on `-vel`) with negligible normal-flight cost?
2. Does stricter confirmation plus unlatching cut dual-fault wrong-latching below `10%` (end-of-flight wrong-latch rate) while staying within `3.0` points of `blank_fallback`?

## Experimental design

- **No training.** Existing policies flown zero-shot:
  - Primary group: `unified` (M25 last snapshot, 10 policies, `run_15000_ck_20` to `run_15900_ck_20`).
  - Continuity group: `both_estimate` (M20 chosen snapshot, 10 policies).
- **Sealed test forests:** 200 forests per cell from seed `35,000,000` (fresh, never used in any earlier milestone). Density `0.80`, `70 ms` motor lag, linear drag `0.25 s^-1`.
- **Estimators and monitors:**
  - Primary: `AccelWindEstimator(motor_lag=0.07, smoothing=0.2, accel_noise=0.3, accel_bias=0.2)`.
  - Reference: `WindEstimator(motor_lag=0.07, smoothing=0.2, velocity_noise=0.02)`.
  - Arbiter: `TiltWindEstimator(motor_lag=0.07, smoothing=0.8)`.
  - Detection (unchanged): `threshold=0.15`, `trip_steps=5`, `warmup_steps=10`, `latch=True`.
  - `isolate_v1` (M28 head-to-head control): `isolate_margin=0.10`, `isolate_max_err=0.15`, `isolate_steps=5`, `isolate_warmup=50`, `isolate_unlatch_err=None`.
  - `isolate_v2` (M30 tightened): `isolate_margin=0.12`, `isolate_max_err=0.13`, `isolate_steps=15`, `isolate_warmup=25`, `isolate_unlatch_err=0.20`, `isolate_unlatch_steps=15`.
- **Cells (280 total):**
  - `unified` (23 cells x 10 policies = 230 cells):
    1. `calm, imu, unmonitored`
    2. `calm, imu, isolate_v2`
    3. `wind 20%, imu, unmonitored`
    4. `wind 20%, imu, isolate_v2`
    5. `wind 20%, flipped (-imu), blank_fallback`
    6. `wind 20%, flipped (-imu), ref_fallback`
    7. `wind 20%, flipped (-imu), isolate_v1`
    8. `wind 20%, flipped (-imu), isolate_v2`
    9. `wind 20%, large bias (+0.30), blank_fallback`
    10. `wind 20%, large bias (+0.30), isolate_v2`
    11. `wind 20%, mid-flight flip (1.5 s), blank_fallback`
    12. `wind 20%, mid-flight flip (1.5 s), isolate_v2`
    13. `wind 20%, frozen (1.0 s), unmonitored`
    14. `wind 20%, frozen (1.0 s), isolate_v2`
    15. `wind 20%, ref flipped (-vel), blank_fallback`
    16. `wind 20%, ref flipped (-vel), ref_fallback`
    17. `wind 20%, ref flipped (-vel), isolate_v1`
    18. `wind 20%, ref flipped (-vel), isolate_v2`
    19. `wind 20%, ref large bias (+0.30), ref_fallback`
    20. `wind 20%, ref large bias (+0.30), isolate_v2`
    21. `wind 20%, dual fault (-imu, ref +0.30), blank_fallback`
    22. `wind 20%, dual fault (-imu, ref +0.30), isolate_v1`
    23. `wind 20%, dual fault (-imu, ref +0.30), isolate_v2`
  - `both_estimate` (5 continuity cells x 10 policies = 50 cells):
    1. `wind 20%, flipped (-imu), blank_fallback`
    2. `wind 20%, flipped (-imu), isolate_v2`
    3. `wind 20%, ref flipped (-vel), ref_fallback`
    4. `wind 20%, ref flipped (-vel), isolate_v2`
    5. `wind 20%, dual fault (-imu, ref +0.30), isolate_v2`

## Pre-registered predictions and pass marks

All paired comparisons are means of per-policy differences across the 10 policies in the group, in percentage points.

- **J1 (Normal-flight safety):** On `unified`, `isolate_v2` loses at most 1.0 point in calm air (`< 2%` trips) and at most 1.5 points in 20% wind (`< 5%` trips) relative to unmonitored.
- **J2 (Reference-flip rescue):** On `unified` under `ref flipped (-vel)`, `isolate_v2` beats `ref_fallback` by at least 40.0 points AND beats `blank_fallback` by at least 15.0 points.
- **J3 (Reference large-bias rescue):** On `unified` under `ref large bias (+0.30)`, `isolate_v2` beats `ref_fallback` by at least 15.0 points.
- **J4 (Primary-flip recovery):** On `unified` under `flipped (-imu)`, `isolate_v2` beats `blank_fallback` by at least 15.0 points AND stays within 6.0 points of `ref_fallback`.
- **J5 (Primary bias and mid-flight flip recovery):** On `unified`, `isolate_v2` beats `blank_fallback` by at least 15.0 points on `large bias (+0.30)` AND by at least 10.0 points on `mid-flight flip (1.5 s)`.
- **J6 (Frozen primary trade-off):** On `unified` under `frozen (1.0 s)`, `isolate_v2` beats unmonitored frozen by at least 2.0 points.
- **J7 (Dual-fault fail-safe):** On `unified` under `dual fault (-imu, ref +0.30)`, `isolate_v2` stays within 3.0 points of `blank_fallback` (mean difference >= -3.0), cuts end-of-flight wrong-channel isolation rate below `10%`, AND reduces end-of-flight wrong-latching by at least 10.0 percentage points relative to `isolate_v1` on the same forests.
- **J8 (Continuity on `both_estimate`):** On `both_estimate`, `isolate_v2` beats `blank_fallback` by at least 12.0 points on `flipped (-imu)`, beats `ref_fallback` by at least 30.0 points on `ref flipped (-vel)`, AND keeps dual-fault end-of-flight wrong-latching below `10%`.

## Decision readouts

- **Readout 1 (Symmetric single-sensor fault isolation):** "Tightened three-way tilt-arbiter isolation eliminates M27's reference-fault collapse while preserving primary-fault recovery at negligible normal-flight cost" is **yes** iff **J1, J2, J3, J4, and J5** all hold.
- **Readout 2 (Dual-fault fail-safe):** "Stricter confirmation plus continuous unlatching keeps simultaneous dual-sensor faults safely on the blank floor (<10% wrong-latch)" is **yes** iff **J7** holds.

## Scope and limits stated in advance

- Common-mode attitude/tilt or thrust-model faults (which corrupt all three channels together) remain untested.
- Both end-of-flight wrong-latch rate and ever-isolated rate during dual faults will be reported transparently; J7 is scored on end-of-flight wrong-latching (reflecting unlatching recovery) while ever-isolated rate is logged in `summary.md` and `posthoc.md`.
- Exact policy velocity is used, linear drag (`0.25 s^-1`), 21 forward beams, simulation only.
