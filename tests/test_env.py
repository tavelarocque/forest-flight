import numpy as np
from gymnasium.utils.env_checker import check_env

from forest_flight.env import EVAL_SEED_START, MAX_RATES, R_CRASH, R_SUCCESS, ForestFlightEnv
from forest_flight.evaluate import evaluate
from forest_flight.pilots import BlindPilot, GapPilot


def test_passes_gymnasium_checker():
    check_env(ForestFlightEnv(density=0.15), skip_render_check=True)


def test_same_forest_seed_gives_the_same_episode():
    a, b = ForestFlightEnv(density=0.15), ForestFlightEnv(density=0.15)
    obs_a, _ = a.reset(seed=1, options={"forest_seed": 42})
    obs_b, _ = b.reset(seed=2, options={"forest_seed": 42})
    assert a.sim.trees == b.sim.trees and len(a.sim.trees) > 0
    assert np.array_equal(a.goal, b.goal)
    assert np.array_equal(obs_a, obs_b)


def test_training_never_draws_a_held_out_forest():
    env = ForestFlightEnv(density=0.15)
    env.reset(seed=0)
    for _ in range(50):
        _, info = env.reset()
        assert info["forest_seed"] < EVAL_SEED_START


def test_fast_inner_loop_matches_rate_controller():
    """The plain-float loop in the env must agree with the reference RateController."""
    rng = np.random.default_rng(0)
    actions = rng.uniform(-0.3, 0.3, size=(40, 4))
    fast, ref = ForestFlightEnv(), ForestFlightEnv()
    fast.reset(options={"forest_seed": 5})
    ref.reset(options={"forest_seed": 5})
    for action in actions:
        fast.step(action)
        thrust = ref._weight * (1.0 + action[0])
        rates = action[1:] * MAX_RATES
        ref.step_pilot(lambda sim: ref._rate_ctrl(thrust, rates, sim.omega))
    assert np.allclose(fast.sim.data.qpos, ref.sim.data.qpos, atol=1e-9)
    assert np.allclose(fast.sim.data.qvel, ref.sim.data.qvel, atol=1e-9)


def test_zero_action_hovers():
    env = ForestFlightEnv()
    env.reset(options={"forest_seed": 0})
    for _ in range(50):  # one second
        _, _, terminated, truncated, _ = env.step(np.zeros(4))
        assert not terminated and not truncated
    assert abs(env.sim.pos[2] - 1.0) < 0.01


def test_cutting_thrust_ends_the_episode_with_a_penalty():
    env = ForestFlightEnv()
    env.reset(options={"forest_seed": 0})
    for _ in range(200):
        _, reward, terminated, _, info = env.step(np.array([-1.0, 0.0, 0.0, 0.0]))
        if terminated:
            break
    assert terminated and not info["is_success"]
    assert info["crashed"] or info["out_of_bounds"]
    assert reward < R_CRASH / 2


def test_reaching_the_goal_ends_the_episode_with_a_bonus():
    env = ForestFlightEnv()
    env.reset(options={"forest_seed": 0})
    env.sim.reset(pos=env.goal - np.array([0.2, 0.0, 0.0]))
    env._prev_dist = 0.2
    _, reward, terminated, _, info = env.step(np.zeros(4))
    assert terminated and info["is_success"]
    assert reward > R_SUCCESS / 2


def test_episode_times_out():
    env = ForestFlightEnv(max_seconds=0.5)
    env.reset(options={"forest_seed": 0})
    truncated = False
    for _ in range(25):
        _, _, terminated, truncated, _ = env.step(np.zeros(4))
        assert not terminated
    assert truncated


def test_sensor_noise_and_dropout_stay_in_range():
    env = ForestFlightEnv(density=0.15, range_noise=0.2, range_dropout=0.5)
    obs, _ = env.reset(seed=0, options={"forest_seed": 3})
    beams = slice(13, 13 + env.params.n_ranges)
    assert obs[beams].min() >= 0.0 and obs[beams].max() <= 1.0
    clean = ForestFlightEnv(density=0.15)
    clean_obs, _ = clean.reset(seed=0, options={"forest_seed": 3})
    assert not np.array_equal(obs[beams], clean_obs[beams])


