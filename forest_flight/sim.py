"""Thin wrapper around MuJoCo: step the physics, read the state and the range sensors."""
from __future__ import annotations

import math
from typing import Sequence

import mujoco
import numpy as np

from .model import QuadParams, Tree, build_mjcf


class QuadSim:
    def __init__(
        self,
        params: QuadParams = QuadParams(),
        trees: Sequence[Tree] = (),
        start: Sequence[float] = (0.0, 0.0, 1.0),
    ):
        self.params = params
        self.trees = tuple(trees)
        self._start = np.asarray(start, dtype=float)
        self.model = mujoco.MjModel.from_xml_string(build_mjcf(params, trees, start))
        self.data = mujoco.MjData(self.model)
        self._body = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "quad")
        self._geom = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_GEOM, "quad_body")
        self._goal_site = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_SITE, "goal")
        self.reset()

    def reset(
        self,
        pos: Sequence[float] | None = None,
        vel: Sequence[float] | None = None,
        yaw: float = 0.0,
    ) -> None:
        """Put the vehicle level and (by default) at rest, nose pointing along yaw."""
        mujoco.mj_resetData(self.model, self.data)
        self.data.qpos[:3] = self._start if pos is None else pos
        self.data.qpos[3:7] = (math.cos(yaw / 2), 0.0, 0.0, math.sin(yaw / 2))
        if vel is not None:
            self.data.qvel[:3] = vel
        mujoco.mj_forward(self.model, self.data)

    def show_goal(self, pos: Sequence[float]) -> None:
        """Move the green goal marker. It is only a visual: nothing can hit or sense it."""
        self.model.site_pos[self._goal_site] = pos

    def step(self, rotor_thrusts: Sequence[float]) -> None:
        """Advance one physics step with the given rotor thrusts in newtons."""
        self.data.ctrl[:] = np.clip(rotor_thrusts, 0.0, self.params.max_thrust)
        mujoco.mj_step(self.model, self.data)

    @property
    def time(self) -> float:
        return float(self.data.time)

    @property
    def pos(self) -> np.ndarray:
        """Position in the world frame, m."""
        return self.data.qpos[:3].copy()

    @property
    def vel(self) -> np.ndarray:
        """Linear velocity in the world frame, m/s."""
        return self.data.qvel[:3].copy()

    @property
    def rot(self) -> np.ndarray:
        """3x3 rotation matrix, body frame to world frame."""
        return self.data.xmat[self._body].reshape(3, 3).copy()

    @property
    def omega(self) -> np.ndarray:
        """Angular velocity in the body frame, rad/s."""
        return self.data.qvel[3:6].copy()

    @property
    def ranges(self) -> np.ndarray:
        """Range readings in metres, measured from the vehicle centre.

        Horizontal beams first, in the order of params.beam_angles, then the down beam
        if enabled. A beam that hits nothing reads beam_range.
        """
        raw = self.data.sensordata[: self.params.n_ranges].copy()
        raw[(raw < 0.0) | (raw > self.params.beam_range)] = self.params.beam_range
        return raw

    @property
    def collided(self) -> bool:
        """True if the vehicle is touching the ground or a tree."""
        if self.data.ncon == 0:
            return False
        for i in range(self.data.ncon):
            contact = self.data.contact[i]
            if self._geom in (contact.geom1, contact.geom2):
                return True
        return False
