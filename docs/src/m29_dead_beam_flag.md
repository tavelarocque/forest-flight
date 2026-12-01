# M29: Dead range beams with a per-beam health flag

_forest-flight walkthrough, milestone 29. Dead range beams (beams that report maximum range `4.0 m` regardless of obstacles) are the oldest unsolved sensor fault in this project. Milestone 9 trained with random dead beams and gained nothing (`81.7%` vs `79.8%` on `centre5`), milestone 11 showed dead-beam tolerance barely drifts across snapshots, and milestone 13 solved blocked edge beams (`99.6%`) while leaving dead beams unchanged. The standing explanation was observability: a blocked beam reads `0.1 to 0.3 m` and announces itself in a single frame, whereas a dead beam looks identical to open air. This milestone tests that explanation directly by adding a 27-float per-beam health flag (`beam_health=True`, `1.0` healthy, `0.0` dead) and a mixed fault training schedule (`fault="mixed_dead_blocked"`), training two matched ten-run arms at 2.6 million steps with linear learning-rate decay (`dead_flagged` with the flag, `dead_unflagged` without it), and flying both alongside M25 `unified` (5.2M steps) on 200 sealed forests per cell from seed 34,000,000 under linear drag (`0.25 s^-1`) and `AccelWindEstimator(0.3, 0.2, 0.2)`. Only three of eight pre-registered predictions held (`D4`, `D6`, `D7`), and both pre-registered readouts came out strictly **no**. Making dead beams visible did not unlock dead-beam tolerance (all five dead-beam gains over `dead_unflagged` were `-1.7` to `+4.0` points, all well within chance) and unexpectedly hurt clean dense-forest generalization by `-13.9` points in calm air (`59.4%` vs `73.3%`, SE 3.4) and `-9.9` points in 20% wind (`47.6%` vs `57.5%`, SE 3.3), even though `dead_flagged` converged slightly higher inside the training range (`96.5%` vs `95.8%`)._

## The question

Every previous milestone left dead range beams untouched. Comparing milestone 9 (dead-beam training bought nothing) against milestone 13 (blocked-beam training solved blocked beams in every run) produced a clean, untested hypothesis: a memoryless policy can learn to handle a fault it can *see* in one observation, and fails on dead beams only because a dead beam reads `4.0 m`, the same as open air. Real time-of-flight sensors such as the VL53L1X expose a per-beam range-status validity flag alongside each reading.

This milestone tests two questions with a matched causal control:

1. Does appending a truthful per-beam health flag (`1.0` healthy, `0.0` dead) during training unlock dead-beam tolerance across sparse and dense windy forests without hurting clean dense-forest flight or blocked-beam tolerance?
2. If the policy learns to rely on that flag, how much does it lose when dead beams are silently misreported as healthy (`flag = 1.0`)?

## What was trained and flown

Two environment additions were committed before any training or test flight (`forest_flight/env.py` and `scripts/train.py`):

- `beam_health: bool = False`: when `True`, appends a 27-float vector (`1.0` for healthy beams, `0.0` for dead beams in `self._dead`) after `velocity_history` and before `wind_shown`, preserving the front observation slice read by the wind estimators and the trailing 3-element wind slot. Blocked and frozen beams keep `1.0` because physically occluded or silently frozen channels still report valid hardware status.
- `fault="mixed_dead_blocked"`: per training flight, 40% random dead fan beams (2 to 10 beams, half contiguous block and half scattered), 30% blocked edge (3 to 7 beams at left or right edge stuck at `0.1 to 0.3 m`), and 30% clean flight.

Two matched groups of ten runs trained for `2,600,000` steps each on the `unified` recipe (`--motor-lag 0.03 0.13`, `--action-history 8`, `--wind 0.0 0.15`, `--velocity-history 8`, `--show-wind --wind-source truth --wind-blank 0.2`, `--drag 0.25`, `--lr-schedule linear`, `--fault mixed_dead_blocked`, final policy kept without checkpoint selection):

