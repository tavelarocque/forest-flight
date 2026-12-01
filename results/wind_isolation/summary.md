# Three-way fault isolation with a tilt-equilibrium wind arbiter: results

Nothing was trained. `unified` (10) and `both_estimate` (10) on 200 sealed test forests per cell from seed 33,000,000. Density 0.80, 70 ms motor lag, linear drag 0.25 s^-1. Monitor: threshold 0.15, 5 steps, warm-up 10, latched. Arbiter: `TiltWindEstimator(smoothing=0.8)`, margin 0.1, max_err 0.15, confirm 5 steps, warm-up 50 steps.

## Primary group (`unified`, M25 last snapshot)

| Condition | Unmonitored | Blank fallback | Ref fallback | Isolate | Iso - Blank (SE) | Isolation (P/R/B) |
|---|---|---|---|---|---|---|
| calm, imu | 86.0 | | | 86.0 | | trips 0.0% |
| wind 20%, imu | 73.2 | | | 73.2 | | trips 0.0% |
| wind 20%, flipped (-imu) | | 49.3 | 69.3 | 64.2 | +14.8 (1.7) | P:2% R:83% B:15% |
| wind 20%, large bias (+0.30) | | 47.7 | | 65.7 | +17.9 (1.7) | P:1% R:86% B:13% |
| wind 20%, mid-flight flip (1.5 s) | | 55.0 | | 68.8 | +13.8 (1.9) | P:1% R:86% B:2% |
| wind 20%, frozen (1.0 s) | 60.4 | | | 64.1 | vs raw +3.7 (0.9) | P:12% R:42% B:20% |
| wind 20%, ref flipped (-vel) | | 50.5 | 20.1 | 64.6 | +14.2 (2.0) | P:84% R:3% B:13% |
| wind 20%, ref large bias (+0.30) | | | 42.0 | 65.5 | vs ref +23.5 (2.8) | P:85% R:2% B:13% |
| wind 20%, dual fault (-imu, ref +0.30) | | 48.1 | | 46.0 | -2.2 (0.5) | P:14% R:10% B:74% |

## Continuity group (`both_estimate`, M20 chosen snapshot)

| Condition | Blank fallback | Ref fallback | Isolate | Iso - Blank (SE) | Isolation (P/R/B) |
|---|---|---|---|---|---|
| wind 20%, flipped (-imu) | 44.1 | | 58.1 | +14.0 (1.4) | P:2% R:87% B:11% |
| wind 20%, ref flipped (-vel) | 44.0 | 24.5 | 58.3 | +14.3 (1.5) | P:88% R:3% B:8% |
| wind 20%, dual fault (-imu, ref +0.30) | | | 41.7 | | P:14% R:11% B:74% |

## Spread across runs (`unified`)

- wind 20%, imu, unmonitored: 65.0 to 81.5, sd 5.0
- wind 20%, flipped, isolate: 60.5 to 68.5, sd 3.0
- wind 20%, large bias, isolate: 55.0 to 73.0, sd 5.0
- wind 20%, mid-flight flip, isolate: 63.0 to 75.5, sd 4.5
- wind 20%, frozen, isolate: 57.5 to 74.5, sd 5.0
- wind 20%, ref flipped, ref_fallback: 15.5 to 27.0, sd 4.0
- wind 20%, ref flipped, isolate: 60.0 to 72.5, sd 3.6
- wind 20%, ref large bias, ref_fallback: 33.5 to 47.5, sd 5.9
- wind 20%, ref large bias, isolate: 60.5 to 74.0, sd 3.7
- wind 20%, dual fault, blank_fallback: 39.5 to 54.0, sd 4.1
- wind 20%, dual fault, isolate: 38.0 to 51.5, sd 3.9

## Scorecard against docs/prereg_m28.md

| Prediction | Verdict | Measured |
|---|---|---|
| I1: normal calm (<=1 pt, <2% trips) and 20% wind (<=1.5 pts, <5% trips) | Held | calm +0.00 (0.0) 0.0%, wind +0.00 (0.0) 0.0% |
| I2: ref flipped (-vel) isolate beats ref >=40 and blank >=15 pts | Wrong | vs ref +44.55 (2.1), vs blank +14.15 (2.0) |
| I3: ref large bias (+0.30) isolate beats ref >=15 pts | Held | vs ref +23.50 (2.8) |
| I4: flipped (-imu) isolate beats blank >=15 and within 6 of ref | Wrong | vs blank +14.85 (1.7), vs ref -5.20 (1.1) |
| I5: large bias (>=15 vs blank) and mid-flip (>=10 vs blank) | Held | bias +17.95 (1.7), mid-flip +13.75 (1.9) |
| I6: frozen (1.0 s) isolate beats unmonitored >=2 pts | Held | vs raw +3.70 (0.9) |
| I7: dual fault within 3 pts of blank and wrong-latch <10% | Wrong | vs blank -2.20 (0.5), wrong-latch 23.9% |
| I8: both_estimate flipped >=12 vs blank; ref flipped >=30 vs ref and >=12 vs blank | Held | flip +14.00 (1.4), rflip vs ref +33.80 (1.8) vs blk +14.35 (1.5) |

Three-way tilt-arbiter isolation eliminates M27's reference-fault collapse while preserving primary-fault recovery at negligible normal-flight cost (I1 to I5): no.
When both sensors are corrupted simultaneously, margin-gated tilt-arbiter isolation fails safe to the blank floor (I7): no. -2.2 (0.5), wrong-latch 23.9%.
