"""Pictures for the design document: renders of the vehicle and a forest, and plan drawings.

    MUJOCO_GL=egl python scripts/design_figures.py --policy policies/long_training/run_8900_ck_8.zip

(MUJOCO_GL=egl is for Linux without a display; leave it unset on macOS.)

The arms, motor pods and rotor discs in the renders are drawn for the picture only. The
simulator knows four thrust points and one collision cylinder. Everything else, the
forests, the flights, the range readings, comes from the same code the experiments use.

Outputs, all under docs/figures/:
    design_vehicle.png        the vehicle close up
    design_vehicle_plan.png   top view with dimensions
    design_forest.png         the vehicle part way through a dense forest, beams drawn
    design_sensing.png        the same instant from above: what each beam returns
    design_densities.png      one flight at each of the three test densities
    design_conditions.png     one dense forest flown in calm air, in wind, and with a blocked sensor
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import mujoco  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from forest_flight.env import BLOCKED_READING, START, SUCCESS_RADIUS, Y_LIMIT, ForestFlightEnv  # noqa: E402
from forest_flight.model import QuadParams, build_mjcf  # noqa: E402
from forest_flight.policy import load_policy  # noqa: E402

FIG = ROOT / "docs" / "figures"
BLUE, RED, ORANGE, GREEN, BROWN, GREY = "#1f77b4", "#d62728", "#ff7f0e", "#2ca02c", "#5c4026", "#8a8f98"
# The pictured forest is the first one from 30,000,000 on that fits the calm/wind/blocked pattern.
# Chosen on Nov 27, 2026, before milestone 25. Milestone 25 later drew its test forests from the same
# range, so the pictured forest may also sit in that test set. Nothing was tuned on it; it was only drawn.
FIRST_FOREST = 30_000_000
RECIPE = {"action_history": 8, "motor_lag": 0.07}  # how the current policies are flown
P = QuadParams()


# ----------------------------------------------------------------------------- 3D renders
def display_xml(trees=(), start=(0.0, 0.0, 1.0)) -> str:
    """The simulator's own model, with parts added that are only there to be looked at."""
    xml = build_mjcf(P, trees=trees, start=start)
    a = P.arm
    look = ['<geom type="capsule" fromto="{0} {1} 0 {2} {3} 0" size="0.0035" rgba="0.12 0.12 0.14 1" contype="0" conaffinity="0"/>'.format(a, -a, -a, a),
            '<geom type="capsule" fromto="{0} {0} 0 {1} {1} 0" size="0.0035" rgba="0.12 0.12 0.14 1" contype="0" conaffinity="0"/>'.format(a, -a),
            '<geom type="box" pos="0 0 0.001" size="0.017 0.013 0.003" rgba="0.10 0.32 0.22 1" contype="0" conaffinity="0"/>',
            '<geom type="box" pos="0 0 -0.008" size="0.016 0.009 0.004" rgba="0.55 0.57 0.62 1" contype="0" conaffinity="0"/>',
            '<geom type="box" pos="0.021 0 0.006" size="0.004 0.006 0.003" rgba="0.75 0.15 0.12 1" contype="0" conaffinity="0"/>']
    for (x, y) in P.rotor_xy:
        front = x > 0
        look.append(f'<geom type="cylinder" pos="{x} {y} 0.005" size="0.0045 0.007" rgba="0.75 0.76 0.78 1" contype="0" conaffinity="0"/>')
        look.append(f'<geom type="cylinder" pos="{x} {y} 0.0135" size="0.019 0.0006" '
                    f'rgba="{"0.95 0.55 0.15 0.55" if front else "0.25 0.30 0.38 0.50"}" contype="0" conaffinity="0"/>')
    xml = xml.replace('rgba="0.15 0.15 0.18 1"/>', 'rgba="0.45 0.55 0.70 0.16"/>\n      ' + "\n      ".join(look))
    xml = xml.replace('size="0.012" rgba="0.2 0.6 1 1"', 'size="0.012" rgba="0.2 0.6 1 0"')
    xml = xml.replace('offwidth="1280" offheight="720"', 'offwidth="1920" offheight="1200"')
    xml = xml.replace("</visual>", '  <quality shadowsize="4096" offsamples="8"/>\n    <rgba haze="0.86 0.90 0.95 1"/>\n  </visual>\n  <asset>\n'
                      '    <texture type="skybox" builtin="gradient" rgb1="0.62 0.76 0.93" rgb2="0.93 0.96 1.0" width="256" height="256"/>\n'
                      '    <texture name="grass" type="2d" builtin="checker" rgb1="0.30 0.42 0.26" rgb2="0.33 0.45 0.28" width="256" height="256"/>\n'
                      '    <material name="grass" texture="grass" texrepeat="1 1" texuniform="true" reflectance="0"/>\n  </asset>')
    xml = xml.replace('<geom name="ground" type="plane" size="0 0 1" rgba="0.30 0.42 0.26 1"/>',
                      '<geom name="ground" type="plane" size="0 0 1" material="grass"/>\n'
                      '    <light directional="true" pos="0 0 8" dir="0.35 0.25 -1" diffuse="0.55 0.55 0.52" castshadow="true"/>')
    return xml


