# M27: Reference-switching fallback for the wind consistency monitor

_forest-flight walkthrough, milestone 27. Milestone 24 showed that `WindConsistencyMonitor` catches actively wrong accelerometer wind estimates with zero false alarms in normal flight, but blanking the wind input to `0.0` on trip capped recovery at the blank floor (41% to 48%) and cost 5.6 points on frozen sensors. This milestone adds a `fallback="reference"` mode to `WindConsistencyMonitor` that switches the policy's wind input to the live velocity-differenced `WindEstimator` once tripped, with no retraining, and tests `unified` (M25 last) and `both_estimate` (M20 chosen) on 200 sealed forests per cell from seed 32,000,000 under linear drag (`0.25 s^-1`). All eight pre-registered predictions held, and both readouts came out yes. Switching to the reference recovered near-normal performance across every primary accelerometer fault (70.5% sign-flipped, 71.8% large bias, 69.5% mid-flight flip, 68.2% frozen, against 72.8% normal IMU) with 0.0% false alarms in normal flight, removing both the blank-floor ceiling and the frozen-sensor trade-off. At the same time, when the reference sensor itself was sign-flipped (`-vel`), reference switching collapsed to 18.9% against 47.2% for blanking (-28.4, SE 2.3), exposing the core fault-isolation limit of a two-sensor consistency check._

## The question

Milestone 24's `WindConsistencyMonitor` detected actively wrong primary accelerometer wind estimates (`-imu`, `+0.30` bias, mid-flight flip) cleanly with 0.0% false trips in normal flight, but blanking the wind input to `0.0` on trip left three problems:

1. Recovery under sign-flipped wind (`-imu`) was capped at the whole-flight blank floor (41.2% for `both_estimate` in milestone 24; 48.0% for `unified` in milestone 25), over 20 points below normal IMU flight.
2. Under a large constant bias (`+0.30` of weight), unmonitored `both_estimate` was already near the blank floor (43.0%), so blanking yielded -2.3 points and missed M5.
3. Under a frozen sensor (at 1.0 s), blanking discarded useful mean-wind direction and cost 5.6 points (55.5% to 50.0%).

Because the monitor already computes a live, dissimilar velocity-differenced wind estimate (`WindEstimator`) at every control step, this milestone asks two questions with no retraining:

1. Does switching the policy's wind input to that live reference estimate (`fallback="reference"`) recover near-normal performance across primary accelerometer faults while eliminating the frozen-sensor trade-off?
2. What happens when the *reference* sensor is the one that fails (`-vel`) while the accelerometer is healthy, given that a two-sensor consistency monitor only sees disagreement and cannot isolate which sensor is wrong?

## What was flown

Nothing was trained. `WindConsistencyMonitor` in `forest_flight/estimator.py` gained `fallback: str = "blank"` (`"blank"` or `"reference"`), keeping default `"blank"` bit-for-bit unchanged. With `"reference"`, once tripped (`threshold=0.15`, `trip_steps=5`, `warmup_steps=10`, `latch=True`), `check` returns a copy of the live `reference` estimate on that step and every subsequent latched step.

Two existing groups of ten policies flew 200 sealed forests per cell from seed 32,000,000 at density 0.80, 70 ms motor lag, and linear drag `0.25 s^-1`: `unified` (M25 last snapshot, 18 cells per policy = 180 cells) and `both_estimate` (M20 chosen snapshot, 8 continuity cells per policy = 80 cells), 260 cells total. Primary estimator: `AccelWindEstimator(0.3, 0.2, 0.2)`. Default reference estimator: `WindEstimator(velocity_noise=0.02, smoothing=0.2)`, plus a degraded-reference stress cell (`velocity_noise=0.05`) and a reference-fault cell (`-vel`).

## What each group did

### Primary group (`unified`, M25 last snapshot)

| Condition | Unmonitored | Blank fallback | Ref fallback | Ref - Blank (SE) | Ref trip rate (%) |
|---|---|---|---|---|---|
| calm, imu | 85.0 | | 85.0 | | 0.0 |
| wind 20%, imu | 72.8 | | 72.8 | | 0.0 |
| wind 20%, flipped (`-imu`) | 18.8 | 47.0 | 70.5 | +23.5 (2.2) | 99.7 |
| wind 20%, large bias (`+0.30`) | 44.6 | 46.0 | 71.8 | +25.8 (2.4) | 100.0 |
| wind 20%, mid-flight flip (1.5 s) | | 53.3 | 69.5 | +16.2 (2.0) | 87.6 |
| wind 20%, frozen (1.0 s) | 59.1 | 56.8 | 68.2 | +11.5 (1.0) | 72.8 |
| wind 20%, flipped, noisy ref 0.05 | 18.8 | 47.0 | 69.7 | +22.6 (1.9) | 99.7 |
| wind 20%, ref flipped (`-vel`) | 72.8 | 47.2 | 18.9 | -28.4 (2.3) | 99.8 |

