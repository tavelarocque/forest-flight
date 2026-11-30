# M25: Unified recipe (linear LR decay, both inputs, and linear drag)

_forest-flight walkthrough, milestone 25. Milestones 13 to 24 established four separate improvements that had not yet been trained together: blocked-beam and wide-lag training, a 160 ms velocity history plus a clean wind input with one flight in five blank, linear aerodynamic drag (`0.25 s^-1`) with a noisy body-frame accelerometer estimator, and linear learning-rate decay (`3e-4` to `0` over 5.2 million steps). This milestone trains ten new runs (`unified`, seeds 15000 to 15900) combining all four ingredients and evaluates them on sealed forests (seed 30,000,000) beside `both_estimate`, `both_truth` and `history`. All eight pre-registered predictions held and both readouts came out yes. Shipping the final snapshot directly, with no checkpoint selection, completes 85.3% of dense-forest flights in calm air (81.0% to 91.0% across ten runs), 80.8% in a 10% wind, 72.0% in a 20% wind (62.0% to 80.0%), and 77.3% at 110 ms of motor lag, while preserving blank-input fallback (48.0%) and compatibility with `WindConsistencyMonitor` (47.0% on sign-flipped wind, 99.8% trips)._

## The question

By milestone 24, the project's best ingredients lived in different policies. `both_estimate` and `both_truth` (milestone 20) had the 160 ms velocity history and wind input, but trained for 2.6 million steps with a constant learning rate and no air drag. `linear_lr` (milestone 23) showed that linearly decaying the PPO learning rate from `3e-4` to `0` over 5.2 million steps removed the need for checkpoint selection, but trained without a velocity history, wind input or air drag.

This milestone puts everything together in one recipe (`unified`): blocked-edge beams, motor lag drawn between 30 and 130 ms, 8 past commands, wind 0 to 15%, 8 past velocities, clean wind input with one training flight in five blank (`truth_blank` style from milestone 21), linear aerodynamic drag (`0.25 s^-1`) in training, and linear learning-rate decay (`3e-4` to `0` over 5.2 million steps). It tests two questions on sealed forests under linear drag with `AccelWindEstimator(0.3, 0.2, 0.2)`: whether `unified` becomes the new best usable policy without needing checkpoint selection, and whether it preserves blank-input fallback and compatibility with `WindConsistencyMonitor`.

## What was trained and flown

Ten new runs (`unified`, seeds 15000 to 15900, spaced 100 apart) trained for 5.2 million steps with 20 snapshots each (200 snapshots in all). Every snapshot flew sealed validation forests from seed 29,000,000 (200 dense forests at density 0.50 with 10% wind, drag and IMU, plus 50-forest left and right blocked-sensor gates) so that each run's chosen snapshot could be compared head to head against its final snapshot (snapshot 20).

On 200 sealed test forests per cell from seed 30,000,000 (never used before), `unified` (last snapshot and chosen snapshot) flew eight conditions alongside the existing chosen snapshots of `both_estimate` (10), `both_truth` (10), and `history` (10, five applicable conditions), all under `drag=0.25 s^-1`, 70 ms lag unless stated, and `AccelWindEstimator(0.3, 0.2, 0.2)`. The full run finished uninterrupted in 2.84 hours on the Mac.

## What each group did

| Group | Calm | Wind 10% | Wind 20% | 10%, 110 ms | 4-cond avg | 20% blank | 20% flip+mon | Sparse 10% | Left blocked |
|---|---|---|---|---|---|---|---|---|---|
| unified, last snapshot | 85.3 | 80.8 | 72.0 | 77.3 | 78.8 | 48.0 | 47.0 | 99.5 | 99.1 |
| unified, chosen snapshot | 84.2 | 81.8 | 71.9 | 75.7 | 78.4 | 49.2 | 48.5 | 99.5 | 99.1 |
| both, trained on the estimate (M20) | 77.5 | 72.8 | 60.5 | 69.8 | 70.2 | 45.2 | 44.9 | 99.2 | 99.2 |
| both, trained on the truth (M20) | 80.9 | 77.5 | 65.3 | 73.2 | 74.2 | 46.4 | 44.6 | 99.5 | 98.8 |
| velocity history (M18) | 78.8 | 70.8 | 50.4 | 65.5 | 66.4 | | | 99.3 | |