def add_line(scene, a, b, radius, rgba) -> None:
    geom = scene.geoms[scene.ngeom]
    mujoco.mjv_initGeom(geom, mujoco.mjtGeom.mjGEOM_CAPSULE, np.zeros(3), np.zeros(3), np.zeros(9), np.asarray(rgba, dtype=np.float32))
    mujoco.mjv_connector(geom, mujoco.mjtGeom.mjGEOM_CAPSULE, radius, np.asarray(a, dtype=float), np.asarray(b, dtype=float))
    scene.ngeom += 1


def add_ball(scene, at, radius, rgba) -> None:
    geom = scene.geoms[scene.ngeom]
    mujoco.mjv_initGeom(geom, mujoco.mjtGeom.mjGEOM_SPHERE, np.full(3, radius), np.asarray(at, dtype=float), np.eye(3).ravel(),
                        np.asarray(rgba, dtype=np.float32))
    scene.ngeom += 1


def beam_ends(pos, rot, ranges, reach=None):
    """Where each horizontal beam ends, and whether it hit something."""
    out = []
    for angle, r in zip(P.beam_angles, ranges):
        theta = math.radians(angle)
        d = rot @ np.array([math.cos(theta), math.sin(theta), 0.0])
        out.append((pos + d * (r if reach is None else reach), r < P.beam_range - 1e-6, angle))
    return out


def render(model, data, lookat, distance, azimuth, elevation, extra=None, size=(1200, 1920)) -> np.ndarray:
    renderer = mujoco.Renderer(model, size[0], size[1])
    cam = mujoco.MjvCamera()
    cam.lookat[:], cam.distance, cam.azimuth, cam.elevation = lookat, distance, azimuth, elevation
    option = mujoco.MjvOption()
    option.flags[mujoco.mjtVisFlag.mjVIS_RANGEFINDER] = 0  # the beams are drawn by hand below, to their true ends
    renderer.update_scene(data, cam, scene_option=option)
    renderer.scene.flags[mujoco.mjtRndFlag.mjRND_SHADOW] = 0
    if extra is not None:
        extra(renderer.scene)
    image = renderer.render()
    renderer.close()
    return image


def vehicle_render() -> None:
    model = mujoco.MjModel.from_xml_string(display_xml(start=(0.0, 0.0, 0.16)))
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    pos, rot = data.qpos[:3].copy(), np.eye(3)

    def beams(scene):
        for end, _, angle in beam_ends(pos, rot, [0.0] * P.n_beams, reach=1.0):
            fan = abs(angle) <= 60
            tip = pos + (end - pos) * (0.13 if fan else 0.09)
            add_line(scene, pos, tip, 0.00035, (0.85, 0.15, 0.15, 0.7) if fan else (0.30, 0.30, 0.36, 0.6))

    image = render(model, data, pos + np.array([0.02, 0.0, -0.005]), 0.34, 146, -30, beams)
    plt.imsave(FIG / "design_vehicle.png", image)


