# Unified recipe (linear LR decay + both inputs + linear drag): results

10 new runs (`unified`, seeds 15000 to 15900), 20 snapshots each, 5.2M steps, linear LR decay, both inputs (truth_blank), linear drag 0.25 s^-1. Tested on 200 sealed forests per cell from seed 30,000,000 at density 0.80 (except sparse/blocked at 0.15), 70 ms lag unless stated, `AccelWindEstimator(0.3, 0.2, 0.2)`.

## Test results

| Group | Calm | Wind 10% | Wind 20% | 10%, 110 ms | 4-cond avg | 20% blank | 20% flip+mon | Sparse 10% | Left blocked |
|---|---|---|---|---|---|---|---|---|---|
| unified, last snapshot | 85.3 | 80.8 | 72.0 | 77.3 | 78.8 | 48.0 | 47.0 | 99.5 | 99.1 |
| unified, chosen snapshot | 84.2 | 81.8 | 71.9 | 75.7 | 78.4 | 49.2 | 48.5 | 99.5 | 99.1 |
| both, trained on the estimate (M20) | 77.5 | 72.8 | 60.5 | 69.8 | 70.2 | 45.2 | 44.9 | 99.2 | 99.2 |
| both, trained on the truth (M20) | 80.9 | 77.5 | 65.3 | 73.2 | 74.2 | 46.4 | 44.6 | 99.5 | 98.8 |
| velocity history (M18) | 78.8 | 70.8 | 50.4 | 65.5 | 66.4 |  |  | 99.3 |  |

## Spread across runs (`unified`, last snapshot)

- Calm, drag, imu: 81.0 to 91.0, sd 3.6
- Wind 10%, drag, imu: 72.5 to 89.5, sd 4.6
- Wind 20%, drag, imu: 62.0 to 80.0, sd 5.1
- 4-condition drag+IMU avg: 72.2 to 87.2, sd 4.1
- Wind 20%, drag, blank: 37.0 to 59.0, sd 6.2
- Wind 20%, drag, flipped, monitored: 41.0 to 54.5, sd 5.0
- Snapshot kept by validation per run: 19, 17, 13, 16, 15, 13, 18, 18, 18, 19.

## Scorecard against docs/prereg_m25.md

| Prediction | Verdict | Measured |
|---|---|---|
| U1: unified last beats both_estimate by >= 6 pts in 20% wind (drag, imu) | Held | +11.45 (2.5): 72.0% vs 60.5% |
| U2: unified last beats both_estimate by >= 4 pts in calm air (drag, imu) | Held | +7.80 (2.0): 85.3% vs 77.5% |
| U3: unified last beats history by >= 15 pts in 20% wind (drag, imu) | Held | +21.60 (2.6): 72.0% vs 50.4% |
| U4: unified last within 3 pts of both_truth on 4-cond drag+IMU avg | Held | +4.60 (3.7): 78.8% vs 74.2% |
| U5: unified chosen minus last <= 3 pts in 20% wind (paired) | Held | -0.10 (1.2) |
| U6: unified last no more than 4 pts below both_estimate when blank (20% wind) | Held | +2.75 (2.5): 48.0% vs 45.2% |
| U7: sparse 10% wind >= 97% and copes left-blocked in >= 9 of 10 runs | Held | 99.5%, 10 of 10 |
| U8: monitored flipped within 4 pts of blank (paired) and trips >= 95% | Held | -1.05 (0.9), trips 99.8% |

The unified recipe is the new best usable policy without needing checkpoint selection (U1, U2, U5 and U7): yes.
The unified recipe preserves blank-input fallback and monitor compatibility (U6 and U8): yes.
