"""Tests for Milestone 32: RangeMemoryFilter, VIO drift/scale/dropout, and m32_hardening matrix."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

from forest_flight.env import ForestFlightEnv
from forest_flight.estimator import RangeMemoryFilter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import m32_hardening  # noqa: E402


def test_range_memory_recovers_dead_beam_after_yaw():
    """An obstacle seen on a live beam projects into a dead beam once the vehicle yaws."""
    mem = RangeMemoryFilter(ttl=1.0, half_width_deg=2.5, min_store_range=0.35, only_fill_clear=True)
    mem.reset()

    # Step 0: vehicle level at yaw=0. Beam at +18 deg (index 13) sees a tree at 2.0 m (0.50 norm).
    # Centre beam (0 deg, index 10) is dead (reads 1.0 = 4.0 m).
    rot0 = np.eye(3)
    ranges0 = np.ones(27, dtype=float)
    ranges0[13] = 0.50  # +18 deg beam sees obstacle at 2.0 m
    out0 = mem.update(rot0, np.zeros(3), ranges0)
    assert out0[10] == 1.0  # not yet in centre beam

    # Step 1: vehicle yaws +18 deg left so the tree now lies directly ahead (0 deg, dead beam 10).
    yaw = np.deg2rad(18.0)
    c, s = np.cos(yaw), np.sin(yaw)
    rot1 = np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])
    ranges1 = np.ones(27, dtype=float)  # centre beam is dead -> reads 1.0
    out1 = mem.update(rot1, np.zeros(3), ranges1)
    assert abs(out1[10] - 0.50) < 1e-6


def test_range_memory_ignores_blocked_beams_and_expires_after_ttl():
    mem = RangeMemoryFilter(ttl=0.04, half_width_deg=2.5, min_store_range=0.35, control_step=0.02, only_fill_clear=True)
    mem.reset()

    # Blocked reading at 0.2 m (0.05 norm < 0.35 m) must never be stored.
    ranges_blocked = np.ones(27, dtype=float)
    ranges_blocked[13] = 0.05
    mem.update(np.eye(3), np.zeros(3), ranges_blocked)
    yaw = np.deg2rad(18.0)
    c, s = np.cos(yaw), np.sin(yaw)
    rot_yaw = np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])
    out = mem.update(rot_yaw, np.zeros(3), np.ones(27, dtype=float))
    assert out[10] == 1.0

    # Valid reading expires after TTL (0.04 s = 2 steps).
    mem.reset()
    ranges_valid = np.ones(27, dtype=float)
    ranges_valid[13] = 0.50
    mem.update(np.eye(3), np.zeros(3), ranges_valid)
    mem.update(rot_yaw, np.zeros(3), np.ones(27, dtype=float))  # age 0.02 <= 0.04
    out_alive = mem.update(rot_yaw, np.zeros(3), np.ones(27, dtype=float))  # age 0.04 <= 0.04
    assert abs(out_alive[10] - 0.50) < 1e-6
    out_expired = mem.update(rot_yaw, np.zeros(3), np.ones(27, dtype=float))  # age 0.06 > 0.04
    assert out_expired[10] == 1.0


def test_vio_defaults_preserve_bit_for_bit_trajectories():
    env_a = ForestFlightEnv(density=0.4, motor_lag=0.07, wind=0.15, drag=0.25, action_history=8, velocity_history=8, wind_shown=True)
    env_b = ForestFlightEnv(
        density=0.4, motor_lag=0.07, wind=0.15, drag=0.25, action_history=8, velocity_history=8, wind_shown=True,
        velocity_drift_rate=0.0, velocity_scale_error=0.0, velocity_dropout_time=None,
    )
    obs_a, _ = env_a.reset(seed=5001, options={"forest_seed": 5001})
    obs_b, _ = env_b.reset(seed=5001, options={"forest_seed": 5001})
    assert np.array_equal(obs_a, obs_b)
    rng = np.random.default_rng(123)
    for _ in range(40):
        act = rng.uniform(-0.2, 0.2, size=4)
        obs_a, _, ta, tra, _ = env_a.step(act)
        obs_b, _, tb, trb, _ = env_b.step(act)
        assert np.array_equal(obs_a, obs_b)
        assert ta == tb and tra == trb
        if ta or tra:
            break


def test_vio_scale_drift_and_dropout_modes():
    # Scale error scales observed body velocity directly.
    env_clean = ForestFlightEnv(density=0.0, motor_lag=0.0)
    env_scale = ForestFlightEnv(density=0.0, motor_lag=0.0, velocity_scale_error=0.25)
    env_clean.reset(seed=5002, options={"forest_seed": 5002})
    env_scale.reset(seed=5002, options={"forest_seed": 5002})
    act = np.array([0.2, 0.0, 0.4, 0.0])
    for _ in range(15):
        obs_c, _, _, _, _ = env_clean.step(act)
        obs_s, _, _, _, _ = env_scale.step(act)
    assert np.allclose(obs_s[0:3], obs_c[0:3] * 1.25, atol=1e-5)

    # Zero dropout outputs exact zeros during the window, then recovers.
    env_zero = ForestFlightEnv(
        density=0.0, velocity_dropout_time=0.20, velocity_dropout_duration=0.10, velocity_dropout_mode="zero",
    )
    env_zero.reset(seed=5003, options={"forest_seed": 5003})
    in_window_norms = []
    after_norm = 0.0
    for step in range(1, 25):
        obs, _, _, _, _ = env_zero.step(act)
        t = step * 0.02
        if 0.20 <= t < 0.30:
            in_window_norms.append(float(np.linalg.norm(obs[0:3])))
        elif step == 20:
            after_norm = float(np.linalg.norm(obs[0:3]))
    assert in_window_norms and max(in_window_norms) == 0.0
    assert after_norm > 0.01

    # Freeze dropout holds velocity constant during the window.
    env_freeze = ForestFlightEnv(
        density=0.0, velocity_dropout_time=0.20, velocity_dropout_duration=0.10, velocity_dropout_mode="freeze",
    )
    env_freeze.reset(seed=5003, options={"forest_seed": 5003})
    frozen_vals = []
    for step in range(1, 20):
        obs, _, _, _, _ = env_freeze.step(act)
        t = step * 0.02
        if 0.20 <= t < 0.30:
            frozen_vals.append(obs[0:3].copy())
    assert len(frozen_vals) >= 4
    for v in frozen_vals[1:]:
        assert np.array_equal(v, frozen_vals[0])

    # Drift rate causes reproducible non-zero divergence from clean velocity.
    env_drift = ForestFlightEnv(density=0.0, velocity_drift_rate=0.20)
    env_clean2 = ForestFlightEnv(density=0.0)
    env_drift.reset(seed=5004, options={"forest_seed": 5004})
    env_clean2.reset(seed=5004, options={"forest_seed": 5004})
    for _ in range(30):
        obs_d, _, _, _, _ = env_drift.step(act)
        obs_c2, _, _, _, _ = env_clean2.step(act)
    assert float(np.linalg.norm(obs_d[0:3] - obs_c2[0:3])) > 1e-3


def test_m32_matrix_structure():
    cells = m32_hardening.build_cells()
    assert len(cells) == 24
    assert sum(1 for c in cells if c["track"] == "A") == 12
    assert sum(1 for c in cells if c["track"] == "B") == 12
    assert len({c["cell"] for c in cells}) == 24
    assert m32_hardening.SEALED_SEED == 37_000_000
    assert len(m32_hardening.POLICY_NAMES) == 10
