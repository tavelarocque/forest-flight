# Pre-registration: dead range beams with a per-beam health flag (milestone 29)

Written before any training or test flight is run. Do not edit once `scripts/dead_beam_flag.py` has started.

## Background and motivation

Dead range beams (beams that read maximum range `4.0 m` regardless of obstacles) are the oldest unsolved sensor fault in this project:
- Milestone 9 trained ten policies with 2 to 10 dead beams on half their flights (`--fault random`) and gained nothing (`81.7%` vs `79.8%` on `centre5`, `85.5%` vs `87.1%` on `left_half`) while losing ~5 points in clean dense forest and collapsing on blocked beams.
- Milestone 11 showed that dead-beam skill barely drifts during training, so checkpoint selection cannot fix it.
- Milestone 13 showed that training with blocked beams (`0.1 to 0.3 m`) solved blocked beams (`99.6%`) and carried over to both edges blocked (`99.7%`), while leaving dead beams untouched (`+1.8` points).

The standing causal explanation is observability: a blocked beam reads `0.1 to 0.3 m` and announces itself in a single observation, whereas a dead beam reads `4.0 m` (identical to open air), so a memoryless policy cannot distinguish a dead beam from an empty corridor. Real time-of-flight range sensors (such as the VL53L1X) report per-beam range-status validity flags alongside each measurement.

This milestone tests that explanation directly with a matched two-arm training experiment on the `unified` recipe.

## Design

### Environment additions (`forest_flight/env.py`)

- `beam_health: bool = False`: when `True`, appends a `params.n_ranges`-length float vector (`27` values: `1.0` for healthy beams, `0.0` for dead beams in `self._dead`) after `velocity_history` and before `wind_shown` (preserving `obs[:13 + n_ranges + 4]` for wind estimators and `obs[-3:]` for the wind input). Blocked and frozen beams keep `1.0` because physically occluded or silently frozen channels still report valid hardware status.
- `fault="mixed_dead_blocked"`: per training flight, `40%` random dead fan beams (2 to 10 beams, half contiguous block, half scattered), `30%` blocked edge (3 to 7 beams at left or right edge stuck at `0.1 to 0.3 m`), `30%` clean flight.

### Training arms (20 new runs, 2.6M steps each, linear LR decay)

Both new arms use the exact same `unified` ingredients (`--motor-lag 0.03 0.13`, `--action-history 8`, `--wind 0.0 0.15`, `--velocity-history 8`, `--show-wind --wind-source truth --wind-blank 0.2`, `--drag 0.25`, `--lr-schedule linear`, `--fault mixed_dead_blocked`, `2,600,000` steps, final policy kept without checkpoint selection):

1. `dead_flagged` (10 runs, seeds `16000` to `16900`, step 100): adds `--beam-health`.
2. `dead_unflagged` (10 runs, seeds `17000` to `17900`, step 100): identical recipe without `--beam-health` (matched-budget causal control).
3. `unified` (10 existing M25 last snapshots, seeds `15000` to `15900`, `5.2M` steps, `blocked_edge`, no dead beams, no health flag): reference baseline (budget difference noted explicitly).

### Sealed test matrix (280 cells)

200 sealed forests per cell from seed `34,000,000`, `70 ms` motor lag, linear drag `0.25 s^-1`, `AccelWindEstimator(0.3, 0.2, 0.2)`:

1. `left half dead, sparse 0.15, calm` (`density=0.15, wind=0.0, fault="left_half"`)
2. `right half dead, sparse 0.15, calm` (`density=0.15, wind=0.0, fault="right_half"`)
3. `centre 5 dead, sparse 0.15, calm` (`density=0.15, wind=0.0, fault="centre5"`)
4. `centre 5 dead, dense 0.50, wind 10%` (`density=0.50, wind=0.10, fault="centre5"`)
5. `left half dead, dense 0.50, wind 10%` (`density=0.50, wind=0.10, fault="left_half"`)
6. `centre 5 frozen (1.0 s), sparse 0.15, calm` (`density=0.15, wind=0.0, fault="frozen_centre5"`)
7. `left 5 blocked, sparse 0.15, wind 10%` (`density=0.15, wind=0.10, fault="blocked_left5"`)
8. `clean, dense 0.80, calm` (`density=0.80, wind=0.0, fault=None`)
9. `clean, dense 0.80, wind 20%` (`density=0.80, wind=0.20, fault=None`)
10. `centre 5 dead, unflagged (flag=1), sparse 0.15, calm` (`dead_flagged` only: dead `centre5` beams with the health flag forced to `1.0`)

Total: `10 * 10 + 10 * 9 + 10 * 9 = 280` sealed cells.

## Predictions and pass marks

All group comparisons use the mean over the 10 policies per group (unpaired between groups; paired within `dead_flagged` for D8).

- **D1 (Sparse `centre5` dead):** On `centre 5 dead, sparse 0.15, calm`, `dead_flagged` beats `dead_unflagged` by at least `5.0` points AND beats `unified` by at least `8.0` points.
- **D2 (Sparse half-fan dead):** Averaged over `left half dead` and `right half dead` at `density=0.15`, `dead_flagged` beats `dead_unflagged` by at least `4.0` points AND scores at least `94.0%`.
- **D3 (Dense + wind dead beams):** Averaged over `centre 5 dead` and `left half dead` at `density=0.50, wind 10%`, `dead_flagged` beats `dead_unflagged` by at least `8.0` points AND beats `unified` by at least `12.0` points.
- **D4 (Unflagged dead-beam training still stalls):** Averaged over the three sparse dead-beam cells (`left_half`, `right_half`, `centre5`), `dead_unflagged` improves over `unified` by less than `5.0` points.
- **D5 (No clean-flight penalty):** On `clean, dense 0.80, calm` and `clean, dense 0.80, wind 20%`, `dead_flagged` is no more than `2.0` points below `dead_unflagged` on either condition AND within `6.0` points of 5.2M-step `unified` in calm air.
- **D6 (Blocked-beam tolerance preserved):** On `left 5 blocked, sparse 0.15, wind 10%`, `dead_flagged` copes (`>= 90%`) in at least `9` of `10` runs.
- **D7 (Unseen frozen beams do not collapse):** On `centre 5 frozen (1.0 s), sparse 0.15, calm`, `dead_flagged` is no more than `4.0` points below `unified`.
- **D8 (Honest failure mode: silent unflagged dead beams):** On `dead_flagged`, forcing the health flag to `1.0` during `centre5` (`centre 5 dead, unflagged`) lowers success by at least `5.0` points (paired) compared with `centre 5 dead` with the truthful flag.

## Pre-registered readouts

- **Readout 1 (D1, D2, D3, D5 and D6):** Making dead range beams visible via a per-beam health flag unlocks dead-beam tolerance across sparse and dense windy forests without hurting clean flight or blocked-beam tolerance (`yes` only if all five hold).
- **Readout 2 (D8):** Relying on a per-beam health flag creates a silent-fault vulnerability if dead beams are misreported as healthy (`yes` if D8 holds).
