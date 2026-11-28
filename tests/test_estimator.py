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
