"""Follow-up checks on the M16 wind training result. Exploratory, written after the
results. Uses only saved per-forest outcomes. Nothing is flown.

    python scripts/wind_training_posthoc.py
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
import wind_training as m16  # noqa: E402

RESULTS = ROOT / "results" / "wind_training"
SEEDS = {m16.BASE: [5000 + 100 * i for i in range(10)], m16.WIND_ARM: [6000 + 100 * i for i in range(10)],
         m16.WIDE: [7000 + 100 * i for i in range(10)]}
N_SNAP = 10
DENSE, CALM, IN_RANGE, STRONG, BLOCKED, LONG_LAG = m16.TARGETS


def load():
    arms, cells = m16.load(RESULTS, SEEDS, N_SNAP)
    picks = {arm: m15.choose(data["val"], N_SNAP) for arm, data in arms.items()}
    return arms, cells, picks


def main() -> None:
    arms, cells, picks = load()
    se, gap, runs = m15.se, m15.gap, np.arange(10)
    rng = np.random.default_rng(0)
    chosen = {arm: {t: arms[arm]["test"][t][runs, picks[arm]["Chosen"]] for t in m16.TARGETS} for arm in arms}

    lines = ["# Wind training: follow-up checks", "", "Exploratory, run after the pre-registered results. Not pre-registered tests.", "",
             "## The files", "",
             f"- {len(cells)} cells. Starting seeds: validation {sorted({v['first_seed'] for (_, c), v in cells.items() if c.startswith('validation')})}, "
             f"test {sorted({v['first_seed'] for (_, c), v in cells.items() if c.startswith('test')})}."]

    lines += ["", "## The chosen snapshot, run by run", "", "Density 0.80 with wind at 10% of weight and 70 ms of motor lag.", ""]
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
              "The runs of two arms dealt into two random groups of the same sizes, 20,000 times. The count is how often the random "
              "difference was at least as large as the real one, in either direction.", "",
              "| Comparison | Condition | Real difference | Random deals as large |", "|---|---|---|---|"]
    for a, b in ((m16.WIND_ARM, m16.BASE), (m16.WIDE, m16.BASE), (m16.WIDE, m16.WIND_ARM)):
        for t in (DENSE, CALM, STRONG, LONG_LAG):
            real, hits = deal(chosen[a][t], chosen[b][t])
            lines.append(f"| {a} against {b} | {t} | {real:+.1f} | {hits} of 20,000 |")
    both = {t: np.concatenate([chosen[m16.WIND_ARM][t], chosen[m16.WIDE][t]]) for t in m16.TARGETS}
    for t in (DENSE, CALM, STRONG):
        real, hits = deal(both[t], chosen[m16.BASE][t])
        lines.append(f"| both wind arms together (20 runs) against base | {t} | {real:+.1f} | {hits} of 20,000 |")

    lines += ["", "## Where the smaller cost of wind comes from", "",
              "The cost of wind inside an arm is its chosen snapshot in calm air minus the same snapshot in wind, at density 0.80.", "",
              "| Arm | Calm | Wind 10% | Cost of wind | Against base in calm | Against base in wind |", "|---|---|---|---|---|---|"]
    for arm in arms:
        c, w = chosen[arm][CALM], chosen[arm][DENSE]
        dc, dw = gap(c, chosen[m16.BASE][CALM]), gap(w, chosen[m16.BASE][DENSE])
        lines.append(f"| {arm} | {c.mean():.1f} | {w.mean():.1f} | {(c - w).mean():.1f} ({se(c - w):.1f}) | "
                     + ("" if arm == m16.BASE else f"{dc[0]:+.1f} ({dc[1]:.1f})") + " | " + ("" if arm == m16.BASE else f"{dw[0]:+.1f} ({dw[1]:.1f})") + " |")

    for title, cell in (("density 0.80 with wind at 10%", DENSE), ("density 0.80 in calm air", CALM), ("density 0.80 with wind at 20%", STRONG)):
        lines += ["", f"## By snapshot: {title}" if cell != DENSE else "## Was training finished?", "",
                  f"Mean success at {title}, 70 ms of lag, by snapshot.", "",
                  "| Arm | " + " | ".join(str(k) for k in range(1, N_SNAP + 1)) + " |", "|---|" + "---|" * N_SNAP]
        for arm in arms:
            lines.append(f"| {arm} | " + " | ".join(f"{x:.0f}" for x in arms[arm]["test"][cell].mean(axis=0)) + " |")
    late = {arm: int((picks[arm]["Chosen"] >= 7).sum()) for arm in arms}
    best = {arm: arms[arm]["test"][DENSE].max(axis=1).mean() for arm in arms}
    lines += ["", f"Runs whose chosen snapshot is one of the last three: " + ", ".join(f"{arm} {late[arm]}" for arm in arms) + " of 10.",
              "The best snapshot of each run at density 0.80 with wind, picked with hindsight on the test forests (an upper limit, not a "
              "result): " + ", ".join(f"{arm} {best[arm]:.1f}" for arm in arms) + "."]

    def ends(arm, cell):
        rows = [cells[(m10.name(s, int(k) + 1), f"test {cell}")] for s, k in zip(SEEDS[arm], picks[arm]["Chosen"])]
        return [100 * float(np.mean([np.mean(r[key]) for r in rows])) for key in ("success", "crashed", "out_of_bounds", "timed_out")]

    lines += ["", "## How flights end", "", "The chosen snapshot, percent of flights.", "",
              "| Condition | Arm | Reached the goal | Crashed | Left the area | Ran out of time |", "|---|---|---|---|---|---|"]
    for cell in (DENSE, CALM, STRONG, LONG_LAG, IN_RANGE):
        for arm in arms:
            e = ends(arm, cell)
            lines.append(f"| {cell} | {arm} | {e[0]:.1f} | {e[1]:.1f} | {e[2]:.1f} | {e[3]:.1f} |")

    # The same forests are flown by every arm, so forests can be split by how hard the base arm finds them.
    def per_forest(arm, cell):
        return np.mean([cells[(m10.name(s, int(k) + 1), f"test {cell}")]["success"] for s, k in zip(SEEDS[arm], picks[arm]["Chosen"])], axis=0)

    calm_base = per_forest(m16.BASE, CALM)
    hard = calm_base < np.median(calm_base)
    lines += ["", "## Easy and hard forests", "",
              "The 200 test forests at density 0.80 split at the median of the base arm's success in calm air. Success with wind at 10%.", "",
              "| Arm | Easier half | Harder half |", "|---|---|---|"]
    for arm in arms:
        f = 100 * per_forest(arm, DENSE)
        lines.append(f"| {arm} | {f[~hard].mean():.1f} | {f[hard].mean():.1f} |")

    # What did putting wind in the validation set do to the base arm? Compare with the snapshots milestone 15 kept from the same runs.
    old_arms, _ = m15.load(ROOT / "results" / "lag_training", {m15.LAG_HISTORY: SEEDS[m16.BASE]}, N_SNAP)
    if old_arms.get(m15.LAG_HISTORY) is not None:
        old = m15.choose(old_arms[m15.LAG_HISTORY]["val"], N_SNAP)["Chosen"]
        new = picks[m16.BASE]["Chosen"]
        t = arms[m16.BASE]["test"]
        lines += ["", "## What choosing with wind in the validation set did to the base arm", "",
                  "The base arm's runs are the lag+history runs of milestone 15, which kept a snapshot chosen with no wind. Both choices, "
                  "scored on this milestone's test forests.", "",
                  f"- Snapshot kept in milestone 15: {', '.join(str(int(k) + 1) for k in old)}. Kept here: {', '.join(str(int(k) + 1) for k in new)}. "
                  f"The same in {int((old == new).sum())} of 10 runs.",
                  f"- Density 0.80 with wind at 10%: milestone 15 choice {t[DENSE][runs, old].mean():.1f}, this choice {t[DENSE][runs, new].mean():.1f}.",
                  f"- Density 0.80 in calm air: milestone 15 choice {t[CALM][runs, old].mean():.1f}, this choice {t[CALM][runs, new].mean():.1f}.",
                  f"- Milestone 15 measured its choice at 76.3% in calm air at 70 ms and 51.2% at 110 ms on other forests. Here the base arm scores "
                  f"{chosen[m16.BASE][CALM].mean():.1f}% and {chosen[m16.BASE][LONG_LAG].mean():.1f}%."]

    w = chosen[m16.WIDE]
    lines += ["", "## The wind+wide policy against the earlier headlines", "",
              f"- At 70 ms of lag: {w[DENSE].mean():.1f}% at density 0.80 with wind at 10%, {w[CALM].mean():.1f}% in calm air, "
              f"{w[IN_RANGE].mean():.1f}% in the training range with wind, {w[BLOCKED].mean():.1f}% with the left sensor blocked in wind, "
              f"{w[STRONG].mean():.1f}% with wind at 20%.",
              f"- At 110 ms in calm air: {w[LONG_LAG].mean():.1f}%, against {chosen[m16.BASE][LONG_LAG].mean():.1f}% for the base arm.",
              "- The milestone 13 policy, in the ideal simulator with no lag and no wind, scored 87.7% and 88.2% at density 0.80 on other forests."]

    text = "\n".join(lines) + "\n"
    (RESULTS / "posthoc.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
