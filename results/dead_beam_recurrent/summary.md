# Recurrent LSTM policy for dead range beams (M33): results

`recurrent_mem` (10, 2.6M, `RecurrentPPO` `MlpLstmPolicy`, hidden `128`, layers `1`, 96 obs floats), `dead_unflagged` (10, M29, 2.6M) and `unified` (10, M25, 5.2M) on 200 sealed test forests per cell from seed 38,000,000. 70 ms motor lag, linear drag 0.25 s^-1, `AccelWindEstimator(0.3, 0.2, 0.2)`.

## Test results

| Condition | recurrent_mem | dead_unflagged | unified (M25) | Rec - Unflagged (SE) | Rec - Unified (SE) |
|---|---|---|---|---|---|
| left half dead, sparse 0.15, calm | 91.3 | 88.9 | 90.4 | +2.4 (2.6) | +0.9 (2.4) |
| right half dead, sparse 0.15, calm | 85.6 | 88.0 | 92.5 | -2.4 (2.8) | -6.9 (2.5) |
| centre 5 dead, sparse 0.15, calm | 72.2 | 74.2 | 73.8 | -1.9 (1.8) | -1.5 (2.7) |
| centre 5 dead, dense 0.50, wind 10% | 28.3 | 29.9 | 29.6 | -1.6 (2.8) | -1.3 (3.7) |
| left half dead, dense 0.50, wind 10% | 55.0 | 57.1 | 60.9 | -2.1 (4.8) | -5.9 (5.5) |
| centre 5 frozen (1.0 s), sparse 0.15, calm | 81.8 | 84.0 | 82.7 | -2.2 (1.0) | -0.9 (1.1) |
| left 5 blocked, sparse 0.15, wind 10% | 97.9 | 98.8 | 99.6 | -0.9 (0.4) | -1.7 (0.4) |
| clean, dense 0.80, calm | 63.8 | 75.2 | 86.3 | -11.5 (4.1) | -22.5 (3.4) |
| clean, dense 0.80, wind 20% | 47.3 | 61.5 | 73.3 | -14.2 (3.7) | -26.0 (3.0) |
| centre 5 dead, reset memory, sparse 0.15, calm | 27.4 | | | vs stateful -44.8 (8.4) | |

## Spread across runs (`recurrent_mem`)

- left half dead, sparse 0.15, calm: 85.0 to 98.5, sd 4.6
- right half dead, sparse 0.15, calm: 74.5 to 96.0, sd 6.7
- centre 5 dead, sparse 0.15, calm: 67.0 to 81.5, sd 5.4
- centre 5 dead, dense 0.50, wind 10%: 21.5 to 42.5, sd 8.0
- left half dead, dense 0.50, wind 10%: 39.5 to 70.0, sd 9.0
- centre 5 frozen (1.0 s), sparse 0.15, calm: 78.0 to 84.0, sd 1.7
- left 5 blocked, sparse 0.15, wind 10%: 96.0 to 99.0, sd 1.1
- clean, dense 0.80, calm: 46.5 to 81.5, sd 10.4
- clean, dense 0.80, wind 20%: 33.5 to 60.5, sd 8.7
- centre 5 dead, reset memory, sparse 0.15, calm: 0.0 to 56.5, sd 23.3

## Scorecard against docs/prereg_m33.md

| Prediction | Verdict | Measured |
|---|---|---|
| L1: sparse centre5 beats unflagged >=5 and unified >=5 pts | Wrong | vs unflagged -1.90 (1.8), vs unified -1.55 (2.7) |
| L2: sparse half-fan avg beats unflagged >=4 pts and >=93% | Wrong | 88.5%, vs unflagged +0.03 (1.3) |
| L3: dense 0.50 wind 10% dead avg beats unflagged >=6 and unified >=6 pts | Wrong | vs unflagged -1.88 (2.9), vs unified -3.58 (3.7) |
| L4: frozen centre5 beats unflagged >=4 pts | Wrong | vs unflagged -2.20 (1.0) |
| L5: clean dense 0.80 within 5 pts of unflagged (calm & wind 20%) | Wrong | calm -11.45 (4.1), wind 20% -14.25 (3.7) |
| L6: left 5 blocked copes (>=90%) in >=9 of 10 runs | Held | 10 of 10 (mean 97.9%) |
| L7: unflagged sparse 3-cell dead avg improves over unified <5 pts | Held | -1.88 (1.1) |
| L8: reset-memory ablation drops >=3 pts vs stateful rollout (paired) | Held | -44.80 (8.4) |

Recurrent LSTM memory on the compact 96-float observation unlocks dead-beam tolerance across sparse and dense windy forests without severely hurting clean dense-forest flight or blocked-beam tolerance (L1, L2, L3, L5 and L6): no.
recurrent_mem genuinely relies on its recurrent hidden state across steps rather than single-frame features alone (L8): yes. -44.8 (8.4).
