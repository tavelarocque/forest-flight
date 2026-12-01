# M30: Tightened three-way wind fault isolation with unlatching

_forest-flight walkthrough, milestone 30. Milestone 28's three-way tilt-equilibrium arbiter (`fallback="isolate"`, permanent latch) eliminated milestone 27's reference-fault collapse, but missed both pre-registered readouts because its 1.0 s warm-up delayed start-of-flight isolation and its 5-step confirmation window permanently wrong-latched on 23.9% of simultaneous dual-sensor faults. This milestone adds optional continuous unlatching (`isolate_unlatch_err=0.20`, `isolate_unlatch_steps=15`) and tightened confirmation (`isolate_warmup=25`, `isolate_steps=15`, `isolate_max_err=0.13`, `isolate_margin=0.12`) to `WindConsistencyMonitor`, with no retraining, and tests `isolate_v2` head-to-head against M28 `isolate_v1`, `blank`, `reference`, and unmonitored flight on 200 sealed forests per cell from seed 35,000,000 under linear drag (`0.25 s^-1`). Four of eight pre-registered predictions held (`J1`, `J3`, `J7`, `J8`). Readout 2 came out **yes**: dual-fault end-of-flight wrong-latching dropped from 27.7% (M28 v1) to 6.8% (M30 v2), with dual-fault score matching blanking (49.9% vs 50.2%, -0.3 SE 0.4; +1.20 SE 0.4 over M28 v1, better in 9 of 10 policies). Readout 1 came out strictly **no**: continuous unlatching also fired on 13.1% to 16.4% of single-sensor fault flights during dense-forest maneuvers, costing ~1.5 points against M28 v1 on `-imu` (63.9% vs 65.3%) and `-vel` (63.9% vs 65.5%) and leaving `J2`, `J4`, `J5`, and `J6` short of their bars._

## The question

Milestone 28 left two concrete weaknesses in `WindConsistencyMonitor(fallback="isolate")`:

- **Slow start-of-flight warm-up (`isolate_warmup=50`, 1.0 s):** on faults present from takeoff, the monitor spent ~0.95 s on `blank` before isolating, leaving ~13% to 15% of flights to crash before latching and missing the `+15`-point bars over blanking by 0.15 to 0.85 points.
- **Permanent dual-fault wrong-latching (23.9%):** a 5-step (0.10 s) confirmation window with `isolate_max_err=0.15` let maneuver-induced transients latch permanently onto a corrupted channel on nearly a quarter of simultaneous dual-sensor faults (`-imu` and reference `+0.30` bias).

Before any test flight, a tightened parameter set with continuous unlatching was calibrated on 40 training forests (`seeds 5000..5039`, density 0.80, wind 20%, drag `0.25 s^-1`, `run_15000_ck_20`): `isolate_warmup=25` (0.50 s), `isolate_steps=15` (0.30 s), `isolate_max_err=0.13`, `isolate_margin=0.12`, and `isolate_unlatch_err=0.20` for `isolate_unlatch_steps=15` (0.30 s). If an already-latched channel drifts more than `0.20` of weight away from `TiltWindEstimator` for 15 consecutive steps, the monitor unlatches back to `blank` and can re-isolate only if a channel later re-passes the full confirmation gate. Setting `isolate_unlatch_err=None` (the default) preserves milestone 28's permanent-latch behaviour unchanged.

This milestone asks two questions with no retraining:

1. Does tightened three-way isolation (`isolate_v2`) eliminate reference-fault collapse while clearing the primary-fault recovery bars at negligible normal-flight cost (J1 to J5)?
2. Does stricter confirmation plus continuous unlatching cut simultaneous dual-fault end-of-flight wrong-latching below 10% (and at least 10 points below M28 `isolate_v1`) while keeping dual-fault success within 3 points of blanking (J7)?

## What was flown

Nothing was trained. Two existing groups of ten policies flew 200 sealed forests per cell from seed 35,000,000 at density 0.80, 70 ms motor lag, and linear drag `0.25 s^-1`: `unified` (M25 last snapshot, 23 cells per policy = 230 cells, including head-to-head M28 `isolate_v1` cells on `flipped`, `ref flipped`, and `dual fault`) and `both_estimate` (M20 chosen snapshot, 5 continuity cells per policy = 50 cells), 280 cells total. Estimators were unchanged from milestone 28: `AccelWindEstimator(0.3, 0.2, 0.2)`, `WindEstimator(0.02, 0.2)`, and `TiltWindEstimator(0.07, 0.8)`.

## What each group did

### Primary group (`unified`, M25 last snapshot)

