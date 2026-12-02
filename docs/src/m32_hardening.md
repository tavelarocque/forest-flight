# M32: Unified stack hardening and C++20 port

_forest-flight walkthrough, milestone 32. After milestones 29 and 31 showed that widening the `[128, 128]` MLP observation vector with raw health flags or stacked range scans hurts clean dense-forest OOD generalization without solving dead range beams, milestone 32 wraps three zero-training hardening tracks around the existing 10 Milestone 25 `unified` policies (final snapshots, 96-float observation, zero retraining): (Track A) an on-board ego-centric `RangeMemoryFilter` that projects short-TTL obstacle hits onto clear/dead beams without changing the 96-float observation; (Track B) correlated VIO random-walk drift, systematic scale error, and mid-flight velocity dropouts (`freeze` and `zero`) including interaction with M30 `WindConsistencyMonitor` (`isolate_v2`); and (Track C) a complete dependency-free C++20 port of the `unified` stack (`WindEstimator`, `AccelWindEstimator`, `TiltWindEstimator`, `WindConsistencyMonitor` with continuous unlatching, `RangeMemoryFilter`, and `UnifiedObsBuilder`) verified by step-by-step differential tests, 14 planted-bug checks, and single-thread laptop timing. All 10 policies flew 200 sealed forests per cell from seed `37,000,000` across 24 cells (`240` policy-cell rows) under `70 ms` motor lag, linear drag (`0.25 s^-1`), and `AccelWindEstimator(0.3, 0.2, 0.2)`. Overall, **5 of 9** pre-registered predictions held (Track A: `1/3`, Track B: `1/3`, Track C: `3/3`). Track C passed all three bars cleanly (`14/14` differential tests, `14/14` planted bugs caught, `44.17 us` p99 single-thread laptop latency for the full 50 Hz unified step). Track A showed that zero-shot `RangeMemoryFilter` kept blocked-beam tolerance intact (`99.2%` vs `99.4%`) and nudged `left_half` (`+3.70`, SE `3.29`) and `centre5` (`+0.65` to `+1.15`) slightly up, but moved `right_half` `-2.10` (SE `1.50`) and regressed clean dense-forest flight by `-4.25` points (`69.0%` vs `73.3%`, SE `1.41`). Track B mapped sharp VIO failure boundaries: low drift (`0.05 m/s/sqrt(s)`) cost only `-1.10` points while high drift (`0.20`) dropped `-22.90` points (`50.4%`); scale error showed an unpredicted `20.4`-point asymmetry (`+15%` rose to `77.1%` in `10/10` runs while `-15%` fell to `56.7%` in `10/10` runs); and a `0.5 s` velocity zero dropout collapsed flight to `18.2%` versus `61.1%` for a `0.5 s` freeze, while `isolate_v2` correctly isolated the healthy accelerometer (`27.4%` vs `2.6%` on freeze; `62.3%` vs `0.1%` on zero) with `0.0%` false trips in clean air._

## The three tracks

1. **Track A (`RangeMemoryFilter`, zero-shot dead-beam recovery):** Keeps the 96-float observation untouched by integrating body velocity and attitude (`rot`, `vel_body`, `dt`) into a fixed 256-point ring buffer of recent obstacle hits (`min_store_range=0.35 m`, `max_store_range=3.95 m`, `ttl=1.0 s`) and projecting unexpired hits onto clear (`>= 3.95 m`) forward fan beams within `half_width_deg=2.5` (`only_fill_clear=True`). Calibration on 20 training forests (`5000..5019`, never sealed seeds) showed that unconditional wide-cone projection (`4.5 deg`) regressed clean dense flight (`80% -> 65%`), whereas clear-beam gating at `2.5 deg` held clean flight flat (`80% -> 80%`) on the training calibration set.
2. **Track B (Realistic VIO degradation + monitor interaction):** Adds default-off `velocity_drift_rate`, `velocity_scale_error`, `velocity_dropout_time`, `velocity_dropout_duration`, and `velocity_dropout_mode` (`"freeze"` or `"zero"`) to `ForestFlightEnv` using an isolated RNG stream (`forest_seed + 9876543`) so default trajectories stay bit-for-bit identical. Evaluates `unified` zero-shot on dense `0.80` forests in `20%` wind, including whether M30 `WindConsistencyMonitor` (`isolate_v2`) correctly blames the faulted velocity-differenced reference rather than the healthy accelerometer when VIO drops out mid-flight.
3. **Track C (C++20 `unified` stack port):** Ports `WindEstimator`, `AccelWindEstimator`, `TiltWindEstimator`, `WindConsistencyMonitor` (all three fallbacks including M30 continuous unlatching), `RangeMemoryFilter`, and `UnifiedObsBuilder` to dependency-free C++20 (`cpp/include/forest_flight/estimator.hpp`, `cpp/src/estimator.cpp`, C API, and `forest_flight/native.py`) with zero dynamic allocation in the control loop.

