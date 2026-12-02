# M31: Temporal range-reading memory for dead range beams

_forest-flight walkthrough, milestone 31. Milestone 29 refuted the observability-only explanation for dead range beams on this feedforward MLP: appending a 27-float per-beam health flag (`beam_health=True`) gained only `-1.7` to `+4.0` points on dead beams (all within chance) while hurting clean dense-forest flight by `-13.9` points calm and `-9.9` points in 20% wind. Because a dead sector is a physical blind spot in a single frame, milestone 31 tests whether short-term temporal range memory (`range_history=5, range_history_stride=6`: the current range scan plus 4 past scans spanning `0.48 s`, or about `1.2 m` at `2.5 m/s`), without any external health flag, unlocks dead-beam and frozen-beam tolerance without hurting clean dense-forest flight. Ten new runs (`range_mem`, seeds `18000` to `18900`, `2.6M` steps, `mixed_dead_blocked`, linear LR decay, `204` observation floats) flew alongside milestone 29's matched `dead_unflagged` control (`2.6M` steps, `96` floats) and milestone 25's `unified` (`5.2M` steps, `96` floats) on 200 sealed forests per cell from seed `36,000,000` under `70 ms` lag, linear drag (`0.25 s^-1`), and `AccelWindEstimator(0.3, 0.2, 0.2)`. Only two of eight pre-registered predictions held (`K6`, `K7`), and both pre-registered decision readouts came out strictly **no**. Strided range-reading history did not improve dead or frozen beams (and dropped `-13.4` points on dense `left_half` dead), was not used during `centre 5 dead` (overwriting past frames with copies of the current frame actually scored `+1.6` points higher, SE `0.9`), and collapsed clean dense-forest OOD performance by `-33.4` points calm (`40.1%` vs `73.5%`, SE `4.0`) and `-27.4` points in 20% wind (`31.5%` vs `58.9%`, SE `3.2`), despite converging to the exact same `95.8%` training-range score as `dead_unflagged`._

## The question

After milestone 29 showed that telling a memoryless `[128, 128]` MLP which beams are dead does not solve dead beams, the natural next hypothesis was temporal memory. A tree hidden in a dead centre sector at time `t` may have been visible to neighbouring live beams a fraction of a second earlier, and a frozen beam stays constant across consecutive scans while live beams change as the vehicle moves.

This milestone tests two questions with a matched causal control:

1. Does appending 4 strided past range scans (`-0.12 s, -0.24 s, -0.36 s, -0.48 s`, adding `108` floats for `204` total) unlock dead-beam and frozen-beam tolerance across sparse and dense windy forests without hurting clean dense-forest flight or blocked-beam tolerance?
2. Does the resulting policy genuinely rely on those past range readings, as tested by overwriting the 4 past frames with copies of the current frame (`static history`) at test time?

## What was trained and flown

Two environment additions were committed before any training or test flight (`forest_flight/env.py` and `scripts/train.py`, commit `081fe22`):

- `range_history: int = 1` and `range_history_stride: int = 1`: maintains a ring buffer of raw 27-beam range vectors updated each control step (`50 Hz`) and appends `range_history - 1` past frames spaced by `range_history_stride` steps (padded with the initial scan at reset). For `range_history=5, range_history_stride=6`, the policy sees `t, t-6, t-12, t-18, t-24` (`0.00` to `-0.48 s`). The history sits after `velocity_history` and before `beam_health`/`wind_shown`, preserving all observation slices read by the wind estimators.
- `static_range_history: bool = False`: evaluation-only ablation flag that repeats the current range frame in all past history slots, removing temporal information while keeping the observation vector at `204` floats.

One new ten-run group trained for `2,600,000` steps on the exact `mixed_dead_blocked` recipe used by milestone 29's `dead_unflagged` (`--motor-lag 0.03 0.13`, `--action-history 8`, `--wind 0.0 0.15`, `--velocity-history 8`, `--show-wind --wind-source truth --wind-blank 0.2`, `--drag 0.25`, `--lr-schedule linear`, `--fault mixed_dead_blocked`, final policy kept without checkpoint selection):

