# Run-time assurance results: ensembles

Success rate in percent on 200 fresh held-out forests per cell (forest seeds from 2,000,000), the same forests for every arm in a row.

## Ensemble against its members

| Condition | Single: worst | Single: median | Single: best | Ensemble mean | 95% interval | Ensemble medoid | Members the mean ensemble beats |
|---|---|---|---|---|---|---|---|
| density 0.15 (in training range) | 98.0 | 100.0 | 100.0 | 97.5 | 94.3 to 98.9 | 99.5 | 0 of 10 |
| density 0.30 | 97.0 | 98.0 | 99.5 | 97.5 | 94.3 to 98.9 | 97.5 | 2 of 10 |
| density 0.50 | 71.0 | 91.8 | 98.5 | 90.5 | 85.6 to 93.8 | 94.5 | 4 of 10 |
| density 0.80 | 36.0 | 70.2 | 88.0 | 64.5 | 57.7 to 70.8 | 70.5 | 3 of 10 |
| left half of fan dead, density 0.15 | 70.0 | 84.2 | 98.5 | 85.0 | 79.4 to 89.3 | 89.0 | 6 of 10 |
| centre 5 beams dead, density 0.15 | 72.5 | 79.2 | 90.0 | 78.0 | 71.8 to 83.2 | 76.0 | 4 of 10 |

## Forest by forest

Pooled over the ten members: forests where only the mean ensemble succeeded, and forests where only the single member did.

| Condition | Only the ensemble succeeded | Only the member succeeded |
|---|---|---|
| density 0.15 (in training range) | 5 | 49 |
| density 0.30 | 38 | 50 |
| density 0.50 | 161 | 166 |
| density 0.80 | 333 | 445 |
| left half of fan dead, density 0.15 | 208 | 214 |
| centre 5 beams dead, density 0.15 | 279 | 316 |

## Disagreement between members as a warning signal

Disagreement is the spread of the ten members' actions, averaged over a flight of the mean ensemble. The last column asks whether flights that failed had higher disagreement than flights that succeeded: 0.5 is no better than a coin, 1.0 is perfect.

| Condition | Mean disagreement | On successful flights | On failed flights | Failure prediction (AUC) |
|---|---|---|---|---|
| density 0.15 (in training range) | 0.097 | 0.095 | 0.154 | 0.99 (5 failures) |
| density 0.30 | 0.123 | 0.122 | 0.149 | 0.95 (5 failures) |
| density 0.50 | 0.152 | 0.149 | 0.179 | 0.96 (19 failures) |
| density 0.80 | 0.180 | 0.172 | 0.195 | 0.94 (71 failures) |
| left half of fan dead, density 0.15 | 0.090 | 0.085 | 0.114 | 0.90 (30 failures) |
| centre 5 beams dead, density 0.15 | 0.106 | 0.098 | 0.133 | 0.93 (44 failures) |

## Flight time on successful flights (seconds)

| Condition | Single, mean over seeds | Ensemble mean | Ensemble medoid |
|---|---|---|---|
| density 0.15 (in training range) | 3.93 | 3.96 | 3.91 |
| density 0.30 | 4.04 | 4.09 | 4.02 |
| density 0.50 | 4.20 | 4.29 | 4.18 |
| density 0.80 | 4.41 | 4.46 | 4.37 |
| left half of fan dead, density 0.15 | 3.89 | 3.91 | 3.88 |
| centre 5 beams dead, density 0.15 | 3.86 | 3.81 | 3.76 |
