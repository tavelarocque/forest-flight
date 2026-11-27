"""The five ways the simulator can be made less kind each do what they say, and nothing else."""
import numpy as np

from forest_flight.env import ForestFlightEnv

HOVER = np.zeros(4)


def fly(env, steps, action=HOVER, seed=3):
    env.reset(seed=seed, options={"forest_seed": seed})
    for _ in range(steps):
        env.step(action)
    return env


def test_motor_lag_follows_a_first_order_response():
    env = ForestFlightEnv(density=0.0, motor_lag=0.05)
    env.reset(seed=1, options={"forest_seed": 1})
    start = env._motor[0]
    env.step(np.array([0.5, 0.0, 0.0, 0.0]))  # ask for 1.5 times the weight, for one control step of 20 ms
    target = 1.5 * env._weight / 4
    reached = (env._motor[0] - start) / (target - start)
    assert abs(reached - (1 - np.exp(-0.02 / 0.05))) < 0.02  # 33% of the way after 0.4 time constants
    for _ in range(9):
        env.step(np.array([0.5, 0.0, 0.0, 0.0]))
    assert (env._motor[0] - start) / (target - start) > 0.97  # settled after four time constants
    assert ForestFlightEnv(density=0.0)._lag_alpha == 0.0


def test_motor_lag_slows_the_climb():
    up = np.array([0.5, 0.0, 0.0, 0.0])
    crisp = fly(ForestFlightEnv(density=0.0), 5, up).sim.vel[2]
    lagged = fly(ForestFlightEnv(density=0.0, motor_lag=0.08), 5, up).sim.vel[2]
    assert 0.0 < lagged < 0.8 * crisp


def test_held_range_readings_refresh_only_every_few_steps():
    env = ForestFlightEnv(density=0.5, range_hold=3)
    env.reset(seed=4, options={"forest_seed": 4})
    forward = np.array([0.05, 0.0, 0.3, 0.0])
    readings = []
    for _ in range(9):
        env.step(forward)
        readings.append(env.sense().copy())
    # after steps 1 and 2 the sensor still shows what it saw at step 0, and so on in blocks of three
    assert np.array_equal(readings[0], readings[1])
    assert np.array_equal(readings[2], readings[3]) and np.array_equal(readings[3], readings[4])
    assert not np.array_equal(readings[1], readings[2])
    assert not np.array_equal(readings[4], readings[5])
    env.step(forward)  # one step past a refresh
    assert not np.array_equal(env.sim.ranges, env.sense())  # the world has moved on, the reading has not


def test_range_limit_turns_far_targets_into_nothing():
    env = ForestFlightEnv(density=0.5, range_limit=2.0)
    env.reset(seed=4, options={"forest_seed": 4})
    truth, seen = env.sim.ranges, env.sense()
    far = truth > 2.0
    assert far.any() and (~far).any()
    assert np.all(seen[far] == env.params.beam_range) and np.array_equal(seen[~far], truth[~far])


def test_wind_pushes_the_vehicle_and_is_fixed_by_the_forest():
    calm = fly(ForestFlightEnv(density=0.0), 50).sim.pos
    windy = fly(ForestFlightEnv(density=0.0, wind=0.1), 50).sim.pos
    again = fly(ForestFlightEnv(density=0.0, wind=0.1), 50).sim.pos
    other = fly(ForestFlightEnv(density=0.0, wind=0.1), 50, seed=8).sim.pos
    drift = np.linalg.norm(windy[:2] - calm[:2])
    assert 0.2 < drift < 1.5  # a tenth of the weight for one second moves it about half a metre
    assert np.array_equal(windy, again)
    assert np.linalg.norm(other[:2] - windy[:2]) > 0.05  # another forest, another wind
    assert abs(windy[2] - calm[2]) < 0.02  # the wind is horizontal


def test_wind_stops_when_it_is_switched_off_again():
    env = ForestFlightEnv(density=0.0, wind=0.2)
    fly(env, 10)
    env.wind = 0.0
    env.reset(seed=3, options={"forest_seed": 3})
    assert not env.sim.data.xfrc_applied.any()


def test_a_heavier_vehicle_sinks_under_hover_thrust():
    level = fly(ForestFlightEnv(density=0.0), 25).sim.vel[2]
    heavy = fly(ForestFlightEnv(density=0.0, mass_error=0.2), 25).sim.vel[2]
    expected = -9.81 * (1 - 1 / 1.2) * 0.5  # half a second of the missing sixth of the thrust
    assert abs(level) < 0.02
    assert abs(heavy - expected) < 0.08


def test_realism_options_do_not_change_the_forest_or_the_start():
    plain, harsh = ForestFlightEnv(density=0.5), ForestFlightEnv(density=0.5, motor_lag=0.04, range_hold=3, wind=0.1, mass_error=0.1)
    plain.reset(seed=6, options={"forest_seed": 6})
    harsh.reset(seed=6, options={"forest_seed": 6})
    assert plain.sim.trees == harsh.sim.trees and np.array_equal(plain.goal, harsh.goal)
    assert np.array_equal(plain.sim.pos, harsh.sim.pos)


