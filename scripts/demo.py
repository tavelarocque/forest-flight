"""Milestone 1 demo: the hand-written controller flies a waypoint route between trees.

Usage:
    python scripts/demo.py            # print the flight log
    python scripts/demo.py --plot     # also save demo.png (needs matplotlib)
"""
from __future__ import annotations

import argparse

import numpy as np

from forest_flight import CascadedController, QuadSim, generate_forest

START = (0.0, 0.0, 1.0)
# A fixed route. The forest keeps a small clear circle around each waypoint, but the
# controller is blind: it flies straight legs and does not use the range sensors. With
# seed 0 the legs happen to miss every trunk. Try --seed 1 to watch it crash. Making
# the vehicle choose its own path from the sensors is the next milestone.
ROUTE = [(0.0, 0.0, 1.0), (2.2, 0.9, 1.2), (4.6, -1.1, 1.2), (6.8, 1.6, 1.4), (9.0, 0.0, 1.0)]
SECONDS_PER_LEG = 3.5


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plot", action="store_true", help="save demo.png")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    trees = generate_forest(
        seed=args.seed, x_range=(1.0, 8.0), keep_clear=[(*wp[:2], 0.6) for wp in ROUTE]
    )
    sim = QuadSim(trees=trees, start=START)
    ctrl = CascadedController(sim.params)

    path, min_range, crashed = [sim.pos], np.inf, False
    print(f"{len(trees)} trees, seed {args.seed}")
    print(f"{'leg':>3} {'target':>20} {'error (cm)':>11} {'min range reading (m)':>21}")
    for leg, target in enumerate(ROUTE):
        leg_min = np.inf
        for _ in range(int(SECONDS_PER_LEG / sim.params.timestep)):
            sim.step(ctrl(sim.pos, sim.vel, sim.rot, sim.omega, np.asarray(target)))
            path.append(sim.pos)
            leg_min = min(leg_min, sim.ranges[: sim.params.n_beams].min())
            crashed = crashed or sim.collided
        err = np.linalg.norm(sim.pos - target) * 100
        min_range = min(min_range, leg_min)
        print(f"{leg:>3} {str(target):>20} {err:>11.2f} {leg_min:>21.2f}")
    print(f"flight time {sim.time:.1f} s, crashed: {crashed}, smallest range reading {min_range:.2f} m")

    if args.plot:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        path_arr = np.array(path)
        fig, ax = plt.subplots(figsize=(10, 5))
        for t in trees:
            ax.add_patch(plt.Circle((t.x, t.y), t.radius, color="#5c4026"))
        ax.plot(path_arr[:, 0], path_arr[:, 1], color="#1f77b4", lw=1.8, label="flown path")
        route = np.array(ROUTE)
        ax.scatter(route[:, 0], route[:, 1], color="#d62728", zorder=3, label="waypoints")
        ax.set_aspect("equal")
        ax.set_xlabel("x (m)")
        ax.set_ylabel("y (m)")
        ax.set_title("Top-down view: hand-written controller flying a fixed route")
        ax.legend(loc="upper right")
        fig.tight_layout()
        fig.savefig("demo.png", dpi=150)
        print("saved demo.png")


if __name__ == "__main__":
    main()
