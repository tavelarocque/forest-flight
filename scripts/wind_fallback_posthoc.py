"""Exploratory checks on milestone 27, written after the results existed.

    python scripts/wind_fallback_posthoc.py      # read the saved results, write posthoc.md

None of this was pre-registered and nothing is flown. Everything here is labelled
exploratory in results/wind_fallback/posthoc.md and is not a result of the milestone.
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
import wind_fallback as m27  # noqa: E402


def load():
    policies = m27.chosen_policies()
    loaded, rows = m27.load(ROOT / "results" / "wind_fallback", policies)
    assert loaded is not None, "milestone 27 results are not complete"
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

    lines = [
        "# Milestone 27: exploratory checks",
        "",
        "Written after the results existed. None of this was pre-registered and none of it is a result of the milestone. "
        "Nothing was flown for it: every number comes from `results/wind_fallback/results.jsonl`.",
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
        f"- {len(rows)} distinct cells (pre-registered: 260). Every flight ends in exactly one of "
        f"success, crash, out of bounds or timeout: {'yes' if exclusive else 'NO'}.",
        f"- Test forests start at {sorted({v['first_seed'] for v in rows.values()})}, "
        f"{sorted({v['episodes'] for v in rows.values()})} forests per cell.",
        "",
    ]

    # 2. Paired policy counts and exact sign-flip tests
    lines += [
        "## 2. Paired policy counts and exact sign-flip tests (`unified`)",
        "",
        "| Comparison | Diff (SE) | Better / same / worse | Sign patterns as large (of 1,024) |",
        "|---|---|---|---|",
    ]
    u = s[m27.UNIFIED]
    be = s[m27.BOTH_EST]
    paired_checks = [
        ("flipped: ref minus blank", u[m27.FLIP_REF] - u[m27.FLIP_BLANK]),
        ("flipped: ref minus normal IMU", u[m27.FLIP_REF] - u[m27.W20_RAW]),
        ("large bias: ref minus unmonitored", u[m27.BIAS_REF] - u[m27.BIAS_RAW]),
        ("large bias: ref minus blank", u[m27.BIAS_REF] - u[m27.BIAS_BLANK]),
        ("mid-flight flip: ref minus blank", u[m27.MFLIP_REF] - u[m27.MFLIP_BLANK]),
        ("frozen (1.0 s): ref minus blank", u[m27.FRZ_REF] - u[m27.FRZ_BLANK]),
        ("frozen (1.0 s): ref minus unmonitored", u[m27.FRZ_REF] - u[m27.FRZ_RAW]),
        ("flipped, noisy ref 0.05: ref minus blank", u[m27.FLIP_NOISY_REF] - u[m27.FLIP_BLANK]),
        ("flipped: noisy ref 0.05 minus clean ref 0.02", u[m27.FLIP_NOISY_REF] - u[m27.FLIP_REF]),
        ("ref flipped (-vel): ref minus blank", u[m27.REFFLIP_REF] - u[m27.REFFLIP_BLANK]),
        ("both_estimate flipped: ref minus blank", be[m27.FLIP_REF] - be[m27.FLIP_BLANK]),
        ("both_estimate large bias: ref minus blank", be[m27.BIAS_REF] - be[m27.BIAS_BLANK]),
        ("both_estimate frozen: ref minus unmonitored", be[m27.FRZ_REF] - be[m27.FRZ_RAW]),
    ]
    for label, d in paired_checks:
        better = int((d > 1e-9).sum())
        worse = int((d < -1e-9).sum())
        same = len(d) - better - worse
        hits = sign_flip_hits(d)
        lines.append(
            f"| {label} | {d.mean():+.1f} ({se(d):.1f}) | {better} / {same} / {worse} | {hits} of 1,024 |"
        )

    # 3. Mean trip times
    lines += [
        "",
        "## 3. Monitor trip timing (`unified`, `ref_fallback`)",
        "",
        "| Condition | Trip rate (%) | Mean trip step | Mean trip time (s) |",
        "|---|---|---|---|",
    ]
    u_names = [n for n, _ in policies[m27.UNIFIED]]
    for c in (m27.CALM_REF, m27.W20_REF, m27.FLIP_REF, m27.BIAS_REF, m27.MFLIP_REF, m27.FRZ_REF, m27.FLIP_NOISY_REF, m27.REFFLIP_REF):
        tr = 100 * np.mean([rows[(n, c)]["trip_rate"] for n in u_names])
        steps = [rows[(n, c)]["mean_trip_step"] for n in u_names if rows[(n, c)]["mean_trip_step"] is not None]
        if steps:
            ms = float(np.mean(steps))
            lines.append(f"| {c} | {tr:.1f} | {ms:.1f} | {ms * 0.02:.2f} |")
        else:
            lines.append(f"| {c} | {tr:.1f} | - | - |")

    # 4. How flights end
    lines += [
        "",
        "## 4. How flights end at density 0.80 (`unified`, 2,000 flights per cell)",
        "",
        "| Condition | Flights | Success | Crash | Out of bounds | Timed out |",
        "|---|---|---|---|---|---|",
    ]
    for c in (
        m27.W20_RAW, m27.FLIP_RAW, m27.FLIP_BLANK, m27.FLIP_REF,
        m27.BIAS_RAW, m27.BIAS_BLANK, m27.BIAS_REF,
        m27.FRZ_RAW, m27.FRZ_BLANK, m27.FRZ_REF,
        m27.FLIP_NOISY_REF, m27.REFFLIP_BLANK, m27.REFFLIP_REF,
    ):
        sh, n = outcome_shares(rows, u_names, c)
        lines.append(f"| {c} | {n} | " + " | ".join(f"{x:.1f}" for x in sh) + " |")

    out = ROOT / "results" / "wind_fallback" / "posthoc.md"
    out.write_text("\n".join(lines) + "\n")
    print(f"saved {out}")


if __name__ == "__main__":
    main()