def test_a_motor_lag_range_draws_one_value_per_forest_and_changes_nothing_else():
    env, plain = ForestFlightEnv(density=0.5, motor_lag=(0.03, 0.09)), ForestFlightEnv(density=0.5)
    lags = []
    for seed in range(60):
        env.reset(seed=seed, options={"forest_seed": seed})
        lags.append(env.motor_lag)
        assert abs(env._lag_alpha - env.params.timestep / env.motor_lag) < 1e-15
    assert 0.03 <= min(lags) < 0.035 and 0.085 < max(lags) <= 0.09 and len(set(lags)) == 60
    env.reset(seed=7, options={"forest_seed": 7})
    plain.reset(seed=7, options={"forest_seed": 7})
    assert env.motor_lag == lags[7]  # the same forest always has the same lag
    assert env.sim.trees == plain.sim.trees and np.array_equal(env.goal, plain.goal)
    assert not env._blocked.any() and env.density == plain.density


def test_action_history_shows_the_policy_its_last_commands_newest_first():
    env = ForestFlightEnv(density=0.0, action_history=3)
    short = ForestFlightEnv(density=0.0)
    obs, _ = env.reset(seed=1, options={"forest_seed": 1})
    first, _ = short.reset(seed=1, options={"forest_seed": 1})
    assert obs.shape == (first.shape[0] + 8,) and env.observation_space.shape == obs.shape
    assert not obs[-12:].any()  # nothing has been commanded yet
    a, b, c, d = (np.array([0.1 * k, 0.01 * k, -0.02 * k, 0.03 * k]) for k in (1, 2, 3, 4))
    for act in (a, b, c):
        obs = env.step(act)[0]
        first = short.step(act)[0]
    assert np.allclose(obs[-12:], np.concatenate([c, b, a]))
    assert np.array_equal(obs[:-8], first)  # everything else, and the newest command, is what the short version sees
    obs = env.step(d)[0]
    assert np.allclose(obs[-12:], np.concatenate([d, c, b]))  # the oldest has dropped off
    obs, _ = env.reset(seed=2, options={"forest_seed": 2})
    assert not obs[-12:].any()  # a new flight starts with an empty history


def test_a_wind_range_draws_one_strength_per_forest_and_calm_flights_stay_calm():
    env = ForestFlightEnv(density=0.0, wind=(0.0, 0.15))
    strengths = []
    for seed in range(60):
        env.reset(seed=seed, options={"forest_seed": seed})
        strengths.append(env.wind)
        assert abs(np.linalg.norm(env._wind_mean) - env.wind * env._weight) < 1e-12
    assert 0.0 <= min(strengths) < 0.01 and 0.14 < max(strengths) <= 0.15 and len(set(strengths)) == 60
    env.reset(seed=7, options={"forest_seed": 7})
    assert env.wind == strengths[7]  # the same forest always has the same wind
    fixed = ForestFlightEnv(density=0.0, wind=strengths[7])
    a = fly(env, 40, seed=7).sim.pos
    b = fly(fixed, 40, seed=7).sim.pos
    assert np.array_equal(a, b)  # a drawn strength behaves exactly like the same strength set by hand


def test_a_velocity_history_holds_the_velocities_before_this_step_and_changes_nothing_else():
    kw = dict(density=0.3, motor_lag=0.07, wind=0.1, action_history=8)
    plain, more = ForestFlightEnv(**kw), ForestFlightEnv(**kw, velocity_history=4)
    a, _ = plain.reset(seed=5, options={"forest_seed": 5})
    b, _ = more.reset(seed=5, options={"forest_seed": 5})
    n = len(a)
    assert len(b) == n + 9 and np.array_equal(b[:n], a) and not b[n:].any()  # starts at rest
    seen = []
    rng = np.random.default_rng(0)
    for _ in range(25):
        seen.append(b[:3].copy())
        action = rng.uniform(-0.3, 0.3, 4).astype(np.float32)
        (a, ra, *_), (b, rb, *_) = plain.step(action), more.step(action)
        assert np.array_equal(b[:n], a) and ra == rb  # the flight itself is untouched
        past = b[n:].reshape(3, 3)
        for j in range(min(3, len(seen))):
            assert np.array_equal(past[j], seen[-1 - j])  # newest first


def test_shown_wind_is_the_force_applied_and_is_zero_in_calm_air():
    env = ForestFlightEnv(density=0.0, wind=0.1, wind_shown=True)
    obs, _ = env.reset(seed=3, options={"forest_seed": 3})
    assert abs(np.linalg.norm(obs[-3:]) - 0.1) < 1e-6  # the steady part, before any gust
    for _ in range(20):
        obs, *_ = env.step(np.zeros(4, dtype=np.float32))
        force = np.append(env._wind_mean + env._gust, 0.0)
        assert np.allclose(obs[-3:], env.sim.rot.T @ force / env._weight, atol=1e-6)
    calm = ForestFlightEnv(density=0.0, wind_shown=True)
    obs, _ = calm.reset(seed=3, options={"forest_seed": 3})
    assert not obs[-3:].any()
