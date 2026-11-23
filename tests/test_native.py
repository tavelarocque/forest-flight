"""Differential tests: the C++ flight code must agree with the Python reference.

Skipped when the C++ library has not been built:
    cmake -S cpp -B cpp/build && cmake --build cpp/build
"""
import sys
from pathlib import Path

import numpy as np
import pytest

from forest_flight import CascadedController, ForestFlightEnv, GapPilot, RateController
from forest_flight.env import EVAL_SEED_START
from forest_flight.native import NativeGapPilot, NativePolicy, cascaded_control, library_path, rate_control

pytestmark = pytest.mark.skipif(library_path() is None, reason="C++ library not built")
ROOT = Path(__file__).resolve().parent.parent
POLICY_ZIP = ROOT / "policies" / "forest_v1.zip"


def random_rotation(rng) -> np.ndarray:
    w, x, y, z = (q := rng.normal(size=4)) / np.linalg.norm(q)
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])


def fly(env, forest, pilot=None, policy=None):
    obs, _ = env.reset(seed=forest, options={"forest_seed": forest})
    if pilot is not None:
        pilot.reset()
    path = [env.sim.pos]
    while True:
        if pilot is not None:
            obs, _, terminated, truncated, info = env.step_pilot(pilot)
        else:
            obs, _, terminated, truncated, info = env.step(policy(obs))
        path.append(env.sim.pos)
        if terminated or truncated:
            return np.array(path), info


@pytest.fixture(scope="module")
def weights(tmp_path_factory) -> Path:
    sys.path.insert(0, str(ROOT / "scripts"))
    from export_policy import export

    out = tmp_path_factory.mktemp("weights") / "forest_v1.bin"
    export(POLICY_ZIP, out)
    return out


def test_controllers_match_on_random_states():
    rng = np.random.default_rng(0)
    cascaded, rate = CascadedController(), RateController()
    for _ in range(500):
        pos, vel, omega, target = (rng.normal(size=3) * s for s in (1.0, 2.0, 3.0, 2.0))
        rot, yaw = random_rotation(rng), rng.uniform(-3.0, 3.0)
        assert np.allclose(cascaded_control(pos, vel, rot, omega, target, yaw),
                           cascaded(pos, vel, rot, omega, target, target_yaw=yaw), atol=1e-12, rtol=0)
        thrust, rate_cmd = rng.uniform(0.0, 0.5), rng.normal(size=3) * 3.0
        assert np.allclose(rate_control(thrust, rate_cmd, omega), rate(thrust, rate_cmd, omega),
                           atol=1e-12, rtol=0)


@pytest.mark.parametrize("density, noise", [(0.3, 0.0), (0.5, 0.05)])
def test_classical_pilot_flies_the_same_flights(density, noise):
    env = ForestFlightEnv(density=density, range_noise=noise)
    for k in range(4):
        ref_path, ref_info = fly(env, EVAL_SEED_START + k, pilot=GapPilot(env))
        cpp_path, cpp_info = fly(env, EVAL_SEED_START + k, pilot=NativeGapPilot(env))
        assert len(cpp_path) == len(ref_path)
        assert cpp_info["is_success"] == ref_info["is_success"]
        assert cpp_info["crashed"] == ref_info["crashed"]
        assert np.abs(cpp_path - ref_path).max() < 1e-9


def test_planner_matches_for_every_heading_and_goal_direction():
    """Planning from arbitrary headings toward goals in arbitrary directions.

    Normal flights always head roughly toward +x, so they never exercise angle
    differences that wrap past plus or minus 180 degrees. This does.
    """
    rng = np.random.default_rng(1)
    env = ForestFlightEnv(density=0.4)
    for k in range(60):
        env.reset(options={"forest_seed": EVAL_SEED_START + k % 6})
        pos = np.array([rng.uniform(1.0, 9.0), rng.uniform(-3.0, 3.0), rng.uniform(0.6, 1.8)])
        env.sim.reset(pos=pos, yaw=rng.uniform(-np.pi, np.pi))
        bearing = rng.uniform(-np.pi, np.pi)
        env.goal = pos + np.array([6.0 * np.cos(bearing), 6.0 * np.sin(bearing), 0.2])
        reference, native = GapPilot(env), NativeGapPilot(env)
        reference._plan(env.sim)
        heading, speed = native.plan(env.sim)
        assert abs(heading - reference._heading) < 1e-9
        assert abs(speed - reference._speed) < 1e-9


def test_policy_actions_match(weights):
    from forest_flight.policy import load_policy

    reference, native = load_policy(POLICY_ZIP), NativePolicy(weights)
    env = ForestFlightEnv(density=0.3)
    obs, _ = env.reset(options={"forest_seed": EVAL_SEED_START})
    for _ in range(150):
        assert np.allclose(native(obs), reference(obs), atol=1e-5, rtol=0)
        obs, _, terminated, truncated, _ = env.step(reference(obs))
        if terminated or truncated:
            obs, _ = env.reset()


def test_policy_flies_the_same_flights(weights):
    from forest_flight.policy import load_policy

    reference, native = load_policy(POLICY_ZIP), NativePolicy(weights)
    env = ForestFlightEnv(density=0.3)
    for k in range(3):
        ref_path, ref_info = fly(env, EVAL_SEED_START + k, policy=reference)
        cpp_path, cpp_info = fly(env, EVAL_SEED_START + k, policy=native)
        assert cpp_info["is_success"] == ref_info["is_success"]
        n = min(len(ref_path), len(cpp_path))
        assert abs(len(ref_path) - len(cpp_path)) <= 1
        assert np.abs(cpp_path[:n] - ref_path[:n]).max() < 1e-4


def test_bad_weight_file_is_rejected(tmp_path):
    bad = tmp_path / "bad.bin"
    bad.write_bytes(b"not a policy file at all")
    with pytest.raises(ValueError):
        NativePolicy(bad)
    with pytest.raises(ValueError):
        NativePolicy(tmp_path / "missing.bin")
