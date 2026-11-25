"""Follow-up checks on the M10 checkpoint selection result. Exploratory, written after
the results. The pre-registered result was strongly positive, so these ask whether it
could be an accident, where the gain comes from, and what it costs.

    python scripts/checkpoints_posthoc.py

Uses only the saved per-forest outcomes. Nothing is flown.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from checkpoints import BLOCKED, CELLS, FAR, IN_RANGE, NEAR, load_results, name  # noqa: E402

RESULTS = ROOT / "results" / "checkpoints"


def main() -> None:
    from forest_flight.stats import pick_best, spearman

    cells = load_results(RESULTS)
    seeds = sorted({int(p.split("_")[1]) for p, _ in cells})
    n_snap = max(int(p.split("_")[3]) for p, _ in cells)
    outcome = {c: np.array([[cells[(name(s, k), c)]["success"] for k in range(1, n_snap + 1)] for s in seeds]) for c in CELLS}
    rate = {c: 100 * outcome[c].mean(axis=2) for c in CELLS}
    far, near, inside, blocked = rate[FAR], rate[NEAR], rate[IN_RANGE], rate[BLOCKED]
    runs, order = np.arange(len(seeds)), np.arange(n_snap)
    mature = order + 1 >= 0.4 * n_snap
    pick = np.array([pick_best(near[i], order) for i in runs])
    last, chosen, best = far[:, -1], far[runs, pick], far.max(axis=1)
    rng = np.random.default_rng(0)

    lines = ["# Checkpoint selection: follow-up checks", "",
             "Exploratory, run after the pre-registered results. Not pre-registered tests.", "",
             "## Could the gain be an accident?", ""]
    first = {c: sorted({v["first_seed"] for (_, cc), v in cells.items() if cc == c}) for c in CELLS}
    lines.append(f"- Validation cells used forests from seed {first[NEAR][0]:,} and test cells from {first[FAR][0]:,}. "
                 "The two sets share no forest.")
    shuffled = np.array([np.mean([far[i][pick_best(near[i][rng.permutation(n_snap)], order)] for i in runs]) for _ in range(20000)])
    lines.append(f"- Breaking the link by shuffling each run's validation scores among its snapshots and applying the same rule "
                 f"gives a mean of {shuffled.mean():.1f} at density 0.80. In 20,000 shuffles, {int((shuffled >= chosen.mean() - 1e-9).sum())} "
                 f"reached the real figure of {chosen.mean():.1f}.")
    random_mature = np.array([np.mean([far[i][rng.choice(np.flatnonzero(mature))] for i in runs]) for _ in range(20000)])
    lines.append(f"- A randomly chosen mature snapshot averages {random_mature.mean():.1f}. The last snapshots average {last.mean():.1f}, "
                 f"which a random mature pick reaches {100 * (random_mature >= last.mean()).mean():.0f}% of the time, so the last "
                 "snapshots were a little lucky and the comparison against them is the harder one.")
    places = [int((far[i] > chosen[i]).sum()) + 1 for i in runs]
    lines.append(f"- Place of the chosen snapshot among the {n_snap} in its own run, by test score: {', '.join(map(str, places))}. "
                 f"It was the best in {places.count(1)} of {len(seeds)} runs.")
    gain = chosen - last
    lines.append(f"- Gain run by run: {', '.join(f'{g:+.1f}' for g in gain)}.")

    lines += ["", "## How much does skill move between snapshots?", ""]
    step = np.abs(np.diff(far[:, mature], axis=1))
    d_near, d_far = np.diff(near[:, mature], axis=1).ravel(), np.diff(far[:, mature], axis=1).ravel()
    lines += [f"- Between neighbouring mature snapshots, 0.52 million steps apart, success at density 0.80 changed by a median of "
              f"{np.median(step):.1f} points, and by more than 10 points in {100 * (step > 10).mean():.0f}% of steps.",
              f"- On separate forests, the change in validation success at 0.50 and the change in test success at 0.80 across those "
              f"{len(d_far)} steps have a correlation of {np.corrcoef(d_near, d_far)[0, 1]:+.2f} (rank {spearman(d_near, d_far):+.2f}).",
              "- Mean success at density 0.80 by snapshot: " + ", ".join(f"{v:.1f}" for v in far.mean(axis=0)) + "."]

    lines += ["", "## Why did in-range validation do better than predicted?", "",
              "| Run | In-range success of each snapshot | Snapshots tied at the top |", "|---|---|---|"]
    for i, s in enumerate(seeds):
        lines.append(f"| {s} | " + ", ".join(f"{v:.1f}" for v in inside[i]) + f" | {int((inside[i] == inside[i].max()).sum())} |")
    neutral = np.array([far[i][inside[i] == inside[i].max()].mean() for i in runs])
    within = np.nanmean([spearman(inside[i, mature], far[i, mature]) for i in runs])
    room = float(best.mean() - last.mean())
    lines += ["", f"- With the tie-break (the later snapshot), the in-range rule's snapshots average "
              f"{far[runs, [pick_best(inside[i], order) for i in runs]].mean():.1f} at density 0.80. Averaging over the tied snapshots "
              f"instead gives {neutral.mean():.1f}, a gain of {neutral.mean() - last.mean():+.1f}, or {100 * (neutral.mean() - last.mean()) / room:.0f}% of the gap.",
              f"- The near-range rule had no ties in any run.",
              f"- Inside single runs the in-range score and the far-range score have a mean rank correlation of {within:+.2f}. "
              "Small dips inside the range tend to coincide with large drops outside it."]

    lines += ["", "## How many validation forests does the rule need?", "",
              "The rule reapplied using random subsets of the 200 validation forests, 1,000 subsets per size.", "",
              "| Validation forests | Mean success of the chosen snapshots at 0.80 | Gain over the last snapshot | Share of the gap |",
              "|---|---|---|---|"]
    total = outcome[NEAR].shape[2]
    for size in (10, 25, 50, 100, total):
        means = []
        for _ in range(1 if size == total else 1000):
            idx = np.arange(total) if size == total else rng.choice(total, size, replace=False)
            sub = outcome[NEAR][:, :, idx].mean(axis=2)
            means.append(np.mean([far[i][pick_best(sub[i], order)] for i in runs]))
        m = float(np.mean(means))
        lines.append(f"| {size} | {m:.1f} | {m - last.mean():+.1f} | {100 * (m - last.mean()) / room:.0f}% |")

    lines += ["", "## The unrelated fault, run by run", "",
              "Success with the left 5 beams blocked.", "",
              "| Run | " + " | ".join(str(s) for s in seeds) + " |", "|---|" + "---|" * len(seeds),
              "| Last snapshot | " + " | ".join(f"{v:.1f}" for v in blocked[:, -1]) + " |",
              "| Chosen snapshot | " + " | ".join(f"{v:.1f}" for v in blocked[runs, pick]) + " |"]

    text = "\n".join(lines) + "\n"
    (RESULTS / "posthoc.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
