# M4: Where each pilot breaks

_forest-flight walkthrough, milestone 4. Three stress tests written down before they were run: denser forests, sensors dead for a whole flight, and higher speed. What held, what was predicted wrongly, and the finding that changes how the earlier results should be described._

## Why break it on purpose

Milestone 3 ended with every sensing pilot above 90 percent. A table where everything succeeds says little about the pilots, because it only shows they can do the task they were built for. The informative question is how each one fails when conditions move away from that task, and whether it fails gradually or all at once. This milestone pushes three conditions until the numbers move.

## Writing the predictions down first

Before any flight, the hypotheses, the exact cells to be run and a set of point predictions went into `docs/prereg_m4.md`. The reason is a habit of mind more than a formality. After seeing a result, almost any outcome can be explained, and the explanation always sounds as if it had been obvious. A prediction written beforehand cannot be adjusted to fit. Several of the ones here turned out wrong, and that is the useful part: the wrong ones show where the mental model of these pilots was off.

The file also fixed the rules. All pilots frozen, the same 200 held-out forests for every pilot in a row, no changes and reruns after seeing a result, and every cell reported. There were 33 cells and all 33 are below.

## Experiment A: denser forests

The policies trained on densities up to 0.2 trees per square metre. Milestone 3 tested up to 0.3. This goes to 0.8, which is close to the densest forest the generator can build while keeping its 0.6 m minimum gap between trunks.

| Trees per m^2 | Blind | Classical gap pilot | Learned, seed 0 | Learned, seed 1 |
|---|---|---|---|---|
| 0.4 | 26.0% | 79.0% | 95.0% | 90.0% |
| 0.5 | 13.5% | 66.5% | 88.5% | 83.5% |
| 0.6 | 9.0% | 53.0% | 85.0% | 74.5% |
| 0.8 | 3.0% | 25.0% | 76.0% | 53.5% |

![Success against density, joining the milestone 3 rows on the left to the new ones. Everything right of 0.2 is denser than any forest the policies trained on.](docs/figures/m4_density.png)

Both predictions held. Success falls with density for every pilot, and the learned policies stay ahead of the classical pilot at all four densities. The size of the gap was not predicted. The point prediction for the classical pilot at 0.5 was 80 percent and it scored 66.5. At 0.8 the prediction was 60 and it scored 25.

The classical pilot's failure has a visible character. Its flight times stretch from 4.7 seconds to 7.5, and at 0.8 it leaves the flight area on 15 percent of flights. With a 0.35 m safety margin around every obstacle point and trunks as little as 0.6 m apart, most headings look blocked, so it slows down, picks the least bad option, and wanders. The margin that made it safe in sparse forest makes it timid and indecisive in dense forest. The learned policy has no fixed margin. It keeps its speed and threads gaps the classical pilot refuses.

### The finding that matters most

Look at the last two columns. In milestone 3 the two seeds were within 1.5 points of each other on every row, and the write-up said they agree. At 0.8 they are 22.5 points apart, 76.0 against 53.5. One standard error on that difference is 4.6 points, so the gap is nearly five standard errors. It is not noise.

Two policies trained by the identical recipe, indistinguishable on every test inside the conditions they trained in, turn out to be substantially different pilots outside them. Training fixes behaviour where there is data. Where there is none, each run fills in the blanks its own way, and nothing in the in-distribution numbers warns you which run filled them in well.

This changes how the milestone 3 result should be stated. "The two seeds agree" is true only inside the training range. And any comparison between two single training runs that lands outside that range, including the speed experiment below, has to be read with this spread in mind.

## Experiment B: sensors dead for the whole flight

At 0.15 trees per square metre, some beams were made to read "nothing there" for the entire flight. Milestone 3 tested beams dropping out at random on each step, which the policy shrugged off. A beam that is dead for the whole flight is different: there is no next step on which it comes back.

| Fault | Classical gap pilot | Learned, seed 0 | Learned, seed 1 |
|---|---|---|---|
| None (milestone 3) | 97.0% | 99.0% | 99.0% |
| 5 random fan beams dead | 97.0% | 97.0% | 93.5% |
| Left half of the fan dead | 86.0% | 77.5% | 97.0% |
| 5 centre beams dead | 80.0% | 90.0% | 89.0% |

![The same numbers as a chart. The left-half fault splits the two learned policies by almost 20 points.](docs/figures/m4_faults.png)

The predictions did poorly here.

- Predicted: losing the five centre beams costs every pilot at least 10 points. The classical pilot lost 17 and seed 1 lost 10, but seed 0 lost 9. Close, and wrong as stated.
- Predicted: five random dead beams cost every pilot fewer than 5 points. Seed 1 lost 5.5.
- Predicted: the left-half fault lands between the other two for every pilot. True for the classical pilot. For the learned policies it was wrong in both directions. Seed 0 fell to 77.5, its worst result of the three faults. Seed 1 barely noticed and scored 97.0.

That last row is the same lesson as the density experiment, from a different direction. A dead half-fan is a situation neither policy ever saw. One of them happens to cope and the other does not, by 19.5 points, about six standard errors. There is no way to know from training performance which one you have.

