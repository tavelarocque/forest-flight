# Dead range beams with a per-beam health flag: results

`dead_flagged` (10), `dead_unflagged` (10) and `unified` (10) on 200 sealed test forests per cell from seed 34,000,000. 70 ms motor lag, linear drag 0.25 s^-1, `AccelWindEstimator(0.3, 0.2, 0.2)`.

## Test results

| Condition | dead_flagged | dead_unflagged | unified (M25) | Flagged - Unflagged (SE) | Flagged - Unified (SE) |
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
| centre 5 dead, unflagged (flag=1), sparse 0.15, calm | 71.5 | | | vs flagged -2.8 (0.9) | |

## Spread across runs (`dead_flagged`)

- left half dead, sparse 0.15, calm: 76.0 to 97.0, sd 6.2
- right half dead, sparse 0.15, calm: 77.0 to 98.5, sd 7.3
- centre 5 dead, sparse 0.15, calm: 64.0 to 85.0, sd 6.1
- centre 5 dead, dense 0.50, wind 10%: 23.5 to 42.5, sd 7.0
- left half dead, dense 0.50, wind 10%: 31.5 to 73.5, sd 11.8
- centre 5 frozen (1.0 s), sparse 0.15, calm: 79.0 to 93.0, sd 4.0
- left 5 blocked, sparse 0.15, wind 10%: 96.0 to 99.5, sd 1.1
- clean, dense 0.80, calm: 50.5 to 72.5, sd 7.3
- clean, dense 0.80, wind 20%: 40.5 to 62.5, sd 7.3
- centre 5 dead, unflagged (flag=1), sparse 0.15, calm: 64.0 to 82.0, sd 5.0

## Scorecard against docs/prereg_m29.md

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

Making dead range beams visible via a per-beam health flag unlocks dead-beam tolerance across sparse and dense windy forests without hurting clean flight or blocked-beam tolerance (D1, D2, D3, D5 and D6): no.
Relying on a per-beam health flag creates a silent-fault vulnerability if dead beams are misreported as healthy (D8): no. -2.8 (0.9).
