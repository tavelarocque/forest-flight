"""Retraining experiment: two changes to training, each tested on its own.

    python scripts/retrain.py              # train both arms, fly everything, summarise
    python scripts/retrain.py --analyze    # only rebuild the summary from saved results

Arm F, "train on the failures": ten new policies (seeds 20 to 29) from the unchanged
recipe, except that half of the training flights have a random set of dead range beams.
Compared with the twenty baseline policies (census seeds 0 to 9, selection seeds 10 to 19).

Arm L, "train for longer": the ten selection policies (seeds 10 to 19) are trained on,
with nothing else changed, to two and then three times their original length. Each
policy is compared with its own earlier self.

Every policy flies the same fresh forests (seeds from 5,000,000) under eight conditions.
Hypotheses and the bars for them are in docs/prereg_m9.md.

Resumable: a policy that exists is not retrained and a saved cell is not flown again.

Outputs:
    policies/retrain/fault_seed_K.zip    arm F
    policies/retrain/long2_seed_K.zip    arm L at twice the original training
    policies/retrain/long3_seed_K.zip    arm L at three times
    results/retrain/results.jsonl        one line per (pilot, condition)
    results/retrain/summary.md           tables and the scorecard

On macOS, with the lid open and the charger in:
    caffeinate -i nice -n 10 python scripts/retrain.py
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
sys.path.insert(0, str(ROOT))

FRESH_FORESTS = 5_000_000
CLASSICAL = "classical"

# name -> environment settings. Training covered densities 0 to 0.2.
CONDITIONS = {
    "density 0.15 (in training range)": {"density": 0.15},
    "density 0.30": {"density": 0.30},
    "density 0.50": {"density": 0.50},
    "density 0.80": {"density": 0.80},
    "left half of fan dead": {"density": 0.15, "fault": "left_half"},
    "centre 5 beams dead": {"density": 0.15, "fault": "centre5"},
    "centre 5 beams frozen after 1 s": {"density": 0.15, "fault": "frozen_centre5"},
    "left 5 beams blocked": {"density": 0.15, "fault": "blocked_left5"},
}
CLEAN, DENSE = "density 0.15 (in training range)", "density 0.80"
LEFT, CENTRE, FROZEN, BLOCKED = list(CONDITIONS)[4:]


def folders(tag: str) -> dict[str, Path]:
    suffix = f"_{tag}" if tag else ""
    return {
        "policies": ROOT / "policies" / f"retrain{suffix}",
        "results": ROOT / "results" / f"retrain{suffix}",
        "runs": ROOT / "runs" / f"retrain{suffix}",
        "census": ROOT / "policies" / "census",
        "selection": ROOT / "policies" / f"selection{suffix}",
    }


# ------------------------------------------------------------------------- training
def train(name: str, seed: int, steps: int, envs: int, dirs: dict[str, Path], extra: list[str]) -> None:
    target = dirs["policies"] / f"{name}.zip"
    if target.exists():
        print(f"{name}: already trained, skipping", flush=True)
        return
    work = dirs["runs"] / name
    work.mkdir(parents=True, exist_ok=True)
    log = work / "train.log"
    print(f"{name}: training {steps:,} steps", flush=True)
    start = time.time()
    with log.open("w") as out:
        subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "train.py"), "--density", "0.0", "0.2", "--steps", str(steps),
             "--envs", str(envs), "--seed", str(seed), "--out", str(work), *extra],
            check=True, stdout=out, stderr=subprocess.STDOUT, cwd=ROOT,
        )
    dirs["policies"].mkdir(parents=True, exist_ok=True)
    shutil.copy(work / "policy.zip", target)
    shutil.copy(log, dirs["policies"] / f"{name}.train.log")
    progress = [line.strip() for line in log.read_text().splitlines() if "success" in line]
    last = progress[-1] if progress else "(run too short for a progress line)"
    print(f"{name}: done in {(time.time() - start) / 60:.1f} min. Last log line: {last}", flush=True)


def train_all(args, dirs: dict[str, Path]) -> None:
    for k in args.fault_seeds:
        train(f"fault_seed_{k}", k, args.steps, args.envs, dirs, ["--fault", "random"])
    # Training on from a saved policy. The seed is changed so the forests are new ones
    # and not a replay of the forests the policy saw the first time.
    for stage, source in ((2, None), (3, "long2")):
        for k in args.long_seeds:
            start = dirs["selection"] / f"seed_{k}.zip" if source is None else dirs["policies"] / f"{source}_seed_{k}.zip"
            if not start.exists():
                print(f"long{stage}_seed_{k}: starting policy {start.relative_to(ROOT)} is missing, skipping", flush=True)
                continue
            train(f"long{stage}_seed_{k}", 1000 * (stage - 1) + k, args.steps, args.envs, dirs, ["--init", str(start)])


# ----------------------------------------------------------------------- evaluation
def pilot_files(args, dirs: dict[str, Path]) -> dict[str, Path | None]:
    pilots: dict[str, Path | None] = {CLASSICAL: None}
    for k in args.census_seeds:
        pilots[f"base_seed_{k}"] = dirs["census"] / f"seed_{k}.zip"
    for k in args.long_seeds:
        pilots[f"base_seed_{k}"] = dirs["selection"] / f"seed_{k}.zip"
        pilots[f"long2_seed_{k}"] = dirs["policies"] / f"long2_seed_{k}.zip"
        pilots[f"long3_seed_{k}"] = dirs["policies"] / f"long3_seed_{k}.zip"
    for k in args.fault_seeds:
        pilots[f"fault_seed_{k}"] = dirs["policies"] / f"fault_seed_{k}.zip"
    return {name: path for name, path in pilots.items() if path is None or path.exists()}


def fly_cell(policy_zip: str | None, pilot: str, condition: str, episodes: int, first_seed: int) -> dict:
    """One (pilot, condition). Runs in a worker process."""
    from forest_flight.env import ForestFlightEnv
    from forest_flight.evaluate import fly_forests
    from forest_flight.pilots import GapPilot
    from forest_flight.policy import load_policy

    env = ForestFlightEnv(**CONDITIONS[condition])
    if policy_zip is None:
        records = fly_forests(env, episodes, pilot=GapPilot(env), first_seed=first_seed)
    else:
        records = fly_forests(env, episodes, policy=load_policy(policy_zip), first_seed=first_seed)
    return {
        "pilot": pilot,
        "condition": condition,
        "episodes": episodes,
        "first_seed": first_seed,
        "success": [int(r["success"]) for r in records],
        "crashed": [int(r["crashed"]) for r in records],
        "out_of_bounds": [int(r["out_of_bounds"]) for r in records],
        "timed_out": [int(r["timed_out"]) for r in records],
        "time": [round(r["time"], 3) for r in records],
    }


def load_results(results: Path) -> dict[tuple[str, str], dict]:
    cells = {}
    path = results / "results.jsonl"
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip():
                cell = json.loads(line)
                cells[(cell["pilot"], cell["condition"])] = cell
    return cells


def evaluate_all(args, dirs: dict[str, Path]) -> None:
    results = dirs["results"]
    results.mkdir(parents=True, exist_ok=True)
    done = load_results(results)
    pilots = pilot_files(args, dirs)
    todo = [(p, c) for p in pilots for c in CONDITIONS
            if (p, c) not in done or done[(p, c)]["episodes"] != args.episodes or done[(p, c)]["first_seed"] != args.first_seed]
    if not todo:
        print("evaluation: nothing left to fly", flush=True)
        return
    print(f"evaluation: {len(todo)} cells of {args.episodes} forests on {args.workers} workers", flush=True)
    start = time.time()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(fly_cell, None if pilots[p] is None else str(pilots[p]), p, c, args.episodes, args.first_seed): (p, c)
                   for p, c in todo}
        for i, future in enumerate(as_completed(futures), 1):
            cell = future.result()
            with (results / "results.jsonl").open("a") as out:
                out.write(json.dumps(cell) + "\n")
            print(f"  [{i}/{len(todo)}] {cell['pilot']:<14} {cell['condition']:<34} {100 * np.mean(cell['success']):5.1f}%  "
                  f"({(time.time() - start) / 60:.1f} min)", flush=True)


# ------------------------------------------------------------------------- analysis
def sd(values) -> float:
    values = np.asarray(values, dtype=float)
    return float(values.std(ddof=1)) if len(values) > 1 else float("nan")


def analyze(dirs: dict[str, Path]) -> None:
    from forest_flight.stats import spearman

    cells = load_results(dirs["results"])
    if not cells:
        print("no results yet")
        return
    rate = {key: 100 * float(np.mean(cell["success"])) for key, cell in cells.items()}

    def complete(prefix: str) -> list[int]:
        seeds = sorted({int(p.rsplit("_", 1)[1]) for p, _ in cells if p.startswith(prefix + "_seed_")})
        return [k for k in seeds if all((f"{prefix}_seed_{k}", c) in rate for c in CONDITIONS)]

    def scores(prefix: str, seeds: list[int], cond: str) -> np.ndarray:
        return np.array([rate[(f"{prefix}_seed_{k}", cond)] for k in seeds])

    base, fault = complete("base"), complete("fault")
    longs = [k for k in complete("long3") if k in complete("long2") and k in base]
    n = next(iter(cells.values()))["episodes"]
    lines = ["# Retraining results", "",
             f"Success rate in percent, {n} fresh forests per cell (seeds from {next(iter(cells.values()))['first_seed']:,}), "
             "the same forests for every pilot in a row.", ""]

    groups = [("Baseline, " + str(len(base)) + " policies", "base", base),
              ("Trained on faults, " + str(len(fault)) + " policies", "fault", fault),
              ("Trained 2x as long, " + str(len(longs)) + " policies", "long2", longs),
              ("Trained 3x as long, " + str(len(longs)) + " policies", "long3", longs)]
    lines += ["## Every group, every condition", "",
              "Mean across policies, with the lowest and highest policy in brackets.", "",
              "| Condition | Classical | " + " | ".join(g[0] for g in groups if g[2]) + " |",
              "|---|---|" + "---|" * sum(1 for g in groups if g[2])]
    for cond in CONDITIONS:
        row = []
        for _, prefix, seeds in groups:
            if seeds:
                v = scores(prefix, seeds, cond)
                row.append(f"{v.mean():.1f} ({v.min():.1f} to {v.max():.1f})")
        classical = f"{rate[(CLASSICAL, cond)]:.1f}" if (CLASSICAL, cond) in rate else "-"
        lines.append(f"| {cond} | {classical} | " + " | ".join(row) + " |")

    card: list[str] = []

    def verdict(ok: bool) -> str:
        return "Held" if ok else "Wrong"

    # ------------------------------------------------------------------ arm F
    if base and fault:
        lines += ["", "## Arm F: trained on faults, against the baseline", "",
                  "| Condition | Baseline mean | Fault-trained mean | Difference | Standard error of the difference | "
                  "Baseline spread (sd) | Fault-trained spread (sd) | Worst fault-trained | Baseline median |",
                  "|---|---|---|---|---|---|---|---|---|"]
        stats = {}
        for cond in CONDITIONS:
            b, f = scores("base", base, cond), scores("fault", fault, cond)
            se = float(np.sqrt(sd(b) ** 2 / len(b) + sd(f) ** 2 / len(f)))
            stats[cond] = (b, f, se)
            lines.append(f"| {cond} | {b.mean():.1f} | {f.mean():.1f} | {f.mean() - b.mean():+.1f} | {se:.1f} | "
                         f"{sd(b):.1f} | {sd(f):.1f} | {f.min():.1f} | {np.median(b):.1f} |")
        lines += ["", "Every fault-trained policy:", "",
                  "| Condition | " + " | ".join(f"s{k}" for k in fault) + " |", "|---|" + "---|" * len(fault)]
        for cond in CONDITIONS:
            lines.append(f"| {cond} | " + " | ".join(f"{v:.1f}" for v in stats[cond][1]) + " |")

        clean_b = stats[CLEAN][0].mean()

        def closes(cond: str, share: float) -> tuple[bool, float, float]:
            b, f, _ = stats[cond]
            bar = b.mean() + share * (clean_b - b.mean())
            return bool(f.mean() >= bar), float(f.mean()), float(bar)

        f1 = [closes(LEFT, 0.5), closes(CENTRE, 0.5)]
        f2 = [bool(stats[c][1].min() > np.median(stats[c][0])) for c in (LEFT, CENTRE)]
        d15 = float(stats[CLEAN][1].mean() - clean_b)
        b80, f80, se80 = stats[DENSE]
        d80 = float(f80.mean() - b80.mean())
        f4 = "Held" if d80 < -se80 else ("Wrong" if d80 > se80 else "Not resolved")
        f5 = closes(FROZEN, 1 / 3)
        bb, fb, seb = stats[BLOCKED]
        dblk = float(fb.mean() - bb.mean())
        ratio = sd(f80) / sd(b80) if sd(b80) > 0 else float("nan")
        card += [
            f"| F1: fault training closes at least half of the baseline's shortfall under each trained fault | "
            f"{verdict(all(x[0] for x in f1))} | left half {f1[0][1]:.1f} against a bar of {f1[0][2]:.1f}, "
            f"centre {f1[1][1]:.1f} against {f1[1][2]:.1f} |",
            f"| F2: the worst fault-trained policy beats the baseline median under each trained fault | "
            f"{verdict(all(f2))} | left half {stats[LEFT][1].min():.1f} against {np.median(stats[LEFT][0]):.1f}, "
            f"centre {stats[CENTRE][1].min():.1f} against {np.median(stats[CENTRE][0]):.1f} |",
            f"| F3: no cost inside the training range: within 1.5 points of the baseline at 0.15 | "
            f"{verdict(abs(d15) <= 1.5)} | {d15:+.1f} |",
            f"| F4: a cost in dense forest: fault-trained mean at 0.80 below the baseline by more than one standard error | "
            f"{f4} | {d80:+.1f}, standard error {se80:.1f} |",
            f"| F5: helps with a fault of a different kind on the same beams (frozen): closes at least a third of the shortfall | "
            f"{verdict(f5[0])} | {f5[1]:.1f} against a bar of {f5[2]:.1f} |",
            f"| F6: does not help with a fault unlike anything trained (blocked): no gain beyond one standard error | "
            f"{verdict(dblk <= seb)} | {dblk:+.1f}, standard error {seb:.1f} |",
            f"| F7: the dense-forest lottery remains: fault-trained spread at 0.80 at least half the baseline's | "
            f"{verdict(ratio >= 0.5)} | sd {sd(f80):.1f} against {sd(b80):.1f}, ratio {ratio:.2f} |",
        ]

    # ------------------------------------------------------------------ arm L
    if longs:
        lines += ["", "## Arm L: the same ten policies, trained on", "",
                  "Success at density 0.80 for each policy at its original length, at twice and at three times.", "",
                  "| Policy | " + " | ".join(f"s{k}" for k in longs) + " | Mean | Spread (sd) |",
                  "|---|" + "---|" * (len(longs) + 2)]
        at = {name: scores(prefix, longs, DENSE) for name, prefix in (("1x", "base"), ("2x", "long2"), ("3x", "long3"))}
        for name, v in at.items():
            lines.append(f"| {name} | " + " | ".join(f"{x:.1f}" for x in v) + f" | {v.mean():.1f} | {sd(v):.1f} |")
        change = at["3x"] - at["1x"]
        lines.append("| change, 1x to 3x | " + " | ".join(f"{x:+.1f}" for x in change) + f" | {change.mean():+.1f} | |")

        lines += ["", "| Condition | Mean at 1x | Mean at 2x | Mean at 3x | Spread at 1x | Spread at 2x | Spread at 3x |",
                  "|---|---|---|---|---|---|---|"]
        for cond in CONDITIONS:
            v = [scores(p, longs, cond) for p in ("base", "long2", "long3")]
            lines.append(f"| {cond} | " + " | ".join(f"{x.mean():.1f}" for x in v) + " | " + " | ".join(f"{sd(x):.1f}" for x in v) + " |")

        s1, s3 = sd(at["1x"]), sd(at["3x"])
        ratio = s3 / s1 if s1 > 0 else float("nan")
        shift = float(at["3x"].mean() - at["1x"].mean())
        movers = int((np.abs(change) > 10).sum())
        rho = spearman(at["1x"], at["3x"])
        lowest = min(float(scores(p, longs, CLEAN).min()) for p in ("base", "long2", "long3"))
        supported = bool(ratio <= 0.5 and shift >= 0.5 * s1)
        card += [
            f"| L1: more training does not close the spread: sd at 0.80 at 3x is at least 0.6 of the sd at 1x | "
            f"{verdict(ratio >= 0.6)} | {s3:.1f} against {s1:.1f}, ratio {ratio:.2f} |",
            f"| L2: the mean at 0.80 moves by less than half the 1x spread | {verdict(abs(shift) < 0.5 * s1)} | "
            f"{shift:+.1f} against a bar of {0.5 * s1:.1f} |",
            f"| L3: single policies drift: at least 3 of {len(longs)} change by more than 10 points at 0.80 | "
            f"{verdict(movers >= 3)} | {movers} of {len(longs)} |",
            f"| L4: the ranking partly survives: rank correlation between 1x and 3x at 0.80 of at least +0.40 | "
            f"{verdict((not np.isnan(rho)) and rho >= 0.4)} | {'undefined' if np.isnan(rho) else f'{rho:+.2f}'} |",
            f"| L5: nothing changes in range: every snapshot at least 97% at 0.15 | {verdict(lowest >= 97)} | lowest {lowest:.1f} |",
        ]
        lines += ["", f"Under-training explains the lottery at this scale only if the spread at 3x is at most half the "
                  f"spread at 1x and the mean rises by at least half the 1x spread: {'yes' if supported else 'no'}."]

    if card:
        lines += ["", "## Scorecard against docs/prereg_m9.md", "", "| Prediction | Verdict | Measured |", "|---|---|---|"] + card

    text = "\n".join(lines) + "\n"
    dirs["results"].mkdir(parents=True, exist_ok=True)
    (dirs["results"] / "summary.md").write_text(text)
    print(text)
    print(f"saved {(dirs['results'] / 'summary.md').relative_to(ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fault-seeds", type=int, nargs="*", default=list(range(20, 30)))
    parser.add_argument("--long-seeds", type=int, nargs="*", default=list(range(10, 20)))
    parser.add_argument("--census-seeds", type=int, nargs="*", default=list(range(10)))
    parser.add_argument("--steps", type=int, default=2_600_000, help="steps per training run or stage")
    parser.add_argument("--envs", type=int, default=4, help="parallel environments in training")
    parser.add_argument("--episodes", type=int, default=200, help="forests per cell")
    parser.add_argument("--first-seed", type=int, default=FRESH_FORESTS, help="first evaluation forest")
    parser.add_argument("--workers", type=int, default=3, help="processes used for evaluation")
    parser.add_argument("--analyze", action="store_true", help="only rebuild the summary")
    parser.add_argument("--tag", default="", help="write to separate folders, for trial runs of the script")
    args = parser.parse_args()
    dirs = folders(args.tag)

    if not args.analyze:
        start = time.time()
        train_all(args, dirs)
        evaluate_all(args, dirs)
        print(f"total time {(time.time() - start) / 3600:.2f} hours", flush=True)
    analyze(dirs)


if __name__ == "__main__":
    main()