Success in percent at density 0.80 (except sparse and left-blocked at 0.15), mean over ten policies per group on 200 sealed forests per cell (seed 30,000,000), 70 ms motor lag unless stated, linear drag `0.25 s^-1`.

Because density 0.80 is outside the training range, individual runs still spread, though less than earlier recipes. Across the ten `unified` last snapshots: calm ran from 81.0% to 91.0% (sd 3.6), 10% wind from 72.5% to 89.5% (sd 4.6), 20% wind from 62.0% to 80.0% (sd 5.1), 4-condition drag+IMU average from 72.2% to 87.2% (sd 4.1), 20% wind blank from 37.0% to 59.0% (sd 6.2), and 20% wind sign-flipped with monitor from 41.0% to 54.5% (sd 5.0).

![Left: four drag+IMU conditions on sealed forests across history, both_estimate, both_truth, unified chosen, and unified last. Right: 20% wind fallback (blank) and monitor compatibility (sign-flipped with monitor) beside normal IMU flight.](docs/figures/m25_unified_recipe.png)

## A new best usable recipe without checkpoint selection

Shipping `unified`'s final snapshot directly beat every baseline across all four dense-forest drag+IMU conditions:

- **Against `both_estimate` (M20):** +7.80 points in calm air (85.3% vs 77.5%, SE 2.0; 15 of 20,000 random deals), +8.0 in 10% wind (80.8% vs 72.8%; 112 of 20,000), +11.45 in 20% wind (72.0% vs 60.5%, SE 2.5; 9 of 20,000), +7.5 at 110 ms lag (77.3% vs 69.8%; 281 of 20,000), and +8.7 on the 4-condition average (78.8% vs 70.2%; 19 of 20,000). Both U1 and U2 held cleanly.
- **Against `history` (M18):** +21.60 points in 20% wind (72.0% vs 50.4%, SE 2.6; 0 of 20,000 random deals) and +12.5 on the 4-condition average (6 of 20,000). U3 held.
- **Against `both_truth` (M20):** +4.60 points on the 4-condition average (78.8% vs 74.2%, SE 3.7; 5,017 of 20,000 deals, within chance). U4 held cleanly. Exploratory observation: `unified` last snapshot also had a much tighter run-to-run spread than `both_truth` (sd 4.1 vs 11.0 on the 4-condition average, worst run 72.2% vs 49.0%).
- **No checkpoint selection needed (U5 held):** Paired across the ten runs, `unified` chosen minus `unified` last was -0.10 points (SE 1.2) in 20% wind, -1.1 (SE 1.3) in calm air, +1.0 (SE 1.4) in 10% wind, -1.6 (SE 2.1) at 110 ms, and -0.5 (SE 1.2) on the 4-condition average. On the validation set (density 0.50, 10% wind), mean success climbed steadily to 95.0% at snapshot 20, with second-half validation step changes averaging 2.8 points (2.4 in snapshots 16 to 20).
- **Sparse and blocked-sensor skill intact (U7 held):** 99.5% in sparse forest with 10% wind and drag, and 10 of 10 runs coping with the left five beams blocked (mean 99.1%).

## Blank-input fallback and monitor compatibility

With the wind input blanked for the whole flight in 20% wind with drag, `unified` last snapshot scored 48.0% (37.0% to 59.0%), +2.75 points above `both_estimate` blank (45.2%, SE 2.5; U6 held). Under a sign-flipped wind input (`-imu`) with `WindConsistencyMonitor` active, the monitor tripped on 99.8% of flights and held `unified` last snapshot to 47.0% (41.0% to 54.5%), within 1.05 points (SE 0.9) of its own blank score (U8 held). Both parts of the second readout held.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| U1: `unified` last beats `both_estimate` by >= 6 pts in 20% wind (drag, imu) | Held | +11.45 (2.5): 72.0% vs 60.5% |
| U2: `unified` last beats `both_estimate` by >= 4 pts in calm air (drag, imu) | Held | +7.80 (2.0): 85.3% vs 77.5% |
| U3: `unified` last beats `history` by >= 15 pts in 20% wind (drag, imu) | Held | +21.60 (2.6): 72.0% vs 50.4% |
| U4: `unified` last within 3 pts of `both_truth` on 4-cond drag+IMU avg | Held | +4.60 (3.7): 78.8% vs 74.2% |
| U5: `unified` chosen minus last <= 3 pts in 20% wind (paired) | Held | -0.10 (1.2) |
| U6: `unified` last no more than 4 pts below `both_estimate` when blank (20% wind) | Held | +2.75 (2.5): 48.0% vs 45.2% |
| U7: sparse 10% wind >= 97% and copes left-blocked in >= 9 of 10 runs | Held | 99.5%, 10 of 10 |
| U8: monitored flipped within 4 pts of blank (paired) and trips >= 95% | Held | -1.05 (0.9), trips 99.8% |