- `dead_flagged` (seeds `16000` to `16900`, step 100): adds `--beam-health` (123 observation inputs).
- `dead_unflagged` (seeds `17000` to `17900`, step 100): identical recipe without `--beam-health` (96 observation inputs).
- `unified` (M25 last snapshots, seeds `15000` to `15900`, `5.2M` steps, `blocked_edge` only, no flag): reference baseline (the 2x training budget difference is disclosed explicitly).

All 30 policies flew 200 sealed forests per cell from seed 34,000,000 at 70 ms motor lag, linear drag `0.25 s^-1`, and `AccelWindEstimator(0.3, 0.2, 0.2)` across 9 shared conditions, plus a 10th flag-honesty cell (`centre 5 dead, unflagged (flag=1), sparse 0.15, calm`) on `dead_flagged` alone: 280 sealed cells total.

## What each group did

| Condition | dead_flagged (2.6M) | dead_unflagged (2.6M) | unified (M25, 5.2M) | Flagged - Unflagged (SE) | Flagged - Unified (SE) |
|---|---|---|---|---|---|
| left half dead, sparse 0.15, calm | 91.2 | 88.8 | 89.6 | +2.3 (2.8) | +1.6 (2.7) |
| right half dead, sparse 0.15, calm | 87.1 | 88.8 | 93.3 | -1.7 (3.3) | -6.2 (2.5) |
| centre 5 dead, sparse 0.15, calm | 74.3 | 71.7 | 73.2 | +2.6 (2.4) | +1.1 (3.0) |
| centre 5 dead, dense 0.50, wind 10% | 32.0 | 28.3 | 28.9 | +3.7 (2.8) | +3.2 (3.2) |
| left half dead, dense 0.50, wind 10% | 60.7 | 56.8 | 61.6 | +4.0 (5.4) | -0.9 (6.3) |
| centre 5 frozen (1.0 s), sparse 0.15, calm | 83.5 | 82.9 | 83.2 | +0.5 (1.4) | +0.2 (1.9) |
| left 5 blocked, sparse 0.15, wind 10% | 98.6 | 99.0 | 99.8 | -0.4 (0.5) | -1.2 (0.4) |
| clean, dense 0.80, calm | 59.4 | 73.3 | 84.3 | -13.9 (3.4) | -24.9 (2.7) |
| clean, dense 0.80, wind 20% | 47.6 | 57.5 | 69.2 | -9.9 (3.3) | -21.6 (2.9) |
| centre 5 dead, unflagged (`flag=1`), sparse 0.15, calm | 71.5 | | | vs flagged -2.8 (0.9) | |

Success in percent, mean over ten policies per group on 200 sealed forests per cell (seed 34,000,000).

Because all of these conditions lie outside the training distribution (either unseen whole-flight dead-beam geometry or four times the maximum training density), runs spread widely around the mean:

- `dead_flagged`: `left_half` 0.15 calm `76.0%` to `97.0%` (sd 6.2), `right_half` 0.15 calm `77.0%` to `98.5%` (sd 7.3), `centre5` 0.15 calm `64.0%` to `85.0%` (sd 6.1), `centre5` 0.50 wind 10% `23.5%` to `42.5%` (sd 7.0), `left_half` 0.50 wind 10% `31.5%` to `73.5%` (sd 11.8), `clean` 0.80 calm `50.5%` to `72.5%` (sd 7.3), `clean` 0.80 wind 20% `40.5%` to `62.5%` (sd 7.3), and `centre5` unflagged (`flag=1`) `64.0%` to `82.0%` (sd 5.0).
- `dead_unflagged`: `centre5` 0.15 calm `66.5%` to `79.0%` (sd 4.5), `clean` 0.80 calm `58.0%` to `83.5%` (sd 8.0), `clean` 0.80 wind 20% `44.5%` to `71.5%` (sd 7.7).
- `unified` (M25 last): `centre5` 0.15 calm `64.0%` to `83.5%` (sd 7.2), `clean` 0.80 calm `75.5%` to `91.5%` (sd 4.6), `clean` 0.80 wind 20% `62.5%` to `81.0%` (sd 5.8).

