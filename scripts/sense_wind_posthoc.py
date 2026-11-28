"""Follow-up checks on the M18 result on sensing the wind. Exploratory, written after
the results. Uses only saved per-forest outcomes. Nothing is flown.

    python scripts/sense_wind_posthoc.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import checkpoints as m10  # noqa: E402
import lag_training as m15  # noqa: E402
import sense_wind as m18  # noqa: E402

RESULTS = ROOT / "results" / "sense_wind"
BASE_A, BASE_B = [7000 + 100 * i for i in range(10)], [8000 + 100 * i for i in range(10)]
SEEDS = {m18.BASE: BASE_A + BASE_B, m18.HISTORY: [9000 + 100 * i for i in range(10)], m18.SHOWN: [10000 + 100 * i for i in range(10)]}
N_SNAP = 10
DENSE, CALM, IN_RANGE, STRONG, BLOCKED, LONG_LAG = m18.TARGETS
BASE, HISTORY, SHOWN, LABEL = m18.BASE, m18.HISTORY, m18.SHOWN, m18.LABEL


def load():
    arms, cells = m18.load(RESULTS, SEEDS, N_SNAP)
    return arms, cells, {arm: m15.choose(data["val"], N_SNAP) for arm, data in arms.items()}


def main() -> None:
    arms, cells, picks = load()
    se, gap = m15.se, m15.gap
    rng = np.random.default_rng(0)
    c = {arm: {t: arms[arm]["test"][t][np.arange(len(picks[arm]["Chosen"])), picks[arm]["Chosen"]] for t in m18.TARGETS} for arm in arms}
    cost = {arm: c[arm][CALM] - c[arm][DENSE] for arm in arms}
    cost20 = {arm: c[arm][CALM] - c[arm][STRONG] for arm in arms}

    def deal(a, b):
        pooled, real = np.concatenate([a, b]), a.mean() - b.mean()
        hits = 0
        for _ in range(20000):
            s = rng.permutation(pooled)
            hits += abs(s[:len(a)].mean() - s[len(a):].mean()) >= abs(real) - 1e-9
        return real, hits

    lines = ["# Sensing the wind: follow-up checks", "", "Exploratory, run after the pre-registered results. Not pre-registered tests.", "",
             "## The files", "",
             f"- {len(cells)} cells. Starting seeds: validation {sorted({v['first_seed'] for (_, k), v in cells.items() if k.startswith('validation')})}, "
             f"test {sorted({v['first_seed'] for (_, k), v in cells.items() if k.startswith('test')})}."]

    lines += ["", "## The chosen snapshot, run by run", "", "Density 0.80 with wind at 10% of weight and 70 ms of motor lag.", ""]
    for arm in arms:
        v = c[arm][DENSE]
        lines.append(f"- {LABEL[arm]}: {', '.join(f'{x:.0f}' for x in v)} (mean {v.mean():.1f}, standard error {se(v):.1f})")

    lines += ["", "## Are the differences between groups more than chance?", "",
              "The runs of two groups dealt into two random groups of the same sizes, 20,000 times. The count is how often the random "
              "difference was at least as large as the real one, in either direction.", "",
              "| Comparison | Measure | Real difference | Random deals as large |", "|---|---|---|---|"]
    for a, b in ((HISTORY, BASE), (SHOWN, BASE), (SHOWN, HISTORY)):
        for label, va, vb in ((DENSE, c[a][DENSE], c[b][DENSE]), (CALM, c[a][CALM], c[b][CALM]), (STRONG, c[a][STRONG], c[b][STRONG]),
                              (LONG_LAG, c[a][LONG_LAG], c[b][LONG_LAG]), ("what a 10% wind costs", cost[a], cost[b]),
                              ("what a 20% wind costs", cost20[a], cost20[b])):
            real, hits = deal(va, vb)
            lines.append(f"| {LABEL[a]} against {LABEL[b]} | {label} | {real:+.1f} | {hits} of 20,000 |")

    lines += ["", "## Two different kinds of gain", "",
              "The cost of wind is the chosen snapshot in calm air minus the same snapshot in wind, at density 0.80.", "",
              "| Added | Calm | Wind 10% | Wind 20% | Cost of a 10% wind | Cost of a 20% wind | Calm against base | Cost of 10% wind against base |",
              "|---|---|---|---|---|---|---|---|"]
    for arm in arms:
        dc, dk = gap(c[arm][CALM], c[BASE][CALM]), gap(cost[arm], cost[BASE])
        lines.append(f"| {LABEL[arm]} | {c[arm][CALM].mean():.1f} | {c[arm][DENSE].mean():.1f} | {c[arm][STRONG].mean():.1f} | "
                     f"{cost[arm].mean():.1f} ({se(cost[arm]):.1f}) | {cost20[arm].mean():.1f} ({se(cost20[arm]):.1f}) | "
                     + ("" if arm == BASE else f"{dc[0]:+.1f} ({dc[1]:.1f})") + " | " + ("" if arm == BASE else f"{dk[0]:+.1f} ({dk[1]:.1f})") + " |")
    removed = {arm: 1 - cost[arm].mean() / cost[BASE].mean() for arm in (HISTORY, SHOWN)}
    lines += ["", f"Share of the base group's cost of a 10% wind that each addition removes: velocity history {100 * removed[HISTORY]:.0f}%, "
              f"wind shown {100 * removed[SHOWN]:.0f}%. The pre-registered readout compared gains in wind only, and by that measure the "
              f"history scored {100 * gap(c[HISTORY][DENSE], c[BASE][DENSE])[0] / gap(c[SHOWN][DENSE], c[BASE][DENSE])[0]:.0f}% of what being "
              "told the wind gives. Most of the history's gain is also there in calm air."]

    half = {"M16 runs": slice(0, 10), "M17 runs, first ten snapshots": slice(10, 20)}
    lines += ["", "## The two halves of the base group", "", "| Half | " + " | ".join(m18.TARGETS) + " | Cost of a 10% wind |", "|---|" + "---|" * (len(m18.TARGETS) + 1)]
    for name, sl in half.items():
        lines.append(f"| {name} | " + " | ".join(f"{c[BASE][t][sl].mean():.1f}" for t in m18.TARGETS) + f" | {cost[BASE][sl].mean():.1f} |")

    for title, cell in (("density 0.80 with wind at 10%", DENSE), ("density 0.80 in calm air", CALM), ("density 0.80 with wind at 20%", STRONG)):
        lines += ["", f"## By snapshot: {title}", "", "Mean over the runs of each group, 70 ms of lag.", "",
                  "| Added | " + " | ".join(str(k) for k in range(1, N_SNAP + 1)) + " |", "|---|" + "---|" * N_SNAP]
        for arm in arms:
            lines.append(f"| {LABEL[arm]} | " + " | ".join(f"{x:.0f}" for x in arms[arm]["test"][cell].mean(axis=0)) + " |")
    mature = slice(6, 10)
    lines += ["", "Mean of snapshots 7 to 10, where the base recipe has levelled off: "
              + "; ".join(f"{LABEL[arm]} {arms[arm]['test'][DENSE][:, mature].mean():.1f} in wind and {arms[arm]['test'][CALM][:, mature].mean():.1f} calm"
                          for arm in arms) + ".",
              "What a 10% wind costs over those snapshots: "
              + ", ".join(f"{LABEL[arm]} {(arms[arm]['test'][CALM][:, mature] - arms[arm]['test'][DENSE][:, mature]).mean():.1f}" for arm in arms) + "."]

    def ends(arm, cell):
        rows = [cells[(m10.name(s, int(k) + 1), f"test {cell}")] for s, k in zip(SEEDS[arm], picks[arm]["Chosen"])]
        return [100 * float(np.mean([np.mean(r[key]) for r in rows])) for key in ("success", "crashed", "out_of_bounds", "timed_out")]

    lines += ["", "## How flights end", "", "The chosen snapshot, percent of flights.", "",
              "| Condition | Added | Reached the goal | Crashed | Left the area | Ran out of time |", "|---|---|---|---|---|---|"]
    for cell in (DENSE, CALM, STRONG):
        for arm in arms:
            e = ends(arm, cell)
            lines.append(f"| {cell} | {LABEL[arm]} | {e[0]:.1f} | {e[1]:.1f} | {e[2]:.1f} | {e[3]:.1f} |")

    best = {arm: arms[arm]["test"][DENSE].max(axis=1).mean() for arm in arms}
    last = {arm: gap(c[arm][DENSE], arms[arm]["test"][DENSE][:, -1]) for arm in arms}
    lines += ["", "## Choosing the snapshot", "",
              "- Chosen minus last snapshot at density 0.80 with wind: "
              + ", ".join(f"{LABEL[arm]} {(c[arm][DENSE] - arms[arm]['test'][DENSE][:, -1]).mean():+.1f} ({se(c[arm][DENSE] - arms[arm]['test'][DENSE][:, -1]):.1f})" for arm in arms) + ".",
              "- The best snapshot of each run with hindsight on the test forests (an upper limit, not a result): "
              + ", ".join(f"{LABEL[arm]} {best[arm]:.1f}" for arm in arms) + "."]
    del last

    text = "\n".join(lines) + "\n"
    (RESULTS / "posthoc.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
