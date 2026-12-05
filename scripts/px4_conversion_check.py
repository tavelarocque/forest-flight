"""Milestone 34, check 1: does a forest converted to Gazebo read the same as in MuJoCo?

For 5 check forests (seeds 39,900,000 to 39,900,004, never used for scoring) and 10 fixed
poses in each, a static copy of the flown lidar (sim_models/lidar_2d_v2_ff: 1083 rays,
mounted over the body centre, Amendment 1) is placed in the scaled Gazebo
forest at the pose the x500's lidar would have. Its scan is mapped onto forest-flight's
beams with forest_flight.px4.lidar_to_beams and compared with MuJoCo's own beams for the
vehicle at the same (unscaled) pose.

Pass rule (docs/prereg_m34.md, as amended): within 0.05 m, in Crazyflie units, on every
beam that hits a tree in MuJoCo, and at least 3.95 m on every beam that hits nothing. The
180 degree beam is excluded, because no lidar ray points there (it is declared in the
setup as always reading 4 m). Beams whose ray passes within half a lidar ray width
(0.125 degrees) of a trunk's edge are reported separately and not scored: at that
distance from a silhouette a rendered lidar ray and an exact ray can disagree on hit or
miss (Amendment 1).

    .venv/bin/python scripts/px4_conversion_check.py
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from forest_flight.env import ForestFlightEnv  # noqa: E402
from forest_flight.px4 import (  # noqa: E402
    LIDAR_FORWARD,
    LIDAR_MAX_ANGLE,
    LIDAR_MIN_ANGLE,
    PX4_ROOT,
    SCALE,
    forest_world_sdf,
    lidar_to_beams,
)

CHECK_SEEDS = [(39_900_000, 0.30), (39_900_001, 0.15), (39_900_002, 0.30), (39_900_003, 0.15), (39_900_004, 0.30)]
POSES = 10
TOL = 0.05  # m, Crazyflie units
OUT = ROOT / "results" / "m34_px4"

PROBE = """    <model name="probe"><static>true</static><pose>{x} {y} {z} 0 0 {yaw}</pose>
      <link name="link"><sensor name="probe_lidar" type="gpu_lidar"><topic>probe_scan</topic>
        <ray><scan><horizontal><samples>1083</samples><resolution>1</resolution>
        <min_angle>{amin!r}</min_angle><max_angle>{amax!r}</max_angle></horizontal></scan>
        <range><min>0.1</min><max>30</max><resolution>0.01</resolution></range>
        <noise><type>gaussian</type><mean>0.0</mean><stddev>0.001</stddev></noise></ray>
        <always_on>1</always_on><update_rate>30</update_rate><visualize>false</visualize></sensor></link></model>
"""


def gz_env() -> dict[str, str]:
    """The environment PX4's Gazebo needs, without activating PX4's Python."""
    script = PX4_ROOT / ".venv" / "bin" / "px4-gz-env.sh"
    out = subprocess.run(["/bin/zsh", "-c", f'source "{script}"; env -0'], capture_output=True, check=True).stdout
    env = dict(item.split("=", 1) for item in out.decode().split("\0") if "=" in item)
    gz = PX4_ROOT / "Tools" / "simulation" / "gz"
    env["GZ_IP"] = "127.0.0.1"
    env["GZ_SIM_RESOURCE_PATH"] = f"{ROOT / 'sim_models'}:{gz / 'models'}:{gz / 'worlds'}"
    env["GZ_SIM_SERVER_CONFIG_PATH"] = str(gz / "server.config")
    return env


def run(cmd: list[str], env: dict[str, str], timeout: float = 30.0) -> str:
    return subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=timeout).stdout


def probe_pose(x: float, y: float, z: float, yaw: float) -> tuple[float, float, float, float]:
    """Where the x500's lidar sits when the vehicle centre is at (x, y, z) in Crazyflie units."""
    return (
        x * SCALE + LIDAR_FORWARD * math.cos(yaw),
        y * SCALE + LIDAR_FORWARD * math.sin(yaw),
        z * SCALE,
        yaw,
    )


def read_scan(env: dict[str, str]) -> np.ndarray:
    text = run(["gz", "topic", "-e", "-t", "/probe_scan", "-n", "3", "--json-output"], env, timeout=60.0)
    last = json.loads([line for line in text.splitlines() if line.strip()][-1])
    return np.array([float(r) if not isinstance(r, str) else math.inf for r in last["ranges"]])


RAY_WIDTH = math.radians(0.25)


def edge_margin(trees, x: float, y: float, a: float) -> float:
    """Angular distance, in lidar ray widths, from the ray at world angle a to the nearest trunk edge."""
    best = math.inf
    for t in trees:
        dx, dy = t.x - x, t.y - y
        dist = math.hypot(dx, dy)
        if dist <= t.radius or dist * SCALE > 30.0:
            continue
        half = math.asin(t.radius / dist)
        off = abs((a - math.atan2(dy, dx) + math.pi) % (2 * math.pi) - math.pi)
        if off < math.pi / 2:
            best = min(best, abs(off - half) / RAY_WIDTH)
    return best


