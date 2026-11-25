"""Small statistics helpers for reporting results across forests and across seeds."""
from __future__ import annotations

import math

import numpy as np


def wilson_interval(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% interval for a success rate measured on n trials.

    Unlike the simple plus-or-minus formula it stays sensible near 0% and 100%.
    """
    if n == 0:
        return 0.0, 1.0
    p = successes / n
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def bootstrap_mean_interval(values, n_resamples: int = 10_000, seed: int = 0) -> tuple[float, float]:
    """95% percentile bootstrap interval for the mean of a small sample (here: seeds)."""
    values = np.asarray(values, dtype=float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(values), size=(n_resamples, len(values)))
    means = values[idx].mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def _ranks(values) -> np.ndarray:
    """Ranks starting at 1, with tied values sharing the average of their ranks."""
    values = np.asarray(values, dtype=float)
    order = np.argsort(values, kind="stable")
    ranks = np.empty(len(values))
    i = 0
    while i < len(values):
        j = i
        while j + 1 < len(values) and values[order[j + 1]] == values[order[i]]:
            j += 1
        ranks[order[i : j + 1]] = (i + j) / 2.0 + 1.0
        i = j + 1
    return ranks


def spearman(x, y) -> float:
    """Rank correlation: +1 if the two orderings agree, -1 if reversed, 0 if unrelated.

    Returns nan when either input has no variation, since a ranking is then undefined.
    """
    rx, ry = _ranks(x), _ranks(y)
    if rx.std() == 0.0 or ry.std() == 0.0:
        return float("nan")
    return float(np.corrcoef(rx, ry)[0, 1])


def paired_counts(a, b) -> tuple[int, int, int, int]:
    """Compare two pilots on the same forests.

    Returns (both succeeded, only a succeeded, only b succeeded, both failed). The two
    middle numbers carry all the evidence about which pilot is better.
    """
    a, b = np.asarray(a, dtype=bool), np.asarray(b, dtype=bool)
    return int((a & b).sum()), int((a & ~b).sum()), int((~a & b).sum()), int((~a & ~b).sum())


def auc(scores, positive) -> float:
    """Chance that a randomly chosen positive case has a higher score than a negative one.

    0.5 means the score carries no information. 1.0 means it separates the two perfectly.
    """
    scores, positive = np.asarray(scores, dtype=float), np.asarray(positive, dtype=bool)
    pos, neg = scores[positive], scores[~positive]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    wins = (pos[:, None] > neg[None, :]).sum() + 0.5 * (pos[:, None] == neg[None, :]).sum()
    return float(wins / (len(pos) * len(neg)))


def permutation_pvalue(x, y, trials: int = 20000, seed: int = 0) -> float:
    """How often a shuffled pairing gives a rank correlation at least as high as the real one.

    One-sided. A small value means the agreement between the two orderings is unlikely
    to be luck. Returns nan when the correlation itself is undefined.
    """
    observed = spearman(x, y)
    if math.isnan(observed):
        return float("nan")
    rng = np.random.default_rng(seed)
    y = np.asarray(y, dtype=float)
    hits = sum(spearman(x, rng.permutation(y)) >= observed - 1e-12 for _ in range(trials))
    return float((hits + 1) / (trials + 1))


def pick_best(primary, tiebreak=None) -> int:
    """Index of the highest primary score. Ties go to the higher tiebreak score, then to
    the lowest index, so the choice never depends on anything outside the two lists."""
    primary = np.asarray(primary, dtype=float)
    tiebreak = np.zeros(len(primary)) if tiebreak is None else np.asarray(tiebreak, dtype=float)
    return int(max(range(len(primary)), key=lambda i: (primary[i], tiebreak[i], -i)))


def place(values, index: int) -> int:
    """1 for the best value, 2 for the next, and so on. Tied values share the better place."""
    values = np.asarray(values, dtype=float)
    return int((values > values[index]).sum()) + 1


def mean_rank(tables) -> np.ndarray:
    """Average rank of each item across several score lists, higher score meaning higher rank.

    Used to combine validation scores that live on different scales: a condition where
    scores swing between 0 and 100 would otherwise drown out one where they move by a few
    points. Ties share the average of the ranks they span.
    """
    tables = np.atleast_2d(np.asarray(tables, dtype=float))
    ranks = np.empty_like(tables)
    for r, row in enumerate(tables):
        order = np.argsort(row, kind="stable")
        position = np.empty(len(row))
        position[order] = np.arange(1, len(row) + 1)
        for value in np.unique(row):
            tied = row == value
            position[tied] = position[tied].mean()
        ranks[r] = position
    return ranks.mean(axis=0)


def pick_staged(primary, gates, bar: float, tiebreak=None, fallback: str = "gates") -> int:
    """Two-stage choice: pass every check first, then be the best among those that pass.

    gates holds one list of scores per check. An item passes when each of its gate scores
    is at least bar. Among the items that pass, the highest primary score wins. If nothing
    passes, fallback decides: "gates" keeps the item whose worst gate score is highest,
    with the primary score only breaking ties, and "primary" ignores the checks and keeps
    the best primary score. Remaining ties are broken as in pick_best.
    """
    assert fallback in ("gates", "primary")
    primary = np.asarray(primary, dtype=float)
    worst = np.atleast_2d(np.asarray(gates, dtype=float)).min(axis=0)
    tiebreak = np.zeros(len(primary)) if tiebreak is None else np.asarray(tiebreak, dtype=float)
    passed = worst >= bar
    if passed.any():
        return int(max(range(len(primary)), key=lambda i: (passed[i], primary[i], tiebreak[i], -i)))
    if fallback == "primary":
        return pick_best(primary, tiebreak)
    return int(max(range(len(primary)), key=lambda i: (worst[i], primary[i], tiebreak[i], -i)))


def stop_early(choices, ready, patience: int, earliest: int = 1) -> int:
    """How many items a patience rule looks at before it stops.

    choices[k] is the item that would be kept if only items 0 to k existed, and ready[k]
    says whether that choice is good enough to stop on. The rule stops at the first k
    where at least `earliest` items have been seen, the current choice is ready, and it
    has not been replaced for `patience` items in a row. If that never happens it runs
    to the end. Returns the number of items seen, so the kept item is choices[result - 1].
    """
    for k, choice in enumerate(choices):
        if k + 1 >= earliest and ready[k] and k - choice >= patience:
            return k + 1
    return len(choices)
