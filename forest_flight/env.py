"""Gymnasium environment: fly from the start to a goal through a random forest.

One episode:
    reset  -> a new forest is generated, the vehicle starts hovering at the origin
    step   -> the policy sends [thrust, roll rate, pitch rate, yaw rate], 50 times a second
    ends   -> on reaching the goal, on a crash, on leaving the flight volume, or on timeout

Everything the policy observes is something a small real drone could measure on board
(its own velocity, tilt and spin, the range beams) plus the direction to the goal.
"""
from __future__ import annotations

from typing import Any, Callable

import gymnasium as gym
import mujoco
import numpy as np

from .controller import RateController
from .estimator import WindEstimator
from .forest import generate_forest
from .model import GRAVITY, QuadParams
from .sim import QuadSim

# Forest seeds below this are for training. Seeds at or above it are held out for
# evaluation, so a reported success rate is always on forests the policy never saw.
EVAL_SEED_START = 1_000_000

START = np.array([0.0, 0.0, 1.0])
MAX_RATES = np.array([6.0, 6.0, 3.0])  # rad/s commanded at action = 1: roll, pitch, yaw
SUCCESS_RADIUS = 0.4  # m
Y_LIMIT = 4.5  # m, flight volume half-width
Z_LIMITS = (0.1, 2.6)  # m, floor and ceiling (trees are 3 m, so no flying over them)

FAULTS = (None, "centre5", "left_half", "right_half", "random5", "random", "frozen_centre5", "blocked_left5",
          "blocked_right5", "blocked_both5", "blocked_edge", "mixed_dead_blocked")
FROZEN_ONSET = 1.0  # s into the flight at which a "frozen" fault begins
BLOCKED_READING = 0.2  # m reported by a "blocked" beam, whatever is really there
GUST_SECONDS = 1.0  # how quickly a gust fades
ESTIMATOR_LAG = 0.07  # s, the motor lag the wind estimator assumes: the figure published for the real vehicle

R_PROGRESS = 1.0  # per metre of distance closed
R_SUCCESS = 5.0
R_CRASH = -10.0
R_SPEED = -0.05  # times squared speed above the limit, per step
R_LOOK = -0.03  # per step when flying fully sideways or backward, 0 when nose-first
R_SMOOTH = -0.01  # times squared change in action
R_RATE = -0.002  # times squared rate command
R_NEAR = -0.1  # per step at zero clearance, fading to 0 at NEAR_DIST
NEAR_DIST = 0.5  # m


