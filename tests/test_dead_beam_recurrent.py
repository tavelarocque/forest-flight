"""Tests for Milestone 33 RecurrentPPO wrapper and harness setup."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from sb3_contrib import RecurrentPPO

from forest_flight.env import ForestFlightEnv
from forest_flight.policy import load_recurrent_policy


def _make_env() -> ForestFlightEnv:
    return ForestFlightEnv(
        density=0.15,
        motor_lag=0.07,
        wind=0.10,
        drag=0.25,
        fault="centre5",
        action_history=8,
        velocity_history=8,
        wind_shown=True,
    )


def test_recurrent_policy_save_load_reset_and_ablation(tmp_path: Path):
    env = _make_env()
    assert env.observation_space.shape == (96,)
    model = RecurrentPPO(
        "MlpLstmPolicy",
        env,
        n_steps=16,
        batch_size=16,
        n_epochs=1,
        policy_kwargs={
            "lstm_hidden_size": 32,
            "n_lstm_layers": 1,
            "enable_critic_lstm": True,
            "net_arch": {"pi": [32], "vf": [32]},
            "log_std_init": -1.0,
        },
        seed=123,
        device="cpu",
    )
    policy_path = tmp_path / "rec_policy.zip"
    model.save(policy_path)

    stateful = load_recurrent_policy(policy_path, reset_every_step=False)
    stateless = load_recurrent_policy(policy_path, reset_every_step=True)

    # Collect a short sequence of observations.
    obs, _ = env.reset(seed=7, options={"forest_seed": 5000})
    obs_seq = [obs.copy()]
    for _ in range(8):
        obs, _, term, trunc, _ = env.step(np.array([0.02, 0.1, 0.2, 0.0], dtype=np.float32))
        obs_seq.append(obs.copy())
        if term or trunc:
            break

    # Two stateful rollouts separated by .reset() must be bit-for-bit identical.
    stateful.reset()
    acts_a = [stateful(o) for o in obs_seq]
    stateful.reset()
    acts_b = [stateful(o) for o in obs_seq]
    for a, b in zip(acts_a, acts_b):
        np.testing.assert_allclose(a, b, atol=0.0, rtol=0.0)

    # First step must match between stateful and reset_every_step, while later steps diverge.
    stateless.reset()
    acts_s = [stateless(o) for o in obs_seq]
    np.testing.assert_allclose(acts_a[0], acts_s[0], atol=0.0, rtol=0.0)
    max_later_diff = max(float(np.max(np.abs(a - b))) for a, b in zip(acts_a[1:], acts_s[1:]))
    assert max_later_diff > 1e-6


def test_m33_harness_config_and_seed_ranges():
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    import dead_beam_recurrent as m33

    assert m33.TEST_FORESTS == 38_000_000
    assert len(m33.SHARED_CELLS) == 9
    assert len(m33.REC_CELLS) == 10
    assert m33.C5_RESET in m33.REC_CELLS
    assert m33.C5_RESET not in m33.SHARED_CELLS
    assert m33.CELL_SPEC[m33.C5_RESET][3] is True
    for c in m33.SHARED_CELLS:
        assert m33.CELL_SPEC[c][3] is False
