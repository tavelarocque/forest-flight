"""Exploratory checks on milestone 23, written after the results existed.

    python scripts/lr_decay_posthoc.py      # read the saved results, write posthoc.md

None of this was pre-registered and nothing is flown. Everything here is labelled
exploratory in results/lr_decay/posthoc.md and is not a result of the milestone.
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
import long_training as m17  # noqa: E402
import lr_decay as m23  # noqa: E402

SEEDS = [14000 + 100 * i for i in range(10)]


def load():
    lin, lin_cells = m23.load_group(m23.folders("")["results"], SEEDS, 20, require_all_test=True)
    const, con_cells = m23.load_group(m17.folders("")["results"], m23.M17_SEEDS, 20, require_all_test=True)
    assert lin is not None and const is not None, "milestone 23 and 17 results are needed"
    return lin, lin_cells, const, con_cells


def outcome_shares(cells, names, cell):
    keys = ("success", "crashed", "out_of_bounds", "timed_out")
    tot = {k: sum(sum(cells[(n, cell)][k]) for n in names) for k in keys}
    n = sum(len(cells[(n, cell)]["success"]) for n in names)
    return [100 * tot[k] / n for k in keys], n


def main() -> None:
    lin, lin_cells, const, _ = load()
    se = m15.se
    rng = np.random.default_rng(0)

    def deal(a, b):
        pooled, real = np.concatenate([a, b]), a.mean() - b.mean()
        hits = 0
        for _ in range(20000):
            x = rng.permutation(pooled)
            hits += abs(x[: len(a)].mean() - x[len(a) :].mean()) >= abs(real) - 1e-9
        return real, hits

    lines = [
        "# Milestone 23: exploratory checks",
        "",
        "Written after the results existed. None of this was pre-registered and none of it is a result of the milestone. "
        "Nothing was flown for it: every number comes from `results/lr_decay/results.jsonl` and `results/long_training/results.jsonl`.",
        "",
    ]

    # 1. The files
    exclusive = all(
        sum(v[k][i] for k in ("success", "crashed", "out_of_bounds", "timed_out")) == 1
        for v in lin_cells.values()
        for i in range(v["episodes"])
    )
    lines += [
        "## 1. The files",
        "",
        f"- {len(lin_cells)} distinct cells. Every flight ends in exactly one of success, crash, out of bounds or timeout: "
        f"{'yes' if exclusive else 'NO'}.",
        f"- Validation forests start at {sorted({v['first_seed'] for (p, c), v in lin_cells.items() if c.startswith('validation')})}, "
        f"test forests at {sorted({v['first_seed'] for (p, c), v in lin_cells.items() if c.startswith('test')})}.",
        "- Snapshots kept by the staged rule: " + ", ".join(str(int(k) + 1) for k in lin["picks"]["Chosen"]) + ".",
        "",
    ]

    # 2. Snapshot-by-snapshot curves (1 to 20)
    lines += [
        "## 2. Success by snapshot, 1 to 20 (density 0.80, mean of ten runs)",
        "",
        "| Series | " + " | ".join(str(k) for k in range(1, 21)) + " |",
        "|---|" + "---|" * 20,
    ]
    for label, arr in (
        ("constant_lr, wind 10%", const["dense"]),
        ("linear_lr, wind 10%", lin["dense"]),
        ("constant_lr, calm", const["calm"]),
        ("linear_lr, calm", lin["calm"]),
    ):
        lines.append(f"| {label} | " + " | ".join(f"{x:.1f}" for x in arr.mean(axis=0)) + " |")

    # 3. Late-training wander split into snapshots 11-15 vs 16-20
    lines += [
        "",
        "## 3. Wander in snapshots 11 to 15 vs snapshots 16 to 20 (density 0.80, wind 10%)",
        "",
        "Mean absolute step-to-step change and span, split into the third and fourth quarters of training.",
        "",
        "| Group | Snapshots 11 to 15: |step| (SE) | Snapshots 11 to 15: span (SE) | Snapshots 16 to 20: |step| (SE) | Snapshots 16 to 20: span (SE) |",
        "|---|---|---|---|---|",
    ]
    for label, arr in (("constant_lr", const["dense"]), ("linear_lr", lin["dense"])):
        q3, q4 = arr[:, 10:15], arr[:, 15:20]
        m3, s3 = np.abs(np.diff(q3, axis=1)).mean(axis=1), q3.max(axis=1) - q3.min(axis=1)
        m4, s4 = np.abs(np.diff(q4, axis=1)).mean(axis=1), q4.max(axis=1) - q4.min(axis=1)
        lines.append(
            f"| {label} | {m3.mean():.1f} ({se(m3):.1f}) | {s3.mean():.1f} ({se(s3):.1f}) | "
            f"{m4.mean():.1f} ({se(m4):.1f}) | {s4.mean():.1f} ({se(s4):.1f}) |"
        )

    # 4. Permutation deals
    lin_move, lin_span = m23.wander_metrics(lin["dense"])
    con_move, con_span = m23.wander_metrics(const["dense"])
    lin_gap = lin["kept"]["Chosen"][m17.DENSE] - lin["kept"]["Last snapshot"][m17.DENSE]
    con_gap = const["kept"]["Chosen"][m17.DENSE] - const["kept"]["Last snapshot"][m17.DENSE]
    lines += [
        "",
        "## 4. Are the differences between groups more than chance?",
        "",
        "20,000 random deals of two groups of ten. Forests are held fixed, so this understates forest-to-forest variation.",
        "",
        "| Quantity (linear_lr minus constant_lr) | Real difference | Random deals as large |",
        "|---|---|---|",
    ]
    for label, a, b in (
        ("Second-half |step change|, wind 10%", lin_move, con_move),
        ("Second-half span (max-min), wind 10%", lin_span, con_span),
        ("Final snapshot, wind 10%", lin["kept"]["Last snapshot"][m17.DENSE], const["kept"]["Last snapshot"][m17.DENSE]),
        ("Final snapshot, calm", lin["kept"]["Last snapshot"][m17.CALM], const["kept"]["Last snapshot"][m17.CALM]),
        ("Chosen snapshot, wind 10%", lin["kept"]["Chosen"][m17.DENSE], const["kept"]["Chosen"][m17.DENSE]),
        ("Chosen snapshot, calm", lin["kept"]["Chosen"][m17.CALM], const["kept"]["Chosen"][m17.CALM]),
        ("Chosen minus last gap, wind 10%", lin_gap, con_gap),
        ("Chosen snapshot, wind 20%", lin["kept"]["Chosen"][m17.STRONG], const["kept"]["Chosen"][m17.STRONG]),
        ("Chosen snapshot, calm 110 ms", lin["kept"]["Chosen"][m17.LONG_LAG], const["kept"]["Chosen"][m17.LONG_LAG]),
    ):
        real, hits = deal(a, b)
        lines.append(f"| {label} | {real:+.1f} | {hits} of 20,000 |")

    # 5. How flights end
    chosen_names = [m10.name(s, int(k) + 1) for s, k in zip(SEEDS, lin["picks"]["Chosen"])]
    last_names = [m10.name(s, 20) for s in SEEDS]
    lines += [
        "",
        "## 5. How flights end at density 0.80 (`linear_lr`)",
        "",
        "Share of all 2,000 flights of the ten runs, in percent.",
        "",
        "| Snapshot | Condition | Flights | Success | Crash | Out of bounds | Timed out |",
        "|---|---|---|---|---|---|---|",
    ]
    for label, names in (("Chosen", chosen_names), ("Last snapshot", last_names)):
        for c in (f"test {m17.DENSE}", f"test {m17.CALM}", f"test {m17.STRONG}"):
            sh, n = outcome_shares(lin_cells, names, c)
            lines.append(f"| {label} | {c.removeprefix('test ')} | {n} | " + " | ".join(f"{x:.1f}" for x in sh) + " |")

    out = ROOT / "results" / "lr_decay" / "posthoc.md"
    out.write_text("\n".join(lines) + "\n")
    print(f"saved {out}")


if __name__ == "__main__":
    main()