## Track A: RangeMemoryFilter results

| Scenario (200 sealed forests/cell, seed `37,000,000`) | No Mem mean (range, sd) | Range Mem mean (range, sd) | Paired Delta (SE) | Better/Same/Worse | Sign-flip (/1024) |
|---|---|---|---|---|---|
| Clean, dense 0.80, wind 20% | 73.3% (64.0 to 80.5, sd 4.6) | 69.0% (58.0 to 75.5, sd 5.1) | -4.25 (1.41) | 1/1/8 | 16 |
| Centre 5 dead, sparse 0.15, calm | 71.5% (65.0 to 82.5, sd 6.1) | 72.7% (66.0 to 80.0, sd 4.8) | +1.15 (0.89) | 7/1/2 | 244 |
| Centre 5 dead, dense 0.50, wind 10% | 30.1% (22.5 to 44.5, sd 7.8) | 30.8% (23.0 to 39.0, sd 6.1) | +0.65 (1.21) | 7/0/3 | 638 |
| Left half dead, dense 0.50, wind 10% | 63.9% (43.5 to 88.0, sd 14.7) | 67.5% (49.5 to 83.5, sd 10.9) | +3.70 (3.29) | 6/1/3 | 300 |
| Right half dead, dense 0.50, wind 10% | 70.3% (49.0 to 88.0, sd 11.2) | 68.2% (44.5 to 87.5, sd 13.0) | -2.10 (1.50) | 4/0/6 | 226 |
| Left 5 blocked, sparse 0.15, wind 10% | 99.4% (99.0 to 100.0, sd 0.5) | 99.2% (98.0 to 100.0, sd 0.7) | -0.15 (0.29) | 3/2/5 | 744 |

- **Blocked-beam guard worked (A2 held):** `min_store_range=0.35 m` prevented memorizing `0.2 m` stuck beams, keeping `blocked_left5_sparse_w10` at `99.2%` vs `99.4%` (`-0.15`, SE `0.29`).
- **Clean dense-forest regression on sealed forests (A1 wrong):** Although clear-beam gating (`only_fill_clear=True`, `half_width_deg=2.5`) showed no regression on the 20-forest training calibration set, across 2,000 sealed flights at density `0.80` with `20%` wind it dropped `unified` by `-4.25` points (`69.0%` vs `73.3%`, SE `1.41`; worse in `8/10` runs, `16/1024` sign-flip). In cluttered forests, a `2.5 deg` half-width still projects nearby trunk edges into adjacent genuinely clear gaps, making narrow passages look narrower to a policy never trained with synthetic range fills.
- **No reliable dead-beam gain (A3 wrong):** `left_half` gained `+3.70` (SE `3.29`, within chance) while its mirror `right_half` moved `-2.10` (SE `1.50`; exploratory pooled half-fan average `+0.80`, SE `1.51`). Both `centre5` cells moved slightly positive (`+1.15` sparse calm, `+0.65` dense wind 10%) but remained within chance.

![Left: Track A zero-shot RangeMemoryFilter vs no-memory baseline across six scenarios. Right: Track B VIO drift, scale error, and mid-flight velocity dropouts on dense 0.80 forests in 20% wind.](docs/figures/m32_hardening.png)

## Track B: Correlated VIO drift, scale error, and dropouts

All 12 Track B cells flew on `density=0.80, wind=0.20, motor_lag=0.07, drag=0.25` without `RangeMemoryFilter`, compared against `clean_dense_w20` (`no_mem`, `73.3%`, `64.0` to `80.5`, sd `4.6`).

