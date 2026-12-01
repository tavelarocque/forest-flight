# Milestone 31: Temporal range-reading memory for dead range beams

Written and committed before any run starts.

## Question

Milestone 29 refuted the observability-only hypothesis for dead range beams on a
feedforward MLP: adding a 27-float per-beam health flag (`beam_health=True`) gave `-1.7`
to `+4.0` points over the matched unflagged control on dead beams (all within chance)
while costing `-13.9` points calm and `-9.9` points in 20% wind in clean dense forest.
A dead sector is a physical blind spot in a single frame: knowing a beam is dead does not
tell a memoryless policy where a tree passed through neighboring live beams a fraction of
a second earlier.

This milestone tests whether giving the policy short-term temporal range memory
(`range_history=5, range_history_stride=6`: the current range frame plus 4 past frames at
`-0.12 s, -0.24 s, -0.36 s, -0.48 s`, spanning `0.48 s` or `~1.2 m` at `2.5 m/s`),
without any external health flag, unlocks dead-beam tolerance and frozen-beam detection
without incurring milestone 29's clean dense-forest penalty.

## Setup

One new ten-run arm is trained for `2,600,000` steps with linear learning-rate decay
(`3e-4` to `0`) on the identical `mixed_dead_blocked` recipe used by milestone 29's
`dead_unflagged` control (`--motor-lag 0.03 0.13`, `--action-history 8`,
`--wind 0.0 0.15`, `--velocity-history 8`, `--show-wind`, `--wind-source truth`,
`--wind-blank 0.2`, `--drag 0.25`, `--lr-schedule linear`), adding only
`--range-history 5 --range-history-stride 6`:

- `range_mem` (10 new runs, seeds `18000, 18100, ..., 18900`, `2.6M` steps): strided
  range-reading history, no health flag.
- `dead_unflagged` (10 existing M29 runs, seeds `17000..17900`, `2.6M` steps): matched
  control with identical training recipe and budget, single range frame.
- `unified` (10 existing M25 runs, seeds `15000..15900`, `5.2M` steps, last snapshot):
  clean-flight and blocked-beam reference.

All three groups fly 200 sealed test forests per cell from seed `36,000,000` under
`70 ms` motor lag, linear aerodynamic drag `0.25 s^-1`, and
`AccelWindEstimator(0.3, 0.2, 0.2)` (280 cells total: 9 shared cells across all three
groups plus 1 memory-ablation cell for `range_mem`).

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
10. (`range_mem` only) `centre 5 dead, static history, sparse 0.15, calm`: at test time,
    the 4 past range frames are overwritten with copies of the current range frame so
    temporal memory is removed while keeping the observation dimension identical.

## Pre-registered predictions

- **K1 (sparse centre-5 dead):** `range_mem` beats `dead_unflagged` by at least `+5.0`
  points AND beats `unified` by at least `+5.0` points on `centre 5 dead, sparse 0.15, calm`.
- **K2 (sparse half-fan dead):** on the mean of `left_half` and `right_half` (0.15 calm),
  `range_mem` beats `dead_unflagged` by at least `+4.0` points AND reaches at least `93.0%`.
- **K3 (dense windy dead beams):** on the mean of `centre5` and `left_half` at density
  `0.50`, wind `10%`, `range_mem` beats `dead_unflagged` by at least `+6.0` points AND
  beats `unified` by at least `+6.0` points.
- **K4 (frozen beams):** on `centre 5 frozen (1.0 s), sparse 0.15, calm`, `range_mem`
  beats `dead_unflagged` by at least `+4.0` points.
- **K5 (clean dense-forest preservation):** on `clean, dense 0.80, calm` and
  `clean, dense 0.80, wind 20%`, `range_mem` stays within `5.0` points of `dead_unflagged`
  in both conditions (avoiding milestone 29's `-13.9` / `-9.9` OOD penalty).
- **K6 (blocked-beam preservation):** on `left 5 blocked, sparse 0.15, wind 10%`,
  `range_mem` copes (`>=90%`) in at least 9 of 10 runs.
- **K7 (control replication on new sealed seed):** `dead_unflagged` improves over
  `unified` by less than `+5.0` points on the sparse 3-cell dead average (`left_half`,
  `right_half`, `centre5`).
- **K8 (temporal memory ablation, paired):** overwriting the 4 past range frames with
  the current frame (`static history`) during `centre 5 dead, sparse 0.15, calm` drops
  `range_mem` by at least `3.0` points relative to real range history.

## Decision readouts

1. **Temporal range-reading memory unlocks dead-beam tolerance across sparse and dense
   windy forests without severely hurting clean dense-forest flight or blocked-beam
   tolerance:** supported if `K1`, `K2`, `K3`, `K5`, and `K6` all hold.
2. **`range_mem` genuinely relies on past range readings rather than single-frame
   features alone:** supported if `K8` holds.

## Scope and limits

Simulation only, linear drag only (`0.25 s^-1`), exact policy velocity, 21 forward beams,
2.6M training steps for `range_mem` and `dead_unflagged` vs 5.2M for `unified`, ten runs
per group. The five-direction range deck model and hardware path remain on hold.
