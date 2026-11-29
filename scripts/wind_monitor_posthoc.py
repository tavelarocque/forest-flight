"""Exploratory checks on milestone 24, written after the results existed.

    python scripts/wind_monitor_posthoc.py      # read the saved results, write posthoc.md

None of this was pre-registered and nothing is flown. Everything here is labelled
exploratory in results/wind_monitor/posthoc.md and is not a result of the milestone.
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
import wind_monitor as m24  # noqa: E402


def load():
    policies = m24.chosen_policies()
    loaded, rows = m24.load(ROOT / "results" / "wind_monitor", policies)
    assert loaded is not None, "milestone 24 results are not complete"
    s, trips = loaded
    return policies, s, trips, rows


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
    policies, s, trips, rows = load()
    se = m15.se

    pairs = [
        ("calm, imu", m24.CALM_RAW, m24.CALM_MON),
        ("wind 20%, imu", m24.W20_RAW, m24.W20_MON),
        ("wind 20%, flipped (-imu)", m24.FLIP_RAW, m24.FLIP_MON),
        ("wind 20%, large bias (+0.30)", m24.BIAS_RAW, m24.BIAS_MON),
        ("wind 20%, mid-flight flip (1.5 s)", m24.MFLIP_RAW, m24.MFLIP_MON),
        ("wind 20%, frozen (1.0 s)", m24.FRZ_RAW, m24.FRZ_MON),
    ]

    lines = [
        "# Milestone 24: exploratory checks",
        "",
        "Written after the results existed. None of this was pre-registered and none of it is a result of the milestone. "
        "Nothing was flown for it: every number comes from `results/wind_monitor/results.jsonl`.",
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
        f"- {len(rows)} distinct cells (pre-registered: 280). Every flight ends in exactly one of "
        f"success, crash, out of bounds or timeout: {'yes' if exclusive else 'NO'}.",
        f"- Test forests start at {sorted({v['first_seed'] for v in rows.values()})}, "
        f"{sorted({v['episodes'] for v in rows.values()})} forests per cell.",
        "",
    ]

    # 2. Trip timing and detection latency
    lines += [
        "## 2. Detection latency (mean trip step on tripped flights)",
        "",
        "Control rate is 50 Hz (0.02 s per step). Warm-up is 10 steps (0.20 s) plus 5 consecutive steps "
        "(0.10 s), so the earliest possible trip is step 14 (0.28 s). Mid-flight flip begins at step 75 (1.50 s) "
        "and frozen begins at step 50 (1.00 s).",
        "",
        "| Group | Condition | Trip rate (%) | Mean trip step | Mean trip time (s) |",
        "|---|---|---|---|---|",
    ]
    for g in m24.WIND_GROUPS:
        names = [n for n, _ in policies[g]]
        for title, _, mon in pairs:
            steps = [rows[(n, mon)]["mean_trip_step"] for n in names if rows[(n, mon)]["mean_trip_step"] is not None]
            tr = trips[g][mon].mean()
            if steps:
                ms = float(np.mean(steps))
                lines.append(f"| {m24.LABEL[g]} | {title} | {tr:.1f} | {ms:.1f} | {ms * 0.02:.2f} |")
            else:
                lines.append(f"| {m24.LABEL[g]} | {title} | {tr:.1f} | none | none |")

    # 3. Paired policy-by-policy counts and exact sign-flip checks
    lines += [
        "",
        "## 3. Paired policy counts and exact sign-flip checks (1,024 sign patterns)",
        "",
        "Each row compares monitored minus unmonitored across the ten policies of a group on the same 200 forests.",
        "",
        "| Group | Condition | Diff (SE) | Better / same / worse | Sign patterns as large (of 1,024) |",
        "|---|---|---|---|---|",
    ]
    for g in m24.WIND_GROUPS:
        for title, raw, mon in pairs:
            d = s[g][mon] - s[g][raw]
            better = int((d > 1e-9).sum())
            worse = int((d < -1e-9).sum())
            same = len(d) - better - worse
            hits = sign_flip_hits(d)
            lines.append(
                f"| {m24.LABEL[g]} | {title} | {d.mean():+.1f} ({se(d):.1f}) | "
                f"{better} / {same} / {worse} | {hits} of 1,024 |"
            )

    # 4. Why M5 missed: unmonitored large bias vs blank floor
    lines += [
        "",
        "## 4. Why M5 missed: unmonitored large bias (+0.30) against the blank floor",
        "",
        "A blanking monitor cannot score higher than a whole-flight blank input when it trips immediately. "
        "Comparing unmonitored `+0.30` bias directly against the blank floor shows why blanking did not help:",
        "",
        "| Group | Unmonitored +0.30 bias | Monitored +0.30 bias | Whole-flight blank | Unmonitored minus blank (SE) | Monitored minus blank (SE) |",
        "|---|---|---|---|---|---|",
    ]
    for g in m24.WIND_GROUPS:
        ub = s[g][m24.BIAS_RAW] - s[g][m24.W20_BLANK]
        mb = s[g][m24.BIAS_MON] - s[g][m24.W20_BLANK]
        lines.append(
            f"| {m24.LABEL[g]} | {s[g][m24.BIAS_RAW].mean():.1f} | {s[g][m24.BIAS_MON].mean():.1f} | "
            f"{s[g][m24.W20_BLANK].mean():.1f} | {ub.mean():+.1f} ({se(ub):.1f}) | {mb.mean():+.1f} ({se(mb):.1f}) |"
        )

    # 5. Spread across runs
    lines += [
        "",
        "## 5. Spread across runs (lowest to highest, sd)",
        "",
        "| Group | Calm, mon | Wind 20%, mon | Flipped, raw | Flipped, mon | Mid-flip, mon | Frozen, mon | Blank |",
        "|---|---|---|---|---|---|---|---|",
    ]
    spread_cells = (m24.CALM_MON, m24.W20_MON, m24.FLIP_RAW, m24.FLIP_MON, m24.MFLIP_MON, m24.FRZ_MON, m24.W20_BLANK)
    for g in m24.WIND_GROUPS:
        vals = [f"{s[g][c].min():.1f} to {s[g][c].max():.1f} (sd {s[g][c].std(ddof=1):.1f})" for c in spread_cells]
        lines.append(f"| {m24.LABEL[g]} | " + " | ".join(vals) + " |")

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
    be_names = [n for n, _ in policies[m24.BOTH_EST]]
    for c in (
        m24.W20_RAW, m24.FLIP_RAW, m24.FLIP_MON, m24.BIAS_RAW, m24.BIAS_MON,
        m24.MFLIP_RAW, m24.MFLIP_MON, m24.FRZ_RAW, m24.FRZ_MON, m24.W20_BLANK,
    ):
        sh, n = outcome_shares(rows, be_names, c)
        lines.append(f"| {c} | {n} | " + " | ".join(f"{x:.1f}" for x in sh) + " |")

    out = ROOT / "results" / "wind_monitor" / "posthoc.md"
    out.write_text("\n".join(lines) + "\n")
    print(f"saved {out}")


if __name__ == "__main__":
    main()
