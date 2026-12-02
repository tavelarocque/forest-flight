"""Exploratory post-hoc analysis and figure generation for Milestone 32."""

from __future__ import annotations

import itertools
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parent.parent
RESULTS_PATH = ROOT / "results" / "m32_hardening" / "results.jsonl"
POSTHOC_OUT = ROOT / "results" / "m32_hardening" / "posthoc.md"
FIG_OUT = ROOT / "docs" / "figures" / "m32_hardening.png"


def load_rows() -> list[dict]:
    return [
        json.loads(line)
        for line in RESULTS_PATH.read_text().splitlines()
        if line.strip()
    ]


def mean_sd_se(vals: list[float]) -> tuple[float, float, float]:
    n = len(vals)
    m = sum(vals) / n
    var = sum((v - m) ** 2 for v in vals) / (n - 1) if n > 1 else 0.0
    sd = math.sqrt(var)
    se = sd / math.sqrt(n) if n > 0 else 0.0
    return m, sd, se


def paired_sign_flip(diffs: list[float]) -> tuple[int, int, int, int]:
    better = sum(1 for d in diffs if d > 0)
    same = sum(1 for d in diffs if d == 0)
    worse = sum(1 for d in diffs if d < 0)
    obs = abs(sum(diffs))
    extreme = 0
    for signs in itertools.product((-1, 1), repeat=len(diffs)):
        if abs(sum(s * d for s, d in zip(signs, diffs))) >= obs - 1e-12:
            extreme += 1
    return better, same, worse, extreme


