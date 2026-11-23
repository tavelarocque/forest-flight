"""Builds the MuJoCo model: a Crazyflie-scale quadrotor, a fan of range sensors, and trees.

The model is generated as an MJCF string so that the physical parameters live in one
place (QuadParams) and the controller's mixer is guaranteed to match the simulated
rotor layout.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Sequence

import numpy as np

GRAVITY = 9.81


@dataclass(frozen=True)
class QuadParams:
    """Physical parameters. Defaults approximate a Crazyflie 2.x nano quadrotor."""

    mass: float = 0.027  # kg
    inertia: tuple[float, float, float] = (1.657e-5, 1.666e-5, 2.926e-5)  # kg m^2
    arm: float = 0.0325  # rotor x and y offset from the centre of mass, m
    max_thrust: float = 0.15  # per rotor, N (thrust-to-weight is about 2.3)
    yaw_coeff: float = 0.006  # rotor drag torque per newton of thrust, m
    body_radius: float = 0.065  # collision cylinder radius, m
    # Horizontal range beams, as angles from the nose in degrees (positive is left).
    # Default: a forward fan of 21 beams across 120 degrees, plus 5 beams for the sides
    # and rear. A fan this dense is needed because a thin trunk can sit unseen in the gap
    # between two beams: at 6 degree spacing a 16 cm trunk is caught by about 1.5 m,
    # while a ring of 8 beams (45 degree spacing) would miss it until 0.2 m.
    beam_angles: tuple[float, ...] = (
        *range(-60, 61, 6),
        90.0, 135.0, 180.0, -135.0, -90.0,
    )
    down_beam: bool = True  # one extra beam pointing straight down
    beam_range: float = 4.0  # maximum sensor range, m
    timestep: float = 0.002  # s (500 Hz physics and control)
    integrator: str = "implicitfast"  # MuJoCo integrator; "RK4" is about 3x slower

    @property
    def rotor_xy(self) -> np.ndarray:
        """Rotor positions in the body frame (x forward, y left), order FR, BR, BL, FL."""
        a = self.arm
        return np.array([[a, -a], [-a, -a], [-a, a], [a, a]])

    @property
    def rotor_spin(self) -> np.ndarray:
        """Sign of the yaw reaction torque each rotor produces. Neighbours alternate."""
        return np.array([1.0, -1.0, 1.0, -1.0])

    @property
    def n_beams(self) -> int:
        return len(self.beam_angles)

    @property
    def n_ranges(self) -> int:
        return self.n_beams + (1 if self.down_beam else 0)

    @property
    def hover_thrust(self) -> float:
        """Thrust each rotor must produce to hold the vehicle level and still."""
        return self.mass * GRAVITY / 4.0

    def mixer(self) -> np.ndarray:
        """4x4 matrix A with [total thrust, torque x, torque y, torque z] = A @ rotor thrusts."""
        x, y = self.rotor_xy[:, 0], self.rotor_xy[:, 1]
        return np.vstack(
            [
                np.ones(4),  # every rotor pushes along body z
                y,  # a rotor on the left (+y) rolls the body about +x
                -x,  # a rotor at the front (+x) pitches the nose up, about -y
                self.rotor_spin * self.yaw_coeff,
            ]
        )


@dataclass(frozen=True)
class Tree:
    x: float
    y: float
    radius: float
    height: float = 3.0


def _fmt(values: Iterable[float]) -> str:
    return " ".join(f"{v:.6g}" for v in values)


def build_mjcf(
    params: QuadParams = QuadParams(),
    trees: Sequence[Tree] = (),
    start: Sequence[float] = (0.0, 0.0, 1.0),
) -> str:
    """Return the full MJCF document as a string."""
    rotor_sites, motors = [], []
    for i, ((x, y), spin) in enumerate(zip(params.rotor_xy, params.rotor_spin)):
        rotor_sites.append(
            f'<site name="rotor{i}" pos="{_fmt((x, y, 0))}" size="0.012" rgba="0.2 0.6 1 1"/>'
        )
        # gear = force along the site z axis plus a reaction torque about it
        motors.append(
            f'<motor name="motor{i}" site="rotor{i}" '
            f'gear="0 0 1 0 0 {spin * params.yaw_coeff:.6g}" '
            f'ctrllimited="true" ctrlrange="0 {params.max_thrust:.6g}"/>'
        )

    beam_sites, sensors = [], []
    for k, angle in enumerate(params.beam_angles):
        theta = math.radians(angle)
        # a rangefinder measures along its site's +z axis
        axis = (math.cos(theta), math.sin(theta), 0.0)
        beam_sites.append(f'<site name="beam{k}" zaxis="{_fmt(axis)}" size="0.004"/>')
        sensors.append(f'<rangefinder name="range{k}" site="beam{k}"/>')
    if params.down_beam:
        beam_sites.append('<site name="beam_down" zaxis="0 0 -1" size="0.004"/>')
        sensors.append('<rangefinder name="range_down" site="beam_down"/>')

    tree_geoms = [
        f'<geom name="tree{i}" type="cylinder" pos="{_fmt((t.x, t.y, t.height / 2))}" '
        f'size="{_fmt((t.radius, t.height / 2))}" rgba="0.36 0.25 0.15 1"/>'
        for i, t in enumerate(trees)
    ]

    nl = "\n      "
    return f"""<mujoco model="forest_flight">
  <option timestep="{params.timestep:.6g}" integrator="{params.integrator}" gravity="0 0 {-GRAVITY}"/>
  <visual>
    <global offwidth="1280" offheight="720"/>
    <headlight ambient="0.4 0.4 0.4" diffuse="0.6 0.6 0.6"/>
  </visual>
  <worldbody>
    <geom name="ground" type="plane" size="0 0 1" rgba="0.30 0.42 0.26 1"/>
    <site name="goal" pos="0 0 -10" size="0.2" rgba="0.2 1 0.4 0.45"/>
    {nl.join(tree_geoms)}
    <body name="quad" pos="{_fmt(start)}">
      <freejoint name="quad_free"/>
      <inertial pos="0 0 0" mass="{params.mass:.6g}" diaginertia="{_fmt(params.inertia)}"/>
      <geom name="quad_body" type="cylinder" size="{params.body_radius:.6g} 0.012" rgba="0.15 0.15 0.18 1"/>
      {nl.join(rotor_sites)}
      {nl.join(beam_sites)}
    </body>
  </worldbody>
  <actuator>
    {nl.join(motors)}
  </actuator>
  <sensor>
    {nl.join(sensors)}
  </sensor>
</mujoco>
"""
