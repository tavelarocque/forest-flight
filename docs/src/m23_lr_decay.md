# M23: A decaying learning rate and late-training wander

_forest-flight walkthrough, milestone 23. Across milestones 9 to 17, dense-forest skill wandered widely late in training while average performance flattened out, leaving the final snapshot 13.2 points below the snapshot chosen by validation in milestone 17. This milestone made one single change to milestone 17's 5.2-million-step recipe: decaying the PPO learning rate linearly from 3e-4 to 0. On the reused milestone 17 forests, the final snapshot jumped from 53.1% to 70.3% in a 10% wind (+17.2 points) and from 63.0% to 81.8% in calm air (+18.8 points), and the gap between chosen and last snapshot collapsed from +13.2 to +0.2 points. Seven of eight predictions held; R1 missed its 3-point step-change bar by 0.30 points (5.0 vs 7.7), so the first readout is strictly no while the second readout ("removes the need for checkpoint selection") is yes._

## The question

Milestone 17 trained ten runs for 5.2 million steps (twenty snapshots) with a constant learning rate (`3e-4`) and found that mean dense-forest success in a 10% wind plateaued at 56% from the eighth snapshot onward. Inside each run, however, performance still jumped by 7.7 points on average from one snapshot to the next in the second half of training (snapshots 11 to 20) and spanned 26.1 points from lowest to highest. Keeping the final snapshot gave 53.1%, 13.2 points below keeping the snapshot chosen on validation forests (66.4%).

A standing guess in the project notes was that keeping the learning rate constant caused that late-training wander. This milestone tests that guess with one single change: linearly decaying the learning rate from `3e-4` to `0` over the 5.2 million steps (`--lr-schedule linear` in `scripts/train.py`).

## What was trained and how it was scored

Ten new runs (`linear_lr`, seeds 14000 to 14900, 5.2 million steps, 20 snapshots each) used the exact milestone 17 recipe (blocked beams, eight past commands, wind drawn from 0 to 15% of weight, motor lag drawn from 30 to 130 ms) with `--lr-schedule linear`. They are compared against milestone 17's ten constant-LR runs (`constant_lr`, seeds 8000 to 8900) read from `results/long_training/results.jsonl`.

Milestone 17's validation forests (from seed 17,000,000) and test forests (from seed 18,000,000, 200 forests per test cell, 50 per blocked-sensor validation gate) were reused on purpose so the comparison is free of forest-to-forest variation. As in milestone 21, those forests are not sealed (milestone 17's numbers on them were already known), while the new runs never saw them during training. Every one of the 200 new snapshots flew the three validation cells and the two primary dense-forest test cells (`wind 10%` and `calm`), and each run's chosen and last snapshots flew the remaining four milestone 17 test cells (1,068 cells in all).

## What linear learning-rate decay did

| Group | Snapshot | Dense, wind 10% | Dense, calm | Sparse, wind 10% | Dense, wind 20% | Left 5 blocked, wind 10% | Dense, calm, lag 110 ms |
|---|---|---|---|---|---|---|---|
| Constant LR (M17, 10) | Chosen | 66.4 | 75.5 | 99.0 | 43.5 | 98.3 | 74.0 |
| Constant LR (M17, 10) | Last snapshot | 53.1 | 63.0 | 98.1 | 35.0 | 96.2 | 57.1 |
| Linear LR decay (10) | Chosen | 70.6 | 83.5 | 99.0 | 48.4 | 99.3 | 78.8 |
| Linear LR decay (10) | Last snapshot | 70.3 | 81.8 | 99.1 | 48.0 | 99.2 | 74.9 |

Success in percent, mean of ten runs per group on 200 reused test forests per cell (seed 18,000,000), 70 ms of motor lag unless stated.

Because density 0.80 is outside the training range, individual runs still spread across a range. Across the ten `linear_lr` runs: chosen in 10% wind ran from 59.5% to 82.0% (sd 7.0), last snapshot in 10% wind from 60.5% to 82.0% (sd 7.9), chosen in calm air from 73.5% to 93.5% (sd 5.5), and last snapshot in calm air from 73.0% to 93.5% (sd 7.8).

