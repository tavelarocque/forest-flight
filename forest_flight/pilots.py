"""Hand-written pilots: the classical baselines the learned policy is measured against.

A pilot is called on every physics step with the simulator and returns four rotor
thrusts. Both pilots here fly through the same position and attitude controller, so
the only difference between them is whether they look at the range beams.
"""
from __future__ import annotations

import math

import numpy as np

from .controller import CascadedController


class BlindPilot:
    """No sensing: fly a straight line at the goal.

    It chases a point a fixed distance ahead on the line to the goal, which sets a steady
    cruise speed (about 2 m/s with the default gains). It never looks at the range beams.
    """

    def __init__(self, env, lookahead: float = 1.5):
        self.env = env
        self.lookahead = lookahead
        self.ctrl = CascadedController(env.params)

    def reset(self) -> None:
        pass

    def __call__(self, sim) -> np.ndarray:
        pos = sim.pos
        to_goal = self.env.goal - pos
        dist = float(np.linalg.norm(to_goal))
        target = pos + to_goal * min(1.0, self.lookahead / max(dist, 1e-6))
        return self.ctrl(pos, sim.vel, sim.rot, sim.omega, target)


class GapPilot:
    """Classical sense-and-avoid: steer for the free direction nearest the goal.

    Fifty times a second it:
      1. turns every range reading that hit something into an obstacle point, after
         discarding beams that only hit the ground because the vehicle is tilted;
      2. tests a set of candidate headings across the forward fan, and for each one
         measures how far the vehicle could travel before its body, widened by a safety
         margin, would touch an obstacle point;
      3. picks the heading closest to the goal direction among those that are clear out
         to the planning horizon, or the least bad one if none is clear;
      4. flies that way nose-first, slowing down as the clear distance shrinks.

    This is a reactive planner in the family of vector field histogram and gap-following
    methods. It has no map and no memory beyond its previous heading.
    """

    def __init__(
        self,
        env,
        cruise: float = 2.5,  # m/s, same limit the learned policy is held to
        clearance: float = 0.35,  # m kept between the vehicle centre and any obstacle point
        horizon: float = 2.5,  # m, how far ahead a heading must be clear to count as free
        plan_every: int = 10,  # physics steps between plans (10 is 50 Hz)
    ):
        self.env = env
        self.cruise, self.clearance, self.horizon = cruise, clearance, horizon
        self.plan_every = plan_every
        self.ctrl = CascadedController(env.params)
        angles = np.radians(env.params.beam_angles)
        self._beam_dirs = np.stack([np.cos(angles), np.sin(angles), np.zeros_like(angles)], axis=1)
        self._offsets = np.radians(np.arange(-60.0, 60.1, 5.0))  # candidate headings, from the nose
        gains = self.ctrl.gains
        self._seconds_ahead = gains.kd_pos[0] / gains.kp_pos[0]  # carrot distance per m/s
        self.reset()

    def reset(self) -> None:
        self._count = 0
        self._heading: float | None = None
        self._speed = 0.0

    def _plan(self, sim) -> None:
        env = self.env
        pos, rot = sim.pos, sim.rot
        n = env.params.n_beams
        ranges = env.sense()[:n]
        dirs = self._beam_dirs @ rot.T  # beam directions in the world frame

        # Keep beams that hit a real obstacle. A beam pointing downward is expected to
        # meet the ground at height / (downward slope): readings near that are the ground.
        hit = ranges < env.params.beam_range - 1e-6
        down = dirs[:, 2] < -1e-3
        ground_dist = np.where(down, pos[2] / np.maximum(-dirs[:, 2], 1e-3), np.inf)
        hit &= ranges < ground_dist - 0.15
        points = dirs[hit, :2] * ranges[hit, None]  # obstacle points, relative to the vehicle

        to_goal = env.goal - pos
        goal_dist = float(np.hypot(to_goal[0], to_goal[1]))
        goal_bearing = math.atan2(to_goal[1], to_goal[0])
        nose = math.atan2(rot[1, 0], rot[0, 0])
        previous = nose if self._heading is None else self._heading

        best, best_cost, best_free = nose, np.inf, 0.0
        for heading in nose + self._offsets:
            u = np.array([math.cos(heading), math.sin(heading)])
            free = self.horizon
            if len(points):
                along = points @ u
                across = np.abs(points[:, 0] * u[1] - points[:, 1] * u[0])
                blocking = (along > 0.0) & (across < self.clearance)
                if blocking.any():
                    free = min(free, float(along[blocking].min()))
            off_goal = abs(_wrap(heading - goal_bearing))
            needed = min(self.horizon, goal_dist)
            cost = off_goal + 0.3 * abs(_wrap(heading - previous))
            if free < needed:
                cost += 10.0 + (needed - free)  # blocked headings lose to any clear one
            if cost < best_cost:
                best, best_cost, best_free = heading, cost, free

        self._heading = best
        self._speed = float(np.clip(1.5 * (best_free - self.clearance), 0.3, self.cruise))

    def __call__(self, sim) -> np.ndarray:
        if self._count % self.plan_every == 0:
            self._plan(sim)
        self._count += 1
        pos = sim.pos
        to_goal = self.env.goal - pos
        if float(np.linalg.norm(to_goal[:2])) < 0.8:
            target = self.env.goal  # final approach: go straight in
        else:
            step = self._speed * self._seconds_ahead
            target = np.array(
                [
                    pos[0] + step * math.cos(self._heading),
                    pos[1] + step * math.sin(self._heading),
                    self.env.goal[2],
                ]
            )
        return self.ctrl(pos, sim.vel, sim.rot, sim.omega, target, target_yaw=self._heading)


def _wrap(angle: float) -> float:
    """Wrap an angle to the range -pi to pi."""
    return (angle + math.pi) % (2.0 * math.pi) - math.pi
