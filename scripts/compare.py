"""Plot the learned policy and both classical pilots flying the same held-out forests.

    python scripts/compare.py --model policies/forest_v1.zip --density 0.15 --seeds 0 1 2 3
Saves compare.png.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from forest_flight.env import EVAL_SEED_START, ForestFlightEnv
from forest_flight.pilots import BlindPilot, GapPilot
from forest_flight.policy import load_policy


def fly(env, seed, policy=None, pilot_cls=BlindPilot):
    obs, _ = env.reset(options={"forest_seed": EVAL_SEED_START + seed})
    pilot = pilot_cls(env)
    path = [env.sim.pos]
    while True:
        if policy is not None:
            obs, _, term, trunc, info = env.step(policy(obs))
        else:
            obs, _, term, trunc, info = env.step_pilot(pilot)
        path.append(env.sim.pos)
        if term or trunc:
            return np.array(path), info


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--density", type=float, default=0.15)
    parser.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2, 3])
    parser.add_argument("--out", type=Path, default=Path("compare.png"))
    args = parser.parse_args()

    policy = load_policy(args.model)
    env = ForestFlightEnv(density=args.density)
    cols = 2
    rows = (len(args.seeds) + 1) // 2
    fig, axes = plt.subplots(rows, cols, figsize=(13, 4.6 * rows), squeeze=False)
    for ax, seed in zip(axes.ravel(), args.seeds):
        blind, blind_info = fly(env, seed)
        gap, gap_info = fly(env, seed, pilot_cls=GapPilot)
        learned, learned_info = fly(env, seed, policy)
        for t in env.sim.trees:
            ax.add_patch(plt.Circle((t.x, t.y), t.radius, color="#5c4026"))
        for path, info, color, name in (
            (blind, blind_info, "#d62728", "blind"),
            (gap, gap_info, "#ff7f0e", "classical"),
            (learned, learned_info, "#1f77b4", "learned"),
        ):
            outcome = "goal" if info["is_success"] else "crash" if info["crashed"] else "fail"
            ax.plot(path[:, 0], path[:, 1], color=color, lw=1.8, label=f"{name}: {outcome}, {info['time']:.1f} s")
            if not info["is_success"]:
                ax.scatter(*path[-1, :2], marker="x", s=90, color=color, zorder=4)
        ax.scatter(0, 0, color="black", s=30, zorder=3)
        ax.add_patch(plt.Circle(env.goal[:2], 0.4, color="#2ca02c", alpha=0.5))
        ax.set_xlim(-1, 11)
        ax.set_ylim(-5, 5)
        ax.set_aspect("equal")
        ax.set_title(f"held-out forest {seed}, {len(env.sim.trees)} trees")
        ax.legend(loc="upper left", fontsize=9)
    for ax in axes.ravel()[len(args.seeds):]:
        ax.axis("off")
    fig.suptitle(f"Top-down view at {args.density} trees per square metre. Start: black dot. Goal: green.")
    fig.tight_layout()
    fig.savefig(args.out, dpi=130)
    print(f"saved {args.out}")


if __name__ == "__main__":
    main()
