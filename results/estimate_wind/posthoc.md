# Milestone 19: exploratory checks

Written after the results existed. None of this was pre-registered and none of it is a result of the milestone.

## 1. A check on the plumbing

In calm air the true wind is zero, so a told policy with its input left blank sees exactly what it sees when told the truth. Its flights should be identical, forest by forest. All 2,000 identical: yes.

With the estimate in calm air the input is not exactly zero, and some flights end differently. Out of 2,000: estimate, exact velocity 270, estimate, velocity error 0.02 m/s 280, estimate, velocity error 0.05 m/s 310. The success rates still agree within about a point, so these are flights that were close either way.

## 2. How flights end at density 0.80

Share of the 2,000 flights of the told policies (4,000 for the ordinary group), in percent.

| Policies | Wind input | Wind | Success | Crash | Out of bounds | Timed out |
|---|---|---|---|---|---|---|
| trained with the wind | told the true wind | wind 10% | 67.0 | 32.7 | 0.1 | 0.2 |
| trained with the wind | estimate, exact velocity | wind 10% | 66.6 | 33.1 | 0.1 | 0.1 |
| trained with the wind | estimate, velocity error 0.02 m/s | wind 10% | 63.7 | 35.9 | 0.1 | 0.2 |
| trained with the wind | estimate, velocity error 0.05 m/s | wind 10% | 64.8 | 35.1 | 0.0 | 0.1 |
| trained with the wind | told nothing | wind 10% | 49.9 | 50.0 | 0.1 | 0.0 |
| ordinary | none | wind 10% | 60.9 | 39.0 | 0.1 | 0.0 |
| velocity history | none | wind 10% | 67.3 | 32.6 | 0.0 | 0.0 |
| trained with the wind | told the true wind | wind 20% | 59.8 | 40.1 | 0.1 | 0.0 |
| trained with the wind | estimate, exact velocity | wind 20% | 59.6 | 40.2 | 0.2 | 0.1 |
| trained with the wind | estimate, velocity error 0.02 m/s | wind 20% | 55.8 | 43.8 | 0.4 | 0.1 |
| trained with the wind | estimate, velocity error 0.05 m/s | wind 20% | 52.6 | 46.9 | 0.4 | 0.1 |
| trained with the wind | told nothing | wind 20% | 22.5 | 75.2 | 2.2 | 0.0 |
| ordinary | none | wind 20% | 37.5 | 62.4 | 0.2 | 0.0 |
| velocity history | none | wind 20% | 46.4 | 53.5 | 0.1 | 0.0 |

## 3. Which flights the estimate loses

Forest by forest against the same policy told the truth. Lost: succeeded with the truth and failed with the estimate. Won: the other way. Out of 2,000 flights.

| Wind input | Wind | Lost | Won | Net |
|---|---|---|---|---|
| estimate, exact velocity | wind 10% | 144 | 136 | -8 |
| estimate, velocity error 0.02 m/s | wind 10% | 267 | 202 | -65 |
| estimate, velocity error 0.05 m/s | wind 10% | 294 | 249 | -45 |
| told nothing | wind 10% | 590 | 247 | -343 |
| estimate, exact velocity | wind 20% | 175 | 170 | -5 |
| estimate, velocity error 0.02 m/s | wind 20% | 342 | 262 | -80 |
| estimate, velocity error 0.05 m/s | wind 20% | 421 | 278 | -143 |
| told nothing | wind 20% | 911 | 165 | -746 |

## 4. Estimate error against what it costs

Each row is one input and condition at density 0.80, means over the ten told policies.

