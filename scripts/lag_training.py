"""Motor-lag training: can a policy be trained to fly at the motor lag measured on a
real Crazyflie?

    python scripts/lag_training.py              # train, fly every snapshot, summarise
    python scripts/lag_training.py --analyze    # only rebuild the summary

Rotors do not deliver thrust the instant it is asked for. Published measurements on the
Crazyflie put the time constant of that lag at about 70 ms. Milestone 14 found that the
finished policies, which were trained with no lag at all, fall apart near that value.

Three arms, compared on the same new forests at the same training budget:

    before        the first ten snapshots of the ten blocked-trained runs of milestone 13
                  (seeds 3000 to 3900), trained with no motor lag
    lag           ten new runs (seeds 4000 to 4900), the same recipe with a motor lag
                  drawn for every training flight between 30 and 90 ms
    lag+history   ten new runs (seeds 5000 to 5900), the same as "lag" and the policy is
                  also shown its own last eight commands instead of its last one

Every snapshot flies validation forests (seeds from 13,000,000) and test forests (seeds
from 14,000,000). The snapshot kept from each run is chosen on validation flights at
70 ms of lag, by the staged rule of milestone 13.

The predictions and bars are fixed in docs/prereg_m15.md.

Resumable: a finished run is not retrained and a saved cell is not flown again.

Outputs:
    policies/lag_training/run_S_ck_K.zip   snapshot K of the run with seed S
    results/lag_training/results.jsonl     one line per (snapshot, cell)
    results/lag_training/summary.md        tables and the scorecard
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
import staged as m12  # noqa: E402

VALIDATION_FORESTS = 13_000_000
TEST_FORESTS = 14_000_000
MEASURED_LAG = 0.07  # s, the motor time constant measured on a Crazyflie (0.065 to 0.073 in published work)
TRAINING_LAG = (0.03, 0.09)  # s, the range drawn from during training
BEYOND_LAG = 0.11  # s, outside the range trained on
HISTORY = 8  # past commands shown to the policy in the lag+history arm
TRAINING_FAULT = "blocked_edge"

BEFORE, LAG, LAG_HISTORY = "before", "lag", "lag+history"
ARMS = {
    BEFORE: {"train": None, "fly": {}},
    LAG: {"train": ("--fault", TRAINING_FAULT, "--motor-lag", str(TRAINING_LAG[0]), str(TRAINING_LAG[1])), "fly": {}},
    LAG_HISTORY: {"train": ("--fault", TRAINING_FAULT, "--motor-lag", str(TRAINING_LAG[0]), str(TRAINING_LAG[1]),
                            "--action-history", str(HISTORY)), "fly": {"action_history": HISTORY}},
}

DENSE, IN_RANGE, IDEAL, BEYOND, BLOCKED = ("density 0.80, lag 70 ms", "density 0.15, lag 70 ms", "density 0.80, no lag",
                                           "density 0.80, lag 110 ms", "left 5 blocked, lag 70 ms")
TARGETS = [DENSE, IN_RANGE, IDEAL, BEYOND, BLOCKED]
V_DENSE, V_LEFT, V_RIGHT = "validation density 0.50, lag 70 ms", "validation left 5 blocked, lag 70 ms", "validation right 5 blocked, lag 70 ms"
# name -> (environment settings, which set of forests, "full" or "gate" number of forests)
CELLS = {
    V_DENSE: ({"density": 0.50, "motor_lag": MEASURED_LAG}, "validation", "full"),
    V_LEFT: ({"density": 0.15, "fault": "blocked_left5", "motor_lag": MEASURED_LAG}, "validation", "gate"),
    V_RIGHT: ({"density": 0.15, "fault": "blocked_right5", "motor_lag": MEASURED_LAG}, "validation", "gate"),
    f"test {DENSE}": ({"density": 0.80, "motor_lag": MEASURED_LAG}, "test", "full"),
    f"test {IN_RANGE}": ({"density": 0.15, "motor_lag": MEASURED_LAG}, "test", "full"),
    f"test {IDEAL}": ({"density": 0.80}, "test", "full"),
    f"test {BEYOND}": ({"density": 0.80, "motor_lag": BEYOND_LAG}, "test", "full"),
    f"test {BLOCKED}": ({"density": 0.15, "fault": "blocked_left5", "motor_lag": MEASURED_LAG}, "test", "full"),
}


def folders(tag: str) -> dict[str, Path]:
    suffix = f"_{tag}" if tag else ""
    return {"policies": ROOT / "policies" / f"lag_training{suffix}", "results": ROOT / "results" / f"lag_training{suffix}",
            "runs": ROOT / "runs" / f"lag_training{suffix}", "before_policies": ROOT / "policies" / f"blocked_training{suffix}"}


def arm_seeds(args) -> dict[str, list[int]]:
    return {BEFORE: args.before_seeds, LAG: args.lag_seeds, LAG_HISTORY: args.history_seeds}


def fly_cell(policy_zip: str, pilot: str, arm: str, cell: str, episodes: int, first_seed: int) -> dict:
    """One (snapshot, cell). Runs in a worker process."""
    from forest_flight.env import ForestFlightEnv
    from forest_flight.evaluate import fly_forests
    from forest_flight.policy import load_policy

    env = ForestFlightEnv(**CELLS[cell][0], **ARMS[arm]["fly"])
    records = fly_forests(env, episodes, policy=load_policy(policy_zip), first_seed=first_seed)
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
        folder = where["before_policies"] if arm == BEFORE else where["policies"]
        for seed in seeds:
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
            print(f"  [{i}/{len(todo)}] {cell['pilot']:<16} {cell['cell']:<40} {100 * np.mean(cell['success']):5.1f}%  "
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

        arms[arm] = {"seeds": seeds, "val": {"density": table(V_DENSE), "left": table(V_LEFT), "right": table(V_RIGHT)},
                     "test": {t: table(f"test {t}") for t in TARGETS}}
    return arms, cells


def choose(val: dict, n_snap: int) -> dict[str, np.ndarray]:
    """The snapshot each rule keeps in each run. A tie goes to the later snapshot."""
    from forest_flight.stats import pick_staged

    runs, order = range(len(val["density"])), np.arange(n_snap)
    return {
        "Last snapshot": np.full(len(val["density"]), n_snap - 1),
        "Chosen": np.array([pick_staged(val["density"][i], [val["left"][i], val["right"][i]], m12.GATE_BAR, order, fallback="primary")
                            for i in runs]),
    }


def se(x) -> float:
    x = np.asarray(x, dtype=float)
    return float(x.std(ddof=1) / np.sqrt(len(x)))


def gap(a, b) -> tuple[float, float]:
    """Mean of a minus mean of b for two separate groups of runs, with its standard error."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    return float(a.mean() - b.mean()), float(np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def analyze(where: dict[str, Path], seeds_by_arm: dict[str, list[int]], n_snap: int) -> None:
    arms, cells = load(where["results"], seeds_by_arm, n_snap)
    if any(v is None for v in arms.values()):
        print("not complete yet: " + ", ".join(a for a, v in arms.items() if v is None) + " still has cells to fly")
        return
    order = np.arange(n_snap)
    mature = order + 1 >= m10.MATURE_FROM * n_snap
    kept, picks = {}, {}
    for arm, data in arms.items():
        runs = np.arange(len(data["seeds"]))
        picks[arm] = choose(data["val"], n_snap)
        for rule, pick in picks[arm].items():
            kept[(arm, rule)] = {t: data["test"][t][runs, pick] for t in TARGETS}
        kept[(arm, "Typical mature snapshot")] = {t: data["test"][t][:, mature].mean(axis=1) for t in TARGETS}
    n = len(arms[BEFORE]["seeds"])

    lines = ["# Motor-lag training results", "",
             f"{n} runs in each arm, {n_snap} snapshots each, the same training budget in every arm. 200 forests per cell, except the two "
             f"blocked-sensor validation checks, which use {cells[(m10.name(arms[BEFORE]['seeds'][0], 1), V_LEFT)]['episodes']}. "
             f"Success rate in percent. Snapshots from number {int(np.argmax(mature)) + 1} on count as mature. "
             f"\"Chosen\" is the snapshot kept by the staged rule on validation flights at 70 ms of motor lag.", ""]
    for rule in ("Chosen", "Last snapshot", "Typical mature snapshot"):
        lines += [f"## {rule}", "", "| Arm | " + " | ".join(TARGETS) + " |", "|---|" + "---|" * len(TARGETS)]
        for arm in ARMS:
            lines.append(f"| {arm} | " + " | ".join(f"{kept[(arm, rule)][t].mean():.1f}" for t in TARGETS) + " |")
        lines.append("")

    lines += ["## Differences between arms, chosen snapshot", "", "With the standard error for two separate groups of runs.", "",
              "| Comparison | " + " | ".join(TARGETS) + " |", "|---|" + "---|" * len(TARGETS)]
    for a, b in ((LAG, BEFORE), (LAG_HISTORY, BEFORE), (LAG_HISTORY, LAG)):
        row = [gap(kept[(a, "Chosen")][t], kept[(b, "Chosen")][t]) for t in TARGETS]
        lines.append(f"| {a} minus {b} | " + " | ".join(f"{d:+.1f} ({e:.1f})" for d, e in row) + " |")

    lines += ["", "## Inside each arm", "",
              "| Arm | Chosen minus last at density 0.80, lag 70 ms | Mean span of mature snapshots there | "
              "Snapshots passing both blocked-sensor checks | Runs whose chosen snapshot copes with the left sensor blocked | Snapshot kept |",
              "|---|---|---|---|---|---|"]
    copes = {}
    for arm, data in arms.items():
        runs = np.arange(n)
        diff = kept[(arm, "Chosen")][DENSE] - kept[(arm, "Last snapshot")][DENSE]
        span = data["test"][DENSE][:, mature].max(axis=1) - data["test"][DENSE][:, mature].min(axis=1)
        passes = (data["val"]["left"] >= m12.GATE_BAR) & (data["val"]["right"] >= m12.GATE_BAR)
        copes[arm] = int((kept[(arm, "Chosen")][BLOCKED] >= m12.COPES).sum())
        lines.append(f"| {arm} | {diff.mean():+.1f} ({se(diff):.1f}) | {span.mean():.1f} | {passes.sum(axis=1).mean():.1f} of {n_snap} | "
                     f"{copes[arm]} of {n} | {', '.join(str(int(k) + 1) for k in picks[arm]['Chosen'])} |")

    def verdict(ok: bool) -> str:
        return "Held" if ok else "Wrong"

    c = {arm: kept[(arm, "Chosen")] for arm in ARMS}
    before_lag, before_ideal = c[BEFORE][DENSE].mean(), c[BEFORE][IDEAL].mean()
    cost = before_ideal - before_lag
    recovered = {arm: (c[arm][DENSE].mean() - before_lag) / cost if cost >= 5 else float("nan") for arm in (LAG, LAG_HISTORY)}
    l3 = gap(c[LAG_HISTORY][DENSE], c[LAG][DENSE])
    l5 = gap(c[LAG_HISTORY][IDEAL], c[BEFORE][IDEAL])
    beyond = c[LAG_HISTORY][DENSE] - c[LAG_HISTORY][BEYOND]
    edge = c[LAG_HISTORY][DENSE] - kept[(LAG_HISTORY, "Last snapshot")][DENSE]
    l2 = bool(not np.isnan(recovered[LAG_HISTORY]) and recovered[LAG_HISTORY] >= 0.5)
    l4 = bool(c[LAG][IN_RANGE].mean() >= 95 and c[LAG_HISTORY][IN_RANGE].mean() >= 95)
    show = lambda arm: "not scored: lag cost the before arm under 5 points" if np.isnan(recovered[arm]) else f"{100 * recovered[arm]:.0f}%"  # noqa: E731
    lines += ["", "## Scorecard against docs/prereg_m15.md", "", "| Prediction | Verdict | Measured |", "|---|---|---|",
              f"| L1: trained without lag, the policy does not hold at the measured lag: under 50% at density 0.80 | "
              f"{verdict(before_lag < 50)} | {before_lag:.1f}% with lag, {before_ideal:.1f}% without |",
              f"| L2: training with lag and a command history recovers at least half of what the lag costs | {verdict(l2)} | "
              f"{show(LAG_HISTORY)} ({c[LAG_HISTORY][DENSE].mean():.1f}%); with lag alone {show(LAG)} ({c[LAG][DENSE].mean():.1f}%) |",
              f"| L3: the command history adds at least 5 points to lag training alone, at density 0.80 with lag | "
              f"{verdict(l3[0] >= 5)} | {l3[0]:+.1f} ({l3[1]:.1f}) |",
              f"| L4: in the training range with lag, both new arms keep at least 95% | {verdict(l4)} | "
              f"{c[LAG][IN_RANGE].mean():.1f}% and {c[LAG_HISTORY][IN_RANGE].mean():.1f}%; before {c[BEFORE][IN_RANGE].mean():.1f}% |",
              f"| L5: the cost in the ideal simulator is small: no more than 8 points below the before arm at density 0.80 with no lag | "
              f"{verdict(l5[0] >= -8)} | {l5[0]:+.1f} ({l5[1]:.1f}) |",
              f"| L6: blocked-sensor tolerance survives: the chosen snapshot copes with the left sensor blocked at 70 ms in at least 9 "
              f"of {n} runs | {verdict(copes[LAG_HISTORY] >= 0.9 * n)} | {copes[LAG_HISTORY]} of {n}; lag alone {copes[LAG]}, before {copes[BEFORE]} |",
              f"| L7: beyond the trained range, at 110 ms, it loses no more than 15 points against 70 ms | "
              f"{verdict(beyond.mean() <= 15)} | {beyond.mean():.1f} ({se(beyond):.1f}) |",
              f"| L8: choosing the snapshot still pays: chosen beats last by more than twice its standard error | "
              f"{verdict(edge.mean() > 2 * se(edge))} | {edge.mean():+.1f} ({se(edge):.1f}) |",
              "", f"A policy can be trained to fly at the measured motor lag (L2 and L4): {'yes' if l2 and l4 else 'no'}."]

    text = "\n".join(lines) + "\n"
    (where["results"] / "summary.md").write_text(text)
    print(text)
    print(f"saved {where['results'] / 'summary.md'}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--before-seeds", type=int, nargs="+", default=[3000 + 100 * i for i in range(10)])
    parser.add_argument("--lag-seeds", type=int, nargs="+", default=[4000 + 100 * i for i in range(10)])
    parser.add_argument("--history-seeds", type=int, nargs="+", default=[5000 + 100 * i for i in range(10)])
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
    parser.add_argument("--train-before", action="store_true", help="for trial runs: also train stand-ins for the before arm")
    args = parser.parse_args()
    assert args.steps % (args.snapshots * args.envs) == 0, "--steps must divide evenly into snapshots and environments"
    every = sorted(args.before_seeds + args.lag_seeds + args.history_seeds)
    assert all(b - a >= args.envs for a, b in zip(every, every[1:])), "seeds closer than the number of environments would share training forests"
    where = folders(args.tag)

    if not args.analyze:
        start = time.time()
        if args.train_before:
            for seed in args.before_seeds:
                m10.train_run(seed, args, where["before_policies"], where["runs"], extra=("--fault", TRAINING_FAULT))
        for arm in (LAG, LAG_HISTORY):
            for seed in arm_seeds(args)[arm]:
                m10.train_run(seed, args, where["policies"], where["runs"], extra=ARMS[arm]["train"])
        evaluate_all(args, where)
        print(f"total time {(time.time() - start) / 3600:.2f} hours", flush=True)
    analyze(where, arm_seeds(args), args.snapshots)


if __name__ == "__main__":
    main()
