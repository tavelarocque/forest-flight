# Realism: follow-up checks

Exploratory, run after the pre-registered results. Not pre-registered tests.

## The files

- 1178 cells. Forests per cell: [200]. Starting seed: [12000000].
- In the ideal simulator on these new forests the final policy scores 88.2 at density 0.80 and the last snapshot 72.0. Milestone 13 measured 87.7 and 72.0 on other forests.

## Which effect costs what

Points the final policy loses against ideal, with standard errors over ten policies.

| Effect | Density 0.15: low | middle | high | Density 0.80: low | middle | high |
|---|---|---|---|---|---|---|
| motor lag | 0.1 (0.2) | 0.2 (0.3) | 44.9 (10.3) | 4.6 (0.6) | 12.4 (1.2) | 71.6 (4.1) |
| sensor rate | 0.1 (0.2) | 0.0 (0.1) | 0.3 (0.1) | 3.7 (0.7) | 5.8 (1.2) | 13.5 (1.8) |
| sensor range | -0.1 (0.1) | 0.1 (0.2) | 1.5 (0.6) | 1.2 (0.6) | 2.2 (0.8) | 4.8 (2.0) |
| wind | 0.1 (0.1) | 1.2 (0.5) | 11.2 (1.6) | 4.8 (0.5) | 20.4 (2.2) | 55.8 (3.3) |
| extra mass | 0.1 (0.1) | 0.1 (0.2) | -0.1 (0.1) | 1.5 (0.6) | 0.7 (0.9) | 1.6 (1.2) |
| everything together | 0.2 (0.3) | 1.7 (0.4) | 80.3 (5.7) | 10.6 (0.8) | 40.6 (3.0) | 87.8 (1.4) |

At density 0.80 the five single losses add up to 15.9, 41.5 and 147.3 points at the three strengths. Everything together, which also adds range noise, loses 10.6, 40.6 and 87.8.

## How flights end

The final policy, percent of flights.

| Condition | Density | Reached the goal | Crashed | Left the area | Ran out of time |
|---|---|---|---|---|---|
| ideal | 0.15 | 99.7 | 0.3 | 0.0 | 0.0 |
| ideal | 0.80 | 88.1 | 11.5 | 0.2 | 0.1 |
| wind, 10% of weight | 0.15 | 98.4 | 1.5 | 0.0 | 0.1 |
| wind, 10% of weight | 0.80 | 67.7 | 31.8 | 0.3 | 0.2 |
| wind, 20% of weight | 0.15 | 88.5 | 10.8 | 0.6 | 0.1 |
| wind, 20% of weight | 0.80 | 32.4 | 64.8 | 2.9 | 0.0 |
| motor lag, 40 ms | 0.15 | 99.4 | 0.5 | 0.0 | 0.0 |
| motor lag, 40 ms | 0.80 | 75.7 | 23.9 | 0.3 | 0.1 |
| motor lag, 80 ms | 0.15 | 54.9 | 8.1 | 24.1 | 13.0 |
| motor lag, 80 ms | 0.80 | 16.6 | 68.5 | 13.6 | 1.5 |
| sensor rate, 10 a second | 0.15 | 99.4 | 0.6 | 0.0 | 0.0 |
| sensor rate, 10 a second | 0.80 | 74.6 | 24.7 | 0.4 | 0.2 |
| everything at the middle strength | 0.15 | 98.0 | 1.8 | 0.1 | 0.1 |
| everything at the middle strength | 0.80 | 47.5 | 50.9 | 1.2 | 0.4 |

## The learned policy against the classical pilot

Points lost against ideal in the training range (density 0.15).

| Condition | Final policy | Classical pilot |
|---|---|---|
| everything at the low strength | 0.2 | 4.5 |
| everything at the middle strength | 1.7 | 24.0 |
| everything at the high strength | 80.3 | 98.5 |
| motor lag, 80 ms | 44.9 | 98.5 |
| sensor rate, 10 a second | 0.3 | 3.5 |
| sensor range, 1.5 m | 1.5 | 5.0 |
| wind, 20% of weight | 11.2 | 3.0 |
| extra mass, 20% | -0.1 | 4.5 |

## Does the chosen snapshot stay ahead of the last one?

Chosen minus last, the same ten runs, at density 0.80 unless stated.

| Condition | Chosen minus last |
|---|---|
| ideal | +16.1 (4.9) |
| everything at the low strength | +14.2 (5.6) |
| everything at the middle strength | +2.4 (5.3) |
| everything at the high strength | -0.2 (0.2) |
| motor lag, 40 ms | +11.3 (5.8) |
| motor lag, 80 ms | -12.2 (4.8) |
| wind, 10% of weight | +14.8 (4.6) |
| wind, 20% of weight | +3.2 (3.0) |
| extra mass, 10% | +17.4 (5.0) |
| extra mass, 20% | +22.7 (6.1) |
| motor lag, 80 ms, density 0.15 | -33.2 (9.3) |
| extra mass, 20%, density 0.15 | +3.5 (3.1) |

With 80 ms of motor lag in the training range, policy by policy. Final: 8, 10, 43, 94, 76, 57, 30, 50, 83, 97. Last: 92, 72, 98, 96, 98, 88, 60, 98, 96, 83. Trained as before: 90, 65, 91, 7, 42, 94, 83, 90, 4, 22.

## Blocked-trained against trained as before

| Condition | Density | Blocked-trained, chosen | Trained as before, chosen | Difference |
|---|---|---|---|---|
| ideal | 0.80 | 88.2 | 79.2 | +8.9 (2.8) |
| everything at the low strength | 0.80 | 77.6 | 70.2 | +7.3 (3.1) |
| everything at the middle strength | 0.80 | 47.5 | 44.4 | +3.2 (4.2) |

Final policy with everything at the middle strength, policy by policy at density 0.80: 39, 46, 54, 39, 48, 32, 63, 42, 56, 57.
