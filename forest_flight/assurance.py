"""Run-time assurance around a learned policy.

Two ideas, both from how flight software treats a component it cannot fully trust:

  Ensemble      Fly several independently trained policies at once and combine their
                actions, so no single training run decides the vehicle's behaviour.

  BrakeMonitor  A simple, checkable safety monitor. It watches the range beams and the
                vehicle's own velocity, and when the vehicle could no longer stop before
                the nearest obstacle on its path, it takes control away from the policy,
                brakes to a near stop with the classical controller, and hands control
                back. In run-time assurance terms the policy is the complex function,
                this check is the safety monitor, and the braking controller is the
                recovery function.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Callable, Sequence

import numpy as np

from .controller import CascadedController
from .env import EVAL_SEED_START, ForestFlightEnv

Policy = Callable[[np.ndarray], np.ndarray]
_ROOT = Path(__file__).resolve().parent.parent


def load_fast_policy(policy_zip: str | Path) -> Policy:
    """Load a policy for flying: the C++ network if the library is built, else Python."""
    from .native import NativePolicy, library_path

    policy_zip = Path(policy_zip)
    if library_path() is None:
        from .policy import load_policy

        return load_policy(policy_zip)
    import sys

    sys.path.insert(0, str(_ROOT / "scripts"))
    from export_policy import export

    weights = _ROOT / "runs" / "weights" / (policy_zip.parent.name + "_" + policy_zip.stem + ".bin")
    if not weights.exists() or weights.stat().st_mtime < policy_zip.stat().st_mtime:
        import contextlib
        import io

        with contextlib.redirect_stdout(io.StringIO()):
            export(policy_zip, weights)
    return NativePolicy(weights)


class Ensemble:
    """Several policies flown as one.

    mode "mean":   average the members' actions.
    mode "medoid": fly the single member action closest to all the others. Unlike the
                   mean, this never invents an action no member proposed, which matters
                   when half the members want to pass a tree on the left and half on
                   the right.
    """

    def __init__(self, policies: Sequence[Policy], mode: str = "mean"):
        assert mode in ("mean", "medoid")
        self.policies, self.mode = list(policies), mode
        self.disagreement = 0.0  # spread of the members' last actions

    def __call__(self, obs: np.ndarray) -> np.ndarray:
        actions = np.stack([p(obs) for p in self.policies])
        self.disagreement = float(actions.std(axis=0).mean())
        if self.mode == "mean":
            return actions.mean(axis=0)
        distance = np.linalg.norm(actions[:, None, :] - actions[None, :, :], axis=2).sum(axis=1)
        return actions[int(np.argmin(distance))]


class BrakeMonitor:
    def __init__(
        self,
        env: ForestFlightEnv,
        corridor: float = 0.2,  # m either side of the direction of travel that must be clear
        margin: float = 0.15,  # m of extra distance kept in hand
        decel: float = 5.5,  # m/s^2 the braking controller is assumed to deliver
        reaction: float = 0.12,  # s before braking takes hold (tilting takes time)
        release_speed: float = 0.3,  # m/s below which control goes back to the policy
    ):
        self.env = env
        self.corridor, self.margin, self.decel = corridor, margin, decel
        self.reaction, self.release_speed = reaction, release_speed
        self._ctrl = CascadedController(env.params)
        angles = np.radians(env.params.beam_angles)
        self._beam_dirs = np.stack([np.cos(angles), np.sin(angles), np.zeros_like(angles)], axis=1)
        self.reset()

    def reset(self) -> None:
        self.braking = False
        self.interventions = 0
        self.brake_steps = 0
        self._hold = np.zeros(3)
        self._yaw = 0.0

    def clear_distance(self, sim) -> float:
        """Distance along the direction of travel to the nearest obstacle point in the corridor."""
        vel = sim.vel
        speed = math.hypot(vel[0], vel[1])
        if speed < 1e-6:
            return math.inf
        u = vel[:2] / speed
        pos, rot = sim.pos, sim.rot
        n = self.env.params.n_beams
        ranges = self.env.sense()[:n]
        dirs = self._beam_dirs @ rot.T
        hit = ranges < self.env.params.beam_range - 1e-6
        down = dirs[:, 2] < -1e-3
        ground = np.where(down, pos[2] / np.maximum(-dirs[:, 2], 1e-3), np.inf)
        hit &= ranges < ground - 0.15  # a tilted beam that only sees the ground is not an obstacle
        if not hit.any():
            return math.inf
        points = dirs[hit, :2] * ranges[hit, None]
        along = points @ u
        across = np.abs(points[:, 0] * u[1] - points[:, 1] * u[0])
        blocking = (along > 0.0) & (across < self.corridor)
        return float(along[blocking].min()) if blocking.any() else math.inf

    def stopping_distance(self, speed: float) -> float:
        return speed * self.reaction + speed * speed / (2.0 * self.decel)

    def update(self, sim) -> bool:
        """Decide who flies the next control step. True means the monitor is braking."""
        speed = math.hypot(sim.vel[0], sim.vel[1])
        if self.braking:
            if speed < self.release_speed:
                self.braking = False  # stopped: hand control back to the policy
        elif speed > self.release_speed and self.clear_distance(sim) < self.stopping_distance(speed) + self.margin:
            self.braking = True
            self.interventions += 1
            self._hold = sim.pos.copy()
            rot = sim.rot
            self._yaw = math.atan2(rot[1, 0], rot[0, 0])
        if self.braking:
            self.brake_steps += 1
        return self.braking

    def pilot(self, sim) -> np.ndarray:
        """Recovery function: hold the position where braking began, which brakes hard."""
        return self._ctrl(sim.pos, sim.vel, sim.rot, sim.omega, self._hold, target_yaw=self._yaw)


def fly_forests_assured(
    env: ForestFlightEnv,
    episodes: int,
    policy: Policy,
    monitor: BrakeMonitor | None = None,
    first_seed: int = EVAL_SEED_START,
) -> list[dict]:
    """Like evaluate.fly_forests, with an optional monitor that can take over."""
    records = []
    for k in range(episodes):
        obs, _ = env.reset(seed=first_seed + k, options={"forest_seed": first_seed + k})
        if monitor is not None:
            monitor.reset()
        steps = 0
        spread = []
        while True:
            steps += 1
            if monitor is not None and monitor.update(env.sim):
                obs, _, terminated, truncated, info = env.step_pilot(monitor.pilot)
            else:
                obs, _, terminated, truncated, info = env.step(policy(obs))
                if hasattr(policy, "disagreement"):
                    spread.append(policy.disagreement)
            if terminated or truncated:
                break
        records.append(
            {
                "forest_seed": first_seed + k,
                "success": bool(info["is_success"]),
                "crashed": bool(info["crashed"]),
                "out_of_bounds": bool(info["out_of_bounds"]),
                "timed_out": bool(truncated),
                "time": float(info["time"]),
                "interventions": monitor.interventions if monitor is not None else 0,
                "brake_fraction": monitor.brake_steps / steps if monitor is not None else 0.0,
                "disagreement": float(np.mean(spread)) if spread else 0.0,
            }
        )
    return records