### Continuity group (`both_estimate`, M20 chosen snapshot)

| Condition | Unmonitored | Blank fallback | Ref fallback | Ref - Blank (SE) | Ref trip rate (%) |
|---|---|---|---|---|---|
| wind 20%, imu | 61.5 | | | | |
| wind 20%, flipped (`-imu`) | | 41.8 | 60.5 | +18.6 (2.0) | 100.0 |
| wind 20%, large bias (`+0.30`) | 42.8 | 39.6 | 61.1 | +21.6 (1.5) | 100.0 |
| wind 20%, frozen (1.0 s) | 54.1 | | 58.8 | | 76.7 |

Success in percent at density 0.80, mean over ten policies per group on 200 sealed forests per cell (seed 32,000,000), 70 ms motor lag, linear drag `0.25 s^-1`.

Because density 0.80 is outside the training range, runs spread around the mean. Across the ten `unified` policies: normal 20% wind IMU ran from 66.0% to 77.5% (sd 3.9), flipped `blank_fallback` from 34.5% to 55.0% (sd 6.2), flipped `ref_fallback` from 63.5% to 76.0% (sd 4.6), large bias `ref_fallback` from 63.5% to 79.5% (sd 5.4), mid-flight flip `ref_fallback` from 61.5% to 76.5% (sd 5.1), frozen `ref_fallback` from 60.0% to 73.5% (sd 5.0), flipped with `0.05 m/s` noisy reference from 61.0% to 74.5% (sd 4.2), reference-flipped `blank_fallback` from 27.5% to 58.5% (sd 8.6), and reference-flipped `ref_fallback` from 13.5% to 24.5% (sd 3.3).

![Left: unified across primary accelerometer faults comparing unmonitored, blank fallback (M24), and reference fallback (M27) against normal 20% wind IMU (72.8%). Right: unified reference-fault collapse (-vel) next to both_estimate continuity.](docs/figures/m27_wind_fallback.png)

## Primary accelerometer faults: near-full recovery

Switching to the velocity-differenced reference removed every limitation of blanking on primary accelerometer faults, improving 10 of 10 `unified` policies in every fault cell (2 of 1,024 sign patterns each):

- **Zero false alarms in normal flight (S1):** 0.0% trips and +0.00-point cost in both calm air (85.0%) and 20% wind (72.8%) across 4,000 normal flights.
- **Sign-flipped primary (`-imu`, S2):** `ref_fallback` tripped in 99.7% of flights (mean trip time 0.32 s) and lifted `unified` from 18.8% unmonitored and 47.0% blank to 70.5% (+23.5 over blank, SE 2.2), within 2.3 points (SE 1.0) of normal 20% wind IMU (72.8%). Crash share fell from 80.3% unmonitored and 53.0% blank to 29.1% (normal IMU: 26.8%).
- **Large constant bias (`+0.30`, S3):** Where blanking was stuck near unmonitored performance (46.0% vs 44.6%), `ref_fallback` tripped 100.0% of flights at 0.30 s and jumped to 71.8% (+27.15 over unmonitored, SE 3.3; +25.80 over blank, SE 2.4).
- **Mid-flight flip (1.5 s, S4) and frozen sensor (1.0 s, S5):** `ref_fallback` beat blanking by +16.20 points (SE 2.0: 69.5% vs 53.3%) on mid-flight flips, and turned milestone 24's frozen-sensor penalty into a +9.10-point gain over unmonitored frozen (SE 1.1: 68.2% vs 59.1%) and +11.45 over blanking (SE 1.0: 68.2% vs 56.8%).
- **Degraded reference (`0.05 m/s` velocity noise, S6) and M24 continuity (S8):** Increasing the reference estimator's velocity noise from `0.02` to `0.05 m/s` cost only 0.8 points (SE 0.7: 69.7% vs 70.5%; 300 of 1,024 sign patterns), still +22.65 points (SE 1.9) above blanking. On `both_estimate`, `ref_fallback` beat blanking by +18.65 points on sign-flipped wind (60.5% vs 41.8%, normal IMU 61.5%) and +21.55 points on large bias (61.1% vs 39.6%), and beat unmonitored frozen by +4.6 points (58.8% vs 54.1%, 9 of 10 policies).

All five parts of Readout 1 held (S1 to S5), so Readout 1 says **yes**.

## The honest trade-off: when the reference fails

A two-sensor consistency monitor sees only `|primary - reference| > 0.15`; it cannot tell which of the two sensors failed. When the reference `WindEstimator` was sign-flipped (`-vel`) while the primary accelerometer stayed healthy, the monitor tripped on 99.8% of flights at 0.32 s. `blank_fallback` failed safe to the blank floor at 47.2% (52.8% crashes), whereas `ref_fallback` switched directly onto the corrupted reference and collapsed to 18.9% (80.6% crashes; -28.35 vs blank, SE 2.3; worse in 10 of 10 policies, 2 of 1,024 sign patterns). S7 held and Readout 2 says **yes**.

