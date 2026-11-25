"""Follow-up checks on the M11 fault validation result. Exploratory, written after the
results. Uses only saved per-forest outcomes. Nothing is flown.

    python scripts/fault_validation_posthoc.py

The pre-registered tables compare each rule with keeping the last snapshot. The last
snapshot is one particular draw, and on some conditions it happened to be a good one.
These checks compare each rule with a typical snapshot instead, look at which skills
move together during training, and ask whether any single snapshot is good at everything.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import checkpoints as m10  # noqa: E402
import fault_validation as m11  # noqa: E402

RESULTS = ROOT / "results" / "fault_validation"
DENSE = m11.DENSE


def load():
    from forest_flight.stats import mean_rank, pick_best

    cells, earlier = m10.load_results(RESULTS), m10.load_results(ROOT / "results" / "checkpoints")
    seeds = sorted({int(p.split("_")[1]) for p, _ in cells})
    n_snap = max(int(p.split("_")[3]) for p, _ in cells)

    def raw(source, cell):
        return np.array([[source[(m10.name(s, k), cell)]["success"] for k in range(1, n_snap + 1)] for s in seeds])

    val_raw = {f: raw(cells, f"validation {f}") for f in m11.VALIDATED}
    val = {f: 100 * v.mean(axis=2) for f, v in val_raw.items()}
    test = {f: 100 * raw(cells, f"test {f}").mean(axis=2) for f in m11.VALIDATED + m11.HELD_OUT}
    test[DENSE] = 100 * raw(earlier, m10.FAR).mean(axis=2)
    near = 100 * raw(earlier, m10.NEAR).mean(axis=2)
    runs, order = np.arange(len(seeds)), np.arange(n_snap)
    rules = {f: val[f] for f in m11.VALIDATED}
    rules["density 0.50"] = near
    rules["all four"] = np.array([mean_rank([near[i]] + [val[f][i] for f in m11.VALIDATED]) for i in runs])
    picks = {name: np.array([pick_best(score[i], order) for i in runs]) for name, score in rules.items()}
    first = {c: sorted({v["first_seed"] for (_, cc), v in cells.items() if cc == c})[0] for c in m11.CELLS}
    return seeds, val, val_raw, test, near, picks, first


def main() -> None:
    from forest_flight.stats import mean_rank, pick_best, spearman

    seeds, val, val_raw, test, near, picks, first = load()
    runs, order = np.arange(len(seeds)), np.arange(near.shape[1])
    mature = order + 1 >= m10.MATURE_FROM * len(order)
    targets = m11.VALIDATED + m11.HELD_OUT + [DENSE]
    rng = np.random.default_rng(0)

    lines = ["# Fault validation: follow-up checks", "",
             "Exploratory, run after the pre-registered results. Not pre-registered tests.", "",
             f"Validation cells used forests from seed {first['validation left half dead']:,} and test cells from "
             f"{first['test left half dead']:,}.", "",
             "## Against a typical snapshot instead of the last one", "",
             "Each entry is the chosen snapshot's success minus the average of that run's mature snapshots, in points, "
             "with its standard error in brackets. A rule that knows nothing about a condition should score about zero.", "",
             "| Chosen by validation on | " + " | ".join(targets) + " |", "|---|" + "---|" * len(targets)]
    for r, pick in picks.items():
        row = []
        for t in targets:
            d = test[t][runs, pick] - test[t][:, mature].mean(axis=1)
            row.append(f"{d.mean():+.1f} ({d.std(ddof=1) / np.sqrt(len(d)):.1f})")
        lines.append(f"| {r} | " + " | ".join(row) + " |")

    lines += ["", "## Could the same-fault gains be an accident?", ""]
    for f in m11.VALIDATED:
        real = test[f][runs, picks[f]].mean()
        null = np.array([np.mean([test[f][i][pick_best(val[f][i][rng.permutation(len(order))], order)] for i in runs])
                         for _ in range(20000)])
        lines.append(f"- {f}: the rule reaches {real:.1f}. With each run's validation scores shuffled among its snapshots it "
                     f"averages {null.mean():.1f}, and {int((null >= real - 1e-9).sum())} of 20,000 shuffles reached the real figure.")

    lines += ["", "## Which skills move together during training?", "",
              "Rank correlation between two test conditions across the mature snapshots of a run, averaged over the runs.", "",
              "| | " + " | ".join(targets) + " |", "|---|" + "---|" * len(targets)]
    for a in targets:
        row = []
        for b in targets:
            v = [spearman(test[a][i, mature], test[b][i, mature]) for i in runs]
            v = [x for x in v if not np.isnan(x)]
            row.append("1" if a == b else f"{np.mean(v):+.2f}")
        lines.append(f"| {a} | " + " | ".join(row) + " |")

    lines += ["", "## Mean success by snapshot", "", "| Test condition | " + " | ".join(f"ck {k + 1}" for k in order) + " |",
              "|---|" + "---|" * len(order)]
    for t in targets:
        lines.append(f"| {t} | " + " | ".join(f"{v:.1f}" for v in test[t].mean(axis=0)) + " |")

    four = [DENSE, "left half dead", "centre 5 dead", "left 5 blocked"]
    all_round = np.array([pick_best(mean_rank([test[t][i] for t in four]), order) for i in runs])
    blocked_ok = val["left 5 blocked"] >= 90
    staged = np.array([pick_best(np.where(blocked_ok[i], near[i], -1.0) if blocked_ok[i].any() else near[i], order) for i in runs])
    lines += ["", "## Is any one snapshot good at everything?", "",
              "| Snapshot kept | " + " | ".join(four) + " |", "|---|" + "---|" * len(four),
              "| The last one | " + " | ".join(f"{test[t][:, -1].mean():.1f}" for t in four) + " |",
              "| Best possible for that condition alone | " + " | ".join(f"{test[t].max(axis=1).mean():.1f}" for t in four) + " |",
              "| Best all-rounder, chosen with the test forests | " + " | ".join(f"{test[t][runs, all_round].mean():.1f}" for t in four) + " |",
              "| The pre-registered all-four rule | " + " | ".join(f"{test[t][runs, picks['all four']].mean():.1f}" for t in four) + " |",
              "| A two-stage rule thought of afterwards | " + " | ".join(f"{test[t][runs, staged].mean():.1f}" for t in four) + " |",
              "", "The two-stage rule: among the snapshots that reach 90% with the blocked beams on the validation forests, keep the "
              "one with the best validation score at density 0.50. It was devised after seeing these results, so its figures are "
              "a lead for a future test and not a result."]

    b = test["left 5 blocked"]
    lines += ["", "## The blocked-beam fault", "",
              f"- Mature snapshots that cope (90% or more), run by run: {', '.join(str(int(x)) for x in (b[:, mature] >= 90).sum(axis=1))} of {int(mature.sum())}.",
              f"- The last snapshot copes in {int((b[:, -1] >= 90).sum())} of {len(seeds)} runs. The snapshot chosen by the blocked-beam "
              f"validation copes in {int((b[runs, picks['left 5 blocked']] >= 90).sum())}.",
              f"- {100 * ((b[:, mature] > 10) & (b[:, mature] < 90)).mean():.0f}% of mature snapshots score between 10% and 90%. The rest are "
              "near one end or the other."]

    lines += ["", "## How many validation forests does each fault need?", "",
              "Gain over the last snapshot when the rule sees only a random subset of the validation forests.", "",
              "| Validation forests | left 5 blocked | centre 5 dead | left half dead |", "|---|---|---|---|"]
    total = val_raw["left 5 blocked"].shape[2]
    for size in (5, 10, 25, 50, 100, total):
        row = []
        for f in ("left 5 blocked", "centre 5 dead", "left half dead"):
            means = []
            for _ in range(1 if size == total else 500):
                idx = np.arange(total) if size == total else rng.choice(total, size, replace=False)
                sub = val_raw[f][:, :, idx].mean(axis=2)
                means.append(np.mean([test[f][i][pick_best(sub[i], order)] for i in runs]))
            row.append(f"{np.mean(means) - test[f][:, -1].mean():+.1f}")
        lines.append(f"| {size} | " + " | ".join(row) + " |")

    text = "\n".join(lines) + "\n"
    (RESULTS / "posthoc.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