![Left: mean dense-forest success across snapshots 1 to 20 in 10% wind (solid, with SE band) and calm air (dashed) for constant LR vs linear LR decay. Right: last snapshot vs chosen snapshot across four dense-forest conditions.](docs/figures/m23_lr_decay.png)

## The final snapshot caught up with the chosen one

The headline result is the collapse of the selection gap. Under a constant learning rate, keeping the final snapshot gave 53.1% in 10% wind, 13.2 points behind the chosen snapshot (66.4%). Under linear learning-rate decay, the final snapshot reached 70.3% (+17.2 points over `constant_lr`, SE 4.1; 11 of 20,000 random deals) and the chosen snapshot reached 70.6% (+4.2 over `constant_lr`, SE 3.2). The gap between chosen and last snapshot fell from +13.2 (SE 4.7) to +0.2 (SE 1.2; 48 of 20,000 random deals). In calm air, the final snapshot rose from 63.0% to 81.8% (+18.8, SE 5.1; 17 of 20,000 random deals).

The second pre-registered readout ("linear learning-rate decay removes the need for checkpoint selection", requiring R3 and a `chosen minus last` gap of at most 3 points in 10% wind) came out **yes**.

Two things happened at once. First, instead of flattening out at snapshot 8 as `constant_lr` did (56.0% at snapshot 8 to 53.1% at snapshot 20), `linear_lr` kept climbing all the way to snapshot 19 and 20 (52.0% at snapshot 8, 61.1% at snapshot 11, 67.7% at snapshot 18, 70.5% at snapshot 19, 70.3% at snapshot 20). Second, because performance rose toward the end instead of oscillating around a flat mean, the staged rule kept late snapshots in most runs (snapshots 17 to 20 in seven of ten runs, and snapshot 20 itself in three).

## Late-training wander: R2 held, R1 missed by 0.30 points

