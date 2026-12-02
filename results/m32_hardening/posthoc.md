# Milestone 32 Post-Hoc Analysis (Exploratory + Pre-Registered Scorecard)

Computed solely from `results/m32_hardening/results.jsonl` (240 distinct policy-cell rows, 10 Milestone 25 `unified` last snapshots, 200 sealed forests per cell from seed `37,000,000`).

## Track A: RangeMemoryFilter Paired Comparison (Range Mem - No Mem)

| Scenario | No Mem mean (range, sd) | Range Mem mean (range, sd) | Paired Delta (SE) | Better/Same/Worse | Sign-flip (/1024) |
|---|---|---|---|---|---|
| Clean, dense 0.80, wind 20% | 73.3% (64.0 to 80.5, sd 4.6) | 69.0% (58.0 to 75.5, sd 5.1) | -4.25 (1.41) | 1/1/8 | 16 |
| Centre 5 dead, sparse 0.15, calm | 71.5% (65.0 to 82.5, sd 6.1) | 72.7% (66.0 to 80.0, sd 4.8) | +1.15 (0.89) | 7/1/2 | 244 |
| Centre 5 dead, dense 0.50, wind 10% | 30.1% (22.5 to 44.5, sd 7.8) | 30.8% (23.0 to 39.0, sd 6.1) | +0.65 (1.21) | 7/0/3 | 638 |
| Left half dead, dense 0.50, wind 10% | 63.9% (43.5 to 88.0, sd 14.7) | 67.5% (49.5 to 83.5, sd 10.9) | +3.70 (3.29) | 6/1/3 | 300 |
| Right half dead, dense 0.50, wind 10% | 70.3% (49.0 to 88.0, sd 11.2) | 68.2% (44.5 to 87.5, sd 13.0) | -2.10 (1.50) | 4/0/6 | 226 |
| Left 5 blocked, sparse 0.15, wind 10% | 99.4% (99.0 to 100.0, sd 0.5) | 99.2% (98.0 to 100.0, sd 0.7) | -0.15 (0.29) | 3/2/5 | 744 |

Exploratory pooled half-fan average (`left_half` + `right_half`): +0.80 pp (SE 1.51; 6/0/4 better/same/worse; 646/1024 sign-flip). On `left_half_dense_w10` alone, `RangeMemoryFilter` gained +3.70 pp (SE 3.29), whereas on the mirror `right_half_dense_w10` it moved -2.10 pp (SE 1.50); left-vs-right asymmetry across policies is a known feature of individual runs (see M11/M12).

## Track B: VIO Drift, Scale Error, and Dropouts (Dense 0.80, Wind 20%)

| Cell | SR mean (range, sd) | Delta vs Clean (SE) | Better/Same/Worse | Crash% | OOB% | Timeout% | Trip% | IsoP% | IsoR% | Unlat% |
|---|---|---|---|---|---|---|---|---|---|---|
| Clean VIO + isolate_v2 monitor | 73.3% (64.0 to 80.5, sd 4.6) | +0.00 (0.00) | 0/10/0 | 26.2% | 0.1% | 0.5% | 0.0% | 0.0% | 0.0% | 0.0% |
| VIO drift 0.05 m/s/sqrt(s) | 72.2% (62.0 to 83.0, sd 6.0) | -1.10 (0.85) | 4/1/5 | 26.9% | 0.1% | 0.8% | 0.0% | 0.0% | 0.0% | 0.0% |
| VIO drift 0.10 m/s/sqrt(s) | 67.3% (62.0 to 78.0, sd 5.3) | -5.95 (1.55) | 1/0/9 | 31.2% | 0.1% | 1.2% | 0.0% | 0.0% | 0.0% | 0.0% |
| VIO drift 0.20 m/s/sqrt(s) | 50.4% (39.5 to 58.5, sd 5.5) | -22.90 (1.86) | 0/0/10 | 44.1% | 2.2% | 3.3% | 0.0% | 0.0% | 0.0% | 0.0% |
| VIO scale +15% | 77.1% (68.0 to 83.5, sd 4.5) | +3.80 (0.44) | 10/0/0 | 22.9% | 0.1% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| VIO scale -15% | 56.7% (41.0 to 66.5, sd 7.0) | -16.60 (2.60) | 0/0/10 | 38.0% | 0.4% | 4.8% | 0.0% | 0.0% | 0.0% | 0.0% |
| VIO scale +30% | 78.1% (67.5 to 87.5, sd 6.7) | +4.80 (1.20) | 9/0/1 | 21.9% | 0.1% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| VIO freeze 0.5 s (no monitor) | 61.1% (52.0 to 71.0, sd 6.1) | -12.20 (1.31) | 0/0/10 | 38.6% | 0.1% | 0.2% | 0.0% | 0.0% | 0.0% | 0.0% |
| VIO freeze 0.5 s (+ isolate_v2) | 59.6% (47.5 to 70.5, sd 6.8) | -13.65 (1.17) | 0/0/10 | 40.1% | 0.1% | 0.1% | 45.5% | 27.4% | 2.6% | 9.1% |
| VIO freeze 1.0 s (+ isolate_v2) | 38.2% (29.0 to 51.5, sd 7.1) | -35.05 (1.82) | 0/0/10 | 54.5% | 7.2% | 0.1% | 72.8% | 40.6% | 7.3% | 15.8% |
| VIO zero 0.5 s (no monitor) | 18.2% (13.5 to 22.0, sd 2.3) | -55.10 (1.68) | 0/0/10 | 80.3% | 0.5% | 1.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| VIO zero 0.5 s (+ isolate_v2) | 18.4% (15.0 to 25.5, sd 3.1) | -54.90 (1.30) | 0/0/10 | 81.2% | 0.5% | 0.0% | 87.2% | 62.3% | 0.1% | 49.6% |

