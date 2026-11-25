import math

import numpy as np

from forest_flight import ForestFlightEnv, QuadSim, Tree
from forest_flight.assurance import BrakeMonitor, Ensemble, fly_forests_assured


def constant(action):
    return lambda obs: np.asarray(action, dtype=float)


def test_mean_ensemble_averages_and_reports_disagreement():
    ensemble = Ensemble([constant([1, 0, 0, 0]), constant([0, 0, 0, 0]), constant([-1, 0, 0, 0])])
    assert np.allclose(ensemble(np.zeros(44)), [0, 0, 0, 0])
    assert ensemble.disagreement > 0
    agree = Ensemble([constant([0.2, 0, 0, 0])] * 3)
    agree(np.zeros(44))
    assert agree.disagreement < 1e-12


def test_medoid_ensemble_never_invents_an_action():
    # Two members steer hard left, three steer hard right. The mean steers straight ahead,
    # into whatever they were all avoiding. The medoid picks one of the majority.
    left, right = [0, 0, 0, 1.0], [0, 0, 0, -1.0]
    members = [constant(left)] * 2 + [constant(right)] * 3
    assert np.allclose(Ensemble(members, "mean")(np.zeros(44)), [0, 0, 0, -0.2])
    assert np.allclose(Ensemble(members, "medoid")(np.zeros(44)), right)


def test_monitor_stopping_distance_is_reaction_plus_braking():
    monitor = BrakeMonitor(ForestFlightEnv(), decel=5.0, reaction=0.1)
    assert math.isclose(monitor.stopping_distance(2.0), 2.0 * 0.1 + 4.0 / 10.0)


def test_monitor_brakes_for_a_trunk_ahead_and_not_in_open_air():
    env = ForestFlightEnv()
    env.reset(options={"forest_seed": 0})
    monitor = BrakeMonitor(env)
    env.sim.reset(pos=(0, 0, 1), vel=(2.5, 0, 0))
    assert not monitor.update(env.sim)  # empty field: nothing to stop for

    env.sim = QuadSim(env.params, trees=[Tree(x=1.0, y=0.0, radius=0.2)], start=(0, 0, 1))
    env.sim.reset(pos=(0, 0, 1), vel=(2.5, 0, 0))
    monitor.reset()
    assert math.isclose(monitor.clear_distance(env.sim), 0.8, abs_tol=0.02)
    assert monitor.update(env.sim) and monitor.interventions == 1
    for _ in range(100):  # the recovery controller brings the vehicle to a near stop
        env.step_pilot(monitor.pilot)
        if not monitor.update(env.sim):
            break
    assert not monitor.braking
    assert math.hypot(*env.sim.vel[:2]) < monitor.release_speed


def test_assured_flight_records_one_row_per_forest():
    env = ForestFlightEnv(density=0.0)
    records = fly_forests_assured(env, 2, Ensemble([constant([0, 0, 0, 0])] * 2))
    assert len(records) == 2 and all(r["timed_out"] for r in records)  # hovering never arrives
    assert all(r["disagreement"] == 0.0 for r in records)