In the second half of training (snapshots 11 to 20, density 0.80, wind 10%), `linear_lr` cut the within-run max-minus-min span from 26.1 (SE 3.2) to 17.2 (SE 1.6), a reduction of 8.95 points (SE 3.6, clearing R2's 8-point bar; 218 of 20,000 random deals). Mean absolute step-to-step change dropped from 7.7 (SE 0.6) to 5.0 (SE 0.5), a reduction of 2.70 points (SE 0.8; 53 of 20,000 random deals).

R1 required a reduction of at least 3.0 points, so R1 missed by 0.30 points and is scored **Wrong**. Because the first pre-registered readout ("a constant learning rate is a major cause of late-training wander") required both R1 and R2 to hold, that readout is strictly **no**.

Exploratory quarter-by-quarter numbers explain why R1 sat just under 3 points: during snapshots 11 to 15, `linear_lr` was still climbing (`|step|=6.2`, span `13.0`), whereas in snapshots 16 to 20, as the learning rate approached zero, `|step|` fell to `4.4` (vs `7.2` for `constant_lr`) and span fell to `10.6` (vs `17.9`). That split was computed after the results and is exploratory.

## Wind gap and fault skill

As predicted by R8, a 10% wind still cost `linear_lr`'s chosen snapshot 12.85 points (SE 1.2, paired) against calm air (83.5% calm vs 70.6% wind 10%). Better optimization lifts both calm and windy flying together, confirming milestone 18's finding that not knowing the wind is the wind bottleneck. Sparse-forest skill (99.0%) and blocked-sensor coping (10 of 10 runs, 99.3%) remained intact (R7 held).

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| R1: second-half mean abs(step change) in 10% wind at least 3 points smaller than constant_lr | Wrong | +2.70 (0.8): 5.0 vs 7.7 |
| R2: second-half span (max-min) in 10% wind at least 8 points smaller than constant_lr | Held | +8.95 (3.6): 17.2 vs 26.1 |
| R3: final snapshot beats constant_lr's final snapshot by at least 6 points in 10% wind | Held | +17.20 (4.1): 70.3% vs 53.1% |
| R4: chosen minus last gap in 10% wind at least 5 points smaller than constant_lr | Held | +13.00 (4.8): +0.2 vs +13.2 |
| R5: chosen snapshot no more than 3 points below constant_lr in 10% wind | Held | +4.20 (3.2): 70.6% vs 66.4% |
| R6: final snapshot beats constant_lr's final snapshot by at least 5 points in calm air | Held | +18.80 (5.1): 81.8% vs 63.0% |
| R7: chosen snapshot keeps at least 97% sparse 10% wind and copes left-blocked in at least 9 of 10 runs | Held | 99.0%, 10 of 10 |
| R8: 10% wind still costs chosen snapshot at least 6 points against calm air (paired) | Held | 12.85 (1.2) |

Seven of eight. Readouts: a constant learning rate is a major cause of late-training wander (R1 and R2), **no** (R1 missed by 0.30 points); linear learning-rate decay removes the need for checkpoint selection (R3 and chosen minus last <= 3), **yes** (last +17.2, chosen minus last +0.2 SE 1.2).

## Checks on the numbers

`results/lr_decay/results.jsonl` holds 1,068 distinct cells (1,000 all-snapshot cells plus 68 chosen/last secondary cells), validation from seed 17,000,000 and test from seed 18,000,000, with every flight ending in exactly one of success, crash, out of bounds or timeout. All ten training logs reach 5,200,000 steps and record `learning rate: 0.0003 (linear)`. File timestamps span 22:31 on Nov 28 to 01:53 on Nov 29 (3.37 hours overnight, uninterrupted). Rebuilding `summary.md` with `scripts/lr_decay.py --analyze` matched the saved file byte for byte, and an independent rescoring script matched every figure and verdict to the last digit. 97 of 97 tests pass.

## Limits

- **Reused forests.** Milestone 17's validation and test forests were reused on purpose to eliminate forest-to-forest variation; they are not sealed.
- **One schedule and one recipe.** Only linear decay from `3e-4` to `0` over 5.2 million steps on the milestone 17 recipe (no velocity history, no wind input, no air drag) was tested. Whether linear decay gives the same lift on the both-inputs recipe or at 2.6 million steps is untested.
- **Same platform limits.** Ten runs per group, 21 forward beams, more spare thrust than figures reported for the real vehicle, simulation only.

## What can be claimed now

- On the reused milestone 17 forests in simulation (70 ms motor lag, no air drag, no wind input), linearly decaying the PPO learning rate from `3e-4` to `0` over 5.2 million steps raised the final snapshot's dense-forest success from 53.1% to 70.3% in a 10% wind (60.5% to 82.0% across ten runs; +17.2, SE 4.1) and from 63.0% to 81.8% in calm air (73.0% to 93.5%; +18.8, SE 5.1), and reduced the gap between chosen and final snapshots from +13.2 to +0.2 points (SE 1.2).
- On this recipe and budget, linear learning-rate decay removes the need for checkpoint selection (pre-registered readout: yes), while still leaving a 12.9-point wind cost against calm air.

## What cannot be claimed

- That the pre-registered wander readout passed. R1 missed its 3-point step-change bar by 0.30 points (5.0 vs 7.7), so Readout 1 is strictly no.
- That linear LR decay eliminates run-to-run spread: across ten runs, final snapshots still span 60.5% to 82.0% in 10% wind (sd 7.9) and 73.0% to 93.5% in calm air (sd 7.8).
- That the same gain automatically transfers to the both-inputs recipe or to real hardware. That has not been tested.

## Questions to be ready for

- **Does this undo the checkpoint selection work from milestones 10 to 13?** No. Checkpoint selection solved a real problem under the constant-LR recipe and showed why late-training drift mattered. Linear LR decay addresses the root optimization cause on this 5.2M-step recipe so the final snapshot reaches 70.3% without needing validation selection at the end.
- **Why did R1 miss if the final snapshot jumped by 17 points?** Because `linear_lr` was still actively climbing during snapshots 11 to 15 (mean `|step|=6.2`), and the pre-registration averaged over all of snapshots 11 to 20. In snapshots 16 to 20, `|step|` fell to 4.4 vs 7.2.
- **What is next?** Combining the best pieces (both inputs + linear LR decay, or guarding against actively wrong wind inputs as found in milestone 22), while keeping the five-direction range deck model and hardware path on hold.