def fly(env: ForestFlightEnv, policy, forest: int, stop_after: int | None = None):
    """Fly one forest. Returns the path, the outcome, and the environment where it stopped."""
    obs, _ = env.reset(seed=forest, options={"forest_seed": forest})
    path, outcome = [env.sim.pos.copy()], "ran out of time"
    for step in range(env.max_steps):
        obs, _, terminated, truncated, info = env.step(policy(obs))
        path.append(env.sim.pos.copy())
        if terminated or truncated:
            outcome = "reached the goal" if info["is_success"] else "crashed" if info["crashed"] else "left the area" if info["out_of_bounds"] else "ran out of time"
            break
        if stop_after is not None and step + 1 >= stop_after:
            outcome = "in flight"
            break
    return np.array(path), outcome


def forest_render(policy, forest: int, steps: int) -> dict:
    env = ForestFlightEnv(density=0.8, **RECIPE)
    path, _ = fly(env, policy, forest, stop_after=steps)
    sim = env.sim
    pos, rot, ranges = sim.pos.copy(), sim.rot.copy(), sim.ranges.copy()
    model = mujoco.MjModel.from_xml_string(display_xml(trees=sim.trees, start=START))
    data = mujoco.MjData(model)
    data.qpos[:] = sim.data.qpos
    mujoco.mj_forward(model, data)
    model.site_pos[mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_SITE, "goal")] = env.goal
    mujoco.mj_forward(model, data)
    ends = beam_ends(pos, rot, ranges)

    def extra(scene):
        for a, b in zip(path[:-1:2], path[2::2]):
            add_line(scene, a, b, 0.006, (0.12, 0.47, 0.71, 0.9))
        for end, hit, angle in ends:
            if abs(angle) > 60:
                continue
            add_line(scene, pos, end, 0.0035 if hit else 0.002, (0.85, 0.15, 0.15, 0.75) if hit else (1.0, 1.0, 1.0, 0.22))
            if hit:
                add_ball(scene, end, 0.022, (0.85, 0.15, 0.15, 1.0))

    heading = math.degrees(math.atan2(rot[1, 0], rot[0, 0]))
    lookat, distance, elevation = pos + rot @ np.array([0.9, 0.0, 0.0]) + np.array([0, 0, -0.3]), 2.7, -36

    def clear(azimuth: float) -> bool:
        """True if no trunk stands between the camera and the vehicle."""
        az, el = math.radians(azimuth), math.radians(elevation)
        cam = lookat - distance * np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
        seg = pos[:2] - cam[:2]
        for t in sim.trees:
            u = np.clip(np.dot(np.array([t.x, t.y]) - cam[:2], seg) / np.dot(seg, seg), 0.0, 1.0)
            if np.linalg.norm(cam[:2] + u * seg - np.array([t.x, t.y])) < t.radius + 0.12:
                return False
        return True

    azimuth = next((heading + off for off in (0, 15, -15, 30, -30, 45, -45, 60, -60, 80, -80) if clear(heading + off)), heading)
    image = render(model, data, lookat, distance, azimuth, elevation, extra)
    plt.imsave(FIG / "design_forest.png", image)
    return {"env": env, "pos": pos, "rot": rot, "ranges": ranges, "path": path, "ends": ends}


# ----------------------------------------------------------------------------- plan drawings
def style(ax, title=None) -> None:
    ax.set_aspect("equal")
    ax.set_xlim(-0.8, 10.8)
    ax.set_ylim(-5.0, 5.0)
    ax.set_xticks(range(0, 11, 2))
    ax.set_yticks(range(-4, 5, 2))
    ax.tick_params(labelsize=8)
    for y in (-Y_LIMIT, Y_LIMIT):
        ax.axhline(y, color=GREY, lw=0.8, ls=":")
    if title:
        ax.set_title(title, fontsize=9.5)


def draw_forest(ax, env) -> None:
    for t in env.sim.trees:
        ax.add_patch(plt.Circle((t.x, t.y), t.radius, color=BROWN, lw=0))
    ax.add_patch(plt.Circle(env.goal[:2], SUCCESS_RADIUS, color=GREEN, alpha=0.45, lw=0))
    ax.plot(*START[:2], "o", color="black", ms=4)


def draw_path(ax, path, outcome, colour=BLUE) -> None:
    ax.plot(path[:, 0], path[:, 1], color=colour, lw=1.6)
    if outcome != "reached the goal":
        ax.plot(path[-1, 0], path[-1, 1], "x", color=RED, ms=9, mew=2)


