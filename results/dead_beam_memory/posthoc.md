# Milestone 31 exploratory checks (post-hoc)

Computed solely from `results/dead_beam_memory/results.jsonl` and saved training logs (nothing new flown).

## 1. Permutation tests: `range_mem` vs `dead_unflagged` and `unified` (20,000 deals)

| Condition | Mem - Unflagged (SE) | Deals >= | Mem - Unified (SE) | Deals >= |
|---|---|---|---|---|
| left half dead, sparse 0.15, calm | -3.75 (2.3) | 2,608 of 20,000 | -4.00 (2.4) | 2,249 of 20,000 |
| right half dead, sparse 0.15, calm | -1.75 (2.3) | 10,114 of 20,000 | -4.65 (1.7) | 351 of 20,000 |
| centre 5 dead, sparse 0.15, calm | +0.25 (1.5) | 17,844 of 20,000 | +0.60 (2.0) | 15,698 of 20,000 |
| centre 5 dead, dense 0.50, wind 10% | +1.95 (2.5) | 9,147 of 20,000 | -0.05 (3.3) | 20,000 of 20,000 |
| left half dead, dense 0.50, wind 10% | -13.35 (4.4) | 88 of 20,000 | -15.55 (4.8) | 17 of 20,000 |
| centre 5 frozen (1.0 s), sparse 0.15, calm | -2.50 (1.2) | 1,286 of 20,000 | -3.15 (1.2) | 434 of 20,000 |
| left 5 blocked, sparse 0.15, wind 10% | -1.20 (0.5) | 629 of 20,000 | -1.90 (0.5) | 9 of 20,000 |
| clean, dense 0.80, calm | -33.35 (4.0) | 0 of 20,000 | -44.50 (3.2) | 1 of 20,000 |
| clean, dense 0.80, wind 20% | -27.35 (3.2) | 0 of 20,000 | -39.10 (2.9) | 0 of 20,000 |

## 2. Paired temporal-memory ablation (`range_mem`, sparse centre5 dead)

- Static history minus real history: +1.55 (SE 0.9)
- Better / Same / Worse (static vs real): 7 / 1 / 2
- Exact sign-flip test: 124 of 1,024

## 3. Training-range convergence (final logged success at 2.6M steps)

- `range_mem` (204 obs floats, 2.6M steps): mean 95.8% (93.0% to 98.0%, sd 1.8)
- `dead_unflagged` (96 obs floats, 2.6M steps): mean 95.8% (93.0% to 99.0%, sd 2.3)

## 4. Outcome shares on clean dense 0.80 and dead-beam cells (`range_mem` vs `dead_unflagged`)

| Group | Condition | Success (%) | Crash (%) | Out of bounds (%) | Timeout (%) |
|---|---|---|---|---|---|
| range_mem | clean, dense 0.80, calm | 40.1 | 59.7 | 0.1 | 0.1 |
| dead_unflagged | clean, dense 0.80, calm | 73.5 | 26.5 | 0.1 | 0.0 |
| range_mem | clean, dense 0.80, wind 20% | 31.5 | 68.2 | 0.2 | 0.0 |
| dead_unflagged | clean, dense 0.80, wind 20% | 58.9 | 41.1 | 0.1 | 0.0 |
| range_mem | centre 5 dead, sparse 0.15, calm | 74.2 | 25.6 | 0.0 | 0.1 |
| dead_unflagged | centre 5 dead, sparse 0.15, calm | 74.0 | 26.0 | 0.0 | 0.0 |
| range_mem | left half dead, dense 0.50, wind 10% | 42.6 | 55.6 | 1.7 | 0.1 |
| dead_unflagged | left half dead, dense 0.50, wind 10% | 56.0 | 43.9 | 0.1 | 0.0 |
| range_mem | centre 5 frozen (1.0 s), sparse 0.15, calm | 82.1 | 16.1 | 0.4 | 1.4 |
| dead_unflagged | centre 5 frozen (1.0 s), sparse 0.15, calm | 84.6 | 14.9 | 0.2 | 0.3 |
