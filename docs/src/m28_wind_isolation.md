# M28: Three-way fault isolation with a tilt-equilibrium wind arbiter

_forest-flight walkthrough, milestone 28. Milestone 27 showed that switching `WindConsistencyMonitor` to the velocity-differenced reference (`fallback="reference"`) recovers near-normal performance across primary accelerometer faults, but collapses to 18.9% when the reference itself is corrupted (`-vel`) because a two-sensor residual cannot tell which sensor failed. This milestone adds a third dissimilar wind cue (`TiltWindEstimator`, computed solely from body tilt, angular velocity, and modelled thrust, using neither the accelerometer nor the velocity sensor) and a `fallback="isolate"` mode to `WindConsistencyMonitor`, with no retraining, and tests `unified` (M25 last) and `both_estimate` (M20 chosen) on 200 sealed forests per cell from seed 33,000,000 under linear drag (`0.25 s^-1`). Five of eight pre-registered predictions held, and both pre-registered readouts came out strictly **no**. In substance, three-way isolation completely eliminated milestone 27's reference-fault collapse (64.6% vs 20.1% on `-vel`, +44.5 SE 2.1; 65.5% vs 42.0% on reference `+0.30` bias, +23.5 SE 2.8) with 0.0% false alarms in normal flight and 83% to 88% correct single-fault isolation, while keeping dual-fault score within 2.2 points of blanking (46.0% vs 48.1%). However, `isolate` narrowly missed two pre-registered `+15`-point bars against blanking (I2 at `+14.15`, I4 at `+14.85`) because of its 1.0 s arbiter warm-up window, and wrong-latched on 23.9% of dual-fault flights against a `<10%` bar (I7)._

## The question

Milestone 27 left a clear two-sensor trade-off in `WindConsistencyMonitor`:

- `fallback="blank"` is fail-safe against faults on *either* sensor, but caps recovery at the ~48% to 50% blank floor and costs points on frozen sensors.
- `fallback="reference"` recovers ~70% to 72% on primary accelerometer faults, but collapses to ~19% to 20% when the reference velocity channel is the one that fails.

Breaking that trade-off requires a third independent cue so a tripped monitor can vote on *which* sensor failed instead of blindly switching or blanking. In quasi-steady flight, a quadrotor in horizontal wind must tilt into the wind so its thrust vector cancels both gravity and external wind force: `-g * down - thrust_acc` equals the wind acceleration in the body frame when linear acceleration is zero. Because `TiltWindEstimator` smooths that tilt-equilibrium residual (`smoothing=0.8 s`) using only body tilt (`obs[DOWN]`), angular velocity (`obs[SPIN]`), and modelled thrust from past actions, it touches neither the accelerometer (`AccelWindEstimator`) nor the velocity sensor (`WindEstimator`).

This milestone asks two questions with no retraining:

1. Does three-way isolation (`fallback="isolate"`) eliminate milestone 27's reference-fault collapse while preserving strong primary-fault recovery at negligible normal-flight cost?
2. When *both* primary and reference sensors are corrupted at the same time (`-imu` and reference `+0.30` bias), does margin- and accuracy-gated isolation stay safely on the blank floor without latching onto either bad sensor?

## What was flown

Nothing was trained. Two additions were committed to `forest_flight/estimator.py` before any test flight:

- `TiltWindEstimator(motor_lag=0.07, smoothing=0.8)`: tracks modelled thrust through the same motor-lag filter as the other estimators and low-pass filters `-g * down - [0, 0, thrust_acc]` in the body frame, rotated across steps by `obs[SPIN]`, divided by `g`.
- `WindConsistencyMonitor(..., fallback="isolate", isolate_margin=0.10, isolate_max_err=0.15, isolate_steps=5, isolate_warmup=50)`: behaves identically to `"blank"` and `"reference"` until the primary-vs-reference residual trips (`threshold=0.15`, `trip_steps=5`, `warmup_steps=10`, `latch=True`). Once tripped, it immediately outputs `0.0` (blank) as a safe default. Once `step >= isolate_warmup` (1.0 s at 50 Hz) and an `arbiter` estimate is supplied, it compares `err_p = ||primary - arbiter||` and `err_r = ||reference - arbiter||`. If one sensor beats the other by at least `0.10` of weight *and* stays within `0.15` of the arbiter for 5 consecutive steps (0.10 s), the monitor latches permanently onto that winning sensor; otherwise it remains on blank.

