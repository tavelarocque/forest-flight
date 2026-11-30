# Noisy and biased policy velocity (zero-shot): results

Nothing was trained. `unified` (10), `history` (10) and `linear_lr` (10) on 200 sealed test forests per cell from seed 31,000,000. Density 0.80, 70 ms motor lag, linear drag 0.25 s^-1. `unified` uses `AccelWindEstimator(0.3, 0.2, 0.2)`.

## Calm air (density 0.80, drag 0.25 s^-1)

| Group | Exact | Noise 0.05 | Noise 0.15 | Noise 0.30 | Noise 0.05 + bias 0.10 |
|---|---|---|---|---|---|
| unified (M25 last, 8-vel + IMU) | 84.3 | 84.2 | 83.7 | 81.5 | 79.0 |
| velocity history (M18, 8-vel) | 77.2 | 77.9 | 75.5 | 74.0 | 73.3 |
| linear_lr (M23 last, 1-vel) | 83.7 | 83.2 | 81.0 | 81.0 | 81.3 |

## Wind 20% (density 0.80, drag 0.25 s^-1)

| Group | Exact | Noise 0.05 | Noise 0.15 | Noise 0.30 | Noise 0.05 + bias 0.10 |
|---|---|---|---|---|---|
| unified (M25 last, 8-vel + IMU) | 71.0 | 71.7 | 70.2 | 67.8 | 65.6 |
| velocity history (M18, 8-vel) | 51.1 | 49.8 | 50.2 | 47.3 | 47.0 |
| linear_lr (M23 last, 1-vel) | 54.9 | 53.5 | 53.5 | 51.1 | 51.0 |

## Spread across runs (`unified`, last snapshot)

- calm, exact: 79.0 to 91.5, sd 4.2
- calm, noise 0.05: 77.5 to 92.0, sd 4.7
- calm, noise 0.15: 75.5 to 93.0, sd 4.8
- calm, noise 0.30: 76.0 to 90.5, sd 4.2
- calm, noise 0.05 + bias 0.10: 75.5 to 87.0, sd 3.2
- wind 20%, exact: 61.5 to 77.0, sd 6.2
- wind 20%, noise 0.05: 63.5 to 76.5, sd 5.3
- wind 20%, noise 0.15: 60.5 to 75.5, sd 5.8
- wind 20%, noise 0.30: 55.0 to 76.5, sd 7.3
- wind 20%, noise 0.05 + bias 0.10: 56.5 to 73.5, sd 6.1

## Scorecard against docs/prereg_m26.md

| Prediction | Verdict | Measured |
|---|---|---|
| N1: calm, noise 0.05 costs unified <= 3 pts (paired) | Held | -0.15 (0.6) |
| N2: wind 20%, noise 0.05 costs unified <= 3 pts (paired) | Held | +0.75 (0.4) |
| N3: wind 20%, noise 0.15 costs unified <= 8 pts (paired) | Held | -0.75 (0.7) |
| N4: wind 20%, noise 0.30 costs unified >= 8 pts (paired) | Wrong | -3.15 (1.0) |
| N5: wind 20%, noise 0.05 + bias 0.10 costs unified <= 8 pts (paired) | Held | -5.35 (1.0) |
| N6: wind 20%, noise 0.05 + bias 0.10 unified beats history by >= 15 pts | Held | +18.55 (3.1): 65.6% vs 47.0% |
| N7: calm, noise 0.15 costs history >= 3 pts more than linear_lr | Wrong | -1.05 (1.2): 1.7 vs 2.8 |
| N8: calm, noise 0.05 + bias 0.10 costs unified <= 8 pts (paired) | Held | -5.25 (1.1) |

The unified policy's dense-forest result holds up under realistic on-board velocity noise and bias without retraining (N1, N2, N5 and N8): yes.
An 8-step velocity history amplifies per-step velocity noise relative to a single-step velocity input (N7): no. -1.1 (1.2).
