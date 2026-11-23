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
