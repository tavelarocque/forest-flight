import sys
from pathlib import Path

import numpy as np

from forest_flight.estimator import WindConsistencyMonitor


def test_monitor_passes_consistent_estimates_and_ignores_single_spikes():
    mon = WindConsistencyMonitor(threshold=0.15, trip_steps=3, warmup_steps=5)
    p = np.array([0.10, -0.05, 0.0])
    r = np.array([0.12, -0.04, 0.0])
    for _ in range(10):
        out = mon.check(p, r)
        assert np.allclose(out, p) and not mon.tripped
    # Two bad steps (< trip_steps=3) followed by a good step must not trip
    bad = np.array([-0.20, 0.15, 0.0])
    mon.check(bad, r)
    mon.check(bad, r)
    assert not mon.tripped
    mon.check(p, r)
    assert not mon.tripped


def test_monitor_trips_and_latches_after_consecutive_disagreement():
    mon = WindConsistencyMonitor(threshold=0.15, trip_steps=3, warmup_steps=2, latch=True)
    p = np.array([0.20, 0.0, 0.0])
    r = np.array([-0.20, 0.0, 0.0])
    # Warm-up steps 1 and 2 do not trip
    assert np.allclose(mon.check(p, r), p)
    assert np.allclose(mon.check(p, r), p)
    assert not mon.tripped
    # Steps 3, 4, 5 trip on step 5
    mon.check(p, r)
    mon.check(p, r)
    assert not mon.tripped
    out = mon.check(p, r)
    assert mon.tripped and mon.trip_step == 5 and np.allclose(out, 0.0)
    # Latched even if estimates later agree
    assert np.allclose(mon.check(r, r), 0.0) and mon.tripped


def test_milestone_24_builds_280_distinct_cells():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    import wind_monitor as m24

    policies = {g: [(f"{g}_{i}", "unused.zip") for i in range(10)] for g in m24.GROUPS}
    jobs = m24.jobs_for(policies)
    assert len(jobs) == 280 and len(set(jobs)) == 280
    assert sum(1 for g, *_ in jobs if g == m24.HISTORY) == 20
