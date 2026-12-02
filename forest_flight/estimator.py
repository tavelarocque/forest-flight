"""A wind estimator that uses only what the policy already sees.

The vehicle's velocity changes for three reasons: gravity, its own thrust, and whatever
else is pushing on it. The first two are known, so the third can be worked out. Written
in the vehicle's own frame, over one control step:

    push / mass = (change in velocity) / dt  -  gravity  -  thrust / mass

Every term comes from the observation: velocity, the down vector (which gives gravity in
the body frame), spin rate (to account for the frame turning during the step), and the
thrust the policy asked for, passed through a model of the motor lag. The raw value is
noisy from step to step, so it is smoothed.

This is a textbook disturbance observer. It assumes the vehicle knows its mass and its
motor time constant. `velocity_noise` adds an error to the velocity it works from, to see
how good that velocity has to be: the estimate comes from differences between one
velocity and the next, so a small error in each becomes a large error in the estimate.
"""
from __future__ import annotations

import numpy as np

from .model import QuadParams

G = 9.81
VELOCITY, DOWN, SPIN = slice(0, 3), slice(3, 6), slice(6, 9)  # where these sit in the observation
LAST_COMMAND = 9 + 4  # the first number after velocity, down, spin and goal is the first range beam
VELOCITY_SCALE, SPIN_SCALE = 5.0, 10.0


def _turn(vector: np.ndarray, rotation: np.ndarray) -> np.ndarray:
    """Rotate `vector` by the rotation vector `rotation` (Rodrigues' formula)."""
    angle = float(np.linalg.norm(rotation))
    if angle < 1e-12:
        return vector.copy()
    k = rotation / angle
    return vector * np.cos(angle) + np.cross(k, vector) * np.sin(angle) + k * np.dot(k, vector) * (1.0 - np.cos(angle))


class WindEstimator:
    """Estimates the wind force on the vehicle, in its own frame, as a fraction of weight."""

    def __init__(self, params: QuadParams = QuadParams(), motor_lag: float = 0.07, smoothing: float = 0.0,
                 velocity_noise: float = 0.0, control_step: float = 0.02, n_ranges: int | None = None):
        """
        motor_lag: the motor time constant the estimator believes, in seconds.
        smoothing: time constant of the low-pass filter on the estimate, in seconds. 0 is none.
        velocity_noise: standard deviation, in m/s on each axis, of an independent error added
            to every velocity the estimator reads. The worst case for an estimator that takes
            differences: a slowly drifting error of the same size would do far less harm.
        """
        self.params, self.motor_lag, self.smoothing, self.dt = params, float(motor_lag), float(smoothing), float(control_step)
        self.velocity_noise = float(velocity_noise)
        self.weight = params.mass * G
        self.substeps = int(round(control_step / params.timestep))
        self.command_at = LAST_COMMAND + (params.n_ranges if n_ranges is None else n_ranges)
        self.reset()

    def reset(self, seed: int = 0) -> None:
        """Start a new flight. `seed` fixes the velocity errors, so a flight can be repeated exactly."""
        self._rng = np.random.default_rng(seed + 32452843)
        self._velocity, self._spin = None, None
        self._thrust = self.weight  # every flight starts in a hover
        self.estimate = np.zeros(3)

    def update(self, obs: np.ndarray) -> np.ndarray:
        """Take the newest observation and return the current estimate."""
        velocity = np.asarray(obs[VELOCITY], dtype=float) * VELOCITY_SCALE
        if self.velocity_noise > 0.0:
            velocity = velocity + self._rng.normal(0.0, self.velocity_noise, 3)
        down = np.asarray(obs[DOWN], dtype=float)
        spin = np.asarray(obs[SPIN], dtype=float) * SPIN_SCALE
        if self._velocity is None:  # first observation of a flight: nothing to difference yet
            self._velocity, self._spin = velocity, spin
            return self.estimate.copy()

        # Thrust over the step just finished: what was asked for, through the motor model.
        asked = self.weight * (1.0 + float(np.clip(obs[self.command_at], -1.0, 1.0)))
        if self.motor_lag > 0.0:
            alpha, total = self.params.timestep / self.motor_lag, 0.0
            for _ in range(self.substeps):
                self._thrust += alpha * (asked - self._thrust)
                total += self._thrust
            thrust = total / self.substeps
        else:
            thrust = self._thrust = asked

        # The frame turned during the step. Bring the old velocity and the thrust direction into the frame the vehicle has now.
        turned = 0.5 * (spin + self._spin) * self.dt
        acceleration = (velocity - _turn(self._velocity, -turned)) / self.dt
        thrust_axis = _turn(np.array([0.0, 0.0, 1.0]), -0.5 * turned)
        push = acceleration - G * down - (thrust / self.params.mass) * thrust_axis
        raw = push / G  # as a fraction of weight
        raw -= np.dot(raw, down) * down  # the wind is horizontal: drop anything along the vertical

        # The old estimate was in the old frame. Turn it into the new one before blending, so that
        # smoothing does not lag behind the vehicle's own turning.
        carried = _turn(self.estimate, -turned)
        gain = self.dt / (self.smoothing + self.dt) if self.smoothing > 0.0 else 1.0
        self.estimate = carried + gain * (raw - carried)
        self._velocity, self._spin = velocity, spin
        return self.estimate.copy()


