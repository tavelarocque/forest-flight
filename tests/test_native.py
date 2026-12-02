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
from forest_flight.estimator import (
    AccelWindEstimator,
    RangeMemoryFilter,
    TiltWindEstimator,
    WindConsistencyMonitor,
    WindEstimator,
)
from forest_flight.native import (
    NativeAccelWindEstimator,
    NativeGapPilot,
    NativePolicy,
    NativeRangeMemoryFilter,
    NativeTiltWindEstimator,
    NativeUnifiedObsBuilder,
    NativeWindConsistencyMonitor,
    NativeWindEstimator,
    cascaded_control,
    library_path,
    rate_control,
)

pytestmark = pytest.mark.skipif(library_path() is None, reason="C++ library not built")
ROOT = Path(__file__).resolve().parent.parent
POLICY_ZIP = ROOT / "policies" / "forest_v1.zip"
UNIFIED_ZIP = ROOT / "policies" / "unified_recipe" / "run_15000_ck_20.zip"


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


@pytest.fixture(scope="module")
def unified_weights(tmp_path_factory) -> Path:
    sys.path.insert(0, str(ROOT / "scripts"))
    from export_policy import export

    out = tmp_path_factory.mktemp("unified_weights") / "unified_run_15000.bin"
    export(UNIFIED_ZIP, out)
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


def test_wind_estimators_match_python_step_by_step():
    env = ForestFlightEnv(
        density=0.5,
        motor_lag=0.07,
        wind=0.20,
        drag=0.25,
        action_history=8,
        velocity_history=8,
        wind_shown=True,
    )
    py_vel = WindEstimator(motor_lag=0.07, smoothing=0.2)
    cpp_vel = NativeWindEstimator(motor_lag=0.07, smoothing=0.2)
    py_acc = AccelWindEstimator(motor_lag=0.07, smoothing=0.2)
    cpp_acc = NativeAccelWindEstimator(motor_lag=0.07, smoothing=0.2)
    py_tilt = TiltWindEstimator(motor_lag=0.07, smoothing=0.8)
    cpp_tilt = NativeTiltWindEstimator(motor_lag=0.07, smoothing=0.8)

    obs, _ = env.reset(options={"forest_seed": EVAL_SEED_START + 7})
    py_vel.reset()
    cpp_vel.reset()
    py_acc.reset()
    cpp_acc.reset()
    py_tilt.reset()
    cpp_tilt.reset()

    rng = np.random.default_rng(42)
    for _ in range(120):
        sf = env.specific_force
        assert np.allclose(cpp_vel.update(obs), py_vel.update(obs), atol=1e-12, rtol=0)
        assert np.allclose(cpp_acc.update(obs, sf), py_acc.update(obs, sf), atol=1e-12, rtol=0)
        assert np.allclose(cpp_tilt.update(obs), py_tilt.update(obs), atol=1e-12, rtol=0)
        act = rng.uniform(-0.3, 0.3, size=4)
        obs, _, terminated, truncated, _ = env.step(act)
        if terminated or truncated:
            break


@pytest.mark.parametrize("fallback, unlatch_err", [("blank", None), ("reference", None), ("isolate", None), ("isolate", 0.15)])
def test_wind_monitor_matches_python_including_unlatching(fallback, unlatch_err):
    py_mon = WindConsistencyMonitor(
        threshold=0.15, trip_steps=5, warmup_steps=10, latch=True,
        fallback=fallback, isolate_margin=0.10, isolate_max_err=0.15,
        isolate_steps=5, isolate_warmup=20, isolate_unlatch_err=unlatch_err,
        isolate_unlatch_steps=10,
    )
    cpp_mon = NativeWindConsistencyMonitor(
        threshold=0.15, trip_steps=5, warmup_steps=10, latch=True,
        fallback=fallback, isolate_margin=0.10, isolate_max_err=0.15,
        isolate_steps=5, isolate_warmup=20, isolate_unlatch_err=unlatch_err,
        isolate_unlatch_steps=10,
    )
    for step in range(90):
        if step < 15:
            p, r, a = np.array([0.1, 0.0, 0.0]), np.array([0.1, 0.0, 0.0]), np.array([0.1, 0.0, 0.0])
        elif step < 45:
            # Primary is healthy, reference is faulted -> isolates primary.
            p, r, a = np.array([0.15, 0.0, 0.0]), np.array([0.60, 0.0, 0.0]), np.array([0.16, 0.0, 0.0])
        else:
            # Primary now faults too (both bad) -> M30 unlatch_err triggers unlatching.
            p, r, a = np.array([0.65, 0.0, 0.0]), np.array([0.60, 0.0, 0.0]), np.array([0.16, 0.0, 0.0])
        out_py = py_mon.check(p, r, a)
        out_cpp = cpp_mon.check(p, r, a)
        assert np.allclose(out_cpp, out_py, atol=1e-12, rtol=0)
        assert cpp_mon.tripped == py_mon.tripped
        assert cpp_mon.trip_step == py_mon.trip_step
        assert cpp_mon.isolated == py_mon.isolated
        assert cpp_mon.isolate_step == py_mon.isolate_step
        assert cpp_mon.ever_isolated == py_mon.ever_isolated
        assert cpp_mon.unlatch_count == py_mon.unlatch_count
    if fallback == "isolate" and unlatch_err is not None:
        assert cpp_mon.ever_isolated == "primary"
        assert cpp_mon.isolated is None
        assert cpp_mon.unlatch_count == 1


