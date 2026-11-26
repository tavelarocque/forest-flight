# Realism results

10 policies in each learned group and the classical pilot, 200 forests per cell, forests from seed 12,000,000. Success rate in percent. No policy was retrained or chosen again for this test.

## Density 0.15

| Condition | Blocked-trained, chosen | Blocked-trained, last snapshot | Trained as before, chosen | Classical pilot | Points the blocked-trained, chosen policy loses against ideal |
|---|---|---|---|---|---|
| ideal | 99.7 | 99.5 | 99.7 | 98.5 |  |
| everything at the low strength | 99.5 | 99.2 | 99.5 | 94.0 | 0.2 (0.3) |
| everything at the middle strength | 98.0 | 94.9 | 97.5 | 74.5 | 1.7 (0.4) |
| everything at the high strength | 19.4 | 21.8 | 17.8 | 0.0 | 80.3 (5.7) |
| motor lag, 20 ms | 99.5 | 99.5 | 99.5 | 97.5 | 0.1 (0.2) |
| motor lag, 40 ms | 99.5 | 99.2 | 99.3 | 92.5 | 0.2 (0.3) |
| motor lag, 80 ms | 54.9 | 88.0 | 58.8 | 0.0 | 44.9 (10.3) |
| sensor rate, 25 a second | 99.5 | 99.3 | 99.8 | 97.0 | 0.1 (0.2) |
| sensor rate, 17 a second | 99.7 | 99.5 | 99.4 | 95.5 | 0.0 (0.1) |
| sensor rate, 10 a second | 99.4 | 99.0 | 99.4 | 95.0 | 0.3 (0.1) |
| sensor range, 3 m | 99.8 | 99.7 | 99.5 | 98.5 | -0.1 (0.1) |
| sensor range, 2 m | 99.6 | 99.7 | 98.8 | 96.5 | 0.1 (0.2) |
| sensor range, 1.5 m | 98.2 | 98.5 | 97.9 | 93.5 | 1.5 (0.6) |
| wind, 5% of weight | 99.6 | 99.2 | 99.6 | 98.5 | 0.1 (0.1) |
| wind, 10% of weight | 98.5 | 97.3 | 98.8 | 97.0 | 1.2 (0.5) |
| wind, 20% of weight | 88.5 | 85.9 | 90.0 | 95.5 | 11.2 (1.6) |
| extra mass, 5% | 99.7 | 99.6 | 99.5 | 96.0 | 0.1 (0.1) |
| extra mass, 10% | 99.7 | 99.4 | 99.9 | 97.0 | 0.1 (0.2) |
| extra mass, 20% | 99.8 | 96.3 | 99.8 | 94.0 | -0.1 (0.1) |

## Density 0.80

| Condition | Blocked-trained, chosen | Blocked-trained, last snapshot | Trained as before, chosen | Classical pilot | Points the blocked-trained, chosen policy loses against ideal |
|---|---|---|---|---|---|
| ideal | 88.2 | 72.0 | 79.2 | 21.0 |  |
| everything at the low strength | 77.6 | 63.4 | 70.2 | 11.0 | 10.6 (0.8) |
| everything at the middle strength | 47.5 | 45.1 | 44.4 | 0.5 | 40.6 (3.0) |
| everything at the high strength | 0.3 | 0.6 | 0.2 | 0.0 | 87.8 (1.4) |
| motor lag, 20 ms | 83.5 | 70.0 | 76.2 | 15.0 | 4.6 (0.6) |
| motor lag, 40 ms | 75.7 | 64.4 | 71.2 | 3.0 | 12.4 (1.2) |
| motor lag, 80 ms | 16.6 | 28.8 | 12.2 | 0.0 | 71.6 (4.1) |
| sensor rate, 25 a second | 84.5 | 70.2 | 76.0 | 23.0 | 3.7 (0.7) |
| sensor rate, 17 a second | 82.4 | 68.3 | 73.2 | 19.0 | 5.8 (1.2) |
| sensor rate, 10 a second | 74.7 | 62.0 | 65.7 | 16.5 | 13.5 (1.8) |
| sensor range, 3 m | 86.9 | 72.2 | 79.2 | 21.0 | 1.2 (0.6) |
| sensor range, 2 m | 86.0 | 75.1 | 75.0 | 19.0 | 2.2 (0.8) |
| sensor range, 1.5 m | 83.4 | 74.8 | 76.8 | 17.0 | 4.8 (2.0) |
| wind, 5% of weight | 83.3 | 67.5 | 75.6 | 24.0 | 4.8 (0.5) |
| wind, 10% of weight | 67.7 | 53.0 | 63.9 | 20.5 | 20.4 (2.2) |
| wind, 20% of weight | 32.4 | 29.1 | 32.0 | 22.0 | 55.8 (3.3) |
| extra mass, 5% | 86.7 | 72.0 | 79.3 | 19.5 | 1.5 (0.6) |
| extra mass, 10% | 87.5 | 70.2 | 79.0 | 15.5 | 0.7 (0.9) |
| extra mass, 20% | 86.5 | 63.8 | 76.7 | 13.0 | 1.6 (1.2) |

## Chosen against last snapshot, the same ten runs

| Condition | Density | Chosen minus last |
|---|---|---|
| ideal | density 0.15 | +0.2 (0.2) |
| ideal | density 0.80 | +16.1 (4.9) |
| everything at the low strength | density 0.15 | +0.3 (0.4) |
| everything at the low strength | density 0.80 | +14.2 (5.6) |
| everything at the middle strength | density 0.15 | +3.1 (2.6) |
| everything at the middle strength | density 0.80 | +2.4 (5.3) |
| everything at the high strength | density 0.15 | -2.4 (8.9) |
| everything at the high strength | density 0.80 | -0.2 (0.2) |

## Scorecard against docs/prereg_m14.md

| Prediction | Verdict | Measured |
|---|---|---|
| T1: on new forests in the ideal simulator the chosen snapshot beats the last one at density 0.80 by more than twice its standard error | Held | +16.1 (4.9) |
| T2: everything at the low strength is survivable: at least 90% in range and no more than 10 points lost at density 0.80 | Wrong | 99.5% in range, 10.6 points lost |
| T3: everything at the middle strength is not: more than 15 points lost at density 0.80 | Held | 40.6 points lost (3.0) |
| T4: choosing the snapshot still pays with everything at the low strength: chosen beats last at density 0.80 by more than twice its standard error | Held | +14.2 (5.6) |
| T5: at the middle strength, sensor range costs the most at density 0.80 of the five factors | Wrong | motor lag 12.4, sensor rate 5.8, sensor range 2.2, wind 20.4, extra mass 0.7 |
| T6: 10% extra mass is nearly free: no more than 3 points lost in range and 5 at density 0.80 | Held | 0.1 and 0.7 |
| T7: in range with everything at the middle strength, the learned policy loses more than the classical pilot | Wrong | 1.7 against 24.0 points |
| T8: no factor at its high strength helps at density 0.80 by more than twice its standard error | Held | none helps |

The result survives a mildly realistic simulator (T2): no. Choosing the snapshot still pays there (T4): yes.
