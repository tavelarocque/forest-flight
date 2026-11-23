import numpy as np
import pytest

from forest_flight import CascadedController, QuadParams, QuadSim, Tree


def fly(sim, ctrl, target, seconds):
    for _ in range(int(seconds / sim.params.timestep)):
        sim.step(ctrl(sim.pos, sim.vel, sim.rot, sim.omega, np.asarray(target, dtype=float)))


def test_mixer_round_trip():
    params = QuadParams()
    ctrl = CascadedController(params)
    thrusts = np.array([0.05, 0.08, 0.11, 0.06])
    assert np.allclose(ctrl.mix(params.mixer() @ thrusts), thrusts)


def test_hover_thrust_balances_gravity():
    sim = QuadSim()
    for _ in range(500):
        sim.step([sim.params.hover_thrust] * 4)
    assert np.allclose(sim.pos, [0, 0, 1], atol=1e-4)
    assert np.allclose(sim.vel, 0, atol=1e-4)


@pytest.mark.parametrize("spin_dir", [1.0, -1.0])
def test_rotor_layout_matches_mixer(spin_dir):
    """Ask for a pure yaw torque and check the simulated body turns the right way."""
    params = QuadParams()
    sim = QuadSim(params)
    ctrl = CascadedController(params)
    wrench = np.array([params.mass * 9.81, 0.0, 0.0, spin_dir * 2e-4])
    for _ in range(50):
        sim.step(ctrl.mix(wrench))
    assert np.sign(sim.omega[2]) == spin_dir
    assert abs(sim.omega[0]) < 1e-6 and abs(sim.omega[1]) < 1e-6


def test_controller_holds_hover():
    sim = QuadSim()
    ctrl = CascadedController(sim.params)
    fly(sim, ctrl, [0, 0, 1], 3.0)
    assert np.linalg.norm(sim.pos - [0, 0, 1]) < 0.02
    assert not sim.collided


def test_controller_recovers_from_a_push():
    sim = QuadSim()
    sim.reset(vel=[1.0, -0.5, 0.3])
    ctrl = CascadedController(sim.params)
    fly(sim, ctrl, [0, 0, 1], 4.0)
    assert np.linalg.norm(sim.pos - [0, 0, 1]) < 0.03
    assert np.linalg.norm(sim.vel) < 0.05


def test_controller_reaches_waypoint():
    sim = QuadSim()
    ctrl = CascadedController(sim.params)
    target = [1.0, -1.0, 1.5]
    fly(sim, ctrl, target, 4.0)
    assert np.linalg.norm(sim.pos - target) < 0.05
    assert np.linalg.norm(sim.vel) < 0.05
    assert not sim.collided


def test_flying_into_a_tree_registers_a_collision():
    sim = QuadSim(trees=[Tree(x=1.0, y=0.0, radius=0.2)])
    ctrl = CascadedController(sim.params)
    hit = False
    for _ in range(int(3.0 / sim.params.timestep)):
        sim.step(ctrl(sim.pos, sim.vel, sim.rot, sim.omega, np.array([2.0, 0.0, 1.0])))
        hit = hit or sim.collided
    assert hit
