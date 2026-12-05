# M34: forest-flight on a real autopilot stack, in software-in-the-loop

_forest-flight walkthrough, milestone 34. Until now both pilots flew only inside forest-flight's own MuJoCo simulator, with their own controllers and exact state. This milestone moved them, unchanged, onto PX4 v1.18.0 running in software-in-the-loop with Gazebo Harmonic, where PX4's own estimator and controllers sit between the pilot and the motors. Both carried over. The classical gap pilot finished within 4 points of its MuJoCo rate, and the learned stack, which was expected to drop, lost at most 8 points and none of the drops is outside chance. Five of eight predictions held, and two of the three that failed did so because the learned stack did better than I expected._

## The question

Every result in milestones 1 to 33 came from one simulator, in which the policy drives its own rate controller and reads its velocity from simulator truth. A reviewer from an autonomy team will ask the obvious question: what happens when the same pilot sits on top of a real flight stack, with a real state estimator, real controllers and their own delays? PX4 is the open-source autopilot that a large share of research and commercial drones fly, and its software-in-the-loop mode runs the same flight code against a physics simulator instead of hardware. That is the next step short of a real vehicle.

Two pilots were tested, with no retraining. The classical pilot is the `GapPilot` planner from milestone 1. Only its planner moves across: it picks a heading and a speed from the range beams, and PX4's position controller flies them as velocity setpoints. The learned pilot is the C++20 stack from milestone 32, which runs the milestone 25 `unified` policy with its wind monitor. It commands collective thrust and body rates, and PX4's rate controller tracks them, so it is the harder test: it was trained on forest-flight's fast rate loop, and here PX4's loop and PX4's estimate of its velocity sit in between.

## How the forests got into PX4

forest-flight models a Crazyflie: 27 g, 6.5 cm body radius, trees at least 0.6 m apart. PX4's stock lidar drone is the x500, a 2 kg quadrotor about 0.38 m across from the centre to a rotor tip, which cannot fit through a forest-flight forest. The pre-registration chose Froude scaling with s = 5: every length is multiplied by 5 (forest, trees, gaps, goal, beam range, success radius, start height), gravity is kept, so speeds scale by the square root of 5 (about 2.24), times by 2.24 and angular rates by 1/2.24. Thrust stays a fraction of hover thrust, which is already how the policy commands it. Both pilots see the PX4 world divided back into Crazyflie units, so neither had to change. Control runs at 50 Hz in model time, which is once every 0.0447 s of PX4 time.

Each forest became a Gazebo world of static cylinders, built from PX4's own default world. The lidar is a 2D scanner, and forest-flight's 26 horizontal beams are read off it at exactly their angles, divided by 5 and clipped at 4 m. The rear beam lies outside the lidar's 270 degree view and always reads 4 m. The down beam reads PX4's altitude estimate divided by 5. Position, velocity, attitude and body rates come from PX4's EKF2 estimator, not from simulator truth. Each flight starts with a PX4 offboard takeoff to the start point, waits until the vehicle has settled for 2 s, and then hands control to the pilot through MAVLink.

## Three amendments

The pre-registration (`docs/prereg_m34.md`) was committed before any converter or harness code was written. Three amendments followed, each committed before the flights it affects and each kept in that file.

**Amendment 1, the lidar.** Check 1 compares the Gazebo lidar with forest-flight's beams at 50 fixed poses in 5 unscored forests and stops the milestone on any tree hit more than 5 cm off. It failed three times. The stock x500 mounts its lidar 12 cm ahead of the body centre, so at a trunk's edge the lidar and forest-flight's centre beam can disagree about whether they hit at all. The fix flies the x500 unchanged except that its lidar sits over the body centre, with 1083 rays so every forest-flight beam angle is exactly one ray. A full ray-by-ray comparison then found that Gazebo's GPU lidar returns the wrong direction on exactly two rays, at -135 and -45 degrees, the seams between the views it renders, so the one forest-flight beam on a seam reads the next ray inward. Rays that exactly graze a trunk's edge are reported but not scored, and open beams are now scored too. The fourth attempt passed: 260 of 260 tree hits within 5 cm (worst 3.8 cm) and 967 of 967 open beams open.