- `range_mem` (seeds `18000` to `18900`, step 100): adds `--range-history 5 --range-history-stride 6` (`204` observation floats).
- `dead_unflagged` (M29, seeds `17000` to `17900`, `2.6M` steps): matched control with identical training recipe and budget, single range frame (`96` floats).
- `unified` (M25 last snapshots, seeds `15000` to `15900`, `5.2M` steps, `blocked_edge` only, `96` floats): clean-flight and blocked-beam reference (the 2x training budget difference is disclosed explicitly).

All 30 policies flew 200 sealed forests per cell from seed `36,000,000` at `70 ms` motor lag, linear drag `0.25 s^-1`, and `AccelWindEstimator(0.3, 0.2, 0.2)` across 9 shared conditions, plus the 10th temporal-memory ablation cell (`centre 5 dead, static history, sparse 0.15, calm`) on `range_mem` alone: `280` sealed cells total.

## What each group did

| Condition | range_mem (2.6M) | dead_unflagged (2.6M) | unified (M25, 5.2M) | Mem - Unflagged (SE) | Mem - Unified (SE) |
|---|---|---|---|---|---|
| left half dead, sparse 0.15, calm | 85.7 | 89.5 | 89.7 | -3.8 (2.3) | -4.0 (2.4) |
| right half dead, sparse 0.15, calm | 88.4 | 90.2 | 93.0 | -1.8 (2.3) | -4.6 (1.7) |
| centre 5 dead, sparse 0.15, calm | 74.2 | 74.0 | 73.7 | +0.2 (1.5) | +0.6 (2.0) |
| centre 5 dead, dense 0.50, wind 10% | 29.3 | 27.4 | 29.4 | +1.9 (2.5) | -0.1 (3.3) |
| left half dead, dense 0.50, wind 10% | 42.6 | 56.0 | 58.2 | -13.4 (4.4) | -15.6 (4.8) |
| centre 5 frozen (1.0 s), sparse 0.15, calm | 82.1 | 84.6 | 85.2 | -2.5 (1.2) | -3.2 (1.2) |
| left 5 blocked, sparse 0.15, wind 10% | 97.5 | 98.7 | 99.4 | -1.2 (0.5) | -1.9 (0.5) |
| clean, dense 0.80, calm | 40.1 | 73.5 | 84.7 | -33.4 (4.0) | -44.5 (3.2) |
| clean, dense 0.80, wind 20% | 31.5 | 58.9 | 70.6 | -27.4 (3.2) | -39.1 (2.9) |
| centre 5 dead, static history, sparse 0.15, calm | 75.8 | | | vs real hist +1.6 (0.9) | |

Success in percent, mean over ten policies per group on 200 sealed forests per cell (seed `36,000,000`).

Because all of these conditions lie outside the training distribution (unseen whole-flight dead-beam geometry or up to four times the maximum training density), runs spread around the mean. Across the ten `range_mem` runs:

- `left half dead, sparse 0.15, calm`: `79.0%` to `94.0%` (sd `4.5`)
- `right half dead, sparse 0.15, calm`: `84.0%` to `93.5%` (sd `3.2`)
- `centre 5 dead, sparse 0.15, calm`: `68.5%` to `80.5%` (sd `3.8`)
- `centre 5 dead, dense 0.50, wind 10%`: `17.5%` to `40.0%` (sd `7.3`)
- `left half dead, dense 0.50, wind 10%`: `36.0%` to `50.5%` (sd `4.2`)
- `centre 5 frozen (1.0 s), sparse 0.15, calm`: `79.5%` to `87.0%` (sd `2.6`)
- `left 5 blocked, sparse 0.15, wind 10%`: `94.5%` to `99.5%` (sd `1.4`)
- `clean, dense 0.80, calm`: `29.0%` to `54.0%` (sd `9.5`)
- `clean, dense 0.80, wind 20%`: `21.0%` to `40.5%` (sd `6.5`)
- `centre 5 dead, static history, sparse 0.15, calm`: `71.0%` to `81.5%` (sd `3.6`)

