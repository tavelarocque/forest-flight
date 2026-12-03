# Milestone 33 exploratory checks (post-hoc)

Computed solely from `results/dead_beam_recurrent/results.jsonl` and saved training logs (nothing new flown).

## 1. Permutation tests: `recurrent_mem` vs `dead_unflagged` and `unified` (20,000 deals)

| Condition | Rec - Unflagged (SE) | Deals >= | Rec - Unified (SE) | Deals >= |
|---|---|---|---|---|
| left half dead, sparse 0.15, calm | +2.40 (2.6) | 7,491 of 20,000 | +0.90 (2.4) | 14,375 of 20,000 |
| right half dead, sparse 0.15, calm | -2.35 (2.8) | 8,434 of 20,000 | -6.85 (2.5) | 283 of 20,000 |
| centre 5 dead, sparse 0.15, calm | -1.90 (1.8) | 6,554 of 20,000 | -1.55 (2.7) | 11,588 of 20,000 |
| centre 5 dead, dense 0.50, wind 10% | -1.65 (2.8) | 11,535 of 20,000 | -1.30 (3.7) | 14,723 of 20,000 |
| left half dead, dense 0.50, wind 10% | -2.10 (4.8) | 13,484 of 20,000 | -5.85 (5.5) | 6,323 of 20,000 |
| centre 5 frozen (1.0 s), sparse 0.15, calm | -2.20 (1.0) | 951 of 20,000 | -0.90 (1.1) | 8,716 of 20,000 |
| left 5 blocked, sparse 0.15, wind 10% | -0.90 (0.4) | 1,546 of 20,000 | -1.70 (0.4) | 2 of 20,000 |
| clean, dense 0.80, calm | -11.45 (4.1) | 246 of 20,000 | -22.50 (3.4) | 1 of 20,000 |
| clean, dense 0.80, wind 20% | -14.25 (3.7) | 28 of 20,000 | -26.00 (3.0) | 0 of 20,000 |

## 2. Paired hidden-state ablation (`recurrent_mem`, sparse centre5 dead)

- Reset memory minus stateful rollout: -44.80 (SE 8.4)
- Better / Same / Worse (reset vs stateful): 0 / 0 / 10
- Exact sign-flip test: 2 of 1,024

## 3. Training-range convergence (final logged success at 2.6M steps)

- `recurrent_mem` (96 obs floats, LSTM 128, 2.6M steps): mean 96.5% (93.0% to 100.0%, sd 2.1)
- `dead_unflagged` (96 obs floats, MLP 128x128, 2.6M steps): mean 95.8% (93.0% to 99.0%, sd 2.3)

## 4. Outcome shares on clean dense 0.80 and dead-beam cells (`recurrent_mem` vs `dead_unflagged`)

| Group | Condition | Success (%) | Crash (%) | Out of bounds (%) | Timeout (%) |
|---|---|---|---|---|---|
| recurrent_mem | clean, dense 0.80, calm | 63.8 | 36.2 | 0.0 | 0.0 |
| dead_unflagged | clean, dense 0.80, calm | 75.2 | 24.8 | 0.0 | 0.0 |
| recurrent_mem | clean, dense 0.80, wind 20% | 47.3 | 52.7 | 0.0 | 0.0 |
| dead_unflagged | clean, dense 0.80, wind 20% | 61.5 | 38.4 | 0.1 | 0.1 |
| recurrent_mem | centre 5 dead, sparse 0.15, calm | 72.2 | 27.7 | 0.0 | 0.0 |
| dead_unflagged | centre 5 dead, sparse 0.15, calm | 74.2 | 25.9 | 0.0 | 0.0 |
| recurrent_mem | left half dead, dense 0.50, wind 10% | 55.0 | 44.9 | 0.1 | 0.0 |
| dead_unflagged | left half dead, dense 0.50, wind 10% | 57.1 | 42.9 | 0.0 | 0.0 |
| recurrent_mem | centre 5 frozen (1.0 s), sparse 0.15, calm | 81.7 | 17.8 | 0.2 | 0.2 |
| dead_unflagged | centre 5 frozen (1.0 s), sparse 0.15, calm | 83.9 | 15.7 | 0.1 | 0.3 |
