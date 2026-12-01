# Tightened three-way wind fault isolation with unlatching (M30): results

Nothing was trained. `unified` (10) and `both_estimate` (10) on 200 sealed test forests per cell from seed 35,000,000. Density 0.80, 70 ms motor lag, linear drag 0.25 s^-1. `isolate_v2`: margin 0.12, max_err 0.13, confirm 15 steps, warm-up 25 steps, unlatch_err 0.2 (15 steps). `isolate_v1` (M28): margin 0.1, max_err 0.15, confirm 5, warm-up 50, permanent latch.

## Primary group (`unified`, M25 last snapshot)

| Condition | Unmonitored | Blank | Ref | M28 v1 | M30 v2 | v2 - Blank (SE) | v2 End (P/R/B) |
|---|---|---|---|---|---|---|---|
| calm, imu | 85.5 | | | | 85.5 | | trips 0.0% |
| wind 20%, imu | 73.8 | | | | 73.8 | | trips 0.0% |
| wind 20%, flipped (-imu) | | 50.7 | 71.8 | 65.3 | 63.9 | +13.2 (1.7) | P:1% R:71% B:27% |
| wind 20%, large bias (+0.30) | | 50.0 | | | 65.0 | +14.9 (1.7) | P:1% R:74% B:25% |
| wind 20%, mid-flight flip (1.5 s) | | 57.8 | | | 67.0 | +9.2 (1.1) | P:0% R:67% B:23% |
| wind 20%, frozen (1.0 s) | 62.0 | | | | 62.8 | vs raw +0.7 (0.9) | P:1% R:23% B:50% |
| wind 20%, ref flipped (-vel) | | 51.0 | 23.9 | 65.5 | 63.9 | +12.8 (1.5) | P:70% R:2% B:28% |
| wind 20%, ref large bias (+0.30) | | | 40.8 | | 65.0 | vs ref +24.2 (2.2) | P:73% R:1% B:26% |
| wind 20%, dual fault (-imu, ref +0.30) | | 50.2 | | 48.7 | 49.9 | -0.3 (0.4) | P:6% R:1% B:92% (ever 17.1%, unl 11.0%) |

## Continuity group (`both_estimate`, M20 chosen snapshot)

| Condition | Blank | Ref | M30 v2 | v2 Diff (SE) | v2 End (P/R/B) |
|---|---|---|---|---|---|
| wind 20%, flipped (-imu) | 43.7 | | 57.9 | vs blk +14.2 (1.8) | P:2% R:76% B:22% |
| wind 20%, ref flipped (-vel) | | 25.4 | 58.5 | vs ref +33.1 (1.7) | P:75% R:2% B:23% |
| wind 20%, dual fault (-imu, ref +0.30) | | | 42.6 | | P:6% R:1% B:92% (ever 19.3%, unl 13.1%) |

## Spread across runs (`unified`)

- wind 20%, imu, unmonitored: 68.5 to 80.0, sd 3.9
- wind 20%, flipped, isolate_v1: 60.5 to 70.0, sd 3.3
- wind 20%, flipped, isolate_v2: 59.5 to 70.5, sd 4.0
- wind 20%, large bias, isolate_v2: 57.5 to 72.0, sd 4.0
- wind 20%, mid-flight flip, isolate_v2: 60.5 to 73.5, sd 3.7
- wind 20%, frozen, isolate_v2: 56.5 to 71.5, sd 4.8
- wind 20%, ref flipped, ref_fallback: 17.0 to 31.5, sd 5.3
- wind 20%, ref flipped, isolate_v1: 59.5 to 71.5, sd 3.6
- wind 20%, ref flipped, isolate_v2: 59.0 to 70.0, sd 3.8
- wind 20%, ref large bias, isolate_v2: 59.0 to 71.5, sd 4.0
- wind 20%, dual fault, blank_fallback: 41.0 to 56.5, sd 5.4
- wind 20%, dual fault, isolate_v1: 41.0 to 57.0, sd 4.7
- wind 20%, dual fault, isolate_v2: 42.0 to 56.5, sd 4.5

## Scorecard against docs/prereg_m30.md

| Prediction | Verdict | Measured |
|---|---|---|
| J1: normal calm (<=1 pt, <2% trips) and 20% wind (<=1.5 pts, <5% trips) | Held | calm +0.00 (0.0) 0.0%, wind +0.00 (0.0) 0.0% |
| J2: ref flipped (-vel) v2 beats ref >=40 and blank >=15 pts | Wrong | vs ref +40.00 (1.8), vs blank +12.85 (1.5) |
| J3: ref large bias (+0.30) v2 beats ref >=15 pts | Held | vs ref +24.25 (2.2) |
| J4: flipped (-imu) v2 beats blank >=15 and within 6 of ref | Wrong | vs blank +13.15 (1.7), vs ref -7.90 (1.2) |
| J5: large bias (>=15 vs blank) and mid-flip (>=10 vs blank) | Wrong | bias +14.95 (1.7), mid-flip +9.25 (1.1) |
| J6: frozen (1.0 s) v2 beats unmonitored >=2 pts | Wrong | vs raw +0.70 (0.9) |
| J7: dual fault within 3 pts of blank, end wrong-latch <10%, and >=10 pts below v1 | Held | vs blank -0.30 (0.4), end wrong 6.8% vs v1 27.7% (drop +20.9) |
| J8: both_estimate flip >=12 vs blk, rflip >=30 vs ref, dual wrong <10% | Held | flip +14.20 (1.8), rflip +33.10 (1.7), dual wrong 6.8% |

Tightened three-way tilt-arbiter isolation eliminates M27's reference-fault collapse while preserving primary-fault recovery at negligible normal-flight cost (J1 to J5): no.
Stricter confirmation plus continuous unlatching keeps simultaneous dual-sensor faults safely on the blank floor (<10% wrong-latch) (J7): yes. -0.3 (0.4), end wrong 6.8% (ever 17.1%, unlatched 11.0%).