def test_range_memory_matches_python_and_ignores_blocked_beams():
    for fault in ("centre5", "blocked_left5"):
        env = ForestFlightEnv(density=0.5, fault=fault)
        py_mem = RangeMemoryFilter(ttl=1.0, half_width_deg=4.5, min_store_range=0.35)
        cpp_mem = NativeRangeMemoryFilter(ttl=1.0, half_width_deg=4.5, min_store_range=0.35)
        obs, _ = env.reset(options={"forest_seed": EVAL_SEED_START + 3})
        py_mem.reset()
        cpp_mem.reset()
        rng = np.random.default_rng(7)
        for _ in range(80):
            rot = env.sim.rot
            vel_body = obs[0:3].astype(float) * 5.0
            ranges_norm = obs[13:40].astype(float)
            out_py = py_mem.update(rot, vel_body, ranges_norm)
            out_cpp = cpp_mem.update(rot, vel_body, ranges_norm)
            assert np.allclose(out_cpp, out_py, atol=1e-12, rtol=0)
            if fault == "blocked_left5":
                # Blocked beams read 0.2 m = 0.05 normalised; must not pollute unblocked neighbours below 0.35 m.
                assert out_cpp[10] > 0.06
            obs, _, terminated, truncated, _ = env.step(rng.uniform(-0.25, 0.25, size=4))
            if terminated or truncated:
                break


def test_unified_obs_builder_and_full_stack_match_python(unified_weights):
    if not UNIFIED_ZIP.exists():
        pytest.skip("unified policy checkpoint not present")
    from forest_flight.policy import load_policy

    py_policy = load_policy(UNIFIED_ZIP)
    cpp_policy = NativePolicy(unified_weights)
    assert cpp_policy._n_obs == 96

    env_py = ForestFlightEnv(
        density=0.5, motor_lag=0.07, wind=0.15, drag=0.25,
        action_history=8, velocity_history=8, wind_shown=True,
    )
    env_cpp = ForestFlightEnv(
        density=0.5, motor_lag=0.07, wind=0.15, drag=0.25,
        action_history=8, velocity_history=8, wind_shown=True,
    )

    seed = EVAL_SEED_START + 11
    obs_py, _ = env_py.reset(options={"forest_seed": seed})
    obs_cpp_env, _ = env_cpp.reset(options={"forest_seed": seed})

    py_acc = AccelWindEstimator(motor_lag=0.07, smoothing=0.2)
    py_vel = WindEstimator(motor_lag=0.07, smoothing=0.2)
    py_tilt = TiltWindEstimator(motor_lag=0.07, smoothing=0.8)
    py_mon = WindConsistencyMonitor(fallback="isolate", isolate_unlatch_err=0.15)
    py_mem = RangeMemoryFilter()

    cpp_acc = NativeAccelWindEstimator(motor_lag=0.07, smoothing=0.2)
    cpp_vel = NativeWindEstimator(motor_lag=0.07, smoothing=0.2)
    cpp_tilt = NativeTiltWindEstimator(motor_lag=0.07, smoothing=0.8)
    cpp_mon = NativeWindConsistencyMonitor(fallback="isolate", isolate_unlatch_err=0.15)
    cpp_mem = NativeRangeMemoryFilter()
    cpp_obs_builder = NativeUnifiedObsBuilder()

    for _ in range(150):
        # Python stack
        obs_py = obs_py.copy()
        obs_py[13:40] = py_mem.update(env_py.sim.rot, obs_py[0:3].astype(float) * 5.0, obs_py[13:40].astype(float))
        w_py = py_mon.check(
            py_acc.update(obs_py, env_py.specific_force),
            py_vel.update(obs_py),
            py_tilt.update(obs_py),
        )
        obs_py[-3:] = w_py
        act_py = py_policy(obs_py)

        # C++ stack (assembling 96-float obs directly from sensors)
        ranges_cpp = cpp_mem.update(env_cpp.sim.rot, obs_cpp_env[0:3].astype(float) * 5.0, obs_cpp_env[13:40].astype(float))
        obs_cpp = cpp_obs_builder.build(
            obs_cpp_env[0:3].astype(float) * 5.0,
            env_cpp.sim.rot,
            env_cpp.sim.omega,
            env_cpp.sim.pos,
            env_cpp.goal,
            ranges_cpp,
            np.zeros(3),
        )
        w_cpp = cpp_mon.check(
            cpp_acc.update(obs_cpp, env_cpp.specific_force),
            cpp_vel.update(obs_cpp),
            cpp_tilt.update(obs_cpp),
        )
        obs_cpp[-3:] = w_cpp
        assert np.allclose(obs_cpp, obs_py, atol=1e-4, rtol=0)
        act_cpp = cpp_policy(obs_cpp)
        assert np.allclose(act_cpp, act_py, atol=2e-4, rtol=0)

        obs_py, _, term_py, trunc_py, _ = env_py.step(act_py)
        obs_cpp_env, _, term_cpp, trunc_cpp, _ = env_cpp.step(act_cpp)
        cpp_obs_builder.record_action(np.clip(act_cpp, -1.0, 1.0))
        if term_py or trunc_py or term_cpp or trunc_cpp:
            assert term_py == term_cpp and trunc_py == trunc_cpp
            break
