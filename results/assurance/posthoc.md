# Disagreement as a warning signal: follow-up check

Exploratory, run after the pre-registered results. Not a pre-registered test.

AUC is the chance that a failed flight has higher disagreement than a successful one (0.5 is a coin, 1.0 is perfect). 'First N seconds' uses only flights that lasted longer than N seconds, and the same N seconds of each.

| Condition | Same flights as registered run | Whole flight | First 1 s | First 2 s | Whole flight minus last 1 s | Failures used (first 1 s, first 2 s) |
|---|---|---|---|---|---|---|
| density 0.15 (in training range) | yes | 0.99 | 0.46 | 0.23 | 0.34 | 5, 3 |
| density 0.30 | yes | 0.95 | 0.46 | 0.46 | 0.40 | 5, 4 |
| density 0.50 | yes | 0.96 | 0.45 | 0.54 | 0.38 | 19, 17 |
| density 0.80 | yes | 0.94 | 0.48 | 0.49 | 0.27 | 66, 42 |
| left half of fan dead, density 0.15 | yes | 0.90 | 0.56 | 0.36 | 0.72 | 25, 16 |
| centre 5 beams dead, density 0.15 | yes | 0.93 | 0.42 | 0.42 | 0.87 | 36, 18 |

## Where the disagreement sits in a failed flight

Mean disagreement of the mean ensemble at each stage.

| Condition | Successful flights, whole | Failed flights, up to 1 s before the end | Failed flights, last 1 s | Failed flights, last 0.2 s |
|---|---|---|---|---|
| density 0.15 (in training range) | 0.095 | 0.099 | 0.201 | 0.276 |
| density 0.30 | 0.122 | 0.132 | 0.183 | 0.247 |
| density 0.50 | 0.149 | 0.159 | 0.212 | 0.255 |
| density 0.80 | 0.172 | 0.175 | 0.214 | 0.250 |
| left half of fan dead, density 0.15 | 0.085 | 0.108 | 0.117 | 0.164 |
| centre 5 beams dead, density 0.15 | 0.098 | 0.143 | 0.113 | 0.188 |
