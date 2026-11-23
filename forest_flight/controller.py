"""Hand-written flight controller: the classical baseline the learned policy must beat.

Structure (a "cascaded" controller, outer loop feeds the inner loop):

1. Position loop. Position and velocity error become a desired acceleration.
2. Attitude target. A quadrotor can only push along its own up axis, so to accelerate
   sideways it must tilt. The desired acceleration fixes where "up" should point.
3. Attitude loop. Orientation error and spin rate become body torques.
4. Mixer. Total thrust plus three torques become four rotor thrusts.

The attitude loop follows the geometric controller of Lee, Leok and McClamroch (2010),
which works directly on rotation matrices and so has no gimbal-lock corner cases.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .model import GRAVITY, QuadParams


@dataclass(frozen=True)
class Gains:
    kp_pos: tuple[float, float, float] = (6.0, 6.0, 10.0)  # 1/s^2
    kd_pos: tuple[float, float, float] = (4.0, 4.0, 5.0)  # 1/s
    att_bandwidth: float = 25.0  # rad/s, about 10x faster than the position loop
    att_damping: float = 0.9
    max_tilt: float = math.radians(35.0)


def _vee(m: np.ndarray) -> np.ndarray:
    """Inverse of the cross-product matrix: pulls the 3-vector out of a skew matrix."""
    return np.array([m[2, 1], m[0, 2], m[1, 0]])


class CascadedController:
    def __init__(self, params: QuadParams = QuadParams(), gains: Gains = Gains()):
        self.params = params
        self.gains = gains
        self._J = np.asarray(params.inertia)
        # Second-order response per axis: stiffness J*w^2, damping 2*zeta*w*J
        self._k_rot = self._J * gains.att_bandwidth**2
        self._k_rate = 2.0 * gains.att_damping * gains.att_bandwidth * self._J
        self._mixer_inv = np.linalg.inv(params.mixer())

    def wrench(
        self,
        pos: np.ndarray,
        vel: np.ndarray,
        rot: np.ndarray,
        omega: np.ndarray,
        target_pos: np.ndarray,
        target_vel: np.ndarray | None = None,
        target_yaw: float = 0.0,
    ) -> np.ndarray:
        """Return [total thrust, torque x, torque y, torque z] in the body frame.

        pos, vel: world frame. rot: 3x3 body-to-world rotation. omega: body-frame spin.
        """
        g = self.gains
        target_vel = np.zeros(3) if target_vel is None else np.asarray(target_vel)

        # 1. Position loop, with gravity cancelled by feedforward.
        acc = (
            np.asarray(g.kp_pos) * (np.asarray(target_pos) - pos)
            + np.asarray(g.kd_pos) * (target_vel - vel)
            + np.array([0.0, 0.0, GRAVITY])
        )
        acc[2] = max(acc[2], 0.2 * GRAVITY)  # never ask to thrust downward
        max_xy = acc[2] * math.tan(g.max_tilt)
        xy = math.hypot(acc[0], acc[1])
        if xy > max_xy:
            acc[:2] *= max_xy / xy

        # 2. Desired orientation: body z along the desired acceleration, nose at target_yaw.
        b3 = acc / np.linalg.norm(acc)
        heading = np.array([math.cos(target_yaw), math.sin(target_yaw), 0.0])
        b2 = np.cross(b3, heading)
        b2 /= np.linalg.norm(b2)
        b1 = np.cross(b2, b3)
        rot_des = np.column_stack([b1, b2, b3])

        # Only the part of the desired force along the current up axis can be delivered.
        thrust = self.params.mass * float(acc @ rot[:, 2])

        # 3. Attitude loop.
        err_rot = 0.5 * _vee(rot_des.T @ rot - rot.T @ rot_des)
        torque = (
            -self._k_rot * err_rot
            - self._k_rate * omega
            + np.cross(omega, self._J * omega)  # cancel gyroscopic coupling
        )
        return np.concatenate([[thrust], torque])

    def mix(self, wrench: np.ndarray) -> np.ndarray:
        """4. Mixer: wrench to four rotor thrusts, clipped to what the motors can do."""
        return np.clip(self._mixer_inv @ wrench, 0.0, self.params.max_thrust)

    def __call__(self, pos, vel, rot, omega, target_pos, target_vel=None, target_yaw=0.0):
        return self.mix(self.wrench(pos, vel, rot, omega, target_pos, target_vel, target_yaw))


class RateController:
    """Inner loop only: a thrust and body-rate command becomes four rotor thrusts.

    This is the interface the learned policy flies through. The policy decides how hard
    to push and how fast to rotate. This loop makes the body actually rotate at that
    rate, which is a job simple feedback does well and a network has no need to relearn.
    """

    def __init__(self, params: QuadParams = QuadParams(), rate_gain: float = 40.0):
        self.params = params
        self.rate_gain = rate_gain
        self._J = np.asarray(params.inertia)
        self._k = self._J * rate_gain  # torque per rad/s of rate error
        self._mixer_inv = np.linalg.inv(params.mixer())
        self._wrench = np.zeros(4)

    def __call__(self, thrust: float, rate_cmd: np.ndarray, omega: np.ndarray) -> np.ndarray:
        self._wrench[0] = thrust
        self._wrench[1:] = self._k * (rate_cmd - omega) + np.cross(omega, self._J * omega)
        return np.clip(self._mixer_inv @ self._wrench, 0.0, self.params.max_thrust)