| Cell (dense `0.80`, wind `20%`) | SR mean (range, sd) | Delta vs Clean (SE) | Crash% | OOB% | Timeout% | Trip% | IsoP% | IsoR% | Unlat% |
|---|---|---|---|---|---|---|---|---|---|
| Clean VIO + `isolate_v2` monitor | 73.3% (64.0 to 80.5, sd 4.6) | +0.00 (0.00) | 26.2% | 0.1% | 0.5% | 0.0% | 0.0% | 0.0% | 0.0% |
| VIO drift `0.05` m/s/sqrt(s) | 72.2% (62.0 to 83.0, sd 6.0) | -1.10 (0.85) | 26.9% | 0.1% | 0.8% | | | | |
| VIO drift `0.10` m/s/sqrt(s) | 67.3% (62.0 to 78.0, sd 5.3) | -5.95 (1.55) | 31.2% | 0.1% | 1.2% | | | | |
| VIO drift `0.20` m/s/sqrt(s) | 50.4% (39.5 to 58.5, sd 5.5) | -22.90 (1.86) | 44.1% | 2.2% | 3.3% | | | | |
| VIO scale `+15%` | 77.1% (68.0 to 83.5, sd 4.5) | +3.80 (0.44) | 22.9% | 0.1% | 0.0% | | | | |
| VIO scale `-15%` | 56.7% (41.0 to 66.5, sd 7.0) | -16.60 (2.60) | 38.0% | 0.4% | 4.8% | | | | |
| VIO scale `+30%` | 78.1% (67.5 to 87.5, sd 6.7) | +4.80 (1.20) | 21.9% | 0.1% | 0.0% | | | | |
| VIO freeze `0.5 s` (no monitor) | 61.1% (52.0 to 71.0, sd 6.1) | -12.20 (1.31) | 38.6% | 0.1% | 0.2% | | | | |
| VIO freeze `0.5 s` (+ `isolate_v2`) | 59.6% (47.5 to 70.5, sd 6.8) | -13.65 (1.17) | 40.1% | 0.1% | 0.1% | 45.5% | 27.4% | 2.6% | 9.1% |
| VIO freeze `1.0 s` (+ `isolate_v2`) | 38.2% (29.0 to 51.5, sd 7.1) | -35.05 (1.82) | 54.5% | 7.2% | 0.1% | 72.8% | 40.6% | 7.3% | 15.8% |
| VIO zero `0.5 s` (no monitor) | 18.2% (13.5 to 22.0, sd 2.3) | -55.10 (1.68) | 80.3% | 0.5% | 1.0% | | | | |
| VIO zero `0.5 s` (+ `isolate_v2`) | 18.4% (15.0 to 25.5, sd 3.1) | -54.90 (1.30) | 81.2% | 0.5% | 0.0% | 87.2% | 62.3% | 0.1% | 49.6% |

- **Correlated drift boundary (B1 held):** Low drift (`0.05 m/s/sqrt(s)`) cost only `-1.10` points (SE `0.85`), moderate drift (`0.10`) cost `-5.95` (SE `1.55`), and harsh drift (`0.20`) dropped `-22.90` points (`50.4%`, SE `1.86`; worse in `10/10` runs).
- **Unpredicted scale-error asymmetry (B2 wrong):** `B2` predicted that `+/-15%` scale error would degrade flight by less than `15.0` points in both directions. Instead, `-15%` scale error dropped `unified` by `-16.60` points (`56.7%`, SE `2.60`, worse in `10/10` runs), while `+15%` scale error *improved* success by `+3.80` points (`77.1%`, SE `0.44`, better in `10/10` runs) and `+30%` improved it by `+4.80` points (`78.1%`, SE `1.20`, better in `9/10` runs). Exploratory contrast: `+15%` beat `-15%` by `+20.40` points (SE `2.69`, `10/0/0`). Likely mechanism (untested): over-reporting speed makes the policy fly slower relative to the `2.5 m/s` speed limit, buying reaction time in 4x-dense forests, whereas under-reporting speed lets it fly faster into obstacles.
- **Velocity dropout severity and monitor interaction (B3 wrong narrowly):** Zeroing velocity for `0.5 s` (`18.2%`, `80.3%` crashes) was `-42.90` points worse (SE `1.93`, `0/0/10`) than holding the last valid velocity (`61.1%`, `38.6%` crashes), confirming that holding last-known velocity on VIO loss is far safer than zeroing. With `isolate_v2` active, clean air had `0.0%` false trips (`73.3%`), both dropout modes isolated the healthy accelerometer (`primary`) far more often than the corrupted velocity channel (`27.4%` vs `2.6%` on `0.5 s` freeze; `62.3%` vs `0.1%` on `0.5 s` zero), and monitored scores stayed within `-1.45` / `+0.20` points of unmonitored scores. `B3` missed strictly because `0.5 s` freeze tripped `45.5%` of flights against the `> 50%` pre-registered bar (`1.0 s` freeze tripped `72.8%`, `0.5 s` zero tripped `87.2%`).