The centre-beam result is more reassuring than expected. With no view straight ahead and no memory, a pilot should hit whatever is directly in front of it. Both learned policies held near 90 percent. That comparison was declared exploratory in advance, so it is a lead to follow and not a conclusion. A plausible reason is that a moving vehicle sweeps its remaining beams across what lies ahead, but that has not been checked.

## Experiment C: speed

The beams reach 4 m, so speed trades directly against warning time. Two new policies were trained with the unchanged recipe and speed limits of 3.5 and 5.0 m/s. The classical pilot was given the same cruise speed and one rule fixed in advance: its planning horizon is one second of travel, capped just inside sensor range.

| Speed limit | Density | Classical gap pilot | Learned | Mean time, classical | Mean time, learned |
|---|---|---|---|---|---|
| 2.5 m/s (milestone 3) | 0.15 | 97.0% | 99.0% | 4.3 s | 3.9 s |
| 3.5 m/s | 0.15 | 93.5% | 98.0% | 3.3 s | 3.1 s |
| 5.0 m/s | 0.15 | 95.5% | 95.0% | 2.7 s | 2.4 s |
| 2.5 m/s (milestone 3) | 0.30 | 91.0% | 96.5% | 4.5 s | 4.0 s |
| 3.5 m/s | 0.30 | 79.0% | 98.0% | 3.4 s | 3.1 s |
| 5.0 m/s | 0.30 | 74.0% | 85.0% | 2.9 s | 2.5 s |

![Success against speed limit at two densities. Each learned point is a separately trained policy.](docs/figures/m4_speed.png)

The flight times confirm the policies do use the extra speed: 10 m in 2.4 seconds is an average above 4 m/s including the acceleration from hover.

The first prediction, that success falls with speed for both pilots at both densities, is only partly supported. In the dense forest the classical pilot falls clearly, from 91 to 79 to 74. The learned policy holds at 3.5 m/s and drops to 85 at 5.0. In the sparser forest nothing moves by more than a few points, which is inside the noise.

The second prediction was wrong. It said that at 5.0 m/s in dense forest the classical pilot would fall at least 10 points further than the learned policy. The classical pilot fell 17 points from its 2.5 m/s score and the learned policy fell 11.5, a difference of 5.5.

The point predictions for the learned policies were all too pessimistic. At 3.5 m/s the guess was 95 and 88 percent, and it scored 98 and 98.

One result stands out: at 3.5 m/s in dense forest the learned policy leads the classical pilot by 19 points, more than six standard errors. But the caution from experiment A applies with full force. Each learned point on that chart is one training run, and this milestone has just shown that single runs can differ by 20 points outside their training range. Density 0.30 is outside it. The honest reading is that learned policies can fly faster than this classical pilot in dense forest, and that the exact size of the advantage needs more seeds.

## The scorecard

| Hypothesis | Verdict |
|---|---|
| A1: success falls with density | Held |
| A2: learned stays ahead of classical at every density | Held, both seeds, by more than predicted |
| B1: centre fault costs everyone 10 points or more | Wrong for one of three pilots, by 1 point |
| B2: random fault costs everyone under 5 points | Wrong for one of three pilots |
| B3: left-half fault falls between the others | Held for classical, wrong for both learned policies |
| C1: success falls with speed everywhere | Held in dense forest, not shown in sparse |
| C2: classical falls 10 points further at 5 m/s | Wrong: it fell 5.5 further |

One deviation from the plan: the first launch of the dead-sensor run stopped before producing any output and was started again unchanged. No results were seen or discarded.

## What can be claimed now

- The learned policies degrade far more gracefully than this classical pilot as forests get denser. At four times the densest training forest they still succeed about half to three quarters of the time, against a quarter for the classical pilot.
- Learned policies trained for higher speed fly faster than this classical pilot in dense forest with fewer crashes.
- Policies that are indistinguishable inside their training conditions can differ by 20 points outside them. Any claim about behaviour outside the training range needs several seeds.

## What cannot be claimed

- Any specific number outside the training range as a property of "the method". Those numbers are properties of individual training runs.
- That the learned policy tolerates dead sensors. One seed did and one did not.
- That the classical approach is the limit of classical methods. It was frozen at its milestone 3 settings, which were chosen for sparse forest. A margin that shrinks in tight spaces is an obvious improvement that was deliberately not made here.

## Questions to be ready for

- **Why pre-register at all for a personal project?** Because four of seven predictions were wrong as stated, and without the file it would have been easy to remember them as right.
- **What is the most important result in the project?** That two seeds matched within 1.5 points in-distribution and differed by 22.5 out of it. It is the reason a single trained policy should not be trusted outside the conditions it was tested in.
- **Why does the classical pilot collapse in dense forest?** Its fixed safety margin blocks most headings when trunks are close together, so it slows, dithers and sometimes leaves the area. The flight times and out-of-bounds counts show this directly.
- **Is the speed comparison fair?** The classical pilot's horizon rule was fixed before running and not tuned, which is fair in one sense and a handicap in another. The learned side has a different weakness: one seed per speed.
- **What would you do with more compute?** Five seeds per condition, so that out-of-distribution results come with a spread. Then train with faults and denser forests in the mix and see whether the spread closes.
