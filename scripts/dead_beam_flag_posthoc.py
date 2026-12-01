"""Exploratory checks on milestone 29, written after the results existed.

    python scripts/dead_beam_flag_posthoc.py      # read the saved results, write posthoc.md

None of this was pre-registered and nothing is flown. Everything here is labelled
exploratory in results/dead_beam_flag/posthoc.md and is not a result of the milestone.
"""
from __future__ import annotations

import itertools
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import dead_beam_flag as m29  # noqa: E402
import lag_training as m15  # noqa: E402


class _Args:
    seeds_flagged = [16000 + 100 * i for i in range(10)]
    seeds_unflagged = [17000 + 100 * i for i in range(10)]
    max_unified = 0


def load():
    where = m29.folders("")
    policies = m29.policy_groups(_Args(), where["policies"])
    s, rows = m29.load(where["results"], policies)
    assert s is not None, "milestone 29 results are not complete"
    return policies, s, rows


def perm_hits(a: np.ndarray, b: np.ndarray, n_deals: int = 20_000, seed: int = 0) -> int:
    rng = np.random.default_rng(seed)
    real = abs(float(a.mean() - b.mean()))
    pool = np.concatenate([a, b])
    na = len(a)
    hits = 0
    for _ in range(n_deals):
        perm = rng.permutation(pool)
        if abs(float(perm[:na].mean() - perm[na:].mean())) >= real - 1e-9:
            hits += 1
    return hits


def sign_flip_hits(diffs: np.ndarray) -> int:
    real = abs(float(diffs.mean()))
    hits = 0
    for signs in itertools.product((-1.0, 1.0), repeat=len(diffs)):
        if abs(float(np.mean(diffs * signs))) >= real - 1e-9:
            hits += 1
    return hits


def outcome_shares(rows, names, cell):
    keys = ("success", "crashed", "out_of_bounds", "timed_out")
    tot = {k: sum(sum(rows[(n, cell)][k]) for n in names) for k in keys}
    n = sum(len(rows[(n, cell)]["success"]) for n in names)
    return [100 * tot[k] / n for k in keys], n


def parse_training_logs(pol_dir: Path):
    pat = re.compile(r"([\d,]+)\s+steps\s+reward\s+([-\d.]+)\s+success\s+([\d.]+)%\s+episode\s+(\d+)\s+steps")
    curves = {"flagged": {}, "unflagged": {}}
    for lg in sorted(pol_dir.glob("*.train.log")):
        grp = "flagged" if lg.name.startswith("flagged_") else "unflagged"
        pts = {}
        for m in pat.finditer(lg.read_text()):
            pts[int(m.group(1).replace(",", ""))] = (float(m.group(2)), float(m.group(3)))
        curves[grp][lg.name] = pts
    return curves


