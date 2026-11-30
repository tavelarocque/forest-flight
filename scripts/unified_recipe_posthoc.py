"""Exploratory checks on milestone 25, written after the results existed.

    python scripts/unified_recipe_posthoc.py      # read the saved results, write posthoc.md

None of this was pre-registered and nothing is flown. Everything here is labelled
exploratory in results/unified_recipe/posthoc.md and is not a result of the milestone.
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
import unified_recipe as m25  # noqa: E402


def load():
    seeds = [15000 + 100 * i for i in range(10)]
    bases = m25.base_policies()
    data, rows = m25.load_all(ROOT / "results" / "unified_recipe", seeds, 20, bases)
    assert data is not None, "milestone 25 results are not complete"
    return seeds, bases, data, rows


def outcome_shares(rows, names, cell):
    keys = ("success", "crashed", "out_of_bounds", "timed_out")
    tot = {k: sum(sum(rows[(n, cell)][k]) for n in names) for k in keys}
    n = sum(len(rows[(n, cell)]["success"]) for n in names)
    return [100 * tot[k] / n for k in keys], n


def sign_flip_hits(diffs: np.ndarray) -> int:
    real = abs(float(diffs.mean()))
    hits = 0
    for signs in itertools.product((-1.0, 1.0), repeat=len(diffs)):
        if abs(float(np.mean(diffs * signs))) >= real - 1e-9:
            hits += 1
    return hits


def main() -> None:
    seeds, bases, data, rows = load()
    uni, base = data["uni"], data["base"]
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
        "# Milestone 25: exploratory checks",
        "",
        "Written after the results existed. None of this was pre-registered and none of it is a result of the milestone. "
        "Nothing was flown for it: every number comes from `results/unified_recipe/results.jsonl`.",
        "",
    ]

    # 1. The files
    exclusive = all(
        sum(v[k][i] for k in ("success", "crashed", "out_of_bounds", "timed_out")) == 1
        for v in rows.values()
        for i in range(v["episodes"])
    )
    val_seeds = sorted({v["first_seed"] for v in rows.values() if v["cell"].startswith("val ")})
    test_seeds = sorted({v["first_seed"] for v in rows.values() if not v["cell"].startswith("val ")})
    lines += [
        "## 1. The files",
        "",
        f"- {len(rows)} distinct cells (600 validation + 370 test). Every flight ends in exactly one of "
        f"success, crash, out of bounds or timeout: {'yes' if exclusive else 'NO'}.",
        f"- Validation forests start at {val_seeds}, sealed test forests start at {test_seeds}.",
        "",
    ]

    # 2. Permutation deals
    lines += [
        "## 2. Are the differences between groups more than chance?",
        "",
        "20,000 random deals of two groups of ten. Forests are held fixed, so this understates forest-to-forest variation.",
        "",
        "| Comparison | Condition | Real difference | Random deals as large |",
        "|---|---|---|---|",
    ]
    ul = uni["Last snapshot"]
    for b_key, conds in (
        (m25.BOTH_EST, (m25.T_CALM, m25.T_W10, m25.T_W20, m25.T_LAG110, "avg4", m25.T_BLANK)),
        (m25.BOTH_TRUTH, (m25.T_CALM, m25.T_W10, m25.T_W20, m25.T_LAG110, "avg4", m25.T_BLANK)),
        (m25.HISTORY, (m25.T_CALM, m25.T_W10, m25.T_W20, m25.T_LAG110, "avg4")),
    ):
        for c in conds:
            real, hits = deal(ul[c], base[b_key][c])
            lines.append(f"| unified (last) against {m25.LABEL[b_key]} | {c} | {real:+.1f} | {hits} of 20,000 |")

    # 3. Paired comparison: chosen minus last snapshot
    lines += [
        "",
        "## 3. Unified chosen snapshot minus last snapshot (paired across 10 runs)",
        "",
        "| Condition | Last | Chosen | Chosen minus last (SE) | Better / same / worse | Sign patterns as large (of 1,024) |",
        "|---|---|---|---|---|---|",
    ]
    uc = uni["Chosen"]
    for c in (m25.T_CALM, m25.T_W10, m25.T_W20, m25.T_LAG110, "avg4", m25.T_BLANK, m25.T_FLIP_MON):
        d = uc[c] - ul[c]
        better = int((d > 1e-9).sum())
        worse = int((d < -1e-9).sum())
        same = len(d) - better - worse
        hits = sign_flip_hits(d)
        lines.append(
            f"| {c} | {ul[c].mean():.1f} | {uc[c].mean():.1f} | {d.mean():+.1f} ({se(d):.1f}) | "
            f"{better} / {same} / {worse} | {hits} of 1,024 |"
        )

    # 4. Validation learning curve and late-training wander
    val_d = data["val"]["density"]
    sub = val_d[:, 10:]
    step_move = np.abs(np.diff(sub, axis=1)).mean(axis=1)
    span = sub.max(axis=1) - sub.min(axis=1)
    q3_step = np.abs(np.diff(val_d[:, 10:15], axis=1)).mean(axis=1)
    q4_step = np.abs(np.diff(val_d[:, 15:20], axis=1)).mean(axis=1)
    lines += [
        "",
        "## 4. Validation learning curve (density 0.50, 10% wind, drag, IMU)",
        "",
        "- Mean by snapshot 1 to 20: " + ", ".join(f"{v:.1f}" for v in val_d.mean(axis=0)) + ".",
        f"- Second-half validation wander (snapshots 11 to 20): mean abs(step change) {step_move.mean():.1f} (SE {se(step_move):.1f}), "
        f"mean span {span.mean():.1f} (SE {se(span):.1f}).",
        f"- Quarter split: snapshots 11 to 15 mean abs(step change) {q3_step.mean():.1f}, snapshots 16 to 20 {q4_step.mean():.1f}.",
    ]

    # 5. Spread across runs
    lines += [
        "",
        "## 5. Spread across runs (lowest to highest, sd)",
        "",
        "| Group | Calm | Wind 10% | Wind 20% | 4-cond avg | 20% blank | 20% flip+mon |",
        "|---|---|---|---|---|---|---|",
    ]
    scols = (m25.T_CALM, m25.T_W10, m25.T_W20, "avg4", m25.T_BLANK, m25.T_FLIP_MON)
    for label, d in (
        ("unified (last)", ul),
        ("unified (chosen)", uc),
        (m25.LABEL[m25.BOTH_EST], base[m25.BOTH_EST]),
        (m25.LABEL[m25.BOTH_TRUTH], base[m25.BOTH_TRUTH]),
        (m25.LABEL[m25.HISTORY], base[m25.HISTORY]),
    ):
        vals = [f"{d[c].min():.1f} to {d[c].max():.1f} (sd {d[c].std(ddof=1):.1f})" if c in d else "" for c in scols]
        lines.append(f"| {label} | " + " | ".join(vals) + " |")

    # 6. How flights end (unified, last snapshot)
    lines += [
        "",
        "## 6. How flights end at density 0.80 (`unified`, last snapshot)",
        "",
        "Share of all 2,000 flights of the ten `unified` last snapshots, in percent.",
        "",
        "| Condition | Flights | Success | Crash | Out of bounds | Timed out |",
        "|---|---|---|---|---|---|",
    ]
    last_names = [m10.name(s, 20) for s in seeds]
    for c in (m25.T_CALM, m25.T_W10, m25.T_W20, m25.T_LAG110, m25.T_BLANK, m25.T_FLIP_MON):
        sh, n = outcome_shares(rows, last_names, c)
        lines.append(f"| {c} | {n} | " + " | ".join(f"{x:.1f}" for x in sh) + " |")

    out = ROOT / "results" / "unified_recipe" / "posthoc.md"
    out.write_text("\n".join(lines) + "\n")
    print(f"saved {out}")


if __name__ == "__main__":
    main()