class ForestFlightEnv(gym.Env):
    metadata = {"render_modes": []}

    def __init__(
        self,
        density: float | tuple[float, float] = 0.0,
        goal_distance: float = 10.0,
        max_seconds: float = 15.0,
        speed_limit: float = 2.5,
        control_hz: int = 50,
        range_noise: float = 0.0,
        range_dropout: float = 0.0,
        fault: str | None = None,
        fault_prob: float = 0.5,
        motor_lag: float | tuple[float, float] = 0.0,
        action_history: int = 1,
        velocity_history: int = 1,
        range_history: int = 1,
        range_history_stride: int = 1,
        wind_shown: bool = False,
        wind_source: str = "truth",
        estimate_noise: float | tuple[float, float] = 0.0,
        estimate_smoothing: float = 0.2,
        wind_blank: float = 0.0,
        range_hold: int = 1,
        range_limit: float | None = None,
        wind: float | tuple[float, float] = 0.0,
        drag: float = 0.0,
        velocity_noise: float = 0.0,
        velocity_bias: float = 0.0,
        velocity_drift_rate: float = 0.0,
        velocity_scale_error: float = 0.0,
        velocity_dropout_time: float | None = None,
        velocity_dropout_duration: float = 0.5,
        velocity_dropout_mode: str = "freeze",
        mass_error: float = 0.0,
        beam_health: bool = False,
        params: QuadParams = QuadParams(),
    ):
        """density: trees per square metre (0 is an empty field). A (low, high) pair
            draws a new density uniformly from that range every episode.
        speed_limit: m/s. Going faster is penalised, because the beams only reach 4 m.
        range_noise: standard deviation of noise added to each range reading, m.
        range_dropout: probability that a beam returns nothing on a given step.
        fault: beams that are dead for the whole flight and read "nothing there":
            "centre5"   the five beams nearest the nose (within 12 degrees)
            "left_half" every fan beam to the left of the nose
            "right_half" every fan beam right of centre dead (the mirror of "left_half")
            "random5"   five fan beams chosen at random each flight
            "random"    for training: with probability fault_prob the flight has 2 to 10
                        dead fan beams, either one contiguous block or scattered
          Two faults of a different kind, used only for testing:
            "frozen_centre5"  the five centre beams work for the first second, then keep
                              repeating whatever they read at that moment
            "blocked_left5"   the five leftmost fan beams always read 0.2 m
            "blocked_right5"  the five rightmost fan beams always read 0.2 m (the mirror)
            "blocked_both5"   both of those at once
          And one family of blocked beams for training:
            "blocked_edge"    with probability fault_prob the flight has 3 to 7 beams at the
                              left or the right edge of the fan stuck on one reading
                              between 0.1 and 0.3 m
        Five ways the simulator can be made less kind. All are off by default, and with
        the defaults a flight is exactly what it was before they existed:
        motor_lag: time constant in seconds of a first-order lag between the thrust a
            rotor is asked for and the thrust it gives. A (low, high) pair draws a new
            value for every flight, which is how a policy is trained to cope with it.
        action_history: how many of its own past commands the policy is shown. The
            default of 1 is the last command only, as it always was.
        velocity_history: how many of its own velocities the policy is shown, the
            current one and the ones from the control steps before it. The default of 1
            is the current velocity only, as it always was. Each is in the frame the
            vehicle had at that step, which is what an on-board estimator would give.
        wind_shown: also show the policy the wind force acting on it, in its own frame,
            as a fraction of weight. No real vehicle has this. It is for measuring how
            much a policy could gain from knowing the wind exactly.
        Three options change what that wind input holds. They need wind_shown:
        wind_source: "truth" (the default) or "estimate". An estimate is worked out
            from the policy's own observation by forest_flight/estimator.py, which
            assumes 70 ms of motor lag, and never reads the true wind.
        estimate_noise: m/s. An independent error on every velocity reading the
            estimator works from (the policy's own velocity input stays exact). A
            (low, high) pair draws a new size for every flight.
        estimate_smoothing: seconds of smoothing in the estimator.
        wind_blank: probability that the wind input reads zero for a whole flight, as
            if the estimator had failed. 1 blanks every flight.
        range_hold: the range sensor refreshes once every this many control steps and
            repeats its last reading in between. 3 is about 17 readings a second.
        range_limit: metres. A beam whose target is farther than this returns nothing.
        wind: a steady horizontal force, as a fraction of the vehicle's weight, in a
            direction drawn per forest, plus gusts with half that size. A (low, high)
            pair draws a new strength for every flight.
        mass_error: the vehicle is this fraction heavier than the controller believes.
        """
        super().__init__()
        self.params = params
        self.density_range = (
            (float(density), float(density)) if np.isscalar(density) else tuple(density)
        )
        self.density = self.density_range[0]
        self.speed_limit = speed_limit
        self.goal_distance = goal_distance
        self.range_noise = range_noise
        self.range_dropout = range_dropout
        assert fault in FAULTS, f"unknown fault {fault!r}"
        self.fault = fault
        self.fault_prob = fault_prob
        self._lag_range = tuple(float(x) for x in motor_lag) if isinstance(motor_lag, (tuple, list)) else None
        if self._lag_range is not None:
            assert len(self._lag_range) == 2 and 0.0 < self._lag_range[0] <= self._lag_range[1]
            motor_lag = self._lag_range[0]
        self._wind_range = tuple(float(x) for x in wind) if isinstance(wind, (tuple, list)) else None
        if self._wind_range is not None:
            assert len(self._wind_range) == 2 and 0.0 <= self._wind_range[0] <= self._wind_range[1]
            wind = self._wind_range[1]
        assert motor_lag >= 0.0 and range_hold >= 1 and wind >= 0.0 and drag >= 0.0 and velocity_noise >= 0.0 and velocity_bias >= 0.0 and velocity_drift_rate >= 0.0 and velocity_dropout_duration >= 0.0 and action_history >= 1 and velocity_history >= 1 and range_history >= 1 and range_history_stride >= 1
        assert velocity_dropout_mode in ("freeze", "zero"), f"unknown velocity_dropout_mode {velocity_dropout_mode!r}"
        self.motor_lag, self.range_hold, self.range_limit = float(motor_lag), int(range_hold), range_limit
        self.wind, self.drag, self.mass_error = float(wind), float(drag), float(mass_error)
        self.velocity_noise, self.velocity_bias = float(velocity_noise), float(velocity_bias)
        self.velocity_drift_rate = float(velocity_drift_rate)
        self.velocity_scale_error = float(velocity_scale_error)
        self.velocity_dropout_time = None if velocity_dropout_time is None else float(velocity_dropout_time)
        self.velocity_dropout_duration = float(velocity_dropout_duration)
        self.velocity_dropout_mode = velocity_dropout_mode
        self._vel_bias = np.zeros(3)
        self._vel_rng = np.random.default_rng(0)
        self._vel_drift = np.zeros(3)
        self._vel_drift_rng = np.random.default_rng(0)
        self._vel_last = np.zeros(3)
        self._vel_frozen: np.ndarray | None = None
        self.action_history = int(action_history)
        self._past = np.zeros((self.action_history, 4))
        self.velocity_history, self.wind_shown = int(velocity_history), bool(wind_shown)
        self.range_history = int(range_history)
        self.range_history_stride = int(range_history_stride)
        self.beam_health = bool(beam_health)
        self._vel_past = np.zeros((self.velocity_history - 1, 3))
        self._range_buf = np.ones(((self.range_history - 1) * self.range_history_stride, params.n_ranges), dtype=np.float32)
        self._range_buf_init = False
        assert wind_source in ("truth", "estimate"), f"unknown wind source {wind_source!r}"
        self._noise_range = (tuple(float(x) for x in estimate_noise) if isinstance(estimate_noise, (tuple, list))
                             else (float(estimate_noise), float(estimate_noise)))
        assert len(self._noise_range) == 2 and 0.0 <= self._noise_range[0] <= self._noise_range[1]
        assert 0.0 <= wind_blank <= 1.0 and estimate_smoothing >= 0.0
        changed = wind_source != "truth" or self._noise_range != (0.0, 0.0) or wind_blank > 0.0
        assert self.wind_shown or not changed, "wind_source, estimate_noise and wind_blank change the wind input, which needs wind_shown"
        assert wind_source == "estimate" or self._noise_range == (0.0, 0.0), "estimate_noise needs wind_source='estimate'"
        self.wind_source, self.wind_blank = wind_source, float(wind_blank)
        self._estimator = (WindEstimator(params=params, motor_lag=ESTIMATOR_LAG, smoothing=estimate_smoothing,
                                         control_step=1.0 / control_hz, n_ranges=params.n_ranges)
                           if self.wind_shown and wind_source == "estimate" else None)
        self._blank_now = False
        self._lag_alpha = params.timestep / self.motor_lag if self.motor_lag > 0.0 else 0.0
        self._motor = [params.hover_thrust] * 4
        self._held: np.ndarray | None = None
        self._wind_mean = np.zeros(2)
        self._gust = np.zeros(2)
        self._wind_rng = np.random.default_rng(0)
        self._dead = np.zeros(params.n_ranges, dtype=bool)
        self._blocked = np.zeros(params.n_ranges, dtype=bool)
        self._blocked_reading = BLOCKED_READING
        self._frozen = np.zeros(params.n_ranges, dtype=bool)
        self._frozen_values: np.ndarray | None = None
        self._frozen_onset = int(round(FROZEN_ONSET * control_hz))
        self.substeps = int(round(1.0 / (control_hz * params.timestep)))
        self.max_steps = int(max_seconds * control_hz)
        self._rate_ctrl = RateController(params)
        self._J = tuple(float(j) for j in params.inertia)
        self._k = tuple(float(j) * self._rate_ctrl.rate_gain for j in params.inertia)
        self._mixer_rows = [tuple(float(v) for v in row) for row in np.linalg.inv(params.mixer())]
        self._weight = params.mass * GRAVITY

        n_obs = 3 + 3 + 3 + 4 + params.n_ranges + 4 * action_history + 3 * (self.velocity_history - 1) + params.n_ranges * (self.range_history - 1) + params.n_ranges * self.beam_health + 3 * self.wind_shown
        self.observation_space = gym.spaces.Box(-np.inf, np.inf, (n_obs,), np.float32)
        self.action_space = gym.spaces.Box(-1.0, 1.0, (4,), np.float32)

        self.sim: QuadSim | None = None
        self.goal = np.zeros(3)
        self.forest_seed = -1
        self._built: tuple[int, float] | None = None
        self._prev_action = np.zeros(4)
        self._prev_dist = 0.0
        self._steps = 0

    # ------------------------------------------------------------------ reset
    def reset(self, *, seed: int | None = None, options: dict[str, Any] | None = None):
        """options may contain "forest_seed" to request one specific forest."""
        super().reset(seed=seed)
        options = options or {}
        self.forest_seed = int(
            options.get("forest_seed", self.np_random.integers(0, EVAL_SEED_START))
        )
        # Start conditions come from the forest seed, so one seed is one exact episode.
        rng = np.random.default_rng(self.forest_seed)
        self.goal = np.array([self.goal_distance, rng.uniform(-2.0, 2.0), rng.uniform(0.8, 1.4)])
        yaw = rng.uniform(-0.5, 0.5)
        self.density = float(rng.uniform(*self.density_range))
        self._dead = self._choose_dead_beams(rng)
        self._frozen_values = None

        built = (self.forest_seed, self.density)
        if self.sim is not None and self._built == built:
            pass  # same forest as last episode: keep the model, just reset the vehicle
        elif self.density > 0.0:
            trees = generate_forest(
                seed=self.forest_seed,
                density=self.density,
                x_range=(1.5, self.goal_distance - 1.5),
                y_range=(-5.0, 5.0),
                keep_clear=[(START[0], START[1], 1.0), (self.goal[0], self.goal[1], 1.0)],
            )
            self.sim = QuadSim(self.params, trees=trees, start=START)
        elif self.sim is None or self.sim.trees:
            self.sim = QuadSim(self.params, start=START)  # empty field, reused when possible
        self._built = built
        if self.mass_error != 0.0:
            body = self.sim._body
            self.sim.model.body_mass[body] = self.params.mass * (1.0 + self.mass_error)
            self.sim.model.body_inertia[body] = np.asarray(self.params.inertia) * (1.0 + self.mass_error)
            mujoco.mj_setConst(self.sim.model, self.sim.data)
        self.sim.reset(pos=START, yaw=yaw)
        self._motor = [self.params.hover_thrust] * 4
        self._held = None
        self._past[:] = 0.0
        self._vel_past[:] = 0.0  # every flight starts at rest
        self._range_buf_init = False
        if self.velocity_noise > 0.0 or self.velocity_bias > 0.0:
            # Its own random stream, set by the forest, so velocity error changes nothing else about the flight.
            self._vel_rng = np.random.default_rng(self.forest_seed + 654321)
            self._vel_bias = self._vel_rng.normal(0.0, self.velocity_bias, 3) if self.velocity_bias > 0.0 else np.zeros(3)
        else:
            self._vel_bias = np.zeros(3)
        self._vel_drift = np.zeros(3)
        if self.velocity_drift_rate > 0.0:
            self._vel_drift_rng = np.random.default_rng(self.forest_seed + 9876543)
        self._vel_last = np.zeros(3)
        self._vel_frozen = None
        if self._lag_range is not None:
            # Its own random stream, so drawing a lag changes nothing else about the flight.
            self.motor_lag = float(np.random.default_rng(self.forest_seed + 104729).uniform(*self._lag_range))
            self._lag_alpha = self.params.timestep / self.motor_lag
        if self._wind_range is not None:
            self.wind = float(np.random.default_rng(self.forest_seed + 15485863).uniform(*self._wind_range))
        if self.wind > 0.0:
            # Its own random stream, set by the forest, so every pilot meets the same wind.
            self._wind_rng = np.random.default_rng(self.forest_seed + 7919)
            direction = self._wind_rng.uniform(0.0, 2.0 * np.pi)
            self._wind_mean = self.wind * self._weight * np.array([np.cos(direction), np.sin(direction)])
            self._gust = np.zeros(2)
        if self._estimator is not None or self.wind_blank > 0.0:
            # Its own random stream, set by the forest, so drawing these changes nothing else about the flight.
            draw = np.random.default_rng(self.forest_seed + 49979687)
            noise = float(draw.uniform(*self._noise_range))
            self._blank_now = bool(draw.random() < self.wind_blank)
            if self._estimator is not None:
                self._estimator.velocity_noise = noise
                self._estimator.reset(self.forest_seed)
        self.sim.show_goal(self.goal)

        self._prev_action = np.zeros(4)
        self._prev_dist = float(np.linalg.norm(self.goal - self.sim.pos))
        self._steps = 0
        return self._observe(), {"forest_seed": self.forest_seed}

    # ------------------------------------------------------------------- step
    def step(self, action):
        action = np.clip(np.asarray(action, dtype=float), -1.0, 1.0)
        thrust = self._weight * (1.0 + action[0])  # 0 to twice the weight, hover at 0
        rate_cmd = action[1:] * MAX_RATES
        self._blow()
        crashed = self._advance_rates(thrust, rate_cmd)
        return self._finish_step(action, crashed)

    def _advance_rates(self, thrust: float, rate_cmd: np.ndarray) -> bool:
        """The same maths as RateController, written out in plain floats.

        This loop runs 500 times per simulated second, and at this size NumPy's per-call
        overhead costs more than the arithmetic. A test checks it against RateController.
        """
        sim = self.sim
        model, data = sim.model, sim.data
        qvel, ctrl = data.qvel, data.ctrl
        jx, jy, jz = self._J
        kx, ky, kz = self._k
        rx, ry, rz = (float(r) for r in rate_cmd)
        rows = self._mixer_rows
        f_max = self.params.max_thrust
        alpha, motor = self._lag_alpha, self._motor
        drag_k = self.drag * self.params.mass * (1.0 + self.mass_error)
        body = sim._body
        xfrc = data.xfrc_applied
        wx_f = float(self._wind_mean[0] + self._gust[0]) if self.wind > 0.0 else 0.0
        wy_f = float(self._wind_mean[1] + self._gust[1]) if self.wind > 0.0 else 0.0
        for _ in range(self.substeps):
            if drag_k:
                xfrc[body, 0] = wx_f - drag_k * float(qvel[0])
                xfrc[body, 1] = wy_f - drag_k * float(qvel[1])
                xfrc[body, 2] = -drag_k * float(qvel[2])
            wx, wy, wz = float(qvel[3]), float(qvel[4]), float(qvel[5])
            tx = kx * (rx - wx) + (wy * jz * wz - wz * jy * wy)
            ty = ky * (ry - wy) + (wz * jx * wx - wx * jz * wz)
            tz = kz * (rz - wz) + (wx * jy * wy - wy * jx * wx)
            for i, (m0, m1, m2, m3) in enumerate(rows):
                f = m0 * thrust + m1 * tx + m2 * ty + m3 * tz
                f = 0.0 if f < 0.0 else (f_max if f > f_max else f)
                if alpha:
                    motor[i] += alpha * (f - motor[i])
                    f = motor[i]
                ctrl[i] = f
            mujoco.mj_step(model, data)
            if data.ncon and sim.collided:
                return True
        return False

    def step_pilot(self, pilot: Callable[[QuadSim], np.ndarray]):
        """Advance one control step with a hand-written pilot instead of the policy.

        pilot(sim) returns four rotor thrusts and is called on every physics step. Used
        to run classical baselines through exactly the same episodes and scoring.
        """
        self._blow()
        crashed = self._advance(pilot)
        return self._finish_step(np.zeros(4), crashed)

    def _advance(self, thrust_fn: Callable[[QuadSim], np.ndarray]) -> bool:
        sim = self.sim
        alpha, motor, f_max = self._lag_alpha, self._motor, self.params.max_thrust
        drag_k = self.drag * self.params.mass * (1.0 + self.mass_error)
        body = sim._body
        xfrc = sim.data.xfrc_applied
        qvel = sim.data.qvel
        wx_f = float(self._wind_mean[0] + self._gust[0]) if self.wind > 0.0 else 0.0
        wy_f = float(self._wind_mean[1] + self._gust[1]) if self.wind > 0.0 else 0.0
        for _ in range(self.substeps):
            if drag_k:
                xfrc[body, 0] = wx_f - drag_k * float(qvel[0])
                xfrc[body, 1] = wy_f - drag_k * float(qvel[1])
                xfrc[body, 2] = -drag_k * float(qvel[2])
            thrusts = thrust_fn(sim)
            if alpha:
                for i in range(4):
                    motor[i] += alpha * (min(max(float(thrusts[i]), 0.0), f_max) - motor[i])
                thrusts = motor
            sim.step(thrusts)
            if sim.collided:
                return True
        return False

    def _blow(self) -> None:
        """Set the wind force for the coming control step: a steady part plus a slowly changing gust."""
        if self.wind <= 0.0:
            return
        dt = self.substeps * self.params.timestep
        sd = 0.5 * self.wind * self._weight
        self._gust += -self._gust * dt / GUST_SECONDS + sd * np.sqrt(2.0 * dt / GUST_SECONDS) * self._wind_rng.normal(size=2)
        self.sim.data.xfrc_applied[self.sim._body, :2] = self._wind_mean + self._gust

    @property
    def specific_force(self) -> np.ndarray:
        """Body-frame specific force (m/s^2) an ideal on-board accelerometer would read right now."""
        sim = self.sim
        mass = self.params.mass * (1.0 + self.mass_error)
        thrust_z = float(np.sum(sim.data.ctrl)) if self._steps > 0 else self._weight
        ext_body = sim.rot.T @ sim.data.xfrc_applied[sim._body, :3]
        return (np.array([0.0, 0.0, thrust_z]) + ext_body) / mass

    def _finish_step(self, action: np.ndarray, crashed: bool):
        self._steps += 1
        pos = self.sim.pos
        dist = float(np.linalg.norm(self.goal - pos))
        out = (
            not (-2.0 <= pos[0] <= self.goal_distance + 2.0)
            or abs(pos[1]) > Y_LIMIT
            or not (Z_LIMITS[0] <= pos[2] <= Z_LIMITS[1])
        )
        success = dist < SUCCESS_RADIUS and not crashed and not out

        reward = R_PROGRESS * (self._prev_dist - dist)
        reward += R_SMOOTH * float(np.sum((action - self._prev_action) ** 2))
        reward += R_RATE * float(np.sum(action[1:] ** 2))
        vel = self.sim.vel
        speed = float(np.linalg.norm(vel))
        if speed > self.speed_limit:
            reward += R_SPEED * (speed - self.speed_limit) ** 2
        ground_speed = float(np.hypot(vel[0], vel[1]))
        if ground_speed > 0.5:
            # The dense beams face forward, so flying nose-first is flying with eyes open.
            nose = self.sim.rot[:2, 0]
            cos = float(nose @ vel[:2]) / (ground_speed * max(float(np.linalg.norm(nose)), 1e-6))
            reward += R_LOOK * 0.5 * (1.0 - cos)
        clearance = float(self.sim.ranges[: self.params.n_beams].min())
        if clearance < NEAR_DIST:
            reward += R_NEAR * (NEAR_DIST - clearance) / NEAR_DIST
        if success:
            reward += R_SUCCESS
        elif crashed or out:
            reward += R_CRASH

        self._prev_dist = dist
        self._prev_action = action
        if self.action_history > 1:
            self._past[1:] = self._past[:-1]
        self._past[0] = action
        terminated = bool(success or crashed or out)
        truncated = bool(not terminated and self._steps >= self.max_steps)
        info = {
            "is_success": success,
            "crashed": bool(crashed),
            "out_of_bounds": bool(out and not crashed),
            "distance": dist,
            "time": self._steps * self.substeps * self.params.timestep,
            "density": self.density,
            "forest_seed": self.forest_seed,
        }
        return self._observe(), float(reward), terminated, truncated, info

    # ---------------------------------------------------------------- sensing
    def sense(self) -> np.ndarray:
        """Range readings in metres as the vehicle receives them, noise and dropout included.

        The learned policy and the classical pilots both read the sensor through here, so
        a degraded sensor degrades every pilot the same way.
        """
        if self.range_hold > 1:
            if self._held is None or self._steps % self.range_hold == 0:
                self._held = self.sim.ranges
            ranges = self._held
        else:
            ranges = self.sim.ranges
        if self.range_limit is not None:
            ranges = np.where(ranges > self.range_limit, self.params.beam_range, ranges)
        if self.range_noise > 0.0:
            ranges = ranges + self.np_random.normal(0.0, self.range_noise, ranges.shape)
        if self.range_dropout > 0.0:
            ranges = np.where(
                self.np_random.random(ranges.shape) < self.range_dropout,
                self.params.beam_range,
                ranges,
            )
        ranges = np.clip(ranges, 0.0, self.params.beam_range)
        if self._dead.any():
            ranges = np.where(self._dead, self.params.beam_range, ranges)
        if self._blocked.any():
            ranges = np.where(self._blocked, self._blocked_reading, ranges)
        if self._frozen.any() and self._steps >= self._frozen_onset:
            if self._frozen_values is None:
                self._frozen_values = ranges[self._frozen].copy()
            ranges = ranges.copy()
            ranges[self._frozen] = self._frozen_values
        return ranges

    def _choose_dead_beams(self, rng: np.random.Generator) -> np.ndarray:
        angles = np.asarray(self.params.beam_angles)
        dead = np.zeros(self.params.n_ranges, dtype=bool)
        fan = np.flatnonzero(np.abs(angles) <= 60.0)
        centre = np.flatnonzero(np.abs(angles) <= 12.0)
        self._blocked = np.zeros(self.params.n_ranges, dtype=bool)
        self._blocked_reading = BLOCKED_READING
        self._frozen = np.zeros(self.params.n_ranges, dtype=bool)
        if self.fault == "frozen_centre5":
            self._frozen[centre] = True
        elif self.fault == "blocked_left5":
            self._blocked[fan[np.argsort(angles[fan])[-5:]]] = True  # positive angles are left
        elif self.fault == "blocked_right5":
            self._blocked[fan[np.argsort(angles[fan])[:5]]] = True
        elif self.fault == "blocked_both5":
            ordered = fan[np.argsort(angles[fan])]
            self._blocked[ordered[:5]] = True
            self._blocked[ordered[-5:]] = True
        elif self.fault == "blocked_edge":
            if rng.random() < self.fault_prob:
                ordered = fan[np.argsort(angles[fan])]
                width = int(rng.integers(3, 8))
                self._blocked[ordered[-width:] if rng.random() < 0.5 else ordered[:width]] = True
                self._blocked_reading = float(rng.uniform(0.1, 0.3))
        elif self.fault == "random":
            if rng.random() < self.fault_prob:
                count = int(rng.integers(2, 11))
                if rng.random() < 0.5:  # one contiguous block, anywhere across the fan
                    ordered = fan[np.argsort(angles[fan])]
                    first = int(rng.integers(0, len(ordered) - count + 1))
                    dead[ordered[first : first + count]] = True
                else:  # scattered
                    dead[rng.choice(fan, size=count, replace=False)] = True
        elif self.fault == "mixed_dead_blocked":
            u = float(rng.random())
            if u < 0.40:
                count = int(rng.integers(2, 11))
                if rng.random() < 0.5:
                    ordered = fan[np.argsort(angles[fan])]
                    first = int(rng.integers(0, len(ordered) - count + 1))
                    dead[ordered[first : first + count]] = True
                else:
                    dead[rng.choice(fan, size=count, replace=False)] = True
            elif u < 0.70:
                ordered = fan[np.argsort(angles[fan])]
                width = int(rng.integers(3, 8))
                self._blocked[ordered[-width:] if rng.random() < 0.5 else ordered[:width]] = True
                self._blocked_reading = float(rng.uniform(0.1, 0.3))
        if self.fault == "centre5":
            dead[np.flatnonzero(np.abs(angles) <= 12.0)] = True
        elif self.fault == "left_half":
            dead[np.flatnonzero((angles > 0.0) & (angles <= 60.0))] = True
        elif self.fault == "right_half":
            dead[np.flatnonzero((angles < 0.0) & (angles >= -60.0))] = True
        elif self.fault == "random5":
            dead[rng.choice(fan, size=5, replace=False)] = True
        return dead

    # ------------------------------------------------------------ observation
    def _observe(self) -> np.ndarray:
        sim = self.sim
        rot = sim.rot
        to_goal = self.goal - sim.pos
        dist = float(np.linalg.norm(to_goal))

        ranges = self.sense()
        vel_body = rot.T @ sim.vel
        if self.velocity_scale_error != 0.0:
            vel_body = vel_body * (1.0 + self.velocity_scale_error)
        if self.velocity_bias > 0.0:
            vel_body = vel_body + self._vel_bias
        if self.velocity_drift_rate > 0.0:
            if self._steps > 0:
                dt = self.substeps * self.params.timestep
                self._vel_drift = self._vel_drift + self._vel_drift_rng.normal(0.0, self.velocity_drift_rate * np.sqrt(dt), 3)
            vel_body = vel_body + self._vel_drift
        if self.velocity_noise > 0.0:
            vel_body = vel_body + self._vel_rng.normal(0.0, self.velocity_noise, 3)
        if self.velocity_dropout_time is not None:
            t_now = self._steps * self.substeps * self.params.timestep
            in_dropout = self.velocity_dropout_time <= t_now < self.velocity_dropout_time + self.velocity_dropout_duration
            if in_dropout:
                if self.velocity_dropout_mode == "zero":
                    vel_body = np.zeros(3)
                else:
                    if self._vel_frozen is None:
                        self._vel_frozen = self._vel_last.copy() if self._steps > 0 else vel_body.copy()
                    vel_body = self._vel_frozen
            else:
                self._vel_last = vel_body.copy()
                self._vel_frozen = None
        velocity = vel_body / 5.0

        parts = [
            velocity,  # velocity as the vehicle feels it (body frame)
            -rot[2],  # which way is down, in the body frame: encodes roll and pitch
            sim.omega / 10.0,  # spin rate
            rot.T @ (to_goal / max(dist, 1e-6)),  # direction to the goal, body frame
            [min(dist, 10.0) / 10.0],  # distance to the goal
            ranges / self.params.beam_range,  # the range beams
            self._past.ravel(),  # its own last commands, newest first, so the policy can be smooth
        ]
        if self.velocity_history > 1:
            parts.append(self._vel_past.flatten())  # its velocity at the steps before this one, newest first (a copy)
            self._vel_past[1:] = self._vel_past[:-1]
            self._vel_past[0] = velocity
        if self.range_history > 1:
            cur_ranges = (ranges / self.params.beam_range).astype(np.float32)
            if not self._range_buf_init:
                self._range_buf[:] = cur_ranges
                self._range_buf_init = True
            idx = np.arange(1, self.range_history) * self.range_history_stride - 1
            parts.append(self._range_buf[idx].ravel().copy())
            self._range_buf[1:] = self._range_buf[:-1]
            self._range_buf[0] = cur_ranges
        if self.beam_health:
            parts.append((~self._dead).astype(np.float32))  # 1.0 healthy, 0.0 dead range beam
        if self.wind_shown:
            force = np.append(self._wind_mean + self._gust, 0.0) if self.wind > 0.0 else np.zeros(3)
            parts.append(rot.T @ force / self._weight)  # the wind on it right now, body frame
        obs = np.concatenate(parts).astype(np.float32)
        if self._estimator is not None:
            obs[-3:] = self._estimator.update(obs)  # it reads velocity, tilt, spin and the last command, never the true wind
        if self._blank_now:
            obs[-3:] = 0.0
        return obs
