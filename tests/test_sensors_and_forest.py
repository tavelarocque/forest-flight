import math

import numpy as np

from forest_flight import QuadParams, QuadSim, Tree, generate_forest


def test_beam_reads_distance_to_trunk_surface():
    # Trunk centred 2 m ahead with radius 0.2 m, so the forward beam should read 1.8 m.
    sim = QuadSim(trees=[Tree(x=2.0, y=0.0, radius=0.2)])
    forward = sim.params.beam_angles.index(0)
    assert math.isclose(sim.ranges[forward], 1.8, abs_tol=1e-6)


def test_beams_that_hit_nothing_read_max_range():
    sim = QuadSim(trees=[Tree(x=2.0, y=0.0, radius=0.2)])
    side_and_rear = [i for i, a in enumerate(sim.params.beam_angles) if abs(a) >= 90]
    assert np.allclose(sim.ranges[side_and_rear], sim.params.beam_range)


def test_down_beam_reads_altitude():
    sim = QuadSim(start=(0, 0, 1.3))
    assert math.isclose(sim.ranges[-1], 1.3, abs_tol=1e-6)


def test_beams_follow_the_configured_angles():
    # A tree on the left (+y) should show up on the beam that points 90 degrees left.
    params = QuadParams(beam_angles=(0.0, 45.0, 90.0, 180.0, -90.0))
    sim = QuadSim(params, trees=[Tree(x=0.0, y=1.5, radius=0.1)])
    assert int(np.argmin(sim.ranges[:5])) == 2
    assert math.isclose(sim.ranges[2], 1.4, abs_tol=1e-6)


def test_default_fan_sees_a_thin_trunk_slightly_off_the_nose():
    # A 16 cm trunk 1.4 m ahead and 20 cm to the side: on the flight path of a vehicle
    # with a 6.5 cm body radius, and invisible to a single forward beam.
    sim = QuadSim(trees=[Tree(x=1.4, y=0.2, radius=0.08)])
    assert sim.ranges[: sim.params.n_beams].min() < 1.5
    single = QuadSim(QuadParams(beam_angles=(0.0,)), trees=[Tree(x=1.4, y=0.2, radius=0.08)])
    assert single.ranges[0] == single.params.beam_range


def test_forest_is_deterministic_per_seed():
    assert generate_forest(seed=7) == generate_forest(seed=7)
    assert generate_forest(seed=7) != generate_forest(seed=8)


def test_forest_respects_gaps_and_clear_zones():
    clear = [(0.0, 0.0, 1.5), (12.0, 0.0, 1.5)]
    trees = generate_forest(seed=3, density=0.3, x_range=(-1, 13), keep_clear=clear, min_gap=0.6)
    assert len(trees) > 10
    for i, a in enumerate(trees):
        for cx, cy, cr in clear:
            assert math.hypot(a.x - cx, a.y - cy) >= cr + a.radius
        for b in trees[i + 1 :]:
            assert math.hypot(a.x - b.x, a.y - b.y) >= a.radius + b.radius + 0.6


def test_forest_loads_into_the_simulator():
    trees = generate_forest(seed=1, keep_clear=[(0.0, 0.0, 1.0)])
    sim = QuadSim(trees=trees)
    assert not sim.collided
    assert sim.ranges.shape == (sim.params.n_ranges,)
