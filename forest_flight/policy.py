"""Load a trained policy as a plain function from observation to action."""
from __future__ import annotations

from pathlib import Path
from typing import Callable

import numpy as np


def load_policy(path: str | Path) -> Callable[[np.ndarray], np.ndarray]:
    """Return policy(obs) -> action using the deterministic (mean) action.

    The two schedule objects are replaced on load because they are pickled functions,
    which do not survive a change of Python version. They only matter for training.
    """
    import torch
    from stable_baselines3 import PPO  # imported here so flying classical pilots needs no torch

    torch.set_num_threads(1)  # the network is tiny: extra threads only add overhead

    model = PPO.load(
        path,
        device="cpu",
        custom_objects={"lr_schedule": lambda _: 3e-4, "clip_range": lambda _: 0.2},
    )
    return lambda obs: model.predict(obs, deterministic=True)[0]


class RecurrentPolicy:
    """Stateful wrapper around a RecurrentPPO policy with explicit episode resets."""

    def __init__(self, model, *, reset_every_step: bool = False) -> None:
        self._model = model
        self._reset_every_step = bool(reset_every_step)
        self._states = None
        self._episode_start = np.ones((1,), dtype=bool)

    def reset(self) -> None:
        self._states = None
        self._episode_start = np.ones((1,), dtype=bool)

    def __call__(self, obs: np.ndarray) -> np.ndarray:
        if self._reset_every_step:
            action, _ = self._model.predict(
                obs,
                state=None,
                episode_start=np.ones((1,), dtype=bool),
                deterministic=True,
            )
            return action
        action, self._states = self._model.predict(
            obs,
            state=self._states,
            episode_start=self._episode_start,
            deterministic=True,
        )
        self._episode_start = np.zeros((1,), dtype=bool)
        return action


def load_recurrent_policy(
    path: str | Path,
    *,
    reset_every_step: bool = False,
) -> RecurrentPolicy:
    """Load a RecurrentPPO policy as a stateful callable with `.reset()`."""
    import torch
    from sb3_contrib import RecurrentPPO

    torch.set_num_threads(1)

    model = RecurrentPPO.load(
        path,
        device="cpu",
        custom_objects={"lr_schedule": lambda _: 3e-4, "clip_range": lambda _: 0.2},
    )
    return RecurrentPolicy(model, reset_every_step=reset_every_step)