| Wind input | Condition | Mean error, share of weight | Success against the truth |
|---|---|---|---|
| estimate, exact velocity | no wind | 0.003 | -1.0 (1.2) |
| estimate, exact velocity | wind 10% | 0.004 | -0.4 (1.0) |
| estimate, exact velocity | wind 20% | 0.005 | -0.2 (0.8) |
| estimate, exact velocity | wind 10%, lag 110 ms | 0.019 | -0.0 (0.9) |
| estimate, velocity error 0.02 m/s | no wind | 0.012 | +0.2 (1.1) |
| estimate, velocity error 0.02 m/s | wind 10% | 0.031 | -3.2 (1.3) |
| estimate, velocity error 0.02 m/s | wind 20% | 0.060 | -4.0 (1.4) |
| estimate, velocity error 0.02 m/s | wind 10%, lag 110 ms | 0.035 | -1.8 (1.3) |
| estimate, velocity error 0.05 m/s | no wind | 0.016 | -0.5 (1.1) |
| estimate, velocity error 0.05 m/s | wind 10% | 0.042 | -2.3 (1.0) |
| estimate, velocity error 0.05 m/s | wind 20% | 0.083 | -7.2 (1.1) |
| estimate, velocity error 0.05 m/s | wind 10%, lag 110 ms | 0.044 | -3.3 (1.1) |

Rank correlation between error and loss over these twelve rows: +0.79. The exact estimate with motors at 110 ms has the largest error of the exact rows (the motor model is wrong) and loses nothing, so the size of the error alone does not set the loss.

## 5. Policy by policy at 20% wind, density 0.80

| Policy | Truth | Exact | Error 0.02 | Error 0.05 | Blank |
|---|---|---|---|---|---|
| run_10000_ck_10 | 61.5 | 63.0 | 61.5 | 53.5 | 21.5 |
| run_10100_ck_8 | 45.0 | 44.0 | 46.0 | 40.0 | 19.0 |
| run_10200_ck_10 | 65.5 | 62.5 | 57.0 | 56.0 | 31.0 |
| run_10300_ck_8 | 53.5 | 56.0 | 52.5 | 50.5 | 14.0 |
| run_10400_ck_10 | 52.5 | 51.5 | 52.0 | 44.0 | 15.0 |
| run_10500_ck_8 | 71.0 | 71.5 | 66.5 | 65.0 | 29.0 |
| run_10600_ck_7 | 60.5 | 58.0 | 58.5 | 59.5 | 26.5 |
| run_10700_ck_10 | 69.5 | 72.5 | 62.0 | 61.5 | 25.5 |
| run_10800_ck_8 | 58.5 | 54.0 | 45.5 | 47.0 | 21.5 |
| run_10900_ck_9 | 60.5 | 62.5 | 56.5 | 49.5 | 22.0 |

With a velocity error of 0.05 m/s, 10 of 10 policies score below their own truth at 20% wind, and 10 of 10 score above the ordinary group's mean.

## 6. The same policies on new forests

Milestone 18 test forests (from seed 20,000,000) against these (from 22,000,000), density 0.80.

| Policies | Calm | Wind 10% | Wind 20% |
|---|---|---|---|
| told the true wind | 70.0 then 69.5 | 68.3 then 67.0 | 61.5 then 59.8 |
| ordinary | 69.3 then 68.5 | 59.5 then 60.9 | 38.2 then 37.5 |
| velocity history | 76.1 then 75.2 | 68.5 then 67.3 | 46.4 then 46.4 |

## 7. Smoothing time, on new forests

Flown after the results, on 200 forests a cell from seed 24,000,000, never used before. Velocity error 0.02 m/s. Success against the same policy told the truth on the same forests, mean over the ten policies.

| Smoothing | Wind 10% | Wind 20% | Mean error at 10% | Mean error at 20% |
|---|---|---|---|---|
| told the truth | 68.2% | 61.5% | | |
| 0.1 s | -2.4 (0.9) | -5.6 (0.9) | 0.031 | 0.048 |
| 0.2 s | -0.4 (1.2) | -7.0 (1.3) | 0.031 | 0.060 |
| 0.4 s | -1.5 (1.3) | -9.7 (1.1) | 0.039 | 0.080 |