class AccelWindEstimator:
    """Estimates the horizontal outside force from a body-frame accelerometer and modelled thrust.

    An accelerometer measures specific force: (thrust + outside forces) / mass, with gravity
    already removed. Subtracting the modelled thrust along body +z leaves all non-thrust
    forces (wind plus aerodynamic drag, if present) without differencing velocity.
    """

    def __init__(
        self,
        params: QuadParams = QuadParams(),
        motor_lag: float = 0.07,
        smoothing: float = 0.2,
        accel_noise: float = 0.0,
        accel_bias: float = 0.0,
        control_step: float = 0.02,
        n_ranges: int | None = None,
    ):
        """
        motor_lag: motor time constant the estimator believes, in seconds.
        smoothing: low-pass filter time constant in seconds (0 is none).
        accel_noise: standard deviation of independent white noise per axis per reading (m/s^2).
        accel_bias: standard deviation of a constant per-flight bias drawn per axis at reset (m/s^2).
        """
        self.params = params
        self.motor_lag = float(motor_lag)
        self.smoothing = float(smoothing)
        self.accel_noise = float(accel_noise)
        self.accel_bias = float(accel_bias)
        self.dt = float(control_step)
        self.weight = params.mass * G
        self.substeps = int(round(control_step / params.timestep))
        self.command_at = LAST_COMMAND + (params.n_ranges if n_ranges is None else n_ranges)
        self.reset()

    def reset(self, seed: int = 0) -> None:
        self._rng = np.random.default_rng(seed + 67867967)
        self._bias = self._rng.normal(0.0, self.accel_bias, 3) if self.accel_bias > 0.0 else np.zeros(3)
        self._spin = None
        self._thrust = self.weight
        self.estimate = np.zeros(3)

    def update(self, obs: np.ndarray, specific_force: np.ndarray) -> np.ndarray:
        """Update with the newest observation and body-frame specific force (m/s^2)."""
        reading = np.asarray(specific_force, dtype=float) + self._bias
        if self.accel_noise > 0.0:
            reading = reading + self._rng.normal(0.0, self.accel_noise, 3)
        down = np.asarray(obs[DOWN], dtype=float)
        spin = np.asarray(obs[SPIN], dtype=float) * SPIN_SCALE
        if self._spin is None:
            self._spin = spin
            return self.estimate.copy()

        asked = self.weight * (1.0 + float(np.clip(obs[self.command_at], -1.0, 1.0)))
        if self.motor_lag > 0.0:
            alpha = self.params.timestep / self.motor_lag
            for _ in range(self.substeps):
                self._thrust += alpha * (asked - self._thrust)
            thrust = self._thrust
        else:
            thrust = self._thrust = asked

        push = reading - np.array([0.0, 0.0, thrust / self.params.mass])
        raw = push / G
        raw -= np.dot(raw, down) * down

        turned = 0.5 * (spin + self._spin) * self.dt
        carried = _turn(self.estimate, -turned)
        gain = self.dt / (self.smoothing + self.dt) if self.smoothing > 0.0 else 1.0
        self.estimate = carried + gain * (raw - carried)
        self._spin = spin
        return self.estimate.copy()