Two existing groups of ten policies flew 200 sealed forests per cell from seed 33,000,000 at density 0.80, 70 ms motor lag, and linear drag `0.25 s^-1`: `unified` (M25 last snapshot, 20 cells per policy = 200 cells) and `both_estimate` (M20 chosen snapshot, 6 continuity cells per policy = 60 cells), 260 cells total. Primary estimator: `AccelWindEstimator(0.3, 0.2, 0.2)`. Reference estimator: `WindEstimator(0.02, 0.2)`. Arbiter: `TiltWindEstimator(0.07, 0.8)`.

## What each group did

### Primary group (`unified`, M25 last snapshot)

| Condition | Unmonitored | Blank fallback | Ref fallback | Isolate | Iso - Blank (SE) | Isolation (P/R/B) |
|---|---|---|---|---|---|---|
| calm, imu | 86.0 | | | 86.0 | | trips 0.0% |
| wind 20%, imu | 73.2 | | | 73.2 | | trips 0.0% |
| wind 20%, flipped (`-imu`) | | 49.3 | 69.3 | 64.2 | +14.8 (1.7) | P:2% R:83% B:15% |
| wind 20%, large bias (`+0.30`) | | 47.7 | | 65.7 | +17.9 (1.7) | P:1% R:86% B:13% |
| wind 20%, mid-flight flip (1.5 s) | | 55.0 | | 68.8 | +13.8 (1.9) | P:1% R:86% B:2% |
| wind 20%, frozen (1.0 s) | 60.4 | | | 64.1 | vs raw +3.7 (0.9) | P:12% R:42% B:20% |
| wind 20%, ref flipped (`-vel`) | | 50.5 | 20.1 | 64.6 | +14.2 (2.0) | P:84% R:3% B:13% |
| wind 20%, ref large bias (`+0.30`) | | | 42.0 | 65.5 | vs ref +23.5 (2.8) | P:85% R:2% B:13% |
| wind 20%, dual fault (`-imu`, ref `+0.30`) | | 48.1 | | 46.0 | -2.2 (0.5) | P:14% R:10% B:74% |

### Continuity group (`both_estimate`, M20 chosen snapshot)

| Condition | Blank fallback | Ref fallback | Isolate | Iso - Blank (SE) | Isolation (P/R/B) |
|---|---|---|---|---|---|
| wind 20%, flipped (`-imu`) | 44.1 | | 58.1 | +14.0 (1.4) | P:2% R:87% B:11% |
| wind 20%, ref flipped (`-vel`) | 44.0 | 24.5 | 58.3 | +14.3 (1.5) | P:88% R:3% B:8% |
| wind 20%, dual fault (`-imu`, ref `+0.30`) | | | 41.7 | | P:14% R:11% B:74% |

Success in percent at density 0.80, mean over ten policies per group on 200 sealed forests per cell (seed 33,000,000), 70 ms motor lag, linear drag `0.25 s^-1`. Isolation columns show the share of all flights that latched onto primary (P), latched onto reference (R), or tripped and stayed on blank (B).

Because density 0.80 is outside the training range, runs spread around the mean. Across the ten `unified` policies: normal 20% wind IMU ran from 65.0% to 81.5% (sd 5.0), flipped `isolate` from 60.5% to 68.5% (sd 3.0), large bias `isolate` from 55.0% to 73.0% (sd 5.0), mid-flight flip `isolate` from 63.0% to 75.5% (sd 4.5), frozen `isolate` from 57.5% to 74.5% (sd 5.0), reference-flipped `ref_fallback` from 15.5% to 27.0% (sd 4.0) vs `isolate` from 60.0% to 72.5% (sd 3.6), reference-bias `ref_fallback` from 33.5% to 47.5% (sd 5.9) vs `isolate` from 60.5% to 74.0% (sd 3.7), and dual-fault `blank_fallback` from 39.5% to 54.0% (sd 4.1) vs `isolate` from 38.0% to 51.5% (sd 3.9).

![Left: unified across primary, reference and dual faults comparing blank fallback, reference fallback, and three-way isolate against normal 20% wind IMU (73.2%). Right: arbiter isolation outcome shares (kept primary, kept reference, stayed blank, or no trip).](docs/figures/m28_wind_isolation.png)

## Single-sensor faults: reference collapse eliminated, narrow misses on two bars

Across every single-sensor fault, `isolate` improved 10 of 10 `unified` policies over the corresponding failure mode (2 of 1,024 sign patterns each; 9 of 10 on frozen, 4 of 1,024):

