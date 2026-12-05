"""Milestone 34: forest-flight forests and sensing on PX4's x500 in Gazebo.

The x500 is about 75 times heavier and 6 times wider than the Crazyflie forest-flight
models, so the PX4 world is the forest-flight world scaled up. Every length is multiplied
by SCALE. Gravity stays the same, so by Froude scaling velocities grow by sqrt(SCALE),
times by sqrt(SCALE) and angular rates shrink by sqrt(SCALE). Thrust is already a
fraction of hover thrust, so it does not change. The pilots never see PX4 units: every
reading is converted back into Crazyflie units before they get it, and every command
is converted forward afterwards. See docs/prereg_m34.md.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from .model import QuadParams

SCALE = 5.0
LENGTH = SCALE
VELOCITY = math.sqrt(SCALE)
TIME = math.sqrt(SCALE)
RATE = 1.0 / math.sqrt(SCALE)

# The airframe flown is sim_models/x500_lidar_2d_ff: PX4's x500 with the stock 2D lidar's
# sensor settings, but mounted over the body centre instead of 0.12 m ahead, and with
# 1083 rays over +-135.25 degrees instead of 1080 over +-135, so the rays fall exactly
# 0.25 degrees apart. Every forest-flight beam angle (multiples of 6 degrees, and 90 and
# 135) is then exactly one lidar ray, measured from the same point forest-flight measures
# from, and never the first or last ray (Gazebo's first ray proved unreliable). Amendment 1
# in docs/prereg_m34.md says why.
LIDAR_FORWARD = 0.0  # m, PX4 world units
LIDAR_SAMPLES = 1083
LIDAR_MIN_ANGLE = -math.radians(135.25)
LIDAR_MAX_ANGLE = math.radians(135.25)
LIDAR_MAX_RANGE = 30.0

# Gazebo renders a wide GPU lidar as several separate views. The rays lying exactly on the
# seams at -135 and -45 degrees return another direction's range (found by check 1, Dec 5,
# 2026: the -135 ray reads what is at -45). A beam whose own ray is a seam ray reads the
# next ray towards the nose instead, 0.25 degrees away.
SEAM_DEGREES = (-135.0, -45.0)

PX4_ROOT = Path.home() / "CODE" / "PX4-Autopilot"
PX4_DEFAULT_WORLD = PX4_ROOT / "Tools" / "simulation" / "gz" / "worlds" / "default.sdf"


def tree_sdf(i: int, x: float, y: float, radius: float, height: float) -> str:
    """One static tree trunk, already in PX4 world units."""
    return (
        f'    <model name="tree_{i}"><static>true</static>'
        f"<pose>{x:.6f} {y:.6f} {height / 2:.6f} 0 0 0</pose>"
        f'<link name="link"><collision name="c"><geometry><cylinder><radius>{radius:.6f}</radius>'
        f"<length>{height:.6f}</length></cylinder></geometry></collision>"
        f'<visual name="v"><geometry><cylinder><radius>{radius:.6f}</radius><length>{height:.6f}</length>'
        "</cylinder></geometry><material><ambient>0.36 0.25 0.15 1</ambient><diffuse>0.36 0.25 0.15 1</diffuse>"
        "</material></visual></link></model>\n"
    )


def forest_world_sdf(trees, name: str, extra: str = "", scale: float = SCALE) -> str:
    """PX4's default world with forest-flight trees added, every length times scale.

    trees: the Tree list from a reset ForestFlightEnv (env.sim.trees). name: the world name,
    which must match the file name PX4 is told to load.
    """
    base = PX4_DEFAULT_WORLD.read_text(encoding="utf-8-sig")
    assert base.count('<world name="default">') == 1 and base.count("</world>") == 1
    base = base.replace('<world name="default">', f'<world name="{name}">')
    body = "".join(
        tree_sdf(i, t.x * scale, t.y * scale, t.radius * scale, t.height * scale) for i, t in enumerate(trees)
    )
    return base.replace("</world>", body + extra + "  </world>")


def lidar_to_beams(
    ranges: np.ndarray,
    altitude: float,
    params: QuadParams = QuadParams(),
    scale: float = SCALE,
) -> np.ndarray:
    """Turn one x500_lidar_2d_ff scan into forest-flight's beams, in Crazyflie units.

    ranges: the scan in PX4 world units, lidar order (right to left), LIDAR_SAMPLES rays
    from LIDAR_MIN_ANGLE to LIDAR_MAX_ANGLE. Rays that hit nothing may be inf or above
    the lidar's maximum. altitude: height of the vehicle centre above the ground in PX4
    world units, used for the down beam.

    Each horizontal beam is the lidar ray at exactly its angle (or, on a Gazebo seam, the
    next ray towards the nose), divided by scale and clipped at the beam range. A beam outside the lidar's field of view (only the one
    pointing straight back) reads the beam range.
    """
    ranges = np.asarray(ranges, dtype=float)
    assert len(ranges) == LIDAR_SAMPLES, len(ranges)
    step = (LIDAR_MAX_ANGLE - LIDAR_MIN_ANGLE) / (LIDAR_SAMPLES - 1)
    out = np.full(params.n_ranges, params.beam_range)
    for i, deg in enumerate(params.beam_angles):
        a = math.radians(deg)
        if a < LIDAR_MIN_ANGLE - 1e-9 or a > LIDAR_MAX_ANGLE + 1e-9:
            continue  # the rear beam: no lidar ray points there
        k = int(round((a - LIDAR_MIN_ANGLE) / step))
        assert abs(LIDAR_MIN_ANGLE + k * step - a) < 1e-9  # an exact ray, not the nearest one
        if any(abs(deg - seam) < 1e-9 for seam in SEAM_DEGREES):
            k += 1 if deg < 0 else -1  # step off the seam, towards the nose
        r = ranges[k]
        if math.isfinite(r) and r < LIDAR_MAX_RANGE - 1e-6:
            out[i] = min(r / scale, params.beam_range)
    if params.down_beam:
        out[-1] = min(max(altitude, 0.0) / scale, params.beam_range)
    return out