def vehicle_plan() -> None:
    fig, ax = plt.subplots(figsize=(6.2, 5.2))
    mm = 1000.0
    ax.add_patch(plt.Circle((0, 0), P.body_radius * mm, facecolor="#dfe7f3", edgecolor="#6f86a8", lw=1.2, ls="--"))
    for (x, y) in P.rotor_xy * mm:
        ax.plot([0, y * -1], [0, x], color="#222", lw=3, solid_capstyle="round")
        ax.add_patch(plt.Circle((-y, x), 19, facecolor=ORANGE if x > 0 else "#4b5563", alpha=0.45, lw=0))
        ax.add_patch(plt.Circle((-y, x), 4.5, color="#9aa0a8", lw=0))
    ax.add_patch(plt.Rectangle((-13, -17), 26, 34, color="#1f6f4a"))
    ax.annotate("", xy=(0, 62), xytext=(0, 22), arrowprops={"arrowstyle": "-|>", "color": RED, "lw": 1.6})
    ax.text(3, 50, "x, forward", fontsize=8.5, color=RED)
    ax.annotate("", xy=(-52, 0), xytext=(-18, 0), arrowprops={"arrowstyle": "-|>", "color": BLUE, "lw": 1.6})
    ax.text(-52, 4, "y, left", fontsize=8.5, color=BLUE)
    a = P.arm * mm
    ax.annotate("", xy=(a, -86), xytext=(-a, -86), arrowprops={"arrowstyle": "<|-|>", "color": "black", "lw": 0.9})
    ax.text(0, -98, f"{2 * a:.0f} mm between rotors, side to side and front to back", ha="center", fontsize=8.5)
    for sx in (-a, a):
        ax.plot([sx, sx], [-a, -90], color=GREY, lw=0.6)
    ax.annotate("", xy=(P.body_radius * mm * math.cos(math.radians(200)), P.body_radius * mm * math.sin(math.radians(200))), xytext=(0, 0),
                arrowprops={"arrowstyle": "-|>", "color": "#6f86a8", "lw": 0.9})
    ax.text(-104, -44, f"collision cylinder\nradius {P.body_radius * mm:.0f} mm", fontsize=8.5, color="#4a6386", ha="left")
    ax.text(72, a + 2, "front rotors", fontsize=8.5, color="#a85a00")
    ax.text(72, -a - 2, "rear rotors", fontsize=8.5, color="#374151")
    ax.text(72, a - 10, f"up to {P.max_thrust:.2f} N each", fontsize=8, color=GREY)
    ax.set_xlim(-112, 140)
    ax.set_ylim(-108, 84)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title(f"Top view. Mass {P.mass * mm:.0f} g, thrust-to-weight {4 * P.max_thrust / (P.mass * 9.81):.2f}", fontsize=10)
    fig.tight_layout()
    fig.savefig(FIG / "design_vehicle_plan.png", dpi=170, bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)


def sensing_plan(snap: dict) -> None:
    env, pos, ends, path = snap["env"], snap["pos"], snap["ends"], snap["path"]
    fig, ax = plt.subplots(figsize=(8.4, 5.0))
    draw_forest(ax, env)
    ax.plot(path[:, 0], path[:, 1], color=BLUE, lw=1.4)
    for end, hit, angle in ends:
        fan = abs(angle) <= 60
        ax.plot([pos[0], end[0]], [pos[1], end[1]], color=RED if hit else GREY, lw=1.0 if hit else 0.6, alpha=0.9 if hit else 0.55, ls="-" if fan else "--")
        if hit:
            ax.plot(end[0], end[1], "o", color=RED, ms=3)
    ax.plot(pos[0], pos[1], "o", color="black", ms=6)
    ax.plot([], [], color=RED, lw=1.0, marker="o", ms=3, label="beam with a return, drawn to where it hit")
    ax.plot([], [], color=GREY, lw=0.6, label="beam with nothing inside 4 m")
    ax.plot([], [], color=GREY, lw=0.6, ls="--", label="side and rear beams (dashed)")
    ax.plot([], [], color=BLUE, lw=1.4, label="path flown so far")
    ax.legend(fontsize=7.5, loc="upper left", frameon=True, framealpha=0.95)
    style(ax)
    ax.set_xlim(pos[0] - 3.2, pos[0] + 5.0)
    ax.set_ylim(pos[1] - 2.9, pos[1] + 2.9)
    ax.set_xticks([])
    ax.set_yticks([])
    hits = sum(hit for _, hit, angle in ends if abs(angle) <= 60)
    ax.set_title(f"One instant in dense forest, from above: {hits} of the 21 forward beams return a trunk", fontsize=10)
    fig.tight_layout()
    fig.savefig(FIG / "design_sensing.png", dpi=170, bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)