- **Zero false alarms in normal flight (I1 held):** 0.0% trips and +0.00-point cost in both calm air (86.0%) and 20% wind (73.2%) across 4,000 normal flights.
- **Reference faults eliminated (I2 wrong by 0.85 pts, I3 held):** On a sign-flipped reference (`-vel`), `ref_fallback` collapsed to 20.1% (79.1% crashes), whereas `isolate` kept the healthy primary accelerometer on 84.1% of flights and reached 64.6% (+44.55 over `ref_fallback`, SE 2.1; +14.15 over `blank_fallback` at 50.5%, SE 2.0). On reference `+0.30` bias, `isolate` kept the primary on 84.6% of flights and jumped from 42.0% to 65.5% (+23.50, SE 2.8; I3 held).
- **Primary faults recovered (I4 wrong by 0.15 pts, I5 and I6 held):** On sign-flipped primary (`-imu`), `isolate` switched to the healthy reference on 83.0% of flights and scored 64.2% (+14.85 over blank at 49.3%, SE 1.7; -5.20 vs `ref_fallback` at 69.3%, SE 1.1). On large bias (`+0.30`), `isolate` reached 65.7% (+17.95 vs blank, SE 1.7; R:85.9%). On mid-flight flip (1.5 s), it reached 68.8% (+13.75 vs blank, SE 1.9; R:86.2%). On frozen sensor (1.0 s), it beat unmonitored frozen by +3.70 points (64.1% vs 60.4%, SE 0.9; I6 held).
- **Continuity on `both_estimate` (I8 held):** All three continuity bars cleared: flipped `+14.00` vs blank (58.1% vs 44.1%, R:87%), reference flipped `+33.80` vs ref (58.3% vs 24.5%) and `+14.35` vs blank (44.0%, P:88%).

Exploratory timing checks in `results/wind_isolation/posthoc.md` show exactly why I2 (`+14.15`) and I4 (`+14.85`) missed their `+15`-point bars against blanking and why `isolate` trailed `ref_fallback` by 5.2 points on start-of-flight faults:

- On start-of-flight faults (`flipped`, `large bias`, `ref flipped`, `ref bias`), the monitor trips at `0.30 to 0.33 s` and immediately drops to `blank`, then waits until `isolate_warmup=50` (1.0 s) plus 5 confirmation steps, isolating at a mean time of `1.23 to 1.29 s`. Spending nearly a full second on `blank` during early launch in dense forest lets ~13% to 15% of flights crash before isolation ever latches (which shows up directly in the `B:13% to 15%` column).
- By contrast, on `mid-flight flip (1.5 s)`, the vehicle is already past the 1.0 s warm-up when the fault starts. The monitor trips at `1.62 s` and isolates at `1.80 s` (only a 0.18 s delay), leaving just `2.0%` blank and scoring `68.8%`, almost identical to milestone 27's `69.5%`.
- In addition, `blank_fallback` happened to score 49.3% to 50.5% on seed 33,000,000 vs 47.0% to 47.2% on seed 32,000,000, tightening the headroom for a `+15`-point margin.

Because I2 and I4 missed their `+15` bars by 0.85 and 0.15 points, Readout 1 (requiring all of I1 to I5) is strictly **no**.

## Dual-sensor fault: score held, wrong-latch bar missed

When both sensors were corrupted simultaneously (`-imu` on primary and `+0.30` random-direction bias on reference), `isolate` tripped on 98.4% of flights at `0.35 s` and stayed safely on `blank` for `74.5%` of flights (scoring 46.0% against 48.1% for `blank_fallback`, -2.20 SE 0.5, clearing the within-3-points score bar).

However, `isolate` wrong-latched on `23.9%` of flights (`14.2%` primary, `9.8%` reference, mean isolate time `2.07 s`), well above the pre-registered `<10%` wrong-latch bar. The same `24%` to `25%` wrong-latch rate appeared on `both_estimate` (P:14%, R:11%, B:74%). Because the `+0.30` bias on the reference has a random horizontal direction on each flight, and the smoothed tilt arbiter (`smoothing=0.8 s`) lags during agile dodging maneuvers, one of the two corrupted estimates occasionally drifts within `isolate_max_err=0.15` of the arbiter for 5 consecutive steps (0.10 s) while the other is more than `0.10` farther away. Once latched, that bad sensor stays locked for the rest of the flight. Because the wrong-latch bar missed, I7 is **Wrong** and Readout 2 is strictly **no**.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| I1: normal calm (<=1 pt, <2% trips) and 20% wind (<=1.5 pts, <5% trips) | Held | calm +0.00 (0.0) 0.0%, wind +0.00 (0.0) 0.0% |
| I2: ref flipped (-vel) isolate beats ref >=40 and blank >=15 pts | Wrong | vs ref +44.55 (2.1), vs blank +14.15 (2.0) |
| I3: ref large bias (+0.30) isolate beats ref >=15 pts | Held | vs ref +23.50 (2.8) |
| I4: flipped (-imu) isolate beats blank >=15 and within 6 of ref | Wrong | vs blank +14.85 (1.7), vs ref -5.20 (1.1) |
| I5: large bias (>=15 vs blank) and mid-flip (>=10 vs blank) | Held | bias +17.95 (1.7), mid-flip +13.75 (1.9) |
| I6: frozen (1.0 s) isolate beats unmonitored >=2 pts | Held | vs raw +3.70 (0.9) |
| I7: dual fault within 3 pts of blank and wrong-latch <10% | Wrong | vs blank -2.20 (0.5), wrong-latch 23.9% |
| I8: both_estimate flipped >=12 vs blank; ref flipped >=30 vs ref and >=12 vs blank | Held | flip +14.00 (1.4), rflip vs ref +33.80 (1.8) vs blk +14.35 (1.5) |

