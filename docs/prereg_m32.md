# Pre-registration: Milestone 32 (Unified Stack Hardening and C++20 Port)

Committed before any sealed Milestone 32 evaluation is run. Evaluation runs zero-shot on the existing 10 Milestone 25 `unified` last snapshots (`policies/unified_recipe/run_15000_ck_20.zip` through `run_15900_ck_20.zip`, 5.2M steps each, 96-float observation) with zero retraining.

## Motivation

Milestone 31 showed that appending raw strided range history to the observation did not help on dead range beams and instead hurt clean dense-forest performance through observation dimensionality and out-of-distribution sensitivity. Three concrete, zero-training gaps remained on the `unified` flight stack:

1. **Track A (Ego-centric local obstacle memory for dead range beams)**: Can a deterministic, on-board `RangeMemoryFilter` that integrates body velocity and attitude (`rot`, `vel_body`, `dt`) into a short-TTL local point buffer and projects unexpired hits onto clear/dead forward fan beams (`min(raw, projected)`) recover dead-beam navigation without changing the 96-float observation or regressing clean or blocked-beam flights?
2. **Track B (Correlated VIO drift, scale error, and velocity dropouts + monitor interaction)**: Prior velocity-error tests (M21) only injected i.i.d. white noise and constant per-flight bias. Real VIO/optical-flow estimators exhibit correlated random-walk drift, systematic scale error, and temporary mid-flight dropouts (freeze or zero). How sensitive is `unified` to these three VIO failure modes, and how does `WindConsistencyMonitor` (`isolate_v2`, M30 continuous unlatching) behave when a VIO dropout corrupts the velocity-differencing reference channel?
3. **Track C (C++20 `unified` flight stack port)**: Previously `cpp/` only ported the classical `GapPilot`, controllers, and raw MLP inference. Track C ports the complete modern `unified` stack (`WindEstimator`, `AccelWindEstimator`, `TiltWindEstimator`, `WindConsistencyMonitor` including M30 continuous unlatching, `RangeMemoryFilter`, and `UnifiedObsBuilder`) to dependency-free C++20 with zero dynamic allocation in the control loop, verified by step-by-step differential tests, planted-bug checks, and single-thread timing (`ff_bench`).

## Sealed Evaluation Protocol

- **Policies**: All 10 Milestone 25 `unified` last snapshots (`run_15000_ck_20.zip` .. `run_15900_ck_20.zip`).
- **Sealed forest seeds**: `37_000_000 .. 37_000_199` (`200` forests per cell, never used during calibration or earlier milestones).
- **Shared environment baseline**: `motor_lag=0.07`, `drag=0.25`, `action_history=8`, `velocity_history=8`, `wind_shown=True`, with `AccelWindEstimator(motor_lag=0.07, smoothing=0.2, accel_noise=0.3, accel_bias=0.2)` as the primary wind estimator.
- **Calibration provenance**: Filter and fault parameters were calibrated solely on 20 training forests (`5000..5019`) with `run_15000_ck_20.zip`. Calibration revealed that unconditional projection with a wide 4.5 deg cone caused clean dense-forest regression (`80% -> 65%`) by overwriting live clear beams with stale off-axis hits; gating projection to clear readings (`only_fill_clear=True`) with `half_width_deg=2.5` (less than half the 6 deg fan spacing) and `ttl=1.0 s` eliminated clean regression (`80% -> 80%`) while improving `left_half` dense `0.50` (`70% -> 80%`) and `centre5` sparse `0.15` (`80% -> 85%`) on the training calibration set.

### Track A Matrix (12 cells: 6 scenarios x `{no_mem, range_mem}`)

`RangeMemoryFilter` parameters (locked): `ttl=1.0`, `half_width_deg=2.5`, `min_store_range=0.35`, `max_store_range=3.95`, `min_project_range=0.15`, `z_band=0.50`, `only_fill_clear=True`, `max_points=256`.

1. `clean_dense_w20`: `fault=None, density=0.80, wind=0.20`
2. `centre5_sparse_calm`: `fault="centre5", density=0.15, wind=0.0`
3. `centre5_dense_w10`: `fault="centre5", density=0.50, wind=0.10`
4. `left_half_dense_w10`: `fault="left_half", density=0.50, wind=0.10`
5. `right_half_dense_w10`: `fault="right_half", density=0.50, wind=0.10`
6. `blocked_left5_sparse_w10`: `fault="blocked_left5", density=0.15, wind=0.10`

### Track B Matrix (12 cells on `density=0.80, wind=0.20, motor_lag=0.07, drag=0.25`)

