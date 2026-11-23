"""Score a pilot on held-out forests. Policies and classical pilots share one harness."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np

from .env import EVAL_SEED_START, ForestFlightEnv
from .pilots import BlindPilot, GapPilot  # noqa: F401  (re-exported)


@dataclass(frozen=True)
class Results:
    episodes: int
    success: float  # fraction of episodes that reached the goal
    crashed: float  # fraction that hit a tree or the ground
    out_of_bounds: float  # fraction that left the flight volume
    timed_out: float  # fraction that ran out of time
    mean_time: float  # mean flight time of the successful episodes, s

    def row(self, label: str) -> str:
        t = f"{self.mean_time:5.1f}" if self.success > 0 else "    -"
        return (
            f"{label:<22}{100 * self.success:8.1f}{100 * self.crashed:9.1f}"
            f"{100 * self.out_of_bounds:8.1f}{100 * self.timed_out:9.1f}{t:>10}"
        )


HEADER = f"{'pilot':<22}{'success%':>8}{'crash%':>9}{'out%':>8}{'timeout%':>9}{'time (s)':>10}"


def fly_forests(
    env: ForestFlightEnv,
    episodes: int,
    policy: Callable[[np.ndarray], np.ndarray] | None = None,
    pilot: Callable | None = None,
    first_seed: int = EVAL_SEED_START,
) -> list[dict]:
    """Fly `episodes` held-out forests and return one record per forest.

    Each record has forest_seed, success, crashed, out_of_bounds, timed_out and time.
    Keeping the per-forest outcomes is what allows paired comparisons between pilots.
    """
    assert (policy is None) != (pilot is None), "give exactly one of policy or pilot"
    records = []
    for k in range(episodes):
        obs, _ = env.reset(seed=first_seed + k, options={"forest_seed": first_seed + k})
        if pilot is not None and hasattr(pilot, "reset"):
            pilot.reset()
        while True:
            if policy is not None:
                obs, _, terminated, truncated, info = env.step(policy(obs))
            else:
                obs, _, terminated, truncated, info = env.step_pilot(pilot)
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
            }
        )
    return records


def summarize(records: list[dict]) -> Results:
    n = len(records)
    times = [r["time"] for r in records if r["success"]]
    return Results(
        episodes=n,
        success=sum(r["success"] for r in records) / n,
        crashed=sum(r["crashed"] for r in records) / n,
        out_of_bounds=sum(r["out_of_bounds"] for r in records) / n,
        timed_out=sum(r["timed_out"] for r in records) / n,
        mean_time=float(np.mean(times)) if times else float("nan"),
    )


def evaluate(
    env: ForestFlightEnv,
    episodes: int,
    policy: Callable[[np.ndarray], np.ndarray] | None = None,
    pilot: Callable | None = None,
    first_seed: int = EVAL_SEED_START,
) -> Results:
    """Fly `episodes` held-out forests. Give either a policy (obs -> action) or a pilot."""
    return summarize(fly_forests(env, episodes, policy=policy, pilot=pilot, first_seed=first_seed))