All eight predictions held. Readouts: the unified recipe is the new best usable policy without needing checkpoint selection (U1, U2, U5 and U7), **yes**; the unified recipe preserves blank-input fallback and monitor compatibility (U6 and U8), **yes**.

## Checks on the numbers

`results/unified_recipe/results.jsonl` holds 970 distinct cells (600 validation cells from seed 29,000,000 and 370 sealed test cells from seed 30,000,000), with every flight ending in exactly one of success, crash, out of bounds or timeout. All ten training logs reach 5,200,000 steps and record `linear drag in training: 0.25 s^-1`, `learning rate: 0.0003 (linear)`, and `'wind_blank': 0.2`. Rebuilding `summary.md` with `scripts/unified_recipe.py --analyze` matched the saved file byte for byte (`sha256: 3d544f5ed63a`). Exploratory checks in `results/unified_recipe/posthoc.md` were computed solely from the saved results file. 102 of 102 tests pass.

## Limits

- **Combined intervention.** Relative to `both_estimate`, four ingredients changed at once (5.2M vs 2.6M steps, linear LR decay, clean wind with blank flights vs noisy estimate, and linear drag in training). Individual effects were already isolated in milestones 17, 21, 22 and 23; this milestone tests their combination.
- **Unmonitored sign-flipped not re-flown.** Milestone 24 already showed unmonitored sign-flipped collapse (`20.6%` / `15.6%`); here we tested monitored sign-flipped against the blank floor directly.
- **Same platform limits.** Linear drag only (`0.25 s^-1`), chosen IMU noise/bias sizes, exact policy velocity, 21 forward beams, ten runs per group, simulation only.

## What can be claimed now

- In simulation with linear aerodynamic drag (`0.25 s^-1`), 70 ms motor lag, and a noisy body-frame accelerometer wind estimator (`0.3 m/s^2` noise, `0.2 m/s^2` bias), the unified recipe (`unified`, last snapshot, no checkpoint selection) is the new best usable policy: 85.3% in calm air (81.0% to 91.0% across ten runs), 80.8% in a 10% wind (72.5% to 89.5%), 72.0% in a 20% wind (62.0% to 80.0%), and 77.3% in a 10% wind at 110 ms lag, beating `both_estimate` by +7.8 to +11.5 points and `history` by +21.6 points in 20% wind.
- Linear learning-rate decay removes the need for checkpoint selection on the full unified recipe (`chosen` minus `last` is -0.1 points in 20% wind, -0.5 on the 4-condition average).
- Blank-input fallback (48.0% in 20% wind) and `WindConsistencyMonitor` compatibility (47.0% on sign-flipped wind, 99.8% trips) remain intact.

## What cannot be claimed

- That `unified` beats `both_truth` decisively (the +4.6-point lead on the 4-condition average is within chance across ten runs, 5,017 of 20,000 random deals, though `unified` has a tighter spread).
- Anything about real hardware, quadratic drag, prop wash, noisy policy velocity, or the five-direction Crazyflie range deck (still on hold).

## Questions to be ready for

- **Does checkpoint selection help at all anymore?** Not on this recipe: on 200 sealed forests, the final snapshot (snapshot 20) slightly edged out the validation-chosen snapshot on calm air, 20% wind, 110 ms lag, and the 4-condition average (78.8% vs 78.4%).
- **Why was the run-to-run spread so much tighter than `both_truth`?** `unified` had sd 4.1 on the 4-condition average against 11.0 for `both_truth` (worst run 72.2% vs 49.0%). That is exploratory, likely helped by linear LR decay settling late in training and training under drag, and was not isolated here.
- **What is next?** Switching `WindConsistencyMonitor` to fall back on the velocity-differenced reference instead of blanking to zero (to beat the 48% blank floor on sensor faults), or measuring real vehicle parameters and moving to the five-direction range deck model once hardware is available.
