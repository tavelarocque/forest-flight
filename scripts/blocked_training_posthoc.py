"""Follow-up checks on the M13 blocked-beam training result. Exploratory, written after
the results. Uses only saved per-forest outcomes. Nothing is flown.

    python scripts/blocked_training_posthoc.py

All eight pre-registered predictions held. A result that clean gets the same checks as
one that looks wrong: that the forests are the ones stated, that the gain in dense forest
(which was not predicted) is larger than batch noise, how flights fail in each arm, and
whether selection in the new arm survives shuffling its validation scores.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import blocked_training as m13  # noqa: E402
import checkpoints as m10  # noqa: E402
import staged as m12  # noqa: E402

SEEDS = [3000 + 100 * i for i in range(10)]
BASELINE_SEEDS = [2000 + 100 * i for i in range(10)]
DENSE, LEFT, RIGHT, BOTH = m13.DENSE, m13.LEFT, m13.RIGHT, m13.BOTH


def load():
    where = m13.folders("")
    arms, cells = m13.load(where, SEEDS, BASELINE_SEEDS)
    return arms, cells, where


def main() -> None:
    from forest_flight.stats import pick_best, pick_staged

    arms, cells, where = load()
    base, new = arms[m13.BASELINE], arms[m13.TRAINED]
    n_snap = new["n_snap"]
    order = np.arange(n_snap)
    mature = order + 1 >= m10.MATURE_FROM * n_snap
    runs = np.arange(10)
    rng = np.random.default_rng(0)

    own = m10.load_results(where["results"])
    firsts = {c: sorted({v["first_seed"] for (_, cc), v in own.items() if cc == c}) for c in m13.CELLS}
    sizes = {c: sorted({v["episodes"] for (_, cc), v in own.items() if cc == c}) for c in m13.CELLS}
    new_pilots = {p for p, _ in own if int(p.split("_")[1]) >= 3000}
    old_pilots = {p for p, _ in own if int(p.split("_")[1]) < 3000}
    lines = ["# Blocked-beam training: follow-up checks", "",
             "Exploratory, run after the pre-registered results. Not pre-registered tests.", "",
             "## The forests and the files", "",
             f"- {len(own)} new cells: {len(new_pilots)} blocked-trained snapshots on {len(m13.CELLS)} cells each and {len(old_pilots)} "
             f"baseline snapshots on {len(m13.NEW_CELLS)} cells each.",
             f"- Validation cells all start at seed {firsts['validation density 0.50'][0]:,} and test cells at {firsts[f'test {DENSE}'][0]:,}: "
             f"{all(len(v) == 1 for v in firsts.values())}. Forests per cell: " + ", ".join(sorted({str(v[0]) for v in sizes.values()})) + "."]

    def per_run(arm, cell, which=mature):
        return arm["test"][cell][:, which].mean(axis=1)

    b, w = per_run(base, DENSE), per_run(new, DENSE)
    pooled = np.concatenate([b, w])
    real = w.mean() - b.mean()
    perm = []
    for _ in range(20000):
        shuffled = rng.permutation(pooled)
        perm.append(shuffled[10:].mean() - shuffled[:10].mean())
    perm = np.array(perm)
    earlier = m10.load_results(ROOT / "results" / "checkpoints")
    lines += ["", "## Is the gain in dense forest more than batch noise?", "",
              "This gain was not predicted. The pre-registration expected a cost.", "",
              "Each run's average mature snapshot at density 0.80:", "",
              f"- baseline: {', '.join(f'{x:.0f}' for x in b)} (mean {b.mean():.1f})",
              f"- blocked-trained: {', '.join(f'{x:.0f}' for x in w)} (mean {w.mean():.1f})",
              f"- Difference {real:+.1f} points. With the twenty runs dealt into two groups of ten at random, "
              f"{int((np.abs(perm) >= abs(real) - 1e-9).sum())} of 20,000 deals gave a difference this large in either direction."]
    if earlier:
        old_seeds = sorted({int(p.split("_")[1]) for p, _ in earlier})
        old_n = max(int(p.split("_")[3]) for p, _ in earlier)
        old_far = np.array([[100 * float(np.mean(earlier[(m10.name(s, k), m10.FAR)]["success"])) for k in range(1, old_n + 1)] for s in old_seeds])
        old_mature = np.arange(old_n) + 1 >= m10.MATURE_FROM * old_n
        lines.append(f"- For scale, the milestone 10 runs, a third untreated batch on different forests, average "
                     f"{old_far[:, old_mature].mean(axis=1).mean():.1f}. The two untreated batches are {abs(old_far[:, old_mature].mean(axis=1).mean() - b.mean()):.1f} points apart.")
    by_group = lambda arm: [arm["test"][DENSE][:, a:a + 5].mean() for a in range(0, n_snap, 5)]  # noqa: E731
    lines += ["", "| Snapshots | " + " | ".join(f"{a + 1} to {a + 5}" for a in range(0, n_snap, 5)) + " |", "|---|" + "---|" * (n_snap // 5),
              "| baseline, density 0.80 | " + " | ".join(f"{x:.1f}" for x in by_group(base)) + " |",
              "| blocked-trained, density 0.80 | " + " | ".join(f"{x:.1f}" for x in by_group(new)) + " |"]

    def outcomes(seeds, cell):
        tally = np.zeros(4)
        for s in seeds:
            for k in range(1, n_snap + 1):
                if not mature[k - 1]:
                    continue
                c = cells[(m10.name(s, k), cell)]
                tally += [np.mean(c["success"]), np.mean(c["crashed"]), np.mean(c["out_of_bounds"]), np.mean(c["timed_out"])]
        return 100 * tally / (len(seeds) * int(mature.sum()))

    lines += ["", "## How flights end", "", "Mature snapshots, percent of flights.", "",
              "| Condition | Arm | Reached the goal | Crashed | Left the area | Ran out of time |", "|---|---|---|---|---|---|"]
    for cell in (f"test {DENSE}", f"test {LEFT}", f"test {BOTH}", f"test {m13.HALF}"):
        for arm, seeds in ((m13.BASELINE, BASELINE_SEEDS), (m13.TRAINED, SEEDS)):
            t = outcomes(seeds, cell)
            lines.append(f"| {cell[5:]} | {arm} | {t[0]:.1f} | {t[1]:.1f} | {t[2]:.1f} | {t[3]:.1f} |")

    far, dense_val = new["test"][DENSE], new["val"]["density"]
    picks = np.array([pick_best(dense_val[i], order) for i in runs])
    real_sel = far[runs, picks].mean()
    null = np.array([np.mean([far[i][pick_best(dense_val[i][rng.permutation(n_snap)], order)] for i in runs]) for _ in range(20000)])
    gain = far[runs, picks] - far[:, -1]
    typical = far[runs, picks] - far[:, mature].mean(axis=1)
    passes = (new["val"][LEFT] >= m12.GATE_BAR) & (new["val"][RIGHT] >= m12.GATE_BAR)
    lines += ["", "## Selection inside the blocked-trained runs", "",
              f"- Choosing by density 0.50 reaches {real_sel:.1f} at density 0.80. With validation scores shuffled among each run's snapshots "
              f"the same rule averages {null.mean():.1f}, and {int((null >= real_sel - 1e-9).sum())} of 20,000 shuffles reached the real figure.",
              f"- Against the last snapshot it was better in {int((gain > 0).sum())} runs, the same in {int((gain == 0).sum())} and worse in "
              f"{int((gain < 0).sum())}. Against the run's average mature snapshot the gain is {typical.mean():+.1f} points "
              f"(standard error {m13.se(typical):.1f}).",
              f"- Snapshots passing both blocked-sensor checks, run by run: {', '.join(str(int(x)) for x in passes.sum(axis=1))} of {n_snap}. "
              f"The snapshot with the best density score passed both checks in {int(passes[runs, picks].sum())} of 10 runs, so the checks "
              "never changed the choice.",
              f"- Snapshot kept in each run: {', '.join(str(int(k) + 1) for k in picks)}."]

    def share(arm, cell, a):
        return 100 * (arm["test"][cell][:, a:a + 5] >= m12.COPES).mean()

    lines += ["", "## When the skill appears", "", "Share of snapshots coping, by position in training.", "",
              "| Snapshots | " + " | ".join(f"{a + 1} to {a + 5}" for a in range(0, n_snap, 5)) + " |", "|---|" + "---|" * (n_snap // 5)]
    for label, arm, cell in (("blocked-trained, left blocked", new, LEFT), ("blocked-trained, both edges at once", new, BOTH),
                             ("baseline, left blocked", base, LEFT), ("baseline, both edges at once", base, BOTH)):
        lines.append(f"| {label} | " + " | ".join(f"{share(arm, cell, a):.0f}%" for a in range(0, n_snap, 5)) + " |")
    first_cope = [int(np.argmax((new["test"][LEFT][i] >= m12.COPES) & (new["test"][RIGHT][i] >= m12.COPES))) + 1 for i in runs]
    lines.append("")
    lines.append(f"First snapshot coping with each side, run by run in the blocked-trained arm: {', '.join(str(x) for x in first_cope)}.")

    half_b, half_w = per_run(base, m13.HALF), per_run(new, m13.HALF)
    lines += ["", "## Dead beams", "",
              f"- With the left half of the fan dead, each run's average mature snapshot: baseline {half_b.mean():.1f} "
              f"(runs from {half_b.min():.0f} to {half_b.max():.0f}), blocked-trained {half_w.mean():.1f} (runs from {half_w.min():.0f} to {half_w.max():.0f})."]

    tie = np.tile(order, 10)
    top = pick_staged(dense_val.ravel(), [new["val"][LEFT].ravel(), new["val"][RIGHT].ravel()], m12.GATE_BAR, tie, fallback="primary")
    i, k = divmod(top, n_snap)
    top_b = pick_staged(base["val"]["density"].ravel(), [base["val"][LEFT].ravel(), base["val"][RIGHT].ravel()], m12.GATE_BAR, tie, fallback="primary")
    ib, kb = divmod(top_b, n_snap)
    lines += ["", "## One snapshot out of each arm's two hundred", "",
              "| Arm | Kept | " + " | ".join(m13.TARGETS) + " |", "|---|---|" + "---|" * len(m13.TARGETS),
              f"| baseline | run {BASELINE_SEEDS[ib]}, ck {kb + 1} | " + " | ".join(f"{base['test'][t][ib, kb]:.1f}" for t in m13.TARGETS) + " |",
              f"| blocked-trained | run {SEEDS[i]}, ck {k + 1} | " + " | ".join(f"{new['test'][t][i, k]:.1f}" for t in m13.TARGETS) + " |"]

    text = "\n".join(lines) + "\n"
    (where["results"] / "posthoc.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
