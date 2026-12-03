# M33: A recurrent policy for dead range beams

_forest-flight walkthrough, milestone 33. A dead range beam reads 4 m, which looks exactly like open air, and two earlier attempts to let the policy notice one failed. This milestone kept the policy's input the same size and gave it a memory instead: a recurrent (LSTM) network trained with PPO. It did not help. On every dead-beam and frozen-beam condition the recurrent policy was level with the matched policy that has no memory, and in clean dense forest it was 11 to 14 points worse. Three of eight predictions held. One of the three, the memory ablation, held for a reason that a check afterwards showed has nothing to do with dead beams._

## The question

A range beam can fail in two ways that matter here. A blocked beam reads a short distance, which looks like an obstacle, and the policy has learned to cope with that since milestone 13. A dead beam reads the full 4 m, which looks like open air, so the policy cannot tell from one reading that anything is wrong. Two attempts to fix this had already failed. Milestone 29 told the policy which beams were dead with a flag per beam, and milestone 31 showed it the last half second of range readings. Neither helped on dead beams, and both made the policy worse in clean dense forest, by 13.9 and 33.4 points in calm air. Both had also made the policy's input larger, from 96 numbers to 123 and to 204, and the earlier write-ups read the loss in dense forest as a cost of the larger input.

This milestone tests a different route. The input stays at the same 96 numbers. What changes is the network: a recurrent policy carries a memory from one control step to the next, so it could in principle notice that a beam which read 2 m a moment ago now reads 4 m in the same direction, and that a tree does not vanish.

## What was trained and flown

One new group of ten runs, `recurrent_mem`, seeds 19000 to 19900. Each run trained for 2.6 million steps with `RecurrentPPO` from the sb3-contrib library, using an LSTM with 128 hidden units followed by one layer of 128 for the policy and one for the value. Everything else matched milestone 29's `dead_unflagged` group: the same training mix of dead beams, blocked beams and clean flights, 30 to 130 ms of motor lag, wind up to 15% of weight with one flight in five blank, linear air drag, a learning rate that decays to zero, and the last snapshot kept.

Two existing groups flew the same forests for comparison. `dead_unflagged` is the matched control: ten milestone 29 runs with the same recipe, the same 96 inputs and the same budget, and no memory. `unified` is the milestone 25 recipe, the best usable policy so far, trained twice as long and not trained on dead beams.

All thirty policies flew 200 sealed forests per condition from seed 38,000,000, with 70 ms of motor lag, linear drag and the noisy accelerometer wind estimate. Nine conditions were shared, and the recurrent policies flew a tenth: the centre five beams dead, with the memory wiped at every control step. That is 280 cells. The pre-registration and script were committed before the run (`d58b2ff`). Training was about six times slower than for the matched policies without memory, about 1,550 steps a second against about 9,550, and the whole run took about eleven hours on the Mac.

## What each group did

| Condition | Recurrent | No memory (matched) | Unified |
|---|---|---|---|
| Left half dead, sparse, calm | 91.3 | 88.9 | 90.4 |
| Right half dead, sparse, calm | 85.6 | 88.0 | 92.5 |
| Centre 5 dead, sparse, calm | 72.2 | 74.2 | 73.8 |
| Centre 5 dead, density 0.50, wind 10% | 28.3 | 29.9 | 29.6 |
| Left half dead, density 0.50, wind 10% | 55.0 | 57.1 | 60.9 |
| Centre 5 frozen after 1 s, sparse, calm | 81.8 | 84.0 | 82.7 |
| Left 5 blocked, sparse, wind 10% | 97.9 | 98.8 | 99.6 |
| Clean, density 0.80, calm | 63.8 | 75.2 | 86.3 |
| Clean, density 0.80, wind 20% | 47.3 | 61.5 | 73.3 |

Success in percent, mean over ten runs, 200 forests per run per condition. Sparse is 0.15 trees per m².

![Left: the dead, frozen and blocked beam conditions for the three groups. Right: clean dense forest, and the recurrent policies with their memory kept (green) and wiped at every step (red), with dead beams and, from the check afterwards, without.](docs/figures/m33_dead_beam_recurrent.png)

## No help on dead or frozen beams

On the five dead-beam conditions the recurrent policy is within about 2.4 points of the matched policy without memory, sometimes above and sometimes below, and none of those differences is outside chance. With the centre five beams dead in sparse forest it completes 72.2% against 74.2%. With the centre five frozen it is 2.2 points below. A memory, at least this memory trained this long, did not let the policy see what its dead beams hide.

Blocked beams were not lost: the recurrent policy copes with the left five blocked in all ten runs, at 97.9%.

## Clean dense forest got worse, with the input the same size

Inside the range it was trained on, the recurrent policy trains as well as the one without memory: 96.5% success at the end of training against 95.8%. Outside it, in forest four times denser than any it trained in, it is 11.5 points worse in calm air and 14.2 points worse in a 20% wind. In 20,000 random re-deals of the twenty runs into two groups, a gap that large came up 246 times in calm air and 28 times in wind, so it is unlikely to be chance.

This matters beyond this milestone. Milestones 29 and 31 lost dense-forest skill when their input grew, and that was read as a cost of the larger input. Here the input did not grow and the loss is still there. So input size is not the whole explanation. Every change made so far to help with dead beams, whether a flag, a history of readings or a memory, has cost skill in clean dense forest, and the common thread is something the network learns from the dead-beam training, not only how many numbers it reads.