| Condition | Unmonitored | Blank | Ref | M28 v1 | M30 v2 | v2 - Blank (SE) | v2 End (P/R/B) |
|---|---|---|---|---|---|---|---|
| calm, imu | 85.5 | | | | 85.5 | | trips 0.0% |
| wind 20%, imu | 73.8 | | | | 73.8 | | trips 0.0% |
| wind 20%, flipped (`-imu`) | | 50.7 | 71.8 | 65.3 | 63.9 | +13.2 (1.7) | P:1% R:71% B:27% |
| wind 20%, large bias (`+0.30`) | | 50.0 | | | 65.0 | +14.9 (1.7) | P:1% R:74% B:25% |
| wind 20%, mid-flight flip (1.5 s) | | 57.8 | | | 67.0 | +9.2 (1.1) | P:0% R:67% B:23% |
| wind 20%, frozen (1.0 s) | 62.0 | | | | 62.8 | vs raw +0.7 (0.9) | P:1% R:23% B:50% |
| wind 20%, ref flipped (`-vel`) | | 51.0 | 23.9 | 65.5 | 63.9 | +12.8 (1.5) | P:70% R:2% B:28% |
| wind 20%, ref large bias (`+0.30`) | | | 40.8 | | 65.0 | vs ref +24.2 (2.2) | P:73% R:1% B:26% |
| wind 20%, dual fault (`-imu`, ref `+0.30`) | | 50.2 | | 48.7 | 49.9 | -0.3 (0.4) | P:6% R:1% B:92% |

### Continuity group (`both_estimate`, M20 chosen snapshot)

| Condition | Blank | Ref | M30 v2 | v2 Diff (SE) | v2 End (P/R/B) |
|---|---|---|---|---|---|
| wind 20%, flipped (`-imu`) | 43.7 | | 57.9 | vs blk +14.2 (1.8) | P:2% R:76% B:22% |
| wind 20%, ref flipped (`-vel`) | | 25.4 | 58.5 | vs ref +33.1 (1.7) | P:75% R:2% B:23% |
| wind 20%, dual fault (`-imu`, ref `+0.30`) | | | 42.6 | | P:6% R:1% B:92% |

Success in percent at density 0.80, mean over ten policies per group on 200 sealed forests per cell (seed 35,000,000), 70 ms motor lag, linear drag `0.25 s^-1`. End (P/R/B) reports end-of-flight status: latched on primary (P), latched on reference (R), or tripped and on blank (B). On dual fault, `unified` `isolate_v2` ever isolated on 17.1% of flights and unlatched on 11.0%, leaving 6.8% wrong-latched at end of flight; `both_estimate` ever isolated on 19.3% and unlatched on 13.1%, leaving 6.8% wrong-latched at end of flight.

Because density 0.80 is outside the training range, runs spread around the mean. Across the ten `unified` policies: normal 20% wind IMU ran from 68.5% to 80.0% (sd 3.9), flipped `v1` from 60.5% to 70.0% (sd 3.3) vs `v2` from 59.5% to 70.5% (sd 4.0), large bias `v2` from 57.5% to 72.0% (sd 4.0), mid-flight flip `v2` from 60.5% to 73.5% (sd 3.7), frozen `v2` from 56.5% to 71.5% (sd 4.8), reference-flipped `ref_fallback` from 17.0% to 31.5% (sd 5.3) vs `v1` from 59.5% to 71.5% (sd 3.6) and `v2` from 59.0% to 70.0% (sd 3.8), reference-bias `v2` from 59.0% to 71.5% (sd 4.0), and dual-fault `blank` from 41.0% to 56.5% (sd 5.4) vs `v1` from 41.0% to 57.0% (sd 4.7) and `v2` from 42.0% to 56.5% (sd 4.5).

![Left: unified success across primary, reference and dual faults comparing blank fallback, reference fallback, M28 isolate_v1, and M30 isolate_v2 against normal 20% wind IMU (73.8%). Right: head-to-head end-of-flight isolation outcomes and unlatch rates for M28 v1 vs M30 v2.](docs/figures/m30_wind_isolation_v2.png)

## Dual-fault fail-safe: problem solved (Readout 2: yes)

On simultaneous dual-sensor faults (`-imu` and reference `+0.30` bias), `isolate_v2` met every pre-registered requirement cleanly (`J7` held, `J8` held):

