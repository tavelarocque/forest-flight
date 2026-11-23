"""Random forest generator. Same seed, same forest."""
from __future__ import annotations

import math
from typing import Sequence

import numpy as np

from .model import Tree


def generate_forest(
    seed: int,
    density: float = 0.15,
    x_range: tuple[float, float] = (1.0, 11.0),
    y_range: tuple[float, float] = (-4.0, 4.0),
    radius_range: tuple[float, float] = (0.08, 0.25),
    height: float = 3.0,
    min_gap: float = 0.6,
    keep_clear: Sequence[tuple[float, float, float]] = (),
    max_attempts_per_tree: int = 200,
) -> list[Tree]:
    """Scatter trees uniformly at random over a rectangle.

    density: trees per square metre.
    min_gap: smallest allowed space between two trunks, so a path always fits through.
    keep_clear: (x, y, radius) circles that must stay empty, for the start and the goal.

    Placement uses rejection sampling: propose a random tree, keep it only if it breaks
    no rule. If the area is too crowded to place a tree, it is skipped, so a very high
    density returns fewer trees than requested.
    """
    rng = np.random.default_rng(seed)
    area = (x_range[1] - x_range[0]) * (y_range[1] - y_range[0])
    wanted = int(round(density * area))

    trees: list[Tree] = []
    for _ in range(wanted):
        for _ in range(max_attempts_per_tree):
            x = rng.uniform(*x_range)
            y = rng.uniform(*y_range)
            r = rng.uniform(*radius_range)
            if any(math.hypot(x - cx, y - cy) < cr + r for cx, cy, cr in keep_clear):
                continue
            if any(math.hypot(x - t.x, y - t.y) < t.radius + r + min_gap for t in trees):
                continue
            trees.append(Tree(x=x, y=y, radius=r, height=height))
            break
    return trees