**Amendment 2, the gap pilot's MuJoCo comparison.** The first MuJoCo baseline flew both pilots with the learned stack's 70 ms of motor lag. The gap pilot's own controller cannot fly with that much lag, which milestone 14 had already found, so it reached the goal 1 time in 20 even in an empty field. In PX4 that controller is not used, so the gap pilot is compared in the default environment it was built for. I made this call after seeing the first baseline, which is a MuJoCo result, and before any scored PX4 flight. The first baseline is kept.

**Amendment 3, harness failures.** Five flights broke before the pilot took control: three takeoffs that did not settle within 60 s, and two where PX4 sent no MAVLink heartbeat. The pre-registration had no rule for this. The rule, written during the run and before any re-flight, re-flies such seeds up to three times and never applies to a failure after the pilot has control. It was written after part of the results were in, which is why it is limited to failures where no result of the pilot can depend on it. All five re-flown seeds completed on the first re-flight, and every error line is kept in the results file.

Two further differences from the pre-registration were found while writing this up, and I list them here rather than leave them for a reader to find. The pre-registration said a collision would be detected by Gazebo contact and the flight area limit was |y| over 4.5 model metres. The harness instead judges every flight on Gazebo's true pose with forest-flight's own outcome rules: a crash is the body coming within its radius of a trunk, and the flight area is bounded in x, y and height, as in MuJoCo. This makes the PX4 and MuJoCo flights judged by the same rule, but it is not what was written. And Check 2, the scaling sanity check, was only partly done: PX4's hover thrust was read on every flight (0.600), but the open-loop step in each rate axis was not run. It was reported-only, so no prediction depends on it.

## What happened

All 240 scored flights completed: 20 empty fields and 50 forests at each of two densities, per pilot, from seeds never used before. The paired MuJoCo flights used the same seeds.

| Pilot | Condition | MuJoCo | PX4 SITL | PX4 minus MuJoCo |
|---|---|---|---|---|
| Gap pilot | empty field | 20/20 | 20/20 | 0 |
| Gap pilot | density 0.15 | 50/50 | 49/50 | -2 points |
| Gap pilot | density 0.30 | 45/50 | 43/50 | -4 points |
| Learned stack | empty field | 20/20 | 20/20 | 0 |
| Learned stack | density 0.15 | 50/50 | 48/50 | -4 points |
| Learned stack | density 0.30 | 50/50 | 46/50 | -8 points |

Density is trees per square metre in Crazyflie units, before scaling.

![Success on the same 50 forests in MuJoCo (grey) and PX4 software-in-the-loop (blue), with 95% Wilson intervals.](docs/figures/m34_px4.png)

## Both pilots carried over

The classical pilot lost 1 forest at density 0.15 and 2 net at 0.30, where it also gained 2 forests that it had failed in MuJoCo. Its planner was never tuned for PX4 and PX4's velocity controller is not its own, so this is a clean answer to the first readout: guidance from range beams carries over when a real flight stack does the flying.

The learned stack is the surprise. I expected a drop of more than 10 points at density 0.15, because its policy was trained against forest-flight's rate controller and simulator-true velocity, and here neither holds. It lost 2 forests at 0.15 and 4 at 0.30 and gained none. Paired by forest, none of the four PX4 against MuJoCo comparisons is outside chance (exact McNemar p from 0.12 to 1.0). The 0.30 drop, 4 forests lost and none gained, is the closest, and with 50 forests a real drop of a few points could hide in it. What the data rules out is the large drop the pre-registration predicted. A plausible reason is that Froude scaling slows everything down by 2.24 in PX4 time, which gives PX4's rate loop more room than the policy's own loop had, but this run does not test that.

In PX4 the learned stack was level with the gap pilot: 2 points below it at 0.15 and 6 points above it at 0.30, neither outside chance (p 1.0 and 0.55). The MuJoCo ordering, learned ahead, neither reversed nor clearly held.

## How the failures looked

There were no timeouts. Every out-of-bounds flight, for both pilots, ended with the vehicle below the 0.1 model-metre height floor (0.5 m in PX4), so none left sideways: they sank. All three learned-stack collisions happened in the first 1.0 to 1.2 s of model time, after less than 2 m of flight, and at almost the same place, about 0.65 m to the left of the start line, while MuJoCo flew the same forests cleanly. That pattern points at the moment control passes from PX4's hover to the policy, but nothing in this milestone tests it, so it is a lead and not a finding. The wind monitor tripped on one learned flight out of 120, in calm air, and that flight sank out of bounds.

## How the predictions did

