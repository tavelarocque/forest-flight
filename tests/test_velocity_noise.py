"""Tests for velocity_noise and velocity_bias in ForestFlightEnv and scripts/velocity_noise.py."""
from __future__ import annotations

import numpy as np

from forest_flight.env import ForestFlightEnv


def test_zero_velocity_noise_and_bias_unchanged():
    a = ForestFlightEnv(density=0.15, drag=0.25, velocity_history=8, action_history=8)
    b = ForestFlightEnv(density=0.15, drag=0.25, velocity_history=8, action_history=8, velocity_noise=0.0, velocity_bias=0.0)
    oa, _ = a.reset(seed=5000, options={"forest_seed": 5000})
    ob, _ = b.reset(seed=5000, options={"forest_seed": 5000})
    assert np.array_equal(oa, ob)
    act = np.array([0.05, 0.0, 0.1, 0.0], dtype=np.float32)
    for _ in range(15):
        oa, ra, ta, tra, _ = a.step(act)
        ob, rb, tb, trb, _ = b.step(act)
        assert np.array_equal(oa, ob) and ra == rb and ta == tb and tra == trb


def test_velocity_noise_and_bias_propagate_to_history_without_changing_physics():
    clean = ForestFlightEnv(density=0.15, drag=0.25, velocity_history=4, action_history=1)
    noisy = ForestFlightEnv(density=0.15, drag=0.25, velocity_history=4, action_history=1, velocity_noise=0.1, velocity_bias=0.2)
    oc, _ = clean.reset(seed=5001, options={"forest_seed": 5001})
    on, _ = noisy.reset(seed=5001, options={"forest_seed": 5001})
    # Initial velocity observation differs, but non-velocity parts (tilt, omega, goal, ranges) match exactly
    assert not np.allclose(oc[:3], on[:3])
    assert np.allclose(oc[3:40], on[3:40])
    act = np.array([0.0, 0.0, 0.05, 0.0], dtype=np.float32)
    prev_v = on[:3].copy()
    oc, _, _, _, _ = clean.step(act)
    on, _, _, _, _ = noisy.step(act)
    # History slot 0 (newest past velocity) holds the previous noisy velocity
    hist_start = 44  # 3+3+3+4+27+4
    assert np.allclose(on[hist_start : hist_start + 3], prev_v)
    # Physics state (true sim.vel) is identical
    assert np.allclose(clean.sim.vel, noisy.sim.vel)


def test_velocity_bias_is_constant_within_flight():
    env = ForestFlightEnv(density=0.0, velocity_history=2, velocity_noise=0.0, velocity_bias=0.25)
    o0, _ = env.reset(seed=5002, options={"forest_seed": 5002})
    bias0 = o0[:3] * 5.0 - env.sim.rot.T @ env.sim.vel
    assert np.linalg.norm(bias0) > 1e-4
    o1, _, _, _, _ = env.step(np.zeros(4, dtype=np.float32))
    bias1 = o1[:3] * 5.0 - env.sim.rot.T @ env.sim.vel
    assert np.allclose(bias0, bias1, atol=1e-5)
