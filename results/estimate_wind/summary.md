# A wind estimate in place of the true wind: results

Nothing was trained. 10 policies that were trained with the true wind as an input, flown with that input filled five ways. 20 ordinary policies and 10 velocity-history policies fly the same forests for reference. All are the snapshots milestone 18 chose. 200 forests per cell. Success rate in percent, mean over the policies of a group. 70 ms of motor lag unless stated. Wind is a share of the vehicle's weight. The estimator always assumes 70 ms of motor lag.

## Success

| Policies | Wind input | density 0.80, no wind | density 0.80, wind 10% | density 0.80, wind 20% | density 0.80, wind 10%, lag 110 ms | density 0.15, wind 10% |
|---|---|---|---|---|---|---|
| trained with the wind | told the true wind | 69.5 | 67.0 | 59.8 | 60.6 | 98.4 |
| trained with the wind | estimate, exact velocity | 68.5 | 66.6 | 59.5 | 60.6 | 98.4 |
| trained with the wind | estimate, velocity error 0.02 m/s | 69.8 | 63.8 | 55.8 | 58.9 | 98.4 |
| trained with the wind | estimate, velocity error 0.05 m/s | 69.0 | 64.8 | 52.6 | 57.4 | 98.2 |
| trained with the wind | told nothing | 69.5 | 49.9 | 22.5 | 45.2 | 96.4 |
| ordinary | none | 68.5 | 60.9 | 37.5 | 55.4 | 98.6 |
| velocity history | none | 75.2 | 67.3 | 46.4 | 63.0 | 98.8 |

## Against the true wind, the same policies and forests

Mean of the differences policy by policy, with its standard error.

| Wind input | density 0.80, no wind | density 0.80, wind 10% | density 0.80, wind 20% | density 0.80, wind 10%, lag 110 ms | density 0.15, wind 10% |
|---|---|---|---|---|---|
| estimate, exact velocity | -1.0 (1.2) | -0.4 (1.0) | -0.2 (0.8) | -0.0 (0.9) | +0.0 (0.2) |
| estimate, velocity error 0.02 m/s | +0.2 (1.1) | -3.2 (1.3) | -4.0 (1.4) | -1.8 (1.3) | +0.0 (0.3) |
| estimate, velocity error 0.05 m/s | -0.5 (1.1) | -2.3 (1.0) | -7.2 (1.1) | -3.3 (1.1) | -0.2 (0.3) |
| told nothing | +0.0 (0.0) | -17.1 (1.7) | -37.3 (1.6) | -15.4 (1.0) | -2.0 (0.5) |

## What wind costs

The score in calm air minus the score in wind, at density 0.80, for the same policies with the same input.

| Policies | Wind input | Calm | Cost of a 10% wind | Cost of a 20% wind |
|---|---|---|---|---|
| trained with the wind | told the true wind | 69.5 | 2.5 (1.7) | 9.8 (2.0) |
| trained with the wind | estimate, exact velocity | 68.5 | 1.9 (1.2) | 9.0 (1.8) |
| trained with the wind | estimate, velocity error 0.02 m/s | 69.8 | 6.0 (1.2) | 13.9 (2.4) |
| trained with the wind | estimate, velocity error 0.05 m/s | 69.0 | 4.3 (1.0) | 16.4 (2.0) |
| trained with the wind | told nothing | 69.5 | 19.7 (2.5) | 47.0 (3.0) |
| ordinary | none | 68.5 | 7.5 (0.9) | 31.0 (1.9) |
| velocity history | none | 75.2 | 7.9 (1.7) | 28.9 (2.4) |

## How far the estimate is from the truth

Mean distance between the estimate and the true wind during the flights, as a share of weight.

| Wind input | density 0.80, no wind | density 0.80, wind 10% | density 0.80, wind 20% | density 0.80, wind 10%, lag 110 ms | density 0.15, wind 10% |
|---|---|---|---|---|---|
| estimate, exact velocity | 0.003 | 0.004 | 0.005 | 0.019 | 0.003 |
| estimate, velocity error 0.02 m/s | 0.012 | 0.031 | 0.060 | 0.035 | 0.030 |
| estimate, velocity error 0.05 m/s | 0.016 | 0.042 | 0.083 | 0.044 | 0.041 |

## Scorecard against docs/prereg_m19.md

| Prediction | Verdict | Measured |
|---|---|---|
| E1: the estimate from an exact velocity matches the true wind within 2 points at 10% and at 20% wind | Held | -0.4 (1.0) and -0.2 (0.8) |
| E2: told nothing, these policies lose at least 15 points at 20% wind | Held | -37.3 (1.6): 22.5% against 59.8% |
| E3: told nothing, they are no more than 5 points above the ordinary policies at 20% wind | Held | -15.0 (2.4): ordinary 37.5% |
| E4: with a velocity error of 0.02 m/s the estimate is within 3 points of the true wind at 10% wind and within 5 at 20% | Wrong | -3.2 (1.3) and -4.0 (1.4) |
| E5: with a velocity error of 0.05 m/s the estimate still beats the ordinary policies by at least 10 points at 20% wind | Held | +15.2 (3.0): 52.6% |
| E6: that noisier estimate costs no more than 4 points in calm air, where the true wind is zero | Held | -0.5 (1.1) |
| E7: with motors at 110 ms and 70 ms assumed, the exact-velocity estimate is within 3 points of the true wind | Held | -0.0 (0.9) |
| E8: on these new forests, told the true wind beats the ordinary policies by at least 15 points at 20% wind and loses no more than 5 to a 10% wind | Held | +22.3 (3.0); cost 2.5 (1.7) |

The wind input can be worked out from what the policy already senses (E1): yes.
The estimate is still worth having with a velocity error of 0.05 m/s (at 20% wind it keeps these policies at least 10 points above what they score told nothing, and E6 holds): yes. +30.1 (1.7) at 20% wind, -0.5 in calm air.
The estimator recipe replaces the velocity history as the best usable recipe (with a velocity error of 0.02 m/s, at least as good at 10% wind and no more than 3 points below in calm air): no. Against the velocity-history policies: -5.5 (4.0) at no wind, -3.6 (3.6) at wind 10%, +9.4 (2.7) at wind 20%.
