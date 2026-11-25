"""Fault validation: does choosing a snapshot with a validation set of sensor faults give
a policy that copes better with sensor faults?

    python scripts/fault_validation.py              # fly every snapshot, summarise
    python scripts/fault_validation.py --analyze    # only rebuild the summary

No training. The 100 snapshots saved by scripts/checkpoints.py (ten runs, ten snapshots
each) are flown under sensor faults on two new sets of forests:

    validation forests   seeds from 8,000,000   left half dead, centre 5 dead, left 5 blocked
    test forests         seeds from 9,000,000   those three, plus two faults that are never
                                                validated on: centre 5 frozen, right half dead

Each rule keeps, for each run, the snapshot that does best on some validation score. The
rules, the comparisons and the bars are fixed in docs/prereg_m11.md. Scores from
milestone 10 (validation at density 0.50, test at density 0.80) are read from
results/checkpoints/ and not flown again.

Resumable: a saved cell is not flown again.

Outputs:
    results/fault_validation/results.jsonl   one line per (snapshot, cell)
    results/fault_validation/summary.md      tables and the scorecard

On macOS, with the lid open and the charger in:
    caffeinate -i nice -n 10 python scripts/fault_validation.py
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

VALIDATION_FORESTS = 8_000_000
TEST_FORESTS = 9_000_000

FAULTS = {"left half dead": "left_half", "centre 5 dead": "centre5", "left 5 blocked": "blocked_left5",
          "centre 5 frozen": "frozen_centre5", "right half dead": "right_half"}
VALIDATED = ["left half dead", "centre 5 dead", "left 5 blocked"]
HELD_OUT = ["centre 5 frozen", "right half dead"]
DENSE = "density 0.80"

# name -> (environment settings, which set of forests)
CELLS = {f"validation {f}": ({"density": 0.15, "fault": FAULTS[f]}, "validation") for f in VALIDATED}
CELLS.update({f"test {f}": ({"density": 0.15, "fault": FAULTS[f]}, "test") for f in VALIDATED + HELD_OUT})


def folders(tag: str) -> tuple[Path, Path, Path]:
    suffix = f"_{tag}" if tag else ""
    return (ROOT / "policies" / f"checkpoints{suffix}", ROOT / "results" / f"checkpoints{suffix}",
            ROOT / "results" / f"fault_validation{suffix}")


def fly_cell(policy_zip: str, pilot: str, cell: str, episodes: int, first_seed: int) -> dict:
    """One (snapshot, cell). Runs in a worker process."""
    from forest_flight.env import ForestFlightEnv
    from forest_flight.evaluate import fly_forests
    from forest_flight.policy import load_policy

    records = fly_forests(ForestFlightEnv(**CELLS[cell][0]), episodes, policy=load_policy(policy_zip), first_seed=first_seed)
    return {
        "pilot": pilot,
        "cell": cell,
        "episodes": episodes,
        "first_seed": first_seed,
        "success": [int(r["success"]) for r in records],
        "crashed": [int(r["crashed"]) for r in records],
        "out_of_bounds": [int(r["out_of_bounds"]) for r in records],
        "timed_out": [int(r["timed_out"]) for r in records],
    }


def evaluate_all(args, policies: Path, results: Path) -> None:
    results.mkdir(parents=True, exist_ok=True)
    first = {"validation": args.validation_seed, "test": args.test_seed}
    done = m10.load_results(results)
    pilots = sorted(p.stem for p in policies.glob("run_*_ck_*.zip"))
    if not pilots:
        print(f"no snapshots found in {policies.relative_to(ROOT)}. Run scripts/checkpoints.py first.", flush=True)
        return
    todo = [(p, c) for p in pilots for c in CELLS
            if (p, c) not in done or done[(p, c)]["episodes"] != args.episodes or done[(p, c)]["first_seed"] != first[CELLS[c][1]]]
    if not todo:
        print("evaluation: nothing left to fly", flush=True)
        return
    print(f"evaluation: {len(todo)} cells of {args.episodes} forests on {args.workers} workers", flush=True)
    start = time.time()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(fly_cell, str(policies / f"{p}.zip"), p, c, args.episodes, first[CELLS[c][1]]): (p, c) for p, c in todo}
        for i, future in enumerate(as_completed(futures), 1):
            cell = future.result()
            with (results / "results.jsonl").open("a") as out:
                out.write(json.dumps(cell) + "\n")
            print(f"  [{i}/{len(todo)}] {cell['pilot']:<18} {cell['cell']:<28} {100 * np.mean(cell['success']):5.1f}%  "
                  f"({(time.time() - start) / 60:.1f} min)", flush=True)


def analyze(m10_results: Path, results: Path) -> None:
    from forest_flight.stats import mean_rank, pick_best, spearman

    cells = m10.load_results(results)
    earlier = m10.load_results(m10_results)
    seeds = sorted({int(p.split("_")[1]) for p, _ in cells})
    n_snap = max((int(p.split("_")[3]) for p, _ in cells), default=0)
    seeds = [s for s in seeds if all((m10.name(s, k), c) in cells for k in range(1, n_snap + 1) for c in CELLS)
             and all((m10.name(s, k), c) in earlier for k in range(1, n_snap + 1) for c in (m10.NEAR, m10.FAR, m10.IN_RANGE))]
    if len(seeds) < 2:
        print("not enough complete runs yet")
        return

    def table(source: dict, cell: str) -> np.ndarray:
        return np.array([[100 * float(np.mean(source[(m10.name(s, k), cell)]["success"])) for k in range(1, n_snap + 1)] for s in seeds])

    val = {f: table(cells, f"validation {f}") for f in VALIDATED}
    test = {f: table(cells, f"test {f}") for f in VALIDATED + HELD_OUT}
    test[DENSE] = table(earlier, m10.FAR)
    near, in_range = table(earlier, m10.NEAR), table(earlier, m10.IN_RANGE)
    runs, order = np.arange(len(seeds)), np.arange(n_snap)
    mature = order + 1 >= m10.MATURE_FROM * n_snap

    rules = {f: val[f] for f in VALIDATED}
    rules["all three faults"] = np.array([mean_rank([val[f][i] for f in VALIDATED]) for i in runs])
    rules["density 0.50"] = near
    rules["all four"] = np.array([mean_rank([near[i]] + [val[f][i] for f in VALIDATED]) for i in runs])
    rules["in range, density 0.15"] = in_range
    picks = {name: np.array([pick_best(score[i], order) for i in runs]) for name, score in rules.items()}
    targets = VALIDATED + HELD_OUT + [DENSE]

    def outcome(rule: str, target: str) -> dict:
        t = test[target]
        last, chosen, best = t[:, -1], t[runs, picks[rule]], t.max(axis=1)
        gain = chosen - last
        room = float(best.mean() - last.mean())
        return {"last": float(last.mean()), "chosen": float(chosen.mean()), "best": float(best.mean()),
                "gain": float(gain.mean()), "se": float(gain.std(ddof=1) / np.sqrt(len(gain))),
                "share": float(gain.mean() / room) if room >= 2 else float("nan"), "room": room}

    grid = {(r, t): outcome(r, t) for r in rules for t in targets}
    n = cells[(m10.name(seeds[0], 1), f"test {VALIDATED[0]}")]["episodes"]

    lines = ["# Fault validation results", "",
             f"{len(seeds)} training runs, {n_snap} snapshots each, {n} forests per cell, faults flown at density 0.15. "
             "Success rate in percent, mean over the runs, on the test forests.", "",
             "## Where each test condition stands", "",
             "| Test condition | Average mature snapshot | Last snapshot | Best possible | Mean span of mature snapshots | "
             "Runs spanning more than 15 points |", "|---|---|---|---|---|---|"]
    span = {}
    for t in targets:
        span[t] = test[t][:, mature].max(axis=1) - test[t][:, mature].min(axis=1)
        lines.append(f"| {t} | {test[t][:, mature].mean():.1f} | {test[t][:, -1].mean():.1f} | {test[t].max(axis=1).mean():.1f} | "
                     f"{span[t].mean():.1f} | {int((span[t] > 15).sum())} of {len(seeds)} |")

    lines += ["", "## Gain over the last snapshot", "",
              "Rows are the validation score a rule chooses by. Columns are the test condition. Each entry is the mean "
              "gain in points with its standard error in brackets.", "",
              "| Chosen by validation on | " + " | ".join(targets) + " |", "|---|" + "---|" * len(targets)]
    for r in rules:
        lines.append(f"| {r} | " + " | ".join(f"{grid[(r, t)]['gain']:+.1f} ({grid[(r, t)]['se']:.1f})" for t in targets) + " |")
    lines += ["", "## Share of the available gain recovered", "",
              "The gain as a percentage of the gap between the last snapshot and the best possible. A dash means "
              "the gap was under 2 points, so there was nothing to recover.", "",
              "| Chosen by validation on | " + " | ".join(targets) + " |", "|---|" + "---|" * len(targets)]
    for r in rules:
        lines.append(f"| {r} | " + " | ".join("-" if np.isnan(grid[(r, t)]["share"]) else f"{100 * grid[(r, t)]['share']:.0f}%"
                                              for t in targets) + " |")

    lines += ["", "## Does validation track test for the same fault?", "",
              "Separate forests. Rank correlation across mature snapshots.", "",
              "| Fault | Pooled over all runs | Mean inside single runs |", "|---|---|---|"]
    track = {}
    for f in VALIDATED:
        pooled = spearman(val[f][:, mature].ravel(), test[f][:, mature].ravel())
        inside = [spearman(val[f][i, mature], test[f][i, mature]) for i in runs]
        inside = [x for x in inside if not np.isnan(x)]
        track[f] = pooled
        lines.append(f"| {f} | {'undefined' if np.isnan(pooled) else f'{pooled:+.2f}'} | "
                     f"{np.mean(inside) if inside else float('nan'):+.2f} |")

    across = [spearman(test[DENSE][i, mature], test["centre 5 dead"][i, mature]) for i in runs]
    across = [x for x in across if not np.isnan(x)]
    unrelated = float(np.mean(across)) if across else float("nan")
    lines += ["", f"Inside single runs, success at density 0.80 and success with the centre 5 beams dead have a mean rank "
              f"correlation of {unrelated:+.2f} across mature snapshots."]

    def verdict(ok: bool) -> str:
        return "Held" if ok else "Wrong"

    def works(f: str) -> bool:
        g = grid[(f, f)]
        return bool(not np.isnan(g["share"]) and g["share"] >= 0.5 and g["gain"] > 2 * g["se"])

    def share(r: str, t: str) -> float:
        return grid[(r, t)]["share"]

    drift = {f: int((span[f] > 15).sum()) for f in ("left half dead", "centre 5 dead")}
    same_ok = [f for f in VALIDATED if works(f)]
    tracked = [f for f in VALIDATED if not np.isnan(track[f]) and track[f] >= 0.6]
    same_share = np.nanmean([share(f, f) for f in VALIDATED])
    cross_share = np.nanmean([share(f, g) for f in VALIDATED for g in VALIDATED if f != g])
    seen_share = np.nanmean([share("all three faults", f) for f in VALIDATED])
    unseen_share = np.nanmean([share("all three faults", f) for f in HELD_OUT])
    density_helps = [f for f in VALIDATED if grid[("density 0.50", f)]["gain"] > grid[("density 0.50", f)]["se"]]
    single = {DENSE: "density 0.50", **{f: f for f in VALIDATED}}
    all_round = [t for t, r in single.items() if grid[("all four", t)]["gain"] >= 0.5 * grid[(r, t)]["gain"] and grid[(r, t)]["gain"] > 0]
    s2 = bool(len(same_ok) >= 2 and "left 5 blocked" in same_ok)
    s4 = bool(cross_share < 0.5 * same_share)
    lines += ["", "## Scorecard against docs/prereg_m11.md", "", "| Prediction | Verdict | Measured |", "|---|---|---|",
              f"| S1: fault tolerance drifts inside a run: mature snapshots span more than 15 points in at least 7 of "
              f"{len(seeds)} runs, for both dead-beam faults | {verdict(all(v >= 0.7 * len(seeds) for v in drift.values()))} | "
              f"left half {drift['left half dead']}, centre {drift['centre 5 dead']} of {len(seeds)} |",
              f"| S2: choosing by a fault works for that fault (half the gap, and more than twice the standard error) for at "
              f"least two of the three, including the blocked beams | {verdict(s2)} | works for: {', '.join(same_ok) or 'none'} |",
              f"| S3: validation tracks test for the same fault, rank correlation at least +0.60, for at least two of the three "
              f"including the blocked beams | {verdict(len(tracked) >= 2 and 'left 5 blocked' in tracked)} | "
              + ", ".join(f"{f} {track[f]:+.2f}" for f in VALIDATED) + " |",
              f"| S4: choosing by one fault helps another less than half as much as it helps its own | {verdict(s4)} | "
              f"own fault {100 * same_share:.0f}% of the gap, other faults {100 * cross_share:.0f}% |",
              f"| S5: the three-fault rule recovers a smaller share on the two faults it never validated on | "
              f"{verdict(bool(unseen_share < seen_share))} | validated {100 * seen_share:.0f}%, never validated {100 * unseen_share:.0f}% |",
              f"| S6: choosing by density does not help any of the three faults by more than one standard error | "
              f"{verdict(not density_helps)} | helps: {', '.join(density_helps) or 'none'} |",
              f"| S7: one rule for everything keeps at least half of each single-purpose gain, on at least three of four targets | "
              f"{verdict(len(all_round) >= 3)} | keeps half on: {', '.join(all_round) or 'none'} |",
              f"| S8: dense-forest skill and centre-fault tolerance are unrelated inside a run, correlation between -0.30 and +0.30 | "
              f"{verdict(bool(-0.3 <= unrelated <= 0.3))} | {unrelated:+.2f} |",
              "", f"A fault validation set works for the fault it contains (S2): {'yes' if s2 else 'no'}. "
              f"It protects mainly against what it resembles (S4): {'yes' if s4 else 'no'}."]

    text = "\n".join(lines) + "\n"
    results.mkdir(parents=True, exist_ok=True)
    (results / "summary.md").write_text(text)
    print(text)
    print(f"saved {(results / 'summary.md').relative_to(ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--episodes", type=int, default=200, help="forests per cell")
    parser.add_argument("--validation-seed", type=int, default=VALIDATION_FORESTS)
    parser.add_argument("--test-seed", type=int, default=TEST_FORESTS)
    parser.add_argument("--workers", type=int, default=3, help="processes used for evaluation")
    parser.add_argument("--analyze", action="store_true", help="only rebuild the summary")
    parser.add_argument("--tag", default="", help="read and write separate folders, for trial runs of the script")
    args = parser.parse_args()
    policies, m10_results, results = folders(args.tag)

    if not args.analyze:
        start = time.time()
        evaluate_all(args, policies, results)
        print(f"total time {(time.time() - start) / 3600:.2f} hours", flush=True)
    analyze(m10_results, results)


if __name__ == "__main__":
    main()
