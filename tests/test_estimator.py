import numpy as np

from forest_flight.env import ForestFlightEnv
from forest_flight.estimator import WindEstimator, _turn


def fly(env, estimator, steps=70, seed=3):
    """Fly a fixed, wobbly set of commands and return the estimate and the truth at every step."""
    obs, _ = env.reset(seed=seed, options={"forest_seed": seed})
    estimator.reset(seed)
    estimator.update(obs)
    rng = np.random.default_rng(seed)
    got, truth = [], []
    for _ in range(steps):
        action = np.array([0.02, 0.0, 0.04, 0.0]) + rng.uniform(-0.08, 0.08, 4)
        obs, _, terminated, truncated, _ = env.step(action.astype(np.float32))
        got.append(estimator.update(obs))
        truth.append(obs[-3:].astype(float))
        if terminated or truncated:
            break
    return np.array(got), np.array(truth)


def test_the_estimate_matches_the_wind_the_simulator_applied():
    env = ForestFlightEnv(density=0.0, motor_lag=0.07, wind=0.15, action_history=8, wind_shown=True)
    got, truth = fly(env, WindEstimator())
    error = np.linalg.norm(got - truth, axis=1)[10:]
    assert np.linalg.norm(truth, axis=1).mean() > 0.1  # there is a real wind to find
    assert error.mean() < 0.004 and error.max() < 0.02


def test_calm_air_gives_no_wind_and_a_wrong_motor_model_barely_matters():
    calm = ForestFlightEnv(density=0.0, motor_lag=0.07, action_history=8, wind_shown=True)
    got, _ = fly(calm, WindEstimator())
    assert np.abs(got[10:]).max() < 0.01
    windy = ForestFlightEnv(density=0.0, motor_lag=0.11, wind=0.1, action_history=8, wind_shown=True)
    got, truth = fly(windy, WindEstimator(motor_lag=0.07))  # the estimator believes 70 ms, the motors have 110
    assert np.linalg.norm(got - truth, axis=1)[10:].mean() < 0.01


def test_velocity_error_is_repeatable_and_smoothing_tames_it():
    env = ForestFlightEnv(density=0.0, motor_lag=0.07, wind=0.1, action_history=8, wind_shown=True)
    rough, truth = fly(env, WindEstimator(velocity_noise=0.02))
    again, _ = fly(env, WindEstimator(velocity_noise=0.02))
    assert np.array_equal(rough, again)  # the same flight seed gives the same errors
    smooth, _ = fly(env, WindEstimator(velocity_noise=0.02, smoothing=0.2))
    err = lambda got: np.linalg.norm(got - truth, axis=1)[25:].mean()  # noqa: E731
    assert err(smooth) < 0.3 * err(rough)


def test_turning_a_vector_is_a_rotation():
    v = np.array([1.0, 2.0, 3.0])
    quarter = _turn(v, np.array([0.0, 0.0, np.pi / 2]))
    assert np.allclose(quarter, [-2.0, 1.0, 3.0])
    assert np.isclose(np.linalg.norm(_turn(v, np.array([0.3, -0.2, 0.5]))), np.linalg.norm(v))
    assert np.array_equal(_turn(v, np.zeros(3)), v)


def test_the_run_is_400_cells_and_only_told_policies_get_an_estimate():
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    import estimate_wind as m19

    policies = {group: [(f"{group}_{seed}", "unused.zip") for seed in seeds] for group, seeds in m19.M18_SEEDS.items()}
    jobs = m19.jobs_for(policies)
    assert len(jobs) == 400 and len(set(jobs)) == 400
    assert {mode for group, _, _, mode, _ in jobs if group == m19.TOLD} == set(m19.ESTIMATORS)
    assert {mode for group, _, _, mode, _ in jobs if group != m19.TOLD} == {m19.PLAIN}
    assert all(m19.CELLS[cell]["motor_lag"] == 0.07 for cell in m19.CELLS if "110" not in cell)


