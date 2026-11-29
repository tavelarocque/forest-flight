"""Exploratory checks on milestone 21, written after the results existed.

    python scripts/blank_training_posthoc.py      # read the saved results, write posthoc.md

None of this was pre-registered and nothing is flown. Everything here is labelled
exploratory in results/blank_training/posthoc.md and is not a result of the milestone.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import blank_training as m21  # noqa: E402
import both_inputs as m20  # noqa: E402
import checkpoints as m10  # noqa: E402
import lag_training as m15  # noqa: E402

SEEDS = [13000 + 100 * i for i in range(10)]
SHORT = {
    m20.ORDINARY: "ordinary",
    m20.HISTORY: "velocity history",
    m20.TOLD: "wind input, trained on the truth",
    m20.BOTH_TRUTH: "both, trained on the truth",
    m20.BOTH_EST: "both, trained on the estimate",
    m21.TB: "both, trained on the truth with blank flights",
}


def load():
    where = m21.folders("")
    rows = m10.load_results(where["results"])
    new = m21.chosen_new(rows, SEEDS, 10, where["policies"])
    assert new is not None, "milestone 21 results are not complete"
    rows20, pilots20 = m21.milestone20()
    s = {
        g: {c: m20.scores(rows20, pilots20, g, c) for c in m20.TEST if c in m20.CELLS_FOR[g] or c in m20.SAME_AS}
        for g in m21.GROUPS
        if g != m21.TB
    }
    s[m21.TB] = {c: np.array([100 * float(np.mean(rows[(name, c)]["success"])) for name, _ in new]) for c in m20.TEST}
    for g in (m21.TB, m20.BOTH_TRUTH, m20.BOTH_EST, m20.HISTORY):
        s[g]["average"] = np.mean([s[g][c] for c in m21.AVERAGED], axis=0)
    return rows, new, rows20, pilots20, s


def outcome_shares(rows, names, cell):
    keys = ("success", "crashed", "out_of_bounds", "timed_out")
    tot = {k: sum(sum(rows[(n, cell)][k]) for n in names) for k in keys}
    n = sum(len(rows[(n, cell)]["success"]) for n in names)
    return [100 * tot[k] / n for k in keys], n


def main() -> None:
    rows, new, rows20, pilots20, s = load()
    se, gap = m15.se, m15.gap
    rng = np.random.default_rng(0)
    new_names = [n for n, _ in new]

    def deal(a, b):
        pooled, real = np.concatenate([a, b]), a.mean() - b.mean()
        hits = 0
        for _ in range(20000):
            x = rng.permutation(pooled)
            hits += abs(x[: len(a)].mean() - x[len(a) :].mean()) >= abs(real) - 1e-9
        return real, hits

    lines = [
        "# Milestone 21: exploratory checks",
        "",
        "Written after the results existed. None of this was pre-registered and none of it is a result of the milestone. "
        "Nothing was flown for it: every number comes from `results/blank_training/results.jsonl` and `results/both_inputs/results.jsonl`.",
        "",
    ]

    # 1. The files
    exclusive = all(
        sum(v[k][i] for k in ("success", "crashed", "out_of_bounds", "timed_out")) == 1
        for v in rows.values()
        for i in range(v["episodes"])
    )
    lines += [
        "## 1. The files",
        "",
        f"- {len(rows)} distinct cells (pre-registered: 300 validation and 100 test). Every flight ends in exactly one of "
        f"success, crash, out of bounds or timeout: {'yes' if exclusive else 'NO'}.",
        f"- Validation forests start at {sorted({v['first_seed'] for (p, c), v in rows.items() if c.startswith('validation')})}, "
        f"test forests at {sorted({v['first_seed'] for (p, c), v in rows.items() if not c.startswith('validation')})}.",
        "- Snapshots kept by the staged rule: " + ", ".join(n.split("_ck_")[1] for n in new_names) + ".",
        "",
    ]

    # 2. Validation per snapshot
    val_tb = m20.validation_scores(rows, SEEDS, 10)
    val_bt = m20.validation_scores(rows20, m21.M20_SEEDS[m20.BOTH_TRUTH], 10)
    val_be = m20.validation_scores(rows20, m21.M20_SEEDS[m20.BOTH_EST], 10)
    lines += [
        "## 2. Validation, snapshot by snapshot",
        "",
        "Validation forests at density 0.50 with wind at 10%, flown with the estimate at 0.02 m/s, mean over the ten runs. "
        "Passing means at least 90% on both blocked-sensor checks.",
        "",
        "| Group | " + " | ".join(str(k) for k in range(1, 11)) + " |",
        "|---|" + "---|" * 10,
    ]
    for label, v in (
        (SHORT[m20.BOTH_TRUTH], val_bt),
        (SHORT[m21.TB], val_tb),
        (SHORT[m20.BOTH_EST], val_be),
    ):
        lines.append(f"| {label} | " + " | ".join(f"{x:.1f}" for x in v["density"].mean(axis=0)) + " |")
    for label, v in (
        (SHORT[m20.BOTH_TRUTH], val_bt),
        (SHORT[m21.TB], val_tb),
        (SHORT[m20.BOTH_EST], val_be),
    ):
        passed = (np.minimum(v["left"], v["right"]) >= 90).sum(axis=0)
        lines.append(f"| {label}, runs passing both checks | " + " | ".join(str(int(x)) for x in passed) + " |")

    # 3. Permutation deals
    lines += [
        "",
        "## 3. Are the differences between groups more than chance?",
        "",
        "The kept snapshots of two groups dealt into two random groups of ten, 20,000 times. The count is how often "
        "the random difference was at least as large as the real one, in either direction. Forests are held fixed, so this "
        "understates forest-to-forest variation.",
        "",
        "| Comparison | Condition | Real difference | Random deals as large |",
        "|---|---|---|---|",
    ]
    comps = [
        (m21.TB, m20.BOTH_EST, ("average", m20.CALM, m20.W10, m20.W20, m20.LAG110, m20.W20_BLANK)),
        (m21.TB, m20.BOTH_TRUTH, ("average", m20.CALM, m20.W10, m20.W20, m20.LAG110, m20.W20_BLANK)),
        (m21.TB, m20.HISTORY, ("average", m20.CALM, m20.W10, m20.W20, m20.LAG110)),
    ]
    for a, b, cs in comps:
        for c in cs:
            real, hits = deal(s[a][c], s[b][c])
            lines.append(f"| {SHORT[a]} against {SHORT[b]} | {c} | {real:+.1f} | {hits} of 20,000 |")

    # 4. Spread across runs
    lines += [
        "",
        "## 4. Spread across runs",
        "",
        "Kept snapshot of each run, success in percent: lowest to highest, and the standard deviation across runs.",
        "",
        "| Group | Average with an input | Dense, calm | Dense, wind 20% | Dense, wind 20%, input blank |",
        "|---|---|---|---|---|",
    ]
    for g in (m20.HISTORY, m20.BOTH_TRUTH, m21.TB, m20.BOTH_EST):
        cols = ["average", m20.CALM, m20.W20, m20.W20_BLANK]
        row_txt = []
        for c in cols:
            if c in s[g]:
                row_txt.append(f"{s[g][c].min():.1f} to {s[g][c].max():.1f} (sd {s[g][c].std(ddof=1):.1f})")
            else:
                row_txt.append("")
        lines.append(f"| {SHORT[g]} | " + " | ".join(row_txt) + " |")

    # 5. Inside each "both" group: paired costs against the true wind
    lines += [
        "",
        "## 5. Cost of the estimate and of a blank input, policy by policy",
        "",
        "Dense forest, wind 20%: each condition minus the same policies told the true wind. Mean and standard error over ten runs.",
        "",
        "| Group | Estimate 0.02 m/s | Estimate 0.05 m/s | Input blank | Wind 10%: blank minus estimate 0.02 m/s |",
        "|---|---|---|---|---|",
    ]
    for g in (m20.BOTH_TRUTH, m21.TB, m20.BOTH_EST):
        e2 = s[g][m20.W20] - s[g][m20.W20_TRUTH]
        e5 = s[g][m20.W20_EST5] - s[g][m20.W20_TRUTH]
        bl = s[g][m20.W20_BLANK] - s[g][m20.W20_TRUTH]
        b10 = s[g][m20.W10_BLANK] - s[g][m20.W10]
        lines.append(
            f"| {SHORT[g]} | {e2.mean():+.1f} ({se(e2):.1f}) | {e5.mean():+.1f} ({se(e5):.1f}) | "
            f"{bl.mean():+.1f} ({se(bl):.1f}) | {b10.mean():+.1f} ({se(b10):.1f}) |"
        )

    # 6. Milestone 20's first reading applied to truth_blank
    f = lambda c: gap(s[m21.TB][c], s[m20.HISTORY][c])[0]
    ok = (
        f(m20.CALM) >= -2
        and f(m20.W10) >= 0
        and f(m20.LAG110) >= 0
        and f(m20.W20) >= 5
        and s[m21.TB][m20.W20_BLANK].mean() >= s[m20.ORDINARY][m20.W20].mean()
    )
    lines += [
        "",
        "## 6. Milestone 20's first reading, applied to truth_blank",
        "",
        "Applied afterwards, with the same bars as milestone 20's first readout:",
        "",
        f"- Against the velocity history: {f(m20.CALM):+.1f} calm, {f(m20.W10):+.1f} at 10%, {f(m20.LAG110):+.1f} at 110 ms, "
        f"{f(m20.W20):+.1f} at 20%. Blank at 20%: {s[m21.TB][m20.W20_BLANK].mean():.1f}% against "
        f"{s[m20.ORDINARY][m20.W20].mean():.1f}% for the ordinary policy. Every bar met: {'yes' if ok else 'no'}.",
        "",
    ]

    # 7. How flights end
    lines += [
        "## 7. How flights end at density 0.80",
        "",
        "Share of all 2,000 flights of the ten kept snapshots of `truth_blank`, in percent.",
        "",
        "| Condition | Flights | Success | Crash | Out of bounds | Timed out |",
        "|---|---|---|---|---|---|",
    ]
    for c in (m20.CALM, m20.W10, m20.W20, m20.W20_BLANK):
        sh, n = outcome_shares(rows, new_names, c)
        lines.append(f"| {c} | {n} | " + " | ".join(f"{x:.1f}" for x in sh) + " |")

    out = ROOT / "results" / "blank_training" / "posthoc.md"
    out.write_text("\n".join(lines) + "\n")
    print(f"saved {out}")


if __name__ == "__main__":
    main()
