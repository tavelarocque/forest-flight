# Dissimilar-sensor wind consistency monitor: results

Nothing was trained. `both_estimate` (10), `both_truth` (10) and `history` (10) on 200 sealed test forests per cell from seed 28,000,000. Density 0.80, 70 ms motor lag, linear drag 0.25 s^-1. Monitor: threshold 0.15, 5 consecutive steps, warm-up 10 steps, latched.

## Success and trip rate

| Group | Condition | Unmonitored | Monitored | Difference (SE) | Trip rate (%) |
|---|---|---|---|---|---|
| both, trained on the estimate | calm, imu | 77.7 | 77.7 | +0.0 (0.0) | 0.0 |
| both, trained on the estimate | wind 20%, imu | 63.4 | 63.4 | +0.0 (0.0) | 0.0 |
| both, trained on the estimate | wind 20%, flipped (-imu) | 20.6 | 39.8 | +19.1 (1.4) | 99.8 |
| both, trained on the estimate | wind 20%, large bias (+0.30) | 43.0 | 40.8 | -2.3 (1.7) | 100.0 |
| both, trained on the estimate | wind 20%, mid-flight flip (1.5 s) | 28.3 | 46.0 | +17.6 (1.2) | 90.5 |
| both, trained on the estimate | wind 20%, frozen (1.0 s) | 55.5 | 50.0 | -5.6 (1.0) | 76.3 |
| both, trained on the estimate | wind 20%, whole-flight blank (floor) | 41.2 | | | |
| both, trained on the truth | calm, imu | 81.1 | 81.1 | +0.0 (0.0) | 0.0 |
| both, trained on the truth | wind 20%, imu | 65.2 | 65.2 | +0.0 (0.0) | 0.0 |
| both, trained on the truth | wind 20%, flipped (-imu) | 15.6 | 39.8 | +24.2 (1.6) | 100.0 |
| both, trained on the truth | wind 20%, large bias (+0.30) | 38.8 | 39.5 | +0.8 (1.9) | 100.0 |
| both, trained on the truth | wind 20%, mid-flight flip (1.5 s) | 24.9 | 46.1 | +21.1 (1.8) | 90.0 |
| both, trained on the truth | wind 20%, frozen (1.0 s) | 54.5 | 48.6 | -5.9 (1.2) | 75.3 |
| both, trained on the truth | wind 20%, whole-flight blank (floor) | 41.2 | | | |
| velocity history | calm (no wind input) | 76.5 | | | |
| velocity history | wind 20% (no wind input) | 50.8 | | | |

## Spread across runs (`both_estimate`)

- calm, imu, monitored: 68.0 to 83.0, sd 4.9
- wind 20%, imu, monitored: 57.0 to 78.5, sd 6.3
- wind 20%, flipped, unmonitored: 12.5 to 30.0, sd 6.0
- wind 20%, flipped, monitored: 26.5 to 47.5, sd 7.0
- wind 20%, large bias, unmonitored: 26.5 to 51.5, sd 7.6
- wind 20%, large bias, monitored: 28.5 to 51.5, sd 7.9
- wind 20%, mid-flight flip, monitored: 34.0 to 53.5, sd 7.3
- wind 20%, frozen, monitored: 36.5 to 58.0, sd 6.0
- wind 20%, blank: 32.0 to 49.5, sd 6.1

## Scorecard against docs/prereg_m24.md

| Prediction | Verdict | Measured |
|---|---|---|
| M1: normal calm costs <= 1 pt and trips < 2% (both_estimate) | Held | +0.00 (0.0), trips 0.0% |
| M2: normal 20% wind costs <= 1.5 pts and trips < 5% (both_estimate) | Held | +0.00 (0.0), trips 0.0% |
| M3: sign-flipped rescued >= 15 pts and trips >= 95% (both_estimate) | Held | +19.15 (1.4), trips 99.8% |
| M4: monitored sign-flipped within 4 pts of whole-flight blank (both_estimate) | Held | -1.45 (0.8) |
| M5: large bias (+0.30) rescued >= 10 pts and trips >= 95% (both_estimate) | Wrong | -2.25 (1.7), trips 100.0% |
| M6: mid-flight flip (1.5 s) rescued >= 8 pts (both_estimate) | Held | +17.65 (1.2) |
| M7: frozen (1.0 s) costs >= 3 pts when monitored (both_estimate) | Held | -5.55 (1.0) |
| M8: both_truth sign-flipped rescued >= 20 pts and within 4 pts of monitored both_estimate | Held | +24.25 (1.6), vs be +0.05 (3.6) |

A dissimilar-sensor consistency monitor neutralises actively wrong wind inputs at negligible cost in normal flight (M1, M2, M3 and M5): no.
Monitoring carries a real trade-off on mild stale-sensor failures (M7): yes. -5.6 (1.0).
