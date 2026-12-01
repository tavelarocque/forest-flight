"""Tests for Milestone 31 strided range-reading history in ForestFlightEnv."""
from __future__ import annotations

import numpy as np

from forest_flight.env import ForestFlightEnv
from forest_flight.estimator import AccelWindEstimator, WindEstimator


def test_range_history_default_unchanged():
    env_a = ForestFlightEnv(density=0.15, action_history=8, velocity_history=8, wind_shown=True)
    env_b = ForestFlightEnv(
        density=0.15,
        action_history=8,
        velocity_history=8,
        range_history=1,
        range_history_stride=1,
        wind_shown=True,
    )
    obs_a, _ = env_a.reset(seed=42, options={"forest_seed": 5000})
    obs_b, _ = env_b.reset(seed=42, options={"forest_seed": 5000})
    assert obs_a.shape == obs_b.shape
    np.testing.assert_allclose(obs_a, obs_b)


def test_range_history_shape_and_strided_shift():
    n_ranges = ForestFlightEnv().params.n_ranges
    base = ForestFlightEnv(density=0.20, action_history=8, velocity_history=8, wind_shown=True)
    mem = ForestFlightEnv(
        density=0.20,
        action_history=8,
        velocity_history=8,
        range_history=5,
        range_history_stride=3,
        wind_shown=True,
    )
    assert mem.observation_space.shape[0] == base.observation_space.shape[0] + 4 * n_ranges

    obs0, _ = mem.reset(seed=7, options={"forest_seed": 5001})
    cur0 = obs0[13 : 13 + n_ranges].copy()
    hist0 = obs0[-3 - 4 * n_ranges : -3].reshape(4, n_ranges)
    # On reset, all 4 history slots equal the initial hover range reading.
    for row in hist0:
        np.testing.assert_allclose(row, cur0)

    # Step 6 times with a forward pitch command and record current range readings.
    recorded = [cur0]
    action = np.array([0.05, 0.0, 0.4, 0.0], dtype=np.float32)
    for _ in range(6):
        obs, _, term, trunc, _ = mem.step(action)
        assert not (term or trunc)
        recorded.append(obs[13 : 13 + n_ranges].copy())

    # After step 6 (index 6 in recorded), stride=3 past slots must match steps 3, 0, 0, 0.
    hist6 = obs[-3 - 4 * n_ranges : -3].reshape(4, n_ranges)
    np.testing.assert_allclose(hist6[0], recorded[3])
    np.testing.assert_allclose(hist6[1], recorded[0])
    np.testing.assert_allclose(hist6[2], recorded[0])
    np.testing.assert_allclose(hist6[3], recorded[0])


def test_range_history_preserves_wind_estimators():
    env_plain = ForestFlightEnv(density=0.15, motor_lag=0.07, wind=0.20, drag=0.25, action_history=8, velocity_history=8, wind_shown=True)
    env_mem = ForestFlightEnv(
        density=0.15,
        motor_lag=0.07,
        wind=0.20,
        drag=0.25,
        action_history=8,
        velocity_history=8,
        range_history=5,
        range_history_stride=6,
        wind_shown=True,
    )
    ea1, ea2 = AccelWindEstimator(motor_lag=0.07, smoothing=0.2, accel_noise=0.3, accel_bias=0.2), AccelWindEstimator(motor_lag=0.07, smoothing=0.2, accel_noise=0.3, accel_bias=0.2)
    ev1, ev2 = WindEstimator(motor_lag=0.07, smoothing=0.2, velocity_noise=0.02), WindEstimator(motor_lag=0.07, smoothing=0.2, velocity_noise=0.02)

    o1, _ = env_plain.reset(seed=1, options={"forest_seed": 5002})
    o2, _ = env_mem.reset(seed=1, options={"forest_seed": 5002})
    ea1.reset(5002)
    ea2.reset(5002)
    ev1.reset(5002)
    ev2.reset(5002)

    action = np.array([0.02, 0.1, 0.2, -0.1], dtype=np.float32)
    for _ in range(15):
        np.testing.assert_allclose(ea1.update(o1, env_plain.specific_force), ea2.update(o2, env_mem.specific_force))
        np.testing.assert_allclose(ev1.update(o1), ev2.update(o2))
        o1, _, t1, tr1, _ = env_plain.step(action)
        o2, _, t2, tr2, _ = env_mem.step(action)
        assert t1 == t2 and tr1 == tr2
        if t1 or tr1:
            break
