"""Tests for per-beam health flag and mixed_dead_blocked fault (milestone 29)."""
import numpy as np

from forest_flight.env import ForestFlightEnv
from forest_flight.estimator import AccelWindEstimator, WindEstimator


def test_beam_health_default_off_unchanged():
    env_a = ForestFlightEnv(density=0.15, action_history=8, velocity_history=8, wind_shown=True)
    env_b = ForestFlightEnv(density=0.15, action_history=8, velocity_history=8, wind_shown=True, beam_health=False)
    obs_a, _ = env_a.reset(seed=42, options={"forest_seed": 42})
    obs_b, _ = env_b.reset(seed=42, options={"forest_seed": 42})
    assert obs_a.shape == obs_b.shape
    np.testing.assert_array_equal(obs_a, obs_b)


def test_beam_health_flags_dead_beams_and_keeps_wind_at_end():
    env = ForestFlightEnv(
        density=0.15,
        motor_lag=0.07,
        wind=0.15,
        drag=0.25,
        fault="centre5",
        action_history=8,
        velocity_history=8,
        wind_shown=True,
        beam_health=True,
    )
    obs, _ = env.reset(seed=100, options={"forest_seed": 100})
    n_ranges = env.params.n_ranges
    # 44 base + 4*7 extra actions + 3*7 extra velocities + 27 health + 3 wind = 123
    assert obs.shape == (44 + 4 * 7 + 3 * 7 + n_ranges + 3,)
    flags = obs[-3 - n_ranges : -3]
    assert int((flags == 0.0).sum()) == 5
    assert int((flags == 1.0).sum()) == n_ranges - 5
    # Estimators read from front of obs and stay compatible
    est_a = AccelWindEstimator(motor_lag=0.07)
    est_v = WindEstimator(motor_lag=0.07)
    est_a.reset(100)
    est_v.reset(100)
    w_a = est_a.update(obs, env.specific_force)
    w_v = est_v.update(obs)
    assert w_a.shape == (3,) and w_v.shape == (3,)


def test_beam_health_stays_one_for_blocked_and_frozen():
    for fault in ("blocked_left5", "frozen_centre5", None):
        env = ForestFlightEnv(density=0.15, fault=fault, beam_health=True, wind_shown=True)
        obs, _ = env.reset(seed=7, options={"forest_seed": 7})
        flags = obs[-3 - env.params.n_ranges : -3]
        assert np.all(flags == 1.0), f"expected all 1.0 health flags for fault={fault}"


def test_mixed_dead_blocked_distribution():
    env = ForestFlightEnv(density=0.15, fault="mixed_dead_blocked", beam_health=True)
    n_dead, n_blocked, n_clean = 0, 0, 0
    for s in range(200):
        obs, _ = env.reset(seed=s, options={"forest_seed": s})
        flags = obs[-env.params.n_ranges :]
        if env._dead.any():
            n_dead += 1
            assert not env._blocked.any()
            assert int((flags == 0.0).sum()) == int(env._dead.sum())
        elif env._blocked.any():
            n_blocked += 1
            assert np.all(flags == 1.0)
        else:
            n_clean += 1
            assert np.all(flags == 1.0)
    # Expected 40% dead, 30% blocked, 30% clean over 200 seeds
    assert 55 <= n_dead <= 105
    assert 35 <= n_blocked <= 85
    assert 35 <= n_clean <= 85