### Track B Paired Exploratory Checks

- **Zero vs freeze dropout (`0.5 s`, no monitor)**: `zero` (`18.2%`) minus `freeze` (`61.1%`) = `-42.90` pp (SE `1.93`; `0/0/10`; `2/1024` sign-flip). Zeroing velocity triggers catastrophic crashes (`80.3%` crash rate vs `38.6%` for freeze).
- **Monitor effect during `0.5 s` freeze**: `mon` (`59.6%`) minus `nomon` (`61.1%`) = `-1.45` pp (SE `0.60`; `2/0/8`; `44/1024`). Trips `45.5%`, isolates healthy primary `27.4%` vs faulted reference `2.6%`.
- **Monitor effect during `0.5 s` zero dropout**: `mon` (`18.4%`) minus `nomon` (`18.2%`) = `+0.20` pp (SE `1.10`; `4/0/6`; `902/1024`). Trips `87.2%`, isolates primary `62.3%` vs reference `0.1%`, unlatches `49.6%`.
- **Striking scale-error asymmetry (exploratory, unpredicted)**: Positive velocity scale error (`+15%`: `77.1%`, `+3.80` pp SE `0.44`, better in `10/10` runs; `+30%`: `78.1%`, `+4.80` pp SE `1.20`, better in `9/10` runs) *improved* dense-forest success over clean (`73.3%`), whereas negative scale error (`-15%`: `56.7%`, `-16.60` pp SE `2.60`, worse in `10/10` runs) severely degraded it (`+15%` minus `-15%` = `+20.40` pp, SE `2.69`, `10/0/0`). Likely mechanism (untested): over-reporting speed makes the policy fly more cautiously below the `2.5 m/s` speed limit, giving more reaction time in 4x-dense forests, while under-reporting speed lets it fly faster into obstacles.

## Pre-Registered Scorecard (`docs/prereg_m32.md`)

| ID | Prediction | Verdict | Measured |
|---|---|---|---|
| A1 | Clean dense `0.80` wind `20%` within `-2.0` pp of `no_mem` | Wrong | -4.25 pp (SE 1.41; 69.0% vs 73.3%) |
| A2 | Blocked left 5 sparse `0.15` within `-2.0` pp of `no_mem` | Held | -0.15 pp (SE 0.29; 99.2% vs 99.4%) |
| A3 | Both `left_half` and `right_half` dense `0.50` gain `>= +3.0` pp | Wrong | left +3.70 (SE 3.29), right -2.10 (SE 1.50) |
| B1 | `drift 0.05` within `5.0` pp of clean and `drift 0.20` drops `>= 15.0` pp | Held | 0.05: -1.10 (SE 0.85), 0.20: -22.90 (SE 1.86) |
| B2 | Scale error `+/-15%` degrades by `< 15.0` pp relative to clean | Wrong | +15%: +3.80 (SE 0.44), -15%: -16.60 (SE 2.60) |
| B3 | Zero dropout worse than freeze; monitor trips `>50%` on both, isolates primary > ref, within `3.0` pp | Wrong | zero vs freeze -42.90; freeze trips 45.5% (P:27.4% R:2.6%, delta -1.45); zero trips 87.2% (P:62.3% R:0.1%, delta +0.20) |
| C1 | All 6 C++20 unified components match Python (`1e-12` / `1e-4` closed-loop) | Held | 14/14 native differential tests pass (`tests/test_native.py`) |
| C2 | All 14 planted bugs caught (`scripts/planted_bugs.py`) | Held | 14 of 14 planted bugs caught |
| C3 | Single-thread `ff_bench` p99 for full 50 Hz unified step `< 1.0%` of `20,000 us` (`< 200 us`) | Held | 44.17 us p99 (27.26 us mean, 0.22% of 20 ms; MacBook Air laptop timing) |

Scorecard total: **5 of 9** predictions held (Track A: 1 of 3; Track B: 1 of 3; Track C: 3 of 3).
