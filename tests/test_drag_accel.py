import numpy as np

from forest_flight.env import ForestFlightEnv
from forest_flight.estimator import AccelWindEstimator, G


def test_drag_zero_leaves_flights_unchanged_bit_for_bit():
    for wind in (0.0, 0.12):
        a = ForestFlightEnv(density=0.3, motor_lag=0.07, wind=wind, action_history=8, velocity_history=8, wind_shown=True)
        b = ForestFlightEnv(density=0.3, motor_lag=0.07, wind=wind, drag=0.0, action_history=8, velocity_history=8, wind_shown=True)
        oa, _ = a.reset(seed=17, options={"forest_seed": 17})
        ob, _ = b.reset(seed=17, options={"forest_seed": 17})
        rng = np.random.default_rng(5)
        for _ in range(50):
            assert np.array_equal(oa, ob)
            act = np.array([0.02, 0.0, 0.04, 0.0]) + rng.uniform(-0.06, 0.06, 4)
            oa, ra, ta, tra, _ = a.step(act)
            ob, rb, tb, trb, _ = b.step(act)
            assert ra == rb and ta == tb and tra == trb
            if ta or tra:
                break


def test_linear_drag_slows_a_moving_vehicle_at_the_expected_rate():
    drag = 0.30
    env = ForestFlightEnv(density=0.0, drag=drag)
    env.reset(seed=1, options={"forest_seed": 1})
    env.sim.data.qvel[0] = 2.0
    env.step(np.zeros(4))
    # Over one control step (0.02 s) at level hover, v_x decays as exp(-drag * dt)
    expected = 2.0 * np.exp(-drag * 0.02)
    assert abs(env.sim.vel[0] - expected) < 0.005


def test_specific_force_matches_acceleration_minus_gravity():
    env = ForestFlightEnv(density=0.0, motor_lag=0.07, wind=0.12, drag=0.25)
    env.reset(seed=9, options={"forest_seed": 9})
    env.sim.data.qvel[:2] = [1.5, -0.5]
    v0 = env.sim.vel
    env.step(np.array([0.05, 0.02, 0.04, 0.0]))
    v1 = env.sim.vel
    acc_world = (v1 - v0) / 0.02
    sf_fd = env.sim.rot.T @ (acc_world - np.array([0.0, 0.0, -G]))
    assert np.linalg.norm(env.specific_force - sf_fd) < 0.35


def test_accel_estimator_recovers_wind_without_drag_and_sees_drag_when_on():
    no_drag = ForestFlightEnv(density=0.0, motor_lag=0.07, wind=0.15, action_history=8, wind_shown=True)
    with_drag = ForestFlightEnv(density=0.0, motor_lag=0.07, wind=0.0, drag=0.25, action_history=8, wind_shown=True)

    est1 = AccelWindEstimator(motor_lag=0.07, smoothing=0.0)
    obs, _ = no_drag.reset(seed=3, options={"forest_seed": 3})
    est1.reset(3)
    est1.update(obs, no_drag.specific_force)
    rng = np.random.default_rng(3)
    errs = []
    for _ in range(60):
        act = np.array([0.02, 0.0, 0.04, 0.0]) + rng.uniform(-0.06, 0.06, 4)
        obs, _, term, trunc, _ = no_drag.step(act)
        got = est1.update(obs, no_drag.specific_force)
        errs.append(float(np.linalg.norm(got - obs[-3:])))
        if term or trunc:
            break
    assert np.mean(errs[10:]) < 0.008

    # In calm air with drag, forward flight produces a nonzero apparent headwind
    est2 = AccelWindEstimator(motor_lag=0.07, smoothing=0.0)
    obs, _ = with_drag.reset(seed=4, options={"forest_seed": 4})
    est2.reset(4)
    est2.update(obs, with_drag.specific_force)
    with_drag.sim.data.qvel[0] = 2.0
    obs, *_ = with_drag.step(np.zeros(4))
    got = est2.update(obs, with_drag.specific_force)
    # drag=0.25 at v=2.0 m/s -> 0.50 m/s^2 -> ~0.051 of weight opposing motion
    assert np.linalg.norm(got) > 0.04


def test_accel_estimator_noise_and_bias_are_repeatable_and_smoothed():
    env = ForestFlightEnv(density=0.0, motor_lag=0.07, wind=0.10, action_history=8, wind_shown=True)

    def run(smoothing):
        est = AccelWindEstimator(motor_lag=0.07, smoothing=smoothing, accel_noise=0.4, accel_bias=0.15)
        obs, _ = env.reset(seed=11, options={"forest_seed": 11})
        est.reset(11)
        est.update(obs, env.specific_force)
        out, truth = [], []
        for _ in range(60):
            obs, _, term, trunc, _ = env.step(np.array([0.02, 0.0, 0.03, 0.0]))
            out.append(est.update(obs, env.specific_force))
            truth.append(obs[-3:].astype(float))
            if term or trunc:
                break
        return np.array(out), np.array(truth)

    rough, truth = run(0.0)
    again, _ = run(0.0)
    assert np.array_equal(rough, again)
    smooth, _ = run(0.2)
    assert np.linalg.norm(smooth[20:] - truth[20:], axis=1).mean() < np.linalg.norm(rough[20:] - truth[20:], axis=1).mean()


def test_milestone_22_builds_350_distinct_cells():
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    import drag_accel as m22

    policies = {g: [(f"{g}_{i}", "unused.zip") for i in range(10)] for g in m22.GROUPS}
    jobs = m22.jobs_for(policies)
    assert len(jobs) == 350 and len(set(jobs)) == 350
    assert sum(1 for g, *_ in jobs if g == m22.HISTORY) == 50
    assert all(m22.CELL_SPEC[c][0]["motor_lag"] == 0.07 for c in m22.ALL_CELLS)

