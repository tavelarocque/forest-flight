"""Blank flights without noise: the both_truth recipe of milestone 20, trained with one flight in five blank.

    python scripts/blank_training.py              # train, validate, choose, test, summarise
    python scripts/blank_training.py --analyze    # only rebuild the summary
    python scripts/blank_training.py --tag trial --steps 16000 --episodes 3 --gate-episodes 3 --seeds 13000 13100
                                                  # a short trial in separate folders, to delete afterwards

In milestone 20, the policy with both inputs trained on the estimate (both_estimate) did
worse than the same policy trained on the true wind (both_truth) wherever it had an
input. both_estimate differed in two ways: a noisy estimate in its wind input, and one
training flight in five with the input blank. This milestone trains one new group with
the second change only:

    truth_blank   ten new runs (seeds 13000 to 13900): velocity history and wind input,
                  trained on the true wind, one flight in five blank from start to end.

Its snapshots fly milestone 20's validation forests (from 25,000,000) with the estimate
at 0.02 m/s, the staged rule of milestone 15 keeps one a run, and the kept snapshots fly
milestone 20's ten test cells on the same test forests (from 26,000,000). The other
groups are read from results/both_inputs/ and are not flown again.

The predictions and bars are fixed in docs/prereg_m21.md.

Resumable: a finished run is not retrained and a saved cell is not flown again. A second
copy refuses to start while one is running.

Outputs:
    policies/blank_training/run_S_ck_K.zip   snapshot K of the run with seed S
    results/blank_training/results.jsonl     one line per (snapshot, cell)
    results/blank_training/summary.md        tables and the scorecard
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

import both_inputs as m20  # noqa: E402
import checkpoints as m10  # noqa: E402
import lag_training as m15  # noqa: E402
import staged as m12  # noqa: E402

TB = "truth_blank"
TRAIN = m20.RECIPE + ("--velocity-history", str(m20.HISTORY_STEPS), "--show-wind", "--wind-blank", "0.2")
FLY_AS = m20.BOTH_TRUTH  # flown exactly as both_truth: the same inputs, filled the same way in every cell
GROUPS = (m20.ORDINARY, m20.HISTORY, m20.TOLD, m20.BOTH_TRUTH, m20.BOTH_EST, TB)
LABEL = {**m20.LABEL, TB: "both, trained on the truth with blank flights"}
AVERAGED = (m20.CALM, m20.W10, m20.W20, m20.LAG110)  # the "average with an input" of the pre-registration
M20_SEEDS = {m20.BOTH_TRUTH: [11000 + 100 * i for i in range(10)], m20.BOTH_EST: [12000 + 100 * i for i in range(10)]}


def folders(tag: str) -> dict[str, Path]:
    suffix = f"_{tag}" if tag else ""
    return {"policies": ROOT / "policies" / f"blank_training{suffix}", "results": ROOT / "results" / f"blank_training{suffix}",
            "runs": ROOT / "runs" / f"blank_training{suffix}"}


def fly_cell(path: str, pilot: str, cell: str, episodes: int, first_seed: int) -> dict:
    """One (snapshot, cell). Runs in a worker process."""
    from forest_flight.env import ForestFlightEnv
    from forest_flight.evaluate import fly_forests
    from forest_flight.policy import load_policy

    records = fly_forests(ForestFlightEnv(**m20.env_kwargs(FLY_AS, cell)), episodes, policy=load_policy(path), first_seed=first_seed)
    return {"pilot": pilot, "arm": TB, "cell": cell, "episodes": episodes, "first_seed": first_seed,
            "success": [int(r["success"]) for r in records], "crashed": [int(r["crashed"]) for r in records],
            "out_of_bounds": [int(r["out_of_bounds"]) for r in records], "timed_out": [int(r["timed_out"]) for r in records]}


def fly_all(jobs: list[tuple[str, str, str, int, int]], results: Path, workers: int, what: str) -> None:
    """jobs: (path, pilot, cell, episodes, first seed). Cells already saved with the same size and forests are skipped."""
    results.mkdir(parents=True, exist_ok=True)
    done = m10.load_results(results)
    todo = [j for j in jobs if (j[1], j[2]) not in done or done[(j[1], j[2])]["episodes"] != j[3] or done[(j[1], j[2])]["first_seed"] != j[4]]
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


def chosen_new(rows: dict, seeds: list[int], n_snap: int, policies: Path) -> list[tuple[str, str]] | None:
    val = m20.validation_scores(rows, seeds, n_snap)
    if val is None:
        return None
    picks = m15.choose(val, n_snap)["Chosen"]
    return [(m10.name(s, int(k) + 1), str(policies / f"{m10.name(s, int(k) + 1)}.zip")) for s, k in zip(seeds, picks)]


def milestone20():
    """Rows and kept snapshots of milestone 20, exactly as its own analysis reads them."""
    args = argparse.Namespace(seeds=M20_SEEDS, snapshots=10, policies="")
    where = m20.folders("")
    pilots = m20.chosen(args, where, m20.old_policies(args))
    assert pilots, "milestone 20 results are needed"
    return m10.load_results(where["results"]), pilots


def analyze(args, where: dict[str, Path]) -> None:
    se, gap = m15.se, m15.gap
    rows = m10.load_results(where["results"])
    new = chosen_new(rows, args.seeds, args.snapshots, where["policies"])
    if new is None or any((name, c) not in rows for name, _ in new for c in m20.TEST):
        print("not complete yet: some cells still to fly")
        return
    rows20, pilots20 = milestone20()
    s = {g: {c: m20.scores(rows20, pilots20, g, c) for c in m20.TEST if c in m20.CELLS_FOR[g] or c in m20.SAME_AS} for g in GROUPS if g != TB}
    s[TB] = {c: np.array([100 * float(np.mean(rows[(name, c)]["success"])) for name, _ in new]) for c in m20.TEST}
    for g in (TB, m20.BOTH_TRUTH, m20.BOTH_EST, m20.HISTORY):
        s[g]["average"] = np.mean([s[g][c] for c in AVERAGED], axis=0)
    first = rows[(new[0][0], m20.CALM)]
    old_first = rows20[(pilots20[m20.BOTH_TRUTH][0][0], m20.CALM)]
    same = first["first_seed"] == old_first["first_seed"] and first["episodes"] == old_first["episodes"]
    if args.tag:
        print("trial run: not the full forests of milestone 20, so the comparison below means nothing" if not same else "", flush=True)
    else:
        assert same, "not the forests of milestone 20"
    n = len(new)

    cols = list(m20.TEST)
    lines = ["# Blank flights without noise: results", "",
             f"One new group of {n} runs, {args.snapshots} snapshots each, the snapshot of each run chosen by the staged rule on milestone 20's "
             "validation forests flown with the wind estimate, then flown on milestone 20's test forests. The other groups are milestone 20's, "
             f"read from results/both_inputs/ at the snapshots it used. {first['episodes']} test forests per cell from seed {first['first_seed']:,}. "
             "Success in percent, mean over the runs of a group. 70 ms of motor lag unless stated. The wind input is the estimate from a velocity with "
             "0.02 m/s of error unless the condition says otherwise. Policies without a wind input repeat their score in brackets where only the input changes.",
             "", "## Success", "", "| Group | " + " | ".join(cols) + " | average with an input |", "|---|" + "---|" * (len(cols) + 1)]
    for g in GROUPS:
        cells = []
        for c in cols:
            if c in m20.CELLS_FOR.get(g, cols):
                cells.append(f"{s[g][c].mean():.1f}")
            elif c in m20.SAME_AS and m20.SAME_AS[c] in s[g]:
                cells.append(f"({s[g][c].mean():.1f})")
            else:
                cells.append("")
        avg = f"{s[g]['average'].mean():.1f}" if "average" in s[g] else ""
        lines.append(f"| {LABEL[g]} ({len(s[g][m20.CALM])}) | " + " | ".join(cells) + f" | {avg} |")
    lines += ["", "Average with an input: each run's mean over dense calm, wind 10%, wind 20% and wind 10% with motors at 110 ms, all with the estimate.", "",
              "## Spread across runs of the new group", ""]
    for c in (m20.CALM, m20.W20, m20.W20_BLANK, "average"):
        v = s[TB][c]
        lines.append(f"- {c}: {v.min():.1f} to {v.max():.1f}, standard deviation {v.std(ddof=1):.1f}")

    lines += ["", "## Differences between groups", "", "With the standard error for two separate groups of runs.", "",
              "| Comparison | " + " | ".join(cols) + " | average with an input |", "|---|" + "---|" * (len(cols) + 1)]
    for a, b in ((TB, m20.BOTH_TRUTH), (TB, m20.BOTH_EST), (TB, m20.HISTORY), (m20.BOTH_TRUTH, m20.BOTH_EST)):
        out = []
        for c in cols + ["average"]:
            if c in s[a] and c in s[b]:
                d = gap(s[a][c], s[b][c])
                out.append(f"{d[0]:+.1f} ({d[1]:.1f})")
            else:
                out.append("")
        lines.append(f"| {LABEL[a]} minus {LABEL[b]} | " + " | ".join(out) + " |")

    paired = {g: s[g][m20.W20] - s[g][m20.W20_BLANK] for g in (TB, m20.BOTH_TRUTH, m20.BOTH_EST)}
    lines += ["", "## Inside each group: what a blank input costs", "",
              "Dense forest, wind 20%: the estimate at 0.02 m/s minus the input blank, policy by policy, mean and standard error.", ""]
    for g, d in paired.items():
        lines.append(f"- {LABEL[g]}: {d.mean():+.1f} ({se(d):.1f})")

    copes = int((s[TB][m20.BLOCKED] >= m12.COPES).sum())
    picks = ", ".join(name.split("_ck_")[1] for name, _ in new)
    lines += ["", "## Faults, and which snapshots were kept", "",
              f"- Sparse forest with wind 10%: {s[TB][m20.SPARSE].mean():.1f}% ({s[TB][m20.SPARSE].min():.1f} to {s[TB][m20.SPARSE].max():.1f}).",
              f"- Runs that cope with the left five beams blocked in that wind (at least {m12.COPES:.0f}% of flights): {copes} of {n}.",
              f"- Snapshot kept in each run: {picks}."]

    def verdict(ok: bool) -> str:
        return "Held" if ok else "Wrong"

    g1 = gap(s[TB]["average"], s[m20.BOTH_EST]["average"])
    g2 = gap(s[TB]["average"], s[m20.BOTH_TRUTH]["average"])
    g3 = gap(s[TB][m20.W20_BLANK], s[m20.BOTH_TRUTH][m20.W20_BLANK])
    g4 = gap(paired[m20.BOTH_TRUTH], paired[TB])  # how much smaller truth_blank's blank cost is
    g5 = gap(s[TB][m20.W20], s[m20.HISTORY][m20.W20])
    g6 = gap(s[TB][m20.CALM], s[m20.HISTORY][m20.CALM])
    g7 = bool(s[TB][m20.SPARSE].mean() >= 97 and copes >= 0.9 * n)
    g8 = gap(s[TB][m20.W20_TRUTH], s[m20.BOTH_TRUTH][m20.W20_TRUTH])
    lines += ["", "## Scorecard against docs/prereg_m21.md", "", "| Prediction | Verdict | Measured |", "|---|---|---|",
              f"| G1: truth_blank at least 3 points above both_estimate on the average with an input | {verdict(g1[0] >= 3)} | {g1[0]:+.2f} ({g1[1]:.1f}) |",
              f"| G2: truth_blank no more than 3 points below both_truth on the average with an input | {verdict(g2[0] >= -3)} | {g2[0]:+.2f} ({g2[1]:.1f}) |",
              f"| G3: input blank in a 20% wind, truth_blank no more than 5 points above both_truth | {verdict(g3[0] <= 5)} | {g3[0]:+.2f} ({g3[1]:.1f}) |",
              f"| G4: the paired cost of a blank input at 20% wind at least 3 points smaller for truth_blank than for both_truth | {verdict(g4[0] >= 3)} | "
              f"{g4[0]:+.2f} ({g4[1]:.1f}): {paired[TB].mean():.1f} against {paired[m20.BOTH_TRUTH].mean():.1f} |",
              f"| G5: truth_blank at least 8 points above the velocity history in a 20% wind | {verdict(g5[0] >= 8)} | {g5[0]:+.2f} ({g5[1]:.1f}) |",
              f"| G6: truth_blank no more than 3 points below the velocity history in calm air | {verdict(g6[0] >= -3)} | {g6[0]:+.2f} ({g6[1]:.1f}) |",
              f"| G7: at least 97% in sparse forest with wind, copes with the left sensor blocked in at least 9 of {n} runs | {verdict(g7)} | "
              f"{s[TB][m20.SPARSE].mean():.1f}%, {copes} of {n} |",
              f"| G8: told the true wind in a 20% wind, truth_blank no more than 3 points below both_truth | {verdict(g8[0] >= -3)} | {g8[0]:+.2f} ({g8[1]:.1f}) |", ""]
    noise = g1[0] >= 3 and g2[0] >= -3
    blank = g2[0] <= -3 and g1[0] <= 3
    lines += [f"The noise in the estimate, not the blank flights, is what cost both_estimate its skill (truth_blank at least 3 above both_estimate "
              f"and no more than 3 below both_truth, on the average with an input): {'yes' if noise else 'no'}. {g1[0]:+.1f} and {g2[0]:+.1f}.",
              f"The blank flights are what cost it (truth_blank at least 3 below both_truth and no more than 3 above both_estimate): "
              f"{'yes' if blank else 'no'}. {g2[0]:+.1f} and {g1[0]:+.1f}.",
              "Unresolved: " + ("yes. Neither readout is supported." if not (noise or blank) else "no."),
              f"Averages with an input: truth_blank {s[TB]['average'].mean():.1f} ({se(s[TB]['average']):.1f}), "
              f"both_truth {s[m20.BOTH_TRUTH]['average'].mean():.1f} ({se(s[m20.BOTH_TRUTH]['average']):.1f}), "
              f"both_estimate {s[m20.BOTH_EST]['average'].mean():.1f} ({se(s[m20.BOTH_EST]['average']):.1f}). "
              "Each readout's bars are about one standard error.", ""]
    text = "\n".join(lines)
    (where["results"] / "summary.md").write_text(text)
    print(text)
    print(f"saved {where['results'] / 'summary.md'}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, nargs="+", default=[13000 + 100 * i for i in range(10)])
    parser.add_argument("--steps", type=int, default=2_600_000)
    parser.add_argument("--snapshots", type=int, default=10)
    parser.add_argument("--envs", type=int, default=4, help="parallel environments in training")
    parser.add_argument("--episodes", type=int, default=200, help="forests per cell")
    parser.add_argument("--gate-episodes", type=int, default=50, help="forests in each blocked-sensor validation check")
    parser.add_argument("--workers", type=int, default=3, help="processes used for evaluation")
    parser.add_argument("--analyze", action="store_true", help="only rebuild the summary")
    parser.add_argument("--tag", default="", help="read and write separate folders, for trial runs of the script")
    args = parser.parse_args()
    assert args.steps % (args.snapshots * args.envs) == 0, "--steps must divide evenly into snapshots and environments"
    assert all(b - a >= args.envs for a, b in zip(sorted(args.seeds), sorted(args.seeds)[1:])), "seeds too close: runs would share training forests"
    assert min(args.seeds) > 12900 + args.envs, "new seeds must not overlap the runs of earlier milestones"
    where = folders(args.tag)

    if not args.analyze:
        lock = m10.only_one_copy(where["runs"])  # held until the process ends
        start = time.time()
        for seed in args.seeds:
            m10.train_run(seed, args, where["policies"], where["runs"], extra=TRAIN)
        size = {m20.V_DENSE: args.episodes, m20.V_LEFT: args.gate_episodes, m20.V_RIGHT: args.gate_episodes}
        jobs = [(str(where["policies"] / f"{m10.name(s, k)}.zip"), m10.name(s, k), c, size[c], m20.VALIDATION_FORESTS)
                for s in args.seeds for k in range(1, args.snapshots + 1) for c in m20.VALIDATION]
        fly_all(jobs, where["results"], args.workers, "validation")
        new = chosen_new(m10.load_results(where["results"]), args.seeds, args.snapshots, where["policies"])
        jobs = [(path, name, c, args.episodes, m20.TEST_FORESTS) for name, path in new for c in m20.TEST]
        fly_all(jobs, where["results"], args.workers, "test")
        print(f"total time {(time.time() - start) / 3600:.2f} hours", flush=True)
        lock.close()
    analyze(args, where)


if __name__ == "__main__":
    main()