![Left: dead, frozen and blocked range beams across range_mem, dead_unflagged and M25 unified. Right: clean dense-forest OOD collapse at density 0.80 and the paired real-vs-static history ablation on centre 5 dead.](docs/figures/m31_dead_beam_memory.png)

## Raw range frame-stacking did not help dead or frozen beams

Every dead-beam and frozen-beam prediction failed:

- **Sparse `centre 5 dead` (K1 wrong):** `range_mem` scored `74.2%`, virtually identical to `dead_unflagged` (`74.0%`, `+0.25`, SE `1.5`; `17,844` of `20,000` random deals) and `unified` (`73.7%`, `+0.60`, SE `2.0`).
- **Sparse half-fan dead (K2 wrong):** Averaged over `left_half` (`85.7%`) and `right_half` (`88.4%`), `range_mem` scored `87.0%`, `-2.75` points below `dead_unflagged` (SE `1.3`) and `-4.3` below `unified` (`91.3%`).
- **Dense 0.50 + 10% wind dead (K3 wrong):** Averaged over `centre5` (`29.3%`) and `left_half` (`42.6%`), `range_mem` lost `-5.70` points to `dead_unflagged` (SE `2.8`) and `-7.80` to `unified` (SE `3.3`). On `left half dead, dense 0.50, wind 10%`, `range_mem` dropped `-13.4` points below `dead_unflagged` (`42.6%` vs `56.0%`, SE `4.4`; `88` of `20,000` random deals).
- **Frozen beams (K4 wrong):** `range_mem` scored `82.1%` against `84.6%` for `dead_unflagged` (`-2.50`, SE `1.2`; `1,286` of `20,000` deals), showing no ability to exploit temporal constancy to detect frozen sensors.
- **Control and blocked-beam checks held (K6 and K7):** `range_mem` kept blocked-beam tolerance (`97.5%`, `94.5%` to `99.5%`, `10` of `10` runs `>= 90%`), and `dead_unflagged` again showed no gain over `unified` on the sparse 3-cell dead average (`-0.93`, SE `1.1`).

The paired temporal-memory ablation (`K8`) is decisive. Overwriting the 4 past range frames with copies of the current frame (`static history`) during `centre 5 dead, sparse 0.15, calm` did not hurt `range_mem` by `>= 3` points; it moved in the opposite direction, scoring **`+1.55` points higher** (`75.8%` vs `74.2%`, SE `0.9`; `7` policies better, `1` same, `2` worse; `124` of `1,024` exact sign-flip patterns). The policy was not extracting obstacle memory from the 4 past frames at all.

## Severe OOD collapse and the input-dimensionality dose-response

The largest effect in milestone 31 was a severe collapse in clean dense-forest flight (`K5` wrong):

- On `clean, dense 0.80, calm`, `range_mem` fell to `40.1%` (`29.0%` to `54.0%`) against `73.5%` for `dead_unflagged` (**`-33.4` points**, SE `4.0`; `0` of `20,000` random deals) and `84.7%` for `unified` (`-44.5`, SE `3.2`).
- On `clean, dense 0.80, wind 20%`, `range_mem` fell to `31.5%` (`21.0%` to `40.5%`) against `58.9%` for `dead_unflagged` (**`-27.4` points**, SE `3.2`; `0` of `20,000` deals) and `70.6%` for `unified` (`-39.1`, SE `2.9`).
- Exploratory outcome shares (`results/dead_beam_memory/posthoc.md`) show these failures are almost purely crashes (`59.7%` crash vs `26.5%` calm; `68.2%` vs `41.1%` in 20% wind), not timeouts or boundary exits (`<= 0.2%`).