| Attempt | Inputs | Dead beams against the matched policy | Clean dense forest, calm |
|---|---|---|---|
| Milestone 29: a health flag per beam | 123 | within chance | 13.9 points lower |
| Milestone 31: the last half second of readings | 204 | within chance | 33.4 points lower |
| Milestone 33: a recurrent memory | 96 | within chance | 11.5 points lower |

## What the memory ablation showed, and what it did not

The pre-registration included one test of whether the policy uses its memory: fly the centre-five-dead condition with the memory wiped at every control step. It dropped from 72.2% to 27.4%, 44.8 points, in all ten runs. That passed prediction L8, and the run's own summary read it as the policy "genuinely relying on its recurrent hidden state".

That reading is too strong. A network trained with a running memory has never seen its memory wiped mid-flight, so it may fly badly with a wiped memory whatever the beams are doing. I checked this afterwards, without a pre-registration, on 200 new forests per policy from seed 38,500,000: the same ten policies in clean sparse forest with no dead beams, with the memory kept and wiped. Kept, they complete 98.2%. Wiped, they complete 27.8%, almost exactly the 27.4% they managed with the centre five dead. The wiped policies fly about equally badly with or without dead beams.

So L8 shows that the policy cannot fly without its memory. It does not show that the memory does anything for dead beams. The results file for the check is `results/dead_beam_recurrent/reset_check.jsonl`, and its script is `scripts/dead_beam_recurrent_reset_check.py`.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| L1: centre 5 dead, sparse: at least 5 points above both the matched policy and unified | Wrong | 1.9 below the matched policy (SE 1.8), 1.6 below unified (2.7) |
| L2: half fan dead, sparse: at least 4 above the matched policy and at least 93% | Wrong | 88.5%, level with the matched policy (+0.03, SE 1.3) |
| L3: dead beams at density 0.50 in wind: at least 6 above both | Wrong | 1.9 below the matched policy (2.9), 3.6 below unified (3.7) |
| L4: frozen beams: at least 4 above the matched policy | Wrong | 2.2 below (1.0) |
| L5: clean dense forest within 5 points of the matched policy | Wrong | 11.5 below in calm air (4.1), 14.2 below in wind (3.7) |
| L6: copes with blocked beams in at least 9 of 10 runs | Held | 10 of 10, 97.9% |
| L7: the matched policy gains less than 5 points over unified on sparse dead beams | Held | 1.9 below unified (1.1) |
| L8: wiping the memory costs at least 3 points with the centre 5 dead | Held | 44.8 points (8.4), but see above |

Three of eight. The first readout, that memory unlocks dead-beam tolerance without hurting clean flight, is no. The second, that the policy relies on its memory, is yes as written and says nothing about dead beams.

## Checks on the numbers

The results file has 280 distinct cells, each of 200 flights from seed 38,000,000, and every flight ends exactly one way. The summary rebuilt from the committed script matched the saved one byte for byte. Means recomputed directly from the flights matched the summary. All ten training logs reach 2.6 million steps.

## Limits

- **Simulation only**, with linear drag, an exact velocity for the policy, the accelerometer's noise and bias at sizes chosen by hand, and 21 forward beams where the real range deck is reported to give five wide cones.
- **One recurrent design at one budget.** One LSTM layer of 128 units, 2.6 million steps. Recurrent policies often need longer to train, and a different size or a longer run could behave differently. This milestone tests this configuration, not recurrence in general.
- **The matched control is from milestone 29.** Same recipe, budget and test forests, but trained in an earlier session.
- **The memory check afterwards was not pre-registered** and used different forests from the main run. Its conclusion rests on the size of the gap, 98.2% against 27.8%, not on a fine comparison.
- **No C++ port.** The pre-registration held the C++ version of the recurrent policy back until it cleared its bars, and it did not.

## What can be claimed now

- In this simulator, a recurrent policy with the same 96 inputs did not improve tolerance of dead or frozen range beams over a matched policy without memory, and it was 11.5 points worse in clean dense forest in calm air and 14.2 points worse in a 20% wind.
- Three attempts to handle dead range beams (a health flag, a history of readings, a recurrent memory) have all failed, and all cost skill in clean dense forest. Input size is not the whole explanation, since the recurrent policy kept the input the same size.

## What cannot be claimed

- That the system tolerates dead range beams. It does not.
- That the recurrent policy uses its memory for dead beams. The ablation shows it cannot fly without the memory at all.
- That recurrent policies cannot solve dead beams. One design at one budget was tested.

## Questions to be ready for

- **Why did you expect memory to help?** A dead beam reads like open air in one frame, but a tree does not vanish. A policy that remembers a trunk 2 m away a moment ago could distrust a sudden 4 m reading in the same direction. That was the hypothesis, and it did not hold at this size and budget.
- **Your ablation passed. Why don't you count it?** Because the control I ran afterwards shows the same collapse with no dead beams at all. Wiping the memory breaks the policy's flying, so the drop says nothing about dead beams specifically. I would rather catch that myself than have a reviewer catch it.
- **What do the three failures have in common?** Each trained on dead beams and each lost skill in dense forest that the policy had never trained in, even when the input stayed the same size. The training mix or the dead-beam task itself is the next suspect, not the network's input.
- **What would you try next?** Keep the policy as it is and handle dead beams outside it: a fault detector that spots a beam whose reading jumps to the maximum and stays there, and replaces it with its neighbours or a remembered value, as the wind monitor did for the wind sensor. Milestone 32's range memory filter was a first step and cost 4.25 points in clean dense forest, so that cost would be the thing to fix.
