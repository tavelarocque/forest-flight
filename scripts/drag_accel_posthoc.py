"""Exploratory checks on milestone 22, written after the results existed.

    python scripts/drag_accel_posthoc.py      # read the saved results, write posthoc.md

None of this was pre-registered and nothing is flown. Everything here is labelled
exploratory in results/drag_accel/posthoc.md and is not a result of the milestone.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import drag_accel as m22  # noqa: E402
import lag_training as m15  # noqa: E402


def load():
    policies = m22.chosen_policies()
    s, rows = m22.load(ROOT / "results" / "drag_accel", policies)
    assert s is not None, "milestone 22 results are not complete"
    return policies, s, rows


def outcome_shares(rows, names, cell):
    keys = ("success", "crashed", "out_of_bounds", "timed_out")
    tot = {k: sum(sum(rows[(n, cell)][k]) for n in names) for k in keys}
    n = sum(len(rows[(n, cell)]["success"]) for n in names)
    return [100 * tot[k] / n for k in keys], n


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
        "# Milestone 22: exploratory checks",
        "",
        "Written after the results existed. None of this was pre-registered and none of it is a result of the milestone. "
        "Nothing was flown for it: every number comes from `results/drag_accel/results.jsonl`.",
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
        f"- {len(rows)} distinct cells (pre-registered: 350). Every flight ends in exactly one of "
        f"success, crash, out of bounds or timeout: {'yes' if exclusive else 'NO'}.",
        f"- Test forests start at {sorted({v['first_seed'] for v in rows.values()})}, "
        f"{sorted({v['episodes'] for v in rows.values()})} forests per cell.",
        "",
    ]

    # 2. Paired effect of drag across all four groups (20% wind)
    lines += [
        "## 2. Effect of turning on drag in a 20% wind, across all four groups",
        "",
        "Paired policy by policy on the same 200 forests: `dense, wind 20%, drag` minus `dense, wind 20%, no drag, imu`.",
        "",
        "| Group | No drag | With drag (0.25 s^-1) | Drag minus no drag (SE) | Policies improved |",
        "|---|---|---|---|---|",
    ]
    for g in m22.GROUPS:
        d = s[g][m22.W20_DRAG] - s[g][m22.W20_NODRAG]
        lines.append(
            f"| {m22.LABEL[g]} | {s[g][m22.W20_NODRAG].mean():.1f} | {s[g][m22.W20_DRAG].mean():.1f} | "
            f"{d.mean():+.1f} ({se(d):.1f}) | {int((d > 0).sum())} of {len(d)} |"
        )

    # 3. Failure modes across all three wind-input groups
    lines += [
        "",
        "## 3. Failure modes in 20% wind with drag, across all three wind-input groups",
        "",
        "Paired differences policy by policy against `dense, wind 20%, drag` (IMU) and against `blank`.",
        "",
        "| Group | IMU | Mid-blank vs IMU | Frozen vs blank | Flipped vs blank | IMU vs blank |",
        "|---|---|---|---|---|---|",
    ]
    for g in m22.WIND_GROUPS:
        mb = s[g][m22.W20_MIDBLANK] - s[g][m22.W20_DRAG]
        fr = s[g][m22.W20_FROZEN] - s[g][m22.W20_BLANK]
        fl = s[g][m22.W20_FLIPPED] - s[g][m22.W20_BLANK]
        ib = s[g][m22.W20_DRAG] - s[g][m22.W20_BLANK]
        lines.append(
            f"| {m22.LABEL[g]} | {s[g][m22.W20_DRAG].mean():.1f} | {mb.mean():+.1f} ({se(mb):.1f}) | "
            f"{fr.mean():+.1f} ({se(fr):.1f}) | {fl.mean():+.1f} ({se(fl):.1f}) | {ib.mean():+.1f} ({se(ib):.1f}) |"
        )

    # 4. Permutation deals
    lines += [
        "",
        "## 4. Are the differences between groups more than chance?",
        "",
        "20,000 random deals of two groups of ten. Forests are held fixed, so this understates forest-to-forest variation.",
        "",
        "| Comparison | Condition | Real difference | Random deals as large |",
        "|---|---|---|---|",
    ]
    comps = [
        (m22.BOTH_EST, m22.HISTORY, (m22.CALM_DRAG, m22.W10_DRAG, m22.W20_DRAG, "drag_avg")),
        (m22.BOTH_TRUTH, m22.BOTH_EST, (m22.CALM_DRAG, m22.W10_DRAG, m22.W20_DRAG, "drag_avg", m22.W20_FLIPPED)),
        (m22.TRUTH_BLANK, m22.BOTH_EST, (m22.CALM_DRAG, m22.W10_DRAG, m22.W20_DRAG, "drag_avg", m22.W20_FLIPPED)),
    ]
    for a, b, cs in comps:
        for c in cs:
            real, hits = deal(s[a][c], s[b][c])
            lines.append(f"| {m22.LABEL[a]} against {m22.LABEL[b]} | {c} | {real:+.1f} | {hits} of 20,000 |")

    # 5. Spread across runs
    lines += [
        "",
        "## 5. Spread across runs",
        "",
        "Lowest to highest, and standard deviation across the ten policies of each group.",
        "",
        "| Group | Calm, drag | Wind 20%, drag | Wind 20%, drag, blank | Wind 20%, drag, flipped |",
        "|---|---|---|---|---|",
    ]
    for g in m22.GROUPS:
        cells = [m22.CALM_DRAG, m22.W20_DRAG, m22.W20_BLANK, m22.W20_FLIPPED]
        vals = [
            f"{s[g][c].min():.1f} to {s[g][c].max():.1f} (sd {s[g][c].std(ddof=1):.1f})"
            if not (g == m22.HISTORY and c in m22.SAME_AS)
            else ""
            for c in cells
        ]
        lines.append(f"| {m22.LABEL[g]} | " + " | ".join(vals) + " |")

    # 6. How flights end (both_estimate)
    lines += [
        "",
        "## 6. How flights end at density 0.80 (`both_estimate`)",
        "",
        "Share of all 2,000 flights of the ten `both_estimate` policies, in percent.",
        "",
        "| Condition | Flights | Success | Crash | Out of bounds | Timed out |",
        "|---|---|---|---|---|---|",
    ]
    be_names = [n for n, _ in policies[m22.BOTH_EST]]
    for c in (m22.CALM_DRAG, m22.W20_DRAG, m22.W20_MIDBLANK, m22.W20_FROZEN, m22.W20_BLANK, m22.W20_FLIPPED):
        sh, n = outcome_shares(rows, be_names, c)
        lines.append(f"| {c} | {n} | " + " | ".join(f"{x:.1f}" for x in sh) + " |")

    out = ROOT / "results" / "drag_accel" / "posthoc.md"
    out.write_text("\n".join(lines) + "\n")
    print(f"saved {out}")


if __name__ == "__main__":
    main()