| Prediction | Verdict | Measured |
|---|---|---|
| P1: each pilot reaches the goal on at least 19 of 20 empty fields | Held | 20/20 and 20/20 |
| P2: gap pilot at density 0.15, at least 90% | Held | 98% |
| P3: gap pilot within 10 points of its MuJoCo rate at both densities | Held | -2 and -4 points |
| P4: learned stack at density 0.15, at least 60% | Held | 96% |
| P5: learned stack more than 10 points below MuJoCo at density 0.15 | Wrong | 4 points below |
| P6: learned stack below the gap pilot at both densities | Wrong | 96% against 98%, but 92% against 86% |
| P7: more than half of learned failures are tree collisions | Wrong | 3 of 6, exactly half |
| P8: real-time factor at least 0.9 | Held | lowest 0.978 |

Five of eight. Readout 1 (classical guidance carries over) is yes. Readout 2 (the learned policy carries over zero-shot under Froude scaling) is yes, and more fully than predicted: P5 and P6 failed because the drop they predicted did not come. P7 failed by the narrowest margin, 3 collisions of 6 failures against a rule of more than half.

## Checks on the numbers

The results file has 245 lines: 240 scored flights, one per pilot, density and seed with no gaps and nothing outside the scored seeds, and 5 harness errors, each followed later by a scored record for the same seed. The summary in `results/m34_px4/summary.md` was rebuilt from the committed scoring script and matched the saved one byte for byte. PX4 ran in real time without a speed-up: the real-time factor was between 0.978 and 0.993 on every flight. All timings are from a MacBook Pro (Apple M5 Pro, 48 GB, macOS 26.7.3). The scored run took about two and a quarter hours including takeoffs, and the re-flights about four minutes.

## Limits

- **Software-in-the-loop only.** PX4's flight code ran, but against Gazebo's physics, not a vehicle. Nothing here flew on hardware.
- **The x500 is not a Crazyflie.** Froude scaling keeps gravity-driven motion comparable, but it does not scale drag, rotor response, sensor rate or estimator noise, and the pilots flew a 2 kg drone in a forest five times larger.
- **A different physics engine.** Gazebo uses DART, not MuJoCo, so contact and drag differ, and outcomes were judged geometrically on the true pose, not by contact.
- **Sensing differences.** The lidar has no rear coverage, so the rear beam is fixed at open, and the lidar was moved to the body centre to match forest-flight's beams.
- **Calm air, two densities, 50 forests each.** Drops of a few points cannot be told from chance at this size. Wind, sensor faults and denser forest were left for later.

## What can be claimed now

- Both forest-flight pilots ran unchanged in PX4 software-in-the-loop with Gazebo, on a 2 kg x500 under Froude scaling (s = 5), with PX4's own estimator and controllers between pilot and motors.
- The classical gap pilot reached the goal on 98% and 86% of 50 unseen forests at the two densities, within 4 points of its MuJoCo rate on the same forests.
- The learned stack, with no retraining, reached the goal on 96% and 92%, within 8 points of its MuJoCo rate, and none of the drops is outside chance.

## What cannot be claimed

- That either pilot flew on PX4 hardware or on a real drone. It ran in PX4 software-in-the-loop with Gazebo.
- That the learned stack transfers to PX4 with no loss. At 50 forests per density a drop of a few points cannot be ruled out.
- That the learned stack beats the classical pilot in PX4. They were level within chance.

## Questions to be ready for

- **Why scale the forest instead of the drone?** PX4 has no Crazyflie-sized Gazebo airframe, and tuning one would have been a project of its own. Froude scaling is the standard way to compare vehicles of different size under the same gravity, and it let both pilots run with no change at all.
- **Why did the learned policy survive a different rate loop?** I don't know yet. One guess is that scaling stretches time by 2.24, so PX4's loop tracks the policy's commands with room to spare. The next test would fly the same forests at a smaller scale, where that room shrinks.
- **What would you look at first?** The three learned crashes, which all happened within about a second of the policy taking over, at nearly the same spot. A recorded replay of the handover, and a few flights that start the policy from a different hover, would show whether the handover causes them.
- **Your harness judged outcomes differently from what you pre-registered. Does it matter?** It makes PX4 and MuJoCo flights judged by the same rule, which is what the comparison needs, and I list it as a deviation rather than hide it. Whether a contact-based judge would change any outcome was not tested.
