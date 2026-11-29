# Air drag, an accelerometer wind estimate, and partial or wrong inputs: results

Nothing was trained. Four existing groups of 10 policies each, at the snapshots chosen in milestones 18, 20 and 21. 200 sealed test forests per cell from seed 27,000,000. Success in percent, mean over runs. 70 ms of motor lag throughout. Drag is 0.25 s^-1 unless stated. The default wind input is the body-frame accelerometer estimator (noise 0.3 m/s^2, per-flight bias 0.2 m/s^2, smoothing 0.2 s). Velocity history has no wind input and repeats its matching physical condition in brackets.

## Success

| Group | dense, calm, drag | dense, wind 10%, drag | dense, wind 20%, drag | dense, wind 20%, drag, exact accel | dense, wind 20%, no drag, imu | dense, wind 20%, drag, mid-flight blank | dense, wind 20%, drag, frozen | dense, wind 20%, drag, flipped | dense, wind 20%, drag, blank | sparse, wind 10%, drag | drag+IMU mean |
|---|---|---|---|---|---|---|---|---|---|---|---|
| velocity history (10) | 80.2 | 73.7 | 53.8 | (53.8) | 47.9 | (53.8) | (53.8) | (53.8) | (53.8) | 99.5 | 69.2 |
| both, trained on the estimate (10) | 79.4 | 75.7 | 64.6 | 69.3 | 59.1 | 51.3 | 59.2 | 23.1 | 45.2 | 99.5 | 73.2 |
| both, trained on the truth with blank flights (10) | 80.9 | 78.8 | 68.7 | 72.1 | 63.5 | 53.1 | 59.5 | 18.8 | 46.0 | 99.6 | 76.1 |
| both, trained on the truth (10) | 83.5 | 82.2 | 70.8 | 75.0 | 67.6 | 51.9 | 59.2 | 17.4 | 45.9 | 99.6 | 78.8 |

## Spread across runs (both, trained on the estimate)

- dense, calm, drag: 71.5 to 91.5, sd 5.4
- dense, wind 20%, drag: 59.0 to 78.0, sd 5.8
- dense, wind 20%, drag, mid-flight blank: 41.5 to 64.5, sd 7.7
- dense, wind 20%, drag, frozen: 51.5 to 72.5, sd 6.3
- dense, wind 20%, drag, flipped: 14.0 to 32.0, sd 6.1
- dense, wind 20%, drag, blank: 36.5 to 59.0, sd 7.8

## Estimator error in flight (mean distance from true wind, share of weight)

| Group | dense, calm, drag | dense, wind 10%, drag | dense, wind 20%, drag | dense, wind 20%, drag, exact accel | dense, wind 20%, no drag, imu |
|---|---|---|---|---|---|
| both, trained on the estimate | 0.058 | 0.065 | 0.082 | 0.057 | 0.064 |
| both, trained on the truth with blank flights | 0.058 | 0.066 | 0.083 | 0.058 | 0.063 |
| both, trained on the truth | 0.058 | 0.065 | 0.082 | 0.057 | 0.063 |

## Scorecard against docs/prereg_m22.md

| Prediction | Verdict | Measured |
|---|---|---|
| D1: both_estimate at least 5 points above history in 20% wind with drag and IMU | Held | +10.85 (3.1): 64.6% vs 53.8% |
| D2: both_estimate no more than 4 points below history in calm air with drag and IMU | Held | -0.80 (2.8): 79.4% vs 80.2% |
| D3: drag costs both_estimate at least 3 points in 20% wind with IMU (paired) | Wrong | +5.45 (0.8) |
| D4: IMU noise and bias cost both_estimate no more than 5 points under drag in 20% wind (paired) | Held | -4.75 (0.8) |
| D5: mid-flight blank lands at least 5 below IMU and at least 5 above whole-flight blank (paired) | Held | -13.30 (1.7) vs IMU, +6.10 (1.2) vs blank |
| D6: frozen at 1.0 s beats whole-flight blank by at least 5 points in 20% wind with drag (paired) | Held | +14.05 (1.5) |
| D7: sign-flipped input is at least 15 points below whole-flight blank in 20% wind with drag (paired) | Held | -22.15 (1.1) |
| D8: sparse forest with 10% wind and drag stays at least 97% | Held | 99.5% |

The accelerometer wind estimate still earns its keep when air drag is in the simulator (D1, D2, and IMU at least 10 above blank at 20% wind with drag): yes. D1 +10.8, D2 -0.8, IMU minus blank +19.4 (1.7).
An actively wrong wind input is a failure mode that blank-input resilience does not cover (D7): yes. -22.1 (1.1).
Training on the true wind keeps its lead over both_estimate under drag and IMU noise (both_truth and truth_blank each at least 3 above on the 3-condition drag+IMU mean): no. both_truth +5.6 (3.3), truth_blank +2.9 (2.3).
