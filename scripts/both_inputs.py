"""The velocity history and the wind input together, trained on the wind estimate.

    python scripts/both_inputs.py              # train, validate, choose, test, summarise
    python scripts/both_inputs.py --analyze    # only rebuild the summary

Milestone 18 found two useful inputs. A 160 ms history of the vehicle's own velocity makes
a better flier in every condition. Being told the wind removes most of what wind costs.
Milestone 19 showed that an estimate of the wind, worked out from what the policy
already sees, keeps most of that second gain, and that a policy trained on the true wind
collapses when the input is missing.

This milestone trains one policy with both inputs, in two ways:

    both_truth     ten new runs (seeds 11000 to 11900): velocity history and the wind
                   input, trained on the true wind. Flown with the estimate.
    both_estimate  ten new runs (seeds 12000 to 12900): the same, trained on the
                   estimate. Each training flight draws a velocity error of 0 to 0.05
                   m/s, and one flight in five has the wind input blank throughout.

and compares them with three groups that already exist, each at the snapshot milestone 18
chose: the ordinary policy (20 runs), the velocity history (10) and the policy trained
on the true wind (10, "told").

Every new snapshot flies validation forests (from seed 25,000,000) with the estimate at
0.02 m/s of velocity error, because that is the input a vehicle would have. The staged
rule of milestone 15 chooses one snapshot a run. The chosen snapshots fly test forests
(from seed 26,000,000). The estimate is always smoothed over 0.2 s and assumes 70 ms of
motor lag.

The predictions and bars are fixed in docs/prereg_m20.md.

Resumable: a finished run is not retrained and a saved cell is not flown again. A second
copy refuses to start while one is running.

Outputs:
    policies/both_inputs/run_S_ck_K.zip   snapshot K of the run with seed S
    results/both_inputs/results.jsonl     one line per (snapshot, cell)
    results/both_inputs/summary.md        tables and the scorecard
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
import estimate_wind as m19  # noqa: E402
import lag_training as m15  # noqa: E402
import sense_wind as m18  # noqa: E402
import staged as m12  # noqa: E402
import wind_training as m16  # noqa: E402

VALIDATION_FORESTS = 25_000_000
TEST_FORESTS = 26_000_000
LAG = 0.07
HISTORY_STEPS = 8
RECIPE = m16.ARMS[m16.WIDE]

ORDINARY, HISTORY, TOLD, BOTH_TRUTH, BOTH_EST = "ordinary", "history", "told", "both_truth", "both_estimate"
LABEL = {ORDINARY: "ordinary", HISTORY: "velocity history", TOLD: "wind input, trained on the truth",
         BOTH_TRUTH: "both, trained on the truth", BOTH_EST: "both, trained on the estimate"}
NEW = (BOTH_TRUTH, BOTH_EST)
WIND_INPUT = (TOLD, BOTH_TRUTH, BOTH_EST)
BOTH_FLY = {"action_history": m16.HISTORY, "velocity_history": HISTORY_STEPS, "wind_shown": True}
FLY = {ORDINARY: {"action_history": m16.HISTORY}, HISTORY: {"action_history": m16.HISTORY, "velocity_history": HISTORY_STEPS},
       TOLD: {"action_history": m16.HISTORY, "wind_shown": True}, BOTH_TRUTH: BOTH_FLY, BOTH_EST: BOTH_FLY}
TRAIN = {
    BOTH_TRUTH: RECIPE + ("--velocity-history", str(HISTORY_STEPS), "--show-wind"),
    BOTH_EST: RECIPE + ("--velocity-history", str(HISTORY_STEPS), "--show-wind", "--wind-source", "estimate",
                        "--estimate-noise", "0.0", "0.05", "--estimate-smoothing", "0.2", "--wind-blank", "0.2"),
}

# what the wind input holds, for the policies that have one
TRUTH, EST2, EST5, BLANK = "truth", "estimate, 0.02 m/s", "estimate, 0.05 m/s", "blank"
INPUTS = {TRUTH: {}, EST2: {"wind_source": "estimate", "estimate_noise": 0.02, "estimate_smoothing": 0.2},
          EST5: {"wind_source": "estimate", "estimate_noise": 0.05, "estimate_smoothing": 0.2}, BLANK: {"wind_blank": 1.0}}

DENSE = {"density": 0.80, "motor_lag": LAG}
W10_AIR, W20_AIR = {**DENSE, "wind": 0.10}, {**DENSE, "wind": 0.20}
V_DENSE, V_LEFT, V_RIGHT = m16.V_DENSE, m16.V_LEFT, m16.V_RIGHT
VALIDATION = {cell: m16.CELLS[cell][0] for cell in (V_DENSE, V_LEFT, V_RIGHT)}  # flown with EST2
CALM, W10, W20 = "dense, calm", "dense, wind 10%", "dense, wind 20%"
W20_EST5, W20_TRUTH, W20_BLANK, W10_BLANK = ("dense, wind 20%, velocity error 0.05 m/s", "dense, wind 20%, told the true wind",
                                              "dense, wind 20%, wind input blank", "dense, wind 10%, wind input blank")
SPARSE, BLOCKED, LAG110 = "sparse, wind 10%", "sparse, left 5 blocked, wind 10%", "dense, wind 10%, motors at 110 ms"
TEST = {
    CALM: (DENSE, EST2), W10: (W10_AIR, EST2), W20: (W20_AIR, EST2),
    W20_EST5: (W20_AIR, EST5), W20_TRUTH: (W20_AIR, TRUTH), W20_BLANK: (W20_AIR, BLANK), W10_BLANK: (W10_AIR, BLANK),
    SPARSE: ({"density": 0.15, "motor_lag": LAG, "wind": 0.10}, EST2),
    BLOCKED: ({"density": 0.15, "fault": "blocked_left5", "motor_lag": LAG, "wind": 0.10}, EST2),
    LAG110: ({"density": 0.80, "motor_lag": 0.11, "wind": 0.10}, EST2),
}
INPUT_ONLY = (W20_EST5, W20_TRUTH, W20_BLANK, W10_BLANK)  # a policy without a wind input would fly these as the cell without the input
CELLS_FOR = {ORDINARY: (CALM, W10, W20), HISTORY: (CALM, W10, W20, SPARSE, BLOCKED, LAG110),
             TOLD: tuple(TEST), BOTH_TRUTH: tuple(TEST), BOTH_EST: tuple(TEST)}
SAME_AS = {W20_EST5: W20, W20_TRUTH: W20, W20_BLANK: W20, W10_BLANK: W10}


def env_kwargs(arm: str, cell: str) -> dict:
    air, wind_input = (VALIDATION[cell], EST2) if cell in VALIDATION else TEST[cell]
    return {**air, **FLY[arm], **(INPUTS[wind_input] if arm in WIND_INPUT else {})}


def folders(tag: str) -> dict[str, Path]:
    suffix = f"_{tag}" if tag else ""
    return {"policies": ROOT / "policies" / f"both_inputs{suffix}", "results": ROOT / "results" / f"both_inputs{suffix}",
            "runs": ROOT / "runs" / f"both_inputs{suffix}"}


def fly_cell(path: str, pilot: str, arm: str, cell: str, episodes: int, first_seed: int) -> dict:
    """One (snapshot, cell). Runs in a worker process."""
    from forest_flight.env import ForestFlightEnv
    from forest_flight.evaluate import fly_forests
    from forest_flight.policy import load_policy

    records = fly_forests(ForestFlightEnv(**env_kwargs(arm, cell)), episodes, policy=load_policy(path), first_seed=first_seed)
    return {"pilot": pilot, "arm": arm, "cell": cell, "episodes": episodes, "first_seed": first_seed,
            "success": [int(r["success"]) for r in records], "crashed": [int(r["crashed"]) for r in records],
            "out_of_bounds": [int(r["out_of_bounds"]) for r in records], "timed_out": [int(r["timed_out"]) for r in records]}


def fly_all(jobs: list[tuple[str, str, str, str, int, int]], results: Path, workers: int, what: str) -> None:
    """jobs: (path, pilot, arm, cell, episodes, first seed). Cells already saved with the same size and forests are skipped."""
    results.mkdir(parents=True, exist_ok=True)
    done = m10.load_results(results)
    todo = [j for j in jobs if (j[1], j[3]) not in done or done[(j[1], j[3])]["episodes"] != j[4] or done[(j[1], j[3])]["first_seed"] != j[5]]
    if not todo:
        print(f"{what}: nothing left to fly", flush=True)
        return
    for path, *_ in todo:
        assert Path(path).exists(), f"snapshot not found: {path}"
    print(f"{what}: {len(todo)} cells on {workers} workers", flush=True)
    start = time.time()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(fly_cell, *job) for job in todo]
        for i, future in enumerate(as_completed(futures), 1):
            row = future.result()
            with (results / "results.jsonl").open("a") as out:
                out.write(json.dumps(row) + "\n")
            print(f"  [{i}/{len(todo)}] {row['pilot']:<18} {row['cell']:<42} {100 * np.mean(row['success']):5.1f}%  "
                  f"({(time.time() - start) / 60:.1f} min)", flush=True)


def validation_scores(rows: dict, seeds: list[int], n_snap: int):
    """Validation scores in percent as runs x snapshots, or None while any are missing."""
    if not all((m10.name(s, k), c) in rows for s in seeds for k in range(1, n_snap + 1) for c in VALIDATION):
        return None

    def table(cell: str) -> np.ndarray:
        return np.array([[100 * float(np.mean(rows[(m10.name(s, k), cell)]["success"])) for k in range(1, n_snap + 1)] for s in seeds])

    return {"density": table(V_DENSE), "left": table(V_LEFT), "right": table(V_RIGHT)}


def chosen(args, where: dict[str, Path], old: dict) -> dict[str, list[tuple[str, str]]]:
    """The snapshot used from every run: milestone 18's choice for the old groups, the staged rule's for the new ones."""
    rows = m10.load_results(where["results"])
    out = {ORDINARY: old[m18.BASE], HISTORY: old[m18.HISTORY], TOLD: old[m18.SHOWN]}
    for arm in NEW:
        seeds = args.seeds[arm]
        val = validation_scores(rows, seeds, args.snapshots)
        if val is None:
            return {}
        picks = m15.choose(val, args.snapshots)["Chosen"]
        out[arm] = [(m10.name(s, int(k) + 1), str(where["policies"] / f"{m10.name(s, int(k) + 1)}.zip")) for s, k in zip(seeds, picks)]
    return out


def old_policies(args) -> dict:
    if args.policies:
        return {g: [tuple(e) for e in v] for g, v in json.loads(Path(args.policies).read_text()).items()}
    return m19.chosen_policies()


def scores(rows: dict, pilots: dict, arm: str, cell: str) -> np.ndarray:
    """Success in percent, one value per policy of the group. A cell a group does not fly is read from the cell it equals."""
    cell = cell if cell in CELLS_FOR[arm] else SAME_AS[cell]
    return np.array([100 * float(np.mean(rows[(name, cell)]["success"])) for name, _ in pilots[arm]])


def analyze(args, where: dict[str, Path]) -> None:
    se, gap = m15.se, m15.gap
    rows = m10.load_results(where["results"])
    pilots = chosen(args, where, old_policies(args))
    if not pilots or any((name, c) not in rows for arm in pilots for name, _ in pilots[arm] for c in CELLS_FOR[arm]):
        print("not complete yet: some cells still to fly")
        return
    s = {arm: {c: scores(rows, pilots, arm, c) for c in TEST if c in CELLS_FOR[arm] or c in SAME_AS} for arm in pilots}
    n = {arm: len(pilots[arm]) for arm in pilots}
    first = rows[(pilots[BOTH_EST][0][0], CALM)]

    lines = ["# The velocity history and the wind input together: results", "",
             f"Two new groups of {n[BOTH_TRUTH]} runs, {args.snapshots} snapshots each, the snapshot of each run chosen by the staged rule on "
             f"validation forests flown with the wind estimate. Three groups from milestone 18 at the snapshots it chose. {first['episodes']} test "
             "forests per cell. Success in percent, mean over the runs of a group. 70 ms of motor lag unless stated. Wind is a share of the "
             "vehicle's weight. The wind input is the estimate from a velocity with 0.02 m/s of error unless the condition says otherwise; "
             "the estimate is smoothed over 0.2 s and assumes 70 ms of motor lag. Policies without a wind input fly the conditions that "
             "only change that input exactly as they fly the same air without it, so those cells repeat their score in brackets.", "",
             "## Success", "", "| Group | " + " | ".join(TEST) + " |", "|---|" + "---|" * len(TEST)]
    for arm in pilots:
        lines.append(f"| {LABEL[arm]} ({n[arm]}) | " + " | ".join(
            "" if c not in s[arm] else f"{s[arm][c].mean():.1f}" if c in CELLS_FOR[arm] else f"({s[arm][c].mean():.1f})"
            for c in TEST) + " |")

    lines += ["", "## Differences between groups", "", "With the standard error for two separate groups of runs.", "",
              "| Comparison | " + " | ".join(TEST) + " |", "|---|" + "---|" * len(TEST)]
    for a, b in ((BOTH_EST, HISTORY), (BOTH_EST, BOTH_TRUTH), (BOTH_TRUTH, TOLD), (BOTH_EST, TOLD), (TOLD, HISTORY), (BOTH_EST, ORDINARY)):
        lines.append(f"| {LABEL[a]} minus {LABEL[b]} | " + " | ".join(
            "{:+.1f} ({:.1f})".format(*gap(s[a][c], s[b][c])) if c in s[a] and c in s[b] else "" for c in TEST) + " |")

    lines += ["", "## Inside each group with a wind input", "", "Same policies and forests, dense forest with wind at 20%, against the same policies told the "
              "true wind. Mean of the differences policy by policy, with its standard error.", "",
              "| Group | Estimate, 0.02 m/s | Estimate, 0.05 m/s | Input blank | Wind 10%: input blank against the estimate |", "|---|---|---|---|---|"]
    paired = {}
    for arm in WIND_INPUT:
        d = {k: s[arm][c] - s[arm][W20_TRUTH] for k, c in (("e2", W20), ("e5", W20_EST5), ("blank", W20_BLANK))}
        d["blank10"] = s[arm][W10_BLANK] - s[arm][W10]
        paired[arm] = d
        lines.append(f"| {LABEL[arm]} | " + " | ".join(f"{d[k].mean():+.1f} ({se(d[k]):.1f})" for k in ("e2", "e5", "blank", "blank10")) + " |")

    copes = {arm: int((s[arm][BLOCKED] >= m12.COPES).sum()) for arm in pilots if BLOCKED in CELLS_FOR[arm]}
    picks = {arm: ", ".join(name.split("_ck_")[1] for name, _ in pilots[arm]) for arm in NEW}
    lines += ["", "## Faults, and which snapshots were kept", "", "| Group | Sparse, wind 10% | Runs that cope with the left sensor blocked in wind | Snapshot kept |",
              "|---|---|---|---|"]
    for arm in (HISTORY, TOLD, BOTH_TRUTH, BOTH_EST):
        lines.append(f"| {LABEL[arm]} | {s[arm][SPARSE].mean():.1f} | {copes[arm]} of {n[arm]} | {picks.get(arm, 'chosen in milestone 18')} |")

    def verdict(ok: bool) -> str:
        return "Held" if ok else "Wrong"

    f1, f2, f3 = gap(s[BOTH_EST][CALM], s[HISTORY][CALM]), gap(s[BOTH_EST][W20], s[HISTORY][W20]), gap(s[BOTH_EST][W10], s[HISTORY][W10])
    f4, f5 = gap(s[BOTH_EST][W20_BLANK], s[HISTORY][W20]), gap(s[BOTH_TRUTH][W20_BLANK], s[HISTORY][W20])
    f6 = gap(paired[BOTH_EST]["e5"], paired[BOTH_TRUTH]["e5"])
    f7 = bool(s[BOTH_EST][SPARSE].mean() >= 97 and copes[BOTH_EST] >= 0.9 * n[BOTH_EST])
    f8 = gap(s[TOLD][W20], s[HISTORY][W20])
    lag = gap(s[BOTH_EST][LAG110], s[HISTORY][LAG110])
    r1 = bool(f1[0] >= -2 and f3[0] >= 0 and lag[0] >= 0 and f2[0] >= 5 and s[BOTH_EST][W20_BLANK].mean() >= s[ORDINARY][W20].mean())
    r2 = gap(s[BOTH_EST][W20_BLANK], s[BOTH_TRUTH][W20_BLANK])
    r3 = (gap(s[BOTH_TRUTH][CALM], s[TOLD][CALM]), gap(s[BOTH_TRUTH][W20], s[TOLD][W20]))
    lines += ["", "## Scorecard against docs/prereg_m20.md", "", "| Prediction | Verdict | Measured |", "|---|---|---|",
              f"| F1: both inputs, trained on the estimate, no more than 3 points below the velocity history in calm air | {verdict(f1[0] >= -3)} | "
              f"{f1[0]:+.1f} ({f1[1]:.1f}): {s[BOTH_EST][CALM].mean():.1f}% against {s[HISTORY][CALM].mean():.1f}% |",
              f"| F2: at least 8 points above the velocity history with wind at 20% | {verdict(f2[0] >= 8)} | "
              f"{f2[0]:+.1f} ({f2[1]:.1f}): {s[BOTH_EST][W20].mean():.1f}% against {s[HISTORY][W20].mean():.1f}% |",
              f"| F3: at least as good as the velocity history with wind at 10% | {verdict(f3[0] >= 0)} | "
              f"{f3[0]:+.1f} ({f3[1]:.1f}): {s[BOTH_EST][W10].mean():.1f}% against {s[HISTORY][W10].mean():.1f}% |",
              f"| F4: with the wind input blank in a 20% wind, no more than 5 points below the velocity history | {verdict(f4[0] >= -5)} | "
              f"{f4[0]:+.1f} ({f4[1]:.1f}): {s[BOTH_EST][W20_BLANK].mean():.1f}% |",
              f"| F5: trained on the truth instead, the blank input leaves it at least 10 points below the velocity history in a 20% wind | "
              f"{verdict(f5[0] <= -10)} | {f5[0]:+.1f} ({f5[1]:.1f}): {s[BOTH_TRUTH][W20_BLANK].mean():.1f}% |",
              f"| F6: going from the true wind to the estimate at 0.05 m/s costs the group trained on the estimate at least 3 points less than "
              f"the group trained on the truth, in a 20% wind | {verdict(f6[0] >= 3)} | {f6[0]:+.1f} ({f6[1]:.1f}): "
              f"{paired[BOTH_EST]['e5'].mean():+.1f} against {paired[BOTH_TRUTH]['e5'].mean():+.1f} |",
              f"| F7: trained on the estimate, it keeps at least 97% in sparse forest with wind and copes with the left sensor blocked in at "
              f"least 9 of {n[BOTH_EST]} runs | {verdict(f7)} | {s[BOTH_EST][SPARSE].mean():.1f}%, {copes[BOTH_EST]} of {n[BOTH_EST]} |",
              f"| F8: replication: the wind input trained on the truth, flown with the estimate, is at least 5 points above the velocity "
              f"history with wind at 20% | {verdict(f8[0] >= 5)} | {f8[0]:+.1f} ({f8[1]:.1f}) |",
              "",
              f"One policy is now the best usable recipe in every condition tested (trained on the estimate: no more than 2 points below the "
              f"velocity history in calm air, at least as good with wind at 10% and with motors at 110 ms, at least 5 points better with wind "
              f"at 20%, and with its wind input blank still at least as good as the ordinary policy in a 20% wind): {'yes' if r1 else 'no'}. "
              f"Against the velocity history: {f1[0]:+.1f} calm, {f3[0]:+.1f} at 10%, {lag[0]:+.1f} at 110 ms, {f2[0]:+.1f} at 20%. Blank at 20%: "
              f"{s[BOTH_EST][W20_BLANK].mean():.1f}% against {s[ORDINARY][W20].mean():.1f}% for the ordinary policy.",
              f"Training on the estimate with the input sometimes blank removes the collapse (with the input blank in a 20% wind, at least 10 "
              f"points above the same recipe trained on the truth): {'yes' if r2[0] >= 10 else 'no'}. {r2[0]:+.1f} ({r2[1]:.1f}).",
              f"The velocity history adds to the wind input (trained on the truth and flown with the estimate, at least 3 points above the wind "
              f"input alone in calm air and no worse with wind at 20%): {'yes' if r3[0][0] >= 3 and r3[1][0] >= 0 else 'no'}. "
              f"{r3[0][0]:+.1f} ({r3[0][1]:.1f}) calm, {r3[1][0]:+.1f} ({r3[1][1]:.1f}) at 20%."]

    text = "\n".join(lines) + "\n"
    (where["results"] / "summary.md").write_text(text)
    print(text)
    print(f"saved {where['results'] / 'summary.md'}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--truth-seeds", type=int, nargs="+", default=[11000 + 100 * i for i in range(10)])
    parser.add_argument("--estimate-seeds", type=int, nargs="+", default=[12000 + 100 * i for i in range(10)])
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
    parser.add_argument("--policies", default="", help="for trial runs: a JSON file of the old groups' snapshots, in place of milestone 18's choices")
    args = parser.parse_args()
    args.seeds = {BOTH_TRUTH: args.truth_seeds, BOTH_EST: args.estimate_seeds}
    assert args.steps % (args.snapshots * args.envs) == 0, "--steps must divide evenly into snapshots and environments"
    every = sorted(args.truth_seeds + args.estimate_seeds)
    assert all(b - a >= args.envs for a, b in zip(every, every[1:])), "seeds closer than the number of environments would share training forests"
    assert every[0] > 10900 + args.envs, "new seeds must not overlap the runs of earlier milestones"
    where = folders(args.tag)

    if not args.analyze:
        lock = m10.only_one_copy(where["runs"])  # held until the process ends
        start = time.time()
        for arm in NEW:
            for seed in args.seeds[arm]:
                m10.train_run(seed, args, where["policies"], where["runs"], extra=TRAIN[arm])
        size = {V_DENSE: args.episodes, V_LEFT: args.gate_episodes, V_RIGHT: args.gate_episodes}
        jobs = [(str(where["policies"] / f"{m10.name(s, k)}.zip"), m10.name(s, k), arm, c, size[c], args.validation_seed)
                for arm in NEW for s in args.seeds[arm] for k in range(1, args.snapshots + 1) for c in VALIDATION]
        fly_all(jobs, where["results"], args.workers, "validation")
        pilots = chosen(args, where, old_policies(args))
        jobs = [(path, name, arm, c, args.episodes, args.test_seed) for arm in pilots for name, path in pilots[arm] for c in CELLS_FOR[arm]]
        fly_all(jobs, where["results"], args.workers, "test")
        print(f"total time {(time.time() - start) / 3600:.2f} hours", flush=True)
        lock.close()
    analyze(args, where)


if __name__ == "__main__":
    main()