def test_the_environment_can_show_its_own_wind_estimate_and_blank_it():
    import pytest
    from forest_flight.env import ForestFlightEnv
    from forest_flight.estimator import WindEstimator

    kw = {"density": 0.3, "wind": 0.12, "motor_lag": 0.07, "action_history": 8, "velocity_history": 8, "wind_shown": True}
    truth = ForestFlightEnv(**kw)
    shown = ForestFlightEnv(**kw, wind_source="estimate", estimate_noise=0.02, estimate_smoothing=0.2)
    blank = ForestFlightEnv(**kw, wind_blank=1.0)
    outside = WindEstimator(motor_lag=0.07, smoothing=0.2, velocity_noise=0.02)
    outside.reset(41)
    rng = np.random.default_rng(3)
    o_truth, _ = truth.reset(seed=41, options={"forest_seed": 41})
    o_shown, _ = shown.reset(seed=41, options={"forest_seed": 41})
    o_blank, _ = blank.reset(seed=41, options={"forest_seed": 41})
    for _ in range(60):
        assert np.array_equal(o_truth[:-3], o_shown[:-3]) and np.array_equal(o_truth[:-3], o_blank[:-3])
        assert np.allclose(o_shown[-3:], outside.update(o_truth).astype(np.float32))  # the estimate, worked out alongside
        assert not o_blank[-3:].any()
        act = np.array([0.02, 0.0, 0.03, 0.0]) + rng.uniform(-0.05, 0.05, 4)
        o_truth, *_ = truth.step(act)
        o_shown, *_ = shown.step(act)
        o_blank, *end = blank.step(act)
        if end[1] or end[2]:
            break
    with pytest.raises(AssertionError):
        ForestFlightEnv(wind_blank=0.5)  # these change the wind input, so they need one
    with pytest.raises(AssertionError):
        ForestFlightEnv(wind_shown=True, estimate_noise=0.02)  # noise only means something for an estimate


def test_each_flight_draws_its_own_estimate_error_and_blanking_from_the_forest():
    from forest_flight.env import ForestFlightEnv

    env = ForestFlightEnv(wind=0.1, wind_shown=True, wind_source="estimate", estimate_noise=(0.0, 0.05), wind_blank=0.2)
    noise, blanked = [], []
    for forest in range(400):
        env.reset(seed=forest, options={"forest_seed": forest})
        noise.append(env._estimator.velocity_noise)
        blanked.append(env._blank_now)
    env.reset(seed=7, options={"forest_seed": 7})
    assert env._estimator.velocity_noise == noise[7] and env._blank_now == blanked[7]  # repeatable
    assert 0.0 <= min(noise) and max(noise) <= 0.05 and np.std(noise) > 0.01
    assert 0.15 < np.mean(blanked) < 0.25


def test_milestone_20_flies_each_group_with_the_input_it_can_use():
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    import both_inputs as m20

    assert sum(len(m20.CELLS_FOR[a]) * n for a, n in ((m20.ORDINARY, 20), (m20.HISTORY, 10), (m20.TOLD, 10), (m20.BOTH_TRUTH, 10), (m20.BOTH_EST, 10))) == 420
    for arm in (m20.ORDINARY, m20.HISTORY):
        for cell in m20.CELLS_FOR[arm]:
            kw = m20.env_kwargs(arm, cell)
            assert not kw.get("wind_shown") and "wind_source" not in kw and "wind_blank" not in kw
        assert not set(m20.CELLS_FOR[arm]) & set(m20.INPUT_ONLY)
    for arm in m20.WIND_INPUT:
        assert m20.env_kwargs(arm, m20.CALM)["estimate_noise"] == 0.02
        assert m20.env_kwargs(arm, m20.W20_EST5)["estimate_noise"] == 0.05
        assert m20.env_kwargs(arm, m20.W20_BLANK)["wind_blank"] == 1.0 and m20.env_kwargs(arm, m20.W20_BLANK)["wind"] == 0.20
        assert "wind_source" not in m20.env_kwargs(arm, m20.W20_TRUTH)
        assert m20.env_kwargs(arm, m20.V_DENSE)["wind_source"] == "estimate"  # snapshots are chosen with the input a vehicle has
    assert m20.env_kwargs(m20.BOTH_EST, m20.LAG110)["motor_lag"] == 0.11