Five of eight predictions held. Both pre-registered readouts came out **no**.

## Checks on the numbers

`results/wind_isolation/results.jsonl` holds 260 distinct cells, 200 sealed forests each from seed 33,000,000, with every flight ending in exactly one of success, crash, out of bounds or timeout. Rebuilding `summary.md` with `scripts/wind_isolation.py --analyze` matched the saved file byte for byte (`sha256: 14b5c0a264e1`). Exploratory checks in `results/wind_isolation/posthoc.md` were computed solely from the saved results file. 112 of 112 tests pass.

## Limits

- **Warm-up delay on start-of-flight faults.** Holding `blank` until 1.0 s (`isolate_warmup=50`) protects against early launch transients in the tilt arbiter, but costs ~5 points on faults present from takeoff compared with immediate reference switching.
- **Dual-fault wrong-latching.** A 5-step (0.10 s) confirmation window with `isolate_max_err=0.15` latches onto a corrupted channel on 23.9% of dual-fault flights when transient maneuvers bring one bad channel close to the lagged tilt arbiter.
- **Common-mode attitude or thrust faults.** `TiltWindEstimator` shares body tilt (`obs[DOWN]`) and the thrust model with `AccelWindEstimator` and `WindEstimator`. Faults that corrupt attitude estimation or motor thrust (such as a damaged propeller or IMU pitch bias) affect all three channels together and remain untested.
- **Same platform limits.** Linear drag only (`0.25 s^-1`), exact policy velocity, ten policies per group, 21 forward beams, simulation only.

## What can be claimed now

- In simulation with linear aerodynamic drag (`0.25 s^-1`), three-way fault isolation using `TiltWindEstimator(smoothing=0.8)` eliminates milestone 27's reference-fault collapse with 0.0% false trips in normal flight: on `unified`, reference-flipped (`-vel`) jumps from 20.1% (15.5% to 27.0% across ten runs) to 64.6% (60.0% to 72.5%; +44.5, SE 2.1), and reference `+0.30` bias jumps from 42.0% (33.5% to 47.5%) to 65.5% (60.5% to 74.0%; +23.5, SE 2.8), while primary faults recover to 64.1% to 68.8% (14 to 18 points above blanking).
- Both pre-registered readouts came out **no** under the bars written before the run: start-of-flight isolation missed the `+15`-point bar over blanking by 0.85 points on `-vel` and 0.15 points on `-imu` because of the 1.0 s warm-up delay, and dual-fault wrong-latching reached 23.9% against a `<10%` bar (though dual-fault success stayed at 46.0% vs 48.1% blank).

## What cannot be claimed

- That three-way isolation passed its pre-registered readouts, that it prevents wrong-latching under simultaneous dual-sensor faults (`23.9%` wrong-latch rate), that it guards against common-mode attitude or thrust faults, or anything about real flight hardware.

## Questions to be ready for

- **Why did `isolate` score 64.2% on `-imu` when `ref_fallback` scored 69.3%?** Because `isolate_warmup=50` holds the monitor on `blank` for the first 1.0 s (mean isolation time 1.27 s), whereas `ref_fallback` switches at 0.33 s. On `mid-flight flip (1.5 s)`, where warm-up is already complete, `isolate` switches in 0.18 s and scores 68.8%.
- **How could dual-fault wrong-latching (23.9%) be reduced without hurting single-fault recovery?** Requiring a longer confirmation window (`isolate_steps` e.g. 15 to 25 steps instead of 5) or allowing un-latching back to blank if the latched channel later diverges from the arbiter would reject brief maneuver-induced agreements, at the cost of slightly slower isolation. That is an untested hypothesis for a future milestone.
- **What is next?** Either tightening the isolation warm-up and dual-fault gating (re-testing on a fresh sealed seed), or shifting to dead range beams with a per-beam health flag. The five-direction range deck model and hardware path remain on hold.
