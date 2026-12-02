"""Exploratory follow-up checks on Milestone 33 (RecurrentPPO for dead range beams).

    python scripts/dead_beam_recurrent_posthoc.py

Computed solely from saved `results/dead_beam_recurrent/results.jsonl` and training logs
in `policies/dead_beam_recurrent/*.train.log` (nothing new flown).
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

import dead_beam_recurrent as m33  # noqa: E402
import lag_training as m15  # noqa: E402


def load():
    class Args:
        seeds = [19000 + 100 * i for i in range(10)]
        max_ref = 0

    policies = m33.policy_groups(Args(), ROOT / "policies" / "dead_beam_recurrent")
    s, rows = m33.load(ROOT / "results" / "dead_beam_recurrent", policies)
    assert s is not None, "results/dead_beam_recurrent/results.jsonl incomplete"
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


def final_train_rates(folder: Path, prefix: str, seeds: list[int]) -> np.ndarray:
    rates = []
    for seed in seeds:
        path = folder / f"{prefix}{seed}.train.log"
        last = None
        for line in path.read_text().splitlines():
            m = re.match(r"\s*([\d,]+) steps .* success\s+([\d.]+)%", line)
            if m:
                last = float(m.group(2))
        assert last is not None, f"no training rate in {path}"
        rates.append(last)
    return np.array(rates)


def main() -> None:
    policies, s, rows = load()
    se, gap = m15.se, m15.gap
    rm, uf, un = s[m33.RECURRENT_MEM], s[m33.UNFLAGGED], s[m33.UNIFIED]

    lines = [
        "# Milestone 33 exploratory checks (post-hoc)",
        "",
        "Computed solely from `results/dead_beam_recurrent/results.jsonl` and saved training logs (nothing new flown).",
        "",
        "## 1. Permutation tests: `recurrent_mem` vs `dead_unflagged` and `unified` (20,000 deals)",
        "",
        "| Condition | Rec - Unflagged (SE) | Deals >= | Rec - Unified (SE) | Deals >= |",
        "|---|---|---|---|---|",
    ]
    for idx, c in enumerate(m33.SHARED_CELLS):
        d_uf, se_uf = gap(rm[c], uf[c])
        d_un, se_un = gap(rm[c], un[c])
        h_uf = perm_hits(rm[c], uf[c], seed=idx)
        h_un = perm_hits(rm[c], un[c], seed=100 + idx)
        lines.append(
            f"| {c} | {d_uf:+.2f} ({se_uf:.1f}) | {h_uf:,} of 20,000 | "
            f"{d_un:+.2f} ({se_un:.1f}) | {h_un:,} of 20,000 |"
        )

    l8_diff = rm[m33.C5_RESET] - rm[m33.C5_SP]
    better = int((l8_diff > 1e-9).sum())
    worse = int((l8_diff < -1e-9).sum())
    same = len(l8_diff) - better - worse
    hits8 = sign_flip_hits(l8_diff)
    lines += [
        "",
        "## 2. Paired hidden-state ablation (`recurrent_mem`, sparse centre5 dead)",
        "",
        f"- Reset memory minus stateful rollout: {l8_diff.mean():+.2f} (SE {se(l8_diff):.1f})",
        f"- Better / Same / Worse (reset vs stateful): {better} / {same} / {worse}",
        f"- Exact sign-flip test: {hits8} of 1,024",
        "",
        "## 3. Training-range convergence (final logged success at 2.6M steps)",
        "",
    ]
    rm_tr = final_train_rates(ROOT / "policies" / "dead_beam_recurrent", "recurrent_mem_seed_", [19000 + 100 * i for i in range(10)])
    uf_tr = final_train_rates(ROOT / "policies" / "dead_beam_flag", "unflagged_seed_", [17000 + 100 * i for i in range(10)])
    lines.append(f"- `recurrent_mem` (96 obs floats, LSTM 128, 2.6M steps): mean {rm_tr.mean():.1f}% ({rm_tr.min():.1f}% to {rm_tr.max():.1f}%, sd {rm_tr.std(ddof=1):.1f})")
    lines.append(f"- `dead_unflagged` (96 obs floats, MLP 128x128, 2.6M steps): mean {uf_tr.mean():.1f}% ({uf_tr.min():.1f}% to {uf_tr.max():.1f}%, sd {uf_tr.std(ddof=1):.1f})")

    lines += [
        "",
        "## 4. Outcome shares on clean dense 0.80 and dead-beam cells (`recurrent_mem` vs `dead_unflagged`)",
        "",
        "| Group | Condition | Success (%) | Crash (%) | Out of bounds (%) | Timeout (%) |",
        "|---|---|---|---|---|---|",
    ]
    for c in (m33.CLEAN_CALM, m33.CLEAN_W20, m33.C5_SP, m33.LHALF_D50, m33.FRZ_SP):
        for g in (m33.RECURRENT_MEM, m33.UNFLAGGED):
            grp_rows = [rows[(n, c)] for n, _ in policies[g]]
            su = 100 * np.mean([np.mean(r["success"]) for r in grp_rows])
            cr = 100 * np.mean([np.mean(r["crashed"]) for r in grp_rows])
            ob = 100 * np.mean([np.mean(r["out_of_bounds"]) for r in grp_rows])
            to = 100 * np.mean([np.mean(r["timed_out"]) for r in grp_rows])
            lines.append(f"| {g} | {c} | {su:.1f} | {cr:.1f} | {ob:.1f} | {to:.1f} |")

    out = ROOT / "results" / "dead_beam_recurrent" / "posthoc.md"
    text = "\n".join(lines) + "\n"
    out.write_text(text)
    print(text)
    print(f"saved {out}")


if __name__ == "__main__":
    main()
