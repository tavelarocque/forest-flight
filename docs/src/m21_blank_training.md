# M21: Blank flights without noise

_forest-flight walkthrough, milestone 21. In milestone 20, a policy with both the velocity history and the wind input did better when trained on the true wind than when trained on the noisy estimate with one flight in five blank, by 5.5 to 7.5 points wherever it had an input. This milestone separated those two changes by training one new group on the true wind with one flight in five blank and no estimate. On the reused milestone 20 test forests, the new group sits near the group trained on the true wind and 4.6 points above the group trained on the estimate, so the pre-registered readout points to the noise in the estimate as the main cost, as weak evidence. Seven of eight predictions held; the one that missed showed that blank flights did not reduce how much a missing input costs._

## The question

Milestone 20 left an unpredicted gap. Both new groups saw the 160 ms velocity history and the wind input, and both were chosen and tested with the wind estimate at 0.02 m/s. Yet the group trained on the true wind (`both_truth`) beat the group trained on the estimate (`both_estimate`) in every condition with an input: 5.5 points in calm air, 6.9 in a 10% wind, 6.0 in a 20% wind and 7.5 with motors at 110 ms, an average gap of 6.5 points (standard error 3.3).

Two things had changed together in `both_estimate`: its wind input held the noisy estimate (velocity error drawn between 0 and 0.05 m/s per flight) and one training flight in five had the input blank from start to end. Either could have made training harder. This milestone separates the two by training one new group with the second change only: the true wind on four flights in five, and a blank input on one flight in five, with no estimator noise.

## What was trained and how it was scored

Nothing changed in the environment or in `scripts/train.py`. Ten new runs (`truth_blank`, seeds 13000 to 13900) used the exact recipe of milestone 20's `both_truth` (blocked beams, eight past commands, eight velocities shown, wind input shown, wind up to 15% of weight, motor lag 30 to 130 ms, 2.6 million steps, ten snapshots each), with `--wind-blank 0.2`.

Every snapshot flew milestone 20's validation forests (from seed 25,000,000) with the wind estimate at 0.02 m/s, and the staged rule of milestone 15 kept one snapshot per run. Every run had snapshots passing both blocked-sensor checks. The kept snapshots then flew milestone 20's ten test cells on the same test forests (from seed 26,000,000, 200 forests per cell). The earlier groups were read from `results/both_inputs/` at the snapshots milestone 20 used and were not flown again.

Reusing milestone 20's forests was fixed in advance. Milestone 19 showed that a single setting can move by about 3 points between sets of 200 forests, and the gap being split here is only 6.5 points. Comparing on the same forests removes that variation, at the cost that those forests are not sealed: the scores of the milestone 20 groups on them were already known when this pre-registration was written. The new group never saw them during training or selection.

The main quantity for the predictions and readouts is the **average with an input**: for each run, the mean of its success at density 0.80 across four conditions flown with the 0.02 m/s estimate (calm air, wind 10%, wind 20% and wind 10% with motors at 110 ms), then averaged over the ten runs.

## What the new group did

| Group | Calm | Wind 10% | Wind 20% | Wind 20%, error 0.05 m/s | Wind 20%, true wind | Wind 20%, input blank | Wind 10%, motors 110 ms | Average with an input |
|---|---|---|---|---|---|---|---|---|
| Ordinary (20) | 70.5 | 60.5 | 38.0 | | | (38.0) | | |
| Velocity history (10) | 74.8 | 67.7 | 48.3 | | | (48.3) | 63.0 | 63.5 |
| Wind input, trained on the truth (10) | 70.6 | 66.3 | 53.1 | 53.5 | 62.4 | 22.0 | 60.9 | |
| Both, trained on the truth (10) | 79.6 | 77.1 | 62.9 | 64.0 | 68.1 | 40.7 | 72.8 | 73.1 |
| Both, trained on the truth with blank flights (10) | 79.0 | 73.6 | 63.0 | 62.9 | 67.2 | 41.4 | 69.1 | 71.2 |
| Both, trained on the estimate (10) | 74.0 | 70.2 | 56.9 | 57.4 | 62.0 | 41.7 | 65.3 | 66.6 |

Success in percent at density 0.80, mean over the runs of each group, 200 forests per run per condition (reused from milestone 20, seed 26,000,000), 70 ms of motor lag unless stated. The wind input is the estimate from a velocity with 0.02 m/s of error unless the column says otherwise. Bracketed numbers belong to groups with no wind input. In sparse forest with a 10% wind, `truth_blank` averaged 99.6% (98.5% to 100.0%).

Density 0.80 is outside the training range, so single runs still spread across a wide range. Across the ten `truth_blank` runs, success went from 72.0% to 88.5% in calm air (standard deviation 5.5), 56.5% to 77.0% in a 20% wind (sd 6.6), 35.0% to 49.0% with the input blank in a 20% wind (sd 4.3), and 66.0% to 81.0% on the average with an input (sd 5.2). For comparison, `both_truth` spanned 52.2% to 83.8% (sd 9.2) on the average with an input, and `both_estimate` spanned 59.9% to 74.1% (sd 4.6).

