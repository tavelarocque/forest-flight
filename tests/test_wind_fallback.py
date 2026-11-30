import sys
from pathlib import Path

import numpy as np
import pytest

from forest_flight.estimator import WindConsistencyMonitor


def test_monitor_reference_fallback_switches_to_live_reference_when_tripped():
    mon = WindConsistencyMonitor(threshold=0.15, trip_steps=3, warmup_steps=2, latch=True, fallback="reference")
    p = np.array([0.20, 0.0, 0.0])
    r1 = np.array([-0.20, 0.05, 0.0])
    # Warm-up steps 1 and 2 return primary
    assert np.allclose(mon.check(p, r1), p)
    assert np.allclose(mon.check(p, r1), p)
    assert not mon.tripped
    # Steps 3, 4, 5 trip on step 5 and return live reference
    mon.check(p, r1)
    mon.check(p, r1)
    assert not mon.tripped
    out = mon.check(p, r1)
    assert mon.tripped and mon.trip_step == 5 and np.allclose(out, r1)
    # Subsequent latched steps return updated live reference, not stale value or zeros
    r2 = np.array([-0.12, 0.09, 0.0])
    out2 = mon.check(r2, r2)
    assert mon.tripped and np.allclose(out2, r2)


def test_monitor_rejects_unknown_fallback():
    with pytest.raises(AssertionError):
        WindConsistencyMonitor(fallback="invalid")


def test_milestone_27_builds_260_distinct_cells():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    import wind_fallback as m27

    policies = {g: [(f"{g}_{i}", "unused.zip") for i in range(10)] for g in m27.GROUPS}
    jobs = m27.jobs_for(policies)
    assert len(jobs) == 260 and len(set(jobs)) == 260
    assert sum(1 for g, *_ in jobs if g == m27.UNIFIED) == 180
    assert sum(1 for g, *_ in jobs if g == m27.BOTH_EST) == 80