def densities(policy, forest: int) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(12.0, 4.2), sharey=True)
    for ax, density in zip(axes, (0.15, 0.50, 0.80)):
        env = ForestFlightEnv(density=density, **RECIPE)
        path, outcome = fly(env, policy, forest)
        draw_forest(ax, env)
        draw_path(ax, path, outcome)
        style(ax, f"{density:.2f} trees per m$^2$: {len(env.sim.trees)} trees, {outcome}")
        ax.set_xlabel("metres from the start", fontsize=8.5)
    axes[0].set_ylabel("metres", fontsize=8.5)
    fig.suptitle("The same start and goal at the three test densities. The policy trained on 0 to 0.20.", fontsize=10.5)
    fig.tight_layout()
    fig.savefig(FIG / "design_densities.png", dpi=170, bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)


def conditions(policy, forest: int) -> None:
    cases = [("calm air", {}), ("wind at 10% of weight", {"wind": 0.1}), ("left five beams blocked", {"fault": "blocked_left5", "fault_prob": 1.0})]
    fig, axes = plt.subplots(1, 3, figsize=(12.0, 4.2), sharey=True)
    for ax, (label, extra) in zip(axes, cases):
        env = ForestFlightEnv(density=0.8, **RECIPE, **extra)
        path, outcome = fly(env, policy, forest)
        draw_forest(ax, env)
        draw_path(ax, path, outcome)
        if "wind" in extra:
            w = env._wind_mean / np.linalg.norm(env._wind_mean)
            ax.annotate("", xy=(1.2 + 1.2 * w[0], 3.2 + 1.2 * w[1]), xytext=(1.2, 3.2), arrowprops={"arrowstyle": "-|>", "color": ORANGE, "lw": 2})
            ax.text(1.2, 3.75, "steady wind", fontsize=8, color="#a85a00", ha="center")
        style(ax, f"{label}: {outcome}")
        ax.set_xlabel("metres from the start", fontsize=8.5)
    axes[0].set_ylabel("metres", fontsize=8.5)
    fig.suptitle("One dense forest (0.80 trees per m$^2$), one policy, three conditions. Motor lag 70 ms in all three.", fontsize=10.5)
    fig.tight_layout()
    fig.savefig(FIG / "design_conditions.png", dpi=170, bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)


def pick_forest(policy, wanted: tuple[str, str, str], tries: int = 60) -> int:
    """The first picture forest where the three conditions end as wanted. Stated in the caption as picked."""
    cases = [{}, {"wind": 0.1}, {"fault": "blocked_left5", "fault_prob": 1.0}]
    for forest in range(FIRST_FOREST, FIRST_FOREST + tries):
        got = tuple(fly(ForestFlightEnv(density=0.8, **RECIPE, **extra), policy, forest)[1] for extra in cases)
        if got == wanted:
            return forest
    raise SystemExit(f"no forest in {tries} ended as {wanted}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--policy", default=str(ROOT / "policies" / "long_training" / "run_8900_ck_8.zip"))
    args = parser.parse_args()
    FIG.mkdir(parents=True, exist_ok=True)
    policy = load_policy(args.policy)
    vehicle_render()
    vehicle_plan()
    forest = pick_forest(policy, ("reached the goal", "crashed", "reached the goal"))
    print(f"forest {forest}: calm reaches the goal, wind crashes, blocked sensor reaches the goal")
    snap = forest_render(policy, forest, steps=95)
    sensing_plan(snap)
    densities(policy, forest)
    conditions(policy, forest)
    print("saved six pictures under", FIG)


if __name__ == "__main__":
    main()
