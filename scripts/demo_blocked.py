"""Animate two policies flying the same forest with the same blocked range beams.

    python scripts/demo_blocked.py

Top-down view, side by side. On the left a policy trained in the usual way, on the right
one trained with blocked beams. Both have their five leftmost beams stuck on 0.2 m. The
beams are drawn as each policy receives them, with the stuck ones in red.

Saves docs/figures/demo_blocked.gif. Use --find to list forests where the two differ.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FuncAnimation, PillowWriter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from forest_flight.env import Y_LIMIT, ForestFlightEnv  # noqa: E402
from forest_flight.policy import load_policy  # noqa: E402

BEFORE = ROOT / "policies" / "staged" / "run_2300_ck_12.zip"
AFTER = ROOT / "policies" / "blocked_training" / "run_3600_ck_13.zip"


def fly(policy, seed: int, density: float, fault: str):
    """One flight. Returns the frames (position, heading, readings), the outcome and the environment."""
    env = ForestFlightEnv(density=density, fault=fault)
    obs, _ = env.reset(seed=seed, options={"forest_seed": seed})
    n = env.params.n_beams
    frames = []
    while True:
        rot = env.sim.rot
        frames.append((env.sim.pos[:2].copy(), float(np.arctan2(rot[1, 0], rot[0, 0])), env.sense()[:n].copy()))
        obs, _, terminated, truncated, info = env.step(policy(obs))
        if terminated or truncated:
            frames.append((env.sim.pos[:2].copy(), frames[-1][1], frames[-1][2]))
            break
    outcome = ("reached the goal" if info["is_success"] else "crashed" if info["crashed"]
               else "left the flight area" if info["out_of_bounds"] else "ran out of time")
    return frames, f"{outcome} after {info['time']:.1f} s", bool(info["is_success"]), env


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--before", type=Path, default=BEFORE)
    parser.add_argument("--after", type=Path, default=AFTER)
    parser.add_argument("--seed", type=int, default=11_000_000, help="forest seed")
    parser.add_argument("--density", type=float, default=0.15)
    parser.add_argument("--fault", default="blocked_left5")
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "figures" / "demo_blocked.gif")
    parser.add_argument("--show-seconds", type=float, default=8.0, help="flight time drawn before the ending is shown")
    parser.add_argument("--find", type=int, default=0, help="list this many forests, starting at --seed, with both outcomes")
    args = parser.parse_args()
    before, after = load_policy(args.before), load_policy(args.after)

    if args.find:
        for seed in range(args.seed, args.seed + args.find):
            a, b = fly(before, seed, args.density, args.fault), fly(after, seed, args.density, args.fault)
            print(f"{seed}: before {a[1]:<34} after {b[1]}")
        return

    flights = [fly(before, args.seed, args.density, args.fault), fly(after, args.seed, args.density, args.fault)]
    titles = ["Trained as before", "Trained with blocked beams"]
    env = flights[0][3]
    angles = np.radians(np.asarray(env.params.beam_angles)[: env.params.n_beams])
    fan = np.abs(np.degrees(angles)) <= 60.0
    blocked = env._blocked[: env.params.n_beams]
    stride = 2  # 50 steps a second flown, 25 frames a second drawn
    length = min(max(len(f[0]) for f in flights), int(args.show_seconds * 50))
    hold = 40  # frames to rest on the ending

    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.6))
    artists = []
    for ax, (frames, _, _, e), title in zip(axes, flights, titles):
        for t in e.sim.trees:
            ax.add_patch(plt.Circle((t.x, t.y), t.radius, color="#5c4026"))
        ax.add_patch(plt.Circle(e.goal[:2], 0.4, color="#2ca02c", alpha=0.45))
        ax.scatter(0, 0, color="black", s=18, zorder=3)
        ax.axhline(Y_LIMIT, color="grey", lw=0.8, ls=":")
        ax.axhline(-Y_LIMIT, color="grey", lw=0.8, ls=":")
        ax.set_xlim(-1.2, 11.2)
        ax.set_ylim(-Y_LIMIT - 0.6, Y_LIMIT + 0.6)
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_title(title, fontsize=11)
        beams = [ax.plot([], [], color="#d62728" if blocked[i] else "#7fb2e5", lw=3.2 if blocked[i] else 0.6,
                         alpha=1.0 if blocked[i] else 0.55, zorder=6 if blocked[i] else 2, solid_capstyle="butt")[0]
                 for i in range(len(angles)) if fan[i]]
        (path,) = ax.plot([], [], color="#1f77b4", lw=2.0, zorder=4)
        (body,) = ax.plot([], [], marker="o", color="#0b3d6b", ms=3.5, zorder=5)
        label = ax.text(0.5, 0.035, "", transform=ax.transAxes, ha="center", va="bottom", fontsize=10.5, fontweight="bold",
                        bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.85, "pad": 2})
        artists.append((frames, beams, path, body, label))
    fig.suptitle("Same forest, same fault: the five leftmost range beams are stuck on 0.2 m (red)", fontsize=10.5, y=0.98)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    which = np.flatnonzero(fan)

    def draw(k: int):
        step = min(k * stride, length - 1)
        changed = []
        for (frames, beams, path, body, label), (_, outcome, ok, _) in zip(artists, flights):
            j = min(step, len(frames) - 1)
            pos, yaw, ranges = frames[j]
            for line, i in zip(beams, which):
                r = ranges[i]
                end = pos + r * np.array([np.cos(yaw + angles[i]), np.sin(yaw + angles[i])])
                line.set_data([pos[0], end[0]], [pos[1], end[1]])
            trail = np.array([f[0] for f in frames[: j + 1]])
            path.set_data(trail[:, 0], trail[:, 1])
            body.set_data([pos[0]], [pos[1]])
            done = j == len(frames) - 1 or step == length - 1
            label.set_text(outcome if done else "")
            label.set_color("#2ca02c" if ok else "#d62728")
            if done:
                for line in beams:
                    line.set_data([], [])
            changed += beams + [path, body, label]
        return changed

    total = (length + stride - 1) // stride + hold
    animation = FuncAnimation(fig, draw, frames=total, blit=False)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    animation.save(args.out, writer=PillowWriter(fps=25), dpi=80)
    print(f"saved {args.out}  ({args.out.stat().st_size / 1e6:.1f} MB, {total} frames)")
    for title, (_, outcome, _, _) in zip(titles, flights):
        print(f"  {title}: {outcome}")


if __name__ == "__main__":
    main()