def main() -> None:
    policies, s, rows = load()
    se, gap = m15.se, m15.gap
    fl, uf, un = s[m29.FLAGGED], s[m29.UNFLAGGED], s[m29.UNIFIED]

    lines = [
        "# Milestone 29: exploratory checks",
        "",
        "Written after the results existed. None of this was pre-registered and none of it is a result of the milestone. "
        "Nothing was flown for it: every number comes from `results/dead_beam_flag/results.jsonl` and the 20 training logs.",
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

    # 2. Random-deal permutation checks (unpaired, 20,000 deals)
    lines += [
        "## 2. Unpaired group differences (20,000 random deals)",
        "",
        "| Comparison | Condition | Diff (SE) | Deals as large (of 20,000) |",
        "|---|---|---|---|",
    ]
    checks = [
        ("dead_flagged minus dead_unflagged", fl, uf, m29.C5_SP),
        ("dead_flagged minus dead_unflagged", fl, uf, m29.LHALF_SP),
        ("dead_flagged minus dead_unflagged", fl, uf, m29.RHALF_SP),
        ("dead_flagged minus dead_unflagged", fl, uf, m29.C5_D50),
        ("dead_flagged minus dead_unflagged", fl, uf, m29.LHALF_D50),
        ("dead_flagged minus dead_unflagged", fl, uf, m29.CLEAN_CALM),
        ("dead_flagged minus dead_unflagged", fl, uf, m29.CLEAN_W20),
        ("dead_flagged minus unified (M25)", fl, un, m29.CLEAN_CALM),
        ("dead_flagged minus unified (M25)", fl, un, m29.CLEAN_W20),
        ("dead_unflagged minus unified (M25)", uf, un, m29.CLEAN_CALM),
        ("dead_unflagged minus unified (M25)", uf, un, m29.CLEAN_W20),
    ]
    for idx, (label, a_map, b_map, c) in enumerate(checks):
        d, err = gap(a_map[c], b_map[c])
        hits = perm_hits(a_map[c], b_map[c], seed=idx)
        lines.append(f"| {label} | {c} | {d:+.1f} ({err:.1f}) | {hits:,} |")

    # 3. Paired honesty check (D8)
    d8 = fl[m29.C5_UNFLAGGED] - fl[m29.C5_SP]
    better = int((d8 > 1e-9).sum())
    worse = int((d8 < -1e-9).sum())
    same = len(d8) - better - worse
    hits8 = sign_flip_hits(d8)
    lines += [
        "",
        "## 3. Paired flag-honesty check (`dead_flagged`, `centre 5 dead, sparse 0.15, calm`)",
        "",
        f"- Forcing the health flag to 1.0 during `centre5`: {d8.mean():+.1f} points (SE {se(d8):.1f}), "
        f"better / same / worse: {better} / {same} / {worse}, {hits8} of 1,024 sign patterns as large.",
        "- Per-run changes (unflagged minus truthful): "
        + ", ".join(f"{n.split('_')[-1]}: {v:+.1f}" for (n, _), v in zip(policies[m29.FLAGGED], d8)),
        "",
    ]

    # 4. Spread across runs for all three groups
    lines += [
        "## 4. Ranges across runs (min to max, sd)",
        "",
        "| Condition | dead_flagged | dead_unflagged | unified (M25) |",
        "|---|---|---|---|",
    ]
    for c in m29.SHARED_CELLS:
        def fmt(arr):
            return f"{arr.min():.1f} to {arr.max():.1f} (sd {arr.std(ddof=1):.1f})"
        lines.append(f"| {c} | {fmt(fl[c])} | {fmt(uf[c])} | {fmt(un[c])} |")

    # 5. Training curves from the 20 logs
    curves = parse_training_logs(ROOT / "policies" / "dead_beam_flag")
    lines += [
        "",
        "## 5. In-distribution training curves (mean over 10 runs)",
        "",
        "| Steps | dead_flagged success (%) | dead_unflagged success (%) | dead_flagged reward | dead_unflagged reward |",
        "|---|---|---|---|---|",
    ]
    for step in (500_000, 1_000_000, 1_500_000, 2_000_000, 2_600_000):
        fs = float(np.mean([v[step][1] for v in curves["flagged"].values() if step in v]))
        us = float(np.mean([v[step][1] for v in curves["unflagged"].values() if step in v]))
        fr = float(np.mean([v[step][0] for v in curves["flagged"].values() if step in v]))
        ur = float(np.mean([v[step][0] for v in curves["unflagged"].values() if step in v]))
        lines.append(f"| {step:,} | {fs:.1f} | {us:.1f} | {fr:.2f} | {ur:.2f} |")

    # 6. Outcome shares
    lines += [
        "",
        "## 6. How flights end (2,000 flights per group per cell)",
        "",
        "| Group | Condition | Success | Crash | Out of bounds | Timed out |",
        "|---|---|---|---|---|---|",
    ]
    for grp in (m29.FLAGGED, m29.UNFLAGGED, m29.UNIFIED):
        names = [n for n, _ in policies[grp]]
        for c in (m29.C5_SP, m29.C5_D50, m29.LHALF_D50, m29.CLEAN_CALM, m29.CLEAN_W20):
            sh, _ = outcome_shares(rows, names, c)
            lines.append(f"| {grp} | {c} | " + " | ".join(f"{x:.1f}" for x in sh) + " |")

    out = ROOT / "results" / "dead_beam_flag" / "posthoc.md"
    out.write_text("\n".join(lines) + "\n")
    print(f"saved {out}")


if __name__ == "__main__":
    main()
