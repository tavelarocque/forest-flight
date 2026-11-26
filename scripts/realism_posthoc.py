"""Follow-up checks on the M14 realism result. Exploratory, written after the results.
Uses only saved per-forest outcomes. Nothing is flown.

    python scripts/realism_posthoc.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import realism as m14  # noqa: E402

RESULTS = ROOT / "results" / "realism"
FINAL, LAST, BEFORE, CLASSICAL = m14.FINAL, m14.LAST, m14.BEFORE, m14.CLASSICAL
IN_RANGE, DENSE, IDEAL = m14.IN_RANGE, m14.DENSE, m14.IDEAL


def main() -> None:
    score, cells = m14.tables(RESULTS)
    se = m14.se

    def drop(g, d, c):
        return score[g][d][IDEAL] - score[g][d][c]

    def ends(group, d, c):
        rows = [v for (p, dd, cc), v in cells.items() if v["group"] == group and dd == d and cc == c]
        return [100 * float(np.mean([np.mean(v[k]) for v in rows])) for k in ("success", "crashed", "out_of_bounds", "timed_out")]

    lines = ["# Realism: follow-up checks", "", "Exploratory, run after the pre-registered results. Not pre-registered tests.", "",
             "## The files", "",
             f"- {len(cells)} cells. Forests per cell: {sorted({v['episodes'] for v in cells.values()})}. Starting seed: "
             f"{sorted({v['first_seed'] for v in cells.values()})}.",
             f"- In the ideal simulator on these new forests the final policy scores {score[FINAL][DENSE][IDEAL].mean():.1f} at density 0.80 "
             f"and the last snapshot {score[LAST][DENSE][IDEAL].mean():.1f}. Milestone 13 measured 87.7 and 72.0 on other forests."]

    lines += ["", "## Which effect costs what", "", "Points the final policy loses against ideal, with standard errors over ten policies.", "",
              "| Effect | Density 0.15: low | middle | high | Density 0.80: low | middle | high |", "|---|---|---|---|---|---|---|"]
    for f in m14.FACTORS:
        row = [f"{drop(FINAL, d, m14.single(f, k)).mean():.1f} ({se(drop(FINAL, d, m14.single(f, k))):.1f})" for d in (IN_RANGE, DENSE) for k in range(3)]
        lines.append(f"| {f} | " + " | ".join(row) + " |")
    row = [f"{drop(FINAL, d, m14.everything(k)).mean():.1f} ({se(drop(FINAL, d, m14.everything(k))):.1f})" for d in (IN_RANGE, DENSE) for k in range(3)]
    lines.append("| everything together | " + " | ".join(row) + " |")
    sums = [sum(drop(FINAL, DENSE, m14.single(f, k)).mean() for f in m14.FACTORS) for k in range(3)]
    lines += ["", f"At density 0.80 the five single losses add up to {sums[0]:.1f}, {sums[1]:.1f} and {sums[2]:.1f} points at the three strengths. "
              f"Everything together, which also adds range noise, loses {drop(FINAL, DENSE, m14.everything(0)).mean():.1f}, "
              f"{drop(FINAL, DENSE, m14.everything(1)).mean():.1f} and {drop(FINAL, DENSE, m14.everything(2)).mean():.1f}."]

    lines += ["", "## How flights end", "", "The final policy, percent of flights.", "",
              "| Condition | Density | Reached the goal | Crashed | Left the area | Ran out of time |", "|---|---|---|---|---|---|"]
    for c in (IDEAL, m14.single("wind", 1), m14.single("wind", 2), m14.single("motor lag", 1), m14.single("motor lag", 2),
              m14.single("sensor rate", 2), m14.everything(1)):
        for d in (IN_RANGE, DENSE):
            e = ends(FINAL, d, c)
            lines.append(f"| {c} | {d[8:]} | {e[0]:.1f} | {e[1]:.1f} | {e[2]:.1f} | {e[3]:.1f} |")

    lines += ["", "## The learned policy against the classical pilot", "", "Points lost against ideal in the training range (density 0.15).", "",
              "| Condition | Final policy | Classical pilot |", "|---|---|---|"]
    for c in [m14.everything(k) for k in range(3)] + [m14.single(f, 2) for f in m14.FACTORS]:
        lines.append(f"| {c} | {drop(FINAL, IN_RANGE, c).mean():.1f} | {drop(CLASSICAL, IN_RANGE, c)[0]:.1f} |")

    lines += ["", "## Does the chosen snapshot stay ahead of the last one?", "",
              "Chosen minus last, the same ten runs, at density 0.80 unless stated.", "",
              "| Condition | Chosen minus last |", "|---|---|"]
    for c in [IDEAL] + [m14.everything(k) for k in range(3)] + [m14.single(f, k) for f in ("motor lag", "wind", "extra mass") for k in (1, 2)]:
        diff = score[FINAL][DENSE][c] - score[LAST][DENSE][c]
        lines.append(f"| {c} | {diff.mean():+.1f} ({se(diff):.1f}) |")
    for c in (m14.single("motor lag", 2), m14.single("extra mass", 2)):
        diff = score[FINAL][IN_RANGE][c] - score[LAST][IN_RANGE][c]
        lines.append(f"| {c}, density 0.15 | {diff.mean():+.1f} ({se(diff):.1f}) |")
    lag = m14.single("motor lag", 2)
    lines += ["", f"With 80 ms of motor lag in the training range, policy by policy. Final: {', '.join(f'{x:.0f}' for x in score[FINAL][IN_RANGE][lag])}. "
              f"Last: {', '.join(f'{x:.0f}' for x in score[LAST][IN_RANGE][lag])}. "
              f"Trained as before: {', '.join(f'{x:.0f}' for x in score[BEFORE][IN_RANGE][lag])}."]

    mid = m14.everything(1)
    lines += ["", "## Blocked-trained against trained as before", "",
              "| Condition | Density | Blocked-trained, chosen | Trained as before, chosen | Difference |", "|---|---|---|---|---|"]
    for c in (IDEAL, m14.everything(0), mid):
        a, b = score[FINAL][DENSE][c], score[BEFORE][DENSE][c]
        gap = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
        lines.append(f"| {c} | 0.80 | {a.mean():.1f} | {b.mean():.1f} | {a.mean() - b.mean():+.1f} ({gap:.1f}) |")
    lines += ["", f"Final policy with everything at the middle strength, policy by policy at density 0.80: "
              f"{', '.join(f'{x:.0f}' for x in score[FINAL][DENSE][mid])}."]

    text = "\n".join(lines) + "\n"
    (RESULTS / "posthoc.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
