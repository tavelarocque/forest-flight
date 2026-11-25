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


def test_training_fault_family_is_blocks_or_scattered_beams_on_about_half_the_flights():
    env = ForestFlightEnv(density=0.0, fault="random")
    angles = np.asarray(env.params.beam_angles)
    fan = np.abs(angles[: env.params.n_beams]) <= 60
    counts, blocks = [], 0
    for seed in range(400):
        env.reset(options={"forest_seed": seed})
        dead = env._dead
        assert not dead[: env.params.n_beams][~fan].any() and not dead[env.params.n_beams :].any()
        counts.append(int(dead.sum()))
        if dead.any():
            order = np.argsort(angles[: env.params.n_beams])
            idx = np.flatnonzero(dead[: env.params.n_beams][order])
            blocks += int(idx[-1] - idx[0] + 1 == len(idx))
    counts = np.array(counts)
    faulted = counts[counts > 0]
    assert 0.4 < len(faulted) / len(counts) < 0.6
    assert faulted.min() >= 2 and faulted.max() <= 10
    assert 0.4 < blocks / len(faulted) < 0.75  # half are blocks, and a few scattered draws happen to be contiguous
    env.reset(options={"forest_seed": 7})
    first = env._dead.copy()
    env.reset(options={"forest_seed": 7})
    assert np.array_equal(first, env._dead)  # one forest seed is still one exact episode


def test_training_faults_can_be_switched_off_by_probability():
    env = ForestFlightEnv(density=0.0, fault="random", fault_prob=0.0)
    for seed in range(30):
        env.reset(options={"forest_seed": seed})
        assert not env._dead.any()


def test_blocked_beams_report_a_close_obstacle_that_is_not_there():
    env = ForestFlightEnv(density=0.0, fault="blocked_left5")
    env.reset(options={"forest_seed": 1})
    left5 = np.zeros(env.params.n_ranges, dtype=bool)
    left5[[env.params.beam_angles.index(a) for a in (36, 42, 48, 54, 60)]] = True
    assert np.array_equal(env._blocked, left5)
    for _ in range(5):
        env.step(np.zeros(4))
        ranges = env.sense()
        assert np.all(ranges[left5] == 0.2)
        assert np.all(ranges[~left5] > 0.2)


def test_frozen_beams_work_for_a_second_and_then_repeat_themselves():
    env = ForestFlightEnv(density=0.4, fault="frozen_centre5")
    clean = ForestFlightEnv(density=0.4)
    env.reset(options={"forest_seed": 5})
    clean.reset(options={"forest_seed": 5})
    centre = np.zeros(env.params.n_ranges, dtype=bool)
    centre[[env.params.beam_angles.index(a) for a in (-12, -6, 0, 6, 12)]] = True
    held = None
    for step in range(1, 90):
        action = np.array([0.0, 0.0, 0.05 if step <= 10 else 0.0, 0.0])  # tip forward and drift, so the view changes
        obs, _, done_a, _, _ = env.step(action)
        clean_obs, _, done_b, _, _ = clean.step(action)
        if done_a or done_b:
            break
        if step < 50:
            assert np.array_equal(obs, clean_obs)  # no fault yet
        else:
            now = env.sense()[centre]
            held = now if held is None else held
            assert np.array_equal(now, held)
    assert held is not None
    assert not np.array_equal(env.sim.ranges[centre], held)  # the world moved on, the beams did not


def test_right_half_fault_is_the_mirror_of_left_half():
    left, right = ForestFlightEnv(density=0.0, fault="left_half"), ForestFlightEnv(density=0.0, fault="right_half")
    left.reset(options={"forest_seed": 1})
    right.reset(options={"forest_seed": 1})
    angles = np.asarray(left.params.beam_angles)
    dead_left = sorted(angles[np.flatnonzero(left._dead[: len(angles)])])
    dead_right = sorted(-angles[np.flatnonzero(right._dead[: len(angles)])])
    assert len(dead_left) == 10 and dead_left == dead_right
    assert not (left._dead & right._dead).any()


def test_blocked_right_is_the_mirror_of_blocked_left():
    left, right = ForestFlightEnv(density=0.0, fault="blocked_left5"), ForestFlightEnv(density=0.0, fault="blocked_right5")
    left.reset(options={"forest_seed": 1})
    right.reset(options={"forest_seed": 1})
    angles = np.asarray(left.params.beam_angles)
    blocked_left = sorted(angles[np.flatnonzero(left._blocked[: len(angles)])])
    blocked_right = sorted(-angles[np.flatnonzero(right._blocked[: len(angles)])])
    assert blocked_left == [36, 42, 48, 54, 60] and blocked_left == blocked_right
    assert not right._dead.any() and not right._frozen.any()
    right.step(np.zeros(4))
    ranges = right.sense()
    assert np.all(ranges[right._blocked] == 0.2) and np.all(ranges[~right._blocked] > 0.2)


def test_both_edges_can_be_blocked_at_once():
    env = ForestFlightEnv(density=0.0, fault="blocked_both5")
    env.reset(options={"forest_seed": 1})
    angles = np.asarray(env.params.beam_angles)
    assert sorted(angles[np.flatnonzero(env._blocked[: len(angles)])]) == [-60, -54, -48, -42, -36, 36, 42, 48, 54, 60]
    env.step(np.zeros(4))
    assert np.all(env.sense()[env._blocked] == 0.2)


def test_training_family_of_blocked_beams_is_one_edge_block_on_about_half_the_flights():
    env = ForestFlightEnv(density=0.0, fault="blocked_edge")
    angles = np.asarray(env.params.beam_angles)
    fan = sorted(a for a in angles if abs(a) <= 60)
    widths, sides, readings, faulty = set(), set(), [], 0
    for seed in range(300):
        env.reset(options={"forest_seed": seed})
        assert not env._dead.any() and not env._frozen.any()
        blocked = sorted(angles[np.flatnonzero(env._blocked[: len(angles)])])
        if not blocked:
            continue
        faulty += 1
        assert blocked == fan[: len(blocked)] or blocked == fan[-len(blocked):]  # one unbroken block at an edge
        widths.add(len(blocked))
        sides.add("right" if blocked[0] == fan[0] else "left")
        readings.append(env._blocked_reading)
        env.step(np.zeros(4))
        first = env.sense()[env._blocked]
        env.step(np.zeros(4))
        assert np.all(first == env._blocked_reading) and np.array_equal(first, env.sense()[env._blocked])
    assert 120 <= faulty <= 180
    assert widths == {3, 4, 5, 6, 7} and sides == {"left", "right"}
    assert 0.1 <= min(readings) < 0.13 and 0.27 < max(readings) <= 0.3
    env.reset(options={"forest_seed": 7})
    again = (env._blocked.copy(), env._blocked_reading)
    env.reset(options={"forest_seed": 7})
    assert np.array_equal(again[0], env._blocked) and again[1] == env._blocked_reading  # fixed per forest


def test_other_faults_keep_the_standard_blocked_reading():
    env = ForestFlightEnv(density=0.0, fault="blocked_left5")
    env.reset(options={"forest_seed": 3})
    assert env._blocked_reading == 0.2
