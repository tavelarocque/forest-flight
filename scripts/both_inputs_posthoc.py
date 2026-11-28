"""Exploratory checks on milestone 20, written after the results existed.

    python scripts/both_inputs_posthoc.py      # read the saved results, write posthoc.md

None of this was pre-registered and nothing is flown. Everything here is labelled
exploratory in results/both_inputs/posthoc.md and is not a result of the milestone.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import both_inputs as m  # noqa: E402
import checkpoints as m10  # noqa: E402
import lag_training as m15  # noqa: E402

GROUPS = (m.ORDINARY, m.HISTORY, m.TOLD, m.BOTH_TRUTH, m.BOTH_EST)
SHORT = {m.ORDINARY: "ordinary", m.HISTORY: "velocity history", m.TOLD: "wind input, trained on the truth",
         m.BOTH_TRUTH: "both, trained on the truth", m.BOTH_EST: "both, trained on the estimate"}


def load():
    args = argparse.Namespace(seeds={m.BOTH_TRUTH: [11000 + 100 * i for i in range(10)], m.BOTH_EST: [12000 + 100 * i for i in range(10)]},
                              snapshots=10, policies="")
    where = m.folders("")
    rows = m10.load_results(where["results"])
    pilots = m.chosen(args, where, m.old_policies(args))
    assert pilots, "results are not complete"
    s = {g: {c: m.scores(rows, pilots, g, c) for c in m.TEST if c in m.CELLS_FOR[g] or c in m.SAME_AS} for g in GROUPS}
    return args, rows, pilots, s


def outcome_shares(rows, names, cell):
    keys = ("success", "crashed", "out_of_bounds", "timed_out")
    tot = {k: sum(sum(rows[(n, cell)][k]) for n in names) for k in keys}
    n = sum(len(rows[(n, cell)]["success"]) for n in names)
    return [100 * tot[k] / n for k in keys], n


def main() -> None:
    args, rows, pilots, s = load()
    se, gap = m15.se, m15.gap
    rng = np.random.default_rng(0)
    names = {g: [n for n, _ in pilots[g]] for g in GROUPS}

    def deal(a, b):
        pooled, real = np.concatenate([a, b]), a.mean() - b.mean()
        hits = 0
        for _ in range(20000):
            x = rng.permutation(pooled)
            hits += abs(x[:len(a)].mean() - x[len(a):].mean()) >= abs(real) - 1e-9
        return real, hits

    lines = ["# Milestone 20: exploratory checks", "",
             "Written after the results existed. None of this was pre-registered and none of it is a result of the milestone. "
             "Nothing was flown for it: every number comes from `results.jsonl`.", ""]

    # 1. the files
    cells = {(r, c) for r, c in rows}
    exclusive = all(sum(v[k][i] for k in ("success", "crashed", "out_of_bounds", "timed_out")) == 1
                    for v in rows.values() for i in range(v["episodes"]))
    lines += ["## 1. The files", "",
              f"- {len(rows)} distinct cells (pre-registered: 600 validation and 420 test). Every flight ends in exactly one of "
              f"success, crash, out of bounds or timeout: {'yes' if exclusive else 'NO'}.",
              f"- Validation forests start at {sorted({v['first_seed'] for (p, c), v in rows.items() if c.startswith('validation')})}, "
              f"test forests at {sorted({v['first_seed'] for (p, c), v in rows.items() if not c.startswith('validation')})}.",
              "- Snapshots kept by the staged rule: " + "; ".join(
                  f"{SHORT[g]}: {', '.join(n.split('_ck_')[1] for n in names[g])}" for g in m.NEW) + ".", ""]

    # 2. validation per snapshot
    val = {g: m.validation_scores(rows, args.seeds[g], 10) for g in m.NEW}
    lines += ["## 2. Validation, snapshot by snapshot", "",
              "Validation forests at density 0.50 with wind at 10%, flown with the estimate at 0.02 m/s, mean over the ten runs. "
              "Passing means at least 90% on both blocked-sensor checks.", "",
              "| Group | " + " | ".join(str(k) for k in range(1, 11)) + " |", "|---|" + "---|" * 10]
    for g in m.NEW:
        lines.append(f"| {SHORT[g]} | " + " | ".join(f"{x:.1f}" for x in val[g]["density"].mean(axis=0)) + " |")
    for g in m.NEW:
        passed = (np.minimum(val[g]["left"], val[g]["right"]) >= 90).sum(axis=0)
        lines.append(f"| {SHORT[g]}, runs passing both checks | " + " | ".join(str(int(x)) for x in passed) + " |")

    # 3. permutation deals
    lines += ["", "## 3. Are the differences between groups more than chance?", "",
              "The kept snapshots of two groups dealt into two random groups of the same sizes, 20,000 times. The count is how often "
              "the random difference was at least as large as the real one, in either direction. Forests are held fixed, so this "
              "understates forest-to-forest variation (milestone 19).", "",
              "| Comparison | Condition | Real difference | Random deals as large |", "|---|---|---|---|"]
    comps = [(m.BOTH_EST, m.HISTORY, (m.CALM, m.W10, m.W20, m.LAG110)),
             (m.BOTH_TRUTH, m.HISTORY, (m.CALM, m.W10, m.W20, m.LAG110)),
             (m.BOTH_TRUTH, m.BOTH_EST, (m.CALM, m.W10, m.W20, m.LAG110, m.W20_BLANK)),
             (m.BOTH_TRUTH, m.TOLD, (m.CALM, m.W20)),
             (m.TOLD, m.HISTORY, (m.W20,))]
    for a, b, cs in comps:
        for c in cs:
            real, hits = deal(s[a][c], s[b][c])
            lines.append(f"| {SHORT[a]} against {SHORT[b]} | {c} | {real:+.1f} | {hits} of 20,000 |")
    real, hits = deal(s[m.BOTH_EST][m.W20_BLANK], s[m.HISTORY][m.W20])
    lines.append(f"| both, trained on the estimate, input blank, against velocity history | dense, wind 20% | {real:+.1f} | {hits} of 20,000 |")
    real, hits = deal(s[m.BOTH_EST][m.W20_BLANK], s[m.ORDINARY][m.W20])
    lines.append(f"| both, trained on the estimate, input blank, against ordinary | dense, wind 20% | {real:+.1f} | {hits} of 20,000 |")

    # 4. spread across runs
    lines += ["", "## 4. Spread across runs", "",
              "Kept snapshot of each run, success in percent: lowest to highest, and the standard deviation across runs.", "",
              "| Group | Dense, calm | Dense, wind 10% | Dense, wind 20% | Dense, wind 10%, motors at 110 ms |", "|---|---|---|---|---|"]
    for g in GROUPS:
        cellz = [m.CALM, m.W10, m.W20, m.LAG110]
        lines.append(f"| {SHORT[g]} | " + " | ".join(
            (f"{s[g][c].min():.1f} to {s[g][c].max():.1f} (sd {s[g][c].std(ddof=1):.1f})" if c in m.CELLS_FOR[g] else "") for c in cellz) + " |")

    # 5. the same strict reading, applied to both_truth
    f = lambda c: gap(s[m.BOTH_TRUTH][c], s[m.HISTORY][c])[0]
    ok = f(m.CALM) >= -2 and f(m.W10) >= 0 and f(m.LAG110) >= 0 and f(m.W20) >= 5 and s[m.BOTH_TRUTH][m.W20_BLANK].mean() >= s[m.ORDINARY][m.W20].mean()
    lines += ["", "## 5. The first reading, applied to the group trained on the truth", "",
              "The pre-registered reading named the group trained on the estimate. Applied afterwards, with the same bars, to the group "
              "trained on the truth and flown with the estimate:", "",
              f"- Against the velocity history: {f(m.CALM):+.1f} calm, {f(m.W10):+.1f} at 10%, {f(m.LAG110):+.1f} at 110 ms, "
              f"{f(m.W20):+.1f} at 20%. Blank at 20%: {s[m.BOTH_TRUTH][m.W20_BLANK].mean():.1f}% against {s[m.ORDINARY][m.W20].mean():.1f}% "
              f"for the ordinary policy. Every bar met: {'yes' if ok else 'no'}.", ""]

    # 6. how flights end
    lines += ["## 6. How flights end at density 0.80", "", "Share of all flights of the kept snapshots, in percent.", "",
              "| Group | Condition | Flights | Success | Crash | Out of bounds | Timed out |", "|---|---|---|---|---|---|---|"]
    for c in (m.CALM, m.W20, m.W20_BLANK):
        for g in GROUPS:
            if c not in m.CELLS_FOR[g]:
                continue
            sh, n = outcome_shares(rows, names[g], c)
            lines.append(f"| {SHORT[g]} | {c} | {n} | " + " | ".join(f"{x:.1f}" for x in sh) + " |")

    # 7. the blank input
    lines += ["", "## 7. What the velocity history does for a blank input", "",
              "Dense forest, wind 20%. A blank input against the velocity-history group, and against the same policies with the estimate.", "",
              "| Group | Blank | Blank minus velocity history | Estimate 0.02 minus blank, same policies |", "|---|---|---|---|"]
    for g in m.WIND_INPUT:
        d = s[g][m.W20] - s[g][m.W20_BLANK]
        gg = gap(s[g][m.W20_BLANK], s[m.HISTORY][m.W20])
        lines.append(f"| {SHORT[g]} | {s[g][m.W20_BLANK].mean():.1f} | {gg[0]:+.1f} ({gg[1]:.1f}) | {d.mean():+.1f} ({se(d):.1f}) |")

    # 8. the old groups on two forest sets
    m19rows = [json.loads(l) for l in (ROOT / "results" / "estimate_wind" / "results.jsonl").open()]
    def m19_mean(group, mode, cell):
        v = [100 * np.mean(r["success"]) for r in m19rows if r["group"] == group and r["mode"] == mode and r["cell"] == cell]
        assert v, (group, mode, cell)
        return float(np.mean(v)), len(v)
    pairs = [("ordinary", "base", "plain", m.ORDINARY), ("velocity history", "history", "plain", m.HISTORY),
             ("wind input, trained on the truth, estimate 0.02 m/s", "shown", "noise 2", m.TOLD)]
    lines += ["", "## 8. The same old snapshots on two sets of forests", "",
              "Milestone 19 forests (from 22,000,000) against this milestone's (from 26,000,000). Same snapshots, same settings.", "",
              "| Group | Calm, m19 | Calm, m20 | Wind 10%, m19 | Wind 10%, m20 | Wind 20%, m19 | Wind 20%, m20 |", "|---|---|---|---|---|---|---|"]
    m19cells = ("density 0.80, no wind", "density 0.80, wind 10%", "density 0.80, wind 20%")
    old = {}
    for label, grp, mode, g in pairs:
        vals = []
        for c19, c20 in zip(m19cells, (m.CALM, m.W10, m.W20)):
            v19, _ = m19_mean(grp, mode, c19)
            old[(g, c20)] = v19
            vals += [f"{v19:.1f}", f"{s[g][c20].mean():.1f}"]
        lines.append(f"| {label} | " + " | ".join(vals) + " |")
    lines += ["", f"F8's quantity, the told group with the estimate minus the velocity history at 20%: "
                  f"{old[(m.TOLD, m.W20)] - old[(m.HISTORY, m.W20)]:+.1f} on the milestone 19 forests, "
                  f"{s[m.TOLD][m.W20].mean() - s[m.HISTORY][m.W20].mean():+.1f} on these.", ""]

    out = ROOT / "results" / "both_inputs" / "posthoc.md"
    out.write_text("\n".join(lines) + "\n")
    print(f"saved {out}")


if __name__ == "__main__":
    main()