class TiltWindEstimator:
    """Estimates the horizontal outside force from attitude and modelled thrust alone.

    Uses neither the accelerometer nor the velocity sensor, acting as a third dissimilar
    cue for fault isolation. In steady flight, horizontal thrust counters the horizontal
    outside force (wind plus drag):

        push_horiz / weight ~= -(thrust / weight) * [0, 0, 1]_horiz

    Maneuvering accelerations confound the raw signal, so a longer smoothing time constant
    (default 0.8 s) is used to filter out short-term maneuvers.
    """

    def __init__(
        self,
        params: QuadParams = QuadParams(),
        motor_lag: float = 0.07,
        smoothing: float = 0.8,
        control_step: float = 0.02,
        n_ranges: int | None = None,
    ):
        self.params = params
        self.motor_lag = float(motor_lag)
        self.smoothing = float(smoothing)
        self.dt = float(control_step)
        self.weight = params.mass * G
        self.substeps = int(round(control_step / params.timestep))
        self.command_at = LAST_COMMAND + (params.n_ranges if n_ranges is None else n_ranges)
        self.reset()

    def reset(self, seed: int = 0) -> None:
        self._spin = None
        self._thrust = self.weight
        self.estimate = np.zeros(3)

    def update(self, obs: np.ndarray) -> np.ndarray:
        """Update with the newest observation (uses only down, spin, and last thrust command)."""
        down = np.asarray(obs[DOWN], dtype=float)
        spin = np.asarray(obs[SPIN], dtype=float) * SPIN_SCALE
        if self._spin is None:
            self._spin = spin
            return self.estimate.copy()

        asked = self.weight * (1.0 + float(np.clip(obs[self.command_at], -1.0, 1.0)))
        if self.motor_lag > 0.0:
            alpha = self.params.timestep / self.motor_lag
            for _ in range(self.substeps):
                self._thrust += alpha * (asked - self._thrust)
            thrust = self._thrust
        else:
            thrust = self._thrust = asked

        raw = -(thrust / self.weight) * np.array([0.0, 0.0, 1.0])
        raw -= np.dot(raw, down) * down

        turned = 0.5 * (spin + self._spin) * self.dt
        carried = _turn(self.estimate, -turned)
        gain = self.dt / (self.smoothing + self.dt) if self.smoothing > 0.0 else 1.0
        self.estimate = carried + gain * (raw - carried)
        self._spin = spin
        return self.estimate.copy()


