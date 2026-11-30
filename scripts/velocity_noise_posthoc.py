"""Exploratory checks on milestone 26, written after the results existed.

    python scripts/velocity_noise_posthoc.py      # read the saved results, write posthoc.md

None of this was pre-registered and nothing is flown. Everything here is labelled
exploratory in results/velocity_noise/posthoc.md and is not a result of the milestone.
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import lag_training as m15  # noqa: E402
import velocity_noise as m26  # noqa: E402


def load():
    policies = m26.chosen_policies()
    s, rows = m26.load(ROOT / "results" / "velocity_noise", policies)
    assert s is not None, "milestone 26 results are not complete"
    return policies, s, rows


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
    policies, s, rows = load()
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
        "# Milestone 26: exploratory checks",
        "",
        "Written after the results existed. None of this was pre-registered and none of it is a result of the milestone. "
        "Nothing was flown for it: every number comes from `results/velocity_noise/results.jsonl`.",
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
        f"- {len(rows)} distinct cells (pre-registered: 300). Every flight ends in exactly one of "
        f"success, crash, out of bounds or timeout: {'yes' if exclusive else 'NO'}.",
        f"- Test forests start at {sorted({v['first_seed'] for v in rows.values()})}, "
        f"{sorted({v['episodes'] for v in rows.values()})} forests per cell.",
        "",
    ]

    # 2. Paired changes vs exact velocity across all three groups
    lines += [
        "## 2. Paired changes relative to exact velocity (all three groups)",
        "",
        "| Group | Regime | Diff vs exact (SE) | Better / same / worse | Sign patterns as large (of 1,024) |",
        "|---|---|---|---|---|",
    ]
    for g in m26.GROUPS:
        for base_c, test_cs in (
            (m26.CALM_EXACT, (m26.CALM_N05, m26.CALM_N15, m26.CALM_N30, m26.CALM_BIAS)),
            (m26.W20_EXACT, (m26.W20_N05, m26.W20_N15, m26.W20_N30, m26.W20_BIAS)),
        ):
            for c in test_cs:
                d = s[g][c] - s[g][base_c]
                better = int((d > 1e-9).sum())
                worse = int((d < -1e-9).sum())
                same = len(d) - better - worse
                hits = sign_flip_hits(d)
                lines.append(
                    f"| {m26.LABEL[g]} | {c} | {d.mean():+.1f} ({se(d):.1f}) | "
                    f"{better} / {same} / {worse} | {hits} of 1,024 |"
                )

    # 3. Constant bias vs harsh zero-mean noise
    lines += [
        "",
        "## 3. Constant per-flight bias (0.10 m/s) vs harsh zero-mean noise (0.30 m/s)",
        "",
        "Paired difference `noise 0.05 + bias 0.10` minus `noise 0.30` (negative means bias hurts more than 0.30 m/s zero-mean noise):",
        "",
        "| Group | Calm: bias minus 0.30 noise (SE) | Wind 20%: bias minus 0.30 noise (SE) |",
        "|---|---|---|",
    ]
    for g in m26.GROUPS:
        dc = s[g][m26.CALM_BIAS] - s[g][m26.CALM_N30]
        dw = s[g][m26.W20_BIAS] - s[g][m26.W20_N30]
        lines.append(f"| {m26.LABEL[g]} | {dc.mean():+.1f} ({se(dc):.1f}) | {dw.mean():+.1f} ({se(dw):.1f}) |")

    # 4. Permutation deals between groups
    lines += [
        "",
        "## 4. Are the differences between groups more than chance?",
        "",
        "20,000 random deals of two groups of ten. Forests are held fixed.",
        "",
        "| Comparison | Condition | Real difference | Random deals as large |",
        "|---|---|---|---|",
    ]
    for other in (m26.HISTORY, m26.LINEAR_LR):
        for c in (m26.CALM_EXACT, m26.CALM_BIAS, m26.W20_EXACT, m26.W20_N30, m26.W20_BIAS):
            real, hits = deal(s[m26.UNIFIED][c], s[other][c])
            lines.append(f"| {m26.LABEL[m26.UNIFIED]} against {m26.LABEL[other]} | {c} | {real:+.1f} | {hits} of 20,000 |")

    # 5. Spread across runs
    lines += [
        "",
        "## 5. Spread across runs (lowest to highest, sd)",
        "",
        "| Group | Calm exact | Calm 0.30 | Calm bias | Wind 20% exact | Wind 20% 0.30 | Wind 20% bias |",
        "|---|---|---|---|---|---|---|",
    ]
    scols = (m26.CALM_EXACT, m26.CALM_N30, m26.CALM_BIAS, m26.W20_EXACT, m26.W20_N30, m26.W20_BIAS)
    for g in m26.GROUPS:
        vals = [f"{s[g][c].min():.1f} to {s[g][c].max():.1f} (sd {s[g][c].std(ddof=1):.1f})" for c in scols]
        lines.append(f"| {m26.LABEL[g]} | " + " | ".join(vals) + " |")

    # 6. How flights end (unified)
    lines += [
        "",
        "## 6. How flights end at density 0.80 (`unified`, last snapshot)",
        "",
        "Share of all 2,000 flights of the ten `unified` policies, in percent.",
        "",
        "| Condition | Flights | Success | Crash | Out of bounds | Timed out |",
        "|---|---|---|---|---|---|",
    ]
    u_names = [n for n, _ in policies[m26.UNIFIED]]
    for c in (m26.CALM_EXACT, m26.CALM_N30, m26.CALM_BIAS, m26.W20_EXACT, m26.W20_N30, m26.W20_BIAS):
        sh, n = outcome_shares(rows, u_names, c)
        lines.append(f"| {c} | {n} | " + " | ".join(f"{x:.1f}" for x in sh) + " |")

    out = ROOT / "results" / "velocity_noise" / "posthoc.md"
    out.write_text("\n".join(lines) + "\n")
    print(f"saved {out}")


if __name__ == "__main__":
    main()
