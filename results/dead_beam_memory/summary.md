# Temporal range-reading memory for dead range beams (M31): results

`range_mem` (10, 2.6M, `range_history=5`, stride `6`), `dead_unflagged` (10, M29, 2.6M) and `unified` (10, M25, 5.2M) on 200 sealed test forests per cell from seed 36,000,000. 70 ms motor lag, linear drag 0.25 s^-1, `AccelWindEstimator(0.3, 0.2, 0.2)`.

## Test results

| Condition | range_mem | dead_unflagged | unified (M25) | Mem - Unflagged (SE) | Mem - Unified (SE) |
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

## Spread across runs (`range_mem`)

- left half dead, sparse 0.15, calm: 79.0 to 94.0, sd 4.5
- right half dead, sparse 0.15, calm: 84.0 to 93.5, sd 3.2
- centre 5 dead, sparse 0.15, calm: 68.5 to 80.5, sd 3.8
- centre 5 dead, dense 0.50, wind 10%: 17.5 to 40.0, sd 7.3
- left half dead, dense 0.50, wind 10%: 36.0 to 50.5, sd 4.2
- centre 5 frozen (1.0 s), sparse 0.15, calm: 79.5 to 87.0, sd 2.6
- left 5 blocked, sparse 0.15, wind 10%: 94.5 to 99.5, sd 1.4
- clean, dense 0.80, calm: 29.0 to 54.0, sd 9.5
- clean, dense 0.80, wind 20%: 21.0 to 40.5, sd 6.5
- centre 5 dead, static history, sparse 0.15, calm: 71.0 to 81.5, sd 3.6

## Scorecard against docs/prereg_m31.md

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

Temporal range-reading memory unlocks dead-beam tolerance across sparse and dense windy forests without severely hurting clean dense-forest flight or blocked-beam tolerance (K1, K2, K3, K5 and K6): no.
range_mem genuinely relies on past range readings rather than single-frame features alone (K8): no. +1.6 (0.9).