def choose_poses(trees, seed: int, body_radius: float) -> list[tuple[float, float, float, float]]:
    rng = np.random.default_rng(seed + 31337)
    poses = []
    while len(poses) < POSES:
        x, y = rng.uniform(1.5, 8.5), rng.uniform(-3.5, 3.5)
        if all(math.hypot(x - t.x, y - t.y) > t.radius + body_radius + 0.1 for t in trees):
            poses.append((float(x), float(y), 1.0, float(rng.uniform(-math.pi, math.pi))))
    return poses


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    env = gz_env()
    rows = []
    for seed, density in CHECK_SEEDS:
        ff = ForestFlightEnv(density=density)
        ff.reset(seed=seed, options={"forest_seed": seed})
        trees = ff.sim.trees
        params = ff.params
        rear = [i for i, a in enumerate(params.beam_angles) if abs(a) > 135.0 + 1e-9]
        poses = choose_poses(trees, seed, params.body_radius)
        name = f"check_{seed}"
        px, py, pz, pyaw = probe_pose(*poses[0])
        world = forest_world_sdf(trees, name, PROBE.format(x=px, y=py, z=pz, yaw=pyaw, amin=LIDAR_MIN_ANGLE, amax=LIDAR_MAX_ANGLE))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / f"{name}.sdf"
            path.write_text(world)
            server = subprocess.Popen(
                ["gz", "sim", "-s", "-r", str(path)],
                env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            try:
                deadline = time.time() + 120.0
                while f"/world/{name}/clock" not in run(["gz", "topic", "-l"], env) and time.time() < deadline:
                    time.sleep(1.0)
                for k, (x, y, z, yaw) in enumerate(poses):
                    px, py, pz, pyaw = probe_pose(x, y, z, yaw)
                    req = (
                        f'name: "probe" position {{x: {px} y: {py} z: {pz}}} '
                        f"orientation {{x: 0 y: 0 z: {math.sin(pyaw / 2)} w: {math.cos(pyaw / 2)}}}"
                    )
                    run(["gz", "service", "-s", f"/world/{name}/set_pose", "--reqtype", "gz.msgs.Pose",
                         "--reptype", "gz.msgs.Boolean", "--timeout", "5000", "--req", req], env)
                    time.sleep(0.5)
                    scan = read_scan(env)
                    gz_beams = lidar_to_beams(scan, altitude=z * SCALE, params=params)
                    ff.sim.reset(pos=(x, y, z), yaw=yaw)
                    mj = ff.sim.ranges
                    horiz = len(params.beam_angles)
                    graze = [i for i in range(horiz) if i not in rear
                             and edge_margin(trees, x, y, yaw + math.radians(params.beam_angles[i])) < 0.5]
                    hits = [i for i in range(horiz) if mj[i] < params.beam_range - 1e-6 and i not in rear and i not in graze]
                    misses = [i for i in range(horiz) if mj[i] >= params.beam_range - 1e-6 and i not in rear and i not in graze]
                    hit_err = [abs(float(gz_beams[i] - mj[i])) for i in hits]
                    row = {
                        "seed": seed, "density": density, "pose": k, "x": x, "y": y, "z": z, "yaw": yaw,
                        "n_hit": len(hits), "max_hit_error": max(hit_err) if hit_err else 0.0,
                        "hits_within_tol": int(sum(e <= TOL for e in hit_err)),
                        "n_miss": len(misses), "misses_reading_open": int(sum(gz_beams[i] >= 3.95 for i in misses)),
                        "n_graze": len(graze), "graze_agree": int(sum(
                            (mj[i] < params.beam_range - 1e-6 and abs(float(gz_beams[i] - mj[i])) <= TOL)
                            or (mj[i] >= params.beam_range - 1e-6 and gz_beams[i] >= 3.95) for i in graze)),
                        "rear_hit_in_mujoco": bool(any(mj[i] < params.beam_range - 1e-6 for i in rear)),
                        "down_error": abs(float(gz_beams[-1] - mj[-1])),
                        "mujoco": [round(float(v), 4) for v in mj], "gazebo": [round(float(v), 4) for v in gz_beams],
                    }
                    rows.append(row)
                    print(f"{seed} pose {k}: {row['hits_within_tol']}/{row['n_hit']} hits within {TOL} m "
                          f"(max error {row['max_hit_error']:.3f}), {row['misses_reading_open']}/{row['n_miss']} open beams read open",
                          flush=True)
            finally:
                server.terminate()
                try:
                    server.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    server.kill()
                subprocess.run(["pkill", "-f", f"gz sim -s -r {path}"], check=False)
                time.sleep(2.0)
    with open(OUT / "conversion_check.jsonl", "w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    n_hit = sum(r["n_hit"] for r in rows)
    ok_hit = sum(r["hits_within_tol"] for r in rows)
    n_miss = sum(r["n_miss"] for r in rows)
    ok_miss = sum(r["misses_reading_open"] for r in rows)
    worst = max(r["max_hit_error"] for r in rows)
    passed = ok_hit == n_hit and ok_miss == n_miss
    lines = [
        "# Milestone 34, check 1: forest conversion",
        "",
        f"5 check forests (seeds 39,900,000 to 39,900,004), {POSES} poses each, {len(rows)} poses in all.",
        f"Beams that hit a tree in MuJoCo: {ok_hit} of {n_hit} within {TOL} m in Gazebo (worst error {worst:.3f} m).",
        f"Beams that hit nothing in MuJoCo: {ok_miss} of {n_miss} read at least 3.95 m in Gazebo.",
        f"Grazing beams (within half a ray width of a trunk edge, not scored): {sum(r['n_graze'] for r in rows)}, "
        f"of which {sum(r['graze_agree'] for r in rows)} agreed anyway.",
        f"Poses where the excluded rear beam hit a tree in MuJoCo: {sum(r['rear_hit_in_mujoco'] for r in rows)}.",
        f"Largest down-beam error: {max(r['down_error'] for r in rows):.4f} m.",
        "",
        f"Result: {'PASS' if passed else 'FAIL'} (pass rule: every scored tree hit within {TOL} m and every scored open beam at least 3.95 m).",
    ]
    (OUT / "conversion_check.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