- **Wrong-latching cut by 20.9 points:** head-to-head on the same 2,000 sealed `unified` flights, M28 `isolate_v1` wrong-latched on 27.7% of flights (`17.6%` primary, `10.1%` reference, `71.0%` blank) with 0.0% unlatching. M30 `isolate_v2` cut initial wrong-latching to `17.1%` (`ever_isolated`) via the stricter confirmation gate, and continuous unlatching caught `11.0%` of flights, bringing end-of-flight wrong-latching down to `6.8%` (`5.6%` primary, `1.2%` reference, `91.8%` blank), well under the `<10%` bar.
- **Dual-fault success matches blanking:** `unified` scored `49.9%` against `50.2%` for `blank_fallback` (-0.30 SE 0.4; 5/1/4 across ten policies, 556 of 1,024 sign patterns). Paired head-to-head against M28 `isolate_v1` (`48.7%`), `isolate_v2` gained `+1.20` points (SE 0.4, better in 9 of 10 policies, 6 of 1,024 sign patterns).
- **Repeated on `both_estimate`:** end-of-flight dual wrong-latching was identically `6.8%` (`ever 19.3%`, `unlatched 13.1%`, `B:92%`), clearing `J8`.

## The trade-off on single-sensor faults (Readout 1: no)

Exploratory head-to-head timing and unlatch checks in `results/wind_isolation_v2/posthoc.md` expose the exact mechanism behind the single-sensor shortfall:

- **Zero false alarms in normal flight (`J1` held):** 0.0% trips and +0.00-point cost in calm air (85.5%) and 20% wind (73.8%) across 4,000 normal flights.
- **Reference collapse still eliminated (`J3` held, `J2` missed vs blank):** on `-vel`, `isolate_v2` beat `ref_fallback` by `+40.00` points (63.9% vs 23.9%, SE 1.8; 10/10 policies, 2 of 1,024), clearing the `>=40` bar, and beat `ref_fallback` on reference `+0.30` bias by `+24.25` points (65.0% vs 40.8%, SE 2.2; `J3` held). Against `blank_fallback` (51.0%), however, `v2` gained `+12.85` (SE 1.5), missing the `>=15` bar in `J2`.
- **Why `v2` trailed M28 `v1` by ~1.5 points on single faults:** head-to-head, `isolate_v2` scored `-1.45` (SE 0.8, 2/0/8) below `v1` on `-imu` (63.9% vs 65.3%) and `-1.55` (SE 0.6, 2/1/7) below `v1` on `-vel` (63.9% vs 65.5%). Two effects combined:
  1. **Confirmation length offset the shorter warm-up:** lowering `isolate_warmup` from 50 to 25 steps (-0.50 s) while raising `isolate_steps` from 5 to 15 steps (+0.20 s) and tightening `max_err`/`margin` left mean first-isolation time slightly *slower* than `v1` (`1.33 to 1.35 s` vs `1.30 s` in `v1`) and trimmed `ever_isolated` by ~3.5 to 4 points (`81.6%` vs `85.8%` on `-imu`, `83.1%` vs `86.5%` on `-vel`).
  2. **False unlatching on healthy sensors during dense-forest maneuvers:** `isolate_unlatch_err=0.20` (`15` steps) unlatched a *correctly* isolated healthy sensor on `13.1%` of `-imu` flights, `12.0%` of `+0.30` bias flights, `10.2%` of mid-flight flips, and `16.4%` of `-vel` flights, sending end-of-flight blank share from `13% to 14%` (v1) up to `25% to 28%` (v2). When the quadrotor executes aggressive obstacle-avoidance maneuvers in 0.80-density forest, the lagged tilt arbiter (`smoothing=0.8 s`) briefly diverges from even a healthy primary or reference estimator by more than `0.20` for 0.30 s.
- **Frozen sensors (`J6` wrong):** `isolate_v2` beat unmonitored frozen by `+0.70` (62.8% vs 62.0%, SE 0.9; 5/0/5, 548 of 1,024), missing the `>=2` bar because the stricter gate left `49.7%` of frozen flights on blank and isolated only `22.8%` to the reference (vs `42%` in M28).

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| J1: normal calm (<=1 pt, <2% trips) and 20% wind (<=1.5 pts, <5% trips) | Held | calm +0.00 (0.0) 0.0%, wind +0.00 (0.0) 0.0% |
| J2: ref flipped (-vel) v2 beats ref >=40 and blank >=15 pts | Wrong | vs ref +40.00 (1.8), vs blank +12.85 (1.5) |
| J3: ref large bias (+0.30) v2 beats ref >=15 pts | Held | vs ref +24.25 (2.2) |
| J4: flipped (-imu) v2 beats blank >=15 and within 6 of ref | Wrong | vs blank +13.15 (1.7), vs ref -7.90 (1.2) |
| J5: large bias (>=15 vs blank) and mid-flip (>=10 vs blank) | Wrong | bias +14.95 (1.7), mid-flip +9.25 (1.1) |
| J6: frozen (1.0 s) v2 beats unmonitored >=2 pts | Wrong | vs raw +0.70 (0.9) |
| J7: dual fault within 3 pts of blank, end wrong-latch <10%, and >=10 pts below v1 | Held | vs blank -0.30 (0.4), end wrong 6.8% vs v1 27.7% (drop +20.9) |
| J8: both_estimate flip >=12 vs blk, rflip >=30 vs ref, dual wrong <10% | Held | flip +14.20 (1.8), rflip +33.10 (1.7), dual wrong 6.8% |

