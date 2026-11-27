"""Longer training: was the shortfall in wind unfinished training, or a real limit?

    python scripts/long_training.py              # train, fly every snapshot, summarise
    python scripts/long_training.py --analyze    # only rebuild the summary

Milestone 16 trained the best recipe so far (blocked beams, an eight-command history,
wind drawn up to 15% of weight, motor lag drawn between 30 and 130 ms) for 2.6 million
steps. A wind of 10% of weight still cost it 11 points in dense forest, and its runs were
still improving when they stopped. This milestone trains the same recipe, unchanged, for
twice as long.

    new runs    ten runs, seeds 8000 to 8900, 5.2 million steps, twenty snapshots.
                Their first ten snapshots are exactly what a 2.6 million step run
                would have saved, so each run is compared with itself: the snapshot
                chosen from the first ten against the snapshot chosen from all twenty.
    M16 runs    the ten wind+wide runs of milestone 16 (seeds 7000 to 7900), flown on
                the new forests only to check that the new runs at half the budget
                behave like the old ones.

Every snapshot flies validation forests (seeds from 17,000,000) and test forests (seeds
from 18,000,000), in the same nine conditions as milestone 16, all at 70 ms of motor lag
unless stated.

The predictions and bars are fixed in docs/prereg_m17.md.

Resumable: a finished run is not retrained and a saved cell is not flown again.

Outputs:
    policies/long_training/run_S_ck_K.zip   snapshot K of the run with seed S
    results/long_training/results.jsonl     one line per (snapshot, cell)
    results/long_training/summary.md        tables and the scorecard
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import checkpoints as m10  # noqa: E402
import lag_training as m15  # noqa: E402
import staged as m12  # noqa: E402
import wind_training as m16  # noqa: E402

VALIDATION_FORESTS = 17_000_000
TEST_FORESTS = 18_000_000
NEW, OLD = "new runs", "M16 runs"
RECIPE = m16.ARMS[m16.WIDE]  # the training settings, unchanged from milestone 16
CELLS, TARGETS = m16.CELLS, m16.TARGETS
DENSE, CALM, IN_RANGE, STRONG, BLOCKED, LONG_LAG = TARGETS
HALF, FULL = "Half budget", "Full budget"


def folders(tag: str) -> dict[str, Path]:
    suffix = f"_{tag}" if tag else ""
    return {"policies": ROOT / "policies" / f"long_training{suffix}", "results": ROOT / "results" / f"long_training{suffix}",
            "runs": ROOT / "runs" / f"long_training{suffix}", "old_policies": ROOT / "policies" / f"wind_training{suffix}"}


def snapshots_of(args) -> dict[str, int]:
    return {NEW: args.snapshots, OLD: args.snapshots // 2}


def arm_seeds(args) -> dict[str, list[int]]:
    return {NEW: args.seeds, OLD: args.old_seeds}


def evaluate_all(args, where: dict[str, Path]) -> None:
    results = where["results"]
    results.mkdir(parents=True, exist_ok=True)
    first = {"validation": args.validation_seed, "test": args.test_seed}
    size = {"full": args.episodes, "gate": args.gate_episodes}
    done = m10.load_results(results)
    jobs = []
    for arm, seeds in arm_seeds(args).items():
        folder = where["old_policies"] if arm == OLD else where["policies"]
        for seed in seeds:
            for k in range(1, snapshots_of(args)[arm] + 1):
                path = folder / f"{m10.name(seed, k)}.zip"
                assert path.exists(), f"snapshot not found: {path}"
                jobs += [(path, m10.name(seed, k), arm, c) for c in CELLS]
    todo = [(path, p, arm, c) for path, p, arm, c in jobs
            if (p, c) not in done or done[(p, c)]["episodes"] != size[CELLS[c][2]] or done[(p, c)]["first_seed"] != first[CELLS[c][1]]]
    if not todo:
        print("evaluation: nothing left to fly", flush=True)
        return
    print(f"evaluation: {len(todo)} cells on {args.workers} workers", flush=True)
    start = time.time()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(m16.fly_cell, str(path), p, arm, c, size[CELLS[c][2]], first[CELLS[c][1]]) for path, p, arm, c in todo]
        for i, future in enumerate(as_completed(futures), 1):
            cell = future.result()
            with (results / "results.jsonl").open("a") as out:
                out.write(json.dumps(cell) + "\n")
            print(f"  [{i}/{len(todo)}] {cell['pilot']:<16} {cell['cell']:<42} {100 * np.mean(cell['success']):5.1f}%  "
                  f"({(time.time() - start) / 60:.1f} min)", flush=True)


def load(results: Path, seeds_by_arm: dict[str, list[int]], snaps: dict[str, int]):
    """For each arm: validation and test scores as runs x snapshots, in percent. None if an arm is incomplete."""
    cells = m10.load_results(results)
    arms = {}
    for arm, seeds in seeds_by_arm.items():
        n = snaps[arm]
        if not all((m10.name(s, k), c) in cells for s in seeds for k in range(1, n + 1) for c in CELLS):
            arms[arm] = None
            continue

        def table(cell: str, seeds=seeds, n=n) -> np.ndarray:
            return np.array([[100 * float(np.mean(cells[(m10.name(s, k), cell)]["success"])) for k in range(1, n + 1)] for s in seeds])

        arms[arm] = {"seeds": seeds, "val": {"density": table(m16.V_DENSE), "left": table(m16.V_LEFT), "right": table(m16.V_RIGHT)},
                     "test": {t: table(f"test {t}") for t in TARGETS}}
    return arms, cells


def picks_of(arms: dict, snaps: dict[str, int]) -> dict[str, dict[str, np.ndarray]]:
    """The snapshot kept from each run: from the first half of the new runs, from all of them, and from the M16 runs."""
    half = snaps[NEW] // 2
    val = arms[NEW]["val"]
    return {HALF: m15.choose({k: v[:, :half] for k, v in val.items()}, half), FULL: m15.choose(val, snaps[NEW]),
            OLD: m15.choose(arms[OLD]["val"], snaps[OLD])}


def analyze(where: dict[str, Path], seeds_by_arm: dict[str, list[int]], snaps: dict[str, int]) -> None:
    se, gap = m15.se, m15.gap
    arms, cells = load(where["results"], seeds_by_arm, snaps)
    if any(v is None for v in arms.values()):
        print("not complete yet: " + ", ".join(a for a, v in arms.items() if v is None) + " still has cells to fly")
        return
    picks = picks_of(arms, snaps)
    n = len(arms[NEW]["seeds"])
    runs = np.arange(n)
    source = {HALF: NEW, FULL: NEW, OLD: OLD}
    kept = {(g, rule): {t: arms[source[g]]["test"][t][np.arange(len(pick)), pick] for t in TARGETS}
            for g in picks for rule, pick in picks[g].items()}
    half, full, old = kept[(HALF, "Chosen")], kept[(FULL, "Chosen")], kept[(OLD, "Chosen")]

    lines = ["# Longer training results", "",
             f"{n} new runs of {snaps[NEW]} snapshots, the milestone 16 recipe unchanged. \"Half budget\" keeps a snapshot from the first "
             f"{snaps[NEW] // 2} of each run and \"full budget\" from all {snaps[NEW]}, by the staged rule on validation flights with wind at "
             f"10%. 200 forests per cell, except the two blocked-sensor validation checks, which use "
             f"{cells[(m10.name(arms[NEW]['seeds'][0], 1), m16.V_LEFT)]['episodes']}. Success rate in percent. Every flight has 70 ms of motor "
             "lag unless stated. Wind is a share of the vehicle's weight.", ""]
    for rule in ("Chosen", "Last snapshot"):
        lines += [f"## {rule}", "", "| Kept from | " + " | ".join(TARGETS) + " |", "|---|" + "---|" * len(TARGETS)]
        for g, label in ((HALF, "New runs, half budget"), (FULL, "New runs, full budget"), (OLD, "M16 runs (half budget, other seeds)")):
            lines.append(f"| {label} | " + " | ".join(f"{kept[(g, rule)][t].mean():.1f}" for t in TARGETS) + " |")
        lines.append("")

    lines += ["## Full budget minus half budget, the same runs", "", "Mean of the differences run by run, with its standard error.", "",
              "| Kept | " + " | ".join(TARGETS) + " |", "|---|" + "---|" * len(TARGETS)]
    for rule in ("Chosen", "Last snapshot"):
        d = {t: kept[(FULL, rule)][t] - kept[(HALF, rule)][t] for t in TARGETS}
        lines.append(f"| {rule} | " + " | ".join(f"{d[t].mean():+.1f} ({se(d[t]):.1f})" for t in TARGETS) + " |")
    d_dense = full[DENSE] - half[DENSE]
    lines += ["", f"At density 0.80 with wind, the full-budget choice is better in {int((d_dense > 0).sum())} runs, the same in "
              f"{int((d_dense == 0).sum())} and worse in {int((d_dense < 0).sum())}. Snapshot kept at half budget: "
              f"{', '.join(str(int(k) + 1) for k in picks[HALF]['Chosen'])}. At full budget: {', '.join(str(int(k) + 1) for k in picks[FULL]['Chosen'])}."]

    cost = {g: kept[(g, "Chosen")][CALM] - kept[(g, "Chosen")][DENSE] for g in picks}
    lines += ["", "## What wind costs", "", "The chosen snapshot in calm air minus the same snapshot in wind at 10%, at density 0.80.", "",
              "| Kept from | Calm | Wind 10% | Cost of wind |", "|---|---|---|---|"]
    for g, label in ((HALF, "New runs, half budget"), (FULL, "New runs, full budget"), (OLD, "M16 runs")):
        c = kept[(g, "Chosen")]
        lines.append(f"| {label} | {c[CALM].mean():.1f} | {c[DENSE].mean():.1f} | {cost[g].mean():.1f} ({se(cost[g]):.1f}) |")

    def verdict(ok: bool) -> str:
        return "Held" if ok else "Wrong"

    d = {t: full[t] - half[t] for t in TARGETS}
    copes = int((full[BLOCKED] >= m12.COPES).sum())
    drop = full[CALM] - full[LONG_LAG]
    rep = gap(half[DENSE], old[DENSE])
    pays = full[DENSE] - kept[(FULL, "Last snapshot")][DENSE]
    wind_cost = cost[FULL].mean()
    lines += ["", "## Scorecard against docs/prereg_m17.md", "", "| Prediction | Verdict | Measured |", "|---|---|---|",
              f"| T1: twice the training adds at least 4 points at density 0.80 with wind at 10% | {verdict(d[DENSE].mean() >= 4)} | "
              f"{d[DENSE].mean():+.1f} ({se(d[DENSE]):.1f}): {half[DENSE].mean():.1f}% to {full[DENSE].mean():.1f}% |",
              f"| T2: and at least 4 points at density 0.80 in calm air | {verdict(d[CALM].mean() >= 4)} | "
              f"{d[CALM].mean():+.1f} ({se(d[CALM]):.1f}): {half[CALM].mean():.1f}% to {full[CALM].mean():.1f}% |",
              f"| T3: at full budget, wind at 10% still costs at least 8 points at density 0.80 | {verdict(wind_cost >= 8)} | "
              f"{wind_cost:.1f} ({se(cost[FULL]):.1f}); at half budget {cost[HALF].mean():.1f} ({se(cost[HALF]):.1f}) |",
              f"| T4: at full budget, at least 97% in the training range with wind, and the chosen snapshot copes with the left sensor "
              f"blocked in wind in at least 9 of {n} runs | {verdict(full[IN_RANGE].mean() >= 97 and copes >= 0.9 * n)} | "
              f"{full[IN_RANGE].mean():.1f}%; {copes} of {n} |",
              f"| T5: at full budget, no more than 10 points lost at 110 ms of lag | {verdict(drop.mean() <= 10)} | "
              f"{drop.mean():.1f} ({se(drop):.1f}): {full[CALM].mean():.1f}% to {full[LONG_LAG].mean():.1f}% |",
              f"| T6: twice the training adds at least 3 points with wind at 20% | {verdict(d[STRONG].mean() >= 3)} | "
              f"{d[STRONG].mean():+.1f} ({se(d[STRONG]):.1f}): {half[STRONG].mean():.1f}% to {full[STRONG].mean():.1f}% |",
              f"| T7: at half budget the new runs match the M16 runs within 8 points at density 0.80 with wind | "
              f"{verdict(abs(rep[0]) <= 8)} | {rep[0]:+.1f} ({rep[1]:.1f}): {half[DENSE].mean():.1f}% against {old[DENSE].mean():.1f}% |",
              f"| T8: at full budget, choosing the snapshot beats keeping the last one by at least 3 points at density 0.80 with wind | "
              f"{verdict(pays.mean() >= 3)} | {pays.mean():+.1f} ({se(pays):.1f}) |",
              "", "The shortfall in wind was unfinished training (T1 holds, and wind costs no more than 5 points at full budget): "
              f"{'yes' if wind_cost <= 5 and d[DENSE].mean() >= 4 else 'no'}."]

    text = "\n".join(lines) + "\n"
    (where["results"] / "summary.md").write_text(text)
    print(text)
    print(f"saved {where['results'] / 'summary.md'}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, nargs="+", default=[8000 + 100 * i for i in range(10)])
    parser.add_argument("--old-seeds", type=int, nargs="+", default=[7000 + 100 * i for i in range(10)])
    parser.add_argument("--steps", type=int, default=5_200_000)
    parser.add_argument("--snapshots", type=int, default=20)
    parser.add_argument("--envs", type=int, default=4, help="parallel environments in training")
    parser.add_argument("--episodes", type=int, default=200, help="forests per cell")
    parser.add_argument("--gate-episodes", type=int, default=50, help="forests in each blocked-sensor validation check")
    parser.add_argument("--validation-seed", type=int, default=VALIDATION_FORESTS)
    parser.add_argument("--test-seed", type=int, default=TEST_FORESTS)
    parser.add_argument("--workers", type=int, default=3, help="processes used for evaluation")
    parser.add_argument("--analyze", action="store_true", help="only rebuild the summary")
    parser.add_argument("--tag", default="", help="read and write separate folders, for trial runs of the script")
    parser.add_argument("--train-old", action="store_true", help="for trial runs: also train stand-ins for the M16 runs")
    args = parser.parse_args()
    assert args.snapshots % 2 == 0, "--snapshots must be even, so that half the budget is a whole number of snapshots"
    assert args.steps % (args.snapshots * args.envs) == 0, "--steps must divide evenly into snapshots and environments"
    every = sorted(args.seeds + args.old_seeds)
    assert all(b - a >= args.envs for a, b in zip(every, every[1:])), "seeds closer than the number of environments would share training forests"
    where = folders(args.tag)

    if not args.analyze:
        lock = m10.only_one_copy(where["runs"])  # held until the process ends
        start = time.time()
        if args.train_old:
            short = argparse.Namespace(**{**vars(args), "steps": args.steps // 2, "snapshots": args.snapshots // 2})
            for seed in args.old_seeds:
                m10.train_run(seed, short, where["old_policies"], where["runs"], extra=RECIPE)
        for seed in args.seeds:
            m10.train_run(seed, args, where["policies"], where["runs"], extra=RECIPE)
        evaluate_all(args, where)
        print(f"total time {(time.time() - start) / 3600:.2f} hours", flush=True)
        lock.close()
    analyze(where, arm_seeds(args), snapshots_of(args))


if __name__ == "__main__":
    main()
