"""Selection test: can a cheap check just outside the training range pick the policies
that hold up far outside it?

    python scripts/selection.py              # train ten new seeds, fly them, summarise
    python scripts/selection.py --analyze    # only rebuild the summary from saved results

Ten policies that no earlier milestone has seen (seeds 10 to 19, the unchanged recipe)
are each flown on two separate sets of forests:

    selection forests   seeds from 3,000,000   density 0.15, 0.30 and 0.50
    test forests        seeds from 4,000,000   density 0.80 and the two sensor faults

The rule fixed in docs/prereg_m8.md picks one policy from its selection score at density
0.50. The question is how that pick, and the ranking behind it, does on the test forests.

Resumable like the census: a trained seed is not retrained and a saved cell is not flown
again, so it can be stopped with Ctrl-C and started again.

Outputs:
    policies/selection/seed_K.zip        the trained policies and their training logs
    results/selection/results.jsonl      one line per (policy, cell), per-forest outcomes
    results/selection/summary.md         the tables and the scorecard

On macOS:
    caffeinate -i nice -n 10 python scripts/selection.py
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

import census  # noqa: E402

SELECTION_FORESTS = 3_000_000
TEST_FORESTS = 4_000_000

# name -> (environment settings, first forest seed)
CELLS = {
    "select 0.15 (in training range)": ({"density": 0.15}, SELECTION_FORESTS),
    "select 0.30": ({"density": 0.30}, SELECTION_FORESTS),
    "select 0.50": ({"density": 0.50}, SELECTION_FORESTS),
    "test 0.80": ({"density": 0.80}, TEST_FORESTS),
    "test left half of fan dead, density 0.15": ({"density": 0.15, "fault": "left_half"}, TEST_FORESTS),
    "test centre 5 beams dead, density 0.15": ({"density": 0.15, "fault": "centre5"}, TEST_FORESTS),
}
SELECTORS = ["select 0.15 (in training range)", "select 0.30", "select 0.50"]
PRIMARY, TIEBREAK, TARGET = "select 0.50", "select 0.30", "test 0.80"
FAULTS = ["test left half of fan dead, density 0.15", "test centre 5 beams dead, density 0.15"]


def folders(tag: str) -> tuple[Path, Path]:
    name = "selection" + (f"_{tag}" if tag else "")
    return ROOT / "policies" / name, ROOT / "results" / name


def fly_cell(policy_zip: str, pilot: str, cell: str, episodes: int) -> dict:
    """One (policy, cell). Runs in a worker process."""
    from forest_flight.env import ForestFlightEnv
    from forest_flight.evaluate import fly_forests
    from forest_flight.policy import load_policy

    settings, first_seed = CELLS[cell]
    records = fly_forests(ForestFlightEnv(**settings), episodes, policy=load_policy(policy_zip), first_seed=first_seed)
    return {
        "pilot": pilot,
        "cell": cell,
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
                cells[(cell["pilot"], cell["cell"])] = cell
    return cells


def evaluate_all(seeds: list[int], episodes: int, workers: int, policies: Path, results: Path) -> None:
    results.mkdir(parents=True, exist_ok=True)
    done = load_results(results)
    pilots = [f"seed_{s}" for s in seeds if (policies / f"seed_{s}.zip").exists()]
    todo = [(p, c) for p in pilots for c in CELLS if (p, c) not in done or done[(p, c)]["episodes"] != episodes]
    if not todo:
        print("evaluation: nothing left to fly", flush=True)
        return
    print(f"evaluation: {len(todo)} cells of {episodes} forests on {workers} workers", flush=True)
    start = time.time()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(fly_cell, str(policies / f"{p}.zip"), p, c, episodes): (p, c) for p, c in todo}
        for i, future in enumerate(as_completed(futures), 1):
            cell = future.result()
            with (results / "results.jsonl").open("a") as out:
                out.write(json.dumps(cell) + "\n")
            print(f"  [{i}/{len(todo)}] {cell['pilot']:<8} {cell['cell']:<42} {100 * np.mean(cell['success']):5.1f}%  "
                  f"({(time.time() - start) / 60:.1f} min)", flush=True)


def verdict(ok: bool) -> str:
    return "Held" if ok else "Wrong"


def analyze(results: Path, policies: Path) -> None:
    from forest_flight.stats import permutation_pvalue, pick_best, place, spearman

    cells = load_results(results)
    seeds = sorted({p for p, _ in cells}, key=lambda name: int(name.split("_")[1]))
    seeds = [s for s in seeds if all((s, c) in cells for c in CELLS)]
    if len(seeds) < 3:
        print("not enough complete seeds yet")
        return
    n = len(seeds)
    score = {c: np.array([100 * float(np.mean(cells[(s, c)]["success"])) for s in seeds]) for c in CELLS}
    short = [s.replace("seed_", "s") for s in seeds]

    lines = ["# Selection test results", "",
             f"{n} new policies. Selection forests start at seed {SELECTION_FORESTS:,}, test forests at "
             f"{TEST_FORESTS:,}. Success rate in percent, {cells[(seeds[0], TARGET)]['episodes']} forests per cell.", "",
             "## Every policy, every cell", "", "| Cell | " + " | ".join(short) + " |", "|---|" + "---|" * n]
    for c in CELLS:
        lines.append(f"| {c} | " + " | ".join(f"{v:.1f}" for v in score[c]) + " |")
    logs = []
    for s in seeds:
        log = policies / f"{s}.train.log"
        progress = [l for l in log.read_text().splitlines() if "success" in l] if log.exists() else []
        logs.append(progress[-1].split("success")[1].split("%")[0].strip() if progress else "-")
    lines.append("| last training log line, success % | " + " | ".join(logs) + " |")

    target = score[TARGET]
    median, best = float(np.median(target)), float(target.max())
    lines += ["", "## The pick", "",
              "Each rule looks only at the selection score at one density and takes the highest. The pre-registered "
              "rule breaks a tie by the higher score at 0.30, then by the lowest seed number. For the other two rules "
              "a tie is left as a tie, and the figure shown is the average over the tied policies.", "",
              "| Selection rule | Policies at the top score | Success at 0.80 | Place among "
              f"the {n} at 0.80 | Above the median ({median:.1f}) | Below the best ({best:.1f}) |",
              "|---|---|---|---|---|---|"]
    i = pick_best(score[PRIMARY], score[TIEBREAK])
    picked = {}
    for rule in SELECTORS:
        tied = [k for k in range(n) if score[rule][k] == score[rule].max()]
        if rule == PRIMARY:
            value, who, where = float(target[i]), short[i] + (f" (tie-break among {len(tied)})" if len(tied) > 1 else ""), str(place(target, i))
        else:
            value = float(target[tied].mean())
            who = ", ".join(short[k] for k in tied)
            where = str(place(target, tied[0])) if len(tied) == 1 else "-"
        picked[rule] = value
        lines.append(f"| {rule}{' (the pre-registered rule)' if rule == PRIMARY else ''} | {who} | {value:.1f} | "
                     f"{where} | {value - median:+.1f} | {best - value:.1f} |")

    order = sorted(range(n), key=lambda i: (score[PRIMARY][i], score[TIEBREAK][i], -i), reverse=True)
    top, rest = order[:3], order[3:]
    top_at_test = sorted(range(n), key=lambda i: (target[i], -i), reverse=True)[:3]
    gap = float(target[top].mean() - target[rest].mean())
    lines += ["", f"Top three by the pre-registered rule: {', '.join(short[i] for i in top)}. Their mean at 0.80 is "
              f"{target[top].mean():.1f} against {target[rest].mean():.1f} for the other {len(rest)}, a gap of {gap:+.1f}. "
              f"{len(set(top) & set(top_at_test))} of them are among the best three at 0.80 "
              f"({', '.join(short[i] for i in top_at_test)})."]

    lines += ["", "## Does the selection score rank the policies?", "",
              "Rank correlation across policies, with the chance that a shuffled pairing does at least as well.", "",
              "| Selection score | Against | Rank correlation | Chance by luck | Range of the selection score |",
              "|---|---|---|---|---|"]
    rho = {}
    for rule in SELECTORS:
        for against in [TARGET] + FAULTS:
            r = spearman(score[rule], score[against])
            rho[(rule, against)] = r
            if against == TARGET or rule == PRIMARY:
                p = permutation_pvalue(score[rule], score[against])
                shown = "undefined (no variation)" if np.isnan(r) else f"{r:+.2f}"
                lines.append(f"| {rule} | {against} | {shown} | {'-' if np.isnan(p) else f'{p:.3f}'} | "
                             f"{score[rule].max() - score[rule].min():.1f} |")

    lines += ["", "## Spread across the new policies", "", "| Cell | Min | Median | Max | Range |", "|---|---|---|---|---|"]
    for c in CELLS:
        v = score[c]
        lines.append(f"| {c} | {v.min():.1f} | {np.median(v):.1f} | {v.max():.1f} | {v.max() - v.min():.1f} |")

    def shown(r):
        return "undefined" if np.isnan(r) else f"{r:+.2f}"

    def known(r):  # an undefined correlation ranks nothing
        return -1.0 if np.isnan(r) else r

    r50, r30, r15 = rho[(PRIMARY, TARGET)], rho[("select 0.30", TARGET)], rho[(SELECTORS[0], TARGET)]
    fault_rhos = [rho[(PRIMARY, f)] for f in FAULTS]
    spread15 = float(score[SELECTORS[0]].max() - score[SELECTORS[0]].min())
    spread80 = float(target.max() - target.min())
    lines += ["", "## Scorecard against docs/prereg_m8.md", "", "| Prediction | Verdict | Measured |", "|---|---|---|",
              f"| P1: the pick is among the best three at 0.80 and at least 8 points above the median | "
              f"{verdict(place(target, i) <= 3 and target[i] - median >= 8)} | place {place(target, i)}, {target[i] - median:+.1f} |",
              f"| P2: the top three by selection beat the rest by at least 10 points at 0.80 | {verdict(gap >= 10)} | {gap:+.1f} |",
              f"| P3: rank correlation of the 0.50 selection score with 0.80 is at least +0.60 | {verdict(known(r50) >= 0.6)} | {shown(r50)} |",
              f"| P4: the in-range score cannot select: spread of 4 points or less, and a correlation at least 0.20 "
              f"below the 0.50 score's | {verdict(spread15 <= 4 and known(r15) <= known(r50) - 0.2)} | spread {spread15:.1f}, "
              f"{shown(r15)} against {shown(r50)} |",
              f"| P5: the 0.50 score ranks better than the 0.30 score, and its pick does at least as well | "
              f"{verdict(known(r50) > known(r30) and picked[PRIMARY] >= picked['select 0.30'])} | {shown(r50)} against {shown(r30)}, "
              f"picks {picked[PRIMARY]:.1f} against {picked['select 0.30']:.1f} |",
              f"| P6: the selection score says nothing about sensor faults: both correlations below +0.50 | "
              f"{verdict(all(known(r) < 0.5 for r in fault_rhos))} | {shown(fault_rhos[0])} and {shown(fault_rhos[1])} |",
              f"| P7: the lottery repeats: range at 0.80 of at least 25 points, median between 60 and 78 | "
              f"{verdict(spread80 >= 25 and 60 <= median <= 78)} | range {spread80:.1f}, median {median:.1f} |",
              "", f"Supported only if P1, P2 and P3 all hold: {'yes' if (place(target, i) <= 3 and target[i] - median >= 8 and gap >= 10 and known(r50) >= 0.6) else 'no'}."]

    text = "\n".join(lines) + "\n"
    results.mkdir(parents=True, exist_ok=True)
    (results / "summary.md").write_text(text)
    print(text)
    print(f"saved {(results / 'summary.md').relative_to(ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, nargs="+", default=list(range(10, 20)))
    parser.add_argument("--steps", type=int, default=2_600_000)
    parser.add_argument("--envs", type=int, default=4, help="parallel environments in training")
    parser.add_argument("--episodes", type=int, default=200, help="forests per cell")
    parser.add_argument("--workers", type=int, default=3, help="processes used for evaluation")
    parser.add_argument("--analyze", action="store_true", help="only rebuild the summary")
    parser.add_argument("--tag", default="", help="write to separate folders, for trial runs of the script")
    args = parser.parse_args()
    policies, results = folders(args.tag)

    if not args.analyze:
        start = time.time()
        for seed in args.seeds:
            census.train_seed(seed, args.steps, args.envs, policies=policies, run=policies.name)
        evaluate_all(args.seeds, args.episodes, args.workers, policies, results)
        print(f"total time {(time.time() - start) / 3600:.2f} hours", flush=True)
    analyze(results, policies)


if __name__ == "__main__":
    main()
