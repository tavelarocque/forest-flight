"""Exploratory follow-up checks on the milestone 30 saved results.

    python scripts/wind_isolation_v2_posthoc.py

Reads results/wind_isolation_v2/results.jsonl only. Nothing is flown.
Writes results/wind_isolation_v2/posthoc.md.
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
import wind_isolation_v2 as m30  # noqa: E402

RESULTS = ROOT / "results" / "wind_isolation_v2"


def exact_sign_flips(diffs: np.ndarray) -> tuple[int, int]:
    """Exact two-sided paired sign-flip count out of 2^n."""
    n = len(diffs)
    obs = abs(float(np.mean(diffs)))
    extreme = 0
    for signs in itertools.product((-1.0, 1.0), repeat=n):
        if abs(float(np.mean(diffs * np.array(signs)))) >= obs - 1e-12:
            extreme += 1
    return extreme, 2**n


def main() -> None:
    se = m15.se
    policies = m30.chosen_policies()
    loaded, rows = m30.load(RESULTS, policies)
    assert loaded is not None, "results incomplete"
    s, trips, iso = loaded
    u, be = s[m30.UNIFIED], s[m30.BOTH_EST]
    iu = iso[m30.UNIFIED]

    lines = [
        "# Milestone 30 exploratory checks (post-hoc)",
        "",
        "Computed solely from `results/wind_isolation_v2/results.jsonl` (nothing new flown).",
        "",
        "## 1. Head-to-head paired comparisons: M30 `isolate_v2` vs M28 `isolate_v1` (`unified`)",
        "",
        "| Condition | M28 v1 | M30 v2 | v2 - v1 (SE) | Better / Same / Worse | Sign-flip (of 1,024) |",
        "|---|---|---|---|---|---|",
    ]
    h2h = [
        ("wind 20%, flipped (-imu)", m30.FLIP_V1, m30.FLIP_V2),
        ("wind 20%, ref flipped (-vel)", m30.RFLIP_V1, m30.RFLIP_V2),
        ("wind 20%, dual fault (-imu, ref +0.30)", m30.DUAL_V1, m30.DUAL_V2),
    ]
    for label, c1, c2 in h2h:
        d = u[c2] - u[c1]
        ex, tot = exact_sign_flips(d)
        better = int(np.sum(d > 0))
        same = int(np.sum(d == 0))
        worse = int(np.sum(d < 0))
        lines.append(
            f"| {label} | {u[c1].mean():.1f} | {u[c2].mean():.1f} | {d.mean():+.2f} ({se(d):.1f}) "
            f"| {better} / {same} / {worse} | {ex} of {tot:,} |"
        )

    lines += [
        "",
        "## 2. Paired sign-flip checks vs failure baselines (`unified`)",
        "",
        "| Comparison | Mean diff (SE) | Better / Same / Worse | Sign-flip (of 1,024) |",
        "|---|---|---|---|",
    ]
    pairs = [
        ("flipped: v2 vs blank", u[m30.FLIP_V2] - u[m30.FLIP_BLANK]),
        ("large bias: v2 vs blank", u[m30.BIAS_V2] - u[m30.BIAS_BLANK]),
        ("mid-flight flip: v2 vs blank", u[m30.MFLIP_V2] - u[m30.MFLIP_BLANK]),
        ("frozen: v2 vs unmonitored", u[m30.FRZ_V2] - u[m30.FRZ_RAW]),
        ("ref flipped: v2 vs ref_fallback", u[m30.RFLIP_V2] - u[m30.RFLIP_REF]),
        ("ref flipped: v2 vs blank", u[m30.RFLIP_V2] - u[m30.RFLIP_BLANK]),
        ("ref large bias: v2 vs ref_fallback", u[m30.RBIAS_V2] - u[m30.RBIAS_REF]),
        ("dual fault: v2 vs blank", u[m30.DUAL_V2] - u[m30.DUAL_BLANK]),
    ]
    for label, d in pairs:
        ex, tot = exact_sign_flips(d)
        lines.append(
            f"| {label} | {d.mean():+.2f} ({se(d):.1f}) | {int(np.sum(d > 0))} / {int(np.sum(d == 0))} / {int(np.sum(d < 0))} "
            f"| {ex} of {tot:,} |"
        )

    lines += [
        "",
        "## 3. Timing, ever-isolated, and unlatch rates (`unified`)",
        "",
        "| Cell | Trip time (s) | Isolate time (s) | Ever isolated (%) | Unlatched (%) | End P / R / B (%) |",
        "|---|---|---|---|---|---|",
    ]
    timing_cells = [
        m30.FLIP_V1, m30.FLIP_V2,
        m30.BIAS_V2, m30.MFLIP_V2, m30.FRZ_V2,
        m30.RFLIP_V1, m30.RFLIP_V2,
        m30.RBIAS_V2,
        m30.DUAL_V1, m30.DUAL_V2,
    ]
    for c in timing_cells:
        t_steps = [rows[(n, c)]["mean_trip_step"] for n, _ in policies[m30.UNIFIED] if rows[(n, c)]["mean_trip_step"] is not None]
        i_steps = [rows[(n, c)]["mean_isolate_step"] for n, _ in policies[m30.UNIFIED] if rows[(n, c)]["mean_isolate_step"] is not None]
        t_s = f"{np.mean(t_steps) * 0.02:.2f}" if t_steps else "-"
        i_s = f"{np.mean(i_steps) * 0.02:.2f}" if i_steps else "-"
        ever = iu[c]["ever"].mean()
        unl = iu[c]["unlatch"].mean()
        p_r_b = f"{iu[c]['primary'].mean():.1f} / {iu[c]['reference'].mean():.1f} / {iu[c]['blank'].mean():.1f}"
        lines.append(f"| {c} | {t_s} | {i_s} | {ever:.1f} | {unl:.1f} | {p_r_b} |")

    lines += [
        "",
        "## 4. Crash shares (`unified`)",
        "",
        "| Cell | Success (%) | Crash (%) | Out of bounds (%) | Timeout (%) |",
        "|---|---|---|---|---|",
    ]
    for c in (
        m30.W20_RAW, m30.FLIP_BLANK, m30.FLIP_REF, m30.FLIP_V1, m30.FLIP_V2,
        m30.RFLIP_BLANK, m30.RFLIP_REF, m30.RFLIP_V1, m30.RFLIP_V2,
        m30.DUAL_BLANK, m30.DUAL_V1, m30.DUAL_V2,
    ):
        succ = 100 * np.mean([np.mean(rows[(n, c)]["success"]) for n, _ in policies[m30.UNIFIED]])
        cr = 100 * np.mean([np.mean(rows[(n, c)]["crashed"]) for n, _ in policies[m30.UNIFIED]])
        oob = 100 * np.mean([np.mean(rows[(n, c)]["out_of_bounds"]) for n, _ in policies[m30.UNIFIED]])
        to = 100 * np.mean([np.mean(rows[(n, c)]["timed_out"]) for n, _ in policies[m30.UNIFIED]])
        lines.append(f"| {c} | {succ:.1f} | {cr:.1f} | {oob:.1f} | {to:.1f} |")

    text = "\n".join(lines) + "\n"
    (RESULTS / "posthoc.md").write_text(text)
    print(text)
    print(f"saved {RESULTS / 'posthoc.md'}")


if __name__ == "__main__":
    main()