class WindConsistencyMonitor:
    """Fault-detection and isolation monitor comparing dissimilar wind estimates.

    Compares a primary wind estimate (e.g., from an accelerometer) against an independent
    reference estimate (e.g., from velocity differencing). After a brief warm-up, if the
    two disagree by more than `threshold` (as a share of weight) for `trip_steps`
    consecutive control steps, the monitor trips and applies `fallback`:
      - `"blank"`: output zeros (falling back on velocity history).
      - `"reference"`: output the live reference estimate.
      - `"isolate"`: fail safe to zeros until a third dissimilar `arbiter` estimate
        (e.g., `TiltWindEstimator`) agrees with one channel within `isolate_max_err`
        and beats the other by at least `isolate_margin` for `isolate_steps` consecutive
        steps after `isolate_warmup`, then latch onto the isolated healthy channel.
    """

    def __init__(
        self,
        threshold: float = 0.15,
        trip_steps: int = 5,
        warmup_steps: int = 10,
        latch: bool = True,
        fallback: str = "blank",
        isolate_margin: float = 0.10,
        isolate_max_err: float = 0.15,
        isolate_steps: int = 5,
        isolate_warmup: int = 50,
        isolate_unlatch_err: float | None = None,
        isolate_unlatch_steps: int = 15,
    ):
        assert threshold > 0.0 and trip_steps >= 1 and warmup_steps >= 0
        assert fallback in ("blank", "reference", "isolate"), f"unknown fallback: {fallback}"
        assert isolate_margin >= 0.0 and isolate_max_err > 0.0 and isolate_steps >= 1 and isolate_warmup >= 0
        assert isolate_unlatch_err is None or isolate_unlatch_err > 0.0
        assert isolate_unlatch_steps >= 1
        self.threshold = float(threshold)
        self.trip_steps = int(trip_steps)
        self.warmup_steps = int(warmup_steps)
        self.latch = bool(latch)
        self.fallback = fallback
        self.isolate_margin = float(isolate_margin)
        self.isolate_max_err = float(isolate_max_err)
        self.isolate_steps = int(isolate_steps)
        self.isolate_warmup = int(isolate_warmup)
        self.isolate_unlatch_err = None if isolate_unlatch_err is None else float(isolate_unlatch_err)
        self.isolate_unlatch_steps = int(isolate_unlatch_steps)
        self.reset()

    def reset(self) -> None:
        self._step = 0
        self._above = 0
        self.tripped = False
        self.trip_step: int | None = None
        self.isolated: str | None = None
        self.isolate_step: int | None = None
        self.ever_isolated: str | None = None
        self.unlatch_count = 0
        self._iso_cand: str | None = None
        self._iso_count = 0
        self._unlatch_above = 0

    def _update_isolation(self, primary: np.ndarray, reference: np.ndarray, arbiter: np.ndarray) -> None:
        dp = float(np.linalg.norm(primary - arbiter))
        dr = float(np.linalg.norm(reference - arbiter))
        if self.isolated is not None:
            if self.isolate_unlatch_err is None:
                return
            err = dp if self.isolated == "primary" else dr
            if err > self.isolate_unlatch_err:
                self._unlatch_above += 1
                if self._unlatch_above >= self.isolate_unlatch_steps:
                    self.isolated = None
                    self._iso_cand = None
                    self._iso_count = 0
                    self._unlatch_above = 0
                    self.unlatch_count += 1
            else:
                self._unlatch_above = 0
            return
        if self._step <= self.isolate_warmup:
            return
        if min(dp, dr) <= self.isolate_max_err and abs(dp - dr) >= self.isolate_margin:
            winner = "primary" if dp < dr else "reference"
            if winner == self._iso_cand:
                self._iso_count += 1
            else:
                self._iso_cand = winner
                self._iso_count = 1
            if self._iso_count >= self.isolate_steps:
                self.isolated = winner
                if self.isolate_step is None:
                    self.isolate_step = self._step
                if self.ever_isolated is None:
                    self.ever_isolated = winner
                self._unlatch_above = 0
        else:
            self._iso_cand = None
            self._iso_count = 0

    def _fallback_value(
        self,
        primary: np.ndarray,
        reference: np.ndarray,
        arbiter: np.ndarray | None,
    ) -> np.ndarray:
        if self.fallback == "reference":
            return reference.copy()
        if self.fallback == "isolate":
            assert arbiter is not None, "arbiter estimate required when fallback='isolate'"
            self._update_isolation(primary, reference, arbiter)
            if self.isolated == "primary":
                return primary.copy()
            if self.isolated == "reference":
                return reference.copy()
            return np.zeros(3, dtype=float)
        return np.zeros(3, dtype=float)

    def check(
        self,
        primary: np.ndarray,
        reference: np.ndarray,
        arbiter: np.ndarray | None = None,
    ) -> np.ndarray:
        """Return `primary` if consistent, or the configured fallback if tripped."""
        self._step += 1
        p = np.asarray(primary, dtype=float)
        r = np.asarray(reference, dtype=float)
        a = None if arbiter is None else np.asarray(arbiter, dtype=float)
        if self.tripped and self.latch:
            return self._fallback_value(p, r, a)
        residual = float(np.linalg.norm(p - r))
        if self._step > self.warmup_steps:
            if residual > self.threshold:
                self._above += 1
                if self._above >= self.trip_steps:
                    self.tripped = True
                    if self.trip_step is None:
                        self.trip_step = self._step
            else:
                self._above = 0
                if not self.latch:
                    self.tripped = False
        return self._fallback_value(p, r, a) if self.tripped else p.copy()


