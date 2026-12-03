# Milestone 33: does wiping the memory cost as much without dead beams? (exploratory)

Not pre-registered. Flown after the results existed, on 200 forests per cell from seed 38,500,000. The ten `recurrent_mem` policies, clean sparse forest (density 0.15, calm, no fault), 70 ms lag, linear drag 0.25 s^-1, AccelWindEstimator(0.3, 0.2, 0.2).

| Policy | Memory kept | Memory wiped every step | Wiped minus kept |
|---|---|---|---|
| recurrent_mem_seed_19000 | 98.5 | 0.0 | -98.5 |
| recurrent_mem_seed_19100 | 98.0 | 0.5 | -97.5 |
| recurrent_mem_seed_19200 | 100.0 | 55.0 | -45.0 |
| recurrent_mem_seed_19300 | 100.0 | 36.5 | -63.5 |
| recurrent_mem_seed_19400 | 99.5 | 37.5 | -62.0 |
| recurrent_mem_seed_19500 | 95.5 | 20.5 | -75.0 |
| recurrent_mem_seed_19600 | 98.0 | 49.5 | -48.5 |
| recurrent_mem_seed_19700 | 99.0 | 65.5 | -33.5 |
| recurrent_mem_seed_19800 | 94.5 | 7.5 | -87.0 |
| recurrent_mem_seed_19900 | 99.0 | 5.5 | -93.5 |
| mean | 98.2 | 27.8 | -70.40 (SE 7.4) |

For comparison, L8 on the milestone 33 test forests (centre 5 dead, sparse 0.15, calm): wiped minus kept -44.80 (SE 8.4).

Drop with dead beams minus drop without: +25.60 (SE 2.8), paired by policy, different forests.
