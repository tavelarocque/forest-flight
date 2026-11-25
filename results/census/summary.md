# Seed census results

10 seeds of the unchanged recipe. Success rate in percent, on the same held-out forests for every pilot in a row.

## Every seed, every condition

| Condition | Classical | s0 | s1 | s2 | s3 | s4 | s5 | s6 | s7 | s8 | s9 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| density 0.15 (in training range) | 97.0 | 99.0 | 100.0 | 99.0 | 99.0 | 98.0 | 99.5 | 100.0 | 98.5 | 100.0 | 98.0 |
| density 0.30 | 91.0 | 99.0 | 97.0 | 99.0 | 97.5 | 97.0 | 95.5 | 99.0 | 96.5 | 99.0 | 96.5 |
| density 0.50 | 66.5 | 92.0 | 93.5 | 97.5 | 94.5 | 87.0 | 77.5 | 95.0 | 90.0 | 96.5 | 85.5 |
| density 0.80 | 25.0 | 64.5 | 62.0 | 81.5 | 80.0 | 72.5 | 38.5 | 85.5 | 62.5 | 89.5 | 63.5 |
| left half of fan dead, density 0.15 | 86.0 | 71.0 | 81.5 | 97.5 | 73.0 | 93.5 | 91.0 | 93.5 | 77.5 | 80.0 | 81.5 |
| centre 5 beams dead, density 0.15 | 80.0 | 81.5 | 77.0 | 85.5 | 80.5 | 79.5 | 78.5 | 71.0 | 91.5 | 73.5 | 73.5 |

## Spread across seeds

| Condition | Min | Median | Max | Range | Std dev | Mean and 95% interval over seeds | Seeds above classical |
|---|---|---|---|---|---|---|---|
| density 0.15 (in training range) | 98.0 | 99.0 | 100.0 | 2.0 | 0.8 | 99.1 (98.7 to 99.5) | 10 of 10 |
| density 0.30 | 95.5 | 97.2 | 99.0 | 3.5 | 1.3 | 97.6 (96.8 to 98.3) | 10 of 10 |
| density 0.50 | 77.5 | 92.8 | 97.5 | 20.0 | 6.1 | 90.9 (87.0 to 94.2) | 10 of 10 |
| density 0.80 | 38.5 | 68.5 | 89.5 | 51.0 | 15.1 | 70.0 (60.9 to 78.5) | 10 of 10 |
| left half of fan dead, density 0.15 | 71.0 | 81.5 | 97.5 | 26.5 | 9.3 | 84.0 (78.5 to 89.4) | 4 of 10 |
| centre 5 beams dead, density 0.15 | 71.0 | 79.0 | 91.5 | 20.5 | 6.1 | 79.2 (75.8 to 82.9) | 4 of 10 |

Each cell is 200 forests. A single cell near 50% is uncertain by about 7 points either way, and less near 0% or 100%. A range across seeds that is not well above that is mostly measurement noise.

## Does one condition predict another?

Rank correlation across seeds: +1 means the seeds that do best on the first condition also do best on the second, 0 means no relation.

| First condition | Second condition | Rank correlation |
|---|---|---|
| density 0.15 (in training range) | density 0.80 | +0.22 |
| density 0.30 | density 0.80 | +0.83 |
| density 0.50 | density 0.80 | +0.78 |
| density 0.80 | left half of fan dead, density 0.15 | +0.16 |
| density 0.80 | centre 5 beams dead, density 0.15 | -0.22 |
| left half of fan dead, density 0.15 | centre 5 beams dead, density 0.15 | -0.25 |

## Forest by forest against the classical pilot

Counts of forests where only one of the two pilots succeeded. These two numbers carry the evidence about which pilot is better on shared forests.

| Condition | Seed | Only the policy succeeded | Only the classical pilot succeeded |
|---|---|---|---|
| density 0.15 (in training range) | 0 | 6 | 2 |
| density 0.15 (in training range) | 1 | 6 | 0 |
| density 0.15 (in training range) | 2 | 6 | 2 |
| density 0.15 (in training range) | 3 | 6 | 2 |
| density 0.15 (in training range) | 4 | 6 | 4 |
| density 0.15 (in training range) | 5 | 5 | 0 |
| density 0.15 (in training range) | 6 | 6 | 0 |
| density 0.15 (in training range) | 7 | 6 | 3 |
| density 0.15 (in training range) | 8 | 6 | 0 |
| density 0.15 (in training range) | 9 | 5 | 3 |
| density 0.30 | 0 | 18 | 2 |
| density 0.30 | 1 | 17 | 5 |
| density 0.30 | 2 | 18 | 2 |
| density 0.30 | 3 | 17 | 4 |
| density 0.30 | 4 | 17 | 5 |
| density 0.30 | 5 | 16 | 7 |
| density 0.30 | 6 | 18 | 2 |
| density 0.30 | 7 | 17 | 6 |
| density 0.30 | 8 | 16 | 0 |
| density 0.30 | 9 | 18 | 7 |
| density 0.50 | 0 | 56 | 5 |
| density 0.50 | 1 | 60 | 6 |
| density 0.50 | 2 | 65 | 3 |
| density 0.50 | 3 | 62 | 6 |
| density 0.50 | 4 | 57 | 16 |
| density 0.50 | 5 | 48 | 26 |
| density 0.50 | 6 | 63 | 6 |
| density 0.50 | 7 | 59 | 12 |
| density 0.50 | 8 | 65 | 5 |
| density 0.50 | 9 | 56 | 18 |
| density 0.80 | 0 | 95 | 16 |
| density 0.80 | 1 | 96 | 22 |
| density 0.80 | 2 | 115 | 2 |
| density 0.80 | 3 | 119 | 9 |
| density 0.80 | 4 | 110 | 15 |
| density 0.80 | 5 | 61 | 34 |
| density 0.80 | 6 | 127 | 6 |
| density 0.80 | 7 | 89 | 14 |
| density 0.80 | 8 | 133 | 4 |
| density 0.80 | 9 | 97 | 20 |
| left half of fan dead, density 0.15 | 0 | 20 | 50 |
| left half of fan dead, density 0.15 | 1 | 25 | 34 |
| left half of fan dead, density 0.15 | 2 | 28 | 5 |
| left half of fan dead, density 0.15 | 3 | 13 | 39 |
| left half of fan dead, density 0.15 | 4 | 27 | 12 |
| left half of fan dead, density 0.15 | 5 | 23 | 13 |
| left half of fan dead, density 0.15 | 6 | 25 | 10 |
| left half of fan dead, density 0.15 | 7 | 15 | 32 |
| left half of fan dead, density 0.15 | 8 | 16 | 28 |
| left half of fan dead, density 0.15 | 9 | 23 | 32 |
| centre 5 beams dead, density 0.15 | 0 | 34 | 31 |
| centre 5 beams dead, density 0.15 | 1 | 27 | 33 |
| centre 5 beams dead, density 0.15 | 2 | 35 | 24 |
| centre 5 beams dead, density 0.15 | 3 | 30 | 29 |
| centre 5 beams dead, density 0.15 | 4 | 25 | 26 |
| centre 5 beams dead, density 0.15 | 5 | 33 | 36 |
| centre 5 beams dead, density 0.15 | 6 | 26 | 44 |
| centre 5 beams dead, density 0.15 | 7 | 37 | 14 |
| centre 5 beams dead, density 0.15 | 8 | 18 | 31 |
| centre 5 beams dead, density 0.15 | 9 | 24 | 37 |
