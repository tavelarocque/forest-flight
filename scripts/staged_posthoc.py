"""Follow-up checks on the M12 staged selection result. Exploratory, written after the
results. Uses only saved per-forest outcomes. Nothing is flown.

    python scripts/staged_posthoc.py

The pre-registered scorecard says the staged rule did not deliver both skills. These
checks ask why: whether coping with a blocked sensor on the left and on the right is one
skill or two, whether a run that never produces a snapshot coping with both is unlucky or
different, what the rule did in the runs where it had something to choose from, and what
other fallbacks and a stopping rule on the plain density score would have done.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import checkpoints as m10  # noqa: E402
import staged as m12  # noqa: E402

RESULTS = ROOT / "results" / "staged"
DENSE, LEFT, RIGHT = m12.DENSE, m12.LEFT, m12.RIGHT


def load():
    seeds, n_snap, val, test, cells = m12.load(RESULTS)
    picks, stopped_at, settings = m12.choose(val, n_snap)
    return seeds, n_snap, val, test, cells, picks, stopped_at, settings


def se(x) -> float:
    x = np.asarray(x, dtype=float)
    return float(x.std(ddof=1) / np.sqrt(len(x)))


def main() -> None:
    from forest_flight.stats import pick_best, pick_staged, stop_early

    seeds, n_snap, val, test, cells, picks, stopped_at, (patience, earliest) = load()
    runs, order = np.arange(len(seeds)), np.arange(n_snap)
    mature = order + 1 >= m10.MATURE_FROM * n_snap
    rng = np.random.default_rng(0)
    far, dense_val = test[DENSE], val["density"]
    copes_l, copes_r = test[LEFT] >= m12.COPES, test[RIGHT] >= m12.COPES
    both = copes_l & copes_r
    passes = (val[LEFT] >= m12.GATE_BAR) & (val[RIGHT] >= m12.GATE_BAR)
    staged, dense_rule = picks["Staged, both checks"], picks["Best at density 0.50"]
    firsts = {c: sorted({v["first_seed"] for (_, cc), v in cells.items() if cc == c}) for c in m12.CELLS}

    lines = ["# Staged selection: follow-up checks", "",
             "Exploratory, run after the pre-registered results. Not pre-registered tests.", "",
             "## The forests", "",
             f"- Validation cells start at seed {firsts['validation density 0.50'][0]:,} and test cells at "
             f"{firsts[f'test {DENSE}'][0]:,}. Every cell of a kind used one starting seed: "
             f"{all(len(v) == 1 for v in firsts.values())}."]

    real = far[runs, dense_rule].mean()
    null = np.array([np.mean([far[i][pick_best(dense_val[i][rng.permutation(n_snap)], order)] for i in runs]) for _ in range(20000)])
    gain = far[runs, dense_rule] - far[:, -1]
    typical = far[runs, dense_rule] - far[:, mature].mean(axis=1)
    lines += ["", "## Is the repeat of checkpoint selection real?", "",
              f"- Choosing by density 0.50 reaches {real:.1f} at density 0.80. With each run's validation scores shuffled among its "
              f"snapshots the same rule averages {null.mean():.1f}, and {int((null >= real - 1e-9).sum())} of 20,000 shuffles reached the real figure.",
              f"- Against the last snapshot it was better in {int((gain > 0).sum())} runs, the same in {int((gain == 0).sum())} and worse "
              f"in {int((gain < 0).sum())}.",
              f"- The last snapshot was a poor draw this time ({far[:, -1].mean():.1f} against {far[:, mature].mean():.1f} for the average "
              f"mature snapshot). Against the average mature snapshot the gain is {typical.mean():+.1f} points (standard error {se(typical):.1f})."]

    l, r = copes_l[:, mature], copes_r[:, mature]
    total = l.size
    expected = l.mean() * r.mean() * total
    phis = []
    for i in runs:
        if 0 < l[i].mean() < 1 and 0 < r[i].mean() < 1:
            phis.append(float(np.corrcoef(l[i], r[i])[0, 1]))
    lines += ["", "## Is coping with a blocked sensor one skill or two?", "",
              f"- Of {total} mature snapshots, {int(l.sum())} cope on the left ({100 * l.mean():.0f}%) and {int(r.sum())} on the right "
              f"({100 * r.mean():.0f}%). If the two were unrelated, {expected:.1f} would cope with both. {int((l & r).sum())} do.",
              f"- Inside single runs the two go together with a mean correlation of {np.mean(phis):+.2f} over the {len(phis)} runs where "
              "both vary.",
              "", "| Run | " + " | ".join(str(s) for s in seeds) + " |", "|---|" + "---|" * len(seeds),
              "| Mature snapshots coping on the left | " + " | ".join(str(int(x)) for x in l.sum(axis=1)) + " |",
              "| on the right | " + " | ".join(str(int(x)) for x in r.sum(axis=1)) + " |",
              "| on both | " + " | ".join(str(int(x)) for x in (l & r).sum(axis=1)) + " |",
              f"| All {n_snap} snapshots passing both validation checks | " + " | ".join(str(int(x)) for x in passes.sum(axis=1)) + " |"]

    flat = both.ravel()
    empty_real = int((~both.any(axis=1)).sum())
    empty_null = np.array([int((~rng.permutation(flat).reshape(both.shape).any(axis=1)).sum()) for _ in range(20000)])
    lines += ["", "## Is a run with no snapshot that copes with both unlucky, or different?", "",
              f"- {int(flat.sum())} of {flat.size} snapshots cope with both sides on the test forests. {empty_real} of {len(seeds)} runs "
              "have none.",
              f"- If those snapshots were scattered across the runs at random, a run with none would be rare: the average number of "
              f"empty runs is {empty_null.mean():.2f}, and {int((empty_null >= empty_real).sum())} of 20,000 random scatterings had "
              f"{empty_real} or more."]

    has = passes.any(axis=1)
    lines += ["", "## The staged rule where it had something to choose from", "",
              "| Runs | Number | Density 0.80: best at 0.50 | staged | Left blocked, staged | Right blocked, staged | Copes with both |",
              "|---|---|---|---|---|---|---|"]
    for label, mask in (("At least one snapshot passes both checks", has), ("No snapshot passes both checks", ~has)):
        idx = runs[mask]
        lines.append(f"| {label} | {len(idx)} | {far[idx, dense_rule[idx]].mean():.1f} | {far[idx, staged[idx]].mean():.1f} | "
                     f"{test[LEFT][idx, staged[idx]].mean():.1f} | {test[RIGHT][idx, staged[idx]].mean():.1f} | "
                     f"{int(both[idx, staged[idx]].sum())} of {len(idx)} |")
    possible = int(both.any(axis=1).sum())
    lines += ["", f"A snapshot that copes with both sides on the test forests exists in {possible} of {len(seeds)} runs. The staged "
              f"rule found one in {int(both[runs, staged].sum())}."]

    def describe(name: str, pick: np.ndarray) -> str:
        return (f"| {name} | {far[runs, pick].mean():.1f} | {test[LEFT][runs, pick].mean():.1f} | {test[RIGHT][runs, pick].mean():.1f} | "
                f"{int(both[runs, pick].sum())} | {far[runs, pick].min():.1f} |")

    fallback_dense = np.array([staged[i] if has[i] else dense_rule[i] for i in runs])
    older = np.where(mature, 1.0, 0.0)
    fallback_mature = []
    for i in runs:
        if has[i]:
            fallback_mature.append(staged[i])
        else:
            worst = np.minimum(val[LEFT][i], val[RIGHT][i])
            fallback_mature.append(pick_staged(dense_val[i], [np.where(mature, worst, -1.0)], 200.0, order))
    lines += ["", "## What the rule falls back on when nothing passes", "",
              "The pre-registered fallback kept the snapshot with the least bad check score, whatever else was true of it. In run "
              f"{seeds[int(np.argmin(far[runs, staged]))]} that was snapshot {staged[int(np.argmin(far[runs, staged]))] + 1}, saved before "
              "the policy could fly dense forest at all. Two other fallbacks, devised after seeing that:", "",
              "| Rule | Density 0.80 | Left blocked | Right blocked | Copes with both (runs) | Worst run at density 0.80 |", "|---|---|---|---|---|---|",
              describe("Staged, as pre-registered", staged),
              describe("Staged, falling back on the best at density 0.50", fallback_dense),
              describe("Staged, same fallback as pre-registered but mature snapshots only", np.array(fallback_mature)),
              describe("Best at density 0.50, no checks", dense_rule)]
    del older

    lines += ["", "## One snapshot out of all two hundred", "",
              "Someone who trains ten runs ships one policy, not ten. Applying each rule across every snapshot of every run at once:", "",
              "| Rule | Run and snapshot | Density 0.80 | Left blocked | Right blocked | Left half dead | Right half dead |", "|---|---|---|---|---|---|---|"]
    tie = np.tile(order, len(seeds))
    for name, top in (("Best at density 0.50", pick_best(dense_val.ravel(), tie)),
                      ("Staged, both checks", pick_staged(dense_val.ravel(), [val[LEFT].ravel(), val[RIGHT].ravel()], m12.GATE_BAR, tie))):
        i, k = divmod(top, n_snap)
        lines.append(f"| {name} | run {seeds[i]}, ck {k + 1} | " + " | ".join(f"{test[t][i, k]:.1f}" for t in m12.TARGETS) + " |")
    pool = np.flatnonzero(passes.ravel())
    lines += ["", f"{len(pool)} of {passes.size} snapshots pass both checks. On the test forests they average "
              f"{far.ravel()[pool].mean():.1f} at density 0.80, against {far[:, mature].mean():.1f} for all mature snapshots, and "
              f"{100 * both.ravel()[pool].mean():.0f}% of them cope with both blocked sensors."]

    lines += ["", "## When in training do good snapshots appear?", "",
              "| Snapshots | " + " | ".join(f"{a + 1} to {a + 5}" for a in range(0, n_snap, 5)) + " |", "|---|" + "---|" * (n_snap // 5),
              "| Mean success at density 0.80 | " + " | ".join(f"{far[:, a:a + 5].mean():.1f}" for a in range(0, n_snap, 5)) + " |",
              "| Share coping with both blocked sensors | " + " | ".join(f"{100 * both[:, a:a + 5].mean():.0f}%" for a in range(0, n_snap, 5)) + " |",
              "| Runs whose best-at-0.50 snapshot falls here | " + " | ".join(str(int(((dense_rule >= a) & (dense_rule < a + 5)).sum())) for a in range(0, n_snap, 5)) + " |"]

    stop_seen, stop_pick = [], []
    for i in runs:
        running = [pick_best(dense_val[i, : k + 1], order[: k + 1]) for k in range(n_snap)]
        seen = stop_early(running, [True] * n_snap, patience, earliest)
        stop_seen.append(seen)
        stop_pick.append(running[seen - 1])
    stop_seen, stop_pick = np.array(stop_seen), np.array(stop_pick)
    cost = far[runs, stop_pick] - far[runs, dense_rule]
    lines += ["", "## A stopping rule on the plain density score", "",
              f"The pre-registered stopping rule could only stop once a snapshot had passed both checks, which never happened in "
              f"{int((~has).sum())} runs. The same patience rule ({earliest} snapshots at least, then {patience} without a better one) applied "
              "to the validation score at density 0.50 alone:", "",
              f"- stops early in {int((stop_seen < n_snap).sum())} of {len(seeds)} runs and uses {100 * stop_seen.mean() / n_snap:.0f}% of the training",
              f"- keeps {far[runs, stop_pick].mean():.1f} at density 0.80 against {far[runs, dense_rule].mean():.1f} for choosing after the "
              f"full run, a difference of {cost.mean():+.1f} points (standard error {se(cost):.1f})",
              f"- stops after snapshot: {', '.join(str(int(x)) for x in stop_seen)}"]

    conf = {}
    for side in (LEFT, RIGHT):
        p, c = val[side] >= m12.GATE_BAR, test[side] >= m12.COPES
        conf[side] = (int((p & ~c).sum()), int((~p & c).sum()))
    lines += ["", "## How reliable is a 50-forest check?", "",
              f"- Left: {conf[LEFT][0]} of {passes.size} snapshots passed the check and did not cope on the test forests, {conf[LEFT][1]} failed it and did cope.",
              f"- Right: {conf[RIGHT][0]} passed and did not cope, {conf[RIGHT][1]} failed and did cope.",
              f"- Of the {int(passes.sum())} snapshots passing both checks, {int((passes & both).sum())} cope with both on the test forests. "
              f"Of the snapshots the staged rule kept in runs where something passed, {int(both[runs[has], staged[has]].sum())} of {int(has.sum())} do."]

    earlier = m10.load_results(ROOT / "results" / "checkpoints")
    if earlier:
        old_seeds = sorted({int(p.split("_")[1]) for p, _ in earlier})
        old_n = max(int(p.split("_")[3]) for p, _ in earlier)
        table = lambda cell: np.array([[100 * float(np.mean(earlier[(m10.name(s, k), cell)]["success"])) for k in range(1, old_n + 1)] for s in old_seeds])  # noqa: E731
        old_far, old_near = table(m10.FAR), table(m10.NEAR)
        old_gain = np.array([old_far[i][pick_best(old_near[i], np.arange(old_n))] - old_far[i, -1] for i in range(len(old_seeds))])
        every = np.concatenate([old_gain, gain])
        lines += ["", "## Both sets of runs together", "",
                  f"Milestone 10 gained {old_gain.mean():+.1f} points over the last snapshot and this milestone {gain.mean():+.1f}. Over all "
                  f"{len(every)} runs the gain is {every.mean():+.1f} points (standard error {se(every):.1f}), better in "
                  f"{int((every > 0).sum())}, the same in {int((every == 0).sum())} and worse in {int((every < 0).sum())}."]

    text = "\n".join(lines) + "\n"
    (RESULTS / "posthoc.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