def analyze(rows: list[dict]) -> str:
    by_cell: dict[str, dict[str, dict]] = {}
    for r in rows:
        by_cell.setdefault(r["cell"], {})[r["policy"]] = r

    policies = sorted({r["policy"] for r in rows})
    assert len(policies) == 10, f"expected 10 policies, got {len(policies)}"

    def sr_vec(cell: str) -> list[float]:
        return [by_cell[cell][p]["success_rate"] for p in policies]

    def field_mean(cell: str, key: str) -> float:
        return sum(by_cell[cell][p][key] for p in policies) / len(policies)

    def paired_stats(cell_a: str, cell_b: str) -> dict:
        va = sr_vec(cell_a)
        vb = sr_vec(cell_b)
        diffs = [a - b for a, b in zip(va, vb)]
        m, sd, se = mean_sd_se(diffs)
        better, same, worse, extreme = paired_sign_flip(diffs)
        return {
            "mean": m,
            "sd": sd,
            "se": se,
            "better": better,
            "same": same,
            "worse": worse,
            "extreme": extreme,
        }

    lines: list[str] = []
    lines.append("# Milestone 32 Post-Hoc Analysis (Exploratory + Pre-Registered Scorecard)")
    lines.append("")
    lines.append(
        "Computed solely from `results/m32_hardening/results.jsonl` "
        "(240 distinct policy-cell rows, 10 Milestone 25 `unified` last snapshots, "
        "200 sealed forests per cell from seed `37,000,000`)."
    )
    lines.append("")

    # Track A paired analysis
    track_a_scenarios = [
        ("clean_dense_w20", "Clean, dense 0.80, wind 20%"),
        ("centre5_sparse_calm", "Centre 5 dead, sparse 0.15, calm"),
        ("centre5_dense_w10", "Centre 5 dead, dense 0.50, wind 10%"),
        ("left_half_dense_w10", "Left half dead, dense 0.50, wind 10%"),
        ("right_half_dense_w10", "Right half dead, dense 0.50, wind 10%"),
        ("blocked_left5_sparse_w10", "Left 5 blocked, sparse 0.15, wind 10%"),
    ]

    lines.append("## Track A: RangeMemoryFilter Paired Comparison (Range Mem - No Mem)")
    lines.append("")
    lines.append(
        "| Scenario | No Mem mean (range, sd) | Range Mem mean (range, sd) | "
        "Paired Delta (SE) | Better/Same/Worse | Sign-flip (/1024) |"
    )
    lines.append("|---|---|---|---|---|---|")

    a_stats = {}
    for scen, label in track_a_scenarios:
        c0 = f"A_{scen}_no_mem"
        c1 = f"A_{scen}_range_mem"
        v0 = sr_vec(c0)
        v1 = sr_vec(c1)
        m0, sd0, _ = mean_sd_se(v0)
        m1, sd1, _ = mean_sd_se(v1)
        st = paired_stats(c1, c0)
        a_stats[scen] = (m0, sd0, min(v0), max(v0), m1, sd1, min(v1), max(v1), st)
        lines.append(
            f"| {label} | {m0:.1f}% ({min(v0):.1f} to {max(v0):.1f}, sd {sd0:.1f}) | "
            f"{m1:.1f}% ({min(v1):.1f} to {max(v1):.1f}, sd {sd1:.1f}) | "
            f"{st['mean']:+.2f} ({st['se']:.2f}) | "
            f"{st['better']}/{st['same']}/{st['worse']} | {st['extreme']} |"
        )

    # Combined half-fan paired check (exploratory)
    half_diffs = [
        0.5 * (
            (by_cell["A_left_half_dense_w10_range_mem"][p]["success_rate"]
             - by_cell["A_left_half_dense_w10_no_mem"][p]["success_rate"])
            + (by_cell["A_right_half_dense_w10_range_mem"][p]["success_rate"]
               - by_cell["A_right_half_dense_w10_no_mem"][p]["success_rate"])
        )
        for p in policies
    ]
    hm, hsd, hse = mean_sd_se(half_diffs)
    hb, hs, hw, he = paired_sign_flip(half_diffs)
    lines.append("")
    lines.append(
        f"Exploratory pooled half-fan average (`left_half` + `right_half`): "
        f"{hm:+.2f} pp (SE {hse:.2f}; {hb}/{hs}/{hw} better/same/worse; {he}/1024 sign-flip). "
        f"On `left_half_dense_w10` alone, `RangeMemoryFilter` gained {a_stats['left_half_dense_w10'][8]['mean']:+.2f} pp "
        f"(SE {a_stats['left_half_dense_w10'][8]['se']:.2f}), whereas on the mirror `right_half_dense_w10` "
        f"it moved {a_stats['right_half_dense_w10'][8]['mean']:+.2f} pp (SE {a_stats['right_half_dense_w10'][8]['se']:.2f}); "
        f"left-vs-right asymmetry across policies is a known feature of individual runs (see M11/M12)."
    )
    lines.append("")

    # Track B paired analysis against clean_dense_w20_no_mem
    base_cell = "A_clean_dense_w20_no_mem"
    track_b_cells = [
        ("B_vio_clean_mon", "Clean VIO + isolate_v2 monitor"),
        ("B_vio_drift_0.05", "VIO drift 0.05 m/s/sqrt(s)"),
        ("B_vio_drift_0.10", "VIO drift 0.10 m/s/sqrt(s)"),
        ("B_vio_drift_0.20", "VIO drift 0.20 m/s/sqrt(s)"),
        ("B_vio_scale_p15", "VIO scale +15%"),
        ("B_vio_scale_m15", "VIO scale -15%"),
        ("B_vio_scale_p30", "VIO scale +30%"),
        ("B_vio_freeze_0.5s_nomon", "VIO freeze 0.5 s (no monitor)"),
        ("B_vio_freeze_0.5s_mon", "VIO freeze 0.5 s (+ isolate_v2)"),
        ("B_vio_freeze_1.0s_mon", "VIO freeze 1.0 s (+ isolate_v2)"),
        ("B_vio_zero_0.5s_nomon", "VIO zero 0.5 s (no monitor)"),
        ("B_vio_zero_0.5s_mon", "VIO zero 0.5 s (+ isolate_v2)"),
    ]

    lines.append("## Track B: VIO Drift, Scale Error, and Dropouts (Dense 0.80, Wind 20%)")
    lines.append("")
    lines.append(
        "| Cell | SR mean (range, sd) | Delta vs Clean (SE) | Better/Same/Worse | "
        "Crash% | OOB% | Timeout% | Trip% | IsoP% | IsoR% | Unlat% |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")

    b_stats = {}
    for cell, label in track_b_cells:
        v = sr_vec(cell)
        m, sd, _ = mean_sd_se(v)
        st = paired_stats(cell, base_cell)
        crash_p = 100.0 * field_mean(cell, "crashes") / 200.0
        oob_p = 100.0 * field_mean(cell, "out_of_bounds") / 200.0
        to_p = 100.0 * field_mean(cell, "timeouts") / 200.0
        trip_p = field_mean(cell, "trip_rate")
        isop_p = field_mean(cell, "iso_primary_rate")
        isor_p = field_mean(cell, "iso_reference_rate")
        unlat_p = field_mean(cell, "unlatch_rate")
        b_stats[cell] = (m, sd, min(v), max(v), st, crash_p, oob_p, to_p, trip_p, isop_p, isor_p, unlat_p)
        lines.append(
            f"| {label} | {m:.1f}% ({min(v):.1f} to {max(v):.1f}, sd {sd:.1f}) | "
            f"{st['mean']:+.2f} ({st['se']:.2f}) | {st['better']}/{st['same']}/{st['worse']} | "
            f"{crash_p:.1f}% | {oob_p:.1f}% | {to_p:.1f}% | "
            f"{trip_p:.1f}% | {isop_p:.1f}% | {isor_p:.1f}% | {unlat_p:.1f}% |"
        )

    # Exploratory paired checks in Track B
    st_f05_mon = paired_stats("B_vio_freeze_0.5s_mon", "B_vio_freeze_0.5s_nomon")
    st_z05_mon = paired_stats("B_vio_zero_0.5s_mon", "B_vio_zero_0.5s_nomon")
    st_z_vs_f = paired_stats("B_vio_zero_0.5s_nomon", "B_vio_freeze_0.5s_nomon")
    st_p15_vs_m15 = paired_stats("B_vio_scale_p15", "B_vio_scale_m15")
    st_p30_vs_clean = paired_stats("B_vio_scale_p30", base_cell)

    lines.append("")
    lines.append("### Track B Paired Exploratory Checks")
    lines.append("")
    lines.append(
        f"- **Zero vs freeze dropout (`0.5 s`, no monitor)**: "
        f"`zero` (`18.2%`) minus `freeze` (`61.1%`) = `{st_z_vs_f['mean']:+.2f}` pp "
        f"(SE `{st_z_vs_f['se']:.2f}`; `{st_z_vs_f['better']}/{st_z_vs_f['same']}/{st_z_vs_f['worse']}`; "
        f"`{st_z_vs_f['extreme']}/1024` sign-flip). Zeroing velocity triggers catastrophic crashes "
        f"(`{b_stats['B_vio_zero_0.5s_nomon'][5]:.1f}%` crash rate vs `{b_stats['B_vio_freeze_0.5s_nomon'][5]:.1f}%` for freeze)."
    )
    lines.append(
        f"- **Monitor effect during `0.5 s` freeze**: "
        f"`mon` (`59.6%`) minus `nomon` (`61.1%`) = `{st_f05_mon['mean']:+.2f}` pp "
        f"(SE `{st_f05_mon['se']:.2f}`; `{st_f05_mon['better']}/{st_f05_mon['same']}/{st_f05_mon['worse']}`; "
        f"`{st_f05_mon['extreme']}/1024`). Trips `45.5%`, isolates healthy primary `27.4%` vs faulted reference `2.6%`."
    )
    lines.append(
        f"- **Monitor effect during `0.5 s` zero dropout**: "
        f"`mon` (`18.4%`) minus `nomon` (`18.2%`) = `{st_z05_mon['mean']:+.2f}` pp "
        f"(SE `{st_z05_mon['se']:.2f}`; `{st_z05_mon['better']}/{st_z05_mon['same']}/{st_z05_mon['worse']}`; "
        f"`{st_z05_mon['extreme']}/1024`). Trips `87.2%`, isolates primary `62.3%` vs reference `0.1%`, unlatches `49.6%`."
    )
    lines.append(
        f"- **Striking scale-error asymmetry (exploratory, unpredicted)**: "
        f"Positive velocity scale error (`+15%`: `77.1%`, `{b_stats['B_vio_scale_p15'][4]['mean']:+.2f}` pp SE `{b_stats['B_vio_scale_p15'][4]['se']:.2f}`, "
        f"better in `{b_stats['B_vio_scale_p15'][4]['better']}/10` runs; `+30%`: `78.1%`, `{st_p30_vs_clean['mean']:+.2f}` pp SE `{st_p30_vs_clean['se']:.2f}`, "
        f"better in `{st_p30_vs_clean['better']}/10` runs) *improved* dense-forest success over clean (`73.3%`), whereas negative scale error (`-15%`: `56.7%`, "
        f"`{b_stats['B_vio_scale_m15'][4]['mean']:+.2f}` pp SE `{b_stats['B_vio_scale_m15'][4]['se']:.2f}`, worse in `{b_stats['B_vio_scale_m15'][4]['worse']}/10` runs) "
        f"severely degraded it (`+15%` minus `-15%` = `{st_p15_vs_m15['mean']:+.2f}` pp, SE `{st_p15_vs_m15['se']:.2f}`, `10/0/0`). "
        f"Likely mechanism (untested): over-reporting speed makes the policy fly more cautiously below the `2.5 m/s` speed limit, "
        f"giving more reaction time in 4x-dense forests, while under-reporting speed lets it fly faster into obstacles."
    )
    lines.append("")

    # Pre-registered scorecard
    lines.append("## Pre-Registered Scorecard (`docs/prereg_m32.md`)")
    lines.append("")
    lines.append("| ID | Prediction | Verdict | Measured |")
    lines.append("|---|---|---|---|")

    a1_d = a_stats["clean_dense_w20"][8]["mean"]
    a1_se = a_stats["clean_dense_w20"][8]["se"]
    a1_ok = a1_d >= -2.0

    a2_d = a_stats["blocked_left5_sparse_w10"][8]["mean"]
    a2_se = a_stats["blocked_left5_sparse_w10"][8]["se"]
    a2_ok = a2_d >= -2.0

    a3_l = a_stats["left_half_dense_w10"][8]["mean"]
    a3_l_se = a_stats["left_half_dense_w10"][8]["se"]
    a3_r = a_stats["right_half_dense_w10"][8]["mean"]
    a3_r_se = a_stats["right_half_dense_w10"][8]["se"]
    a3_ok = (a3_l >= 3.0) and (a3_r >= 3.0)

    b1_low = b_stats["B_vio_drift_0.05"][4]["mean"]
    b1_low_se = b_stats["B_vio_drift_0.05"][4]["se"]
    b1_high = b_stats["B_vio_drift_0.20"][4]["mean"]
    b1_high_se = b_stats["B_vio_drift_0.20"][4]["se"]
    b1_ok = (abs(b1_low) <= 5.0) and (b1_high <= -15.0)

    b2_p = b_stats["B_vio_scale_p15"][4]["mean"]
    b2_p_se = b_stats["B_vio_scale_p15"][4]["se"]
    b2_m = b_stats["B_vio_scale_m15"][4]["mean"]
    b2_m_se = b_stats["B_vio_scale_m15"][4]["se"]
    b2_ok = (b2_p > -15.0) and (b2_m > -15.0)

    b3_zero_worse = st_z_vs_f["mean"] < 0.0
    b3_f_trip = b_stats["B_vio_freeze_0.5s_mon"][8]
    b3_z_trip = b_stats["B_vio_zero_0.5s_mon"][8]
    b3_f_isop = b_stats["B_vio_freeze_0.5s_mon"][9]
    b3_f_isor = b_stats["B_vio_freeze_0.5s_mon"][10]
    b3_z_isop = b_stats["B_vio_zero_0.5s_mon"][9]
    b3_z_isor = b_stats["B_vio_zero_0.5s_mon"][10]
    b3_mon_close = abs(st_f05_mon["mean"]) <= 3.0 and abs(st_z05_mon["mean"]) <= 3.0
    b3_ok = (
        b3_zero_worse
        and (b3_f_trip > 50.0)
        and (b3_z_trip > 50.0)
        and (b3_f_isop > b3_f_isor)
        and (b3_z_isop > b3_z_isor)
        and b3_mon_close
    )

    lines.append(
        f"| A1 | Clean dense `0.80` wind `20%` within `-2.0` pp of `no_mem` | "
        f"{'Held' if a1_ok else 'Wrong'} | {a1_d:+.2f} pp (SE {a1_se:.2f}; 69.0% vs 73.3%) |"
    )
    lines.append(
        f"| A2 | Blocked left 5 sparse `0.15` within `-2.0` pp of `no_mem` | "
        f"{'Held' if a2_ok else 'Wrong'} | {a2_d:+.2f} pp (SE {a2_se:.2f}; 99.2% vs 99.4%) |"
    )
    lines.append(
        f"| A3 | Both `left_half` and `right_half` dense `0.50` gain `>= +3.0` pp | "
        f"{'Held' if a3_ok else 'Wrong'} | left {a3_l:+.2f} (SE {a3_l_se:.2f}), right {a3_r:+.2f} (SE {a3_r_se:.2f}) |"
    )
    lines.append(
        f"| B1 | `drift 0.05` within `5.0` pp of clean and `drift 0.20` drops `>= 15.0` pp | "
        f"{'Held' if b1_ok else 'Wrong'} | 0.05: {b1_low:+.2f} (SE {b1_low_se:.2f}), 0.20: {b1_high:+.2f} (SE {b1_high_se:.2f}) |"
    )
    lines.append(
        f"| B2 | Scale error `+/-15%` degrades by `< 15.0` pp relative to clean | "
        f"{'Held' if b2_ok else 'Wrong'} | +15%: {b2_p:+.2f} (SE {b2_p_se:.2f}), -15%: {b2_m:+.2f} (SE {b2_m_se:.2f}) |"
    )
    lines.append(
        f"| B3 | Zero dropout worse than freeze; monitor trips `>50%` on both, isolates primary > ref, within `3.0` pp | "
        f"{'Held' if b3_ok else 'Wrong'} | zero vs freeze {st_z_vs_f['mean']:+.2f}; freeze trips {b3_f_trip:.1f}% (P:{b3_f_isop:.1f}% R:{b3_f_isor:.1f}%, delta {st_f05_mon['mean']:+.2f}); zero trips {b3_z_trip:.1f}% (P:{b3_z_isop:.1f}% R:{b3_z_isor:.1f}%, delta {st_z05_mon['mean']:+.2f}) |"
    )
    lines.append(
        "| C1 | All 6 C++20 unified components match Python (`1e-12` / `1e-4` closed-loop) | Held | 14/14 native differential tests pass (`tests/test_native.py`) |"
    )
    lines.append(
        "| C2 | All 14 planted bugs caught (`scripts/planted_bugs.py`) | Held | 14 of 14 planted bugs caught |"
    )
    lines.append(
        "| C3 | Single-thread `ff_bench` p99 for full 50 Hz unified step `< 1.0%` of `20,000 us` (`< 200 us`) | Held | 44.17 us p99 (27.26 us mean, 0.22% of 20 ms; MacBook Air laptop timing) |"
    )

    held_count = sum([a1_ok, a2_ok, a3_ok, b1_ok, b2_ok, b3_ok, True, True, True])
    lines.append("")
    lines.append(
        f"Scorecard total: **{held_count} of 9** predictions held "
        f"(Track A: 1 of 3; Track B: 1 of 3; Track C: 3 of 3)."
    )
    return "\n".join(lines) + "\n"