All Track B cells run without `RangeMemoryFilter`. When the monitor is active, it uses M30 `isolate_v2`: `WindConsistencyMonitor(threshold=0.15, trip_steps=5, warmup_steps=10, latch=True, fallback="isolate", isolate_margin=0.10, isolate_max_err=0.15, isolate_steps=5, isolate_warmup=50, isolate_unlatch_err=0.15, isolate_unlatch_steps=15)` comparing `AccelWindEstimator` (primary) against `WindEstimator` (reference) with `TiltWindEstimator(smoothing=0.8)` (arbiter).

1. `vio_clean_mon`: clean VIO + `isolate_v2` monitor (false-trip baseline)
2. `vio_drift_0.05`: `velocity_drift_rate=0.05` m/s/sqrt(s), no monitor
3. `vio_drift_0.10`: `velocity_drift_rate=0.10` m/s/sqrt(s), no monitor
4. `vio_drift_0.20`: `velocity_drift_rate=0.20` m/s/sqrt(s), no monitor
5. `vio_scale_p15`: `velocity_scale_error=+0.15`, no monitor
6. `vio_scale_m15`: `velocity_scale_error=-0.15`, no monitor
7. `vio_scale_p30`: `velocity_scale_error=+0.30`, no monitor
8. `vio_freeze_0.5s_nomon`: `velocity_dropout_time=1.5, duration=0.5, mode="freeze"`, no monitor
9. `vio_freeze_0.5s_mon`: `velocity_dropout_time=1.5, duration=0.5, mode="freeze"` + `isolate_v2` monitor
10. `vio_freeze_1.0s_mon`: `velocity_dropout_time=1.5, duration=1.0, mode="freeze"` + `isolate_v2` monitor
11. `vio_zero_0.5s_nomon`: `velocity_dropout_time=1.5, duration=0.5, mode="zero"`, no monitor
12. `vio_zero_0.5s_mon`: `velocity_dropout_time=1.5, duration=0.5, mode="zero"` + `isolate_v2` monitor

## Pre-Registered Predictions and Pass/Fail Rules

### Track A (`RangeMemoryFilter`)
- **A1 (No clean regression)**: On `clean_dense_w20`, `range_mem` stays within `-2.0` pp of `no_mem` mean across the 10 runs.
- **A2 (No blocked-beam regression)**: On `blocked_left5_sparse_w10`, `range_mem` stays within `-2.0` pp of `no_mem` mean (confirming `min_store_range=0.35` prevents memorizing `0.2 m` blocked readings).
- **A3 (Dead-beam recovery)**: `range_mem` improves mean success rate on `left_half_dense_w10` and `right_half_dense_w10` by at least `+3.0` pp each relative to `no_mem`. On `centre5_dense_w10` (symmetric forward blind spot where straight-ahead trees may never cross a live beam unless the vehicle yaws), we predict a smaller or neutral gain and report the measured delta honestly.

### Track B (VIO Drift, Scale Error, and Dropouts)
- **B1 (Low drift tolerance, high drift sensitivity)**: `vio_drift_0.05` stays within `5.0` pp of `clean_dense_w20` (`no_mem`), while `vio_drift_0.20` drops by at least `15.0` pp (confirming correlated drift degrades navigation once accumulated velocity error exceeds ~0.3-0.5 m/s).
- **B2 (Scale error tolerance)**: Moderate scale error (`+/-15%`) degrades mean success rate by less than `15.0` pp relative to clean.
- **B3 (Mid-flight dropout severity and monitor interaction)**: A `0.5 s` velocity zero dropout (`vio_zero_0.5s_nomon`) is more damaging than a `0.5 s` velocity freeze (`vio_freeze_0.5s_nomon`). Under both dropout modes with `isolate_v2` active, the monitor trips on the majority of flights (`> 50%`) because the velocity-differencing reference diverges during the dropout, and isolates the healthy accelerometer (`primary`) far more often than the faulted velocity channel (`reference`), keeping monitored dropout success rate within `3.0` pp of unmonitored dropout success rate.

### Track C (C++20 Unified Stack Port)
- **C1 (Differential equivalence)**: All 6 new C++20 components (`WindEstimator`, `AccelWindEstimator`, `TiltWindEstimator`, `WindConsistencyMonitor` including M30 unlatching, `RangeMemoryFilter`, and `UnifiedObsBuilder`) match Python step-by-step within floating-point tolerance (`1e-12` for double-precision estimators/monitor/filter; `1e-4` for float32 96-obs closed-loop flight).
- **C2 (Planted-bug verification)**: All 14 planted bugs in `scripts/planted_bugs.py` (8 existing + 6 new unified-stack bugs) are caught by `tests/test_native.py`.
- **C3 (Real-time budget)**: Single-thread `ff_bench` p99 latency for the complete 50 Hz `unified` step (range memory + 3 wind estimators + consistency monitor + 96-float obs assembly + MLP inference) is under `1.0%` of the `20,000 us` control period (`< 200 us`).
