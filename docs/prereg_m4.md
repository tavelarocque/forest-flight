# M4 pre-registration: where each pilot breaks

Written 2026-11-23, before any milestone 4 flight was run. Nothing below is edited after
results exist. Results and any deviations go in a separate file.

## What is already known when this was written

- The milestone 3 results: on 200 held-out forests per density from 0 to 0.30 trees per
  m^2, the classical gap pilot scored 91.0 to 100%, and the two learned policies 96.0 to
  100%. With independent per-step noise and dropout the learned policy lost nothing.
- One check that involved no flights: the forest generator places every requested tree up
  to 0.6 trees per m^2, and about 55 of 56 at 0.8.
- Nothing else. No pilot has been flown above 0.30, with a dead beam, or above 2.5 m/s.

## Fixed for the whole milestone

- 200 held-out forests per cell, forest seeds 1,000,000 to 1,000,199, the same forests
  for every pilot in a row.
- Pilots are frozen. The classical gap pilot keeps its milestone 3 parameters. The two
  existing policies, forest_v1 and forest_v2, are used as saved.
- No rescue. If a result is bad, nothing about a pilot, a reward or the evaluation is
  changed and rerun inside this milestone. If a training run fails to learn, that is the
  result.
- Every cell that is run is reported. The count is 33 new cells.
- One standard error for a rate p on n forests is sqrt(p * (1 - p) / n). Differences
  smaller than about two standard errors are reported as not distinguishable.

## Experiment A: density (16 cells)

Densities 0.4, 0.5, 0.6 and 0.8 trees per m^2. Pilots: blind, classical, forest_v1,
forest_v2. Clean sensors, 2.5 m/s limit.

Hypothesis A1. Success falls as density rises for both sensing pilots.

Hypothesis A2. The learned policies stay ahead of the classical pilot at every one of the
four densities. This is counted as wrong if the classical pilot matches or beats either
learned policy at two or more of the four densities.

Point predictions, for the record: at 0.5, classical 80% and learned 90%. At 0.8,
classical 60% and learned 75%.

## Experiment B: sensors dead for the whole flight (9 cells)

Density 0.15, where milestone 3 measured classical 97.0%, forest_v1 99.0% and forest_v2
99.0% with working sensors. A dead beam reads "nothing there" for the entire flight.
Neither kind of pilot was designed or trained for this.

- centre5: the five beams within 12 degrees of the nose.
- left_half: all ten fan beams left of the nose.
- random5: five of the 21 fan beams, chosen at random per forest.

Hypothesis B1. centre5 costs every pilot at least 10 points, because the obstacles that
matter most are the ones dead ahead and no pilot here has memory.

Hypothesis B2. random5 costs every pilot fewer than 5 points, because neighbouring beams
6 degrees away cover a single dead one.

Hypothesis B3. left_half falls between the two.

No prediction is made about whether the learned policies or the classical pilot handle
centre5 better. That comparison is exploratory and will be reported as such.

## Experiment C: speed (8 cells, plus two training runs)

Two new policies are trained with the milestone 2 recipe unchanged except for the speed
limit: 3.5 m/s and 5.0 m/s. Seed 0, 2.6 million steps, densities 0 to 0.2. They are
saved as forest_v3_speed35 and forest_v4_speed50.

The classical pilot's cruise speed is set to the same limit. One rule is applied to it,
decided here and not tuned: its planning horizon is one second of travel, capped at 3.9 m
because the beams reach 4 m. At 2.5 m/s that reproduces the milestone 3 setting exactly.
Without this rule its own speed law would cap it near 3.2 m/s and the comparison would be
empty.

Each policy and the classical pilot at the matching speed are flown at densities 0.15
and 0.30. Mean flight time is reported so that the speed actually flown is visible: a
policy may choose to fly slower than its limit.

Hypothesis C1. Success falls as the speed limit rises, for both pilots, at both
densities.

Hypothesis C2. At 5.0 m/s and density 0.30 the classical pilot falls at least 10 points
further below its 2.5 m/s score than the learned policy falls below its own.

Point predictions: learned at 3.5 m/s, 95% at 0.15 and 88% at 0.30. Learned at 5.0 m/s,
85% at 0.15 and 70% at 0.30.

## Known limits, stated in advance

- One training seed per speed. A difference between speeds could be seed noise.
- A policy trained under one speed limit is only flown at that limit.
- The faults are the "reads nothing" kind. A beam stuck at a short reading is a different
  failure and is not tested.
- Same simulator, same kind of forest, as before.