Four of eight predictions held. Readout 1 (symmetric single-sensor fault isolation, J1 to J5) came out **no**. Readout 2 (dual-fault fail-safe `<10%` wrong-latch, J7) came out **yes**.

## Checks on the numbers

`results/wind_isolation_v2/results.jsonl` holds 280 distinct cells, 200 sealed forests each from seed 35,000,000, with every flight ending in exactly one of success, crash, out of bounds or timeout. Rebuilding `summary.md` with `scripts/wind_isolation_v2.py --analyze` matched the saved file byte for byte (`sha256: 46ea2519ce43`). Exploratory checks in `results/wind_isolation_v2/posthoc.md` were computed solely from the saved results file. 119 of 119 tests pass.

## Limits

- **Unlatching vs single-fault recovery trade-off.** `isolate_unlatch_err=0.20` (`15` steps) cleanly solves dual-fault wrong-latching (6.8% vs 27.7%), but unlatches correctly isolated healthy sensors on 10% to 16% of single-fault flights during agile dense-forest dodging, costing ~1.5 points relative to M28 `isolate_v1`.
- **Common-mode attitude or thrust faults.** `TiltWindEstimator` still shares body tilt (`obs[DOWN]`) and the thrust model with `AccelWindEstimator` and `WindEstimator`. Common-mode attitude or thrust faults remain untested.
- **Same platform limits.** Linear drag only (`0.25 s^-1`), exact policy velocity, ten policies per group, 21 forward beams, simulation only.

## What can be claimed now

- In simulation with linear aerodynamic drag (`0.25 s^-1`), adding tighter confirmation and continuous unlatching (`isolate_v2`) to `WindConsistencyMonitor(fallback="isolate")` solves milestone 28's dual-fault wrong-latching problem (Readout 2: **yes**): on `unified`, end-of-flight dual wrong-latching drops from 27.7% (M28 v1) to 6.8% (M30 v2; 6.8% on `both_estimate` as well), keeping dual-fault success on the blank floor (49.9%, 42.0% to 56.5% across ten runs, vs 50.2% blank; +1.20 SE 0.4 over M28 v1 in 9 of 10 policies) with 0.0% false trips in normal flight.
- That dual-fault safety carries a small, measured trade-off on single-sensor faults (Readout 1: **no**): continuous unlatching fires on 10% to 16% of single-fault flights during dense-forest maneuvers, costing ~1.5 points against M28 `isolate_v1` on `-imu` (63.9%, 59.5% to 70.5%, vs 65.3%) and `-vel` (63.9%, 59.0% to 70.0%, vs 65.5%), while still eliminating M27's reference-fault collapse (+40.0 over `ref_fallback` at 23.9% on `-vel`, +24.2 over 40.8% on reference bias).
- Users of `WindConsistencyMonitor` now have a clean operating choice: M28 `isolate_v1` (`isolate_unlatch_err=None`) for slightly higher single-fault recovery (~65.4% vs ~63.9%), or M30 `isolate_v2` (`isolate_unlatch_err=0.20`) for dual-fault fail-safe operation (<7% wrong-latching).

## What cannot be claimed

- That `isolate_v2` passed Readout 1 or beat M28 `isolate_v1` on single-sensor faults, that it eliminates the warm-up/confirmation delay on start-of-flight faults, that it guards against common-mode attitude or thrust faults, or anything about real flight hardware.

## Questions to be ready for

- **Why did `isolate_v2` unlatch 13% to 16% of healthy single-fault flights?** Because `TiltWindEstimator(smoothing=0.8)` assumes quasi-steady flight. During hard dodging maneuvers in 0.80-density forest, linear acceleration creates transient tilt-equilibrium residuals above `0.20` of weight for >0.30 s even when the latched sensor is healthy. A looser `isolate_unlatch_err` (e.g. `0.25` to `0.30`) or longer `isolate_unlatch_steps` would reduce false unlatching, at some risk of letting more dual faults stay latched. That is an untested trade-off.
- **Which isolation setting should be the default?** `isolate_unlatch_err=None` remains the default in `WindConsistencyMonitor` for backward compatibility with M28, while `isolate_v2` parameters are documented for dual-fault fail-safe deployments.
- **What is next?** Milestone 31: testing temporal memory (a range-reading history or recurrent policy) for dead range beams, after milestone 29 showed that a single-frame per-beam health flag on a feedforward MLP does not solve a true blind spot. The five-direction range deck model and hardware path remain on hold.
