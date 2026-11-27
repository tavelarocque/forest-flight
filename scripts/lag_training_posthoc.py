"""Follow-up checks on the M15 motor-lag training result. Exploratory, written after the
results. Uses only saved per-forest outcomes. Nothing is flown.

    python scripts/lag_training_posthoc.py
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

RESULTS = ROOT / "results" / "lag_training"
SEEDS = {m15.BEFORE: [3000 + 100 * i for i in range(10)], m15.LAG: [4000 + 100 * i for i in range(10)],
         m15.LAG_HISTORY: [5000 + 100 * i for i in range(10)]}
N_SNAP = 10
DENSE, IN_RANGE, IDEAL, BEYOND = m15.DENSE, m15.IN_RANGE, m15.IDEAL, m15.BEYOND


def load():
    arms, cells = m15.load(RESULTS, SEEDS, N_SNAP)
    picks = {arm: m15.choose(data["val"], N_SNAP) for arm, data in arms.items()}
    return arms, cells, picks


def main() -> None:
    arms, cells, picks = load()
    se, runs = m15.se, np.arange(10)
    rng = np.random.default_rng(0)
    chosen = {arm: {t: arms[arm]["test"][t][runs, picks[arm]["Chosen"]] for t in m15.TARGETS} for arm in arms}

    lines = ["# Motor-lag training: follow-up checks", "", "Exploratory, run after the pre-registered results. Not pre-registered tests.", "",
             "## The files", "",
             f"- {len(cells)} cells. Starting seeds: validation {sorted({v['first_seed'] for (_, c), v in cells.items() if c.startswith('validation')})}, "
             f"test {sorted({v['first_seed'] for (_, c), v in cells.items() if c.startswith('test')})}."]

    lines += ["", "## The chosen snapshot, run by run", "", "Density 0.80 with 70 ms of motor lag.", ""]
    for arm in arms:
        v = chosen[arm][DENSE]
        lines.append(f"- {arm}: {', '.join(f'{x:.0f}' for x in v)} (mean {v.mean():.1f}, standard error {se(v):.1f})")

    def deal(a, b):
        pooled, real = np.concatenate([a, b]), a.mean() - b.mean()
        hits = 0
        for _ in range(20000):
            s = rng.permutation(pooled)
            hits += abs(s[:len(a)].mean() - s[len(a):].mean()) >= abs(real) - 1e-9
        return real, hits

    lines += ["", "## Are the differences between arms more than chance?", "",
              "The twenty runs of two arms dealt into two random groups of ten, 20,000 times. The count is how often the random "
              "difference was at least as large as the real one, in either direction.", "",
              "| Comparison | Condition | Real difference | Random deals as large |", "|---|---|---|---|"]
    for a, b in ((m15.LAG_HISTORY, m15.BEFORE), (m15.LAG, m15.BEFORE), (m15.LAG_HISTORY, m15.LAG)):
        for t in (DENSE, BEYOND):
            real, hits = deal(chosen[a][t], chosen[b][t])
            lines.append(f"| {a} against {b} | {t} | {real:+.1f} | {hits} of 20,000 |")

    lines += ["", "## Was training finished?", "", "Mean success at density 0.80 with 70 ms of lag, by snapshot.", "",
              "| Arm | " + " | ".join(str(k) for k in range(1, N_SNAP + 1)) + " |", "|---|" + "---|" * N_SNAP]
    for arm in arms:
        lines.append(f"| {arm} | " + " | ".join(f"{x:.0f}" for x in arms[arm]["test"][DENSE].mean(axis=0)) + " |")
    lines += ["", "The same in the ideal simulator (density 0.80, no lag).", "",
              "| Arm | " + " | ".join(str(k) for k in range(1, N_SNAP + 1)) + " |", "|---|" + "---|" * N_SNAP]
    for arm in arms:
        lines.append(f"| {arm} | " + " | ".join(f"{x:.0f}" for x in arms[arm]["test"][IDEAL].mean(axis=0)) + " |")
    late = {arm: int((picks[arm]["Chosen"] >= 7).sum()) for arm in arms}
    lines += ["", f"Runs whose chosen snapshot is one of the last three: before {late[m15.BEFORE]}, lag {late[m15.LAG]}, "
              f"lag+history {late[m15.LAG_HISTORY]} of 10."]

    def ends(arm, cell):
        rows = [cells[(m10.name(s, int(k) + 1), f"test {cell}")] for s, k in zip(SEEDS[arm], picks[arm]["Chosen"])]
        return [100 * float(np.mean([np.mean(r[key]) for r in rows])) for key in ("success", "crashed", "out_of_bounds", "timed_out")]

    lines += ["", "## How flights end", "", "The chosen snapshot, percent of flights.", "",
              "| Condition | Arm | Reached the goal | Crashed | Left the area | Ran out of time |", "|---|---|---|---|---|---|"]
    for cell in (DENSE, BEYOND, IN_RANGE):
        for arm in arms:
            e = ends(arm, cell)
            lines.append(f"| {cell} | {arm} | {e[0]:.1f} | {e[1]:.1f} | {e[2]:.1f} | {e[3]:.1f} |")

    b = arms[m15.BEFORE]
    last, pick = b["test"][DENSE][:, -1], chosen[m15.BEFORE][DENSE]
    lines += ["", "## What choosing with lag in the validation set did to the before arm", "",
              f"- At density 0.80 with 70 ms: last snapshot {last.mean():.1f}, chosen {pick.mean():.1f}. With no lag: last "
              f"{b['test'][IDEAL][:, -1].mean():.1f}, chosen {chosen[m15.BEFORE][IDEAL].mean():.1f}.",
              f"- So choosing for lag traded {b['test'][IDEAL][:, -1].mean() - chosen[m15.BEFORE][IDEAL].mean():.1f} points in the ideal "
              f"simulator for {pick.mean() - last.mean():.1f} points at the measured lag.",
              f"- Mature snapshots of the before arm span {(b['test'][DENSE][:, 3:].max(axis=1) - b['test'][DENSE][:, 3:].min(axis=1)).mean():.1f} "
              f"points at density 0.80 with 70 ms, and in the training range with 70 ms they run from "
              f"{b['test'][IN_RANGE][:, 3:].min():.0f}% to {b['test'][IN_RANGE][:, 3:].max():.0f}%."]

    h = chosen[m15.LAG_HISTORY]
    lines += ["", "## The lag+history policy against the earlier headline", "",
              f"- At the measured lag: {h[DENSE].mean():.1f}% at density 0.80, {h[IN_RANGE].mean():.1f}% in the training range, "
              f"{h[m15.BLOCKED].mean():.1f}% with the left sensor blocked.",
              f"- With no lag: {h[IDEAL].mean():.1f}% at density 0.80. The milestone 13 policy, trained twice as long with no lag and "
              "chosen with no lag, scored 87.7% and 88.2% there on other forests."]

    text = "\n".join(lines) + "\n"
    (RESULTS / "posthoc.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
