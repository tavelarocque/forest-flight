"""Tests for M30 tightened three-way fault isolation and unlatching."""
import numpy as np

from forest_flight.estimator import WindConsistencyMonitor


def test_isolate_unlatches_when_latched_channel_diverges():
    """If isolate_unlatch_err is set, a channel that later diverges from the arbiter unlatches to blank."""
    mon = WindConsistencyMonitor(
        threshold=0.15,
        trip_steps=2,
        warmup_steps=0,
        latch=True,
        fallback="isolate",
        isolate_margin=0.12,
        isolate_max_err=0.13,
        isolate_steps=3,
        isolate_warmup=2,
        isolate_unlatch_err=0.20,
        isolate_unlatch_steps=3,
    )
    bad_p = np.array([-0.20, 0.0, 0.0])
    good_r = np.array([0.20, 0.0, 0.0])
    arb = np.array([0.20, 0.0, 0.0])

    # Trip and isolate onto reference
    for _ in range(5):
        out = mon.check(bad_p, good_r, arbiter=arb)
    assert mon.tripped
    assert mon.isolated == "reference"
    assert mon.ever_isolated == "reference"
    assert np.allclose(out, good_r)

    # Now reference drifts far from arbiter for 2 steps: still latched
    bad_r = np.array([0.50, 0.0, 0.0])
    for _ in range(2):
        out = mon.check(bad_p, bad_r, arbiter=arb)
    assert mon.isolated == "reference"
    assert mon.unlatch_count == 0

    # Third consecutive bad step unlatches back to blank
    out = mon.check(bad_p, bad_r, arbiter=arb)
    assert mon.isolated is None
    assert mon.unlatch_count == 1
    assert mon.ever_isolated == "reference"
    assert np.allclose(out, np.zeros(3))


def test_isolate_permanent_latch_preserved_when_unlatch_none():
    """Default isolate_unlatch_err=None keeps M28 permanent latching unchanged."""
    mon = WindConsistencyMonitor(
        threshold=0.15,
        trip_steps=2,
        warmup_steps=0,
        latch=True,
        fallback="isolate",
        isolate_margin=0.10,
        isolate_max_err=0.15,
        isolate_steps=2,
        isolate_warmup=0,
    )
    p = np.array([-0.20, 0.0, 0.0])
    r = np.array([0.20, 0.0, 0.0])
    arb = np.array([0.20, 0.0, 0.0])
    for _ in range(4):
        mon.check(p, r, arbiter=arb)
    assert mon.isolated == "reference"

    # Even if reference later diverges, permanent latch stays locked
    for _ in range(20):
        out = mon.check(p, np.array([0.80, 0.0, 0.0]), arbiter=arb)
    assert mon.isolated == "reference"
    assert mon.unlatch_count == 0
    assert np.allclose(out, np.array([0.80, 0.0, 0.0]))


def test_isolate_reset_clears_unlatch_and_ever_isolated():
    """reset() clears unlatch_count and ever_isolated cleanly."""
    mon = WindConsistencyMonitor(
        threshold=0.15,
        trip_steps=1,
        warmup_steps=0,
        fallback="isolate",
        isolate_steps=1,
        isolate_warmup=0,
        isolate_unlatch_err=0.20,
        isolate_unlatch_steps=1,
    )
    mon.check(np.array([-0.2, 0.0, 0.0]), np.array([0.2, 0.0, 0.0]), arbiter=np.array([0.2, 0.0, 0.0]))
    assert mon.isolated == "reference"
    mon.check(np.array([-0.2, 0.0, 0.0]), np.array([0.6, 0.0, 0.0]), arbiter=np.array([0.2, 0.0, 0.0]))
    assert mon.isolated is None
    assert mon.unlatch_count == 1
    assert mon.ever_isolated == "reference"

    mon.reset()
    assert not mon.tripped
    assert mon.isolated is None
    assert mon.ever_isolated is None
    assert mon.unlatch_count == 0