def test_blind_pilot_crosses_an_empty_field():
    env = ForestFlightEnv(density=0.0)
    results = evaluate(env, episodes=5, pilot=BlindPilot(env))
    assert results.success == 1.0


def test_density_range_is_sampled_per_episode():
    env = ForestFlightEnv(density=(0.0, 0.2))
    seen = set()
    for k in range(6):
        _, _ = env.reset(options={"forest_seed": k})
        assert 0.0 <= env.density <= 0.2
        seen.add(round(env.density, 6))
    assert len(seen) > 3


def test_speeding_and_flying_sideways_cost_reward():
    def one_step_reward(vel, yaw):
        env = ForestFlightEnv()
        env.reset(options={"forest_seed": 0})
        env.sim.reset(pos=(2.0, 0.0, 1.0), vel=vel, yaw=yaw)
        env._prev_dist = float(np.linalg.norm(env.goal - env.sim.pos))
        return env.step(np.zeros(4))[1], env

    nose_first, env = one_step_reward((2.0, 0.0, 0.0), 0.0)
    sideways, _ = one_step_reward((2.0, 0.0, 0.0), np.pi / 2)
    assert sideways < nose_first
    fast, _ = one_step_reward((6.0, 0.0, 0.0), 0.0)
    progress_gain = 4.0 / 50  # the extra distance closed in one step at +4 m/s
    assert fast < nose_first + progress_gain


def test_gap_pilot_crosses_an_empty_field():
    env = ForestFlightEnv(density=0.0)
    assert evaluate(env, episodes=3, pilot=GapPilot(env)).success == 1.0


def test_gap_pilot_steers_around_a_tree_that_stops_the_blind_pilot():
    from forest_flight import QuadSim, Tree

    def fly(pilot_cls):
        env = ForestFlightEnv(density=0.0)
        env.reset(options={"forest_seed": 0})
        # one trunk planted squarely on the straight line from start to goal
        mid = env.goal[:2] / 2
        env.sim = QuadSim(env.params, trees=[Tree(x=mid[0], y=mid[1], radius=0.2)], start=(0, 0, 1))
        env.sim.reset(pos=(0, 0, 1))
        pilot = pilot_cls(env)
        while True:
            _, _, terminated, truncated, info = env.step_pilot(pilot)
            if terminated or truncated:
                return info

    assert fly(BlindPilot)["crashed"]
    assert fly(GapPilot)["is_success"]


def test_gap_pilot_ignores_ground_returns_when_tilted():
    """Pitched forward, the forward beams hit the ground. That must not read as a wall."""
    env = ForestFlightEnv(density=0.0)
    env.reset(options={"forest_seed": 0})
    pilot = GapPilot(env)
    env.sim.data.qpos[3:7] = (np.cos(0.25), 0.0, np.sin(0.25), 0.0)  # about 29 degrees nose down
    import mujoco
    mujoco.mj_forward(env.sim.model, env.sim.data)
    assert env.sim.ranges[env.params.beam_angles.index(0)] < env.params.beam_range  # sees ground
    pilot._plan(env.sim)
    assert pilot._speed == pilot.cruise


def test_dead_beams_read_nothing_for_the_whole_flight():
    env = ForestFlightEnv(density=0.3, fault="centre5")
    env.reset(options={"forest_seed": 3})
    angles = np.asarray(env.params.beam_angles)
    centre = np.abs(angles) <= 12
    assert centre.sum() == 5
    for _ in range(20):
        env.step(np.zeros(4))
        assert np.all(env.sense()[: env.params.n_beams][centre] == env.params.beam_range)


def test_random_fault_is_fixed_per_forest_and_varies_between_forests():
    env = ForestFlightEnv(density=0.1, fault="random5")
    env.reset(options={"forest_seed": 11})
    first = env._dead.copy()
    env.reset(options={"forest_seed": 11})
    assert np.array_equal(first, env._dead) and first.sum() == 5
    env.reset(options={"forest_seed": 12})
    assert not np.array_equal(first, env._dead)
