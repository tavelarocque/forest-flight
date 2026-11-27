"""Follow-up checks on the M17 longer-training result. Exploratory, written after the
results. Uses only saved per-forest outcomes. Nothing is flown.

    python scripts/long_training_posthoc.py
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import checkpoints as m10  # noqa: E402
import lag_training as m15  # noqa: E402
import long_training as m17  # noqa: E402

RESULTS = ROOT / "results" / "long_training"
SEEDS = {m17.NEW: [8000 + 100 * i for i in range(10)], m17.OLD: [7000 + 100 * i for i in range(10)]}
SNAPS = {m17.NEW: 20, m17.OLD: 10}
DENSE, CALM, IN_RANGE, STRONG, BLOCKED, LONG_LAG = m17.TARGETS
HALF, FULL, OLD = m17.HALF, m17.FULL, m17.OLD


def load():
    arms, cells = m17.load(RESULTS, SEEDS, SNAPS)
    return arms, cells, m17.picks_of(arms, SNAPS)


def flips(d) -> tuple[float, int, int]:
    """Every way of flipping the signs of the paired differences: how many give a mean at least as far from zero."""
    d = np.asarray(d, dtype=float)
    real = abs(d.mean())
    signs = np.array(list(itertools.product((1.0, -1.0), repeat=len(d))))
    return d.mean(), int((np.abs((signs * d).mean(axis=1)) >= real - 1e-9).sum()), len(signs)


def main() -> None:
    arms, cells, picks = load()
    se, runs = m15.se, np.arange(10)
    new, old = arms[m17.NEW]["test"], arms[m17.OLD]["test"]
    kept = {g: {t: (old if g == OLD else new)[t][runs, picks[g]["Chosen"]] for t in m17.TARGETS} for g in picks}
    half, full = kept[HALF], kept[FULL]

    lines = ["# Longer training: follow-up checks", "", "Exploratory, run after the pre-registered results. Not pre-registered tests.", "",
             "## The files", "",
             f"- {len(cells)} cells. Starting seeds: validation {sorted({v['first_seed'] for (_, c), v in cells.items() if c.startswith('validation')})}, "
             f"test {sorted({v['first_seed'] for (_, c), v in cells.items() if c.startswith('test')})}."]

    lines += ["", "## Run by run", "", "Density 0.80 with wind at 10% of weight and 70 ms of motor lag.", "",
              "| Run | Kept at half budget | Score | Kept at full budget | Score | Snapshot 10 | Snapshot 20 |", "|---|---|---|---|---|---|---|"]
    for i, s in enumerate(SEEDS[m17.NEW]):
        lines.append(f"| {s} | {picks[HALF]['Chosen'][i] + 1} | {half[DENSE][i]:.0f} | {picks[FULL]['Chosen'][i] + 1} | {full[DENSE][i]:.0f} | "
                     f"{new[DENSE][i, 9]:.0f} | {new[DENSE][i, 19]:.0f} |")

    lines += ["", "## Are the paired differences more than chance?", "",
              "Full budget minus half budget in the same run, chosen snapshot. Under no effect each difference is as likely to be "
              "negative as positive, so every one of the 1,024 ways of flipping the ten signs is tried. The count is how many give a "
              "mean at least as far from zero as the real one.", "",
              "| Condition | Mean difference | Sign patterns as extreme |", "|---|---|---|"]
    for t in (DENSE, CALM, STRONG, LONG_LAG):
        mean, hits, total = flips(full[t] - half[t])
        lines.append(f"| {t} | {mean:+.1f} | {hits} of {total:,} |")
    cost_half, cost_full = half[CALM] - half[DENSE], full[CALM] - full[DENSE]
    mean, hits, total = flips(cost_half - cost_full)
    lines.append(f"| what a 10% wind costs at density 0.80 (half budget minus full) | {mean:+.1f} | {hits} of {total:,} |")
    lines += ["", f"The cost of wind fell from {cost_half.mean():.1f} to {cost_full.mean():.1f}, a paired change of "
              f"{(cost_half - cost_full).mean():.1f} with standard error {se(cost_half - cost_full):.1f}."]

    for title, cell in (("density 0.80 with wind at 10%", DENSE), ("density 0.80 in calm air", CALM), ("density 0.80 with wind at 20%", STRONG)):
        lines += ["", f"## By snapshot: {title}", "", "Mean of the ten new runs, then the lowest and highest run.", "",
                  "| Snapshot | " + " | ".join(str(k) for k in range(1, 21)) + " |", "|---|" + "---|" * 20,
                  "| Mean | " + " | ".join(f"{x:.0f}" for x in new[cell].mean(axis=0)) + " |",
                  "| Lowest run | " + " | ".join(f"{x:.0f}" for x in new[cell].min(axis=0)) + " |",
                  "| Highest run | " + " | ".join(f"{x:.0f}" for x in new[cell].max(axis=0)) + " |"]
    late = new[DENSE][:, 10:]
    swing = np.abs(np.diff(late, axis=1))
    lines += ["", f"In the second half of training, success at density 0.80 with wind changes by {swing.mean():.1f} points on average from one "
              f"snapshot to the next within a run, and by {swing.max():.0f} at most. Each run's lowest snapshot in that half is on average "
              f"{(late.max(axis=1) - late.min(axis=1)).mean():.1f} points below its highest.",
              f"Snapshot 20 is below snapshot 10 in {int((new[DENSE][:, 19] < new[DENSE][:, 9]).sum())} runs of 10 at density 0.80 with wind."]

    best = {g: (new[DENSE][:, :10] if g == HALF else new[DENSE]).max(axis=1).mean() for g in (HALF, FULL)}
    val = arms[m17.NEW]["val"]["density"]
    lines += ["", "## How much of what is there does the rule find?", "",
              f"- The best snapshot of each run at density 0.80 with wind, picked with hindsight on the test forests (an upper limit, not a "
              f"result): {best[HALF]:.1f} from the first ten, {best[FULL]:.1f} from all twenty. The rule got {half[DENSE].mean():.1f} and "
              f"{full[DENSE].mean():.1f}.",
              f"- Validation score (density 0.50, wind 10%) of the snapshot kept: {val[runs, picks[HALF]['Chosen']].mean():.1f} at half budget, "
              f"{val[runs, picks[FULL]['Chosen']].mean():.1f} at full budget.",
              f"- Rank correlation between validation and test (density 0.80, wind 10%) over the last ten snapshots, mean of the ten runs: "
              f"{np.mean([_rank_corr(val[i, 10:], new[DENSE][i, 10:]) for i in runs]):.2f}."]

    def ends(group, cell):
        seeds = SEEDS[m17.OLD if group == OLD else m17.NEW]
        rows = [cells[(m10.name(s, int(k) + 1), f"test {cell}")] for s, k in zip(seeds, picks[group]["Chosen"])]
        return [100 * float(np.mean([np.mean(r[key]) for r in rows])) for key in ("success", "crashed", "out_of_bounds", "timed_out")]

    lines += ["", "## How flights end", "", "The chosen snapshot, percent of flights.", "",
              "| Condition | Kept from | Reached the goal | Crashed | Left the area | Ran out of time |", "|---|---|---|---|---|---|"]
    for cell in (DENSE, CALM, STRONG, LONG_LAG):
        for g in (HALF, FULL):
            e = ends(g, cell)
            lines.append(f"| {cell} | {g.lower()} | {e[0]:.1f} | {e[1]:.1f} | {e[2]:.1f} | {e[3]:.1f} |")

    # The milestone 16 runs on these forests against the same runs on milestone 16's own forests.
    try:
        import wind_training as m16
        import wind_training_posthoc as post16
        a16, _, p16 = post16.load()
        then = {t: a16[m16.WIDE]["test"][t][runs, p16[m16.WIDE]["Chosen"]].mean() for t in m17.TARGETS}
        same = int((p16[m16.WIDE]["Chosen"] == picks[OLD]["Chosen"]).sum())
        lines += ["", "## The milestone 16 runs on two sets of forests", "",
                  "The wind and wide-lag runs of milestone 16, chosen and tested there on forests from 15,000,000 and 16,000,000, and here on "
                  "forests from 17,000,000 and 18,000,000.", "",
                  "| Forests | " + " | ".join(m17.TARGETS) + " |", "|---|" + "---|" * len(m17.TARGETS),
                  "| Milestone 16 | " + " | ".join(f"{then[t]:.1f}" for t in m17.TARGETS) + " |",
                  "| This milestone | " + " | ".join(f"{kept[OLD][t].mean():.1f}" for t in m17.TARGETS) + " |",
                  "", f"The rule kept the same snapshot on both validation sets in {same} runs of 10."]
    except (FileNotFoundError, KeyError, TypeError):
        pass

    lines += ["", "## The full-budget policy against the earlier headlines", "",
              f"- At 70 ms of lag: {full[DENSE].mean():.1f}% at density 0.80 with wind at 10%, {full[CALM].mean():.1f}% in calm air, "
              f"{full[IN_RANGE].mean():.1f}% in the training range with wind, {full[BLOCKED].mean():.1f}% with the left sensor blocked in wind, "
              f"{full[STRONG].mean():.1f}% with wind at 20%. At 110 ms in calm air: {full[LONG_LAG].mean():.1f}%.",
              "- The milestone 13 policy, in the ideal simulator with no lag and no wind, scored 87.7% and 88.2% at density 0.80 on other forests."]

    text = "\n".join(lines) + "\n"
    (RESULTS / "posthoc.md").write_text(text)
    print(text)


def _rank_corr(a, b) -> float:
    from forest_flight.stats import spearman
    return float(spearman(a, b))


if __name__ == "__main__":
    main()