## Track C: C++20 unified stack port and laptop timing

All six new C++20 components (`WindEstimator`, `AccelWindEstimator`, `TiltWindEstimator`, `WindConsistencyMonitor` with M30 continuous unlatching, `RangeMemoryFilter`, and `UnifiedObsBuilder`) were implemented in `cpp/include/forest_flight/estimator.hpp` and `cpp/src/estimator.cpp` with zero dynamic allocation in the control loop, exposed through `cpp/include/forest_flight/c_api.h` and `forest_flight/native.py`, and compiled on Apple Silicon.

- **Differential equivalence (C1 held):** `14` of `14` tests in `tests/test_native.py` pass, verifying step-by-step equivalence (`1e-12` for double-precision estimators, monitor, and range memory; `1e-4` for float32 96-obs closed-loop flight using `unified_run_15000.bin`).
- **Planted-bug verification (C2 held):** `14` of `14` planted bugs in `scripts/planted_bugs.py` (8 existing + 6 new unified-stack bugs covering drag, smoothing, monitor unlatching, range memory TTL, and observation slicing) are caught by `tests/test_native.py`.
- **Single-thread laptop timing (C3 held):** Measured with `./cpp/build/ff_bench /tmp/unified_run_15000.bin` (`200,000` calls each, single thread, Apple Silicon MacBook Air; `unified_run_15000.bin` = `117,812` bytes, layers `(128, 96), (128, 128), (4, 128)`):

| Component (`ff_bench`, 200,000 calls, MacBook Air) | Rate | Mean (us) | p50 (us) | p99 (us) | Max (us) | p99 % of period |
|---|---|---|---|---|---|---|
| Gap pilot plan | 50 Hz | 2.02 | 1.92 | 4.21 | 88.50 | 0.02% |
| Gap pilot control | 500 Hz | 0.04 | 0.04 | 0.04 | 67.46 | 0.00% |
| Rate controller | 500 Hz | 0.02 | 0.00 | 0.04 | 71.12 | 0.00% |
| `RangeMemoryFilter` | 50 Hz | 8.50 | 7.79 | 16.25 | 159.00 | 0.08% |
| Wind estimators + monitor + 96-obs | 50 Hz | 0.09 | 0.08 | 0.17 | 56.00 | 0.00% |
| Policy inference (96 -> 128 -> 128 -> 4) | 50 Hz | 21.11 | 20.42 | 35.04 | 612.42 | 0.18% |
| **Full `unified` step (50 Hz)** | **50 Hz** | **27.26** | **26.08** | **44.17** | **924.67** | **0.22%** |

These are desktop laptop timings on an Apple Silicon MacBook Air, not microcontroller or real-time numbers.

## How the predictions did

| ID | Prediction | Verdict | Measured |
|---|---|---|---|
| A1 | Clean dense `0.80` wind `20%` within `-2.0` pp of `no_mem` | Wrong | -4.25 pp (SE 1.41; 69.0% vs 73.3%) |
| A2 | Blocked left 5 sparse `0.15` within `-2.0` pp of `no_mem` | Held | -0.15 pp (SE 0.29; 99.2% vs 99.4%) |
| A3 | Both `left_half` and `right_half` dense `0.50` gain `>= +3.0` pp | Wrong | left +3.70 (SE 3.29), right -2.10 (SE 1.50) |
| B1 | `drift 0.05` within `5.0` pp of clean and `drift 0.20` drops `>= 15.0` pp | Held | 0.05: -1.10 (SE 0.85), 0.20: -22.90 (SE 1.86) |
| B2 | Scale error `+/-15%` degrades by `< 15.0` pp relative to clean | Wrong | +15%: +3.80 (SE 0.44), -15%: -16.60 (SE 2.60) |
| B3 | Zero worse than freeze; monitor trips `>50%` on both, isolates primary > ref, within `3.0` pp | Wrong | zero vs freeze -42.90; freeze trips 45.5% (P:27.4% R:2.6%, delta -1.45); zero trips 87.2% (P:62.3% R:0.1%, delta +0.20) |
| C1 | All 6 C++20 unified components match Python (`1e-12` / `1e-4` closed-loop) | Held | 14/14 native differential tests pass |
| C2 | All 14 planted bugs caught (`scripts/planted_bugs.py`) | Held | 14 of 14 planted bugs caught |
| C3 | Single-thread `ff_bench` p99 for full 50 Hz unified step `< 1.0%` of `20,000 us` | Held | 44.17 us p99 (0.22% of 20 ms; laptop timing) |

