# Milestone 29: exploratory checks

Written after the results existed. None of this was pre-registered and none of it is a result of the milestone. Nothing was flown for it: every number comes from `results/dead_beam_flag/results.jsonl` and the 20 training logs.

## 1. The files

- 280 distinct cells (pre-registered: 280). Every flight ends in exactly one of success, crash, out of bounds or timeout: yes.
- Test forests start at [34000000], [200] forests per cell.

## 2. Unpaired group differences (20,000 random deals)

| Comparison | Condition | Diff (SE) | Deals as large (of 20,000) |
|---|---|---|---|
| dead_flagged minus dead_unflagged | centre 5 dead, sparse 0.15, calm | +2.6 (2.4) | 5,969 |
| dead_flagged minus dead_unflagged | left half dead, sparse 0.15, calm | +2.3 (2.8) | 8,707 |
| dead_flagged minus dead_unflagged | right half dead, sparse 0.15, calm | -1.7 (3.3) | 12,740 |
| dead_flagged minus dead_unflagged | centre 5 dead, dense 0.50, wind 10% | +3.7 (2.8) | 4,042 |
| dead_flagged minus dead_unflagged | left half dead, dense 0.50, wind 10% | +4.0 (5.4) | 9,702 |
| dead_flagged minus dead_unflagged | clean, dense 0.80, calm | -13.9 (3.4) | 34 |
| dead_flagged minus dead_unflagged | clean, dense 0.80, wind 20% | -9.9 (3.3) | 212 |
| dead_flagged minus unified (M25) | clean, dense 0.80, calm | -24.9 (2.7) | 0 |
| dead_flagged minus unified (M25) | clean, dense 0.80, wind 20% | -21.6 (2.9) | 1 |
| dead_unflagged minus unified (M25) | clean, dense 0.80, calm | -11.0 (2.9) | 26 |
| dead_unflagged minus unified (M25) | clean, dense 0.80, wind 20% | -11.7 (3.0) | 29 |

## 3. Paired flag-honesty check (`dead_flagged`, `centre 5 dead, sparse 0.15, calm`)

- Forcing the health flag to 1.0 during `centre5`: -2.8 points (SE 0.9), better / same / worse: 1 / 1 / 8, 12 of 1,024 sign patterns as large.
- Per-run changes (unflagged minus truthful): 16000: -1.0, 16100: -2.5, 16200: -3.5, 16300: -3.5, 16400: +1.0, 16500: -4.5, 16600: -2.0, 16700: -9.0, 16800: -3.0, 16900: +0.0

## 4. Ranges across runs (min to max, sd)

| Condition | dead_flagged | dead_unflagged | unified (M25) |
|---|---|---|---|
| left half dead, sparse 0.15, calm | 76.0 to 97.0 (sd 6.2) | 78.5 to 98.5 (sd 6.5) | 82.5 to 99.5 (sd 5.9) |
| right half dead, sparse 0.15, calm | 77.0 to 98.5 (sd 7.3) | 70.5 to 97.5 (sd 7.3) | 87.5 to 97.5 (sd 3.2) |
| centre 5 dead, sparse 0.15, calm | 64.0 to 85.0 (sd 6.1) | 66.5 to 79.0 (sd 4.5) | 64.0 to 83.5 (sd 7.2) |
| centre 5 dead, dense 0.50, wind 10% | 23.5 to 42.5 (sd 7.0) | 21.0 to 37.0 (sd 5.3) | 16.5 to 40.5 (sd 7.1) |
| left half dead, dense 0.50, wind 10% | 31.5 to 73.5 (sd 11.8) | 42.0 to 81.0 (sd 12.5) | 40.0 to 91.5 (sd 16.2) |
| centre 5 frozen (1.0 s), sparse 0.15, calm | 79.0 to 93.0 (sd 4.0) | 80.5 to 85.5 (sd 1.7) | 75.0 to 90.0 (sd 4.5) |
| left 5 blocked, sparse 0.15, wind 10% | 96.0 to 99.5 (sd 1.1) | 97.5 to 100.0 (sd 0.9) | 99.0 to 100.0 (sd 0.4) |
| clean, dense 0.80, calm | 50.5 to 72.5 (sd 7.3) | 58.0 to 83.5 (sd 8.0) | 75.5 to 91.5 (sd 4.6) |
| clean, dense 0.80, wind 20% | 40.5 to 62.5 (sd 7.3) | 44.5 to 71.5 (sd 7.7) | 62.5 to 81.0 (sd 5.8) |

## 5. In-distribution training curves (mean over 10 runs)

| Steps | dead_flagged success (%) | dead_unflagged success (%) | dead_flagged reward | dead_unflagged reward |
|---|---|---|---|---|
| 500,000 | 79.8 | 82.7 | 6.56 | 7.66 |
| 1,000,000 | 88.4 | 92.5 | 9.50 | 10.59 |
| 1,500,000 | 93.2 | 93.7 | 10.87 | 11.21 |
| 2,000,000 | 95.5 | 94.6 | 11.57 | 11.50 |
| 2,600,000 | 96.5 | 95.8 | 11.92 | 11.93 |

## 6. How flights end (2,000 flights per group per cell)

| Group | Condition | Success | Crash | Out of bounds | Timed out |
|---|---|---|---|---|---|
| dead_flagged | centre 5 dead, sparse 0.15, calm | 74.3 | 25.7 | 0.0 | 0.0 |
| dead_flagged | centre 5 dead, dense 0.50, wind 10% | 32.0 | 68.0 | 0.0 | 0.0 |
| dead_flagged | left half dead, dense 0.50, wind 10% | 60.7 | 39.1 | 0.2 | 0.0 |
| dead_flagged | clean, dense 0.80, calm | 59.4 | 40.1 | 0.5 | 0.0 |
| dead_flagged | clean, dense 0.80, wind 20% | 47.6 | 51.9 | 0.5 | 0.0 |
| dead_unflagged | centre 5 dead, sparse 0.15, calm | 71.7 | 28.3 | 0.0 | 0.0 |
| dead_unflagged | centre 5 dead, dense 0.50, wind 10% | 28.3 | 71.7 | 0.0 | 0.0 |
| dead_unflagged | left half dead, dense 0.50, wind 10% | 56.8 | 43.2 | 0.0 | 0.0 |
| dead_unflagged | clean, dense 0.80, calm | 73.3 | 26.7 | 0.0 | 0.0 |
| dead_unflagged | clean, dense 0.80, wind 20% | 57.5 | 42.3 | 0.1 | 0.0 |
| unified | centre 5 dead, sparse 0.15, calm | 73.2 | 26.9 | 0.0 | 0.0 |
| unified | centre 5 dead, dense 0.50, wind 10% | 28.9 | 71.1 | 0.1 | 0.0 |
| unified | left half dead, dense 0.50, wind 10% | 61.6 | 37.5 | 0.6 | 0.3 |
| unified | clean, dense 0.80, calm | 84.3 | 15.2 | 0.0 | 0.5 |
| unified | clean, dense 0.80, wind 20% | 69.2 | 30.4 | 0.0 | 0.3 |