![Left: dead, frozen and blocked range beam conditions across dead_flagged, dead_unflagged, and M25 unified. Right: clean dense-forest OOD penalty (0.80 calm and wind 20%) and the paired flag-honesty check on centre 5 dead.](docs/figures/m29_dead_beam_flag.png)

## Observability alone did not solve dead beams

The central hypothesis of this milestone failed cleanly across every dead-beam test cell:

- **Sparse `centre5` dead (D1 wrong):** `dead_flagged` scored `74.3%` against `71.7%` for `dead_unflagged` (`+2.6`, SE 2.4; 5,969 of 20,000 random deals) and `73.2%` for `unified` (`+1.1`, SE 3.0), far short of the `+5` and `+8` pass marks.
- **Sparse half-fan dead (D2 wrong):** Averaged over `left_half` (`91.2%`) and `right_half` (`87.1%`), `dead_flagged` scored `89.1%`, essentially tied with `dead_unflagged` (`88.8%`, `+0.33`, SE 1.5) and slightly below `unified` (`91.5%`).
- **Dense 0.50 + 10% wind dead (D3 wrong):** Averaged over `centre5` (`32.0%`) and `left_half` (`60.7%`), `dead_flagged` beat `dead_unflagged` by `+3.85` (SE 3.4) and `unified` by `+1.15` (SE 3.9), well short of `+8` and `+12`.
- **Unflagged dead-beam training still stalled (D4 held):** Averaged over the three sparse dead-beam cells, `dead_unflagged` trailed `unified` by `-2.27` points (SE 1.4), replicating milestone 9's null result on the modern recipe.
- **Blocked and frozen beams stayed intact (D6 and D7 held):** `dead_flagged` coped (`>= 90%`) with `left 5 blocked` in 10 of 10 runs (mean `98.6%`, `96.0%` to `99.5%`) and matched `unified` on `frozen_centre5` (`83.5%` vs `83.2%`, `+0.2`, SE 1.9).

The paired flag-honesty check (D8) shows that `dead_flagged` *did* learn to read the health flag, just not enough to matter much: forcing the flag to `1.0` during `centre 5 dead` dropped `dead_flagged` from `74.3%` to `71.5%` (`-2.8`, SE 0.9; worse in 8 of 10 policies, 12 of 1,024 sign patterns). That `-2.8`-point drop matches the `+2.6`-point gap over `dead_unflagged`, confirming that the flag contributed a real but tiny ~2.5 to 3 point effect, short of D8's `>= 5.0`-point bar.

Why did telling the policy which beams are dead fail when blocked-beam training succeeded? One plausible explanation (untested here) is the difference between **false-positive** and **false-negative** information loss. A blocked edge beam injects a false obstacle (`0.2 m`) while leaving the rest of the forward field of view clear, so a memoryless MLP only needs to learn to ignore a fixed pattern of short edge readings. Dead centre beams (`centre5`) create a genuine blind spot straight ahead: knowing the centre beams are dead does not reveal whether a tree is directly in front of the nose. Coping with a real blind spot requires active information gathering (yawing or weaving to sweep healthy peripheral beams across the path) plus memory of where obstacles were seen a split second ago. A feedforward `[128, 128]` MLP with no range-reading history cannot remember what it saw after turning away, and the reward penalises flying sideways (`R_LOOK`), which discourages yawing to scan.

## The unexpected clean-flight OOD penalty

The largest and most statistically solid effect in milestone 29 was in the opposite direction of D5:

- On `clean, dense 0.80, calm`, `dead_flagged` dropped to `59.4%` (`50.5%` to `72.5%`) against `73.3%` (`58.0%` to `83.5%`) for `dead_unflagged`: a **`-13.9`-point penalty** (SE 3.4; 34 of 20,000 random deals) from adding the 27-float health flag alone, holding everything else identical.
- On `clean, dense 0.80, wind 20%`, `dead_flagged` dropped to `47.6%` (`40.5%` to `62.5%`) against `57.5%` (`44.5%` to `71.5%`) for `dead_unflagged`: a **`-9.9`-point penalty** (SE 3.3; 212 of 20,000 random deals).
- Meanwhile, `dead_unflagged` itself trailed 5.2M-step `unified` by `-11.0` points calm (`73.3%` vs `84.3%`, 26 of 20,000 deals) and `-11.7` points in 20% wind (`57.5%` vs `69.2%`, 29 of 20,000 deals), reflecting the combined cost of halving the training budget (2.6M vs 5.2M steps) and spending 40% of training flights with dead beams.

Exploratory checks on the 20 training logs (`results/dead_beam_flag/posthoc.md`) rule out simple under-convergence inside the training range:

| Training step | dead_flagged success (%) | dead_unflagged success (%) | dead_flagged reward | dead_unflagged reward |
|---|---|---|---|---|
| 500,000 | 79.8 | 82.7 | 6.56 | 7.66 |
| 1,000,000 | 88.4 | 92.5 | 9.50 | 10.59 |
| 1,500,000 | 93.2 | 93.7 | 10.87 | 11.21 |
| 2,000,000 | 95.5 | 94.6 | 11.57 | 11.50 |
| 2,600,000 | 96.5 | 95.8 | 11.92 | 11.93 |

`dead_flagged` started slightly slower at 0.5M to 1.0M steps, caught up by 1.5M, and finished slightly *higher* in training success (`96.5%` vs `95.8%`, identical reward `11.92` vs `11.93`). Yet when flown out of distribution at density `0.80` with all 27 health flags set to `1.0`, `dead_flagged` crashed on `40.1%` of calm flights vs `26.7%` for `dead_unflagged` and `15.2%` for `unified`. Adding 27 extra inputs (widening the input layer by 28%, from 96 to 123 dims, into a fixed `[128, 128]` MLP) hurt out-of-distribution generalization in dense forest without hurting in-distribution training scores. Why exactly that happens (capacity dilution in the first layer, early-training optimization drag before linear LR decay finishes, or over-parameterized input weights) is untested.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| D1: sparse centre5 beats unflagged >=5 and unified >=8 pts | Wrong | vs unflagged +2.60 (2.4), vs unified +1.15 (3.0) |
| D2: sparse half-fan avg beats unflagged >=4 pts and >=94% | Wrong | 89.1%, vs unflagged +0.33 (1.5) |
| D3: dense 0.50 wind 10% dead avg beats unflagged >=8 and unified >=12 pts | Wrong | vs unflagged +3.85 (3.4), vs unified +1.15 (3.9) |
| D4: unflagged sparse 3-cell avg improves over unified <5 pts | Held | -2.27 (1.4) |
| D5: clean dense 0.80 within 2 pts of unflagged (calm & wind 20%) and within 6 pts of unified (calm) | Wrong | vs uf calm -13.90 (3.4) w20 -9.90 (3.3), vs uni calm -24.90 (2.7) |
| D6: left 5 blocked copes (>=90%) in >=9 of 10 runs | Held | 10 of 10 (mean 98.6%) |
| D7: frozen centre5 no more than 4 pts below unified | Held | +0.20 (1.9) |
| D8: silent unflagged centre5 drops >=5 pts vs truthful flag (paired) | Wrong | -2.80 (0.9) |

Three of eight predictions held. Both pre-registered readouts came out **no**.

## Checks on the numbers

`results/dead_beam_flag/results.jsonl` holds 280 distinct cells, 200 sealed forests each from seed 34,000,000, with every flight ending in exactly one of success, crash, out of bounds or timeout. All 20 training logs (`policies/dead_beam_flag/*.train.log`) reach 2,600,000 steps and record the intended fault, drag, LR schedule, and `--beam-health` flags. Rebuilding `summary.md` with `scripts/dead_beam_flag.py --analyze` matched the saved file byte for byte (`sha256: 938d8edda24d`). Exploratory checks in `results/dead_beam_flag/posthoc.md` were computed solely from the saved results and training logs. 116 of 116 tests pass.