class RangeMemoryFilter:
    """Ego-centric local obstacle memory filter for forward range beams.

    Uses only on-board attitude (`rot`, 3x3 body-to-world), body-frame velocity
    (`vel_body`, m/s), and normalised range readings (`ranges_norm`, in [0, 1]).
    Integrates body velocity into a local odometry frame, stores recent obstacle
    hits in a fixed-capacity ring buffer, and projects unexpired hits onto the 21
    forward horizontal fan beams via `min(raw, projected)`.

    Hits below `min_store_range` are ignored when storing so blocked beams stuck
    at 0.1-0.3 m are never memorized as obstacles.
    """

    def __init__(
        self,
        params: QuadParams = QuadParams(),
        ttl: float = 1.0,
        half_width_deg: float = 2.5,
        min_store_range: float = 0.35,
        max_store_range: float = 3.95,
        min_project_range: float = 0.15,
        z_band: float = 0.50,
        control_step: float = 0.02,
        max_points: int = 256,
        only_fill_clear: bool = True,
    ):
        assert ttl >= 0.0 and half_width_deg > 0.0 and control_step > 0.0 and max_points >= 1
        self.params = params
        self.ttl = float(ttl)
        self.half_width_rad = float(np.deg2rad(half_width_deg))
        self.min_store_range = float(min_store_range)
        self.max_store_range = float(max_store_range)
        self.min_project_range = float(min_project_range)
        self.z_band = float(z_band)
        self.dt = float(control_step)
        self.max_points = int(max_points)
        self.only_fill_clear = bool(only_fill_clear)
        self.beam_range = float(params.beam_range)
        angles_deg = np.asarray(params.beam_angles, dtype=float)
        self._fan_idx = np.flatnonzero(np.abs(angles_deg) <= 60.0)
        self._fan_angles = np.deg2rad(angles_deg[self._fan_idx])
        self._fan_cos = np.cos(self._fan_angles)
        self._fan_sin = np.sin(self._fan_angles)
        self.reset()

    def reset(self) -> None:
        self._odom_pos = np.zeros(3, dtype=float)
        self._prev_vel_world = np.zeros(3, dtype=float)
        self._has_prev = False
        self._pts_pos = np.zeros((self.max_points, 3), dtype=float)
        self._pts_age = np.zeros(self.max_points, dtype=float)
        self._write_idx = 0
        self._count = 0

    def update(self, rot: np.ndarray, vel_body: np.ndarray, ranges_norm: np.ndarray) -> np.ndarray:
        """Update odometry and memory with current sensor readings; return filtered normalised ranges."""
        rot = np.asarray(rot, dtype=float)
        vel_body = np.asarray(vel_body, dtype=float)
        raw = np.array(ranges_norm, dtype=float, copy=True)
        out = raw.copy()

        vel_world = rot @ vel_body
        if self._has_prev:
            self._odom_pos = self._odom_pos + 0.5 * (self._prev_vel_world + vel_world) * self.dt
            if self._count > 0:
                self._pts_age[: self._count] += self.dt
        self._prev_vel_world = vel_world
        self._has_prev = True

        # Store valid hits from the forward horizontal fan beams.
        for k in range(len(self._fan_idx)):
            idx = int(self._fan_idx[k])
            r = float(raw[idx]) * self.beam_range
            if self.min_store_range <= r <= self.max_store_range:
                b_hit = np.array([r * self._fan_cos[k], r * self._fan_sin[k], 0.0], dtype=float)
                self._pts_pos[self._write_idx] = self._odom_pos + rot @ b_hit
                self._pts_age[self._write_idx] = 0.0
                self._write_idx = (self._write_idx + 1) % self.max_points
                if self._count < self.max_points:
                    self._count += 1

        if self._count == 0 or self.ttl <= 0.0:
            return out

        # Project unexpired hits into the current body frame.
        active = self._pts_age[: self._count] <= self.ttl
        if not np.any(active):
            return out
        rel_world = self._pts_pos[: self._count][active] - self._odom_pos
        rel_body = rel_world @ rot  # (N, 3) equivalent to (rot.T @ rel_world.T).T
        in_front = (rel_body[:, 0] > 0.0) & (np.abs(rel_body[:, 2]) <= self.z_band)
        if not np.any(in_front):
            return out
        rb = rel_body[in_front]
        dists = np.hypot(rb[:, 0], rb[:, 1])
        valid = (dists >= self.min_project_range) & (dists < self.beam_range)
        if not np.any(valid):
            return out
        rb = rb[valid]
        dists_norm = dists[valid] / self.beam_range
        phis = np.arctan2(rb[:, 1], rb[:, 0])

        clear_thresh = self.max_store_range / self.beam_range
        for k in range(len(self._fan_idx)):
            idx = int(self._fan_idx[k])
            if self.only_fill_clear and raw[idx] < clear_thresh:
                continue
            hit_mask = np.abs(phis - self._fan_angles[k]) <= self.half_width_rad
            if np.any(hit_mask):
                d_min = float(dists_norm[hit_mask].min())
                if d_min < out[idx]:
                    out[idx] = d_min
        return out