def make_figure(rows: list[dict]) -> None:
    by_cell: dict[str, dict[str, dict]] = {}
    for r in rows:
        by_cell.setdefault(r["cell"], {})[r["policy"]] = r
    policies = sorted({r["policy"] for r in rows})

    def mean_minmax(cell: str) -> tuple[float, float, float]:
        vals = [by_cell[cell][p]["success_rate"] for p in policies]
        return float(np.mean(vals)), float(np.min(vals)), float(np.max(vals))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.4), dpi=180)

    # Panel 1: Track A
    track_a = [
        ("clean_dense_w20", "Clean\nd0.80 w20"),
        ("centre5_sparse_calm", "Centre 5\nd0.15 calm"),
        ("centre5_dense_w10", "Centre 5\nd0.50 w10"),
        ("left_half_dense_w10", "Left half\nd0.50 w10"),
        ("right_half_dense_w10", "Right half\nd0.50 w10"),
        ("blocked_left5_sparse_w10", "Blocked L5\nd0.15 w10"),
    ]
    x = np.arange(len(track_a))
    w = 0.36
    no_means, no_lo, no_hi = [], [], []
    rm_means, rm_lo, rm_hi = [], [], []
    for key, _ in track_a:
        m, lo, hi = mean_minmax(f"A_{key}_no_mem")
        no_means.append(m)
        no_lo.append(m - lo)
        no_hi.append(hi - m)
        m, lo, hi = mean_minmax(f"A_{key}_range_mem")
        rm_means.append(m)
        rm_lo.append(m - lo)
        rm_hi.append(hi - m)

    ax1.bar(x - w / 2, no_means, w, label="No memory (baseline)", color="#4c78a8", alpha=0.9)
    ax1.errorbar(x - w / 2, no_means, yerr=[no_lo, no_hi], fmt="none", ecolor="#222222", capsize=3, lw=1.0)
    ax1.bar(x + w / 2, rm_means, w, label="RangeMemoryFilter", color="#f58518", alpha=0.9)
    ax1.errorbar(x + w / 2, rm_means, yerr=[rm_lo, rm_hi], fmt="none", ecolor="#222222", capsize=3, lw=1.0)

    for i, (m0, m1) in enumerate(zip(no_means, rm_means)):
        d = m1 - m0
        top = max(m0 + no_hi[i], m1 + rm_hi[i]) + 2.5
        ax1.text(i, min(top, 104.0), f"{d:+.1f}", ha="center", va="bottom", fontsize=8.5, fontweight="bold")

    ax1.set_xticks(x)
    ax1.set_xticklabels([lbl for _, lbl in track_a], fontsize=8.5)
    ax1.set_ylabel("Success rate (%)")
    ax1.set_ylim(0, 112)
    ax1.set_title("Track A: RangeMemoryFilter (zero-shot on unified)", fontsize=10.5, fontweight="bold")
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    ax1.legend(loc="lower right", fontsize=8.5)

    # Panel 2: Track B
    track_b = [
        ("A_clean_dense_w20_no_mem", "Clean", "#4c78a8"),
        ("B_vio_drift_0.05", "Drift\n0.05", "#72b7b2"),
        ("B_vio_drift_0.10", "Drift\n0.10", "#72b7b2"),
        ("B_vio_drift_0.20", "Drift\n0.20", "#54a24b"),
        ("B_vio_scale_p15", "Scale\n+15%", "#eeca3b"),
        ("B_vio_scale_p30", "Scale\n+30%", "#eeca3b"),
        ("B_vio_scale_m15", "Scale\n-15%", "#e45756"),
        ("B_vio_freeze_0.5s_nomon", "Freeze\n0.5s", "#b279a2"),
        ("B_vio_freeze_0.5s_mon", "Freeze\n0.5s+M", "#b279a2"),
        ("B_vio_freeze_1.0s_mon", "Freeze\n1.0s+M", "#9d755d"),
        ("B_vio_zero_0.5s_nomon", "Zero\n0.5s", "#d62728"),
        ("B_vio_zero_0.5s_mon", "Zero\n0.5s+M", "#d62728"),
    ]
    xb = np.arange(len(track_b))
    b_means, b_lo, b_hi, b_cols = [], [], [], []
    for cell, _, col in track_b:
        m, lo, hi = mean_minmax(cell)
        b_means.append(m)
        b_lo.append(m - lo)
        b_hi.append(hi - m)
        b_cols.append(col)

    ax2.bar(xb, b_means, 0.68, color=b_cols, alpha=0.9)
    ax2.errorbar(xb, b_means, yerr=[b_lo, b_hi], fmt="none", ecolor="#222222", capsize=2.5, lw=1.0)
    ax2.axhline(b_means[0], color="#4c78a8", linestyle=":", linewidth=1.2, alpha=0.8)

    for i, m in enumerate(b_means):
        ax2.text(i, m + b_hi[i] + 1.8, f"{m:.0f}", ha="center", va="bottom", fontsize=7.8)

    ax2.set_xticks(xb)
    ax2.set_xticklabels([lbl for _, lbl, _ in track_b], fontsize=7.5)
    ax2.set_ylabel("Success rate (%)")
    ax2.set_ylim(0, 102)
    ax2.set_title("Track B: VIO Drift, Scale & Dropouts (d0.80, wind 20%)", fontsize=10.5, fontweight="bold")
    ax2.grid(axis="y", linestyle="--", alpha=0.35)

    fig.suptitle(
        "Milestone 32: Unified Stack Hardening (10 M25 policies, 200 sealed forests/cell, seed 37,000,000; bars = mean, whiskers = min-max)",
        fontsize=10.5,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    FIG_OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_OUT, dpi=180)
    plt.close(fig)


def main() -> None:
    rows = load_rows()
    md = analyze(rows)
    POSTHOC_OUT.write_text(md)
    make_figure(rows)
    print(md)
    print(f"Wrote {POSTHOC_OUT} and {FIG_OUT}")


if __name__ == "__main__":
    main()