## Limits

- **Feedforward architecture without range memory.** The policy is a `[128, 128]` MLP with no history of past range readings and no recurrent state, so it cannot fuse scans across time even if it yaws to look past a dead sector.
- **2.6M vs 5.2M steps against `unified`.** The causal comparison between `dead_flagged` and `dead_unflagged` is matched at 2.6M steps, while `unified` trained for 5.2M steps with `blocked_edge` only. Whether 5.2M steps or a wider network would close part of the `-13.9`-point clean OOD gap is untested.
- **Reward discourages scanning.** The existing `R_LOOK` term penalises flying sideways relative to velocity, which may discourage active yaw scanning when centre beams are dead (untested).
- **Same platform limits.** Linear drag only (`0.25 s^-1`), exact policy velocity, ten runs per arm, 21 forward beams, simulation only.

## What can be claimed now

- In simulation with linear aerodynamic drag (`0.25 s^-1`), 70 ms motor lag, and `AccelWindEstimator(0.3, 0.2, 0.2)`, appending a 27-float per-beam health flag to the feedforward `unified` policy (2.6M steps, `mixed_dead_blocked`, linear LR decay) **does not unlock dead-beam tolerance**: across five dead-beam conditions (`left_half`, `right_half`, `centre5` at density `0.15` calm, and `centre5`, `left_half` at density `0.50` wind 10%), `dead_flagged` gained only `-1.7` to `+4.0` points over matched `dead_unflagged` (all within chance).
- Adding the 27-float health flag caused a large clean dense-forest OOD penalty: `-13.9` points in calm air (`59.4%`, `50.5%` to `72.5%` vs `73.3%`, `58.0%` to `83.5%`; SE 3.4, 34 of 20,000 deals) and `-9.9` points in 20% wind (`47.6%`, `40.5%` to `62.5%` vs `57.5%`, `44.5%` to `71.5%`; SE 3.3, 212 of 20,000 deals), even though `dead_flagged` matched or slightly exceeded `dead_unflagged` inside the training range (`96.5%` vs `95.8%`).
- `dead_flagged` did use the flag slightly on `centre 5 dead` (forcing `flag=1` dropped success by `-2.8` points, SE 0.9, worse in 8 of 10 runs, short of the 5-point D8 bar), and kept blocked-beam tolerance intact (`98.6%`, 10 of 10 runs).
- The standing milestone 9 / milestone 13 explanation ("observability alone explains why dead beams fail") is refuted for this feedforward MLP architecture. `unified` (M25 last snapshot) remains the best usable policy.

## What cannot be claimed

- That a per-beam health flag cannot help a recurrent policy, a policy with range-reading history, or a larger network trained longer (none of those was tested).
- That dead-beam tolerance is impossible in general, or that the `-13.9`-point clean OOD penalty is proven to come from input-layer width rather than training-budget interaction (untested).
- Anything about real flight hardware.

## Questions to be ready for

- **Why did `dead_flagged` lose 13.9 points in clean dense forest when all 27 flags are just `1.0`?** In-distribution training curves rule out failure to converge (`96.5%` vs `95.8%` at 2.6M steps). Adding 27 extra inputs (96 to 123 dims) into a fixed `[128, 128]` MLP with 2.6M steps appears to hurt out-of-distribution generalization at density 0.80, though the exact mechanism (first-layer capacity dilution vs slower early learning under linear LR decay) is untested.
- **If a per-beam health flag does not fix dead beams, what would?** A dead sector is a genuine blind spot, not a false obstacle. Closing a blind spot likely requires temporal memory of range scans (e.g., a recurrent policy or range-reading history) combined with active scanning (yawing healthy beams across the dead sector), rather than a single-frame validity bit on a memoryless MLP.
- **What is next?** Either tightening milestone 28's three-way wind fault isolation (shorter warm-up and stronger dual-fault gating on a fresh sealed seed), or testing a recurrent / range-history policy for dead beams (and eventually the 5-beam hardware range deck, which stays on hold).
