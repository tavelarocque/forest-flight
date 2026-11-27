# Wind training results

10 runs in each arm, 10 snapshots each, the same training budget in every arm. 200 forests per cell, except the two blocked-sensor validation checks, which use 50. Success rate in percent. Every flight has 70 ms of motor lag unless stated. Wind is a share of the vehicle's weight. "Chosen" is the snapshot kept by the staged rule on validation flights with wind at 10%.

## Chosen

| Arm | density 0.80, wind 10% | density 0.80, no wind | density 0.15, wind 10% | density 0.80, wind 20% | left 5 blocked, wind 10% | density 0.80, no wind, lag 110 ms |
|---|---|---|---|---|---|---|
| base | 51.9 | 74.8 | 97.8 | 18.8 | 97.0 | 46.0 |
| wind | 55.8 | 69.4 | 98.4 | 34.8 | 98.5 | 52.1 |
| wind+wide | 62.9 | 73.8 | 98.4 | 38.8 | 98.5 | 66.5 |

## Last snapshot

| Arm | density 0.80, wind 10% | density 0.80, no wind | density 0.15, wind 10% | density 0.80, wind 20% | left 5 blocked, wind 10% | density 0.80, no wind, lag 110 ms |
|---|---|---|---|---|---|---|
| base | 46.1 | 68.6 | 97.0 | 19.0 | 96.0 | 39.1 |
| wind | 50.9 | 59.5 | 97.9 | 31.6 | 97.8 | 46.6 |
| wind+wide | 59.0 | 69.7 | 98.3 | 37.4 | 98.3 | 64.3 |

## Typical mature snapshot

| Arm | density 0.80, wind 10% | density 0.80, no wind | density 0.15, wind 10% | density 0.80, wind 20% | left 5 blocked, wind 10% | density 0.80, no wind, lag 110 ms |
|---|---|---|---|---|---|---|
| base | 39.4 | 59.1 | 94.0 | 14.9 | 93.1 | 43.3 |
| wind | 38.8 | 45.8 | 95.0 | 23.2 | 94.3 | 38.0 |
| wind+wide | 42.3 | 50.5 | 94.6 | 24.5 | 94.0 | 47.0 |

## Differences between arms, chosen snapshot

With the standard error for two separate groups of runs.

| Comparison | density 0.80, wind 10% | density 0.80, no wind | density 0.15, wind 10% | density 0.80, wind 20% | left 5 blocked, wind 10% | density 0.80, no wind, lag 110 ms |
|---|---|---|---|---|---|---|
| wind minus base | +3.9 (3.2) | -5.3 (3.4) | +0.6 (0.3) | +16.0 (2.5) | +1.5 (0.7) | +6.1 (7.0) |
| wind+wide minus base | +11.0 (3.5) | -0.9 (4.4) | +0.6 (0.6) | +20.0 (2.3) | +1.4 (0.7) | +20.5 (5.7) |
| wind+wide minus wind | +7.1 (4.0) | +4.4 (4.3) | +0.0 (0.5) | +4.0 (3.0) | -0.1 (0.4) | +14.4 (6.5) |

## Inside each arm

| Arm | What wind at 10% costs the chosen snapshot at density 0.80 | Chosen minus last at density 0.80 with wind | Runs whose chosen snapshot copes with the left sensor blocked in wind | Snapshot kept |
|---|---|---|---|---|
| base | 22.9 (2.6) | +5.8 (1.8) | 10 of 10 | 9, 5, 9, 10, 10, 9, 8, 10, 7, 9 |
| wind | 13.6 (1.5) | +5.0 (2.6) | 10 of 10 | 9, 9, 10, 10, 7, 10, 7, 8, 7, 9 |
| wind+wide | 11.0 (1.4) | +3.8 (1.9) | 10 of 10 | 10, 9, 10, 10, 8, 9, 10, 9, 10, 9 |

## Scorecard against docs/prereg_m16.md

| Prediction | Verdict | Measured |
|---|---|---|
| W1: wind at 10% of weight costs the base arm at least 10 points at density 0.80 | Held | 22.9 (2.6): 74.8% calm, 51.9% in wind |
| W2: wind training wins back at least half of that | Wrong | 17%, +3.9 (3.2), to 55.8% |
| W3: in the training range with wind at 10%, the wind arm keeps at least 95% | Held | 98.4%; base 97.8% |
| W4: wind training costs no more than 5 points in calm air at density 0.80 | Wrong | -5.3 (3.4) |
| W5: blocked-sensor tolerance survives wind: the wind arm's chosen snapshot copes in at least 9 of 10 runs | Held | 10 of 10; base 10, wind+wide 10 |
| W6: past the trained range, with wind at 20%, the wind arm beats the base arm by at least 10 points | Held | +16.0 (2.5): 34.8% against 18.8% |
| W7: trained on lag up to 130 ms, the policy loses no more than 15 points at 110 ms, and beats the wind arm there by at least 10 | Held | loses 7.4 (1.6); +14.4 (6.5) against the wind arm |
| W8: the wider lag range costs no more than 5 points at density 0.80 with wind | Held | +7.1 (4.0) |

The policy can be trained to hold its dense-forest result in wind (W2 and W3): no.
