"""Sensing the wind: is the policy held back in wind because it cannot tell it is being pushed?

    python scripts/sense_wind.py              # train, fly every snapshot, summarise
    python scripts/sense_wind.py --analyze    # only rebuild the summary

Milestones 16 and 17 left a wind of 10% of weight costing about 9 to 13 points in dense
forest, and showed that more training does not close the gap. The explanation still
standing is that the policy cannot sense a steady push: it sees its velocity and its
last eight commands, and nothing that says the air is moving.

Three groups at the same training budget of 2.6 million steps, all on the best recipe so
far (blocked beams, eight past commands, wind up to 15% of weight, lag 30 to 130 ms):

    base       twenty runs that already exist: the wind+wide runs of milestone 16 (seeds
               7000 to 7900) and the first ten snapshots of the milestone 17 runs (seeds
               8000 to 8900). Nothing added to what the policy sees.
    history    ten new runs (seeds 9000 to 9900). The policy also sees its own velocity
               at the seven control steps before this one, 160 ms in all.
    shown      ten new runs (seeds 10000 to 10900). The policy is told the wind force on
               it exactly. No real vehicle has this. It is the upper limit on what any
               way of sensing the wind could give.

Every snapshot flies validation forests (seeds from 19,000,000) and test forests (seeds
from 20,000,000), in the same nine conditions as milestones 16 and 17, all at 70 ms of
motor lag unless stated.

The predictions and bars are fixed in docs/prereg_m18.md.

Resumable: a finished run is not retrained and a saved cell is not flown again. A second
copy refuses to start while one is running.

Outputs:
    policies/sense_wind/run_S_ck_K.zip   snapshot K of the run with seed S
    results/sense_wind/results.jsonl     one line per (snapshot, cell)
    results/sense_wind/summary.md        tables and the scorecard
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

VALIDATION_FORESTS = 19_000_000
TEST_FORESTS = 20_000_000
HISTORY_STEPS = 8  # the current velocity and the seven before it
RECIPE = m16.ARMS[m16.WIDE]
CELLS, TARGETS = m16.CELLS, m16.TARGETS
DENSE, CALM, IN_RANGE, STRONG, BLOCKED, LONG_LAG = TARGETS

BASE, HISTORY, SHOWN = "base", "history", "shown"
LABEL = {BASE: "nothing added", HISTORY: "velocity history", SHOWN: "wind shown"}
# what is added to the training command, and to the environment the policy is flown in
ARMS = {
    BASE: {"train": None, "fly": {"action_history": m16.HISTORY}},
    HISTORY: {"train": RECIPE + ("--velocity-history", str(HISTORY_STEPS)),
              "fly": {"action_history": m16.HISTORY, "velocity_history": HISTORY_STEPS}},
    SHOWN: {"train": RECIPE + ("--show-wind",), "fly": {"action_history": m16.HISTORY, "wind_shown": True}},
}


def folders(tag: str) -> dict[str, Path]:
    suffix = f"_{tag}" if tag else ""
    return {"policies": ROOT / "policies" / f"sense_wind{suffix}", "results": ROOT / "results" / f"sense_wind{suffix}",
            "runs": ROOT / "runs" / f"sense_wind{suffix}",
            "base_a": ROOT / "policies" / f"wind_training{suffix}", "base_b": ROOT / "policies" / f"long_training{suffix}"}


def arm_seeds(args) -> dict[str, list[int]]:
    return {BASE: args.base_a_seeds + args.base_b_seeds, HISTORY: args.history_seeds, SHOWN: args.shown_seeds}


def fly_cell(policy_zip: str, pilot: str, arm: str, cell: str, episodes: int, first_seed: int) -> dict:
    """One (snapshot, cell). Runs in a worker process."""
    from forest_flight.env import ForestFlightEnv
    from forest_flight.evaluate import fly_forests
    from forest_flight.policy import load_policy

    records = fly_forests(ForestFlightEnv(**CELLS[cell][0], **ARMS[arm]["fly"]), episodes, policy=load_policy(policy_zip), first_seed=first_seed)
    return {
        "pilot": pilot, "arm": arm, "cell": cell, "episodes": episodes, "first_seed": first_seed,
        "success": [int(r["success"]) for r in records],
        "crashed": [int(r["crashed"]) for r in records],
        "out_of_bounds": [int(r["out_of_bounds"]) for r in records],
        "timed_out": [int(r["timed_out"]) for r in records],
    }


def evaluate_all(args, where: dict[str, Path]) -> None:
    results = where["results"]
    results.mkdir(parents=True, exist_ok=True)
    first = {"validation": args.validation_seed, "test": args.test_seed}
    size = {"full": args.episodes, "gate": args.gate_episodes}
    done = m10.load_results(results)
    jobs = []
    for arm, seeds in arm_seeds(args).items():
        for seed in seeds:
            folder = where["policies"] if arm != BASE else where["base_a"] if seed in args.base_a_seeds else where["base_b"]
            for k in range(1, args.snapshots + 1):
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
        futures = [pool.submit(fly_cell, str(path), p, arm, c, size[CELLS[c][2]], first[CELLS[c][1]]) for path, p, arm, c in todo]
        for i, future in enumerate(as_completed(futures), 1):
            cell = future.result()
            with (results / "results.jsonl").open("a") as out:
                out.write(json.dumps(cell) + "\n")
            print(f"  [{i}/{len(todo)}] {cell['pilot']:<16} {cell['cell']:<42} {100 * np.mean(cell['success']):5.1f}%  "
                  f"({(time.time() - start) / 60:.1f} min)", flush=True)


def load(results: Path, seeds_by_arm: dict[str, list[int]], n_snap: int):
    """For each arm: validation and test scores as runs x snapshots, in percent. None if an arm is incomplete."""
    cells = m10.load_results(results)
    arms = {}
    for arm, seeds in seeds_by_arm.items():
        if not all((m10.name(s, k), c) in cells for s in seeds for k in range(1, n_snap + 1) for c in CELLS):
            arms[arm] = None
            continue

        def table(cell: str, seeds=seeds) -> np.ndarray:
            return np.array([[100 * float(np.mean(cells[(m10.name(s, k), cell)]["success"])) for k in range(1, n_snap + 1)] for s in seeds])

        arms[arm] = {"seeds": seeds, "val": {"density": table(m16.V_DENSE), "left": table(m16.V_LEFT), "right": table(m16.V_RIGHT)},
                     "test": {t: table(f"test {t}") for t in TARGETS}}
    return arms, cells


def analyze(where: dict[str, Path], seeds_by_arm: dict[str, list[int]], n_snap: int, n_base_a: int) -> None:
    se, gap = m15.se, m15.gap
    arms, cells = load(where["results"], seeds_by_arm, n_snap)
    if any(v is None for v in arms.values()):
        print("not complete yet: " + ", ".join(a for a, v in arms.items() if v is None) + " still has cells to fly")
        return
    picks = {arm: m15.choose(data["val"], n_snap) for arm, data in arms.items()}
    kept = {(arm, rule): {t: data["test"][t][np.arange(len(pick)), pick] for t in TARGETS}
            for arm, data in arms.items() for rule, pick in picks[arm].items()}
    c = {arm: kept[(arm, "Chosen")] for arm in ARMS}
    n = {arm: len(arms[arm]["seeds"]) for arm in ARMS}

    lines = ["# Sensing the wind: results", "",
             f"{n[BASE]} base runs and {n[HISTORY]} new runs in each of the other two groups, {n_snap} snapshots each, the same training "
             f"budget and recipe. 200 forests per cell, except the two blocked-sensor validation checks, which use "
             f"{cells[(m10.name(arms[BASE]['seeds'][0], 1), m16.V_LEFT)]['episodes']}. Success rate in percent. Every flight has 70 ms of motor "
             "lag unless stated. Wind is a share of the vehicle's weight. \"Chosen\" is the snapshot kept by the staged rule on validation "
             "flights with wind at 10%. \"Wind shown\" is a diagnostic: no real vehicle is told the wind.", ""]
    for rule in ("Chosen", "Last snapshot"):
        lines += [f"## {rule}", "", "| Added to what the policy sees | " + " | ".join(TARGETS) + " |", "|---|" + "---|" * len(TARGETS)]
        for arm in ARMS:
            lines.append(f"| {LABEL[arm]} | " + " | ".join(f"{kept[(arm, rule)][t].mean():.1f}" for t in TARGETS) + " |")
        lines.append("")

    lines += ["## Differences between groups, chosen snapshot", "", "With the standard error for two separate groups of runs.", "",
              "| Comparison | " + " | ".join(TARGETS) + " |", "|---|" + "---|" * len(TARGETS)]
    for a, b in ((HISTORY, BASE), (SHOWN, BASE), (SHOWN, HISTORY)):
        row = [gap(c[a][t], c[b][t]) for t in TARGETS]
        lines.append(f"| {LABEL[a]} minus {LABEL[b]} | " + " | ".join(f"{d:+.1f} ({e:.1f})" for d, e in row) + " |")

    cost = {arm: c[arm][CALM] - c[arm][DENSE] for arm in ARMS}
    copes = {arm: int((c[arm][BLOCKED] >= m12.COPES).sum()) for arm in ARMS}
    lines += ["", "## Inside each group", "",
              "| Added | Calm, density 0.80 | Wind 10%, density 0.80 | What the wind costs | Runs whose chosen snapshot copes with the left "
              "sensor blocked in wind | Snapshot kept |", "|---|---|---|---|---|---|"]
    for arm in ARMS:
        lines.append(f"| {LABEL[arm]} | {c[arm][CALM].mean():.1f} | {c[arm][DENSE].mean():.1f} | {cost[arm].mean():.1f} ({se(cost[arm]):.1f}) | "
                     f"{copes[arm]} of {n[arm]} | {', '.join(str(int(k) + 1) for k in picks[arm]['Chosen'])} |")

    def verdict(ok: bool) -> str:
        return "Held" if ok else "Wrong"

    v1, v3, v4, v5 = gap(c[SHOWN][DENSE], c[BASE][DENSE]), gap(c[HISTORY][DENSE], c[BASE][DENSE]), gap(c[SHOWN][DENSE], c[HISTORY][DENSE]), gap(c[SHOWN][STRONG], c[BASE][STRONG])
    calm = {arm: gap(c[arm][CALM], c[BASE][CALM]) for arm in (HISTORY, SHOWN)}
    base_cost = cost[BASE].mean()
    halves = gap(c[BASE][DENSE][:n_base_a], c[BASE][DENSE][n_base_a:])
    v1_ok, v2_ok = bool(v1[0] >= 5), bool(cost[SHOWN].mean() <= 0.5 * base_cost)
    v7_ok = all(c[arm][IN_RANGE].mean() >= 97 and copes[arm] >= 0.9 * n[arm] for arm in (HISTORY, SHOWN))
    share = v3[0] / v1[0] if v1[0] >= 5 else float("nan")
    lines += ["", "## Scorecard against docs/prereg_m18.md", "", "| Prediction | Verdict | Measured |", "|---|---|---|",
              f"| V1: told the wind, the policy gains at least 5 points at density 0.80 with wind at 10% | {verdict(v1_ok)} | "
              f"{v1[0]:+.1f} ({v1[1]:.1f}): {c[SHOWN][DENSE].mean():.1f}% against {c[BASE][DENSE].mean():.1f}% |",
              f"| V2: told the wind, the wind costs it no more than half what it costs the base group | {verdict(v2_ok)} | "
              f"{cost[SHOWN].mean():.1f} ({se(cost[SHOWN]):.1f}) against {base_cost:.1f} ({se(cost[BASE]):.1f}) |",
              f"| V3: a velocity history gains at least 3 points at density 0.80 with wind at 10% | {verdict(v3[0] >= 3)} | "
              f"{v3[0]:+.1f} ({v3[1]:.1f}): {c[HISTORY][DENSE].mean():.1f}% |",
              f"| V4: being told the wind is at least as good as the velocity history there | {verdict(v4[0] >= 0)} | {v4[0]:+.1f} ({v4[1]:.1f}) |",
              f"| V5: told the wind, the policy gains at least 8 points with wind at 20% | {verdict(v5[0] >= 8)} | "
              f"{v5[0]:+.1f} ({v5[1]:.1f}): {c[SHOWN][STRONG].mean():.1f}% against {c[BASE][STRONG].mean():.1f}% |",
              f"| V6: neither addition costs more than 4 points in calm air at density 0.80 | "
              f"{verdict(calm[HISTORY][0] >= -4 and calm[SHOWN][0] >= -4)} | history {calm[HISTORY][0]:+.1f} ({calm[HISTORY][1]:.1f}), "
              f"shown {calm[SHOWN][0]:+.1f} ({calm[SHOWN][1]:.1f}) |",
              f"| V7: both new groups keep at least 97% in the training range with wind, and cope with the left sensor blocked in wind in at "
              f"least 9 of {n[HISTORY]} runs | {verdict(v7_ok)} | history {c[HISTORY][IN_RANGE].mean():.1f}%, {copes[HISTORY]} of {n[HISTORY]}; "
              f"shown {c[SHOWN][IN_RANGE].mean():.1f}%, {copes[SHOWN]} of {n[SHOWN]} |",
              f"| V8: the two halves of the base group agree within 8 points at density 0.80 with wind at 10% | {verdict(abs(halves[0]) <= 8)} | "
              f"{halves[0]:+.1f} ({halves[1]:.1f}) |",
              "", f"Not being able to sense the wind is what holds the policy back in wind (V1 and V2): {'yes' if v1_ok and v2_ok else 'no'}.",
              "A velocity history is enough to sense it (at least half of what being told the wind gives): "
              + ("not scored, being told the wind gained under 5 points" if np.isnan(share) else f"{'yes' if share >= 0.5 else 'no'}, {100 * share:.0f}%") + "."]

    text = "\n".join(lines) + "\n"
    (where["results"] / "summary.md").write_text(text)
    print(text)
    print(f"saved {where['results'] / 'summary.md'}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-a-seeds", type=int, nargs="+", default=[7000 + 100 * i for i in range(10)], help="base runs from milestone 16")
    parser.add_argument("--base-b-seeds", type=int, nargs="+", default=[8000 + 100 * i for i in range(10)], help="base runs from milestone 17")
    parser.add_argument("--history-seeds", type=int, nargs="+", default=[9000 + 100 * i for i in range(10)])
    parser.add_argument("--shown-seeds", type=int, nargs="+", default=[10000 + 100 * i for i in range(10)])
    parser.add_argument("--steps", type=int, default=2_600_000)
    parser.add_argument("--snapshots", type=int, default=10)
    parser.add_argument("--envs", type=int, default=4, help="parallel environments in training")
    parser.add_argument("--episodes", type=int, default=200, help="forests per cell")
    parser.add_argument("--gate-episodes", type=int, default=50, help="forests in each blocked-sensor validation check")
    parser.add_argument("--validation-seed", type=int, default=VALIDATION_FORESTS)
    parser.add_argument("--test-seed", type=int, default=TEST_FORESTS)
    parser.add_argument("--workers", type=int, default=3, help="processes used for evaluation")
    parser.add_argument("--analyze", action="store_true", help="only rebuild the summary")
    parser.add_argument("--tag", default="", help="read and write separate folders, for trial runs of the script")
    parser.add_argument("--train-base", action="store_true", help="for trial runs: also train stand-ins for the base runs")
    args = parser.parse_args()
    assert args.steps % (args.snapshots * args.envs) == 0, "--steps must divide evenly into snapshots and environments"
    every = sorted(args.base_a_seeds + args.base_b_seeds + args.history_seeds + args.shown_seeds)
    assert all(b - a >= args.envs for a, b in zip(every, every[1:])), "seeds closer than the number of environments would share training forests"
    where = folders(args.tag)

    if not args.analyze:
        lock = m10.only_one_copy(where["runs"])  # held until the process ends
        start = time.time()
        if args.train_base:
            for seeds, folder in ((args.base_a_seeds, where["base_a"]), (args.base_b_seeds, where["base_b"])):
                for seed in seeds:
                    m10.train_run(seed, args, folder, where["runs"], extra=RECIPE)
        for arm in (HISTORY, SHOWN):
            for seed in arm_seeds(args)[arm]:
                m10.train_run(seed, args, where["policies"], where["runs"], extra=ARMS[arm]["train"])
        evaluate_all(args, where)
        print(f"total time {(time.time() - start) / 3600:.2f} hours", flush=True)
        lock.close()
    analyze(where, arm_seeds(args), args.snapshots, len(args.base_a_seeds))


if __name__ == "__main__":
    main()