Just like milestone 29, exploratory checks on the training logs rule out under-convergence inside the training range (`0.0` to `0.2` trees per m^2): at `2.6M` steps, `range_mem` finished at **`95.8%`** (`93.0%` to `98.0%`, sd `1.8`), identical to `dead_unflagged` at **`95.8%`** (`93.0%` to `99.0%`, sd `2.3`).

Putting milestones 29 and 31 side by side (all `2.6M` steps, `mixed_dead_blocked`, identical `[128, 128]` MLP, linear LR decay, exploratory cross-milestone comparison) reveals a clean monotonic dose-response between observation width and clean OOD dense-forest generalization:

| Arm (all 2.6M steps, `[128, 128]` MLP) | Obs dims | Extra dims | Training range (2.6M) | Clean 0.80 calm | Delta vs unflagged | Clean 0.80 wind 20% | Delta vs unflagged |
|---|---|---|---|---|---|---|---|
| `dead_unflagged` (M29 / M31 control) | 96 | 0 | 95.8% | 73.5% (M31) | 0.0 | 58.9% (M31) | 0.0 |
| `dead_flagged` (M29, +27 health flags) | 123 | +27 | 96.5% | 59.4% (M29) | -13.9 (3.4) | 47.6% (M29) | -9.9 (3.3) |
| `range_mem` (M31, +108 past ranges) | 204 | +108 | 95.8% | 40.1% (M31) | -33.4 (4.0) | 31.5% (M31) | -27.4 (3.2) |

In-distribution convergence stayed flat at `95.8%` to `96.5%` across all three widths, while clean dense-forest OOD success fell roughly linearly as raw dimensions were bolted onto the fixed `[128, 128]` MLP (`-13.9` at `+27` dims, `-33.4` at `+108` dims). Why this happens (first-layer capacity dilution, overfitting to sparse-forest correlations across 108 extra range features that shift sharply at 4x density, or optimization drag under linear LR decay) is untested, but the practical takeaway is clear: bolting large raw vectors onto this small feedforward MLP destroys its dense-forest OOD generalization.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| K1: sparse centre5 beats unflagged >=5 and unified >=5 pts | Wrong | vs unflagged +0.25 (1.5), vs unified +0.60 (2.0) |
| K2: sparse half-fan avg beats unflagged >=4 pts and >=93% | Wrong | 87.0%, vs unflagged -2.75 (1.3) |
| K3: dense 0.50 wind 10% dead avg beats unflagged >=6 and unified >=6 pts | Wrong | vs unflagged -5.70 (2.8), vs unified -7.80 (3.3) |
| K4: frozen centre5 beats unflagged >=4 pts | Wrong | vs unflagged -2.50 (1.2) |
| K5: clean dense 0.80 within 5 pts of unflagged (calm & wind 20%) | Wrong | calm -33.35 (4.0), wind 20% -27.35 (3.2) |
| K6: left 5 blocked copes (>=90%) in >=9 of 10 runs | Held | 10 of 10 (mean 97.5%) |
| K7: unflagged sparse 3-cell dead avg improves over unified <5 pts | Held | -0.93 (1.1) |
| K8: static-history ablation drops >=3 pts vs real history (paired) | Wrong | +1.55 (0.9) |

Two of eight predictions held. Both pre-registered decision readouts came out strictly **no**.

## Checks on the numbers

`results/dead_beam_memory/results.jsonl` holds `280` distinct `(pilot, cell)` rows (`range_mem`: `100`, `dead_unflagged`: `90`, `unified`: `90`), `200` sealed forests each from seed `36,000,000`, with `0` bad episode/seed entries and every flight ending in exactly one of success, crash, out of bounds, or timeout. All 10 `range_mem` training logs (`policies/dead_beam_memory/*.train.log`) reach `2,600,000` steps. Rebuilding `summary.md` via `scripts/dead_beam_memory.py --analyze` matched the saved file byte for byte (`sha256: 0db31aa91b4d`). Exploratory checks in `results/dead_beam_memory/posthoc.md` were computed solely from the saved results and training logs. `122` of `122` tests pass.

