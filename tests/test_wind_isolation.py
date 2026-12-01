import sys
from pathlib import Path

import numpy as np
import pytest

from forest_flight.estimator import TiltWindEstimator, WindConsistencyMonitor


def test_tilt_wind_estimator_recovers_steady_hover_wind():
    """In steady hover tilted into a wind along +x, -thrust_horiz/weight points along +x."""
    est = TiltWindEstimator(motor_lag=0.0, smoothing=0.0)
    est.reset()
    # Vehicle leans toward -x (pitching nose up so body +z tilts toward -x to counter a +x wind):
    # body +x points slightly upward, so down = [-sin_t, 0, -cos_t].
    sin_t = 0.20
    cos_t = float(np.sqrt(1.0 - sin_t**2))
    obs = np.zeros(44, dtype=float)
    obs[3:6] = [-sin_t, 0.0, -cos_t]  # down in body frame
    # Hover thrust command = 1/cos_t - 1 so vertical thrust balances gravity
    obs[13 + 27] = (1.0 / cos_t) - 1.0
    est.update(obs)  # first step initializes spin
    w = est.update(obs)
    # Horizontal projection of -(thrust/weight)*[0,0,1] should be +0.20 along x (and orthogonal to down)
    assert abs(np.dot(w, obs[3:6])) < 1e-12
    assert np.isclose(w[0], sin_t, atol=1e-3)
    assert abs(w[1]) < 1e-12


def test_monitor_isolate_recovers_healthy_reference_or_primary_and_blanks_dual_fault():
    # Case 1: primary flipped, reference healthy -> isolates reference after warmup + confirm steps
    mon = WindConsistencyMonitor(
        threshold=0.15, trip_steps=2, warmup_steps=1, latch=True,
        fallback="isolate", isolate_margin=0.10, isolate_max_err=0.15, isolate_steps=2, isolate_warmup=4,
    )
    p = np.array([-0.20, 0.0, 0.0])
    r = np.array([0.20, 0.0, 0.0])
    a = np.array([0.18, 0.0, 0.0])
    # Step 1 (warmup) -> primary; steps 2-3 trip -> blank during isolate_warmup (steps 3, 4)
    assert np.allclose(mon.check(p, r, a), p)
    assert np.allclose(mon.check(p, r, a), p)
    out3 = mon.check(p, r, a)
    assert mon.tripped and mon.isolated is None and np.allclose(out3, 0.0)
    out4 = mon.check(p, r, a)
    assert mon.isolated is None and np.allclose(out4, 0.0)
    # Steps 5, 6 confirm reference
    out5 = mon.check(p, r, a)
    assert mon.isolated is None and np.allclose(out5, 0.0)
    out6 = mon.check(p, r, a)
    assert mon.isolated == "reference" and mon.isolate_step == 6 and np.allclose(out6, r)

    # Case 2: reference flipped, primary healthy -> isolates primary
    mon.reset()
    p_ok = np.array([0.20, 0.0, 0.0])
    r_bad = np.array([-0.20, 0.0, 0.0])
    for _ in range(6):
        out = mon.check(p_ok, r_bad, a)
    assert mon.tripped and mon.isolated == "primary" and np.allclose(out, p_ok)

    # Case 3: both corrupted (far from arbiter) -> stays safely blank
    mon.reset()
    p_bad = np.array([-0.20, 0.0, 0.0])
    r_bad2 = np.array([0.0, -0.25, 0.0])
    for _ in range(10):
        out = mon.check(p_bad, r_bad2, a)
    assert mon.tripped and mon.isolated is None and np.allclose(out, 0.0)


def test_monitor_isolate_requires_arbiter():
    mon = WindConsistencyMonitor(threshold=0.15, trip_steps=1, warmup_steps=0, fallback="isolate")
    with pytest.raises(AssertionError):
        mon.check(np.array([0.2, 0.0, 0.0]), np.array([-0.2, 0.0, 0.0]))


def test_milestone_28_builds_260_distinct_cells():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    import wind_isolation as m28

    policies = {g: [(f"{g}_{i}", "unused.zip") for i in range(10)] for g in m28.GROUPS}
    jobs = m28.jobs_for(policies)
    assert len(jobs) == 260 and len(set(jobs)) == 260
    assert sum(1 for g, *_ in jobs if g == m28.UNIFIED) == 200
    assert sum(1 for g, *_ in jobs if g == m28.BOTH_EST) == 60
