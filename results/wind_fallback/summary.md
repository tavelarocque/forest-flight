# Reference-switching fallback for WindConsistencyMonitor: results

Nothing was trained. `unified` (10) and `both_estimate` (10) on 200 sealed test forests per cell from seed 32,000,000. Density 0.80, 70 ms motor lag, linear drag 0.25 s^-1. Monitor: threshold 0.15, 5 consecutive steps, warm-up 10 steps, latched.

## Primary group (`unified`, M25 last snapshot)

| Condition | Unmonitored | Blank fallback | Ref fallback | Ref - Blank (SE) | Ref trip rate (%) |
|---|---|---|---|---|---|
| calm, imu | 85.0 | | 85.0 | | 0.0 |
| wind 20%, imu | 72.8 | | 72.8 | | 0.0 |
| wind 20%, flipped (-imu) | 18.8 | 47.0 | 70.5 | +23.5 (2.2) | 99.7 |
| wind 20%, large bias (+0.30) | 44.6 | 46.0 | 71.8 | +25.8 (2.4) | 100.0 |
| wind 20%, mid-flight flip (1.5 s) | | 53.3 | 69.5 | +16.2 (2.0) | 87.6 |
| wind 20%, frozen (1.0 s) | 59.1 | 56.8 | 68.2 | +11.5 (1.0) | 72.8 |
| wind 20%, flipped, noisy ref 0.05 | 18.8 | 47.0 | 69.7 | +22.6 (1.9) | 99.7 |
| wind 20%, ref flipped (-vel) | 72.8 | 47.2 | 18.9 | -28.4 (2.3) | 99.8 |

## Continuity group (`both_estimate`, M20 chosen snapshot)

| Condition | Unmonitored | Blank fallback | Ref fallback | Ref - Blank (SE) | Ref trip rate (%) |
|---|---|---|---|---|---|
| wind 20%, imu | 61.5 | | | | |
| wind 20%, flipped (-imu) | | 41.8 | 60.5 | +18.6 (2.0) | 100.0 |
| wind 20%, large bias (+0.30) | 42.8 | 39.6 | 61.1 | +21.6 (1.5) | 100.0 |
| wind 20%, frozen (1.0 s) | 54.1 | | 58.8 | | 76.7 |

## Spread across runs (`unified`)

- wind 20%, imu, unmonitored: 66.0 to 77.5, sd 3.9
- wind 20%, flipped, blank_fallback: 34.5 to 55.0, sd 6.2
- wind 20%, flipped, ref_fallback: 63.5 to 76.0, sd 4.6
- wind 20%, large bias, unmonitored: 30.5 to 53.5, sd 7.0
- wind 20%, large bias, ref_fallback: 63.5 to 79.5, sd 5.4
- wind 20%, mid-flight flip, ref_fallback: 61.5 to 76.5, sd 5.1
- wind 20%, frozen, unmonitored: 48.5 to 67.5, sd 5.0
- wind 20%, frozen, ref_fallback: 60.0 to 73.5, sd 5.0
- wind 20%, flipped, noisy ref 0.05, ref_fallback: 61.0 to 74.5, sd 4.2
- wind 20%, ref flipped, blank_fallback: 27.5 to 58.5, sd 8.6
- wind 20%, ref flipped, ref_fallback: 13.5 to 24.5, sd 3.3

## Scorecard against docs/prereg_m27.md

| Prediction | Verdict | Measured |
|---|---|---|
| S1: normal calm (<=1 pt, <2% trips) and 20% wind (<=1.5 pts, <5% trips) | Held | calm +0.00 (0.0) 0.0%, wind +0.00 (0.0) 0.0% |
| S2: flipped ref beats blank >=15 pts and within 5 pts of normal IMU | Held | vs blank +23.50 (2.2), vs normal -2.30 (1.0) |
| S3: large bias (+0.30) ref beats unmonitored >=15 and blank >=15 pts | Held | vs raw +27.15 (3.3), vs blank +25.80 (2.4) |
| S4: mid-flight flip (1.5 s) ref beats blank >=10 pts | Held | +16.20 (2.0) |
| S5: frozen (1.0 s) ref beats blank >=8 pts and unmonitored >=2 pts | Held | vs blank +11.45 (1.0), vs raw +9.10 (1.1) |
| S6: flipped with noisy ref (0.05 m/s) beats blank >=12 pts | Held | +22.65 (1.9) |
| S7: reference flipped (-vel) loses >=15 pts vs blank | Held | -28.35 (2.3) |
| S8: both_estimate ref beats blank >=15 pts on flipped and large bias | Held | flipped +18.65 (2.0), bias +21.55 (1.5) |

Switching to the dissimilar reference estimate on monitor trip recovers near-normal performance across primary accelerometer faults, removing the blank-floor ceiling and the frozen-sensor trade-off (S1 to S5): yes.
Switching to an unverified reference carries a severe failure mode when the reference itself is the faulty sensor (S7): yes. -28.4 (2.3).