## Limits

- **Raw frame-stacking on a small feedforward MLP.** Adding `108` raw range floats to a `[128, 128]` MLP is only one way to provide temporal memory. It does not test a recurrent policy (GRU/LSTM), a shared per-beam temporal encoder, or an explicit compact local occupancy map.
- **2.6M steps and sparse training density.** Both `range_mem` and `dead_unflagged` trained for `2.6M` steps on densities `0.0` to `0.2` (versus `5.2M` for `unified`), and `R_LOOK` still discourages yaw scanning.
- **Same platform limits.** Linear drag only (`0.25 s^-1`), exact policy velocity, ten runs per group, 21 forward beams, simulation only. `unified` (M25 last snapshot) remains the best usable policy.

## What can be claimed now

- In simulation with linear aerodynamic drag (`0.25 s^-1`), `70 ms` motor lag, and `AccelWindEstimator(0.3, 0.2, 0.2)`, appending 4 strided past range frames (`range_history=5, stride=6`, `204` obs floats) to the feedforward `[128, 128]` MLP (`2.6M` steps, `mixed_dead_blocked`, linear LR decay) **does not unlock dead-beam or frozen-beam tolerance**: `range_mem` gained `+0.25` (SE `1.5`) on sparse `centre 5 dead`, lost `-2.75` (SE `1.3`) on sparse half-fan dead, lost `-2.50` (SE `1.2`) on frozen centre beams, and dropped `-13.4` (SE `4.4`) on dense `left_half` dead against matched `dead_unflagged`.
- The policy did not rely on its past range frames during `centre 5 dead`: overwriting past frames with copies of the current frame (`static history`) scored `+1.6` points higher (`75.8%` vs `74.2%`, SE `0.9`; `7/1/2` better/same/worse).
- Adding `108` raw past range inputs caused a severe clean dense-forest OOD collapse (`40.1%`, `29.0%` to `54.0%` vs `73.5%` calm, `-33.4` SE `4.0`; `31.5%`, `21.0%` to `40.5%` vs `58.9%` in 20% wind, `-27.4` SE `3.2`; `0` of `20,000` random deals in both), even though `range_mem` matched `dead_unflagged` inside the training range (`95.8%` vs `95.8%`).
- Combined with milestone 29 (`+27` dims -> `-13.9` calm / `-9.9` wind 20%), this establishes a clear OOD generalization penalty from widening the raw observation vector of this `[128, 128]` MLP under sparse-forest training. `unified` (M25 last) remains the best usable policy.

## What cannot be claimed

- That temporal memory in general cannot solve dead range beams: a recurrent architecture (GRU/LSTM) or a compact local occupancy grid/map was not tested.
- That a larger network or longer training budget would fail the same way on stacked range frames (untested).
- Anything about real flight hardware.

## Questions to be ready for

- **Why did `static history` beat real history by `+1.6` points on `centre 5 dead`?** Because `range_mem` never learned to extract useful obstacle memory from the 4 past scans; repeating the current frame simply removes stale out-of-date range noise from the extra `108` inputs.
- **Why did `range_mem` collapse `-33.4` points at density `0.80` while matching `dead_unflagged` at `95.8%` in training?** Together with milestone 29 (`+27` dims -> `-13.9` pts; `+108` dims -> `-33.4` pts), widening the raw input vector of a fixed `[128, 128]` MLP trained only on sparse `0.0..0.2` forests appears to cause severe first-layer overfitting to sparse-forest input correlations that break at 4x density.
- **What is next for dead range beams?** Stop adding raw high-dimensional vectors to the feedforward `[128, 128]` MLP. Any next attempt should use either a compact recurrent policy or a small engineered local obstacle memory / occupancy representation (keeping the policy's input dimension low), or pivot to other remaining simulation gaps (such as realistic VIO drift/dropouts, wider aerodynamic effects, or C++ SIL integration).
