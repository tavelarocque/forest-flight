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


# ---------------------------------------------------------------- frames and units
# PX4 reports in NED (x north, y east, z down) with a FRD body (x forward, y right, z down).
# forest-flight works in its own world frame (x east towards the goal, y north, z up) with a
# FLU body. Gazebo's world frame is ENU, so forest-flight's world is Gazebo's divided by SCALE.
_NED_TO_ENU = np.array([[0.0, 1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, -1.0]])
_FLU_TO_FRD = np.diag([1.0, -1.0, -1.0])


def quat_to_matrix(w: float, x: float, y: float, z: float) -> np.ndarray:
    """Rotation matrix of a unit quaternion (body to world)."""
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
            [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
            [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)],
        ]
    )


def px4_to_ff(pos_ned, vel_ned, q_ned_frd, omega_frd, accel_frd, scale: float = SCALE):
    """PX4 state in world units to forest-flight state in Crazyflie units.

    Returns pos, vel (world frame), rot (FLU body to world), omega and specific force (FLU body).
    Lengths divide by scale, velocities by sqrt(scale), rates multiply by sqrt(scale),
    accelerations are unchanged (Froude scaling keeps g).
    """
    v = math.sqrt(scale)
    pos = _NED_TO_ENU @ np.asarray(pos_ned, dtype=float) / scale
    vel = _NED_TO_ENU @ np.asarray(vel_ned, dtype=float) / v
    rot = _NED_TO_ENU @ quat_to_matrix(*q_ned_frd) @ _FLU_TO_FRD
    omega = _FLU_TO_FRD @ np.asarray(omega_frd, dtype=float) * v
    accel = _FLU_TO_FRD @ np.asarray(accel_frd, dtype=float)
    return pos, vel, rot, omega, accel


def ff_to_ned_position(p_ff, scale: float = SCALE) -> np.ndarray:
    return _NED_TO_ENU @ (np.asarray(p_ff, dtype=float) * scale)  # the swap is its own inverse


def ff_to_ned_velocity(v_ff, scale: float = SCALE) -> np.ndarray:
    return _NED_TO_ENU @ (np.asarray(v_ff, dtype=float) * math.sqrt(scale))


def ff_yaw_to_ned(yaw_ff: float) -> float:
    """forest-flight yaw (from east, counter-clockwise) to PX4 yaw (from north, clockwise)."""
    return math.atan2(math.cos(yaw_ff), math.sin(yaw_ff))


def ff_rates_to_frd(rates_flu, scale: float = SCALE) -> np.ndarray:
    """Body rates commanded in Crazyflie units (FLU) to PX4 body rates (FRD, world units)."""
    return _FLU_TO_FRD @ np.asarray(rates_flu, dtype=float) / math.sqrt(scale)
