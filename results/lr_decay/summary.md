# Decaying learning rate: results

10 new runs (`linear_lr`, seeds 14000 to 14900), 20 snapshots each, exact milestone 17 recipe with `--lr-schedule linear` (3e-4 decaying linearly to 0). Compared against milestone 17's 10 constant-LR runs (`constant_lr`, seeds 8000 to 8900) on milestone 17's validation (17,000,000) and test (18,000,000) forests, 200 forests per test cell. Success in percent, 70 ms of motor lag unless stated.

## Chosen and last snapshot

| Group | Snapshot | density 0.80, wind 10% | density 0.80, no wind | density 0.15, wind 10% | density 0.80, wind 20% | left 5 blocked, wind 10% | density 0.80, no wind, lag 110 ms |
|---|---|---|---|---|---|---|---|
| constant_lr (M17, 10) | Chosen | 66.4 | 75.5 | 99.0 | 43.5 | 98.3 | 74.0 |
| constant_lr (M17, 10) | Last snapshot | 53.1 | 63.0 | 98.1 | 35.0 | 96.2 | 57.1 |
| linear_lr (10) | Chosen | 70.6 | 83.5 | 99.0 | 48.4 | 99.3 | 78.8 |
| linear_lr (10) | Last snapshot | 70.3 | 81.8 | 99.1 | 48.0 | 99.2 | 74.9 |

## Late-training wander (second half of snapshots, density 0.80, wind 10%)

| Group | Mean |step change| (SE) | Mean span max-min (SE) | Chosen minus last (SE) |
|---|---|---|---|
| constant_lr (M17) | 7.7 (0.6) | 26.1 (3.2) | +13.2 (4.7) |
| linear_lr | 5.0 (0.5) | 17.2 (1.6) | +0.2 (1.2) |

## Spread across linear_lr runs (density 0.80)

- Chosen, wind 10%: 59.5 to 82.0, sd 7.0
- Last snapshot, wind 10%: 60.5 to 82.0, sd 7.9
- Chosen, calm: 73.5 to 93.5, sd 5.5
- Last snapshot, calm: 73.0 to 93.5, sd 7.8
- Snapshot kept per run: 20, 8, 17, 18, 19, 19, 13, 18, 20, 20.

## Scorecard against docs/prereg_m23.md

| Prediction | Verdict | Measured |
|---|---|---|
| R1: second-half mean |step change| in 10% wind at least 3 points smaller than constant_lr | Wrong | +2.70 (0.8): 5.0 vs 7.7 |
| R2: second-half span (max-min) in 10% wind at least 8 points smaller than constant_lr | Held | +8.95 (3.6): 17.2 vs 26.1 |
| R3: final snapshot beats constant_lr's final snapshot by at least 6 points in 10% wind | Held | +17.20 (4.1): 70.3% vs 53.1% |
| R4: chosen minus last gap in 10% wind at least 5 points smaller than constant_lr | Held | +13.00 (4.8): +0.2 vs +13.2 |
| R5: chosen snapshot no more than 3 points below constant_lr in 10% wind | Held | +4.20 (3.2): 70.6% vs 66.4% |
| R6: final snapshot beats constant_lr's final snapshot by at least 5 points in calm air | Held | +18.80 (5.1): 81.8% vs 63.0% |
| R7: chosen snapshot keeps at least 97% sparse 10% wind and copes left-blocked in at least 9 of 10 runs | Held | 99.0%, 10 of 10 |
| R8: 10% wind still costs chosen snapshot at least 6 points against calm air (paired) | Held | 12.85 (1.2) |

A constant learning rate is a major cause of late-training wander (R1 and R2): no. Step change 5.0 vs 7.7, span 17.2 vs 26.1.
Linear learning-rate decay removes the need for checkpoint selection (R3 and chosen minus last <= 3): yes. Last +17.2, chosen minus last +0.2 (1.2).
