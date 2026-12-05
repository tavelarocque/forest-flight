# Milestone 34 summary: forest-flight in PX4 software-in-the-loop

Built by `scripts/px4_score.py` from `results/m34_px4/flights.jsonl` and `results/m34_px4/mujoco_baseline.jsonl`. PX4 v1.18.0 SITL with Gazebo Harmonic, x500 airframe with the lidar over the body centre, Froude scaling s = 5, calm air, MacBook Pro (Apple M5 Pro, 48 GB).

## Completeness

- Scored PX4 flights: 240 of 240
- Missing seeds: 0
- Records outside the scored seeds: 0
- Harness errors (pilot never took control, re-flown under Amendment 3): 5
  - gap, density 0.15, seed 39000047: takeoff timed out
  - gap, density 0.15, seed 39000049: takeoff timed out
  - learned, density 0.15, seed 39000023: no heartbeat
  - learned, density 0.30, seed 39100001: no heartbeat
  - learned, density 0.30, seed 39100045: takeoff timed out

## Success

| Pilot | Condition | MuJoCo | PX4 | PX4 95% interval | PX4 minus MuJoCo |
|---|---|---|---|---|---|
| Gap pilot (classical) | empty field | 20/20 (100%) | 20/20 (100%) | 84 to 100% | +0 pts |
| Gap pilot (classical) | density 0.15 | 50/50 (100%) | 49/50 (98%) | 90 to 100% | -2 pts |
| Gap pilot (classical) | density 0.30 | 45/50 (90%) | 43/50 (86%) | 74 to 93% | -4 pts |
| Learned stack | empty field | 20/20 (100%) | 20/20 (100%) | 84 to 100% | +0 pts |
| Learned stack | density 0.15 | 50/50 (100%) | 48/50 (96%) | 87 to 99% | -4 pts |
| Learned stack | density 0.30 | 50/50 (100%) | 46/50 (92%) | 81 to 97% | -8 pts |

## Paired by forest: PX4 against MuJoCo

| Pilot | Condition | Both succeed | PX4 only | MuJoCo only | Both fail | Exact McNemar p |
|---|---|---|---|---|---|---|
| Gap pilot (classical) | density 0.15 | 49 | 0 | 1 | 0 | 1.00 |
| Gap pilot (classical) | density 0.30 | 41 | 2 | 4 | 3 | 0.69 |
| Learned stack | density 0.15 | 48 | 0 | 2 | 0 | 0.50 |
| Learned stack | density 0.30 | 46 | 0 | 4 | 0 | 0.12 |

## Paired by forest in PX4: learned against gap

| Condition | Both succeed | Learned only | Gap only | Both fail | Exact McNemar p |
|---|---|---|---|---|---|
| density 0.15 | 47 | 1 | 2 | 0 | 1.00 |
| density 0.30 | 39 | 7 | 4 | 0 | 0.55 |

## How PX4 flights ended

| Pilot | Condition | success | crashed | out_of_bounds | timeout |
|---|---|---|---|---|---|
| Gap pilot (classical) | empty field | 20 | 0 | 0 | 0 |
| Gap pilot (classical) | density 0.15 | 49 | 1 | 0 | 0 |
| Gap pilot (classical) | density 0.30 | 43 | 6 | 1 | 0 |
| Learned stack | empty field | 20 | 0 | 0 | 0 |
| Learned stack | density 0.15 | 48 | 1 | 1 | 0 |
| Learned stack | density 0.30 | 46 | 2 | 2 | 0 |

Failed forests, by seed:

- Gap pilot (classical), density 0.15: 39000028 (crashed, MuJoCo success)
- Gap pilot (classical), density 0.30: 39100003 (crashed, MuJoCo crashed); 39100010 (crashed, MuJoCo success); 39100014 (crashed, MuJoCo success); 39100019 (out_of_bounds, MuJoCo success); 39100028 (crashed, MuJoCo crashed); 39100033 (crashed, MuJoCo crashed); 39100039 (crashed, MuJoCo success)
- Learned stack, density 0.15: 39000000 (out_of_bounds, MuJoCo success); 39000010 (crashed, MuJoCo success)
- Learned stack, density 0.30: 39100008 (crashed, MuJoCo success); 39100025 (out_of_bounds, MuJoCo success); 39100043 (crashed, MuJoCo success); 39100044 (out_of_bounds, MuJoCo success)

## Timing and flight

- Real-time factor over the 240 scored flights: min 0.9782, median 0.9887, max 0.9927
- Takeoff and settle before the pilot took control: median 13.6 s, max 29.4 s (PX4 time)
- Wall time in the pilot loop, all scored flights: 39.1 min
- Hover thrust read from PX4 (MPC_THR_HOVER): 0.6000
- Gap pilot (classical): median model time to the goal on successful flights 4.46 s; median minimum clearance on successful forest flights 0.269 m (model units)
- Learned stack: median model time to the goal on successful flights 4.46 s; median minimum clearance on successful forest flights 0.241 m (model units)

## Scorecard

| ID | Result | Evidence |
|---|---|---|
| P1 | PASS | empty field: Gap pilot (classical) 20/20, Learned stack 20/20 |
| P2 | PASS | gap at 0.15: 98% |
| P3 | PASS | gap PX4 minus MuJoCo: density 0.15 -2 pts, density 0.30 -4 pts |
| P4 | PASS | learned at 0.15: 96% |
| P5 | FAIL | learned MuJoCo minus PX4 at 0.15: 4 pts |
| P6 | FAIL | learned against gap in PX4: density 0.15 96% against 98%, density 0.30 92% against 86% |
| P7 | FAIL | learned failures: 3 tree collisions, 3 out of bounds, 0 timeouts, of 6 |
| P8 | PASS | lowest real-time factor 0.9782 |

5 of 8 predictions held.
