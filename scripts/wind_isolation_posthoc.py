"""Exploratory checks on milestone 28, written after the results existed.

    python scripts/wind_isolation_posthoc.py      # read the saved results, write posthoc.md

None of this was pre-registered and nothing is flown. Everything here is labelled
exploratory in results/wind_isolation/posthoc.md and is not a result of the milestone.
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
import wind_isolation as m28  # noqa: E402


def load():
    policies = m28.chosen_policies()
    loaded, rows = m28.load(ROOT / "results" / "wind_isolation", policies)
    assert loaded is not None, "milestone 28 results are not complete"
    s, trips, iso = loaded
    return policies, s, trips, iso, rows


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
    policies, s, trips, iso, rows = load()
    se = m15.se

    lines = [
        "# Milestone 28: exploratory checks",
        "",
        "Written after the results existed. None of this was pre-registered and none of it is a result of the milestone. "
        "Nothing was flown for it: every number comes from `results/wind_isolation/results.jsonl`.",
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
        "## 2. Paired policy counts and exact sign-flip tests",
        "",
        "| Comparison | Diff (SE) | Better / same / worse | Sign patterns as large (of 1,024) |",
        "|---|---|---|---|",
    ]
    u = s[m28.UNIFIED]
    be = s[m28.BOTH_EST]
    paired_checks = [
        ("ref flipped (-vel): isolate minus ref_fallback", u[m28.RFLIP_ISO] - u[m28.RFLIP_REF]),
        ("ref flipped (-vel): isolate minus blank_fallback", u[m28.RFLIP_ISO] - u[m28.RFLIP_BLANK]),
        ("ref large bias (+0.30): isolate minus ref_fallback", u[m28.RBIAS_ISO] - u[m28.RBIAS_REF]),
        ("flipped (-imu): isolate minus blank_fallback", u[m28.FLIP_ISO] - u[m28.FLIP_BLANK]),
        ("flipped (-imu): isolate minus ref_fallback", u[m28.FLIP_ISO] - u[m28.FLIP_REF]),
        ("large bias (+0.30): isolate minus blank_fallback", u[m28.BIAS_ISO] - u[m28.BIAS_BLANK]),
        ("mid-flight flip (1.5 s): isolate minus blank_fallback", u[m28.MFLIP_ISO] - u[m28.MFLIP_BLANK]),
        ("frozen (1.0 s): isolate minus unmonitored", u[m28.FRZ_ISO] - u[m28.FRZ_RAW]),
        ("dual fault (-imu, ref +0.30): isolate minus blank_fallback", u[m28.DUAL_ISO] - u[m28.DUAL_BLANK]),
        ("both_estimate flipped (-imu): isolate minus blank_fallback", be[m28.FLIP_ISO] - be[m28.FLIP_BLANK]),
        ("both_estimate ref flipped (-vel): isolate minus ref_fallback", be[m28.RFLIP_ISO] - be[m28.RFLIP_REF]),
        ("both_estimate ref flipped (-vel): isolate minus blank_fallback", be[m28.RFLIP_ISO] - be[m28.RFLIP_BLANK]),
    ]
    for label, d in paired_checks:
        better = int((d > 1e-9).sum())
        worse = int((d < -1e-9).sum())
        same = len(d) - better - worse
        hits = sign_flip_hits(d)
        lines.append(
            f"| {label} | {d.mean():+.1f} ({se(d):.1f}) | {better} / {same} / {worse} | {hits} of 1,024 |"
        )

    # 3. Trip timing, isolation timing, and P/R/B shares
    lines += [
        "",
        "## 3. Trip and isolation timing (`unified`, `isolate`)",
        "",
        "| Condition | Trip rate (%) | Mean trip (s) | Mean isolate (s) | Primary (%) | Reference (%) | Blank (%) | No trip (%) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    u_names = [n for n, _ in policies[m28.UNIFIED]]
    iso_cells = (
        m28.CALM_ISO, m28.W20_ISO, m28.FLIP_ISO, m28.BIAS_ISO, m28.MFLIP_ISO,
        m28.FRZ_ISO, m28.RFLIP_ISO, m28.RBIAS_ISO, m28.DUAL_ISO,
    )
    for c in iso_cells:
        tr = 100 * float(np.mean([rows[(n, c)]["trip_rate"] for n in u_names]))
        t_steps = [rows[(n, c)]["mean_trip_step"] for n in u_names if rows[(n, c)]["mean_trip_step"] is not None]
        i_steps = [rows[(n, c)]["mean_isolate_step"] for n in u_names if rows[(n, c)]["mean_isolate_step"] is not None]
        t_str = f"{float(np.mean(t_steps)) * 0.02:.2f}" if t_steps else "-"
        i_str = f"{float(np.mean(i_steps)) * 0.02:.2f}" if i_steps else "-"
        p_r = 100 * float(np.mean([rows[(n, c)]["iso_primary_rate"] for n in u_names]))
        r_r = 100 * float(np.mean([rows[(n, c)]["iso_reference_rate"] for n in u_names]))
        b_r = 100 * float(np.mean([rows[(n, c)]["iso_blank_rate"] for n in u_names]))
        nt_r = max(0.0, 100.0 - tr)
        lines.append(
            f"| {c} | {tr:.1f} | {t_str} | {i_str} | {p_r:.1f} | {r_r:.1f} | {b_r:.1f} | {nt_r:.1f} |"
        )

    # 4. How flights end
    lines += [
        "",
        "## 4. How flights end at density 0.80 (`unified`, 2,000 flights per cell)",
        "",
        "| Condition | Flights | Success | Crash | Out of bounds | Timed out |",
        "|---|---|---|---|---|---|",
    ]
    for c in (
        m28.W20_RAW, m28.FLIP_BLANK, m28.FLIP_REF, m28.FLIP_ISO,
        m28.BIAS_BLANK, m28.BIAS_ISO, m28.MFLIP_BLANK, m28.MFLIP_ISO,
        m28.FRZ_RAW, m28.FRZ_ISO,
        m28.RFLIP_BLANK, m28.RFLIP_REF, m28.RFLIP_ISO,
        m28.RBIAS_REF, m28.RBIAS_ISO,
        m28.DUAL_BLANK, m28.DUAL_ISO,
    ):
        sh, n = outcome_shares(rows, u_names, c)
        lines.append(f"| {c} | {n} | " + " | ".join(f"{x:.1f}" for x in sh) + " |")

    out = ROOT / "results" / "wind_isolation" / "posthoc.md"
    out.write_text("\n".join(lines) + "\n")
    print(f"saved {out}")


if __name__ == "__main__":
    main()
