"""Animate the C++20 unified flight stack surviving a mid-flight sensor flip in windy dense forest.

    python scripts/demo_unified.py

Top-down view, side by side, both flown by the dependency-free C++20 unified stack
(NativePolicy + NativeUnifiedObsBuilder + NativeAccelWindEstimator + NativeWindEstimator
+ NativeTiltWindEstimator + NativeWindConsistencyMonitor). Both fly the same dense forest
(0.80 trees/m^2, 70 ms motor lag, 0.25 s^-1 linear drag, 20% wind) and suffer a mid-flight
accelerometer sign-flip at t = 1.5 s. On the left, the fault is unmonitored. On the right,
M30 three-way isolation (isolate_v2) detects the mismatch, blanks during verification,
isolates the healthy velocity-differenced reference, and reaches the goal.

Saves docs/figures/demo_unified.gif. Use --find N to scan forests starting at --seed.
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
from forest_flight.native import (  # noqa: E402
    NativeAccelWindEstimator,
    NativePolicy,
    NativeTiltWindEstimator,
    NativeUnifiedObsBuilder,
    NativeWindConsistencyMonitor,
    NativeWindEstimator,
)

WEIGHTS = ROOT / "cpp" / "weights" / "unified_run_15000.bin"


def fly_cpp_unified(
    policy: NativePolicy,
    seed: int,
    density: float,
    wind: float,
    flip_time: float,
    use_monitor: bool,
):
    """Fly one episode through the C++20 unified stack with a mid-flight IMU flip."""
    env = ForestFlightEnv(
        density=density,
        motor_lag=0.07,
        wind=wind,
        drag=0.25,
        action_history=8,
        velocity_history=8,
        wind_shown=True,
    )
    obs_env, _ = env.reset(seed=seed, options={"forest_seed": seed})
    rng = np.random.default_rng(seed + 1337)
    imu_bias = rng.normal(0.0, 0.2, size=3)

    acc = NativeAccelWindEstimator(motor_lag=0.07, smoothing=0.2)
    vel_est = NativeWindEstimator(motor_lag=0.07, smoothing=0.2)
    tilt_est = NativeTiltWindEstimator(motor_lag=0.07, smoothing=0.8)
    obs_builder = NativeUnifiedObsBuilder()
    mon = (
        NativeWindConsistencyMonitor(
            threshold=0.15,
            trip_steps=5,
            warmup_steps=10,
            latch=True,
            fallback="isolate",
            isolate_margin=0.12,
            isolate_max_err=0.13,
            isolate_steps=15,
            isolate_warmup=25,
            isolate_unlatch_err=0.20,
            isolate_unlatch_steps=15,
        )
        if use_monitor
        else None
    )

    n_beams = env.params.n_beams
    frames = []
    step = 0
    while True:
        t = step * 0.02
        rot = env.sim.rot
        vel_body = obs_env[0:3].astype(float) * 5.0
        ranges_norm = obs_env[13:40].astype(float)
        obs_cpp = obs_builder.build(
            vel_body, rot, env.sim.omega, env.sim.pos, env.goal, ranges_norm, np.zeros(3)
        )

        noisy_sf = env.specific_force + imu_bias + rng.normal(0.0, 0.3, size=3)
        w_primary = acc.update(obs_cpp, noisy_sf)
        if t >= flip_time:
            w_primary = -w_primary

        if mon is not None:
            w_ref = vel_est.update(obs_cpp)
            w_arb = tilt_est.update(obs_cpp)
            w_used = mon.check(w_primary, w_ref, w_arb)
            if not mon.tripped:
                status = "IMU primary"
            elif mon.isolated == "reference":
                status = "isolated: ref"
            elif mon.isolated == "primary":
                status = "isolated: IMU"
            else:
                status = "tripped: blank"
        else:
            w_used = w_primary
            status = "IMU flipped!" if t >= flip_time else "IMU primary"

        obs_cpp[-3:] = w_used
        yaw = float(np.arctan2(rot[1, 0], rot[0, 0]))
        frames.append((env.sim.pos[:2].copy(), yaw, ranges_norm[:n_beams].copy() * 4.0, t, status))

        act = policy(obs_cpp)
        obs_env, _, terminated, truncated, info = env.step(act)
        obs_builder.record_action(np.clip(act, -1.0, 1.0))
        step += 1
        if terminated or truncated:
            frames.append((env.sim.pos[:2].copy(), yaw, frames[-1][2], info["time"], status))
            break

    outcome = (
        "reached the goal"
        if info["is_success"]
        else "crashed"
        if info["crashed"]
        else "left the flight area"
        if info["out_of_bounds"]
        else "ran out of time"
    )
    isolated = mon.isolated if mon is not None else None
    trip_s = (mon.trip_step * 0.02) if (mon is not None and mon.trip_step is not None) else None
    return frames, f"{outcome} after {info['time']:.1f} s", bool(info["is_success"]), env, isolated, trip_s


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--weights", type=Path, default=WEIGHTS)
    parser.add_argument("--seed", type=int, default=37_000_001, help="forest seed")
    parser.add_argument("--density", type=float, default=0.80)
    parser.add_argument("--wind", type=float, default=0.20)
    parser.add_argument("--flip-time", type=float, default=1.5)
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "figures" / "demo_unified.gif")
    parser.add_argument("--show-seconds", type=float, default=9.0)
    parser.add_argument("--find", type=int, default=0, help="scan N forests starting at --seed")
    args = parser.parse_args()

    policy = NativePolicy(args.weights)

    if args.find:
        for seed in range(args.seed, args.seed + args.find):
            a = fly_cpp_unified(policy, seed, args.density, args.wind, args.flip_time, use_monitor=False)
            b = fly_cpp_unified(policy, seed, args.density, args.wind, args.flip_time, use_monitor=True)
            if (not a[2]) and b[2] and b[4] == "reference" and len(a[0]) >= 85:
                print(f"MATCH {seed}: unmonitored={a[1]} | monitored={b[1]} (trip={b[5]:.2f}s, iso={b[4]})")
        return

    flights = [
        fly_cpp_unified(policy, args.seed, args.density, args.wind, args.flip_time, use_monitor=False),
        fly_cpp_unified(policy, args.seed, args.density, args.wind, args.flip_time, use_monitor=True),
    ]
    titles = ["C++20 unified stack (unmonitored)", "C++20 unified stack + isolate_v2 monitor"]
    env = flights[0][3]
    angles = np.radians(np.asarray(env.params.beam_angles)[: env.params.n_beams])
    fan = np.abs(np.degrees(angles)) <= 60.0
    which = np.flatnonzero(fan)

    stride = 2  # 50 Hz sim, 25 fps GIF
    length = min(max(len(f[0]) for f in flights), int(args.show_seconds * 50))
    hold = 45

    fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.7))
    artists = []
    for ax, (frames, _, _, e, _, _), title in zip(axes, flights, titles):
        for tree in e.sim.trees:
            ax.add_patch(plt.Circle((tree.x, tree.y), tree.radius, color="#5c4026", alpha=0.9))
        ax.add_patch(plt.Circle(e.goal[:2], 0.4, color="#2ca02c", alpha=0.45))
        ax.scatter(0, 0, color="black", s=18, zorder=3)
        ax.axhline(Y_LIMIT, color="grey", lw=0.8, ls=":")
        ax.axhline(-Y_LIMIT, color="grey", lw=0.8, ls=":")
        ax.set_xlim(-1.2, 11.2)
        ax.set_ylim(-Y_LIMIT - 0.6, Y_LIMIT + 0.6)
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_title(title, fontsize=10.8, fontweight="bold")
        beams = [
            ax.plot([], [], color="#7fb2e5", lw=0.65, alpha=0.55, zorder=2, solid_capstyle="butt")[0]
            for _ in which
        ]
        (path,) = ax.plot([], [], color="#1f77b4", lw=2.0, zorder=4)
        (body,) = ax.plot([], [], marker="o", color="#0b3d6b", ms=4.0, zorder=5)
        badge = ax.text(
            0.02, 0.96, "", transform=ax.transAxes, ha="left", va="top", fontsize=9.0, fontweight="bold",
            bbox={"facecolor": "white", "edgecolor": "#cccccc", "alpha": 0.9, "pad": 2.5},
        )
        label = ax.text(
            0.5, 0.035, "", transform=ax.transAxes, ha="center", va="bottom", fontsize=10.2, fontweight="bold",
            bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.88, "pad": 2},
        )
        artists.append((frames, beams, path, body, badge, label))

    fig.suptitle(
        f"Dense forest (0.80 trees/m^2, 20% wind, 70 ms lag, drag 0.25 s^-1): IMU sign-flip at t = {args.flip_time:.1f} s (seed {args.seed})",
        fontsize=10.0, y=0.98,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.94))

    def draw(k: int):
        step = min(k * stride, length - 1)
        changed = []
        for (frames, beams, path, body, badge, label), (_, outcome, ok, _, _, _) in zip(artists, flights):
            j = min(step, len(frames) - 1)
            pos, yaw, ranges, t, status = frames[j]
            for line, i in zip(beams, which):
                r = ranges[i]
                end = pos + r * np.array([np.cos(yaw + angles[i]), np.sin(yaw + angles[i])])
                line.set_data([pos[0], end[0]], [pos[1], end[1]])
            trail = np.array([f[0] for f in frames[: j + 1]])
            path.set_data(trail[:, 0], trail[:, 1])
            body.set_data([pos[0]], [pos[1]])

            badge.set_text(f"t = {t:.1f} s | {status}")
            if "flipped" in status:
                badge.set_color("#d62728")
            elif "isolated: ref" in status:
                badge.set_color("#1a7f37")
            elif "tripped" in status:
                badge.set_color("#b36b00")
            else:
                badge.set_color("#222222")

            done = j == len(frames) - 1 or step == length - 1
            label.set_text(outcome if done else "")
            label.set_color("#1a7f37" if ok else "#d62728")
            if done:
                for line in beams:
                    line.set_data([], [])
            changed += beams + [path, body, badge, label]
        return changed

    total = (length + stride - 1) // stride + hold
    animation = FuncAnimation(fig, draw, frames=total, blit=False)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    animation.save(args.out, writer=PillowWriter(fps=25), dpi=80)
    print(f"saved {args.out} ({args.out.stat().st_size / 1e6:.2f} MB, {total} frames)")
    for title, (_, outcome, _, _, iso, trip_s) in zip(titles, flights):
        extra = f" (trip={trip_s:.2f}s, iso={iso})" if trip_s is not None else ""
        print(f"  {title}: {outcome}{extra}")


if __name__ == "__main__":
    main()