![Left: the velocity history and the three both-input groups across the four conditions in the average, with standard errors over runs. Right: each run's average with an input, with the group mean and standard error.](docs/figures/m21_blank.png)

## Noise in the estimate, not blank flights, is the main suspect

On the average with an input, `truth_blank` scores 71.2% (standard error 1.6), against 73.1% (2.9) for `both_truth` and 66.6% (1.5) for `both_estimate`. That puts `truth_blank` 4.6 points above `both_estimate` (standard error 2.2) and 1.9 points below `both_truth` (3.4).

The pre-registered readout asked whether `truth_blank` was at least 3 points above `both_estimate` and no more than 3 points below `both_truth`. Both bars cleared, so the readout says yes: the noise in the estimate, not the blank flights, is what cost `both_estimate` its skill.

As the pre-registration stated in advance, each bar is only about one standard error, so this is weak evidence rather than a settled proof. In 20,000 random deals of the runs, gaps as large as +4.6 between `truth_blank` and `both_estimate` appear 1,108 times (about 5.5% of deals), and gaps as large as -1.9 between `truth_blank` and `both_truth` appear 11,633 times. Across the four individual conditions, `truth_blank` is ahead of `both_estimate` in every one (+4.9 calm, +3.4 in 10% wind, +6.1 in 20% wind, +3.8 at 110 ms) and essentially tied with `both_truth` in calm air (-0.6) and 20% wind (+0.1), while sitting a few points lower in 10% wind (-3.5) and at 110 ms (-3.8). A small cost from blank flights is still possible, but the bulk of the milestone 20 drop tracks the noisy estimate.

## Blank flights did not reduce reliance on the wind input

The one prediction that missed was G4. In milestone 20, a blank input in a 20% wind cost `both_estimate` 15.2 points against the estimate, paired policy by policy, compared with 22.1 points for `both_truth`. I expected blank flights in training to explain that difference, so G4 predicted that `truth_blank`'s paired blank cost would be at least 3 points smaller than `both_truth`'s.

It was not. In a 20% wind, a blank input cost `truth_blank` 21.6 points (standard error 1.9), against 22.1 (2.5) for `both_truth`, a difference of 0.55 points (standard error 3.1). With the input blank in a 20% wind, all three both-input groups land in the same place: 40.7% (`both_truth`), 41.4% (`truth_blank`) and 41.7% (`both_estimate`).

That clarifies what happened in milestone 20. `both_estimate`'s smaller paired drop (15.2 points) did not happen because blank flights taught it to fly better without an input. It happened because `both_estimate` scored lower when it had the estimate (56.9% against 62.9% and 63.0%) and landed at the same 41% floor when the input went blank. One blank flight in five on the true wind neither hurt clean-wind flying (G8: 67.2% against 68.1% when told the true wind in a 20% wind) nor improved blank-input flying.

## Exploratory notes

None of the following was pre-registered.

- **Run-to-run consistency.** In milestone 20, `both_estimate` had about half the standard deviation of `both_truth` across runs (4.6 against 9.2 on the average with an input). Here `truth_blank` is nearly as tight (sd 5.2, range 66.0% to 81.0%), and its worst run is 13.8 points above `both_truth`'s worst run (52.2%) and 6.1 points above `both_estimate`'s (59.9%). Whether blank flights narrow the spread between runs or this is chance in ten runs is untested.
- **Milestone 20's first readout.** Applied afterwards to `truth_blank`, every bar of milestone 20's "best usable recipe" readout clears: +4.2 calm, +5.9 in 10% wind, +6.1 at 110 ms, +14.7 in 20% wind (against the velocity history), and 41.4% blank at 20% wind against 38.0% for the ordinary policy. Because this test was run on reused forests and was not pre-registered for `truth_blank`, it is not a replacement headline result.
- **How flights end.** At density 0.80, almost every failed flight of `truth_blank` is a crash: 21.1% calm, 26.4% in 10% wind, 36.9% in 20% wind and 58.4% with the input blank in 20% wind, with 0.0% to 0.2% out of bounds and no timeouts.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| G1: `truth_blank` at least 3 points above `both_estimate` on the average with an input | Held | +4.56 (2.2) |
| G2: `truth_blank` no more than 3 points below `both_truth` on the average with an input | Held | -1.94 (3.4) |
| G3: input blank in a 20% wind, `truth_blank` no more than 5 points above `both_truth` | Held | +0.70 (2.8) |
| G4: paired cost of a blank input at 20% wind at least 3 points smaller for `truth_blank` than for `both_truth` | Wrong | +0.55 (3.1): 21.6 against 22.1 |
| G5: `truth_blank` at least 8 points above the velocity history in a 20% wind | Held | +14.70 (3.1) |
| G6: `truth_blank` no more than 3 points below the velocity history in calm air | Held | +4.15 (3.3) |
| G7: at least 97% in sparse forest with wind, copes with a blocked left sensor in at least 9 of 10 runs | Held | 99.6%, 10 of 10 |
| G8: told the true wind in a 20% wind, `truth_blank` no more than 3 points below `both_truth` | Held | -0.90 (4.1) |

Seven of eight. Standard errors in brackets are for the difference between two separate groups of ten runs. The three readouts on the average with an input (`truth_blank` 71.2, `both_truth` 73.1, `both_estimate` 66.6): noise in the estimate is what cost `both_estimate` its skill, **yes** (+4.6 and -1.9); blank flights are what cost it, **no**; unresolved, **no**. As pre-registered, each readout's bars are about one standard error, so this is weak evidence.

## Checks on the numbers

The results file `results/blank_training/results.jsonl` holds 400 distinct cells (300 validation from seed 25,000,000 and 100 test from seed 26,000,000), with every flight ending in exactly one of success, crash, out of bounds or timeout. All ten training logs reach 2,600,000 steps and record `wind_source='truth'`, `wind_blank=0.2`, eight velocities shown and the usual blocked-beam, wind and wide-lag recipe. File timestamps span 13:09 to 14:21 on Nov 28 (about 1.2 hours from the first saved snapshot to the summary, about 1.3 hours from the 13:01 start), uninterrupted. The setup commit (`a6f5901`) was pushed to GitHub before the run started. Rebuilding the summary with `scripts/blank_training.py --analyze` matched the saved `summary.md` byte for byte, and an independent rescoring script reading the raw JSONL files matched every figure and verdict in the scorecard to the last digit.

## Limits

- **Reused forests.** Milestone 20's validation and test forests were reused on purpose to eliminate forest-to-forest variation when splitting a 6.5-point gap. They are not sealed.
- **Weak statistical separation.** Ten runs per group leave standard errors of 2 to 4 points on the average with an input. The milestone 20 comparison groups were not retrained, so their run-to-run draw is fixed.
- **No fourth corner.** Training with estimator noise and no blank flights was not run. The conclusion that noise drove the cost rests on blank flights alone not reproducing the drop.
- **Simulator limits unchanged.** No air drag (so the wind estimate is exact up to velocity noise by construction), independent velocity noise chosen by hand, blank input all or nothing for a whole flight, 21 forward beams, and more spare thrust than figures reported for the real vehicle.

## What can be claimed now

- On the reused milestone 20 test forests in a simulator with no air drag, training a both-inputs policy on the true wind with one flight in five blank gives an average with an input of 71.2% (66.0% to 81.0% across ten runs), 4.6 points above `both_estimate` (66.6%, 59.9% to 74.1%) and 1.9 points below `both_truth` (73.1%, 52.2% to 83.8%). This provides weak evidence that the noisy estimate in training, rather than the blank flights, is what cost `both_estimate` its skill.
- One blank flight in five on the true wind does not reduce the paired cost of a missing wind input in a 20% wind (21.6 points against 22.1 for `both_truth`) and does not hurt performance when given the true wind (67.2% against 68.1%).

## What cannot be claimed

- That the noise explanation is proven beyond chance. The readout bars are about one standard error, and random deals match the +4.6 gap between `truth_blank` and `both_estimate` 1,108 times in 20,000.
- That `truth_blank` is established as a new headline best recipe on sealed forests. Its test forests were reused from milestone 20.
- That blank flights narrow run-to-run spread. The tighter standard deviation (5.2 against 9.2) was observed after the fact in ten runs and was not tested.
- Anything about real air, real wind or real hardware. This is navigation in simulation, with no air drag and a richer sensor than the real vehicle's.

## Questions to be ready for

- **So why did training on the noisy estimate hurt?** The policy gets a wind signal that jitters randomly around the true wind on every step. That noise appears to slow or cap learning without teaching the policy to tolerate more noise at test time (milestone 20, F6). Training on the clean wind and flying with the estimate at test time avoided that cost.
- **If `truth_blank` did not help with blank flights, why include blank flights at all?** On these numbers, you would not include them for blank-input resilience: `both_truth` and `truth_blank` both score 41% with a blank input. The only hint in favour of `truth_blank` is its tighter spread across runs, which is exploratory and untested.
- **Why reuse milestone 20's forests instead of drawing fresh ones?** Because milestone 19 showed 200-forest sets can shift a score by 3 points, which is half the 6.5-point gap we were trying to split. Reusing the forests keeps the comparison paired on the exact same obstacle courses, and we disclose that they are not sealed.
- **What is next?** Add air drag to the simulator and replace velocity differencing with an accelerometer-based wind estimate, so the estimator is tested in a simulator where wind is no longer the only leftover force. The five-direction range deck model and hardware path remain on hold.