This frames a clean architectural rule: `fallback="blank"` is fail-safe against faults on *either* sensor (bounded below by the ~47% blank floor), while `fallback="reference"` recovers ~70% to 72% on primary faults at the cost of collapsing to ~19% if the reference is the faulty channel. Getting both requires fault isolation (a third independent check or single-sensor plausibility test) rather than blind switching.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| S1: normal calm (<=1 pt, <2% trips) and 20% wind (<=1.5 pts, <5% trips) | Held | calm +0.00 (0.0) 0.0%, wind +0.00 (0.0) 0.0% |
| S2: flipped ref beats blank >=15 pts and within 5 pts of normal IMU | Held | vs blank +23.50 (2.2), vs normal -2.30 (1.0) |
| S3: large bias (+0.30) ref beats unmonitored >=15 and blank >=15 pts | Held | vs raw +27.15 (3.3), vs blank +25.80 (2.4) |
| S4: mid-flight flip (1.5 s) ref beats blank >=10 pts | Held | +16.20 (2.0) |
| S5: frozen (1.0 s) ref beats blank >=8 pts and unmonitored >=2 pts | Held | vs blank +11.45 (1.0), vs raw +9.10 (1.1) |
| S6: flipped with noisy ref (0.05 m/s) beats blank >=12 pts | Held | +22.65 (1.9) |
| S7: reference flipped (-vel) loses >=15 pts vs blank | Held | -28.35 (2.3) |
| S8: both_estimate ref beats blank >=15 pts on flipped and large bias | Held | flipped +18.65 (2.0), bias +21.55 (1.5) |

All eight predictions held. Both readouts came out **yes**.

## Checks on the numbers

`results/wind_fallback/results.jsonl` holds 260 distinct cells, 200 sealed forests each from seed 32,000,000, with every flight ending in exactly one of success, crash, out of bounds or timeout. Rebuilding `summary.md` with `scripts/wind_fallback.py --analyze` matched the saved file byte for byte (`sha256: 8abef8c72b2d`). Exploratory checks in `results/wind_fallback/posthoc.md` were computed solely from the saved results file. 108 of 108 tests pass.

## Limits

- **No fault isolation.** A two-sensor consistency check cannot distinguish primary faults from reference faults, as S7 demonstrates directly.
- **Exact policy velocity.** Only the reference `WindEstimator` saw `0.02` or `0.05 m/s` velocity noise here; the policy's own velocity observation stayed exact (noisy policy velocity was tested separately in milestone 26).
- **Common-mode faults.** Faults that corrupt both estimators together (such as thrust-model or tilt errors) remain untested.
- **Same platform limits.** Linear drag only (`0.25 s^-1`), ten policies per group, 21 forward beams, simulation only.

## What can be claimed now

- In simulation with linear aerodynamic drag (`0.25 s^-1`), switching `WindConsistencyMonitor` to the live velocity-differenced reference (`fallback="reference"`) recovers near-normal `unified` performance across primary accelerometer faults with 0.0% false alarms in normal flight: 70.5% sign-flipped (63.5% to 76.0% across ten runs; +23.5 over blank), 71.8% large bias (63.5% to 79.5%; +25.8 over blank), 69.5% mid-flight flip (61.5% to 76.5%), and 68.2% frozen (60.0% to 73.5%; +9.1 over unmonitored frozen, eliminating milestone 24's frozen-sensor penalty).
- Blindly switching to an unverified reference is not fail-safe: when the reference itself is sign-flipped (`-vel`), `fallback="reference"` collapses to 18.9% (13.5% to 24.5%) against 47.2% (27.5% to 58.5%) for `fallback="blank"`.

## What cannot be claimed

- That two-sensor reference switching is safe against arbitrary sensor faults without fault isolation, or anything about real flight hardware.

## Questions to be ready for

- **Why choose between `blank` and `reference` when you could isolate which sensor failed?** With two sensors, you can detect disagreement (`|primary - reference| > threshold`) but you cannot vote. Isolating the faulty sensor requires either a third independent source (for example, an airspeed sensor or barometer/optical-flow cross-check) or single-sensor plausibility checks (such as stuck-value detection for frozen sensors or physical magnitude/rate limits).
- **Does noisy velocity (`0.05 m/s`) break the velocity-differenced fallback?** Not at `0.05 m/s`: `unified` scored 69.7% (61.0% to 74.5%) vs 70.5% at `0.02 m/s` (-0.8, SE 0.7). Stronger velocity errors or correlated VIO drift on the reference remain untested.
- **What is next?** Fault isolation (detecting frozen/out-of-range channels or adding a third check before switching), or dead range beams with a health flag. The five-direction range deck model and hardware path remain on hold.
