# Milestone 33: Recurrent LSTM policy (RecurrentPPO) for dead range beams

Written and committed before any run starts.

## Question

Milestones 29, 31, and 32 (Track A) tested three approaches to dead range beams (which
read `4.0 m` like open air) on the feedforward `[128, 128]` MLP:

- Milestone 29 added a 27-float per-beam health flag (`123` obs floats): `-1.7` to `+4.0`
  points on dead beams (within chance) and `-13.9` calm / `-9.9` wind 20% in clean dense
  forest.
- Milestone 31 stacked 4 past strided range frames (`204` obs floats): no dead-beam gain,
  `-33.4` calm / `-27.4` wind 20% in clean dense forest, and `+1.6` points when past
  frames were overwritten with the current frame (past frames went unused).
- Milestone 32 (Track A) ran a zero-shot `RangeMemoryFilter` in front of the `96`-float
  `unified` MLP: `-4.25` points in clean dense windy forest and no reliable half-fan gain
  (`+3.70` left, `-2.10` right).

Together, milestones 29 and 31 showed that widening the raw input vector of this
feedforward MLP destroys clean dense-forest out-of-distribution generalization. This
milestone tests whether keeping the exact compact `96`-float `unified` observation while
replacing the feedforward `[128, 128]` MLP with a recurrent LSTM policy (`RecurrentPPO`,
`MlpLstmPolicy`, `lstm_hidden_size=128`, `n_lstm_layers=1`, `enable_critic_lstm=True`,
post-LSTM `pi=[128]`, `vf=[128]`) unlocks dead-beam and frozen-beam tolerance without
incurring the clean dense-forest OOD collapse.

## Setup

One new ten-run arm is trained for `2,600,000` steps with linear learning-rate decay
(`3e-4` to `0`) on the identical `mixed_dead_blocked` recipe used by milestone 29's
`dead_unflagged` control (`--motor-lag 0.03 0.13`, `--action-history 8`,
`--wind 0.0 0.15`, `--velocity-history 8`, `--show-wind`, `--wind-source truth`,
`--wind-blank 0.2`, `--drag 0.25`, `--lr-schedule linear`, `96` obs floats), changing
only the policy architecture to `--recurrent` (`RecurrentPPO` with `MlpLstmPolicy`,
`lstm_hidden_size=128`, `n_lstm_layers=1`, `net_arch=dict(pi=[128], vf=[128])`,
`log_std_init=-1.0`, `n_steps=1024` across 8 envs = `8192` steps/update,
`batch_size=1024`, `n_epochs=5`, `gamma=0.99`, `gae_lambda=0.95`, `ent_coef=0.0`):

- `recurrent_mem` (10 new runs, seeds `19000, 19100, ..., 19900`, `2.6M` steps):
  `RecurrentPPO` (`MlpLstmPolicy`), `96`-float observation.
- `dead_unflagged` (10 existing M29 runs, seeds `17000..17900`, `2.6M` steps): matched
  feedforward `[128, 128]` control with identical training recipe, observation, and
  budget.
- `unified` (10 existing M25 runs, seeds `15000..15900`, `5.2M` steps, last snapshot):
  clean-flight and blocked-beam reference.

All three groups fly 200 sealed test forests per cell from seed `38,000,000` under
`70 ms` motor lag, linear aerodynamic drag `0.25 s^-1`, and
`AccelWindEstimator(0.3, 0.2, 0.2)` (280 cells total: 9 shared cells across all three
groups plus 1 hidden-state reset ablation cell for `recurrent_mem`).

## Test cells

1. `left half dead, sparse 0.15, calm`
2. `right half dead, sparse 0.15, calm`
3. `centre 5 dead, sparse 0.15, calm`
4. `centre 5 dead, dense 0.50, wind 10%`
5. `left half dead, dense 0.50, wind 10%`
6. `centre 5 frozen (1.0 s), sparse 0.15, calm`
7. `left 5 blocked, sparse 0.15, wind 10%`
8. `clean, dense 0.80, calm`
9. `clean, dense 0.80, wind 20%`
10. (`recurrent_mem` only) `centre 5 dead, reset memory, sparse 0.15, calm`: at every
    control step during the flight, the LSTM hidden state is reset (`state=None`,
    `episode_start=True`) so temporal memory across steps is removed while keeping the
    weights and observations identical.

## Pre-registered predictions

- **L1 (sparse centre-5 dead):** `recurrent_mem` beats `dead_unflagged` by at least `+5.0`
  points AND beats `unified` by at least `+5.0` points on `centre 5 dead, sparse 0.15, calm`.
- **L2 (sparse half-fan dead):** on the mean of `left_half` and `right_half` (0.15 calm),
  `recurrent_mem` beats `dead_unflagged` by at least `+4.0` points AND reaches at least `93.0%`.
- **L3 (dense windy dead beams):** on the mean of `centre5` and `left_half` at density
  `0.50`, wind `10%`, `recurrent_mem` beats `dead_unflagged` by at least `+6.0` points AND
  beats `unified` by at least `+6.0` points.
- **L4 (frozen beams):** on `centre 5 frozen (1.0 s), sparse 0.15, calm`, `recurrent_mem`
  beats `dead_unflagged` by at least `+4.0` points.
- **L5 (clean dense-forest preservation):** on `clean, dense 0.80, calm` and
  `clean, dense 0.80, wind 20%`, `recurrent_mem` stays within `5.0` points of
  `dead_unflagged` in both conditions (avoiding M29's `-13.9` / `-9.9` and M31's
  `-33.4` / `-27.4` OOD penalties).
- **L6 (blocked-beam preservation):** on `left 5 blocked, sparse 0.15, wind 10%`,
  `recurrent_mem` copes (`>=90%`) in at least 9 of 10 runs.
- **L7 (control replication on new sealed seed):** `dead_unflagged` improves over
  `unified` by less than `+5.0` points on the sparse 3-cell dead average (`left_half`,
  `right_half`, `centre5`).
- **L8 (LSTM hidden-state ablation, paired):** resetting the LSTM hidden state every step
  (`reset memory`) during `centre 5 dead, sparse 0.15, calm` drops `recurrent_mem` by at
  least `3.0` points relative to stateful rollout.

## Decision readouts

1. **Recurrent LSTM memory on the compact 96-float observation unlocks dead-beam
   tolerance across sparse and dense windy forests without severely hurting clean
   dense-forest flight or blocked-beam tolerance:** supported if `L1`, `L2`, `L3`, `L5`,
   and `L6` all hold.
2. **`recurrent_mem` genuinely relies on its recurrent hidden state across steps rather
   than single-frame features alone:** supported if `L8` holds.

## Scope and limits

Simulation only, linear drag only (`0.25 s^-1`), exact policy velocity, 21 forward beams,
2.6M training steps for `recurrent_mem` and `dead_unflagged` vs 5.2M for `unified`, ten
runs per group. C++20 LSTM inference is not ported in this milestone and waits on whether
the recurrent policy clears the pre-registered bars. The five-direction range deck model
and hardware path remain on hold.
