"""Milestone 34: the x500 lidar mapping against exact geometry."""
import math

import numpy as np

from forest_flight.model import QuadParams
from forest_flight.px4 import LIDAR_FORWARD, LIDAR_MAX_ANGLE, LIDAR_MIN_ANGLE, LIDAR_SAMPLES, SCALE, SEAM_DEGREES, lidar_to_beams


def _ray_circle(ox, oy, a, cx, cy, r):
    ux, uy = math.cos(a), math.sin(a)
    dx, dy = cx - ox, cy - oy
    along = dx * ux + dy * uy
    perp2 = (dx * uy - dy * ux) ** 2
    if along <= 0 or perp2 >= r * r:
        return math.inf
    return along - math.sqrt(r * r - perp2)


def _scene(rng, n=12):
    trees = []
    while len(trees) < n:
        x, y, r = rng.uniform(-18, 18), rng.uniform(-18, 18), rng.uniform(0.4, 1.25)
        if math.hypot(x, y) > r + 1.0:
            trees.append((x, y, r))
    return trees


def test_beams_match_centre_geometry_in_random_scenes():
    params = QuadParams()
    rng = np.random.default_rng(7)
    phi = np.linspace(LIDAR_MIN_ANGLE, LIDAR_MAX_ANGLE, LIDAR_SAMPLES)
    assert LIDAR_FORWARD == 0.0
    worst, checked = 0.0, 0
    for _ in range(40):
        trees = _scene(rng)
        scan = np.array([min(_ray_circle(LIDAR_FORWARD, 0.0, p, *t) for t in trees) for p in phi])
        beams = lidar_to_beams(scan, altitude=5.0, params=params)
        for i, deg in enumerate(params.beam_angles):
            if abs(deg) > 135:
                assert beams[i] == params.beam_range
                continue
            ray = math.radians(deg)
            if deg in SEAM_DEGREES:  # a seam beam reads the next ray towards the nose
                ray += math.radians(0.25) * (1 if deg < 0 else -1)
            truth = min(_ray_circle(0.0, 0.0, ray, *t) for t in trees) / SCALE
            truth = min(truth, params.beam_range)
            if truth < params.beam_range:
                worst = max(worst, abs(beams[i] - truth))
                checked += 1
    assert checked > 100
    assert worst < 1e-9, worst  # exact rays from the same point: identical up to rounding


def test_open_beams_and_down_beam():
    params = QuadParams()
    scan = np.full(LIDAR_SAMPLES, np.inf)
    beams = lidar_to_beams(scan, altitude=6.0, params=params)
    assert np.all(beams[:-1] == params.beam_range)
    assert beams[-1] == 6.0 / SCALE


def test_frames_round_trip():
    from forest_flight.px4 import ff_to_ned_position, ff_to_ned_velocity, ff_yaw_to_ned, px4_to_ff

    # Level, nose pointing north (PX4 yaw 0) is forest-flight yaw +90 degrees.
    pos, vel, rot, omega, accel = px4_to_ff(
        [10.0, 5.0, -5.0], [1.0, 0.0, 0.0], (1.0, 0.0, 0.0, 0.0), [0.1, 0.2, 0.3], [0.0, 0.0, -9.81]
    )
    assert np.allclose(pos, [1.0, 2.0, 1.0])
    assert np.allclose(vel, [0.0, 1.0 / math.sqrt(SCALE), 0.0])
    assert np.allclose(rot[:, 0], [0.0, 1.0, 0.0])  # body x (nose) points north = forest-flight +y
    assert np.allclose(rot[:, 2], [0.0, 0.0, 1.0])  # body z up
    assert np.allclose(accel, [0.0, 0.0, 9.81])  # an accelerometer at rest reads +g along body up
    assert np.allclose(omega, np.array([0.1, -0.2, -0.3]) * math.sqrt(SCALE))
    assert np.allclose(ff_to_ned_position(pos), [10.0, 5.0, -5.0])
    assert np.allclose(ff_to_ned_velocity(vel), [1.0, 0.0, 0.0])
    assert abs(ff_yaw_to_ned(math.pi / 2)) < 1e-12  # facing +y (north) is PX4 yaw 0
    assert abs(ff_yaw_to_ned(0.0) - math.pi / 2) < 1e-12  # facing +x (east) is PX4 yaw 90 degrees