Scorecard total: **5 of 9** predictions held (Track A: `1/3`, Track B: `1/3`, Track C: `3/3`).

## Checks on the numbers

`results/m32_hardening/results.jsonl` holds `240` distinct `(policy, cell)` rows (`10` Milestone 25 `unified` last snapshots x `24` cells), `200` sealed forests each from seed `37,000,000`, with `0` mismatched outcome sums. `results/m32_hardening/summary.md` (`sha256: b175daa98ca0`) was generated directly by `scripts/m32_hardening.py --analyze`, and `results/m32_hardening/posthoc.md` and `docs/figures/m32_hardening.png` were generated from the saved JSONL by `scripts/m32_hardening_posthoc.py`. `134` of `134` tests pass and `14` of `14` planted bugs are caught.

## Limits

- **Zero-shot filter mismatch:** `RangeMemoryFilter` was evaluated zero-shot on policies trained on raw instantaneous range beams; training with the filter in the loop or using a compact recurrent policy was not tested.
- **Synthetic VIO faults:** Drift, scale error, and `0.5 s`/`1.0 s` dropouts are chosen magnitudes, not replays of a real VIO flight log.
- **Desktop C++ timings:** All `ff_bench` figures are Apple Silicon laptop timings, not microcontroller or real-time OS measurements.
- **Same platform limits:** Linear drag only (`0.25 s^-1`), 21 forward beams (five-direction range deck model and hardware path remain on hold), simulation only.

## What can be claimed now

- The complete `unified` flight stack (all three wind estimators, `WindConsistencyMonitor` with M30 continuous unlatching, `RangeMemoryFilter`, and 96-float `UnifiedObsBuilder`) is ported to dependency-free C++20 with zero dynamic allocation in the control loop, matches Python step-by-step across `14/14` differential tests, catches `14/14` planted bugs, and runs in `27.26 us` mean / `44.17 us` p99 (`0.22%` of a `20 ms` step) single-threaded on an Apple Silicon MacBook Air (laptop timing only).
- Zero-shot `RangeMemoryFilter` does **not** solve dead range beams cleanly on `unified`: while it preserves blocked-beam tolerance (`99.2%` vs `99.4%`), it showed no consistent half-fan recovery (`left_half` `+3.70` SE `3.29`, `right_half` `-2.10` SE `1.50`) and regressed clean dense-forest flight by `-4.25` points (`69.0%` vs `73.3%`, SE `1.41`). It should stay off by default unless retrained or redesigned.
- Under realistic VIO degradation on sealed dense `0.80` windy forests, `unified` tolerates low correlated drift (`0.05 m/s/sqrt(s)`: `72.2%`, `-1.10`) but degrades sharply at `0.20` (`50.4%`, `-22.90`), exhibits a `20.4`-point scale-error asymmetry (`+15%` rises to `77.1%` while `-15%` falls to `56.7%`), and suffers far worse under a `0.5 s` velocity zero dropout (`18.2%`, `80.3%` crashes) than a `0.5 s` freeze (`61.1%`). During VIO dropouts, M30 `isolate_v2` avoids false trips in clean air (`0.0%`) and consistently isolates the healthy accelerometer rather than the corrupted velocity channel (`27.4%` vs `2.6%` on freeze; `62.3%` vs `0.1%` on zero) without hurting monitored flight (`-1.45` / `+0.20` pp).

## What cannot be claimed

- That `RangeMemoryFilter` solves dead range beams or is safe to enable unconditionally on `unified` (it regressed clean dense flight by `-4.25` points).
- That positive VIO scale error (`+15%` / `+30%`) is a validated navigation improvement: the gain is exploratory and likely reflects slower flight in dense forests rather than better perception.
- That Apple Silicon `ff_bench` timings represent microcontroller or real-time flight-controller latency.
