"""Seed census: train the same recipe with many seeds and measure how much they differ.

    python scripts/census.py              # train, evaluate, summarise (safe to rerun)
    python scripts/census.py --analyze    # only rebuild the summary from saved results

Everything is resumable. A seed whose policy already exists is not retrained, and a
(pilot, condition) cell whose result is already saved is not flown again, so the script
can be stopped with Ctrl-C and started again at any point.

Outputs:
    policies/census/seed_K.zip        the trained policies
    policies/census/seed_K.train.log  their training logs
    results/census/results.jsonl      one line per (pilot, condition), per-forest outcomes
    results/census/summary.md         the tables

On macOS, run it so the laptop does not sleep and other work stays responsive:
    caffeinate -i nice -n 10 python scripts/census.py
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
POLICIES = ROOT / "policies" / "census"
RESULTS = ROOT / "results" / "census"
RESULTS_FILE = RESULTS / "results.jsonl"

# name -> environment settings. Training covered densities 0 to 0.2 with working sensors.
CONDITIONS = {
    "density 0.15 (in training range)": {"density": 0.15},
    "density 0.30": {"density": 0.30},
    "density 0.50": {"density": 0.50},
    "density 0.80": {"density": 0.80},
    "left half of fan dead, density 0.15": {"density": 0.15, "fault": "left_half"},
    "centre 5 beams dead, density 0.15": {"density": 0.15, "fault": "centre5"},
}
CLASSICAL = "classical"


# ------------------------------------------------------------------------- training
def train_seed(seed: int, steps: int, envs: int, policies: Path | None = None, run: str = "census") -> None:
    policies = policies or POLICIES
    target = policies / f"seed_{seed}.zip"
    if target.exists():
        print(f"seed {seed}: already trained, skipping", flush=True)
        return
    work = ROOT / "runs" / run / f"seed_{seed}"
    work.mkdir(parents=True, exist_ok=True)
    log = work / "train.log"
    print(f"seed {seed}: training {steps:,} steps (log: {log.relative_to(ROOT)})", flush=True)
    start = time.time()
    with log.open("w") as out:
        subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "train.py"), "--density", "0.0", "0.2",
             "--steps", str(steps), "--envs", str(envs), "--seed", str(seed), "--out", str(work)],
            check=True, stdout=out, stderr=subprocess.STDOUT, cwd=ROOT,
        )
    policies.mkdir(parents=True, exist_ok=True)
    shutil.copy(work / "policy.zip", target)
    shutil.copy(log, policies / f"seed_{seed}.train.log")
    progress = [line.strip() for line in log.read_text().splitlines() if "success" in line]
    last = progress[-1] if progress else "(run too short for a progress line)"
    print(f"seed {seed}: done in {(time.time() - start) / 60:.1f} min. Last log line: {last}", flush=True)


# ----------------------------------------------------------------------- evaluation
def fly_cell(pilot: str, condition: str, episodes: int) -> dict:
    """One (pilot, condition) cell. Runs in a worker process."""
    from forest_flight.env import ForestFlightEnv
    from forest_flight.evaluate import fly_forests
    from forest_flight.pilots import GapPilot
    from forest_flight.policy import load_policy

    env = ForestFlightEnv(**CONDITIONS[condition])
    if pilot == CLASSICAL:
        records = fly_forests(env, episodes, pilot=GapPilot(env))
    else:
        records = fly_forests(env, episodes, policy=load_policy(POLICIES / f"{pilot}.zip"))
    return {
        "pilot": pilot,
        "condition": condition,
        "episodes": episodes,
        "success": [int(r["success"]) for r in records],
        "crashed": [int(r["crashed"]) for r in records],
        "out_of_bounds": [int(r["out_of_bounds"]) for r in records],
        "timed_out": [int(r["timed_out"]) for r in records],
        "time": [round(r["time"], 3) for r in records],
    }


def load_results() -> dict[tuple[str, str], dict]:
    cells = {}
    if RESULTS_FILE.exists():
        for line in RESULTS_FILE.read_text().splitlines():
            if line.strip():
                cell = json.loads(line)
                cells[(cell["pilot"], cell["condition"])] = cell
    return cells


def evaluate_all(seeds: list[int], episodes: int, workers: int) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    done = load_results()
    pilots = [CLASSICAL] + [f"seed_{s}" for s in seeds if (POLICIES / f"seed_{s}.zip").exists()]
    todo = [(p, c) for p in pilots for c in CONDITIONS
            if (p, c) not in done or done[(p, c)]["episodes"] != episodes]
    if not todo:
        print("evaluation: nothing left to fly", flush=True)
        return
    print(f"evaluation: {len(todo)} cells of {episodes} forests on {workers} workers", flush=True)
    start = time.time()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(fly_cell, p, c, episodes): (p, c) for p, c in todo}
        for i, future in enumerate(as_completed(futures), 1):
            cell = future.result()
            with RESULTS_FILE.open("a") as out:
                out.write(json.dumps(cell) + "\n")
            rate = 100 * np.mean(cell["success"])
            print(f"  [{i}/{len(todo)}] {cell['pilot']:<10} {cell['condition']:<38} {rate:5.1f}%  "
                  f"({(time.time() - start) / 60:.1f} min)", flush=True)


# ------------------------------------------------------------------------- analysis
def analyze() -> None:
    from forest_flight.stats import bootstrap_mean_interval, paired_counts, spearman, wilson_interval

    cells = load_results()
    seeds = sorted({p for p, _ in cells if p != CLASSICAL}, key=lambda name: int(name.split("_")[1]))
    if not seeds:
        print("no seed results yet")
        return
    rate = {key: 100 * float(np.mean(cell["success"])) for key, cell in cells.items()}
    lines = ["# Seed census results", "",
             f"{len(seeds)} seeds of the unchanged recipe. Success rate in percent, on the same "
             f"held-out forests for every pilot in a row.", ""]

    lines += ["## Every seed, every condition", "",
              "| Condition | Classical | " + " | ".join(s.replace("seed_", "s") for s in seeds) + " |",
              "|---|---|" + "---|" * len(seeds)]
    for cond in CONDITIONS:
        row = [f"{rate[(s, cond)]:.1f}" if (s, cond) in rate else "-" for s in seeds]
        classical = f"{rate[(CLASSICAL, cond)]:.1f}" if (CLASSICAL, cond) in rate else "-"
        lines.append(f"| {cond} | {classical} | " + " | ".join(row) + " |")

    lines += ["", "## Spread across seeds", "",
              "| Condition | Min | Median | Max | Range | Std dev | Mean and 95% interval over seeds | Seeds above classical |",
              "|---|---|---|---|---|---|---|---|"]
    for cond in CONDITIONS:
        vals = np.array([rate[(s, cond)] for s in seeds if (s, cond) in rate])
        if len(vals) == 0:
            continue
        lo, hi = bootstrap_mean_interval(vals)
        std = vals.std(ddof=1) if len(vals) > 1 else float("nan")
        above = "-"
        if (CLASSICAL, cond) in rate:
            above = f"{int((vals > rate[(CLASSICAL, cond)]).sum())} of {len(vals)}"
        lines.append(f"| {cond} | {vals.min():.1f} | {np.median(vals):.1f} | {vals.max():.1f} | "
                     f"{vals.max() - vals.min():.1f} | {std:.1f} | {vals.mean():.1f} ({lo:.1f} to {hi:.1f}) | {above} |")

    n = next(iter(cells.values()))["episodes"]
    worst_lo, worst_hi = wilson_interval(n // 2, n)
    lines += ["", f"Each cell is {n} forests. A single cell near 50% is uncertain by about "
              f"{100 * (worst_hi - worst_lo) / 2:.0f} points either way, and less near 0% or 100%. "
              "A range across seeds that is not well above that is mostly measurement noise.", ""]

    lines += ["## Does one condition predict another?", "",
              "Rank correlation across seeds: +1 means the seeds that do best on the first "
              "condition also do best on the second, 0 means no relation.", "",
              "| First condition | Second condition | Rank correlation |", "|---|---|---|"]
    names = list(CONDITIONS)
    pairs = [(names[0], names[3]), (names[1], names[3]), (names[2], names[3]),
             (names[3], names[4]), (names[3], names[5]), (names[4], names[5])]
    for a, b in pairs:
        if all((s, a) in rate and (s, b) in rate for s in seeds) and len(seeds) > 2:
            rho = spearman([rate[(s, a)] for s in seeds], [rate[(s, b)] for s in seeds])
            shown = "undefined (no variation)" if np.isnan(rho) else f"{rho:+.2f}"
            lines.append(f"| {a} | {b} | {shown} |")

    lines += ["", "## Forest by forest against the classical pilot", "",
              "Counts of forests where only one of the two pilots succeeded. These two numbers "
              "carry the evidence about which pilot is better on shared forests.", "",
              "| Condition | Seed | Only the policy succeeded | Only the classical pilot succeeded |",
              "|---|---|---|---|"]
    for cond in CONDITIONS:
        if (CLASSICAL, cond) not in cells:
            continue
        for s in seeds:
            if (s, cond) in cells:
                _, only_policy, only_classical, _ = paired_counts(cells[(s, cond)]["success"],
                                                                  cells[(CLASSICAL, cond)]["success"])
                lines.append(f"| {cond} | {s.replace('seed_', '')} | {only_policy} | {only_classical} |")

    text = "\n".join(lines) + "\n"
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "summary.md").write_text(text)
    print(text)
    print(f"saved {(RESULTS / 'summary.md').relative_to(ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, nargs="+", default=list(range(10)))
    parser.add_argument("--steps", type=int, default=2_600_000)
    parser.add_argument("--envs", type=int, default=4, help="parallel environments in training")
    parser.add_argument("--episodes", type=int, default=200, help="held-out forests per cell")
    parser.add_argument("--workers", type=int, default=3, help="processes used for evaluation")
    parser.add_argument("--analyze", action="store_true", help="only rebuild the summary")
    args = parser.parse_args()

    if not args.analyze:
        start = time.time()
        for seed in args.seeds:
            train_seed(seed, args.steps, args.envs)
        evaluate_all(args.seeds, args.episodes, args.workers)
        print(f"total time {(time.time() - start) / 3600:.2f} hours", flush=True)
    analyze()


if __name__ == "__main__":
    main()
