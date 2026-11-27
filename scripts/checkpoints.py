"""Checkpoint selection: does choosing a snapshot by a test just outside the training
range give a better policy far outside it than keeping the last snapshot?

    python scripts/checkpoints.py              # train, fly every snapshot, summarise
    python scripts/checkpoints.py --analyze    # only rebuild the summary from saved results

Ten training runs with seeds spaced so that no two runs share training forests. Each run
is trained without interruption for twice the usual length and saves ten snapshots on
the way. Every snapshot then flies two separate sets of forests:

    validation forests   seeds from 6,000,000   density 0.50, and density 0.15
    test forests         seeds from 7,000,000   density 0.80, and the blocked-beam fault

The rule fixed in docs/prereg_m10.md keeps, for each run, the snapshot with the highest
validation score at density 0.50. Nothing from the test forests enters the choice.

Resumable: a finished run is not retrained and a saved cell is not flown again.

Outputs:
    policies/checkpoints/run_S_ck_K.zip   snapshot K of the run with seed S
    results/checkpoints/results.jsonl     one line per (snapshot, cell)
    results/checkpoints/summary.md        tables and the scorecard

On macOS, with the lid open and the charger in:
    caffeinate -i nice -n 10 python scripts/checkpoints.py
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

VALIDATION_FORESTS = 6_000_000
TEST_FORESTS = 7_000_000

# name -> (environment settings, which set of forests)
CELLS = {
    "validation 0.15 (in training range)": ({"density": 0.15}, "validation"),
    "validation 0.50": ({"density": 0.50}, "validation"),
    "test 0.80": ({"density": 0.80}, "test"),
    "test left 5 beams blocked": ({"density": 0.15, "fault": "blocked_left5"}, "test"),
}
IN_RANGE, NEAR, FAR, BLOCKED = list(CELLS)
MATURE_FROM = 0.4  # a snapshot counts as mature from this fraction of the training onward


def folders(tag: str) -> tuple[Path, Path, Path]:
    suffix = f"_{tag}" if tag else ""
    return ROOT / "policies" / f"checkpoints{suffix}", ROOT / "results" / f"checkpoints{suffix}", ROOT / "runs" / f"checkpoints{suffix}"


def only_one_copy(runs: Path):
    """Refuse to start if another copy of the experiment is already working in this folder.

    Two copies restart each other's unfinished training runs and save snapshots under the
    same names. The lock is held for as long as the returned file stays open, and the
    system releases it if the process dies, so nothing has to be cleaned up by hand.
    """
    import fcntl

    runs.mkdir(parents=True, exist_ok=True)
    handle = (runs / "running.lock").open("w")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        raise SystemExit(f"another copy of this experiment is already running in {runs}. Let it finish, or stop it first.") from None
    return handle


def name(seed: int, k: int) -> str:
    return f"run_{seed}_ck_{k}"


def train_run(seed: int, args, policies: Path, runs: Path, extra: tuple[str, ...] = ()) -> None:
    if all((policies / f"{name(seed, k)}.zip").exists() for k in range(1, args.snapshots + 1)):
        print(f"run {seed}: already trained, skipping", flush=True)
        return
    every = args.steps // args.snapshots
    work = runs / f"run_{seed}"
    if work.exists():
        shutil.rmtree(work)  # a half-finished run is started again from nothing
    work.mkdir(parents=True)
    log = work / "train.log"
    print(f"run {seed}: training {args.steps:,} steps, a snapshot every {every:,}", flush=True)
    start = time.time()
    with log.open("w") as out:
        subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "train.py"), "--density", "0.0", "0.2", "--steps", str(args.steps),
             "--envs", str(args.envs), "--seed", str(seed), "--out", str(work), "--checkpoint-every", str(every), *extra],
            check=True, stdout=out, stderr=subprocess.STDOUT, cwd=ROOT,
        )
    policies.mkdir(parents=True, exist_ok=True)
    for k in range(1, args.snapshots + 1):
        shutil.copy(work / "checkpoints" / f"ckpt_{k * every}_steps.zip", policies / f"{name(seed, k)}.zip")
    shutil.copy(log, policies / f"run_{seed}.train.log")
    progress = [line.strip() for line in log.read_text().splitlines() if "success" in line]
    last = progress[-1] if progress else "(run too short for a progress line)"
    print(f"run {seed}: done in {(time.time() - start) / 60:.1f} min. Last log line: {last}", flush=True)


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


def load_results(results: Path) -> dict[tuple[str, str], dict]:
    cells = {}
    path = results / "results.jsonl"
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip():
                cell = json.loads(line)
                cells[(cell["pilot"], cell["cell"])] = cell
    return cells


def evaluate_all(args, policies: Path, results: Path) -> None:
    results.mkdir(parents=True, exist_ok=True)
    first = {"validation": args.validation_seed, "test": args.test_seed}
    done = load_results(results)
    pilots = [name(s, k) for s in args.seeds for k in range(1, args.snapshots + 1) if (policies / f"{name(s, k)}.zip").exists()]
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
            print(f"  [{i}/{len(todo)}] {cell['pilot']:<18} {cell['cell']:<36} {100 * np.mean(cell['success']):5.1f}%  "
                  f"({(time.time() - start) / 60:.1f} min)", flush=True)


def analyze(policies: Path, results: Path) -> None:
    from forest_flight.stats import permutation_pvalue, pick_best, spearman

    cells = load_results(results)
    runs: dict[int, list[int]] = {}
    for pilot, _ in cells:
        _, seed, _, k = pilot.split("_")
        runs.setdefault(int(seed), [])
        if int(k) not in runs[int(seed)]:
            runs[int(seed)].append(int(k))
    seeds = sorted(runs)
    n_snap = max(max(ks) for ks in runs.values()) if runs else 0
    seeds = [s for s in seeds if all((name(s, k), c) in cells for k in range(1, n_snap + 1) for c in CELLS)]
    if len(seeds) < 2:
        print("not enough complete runs yet")
        return
    score = {c: np.array([[100 * float(np.mean(cells[(name(s, k), c)]["success"])) for k in range(1, n_snap + 1)] for s in seeds])
             for c in CELLS}  # runs x snapshots
    mature = np.arange(n_snap) + 1 >= MATURE_FROM * n_snap
    far, near, inside, blocked = score[FAR], score[NEAR], score[IN_RANGE], score[BLOCKED]
    order = np.arange(n_snap)  # a tie goes to the later snapshot
    n = cells[(name(seeds[0], 1), FAR)]["episodes"]

    lines = ["# Checkpoint selection results", "",
             f"{len(seeds)} training runs, {n_snap} snapshots each, {n} forests per cell. Success rate in percent. "
             f"Snapshots from number {int(np.argmax(mature)) + 1} on count as mature.", "",
             "## Far outside the range: test forests at density 0.80", "",
             "| Run | " + " | ".join(f"ck {k}" for k in range(1, n_snap + 1)) + " |", "|---|" + "---|" * n_snap]
    for s, row in zip(seeds, far):
        lines.append(f"| {s} | " + " | ".join(f"{v:.1f}" for v in row) + " |")
    lines += ["", "## Just outside the range: validation forests at density 0.50", "",
              "| Run | " + " | ".join(f"ck {k}" for k in range(1, n_snap + 1)) + " |", "|---|" + "---|" * n_snap]
    for s, row in zip(seeds, near):
        lines.append(f"| {s} | " + " | ".join(f"{v:.1f}" for v in row) + " |")

    pick_near = np.array([pick_best(near[i], order) for i in range(len(seeds))])
    pick_in = np.array([pick_best(inside[i], order) for i in range(len(seeds))])
    rows = np.arange(len(seeds))
    last, chosen, chosen_in = far[:, -1], far[rows, pick_near], far[rows, pick_in]
    oracle = far.max(axis=1)
    typical = far[:, mature].mean(axis=1)
    lines += ["", "## What each rule gets, run by run", "",
              "Success at density 0.80 on the test forests for the snapshot each rule keeps.", "",
              "| Run | Last snapshot | Best by validation at 0.50 (snapshot) | Best by in-range validation (snapshot) | "
              "Average mature snapshot | Best possible | Spread of mature snapshots (max minus min) |",
              "|---|---|---|---|---|---|---|"]
    span = far[:, mature].max(axis=1) - far[:, mature].min(axis=1)
    for i, s in enumerate(seeds):
        lines.append(f"| {s} | {last[i]:.1f} | {chosen[i]:.1f} (ck {pick_near[i] + 1}) | {chosen_in[i]:.1f} (ck {pick_in[i] + 1}) | "
                     f"{typical[i]:.1f} | {oracle[i]:.1f} | {span[i]:.1f} |")
    lines.append(f"| **Mean** | {last.mean():.1f} | {chosen.mean():.1f} | {chosen_in.mean():.1f} | {typical.mean():.1f} | "
                 f"{oracle.mean():.1f} | {span.mean():.1f} |")
    lines.append(f"| **Spread across runs (sd)** | {last.std(ddof=1):.1f} | {chosen.std(ddof=1):.1f} | {chosen_in.std(ddof=1):.1f} | "
                 f"{typical.std(ddof=1):.1f} | {oracle.std(ddof=1):.1f} | |")

    gain = chosen - last
    se_gain = float(gain.std(ddof=1) / np.sqrt(len(gain)))
    room = float(oracle.mean() - last.mean())
    share = float(gain.mean() / room) if room > 0 else float("nan")
    gain_in = chosen_in - last
    share_in = float(gain_in.mean() / room) if room > 0 else float("nan")
    lines += ["", f"Keeping the best snapshot by validation at 0.50 changes the mean by {gain.mean():+.1f} points against keeping "
              f"the last one (standard error {se_gain:.1f}), which is {100 * share:.0f}% of the gap to the best possible "
              f"({room:.1f} points). It was better in {int((gain > 0).sum())} runs, worse in {int((gain < 0).sum())} and the same "
              f"in {int((gain == 0).sum())}."]

    # do the two scores move together?
    pooled_near, pooled_far = near[:, mature].ravel(), far[:, mature].ravel()
    rho_pooled = spearman(pooled_near, pooled_far)
    within = [spearman(near[i, mature], far[i, mature]) for i in range(len(seeds))]
    within = [r for r in within if not np.isnan(r)]
    rho_in = spearman(inside[:, mature].ravel(), pooled_far)
    p_pooled = permutation_pvalue(pooled_near, pooled_far, trials=5000)
    chance = "undefined" if np.isnan(p_pooled) else ("under 0.001" if p_pooled < 0.001 else f"{p_pooled:.3f}")
    lines += ["", "## Do the near-range and far-range scores move together?", "",
              "Separate forests for the two scores. Mature snapshots only.", "",
              f"- Across all {len(pooled_far)} mature snapshots: rank correlation {rho_pooled:+.2f} "
              f"(shuffled-pairing chance {chance}).",
              f"- Inside single runs: mean rank correlation {np.mean(within):+.2f} over {len(within)} runs "
              f"(lowest {min(within):+.2f}, highest {max(within):+.2f})." if within else "- Inside single runs: undefined.",
              f"- In-range validation score against the far-range score, all mature snapshots: "
              f"{'undefined' if np.isnan(rho_in) else f'{rho_in:+.2f}'}."]

    flat_near, flat_far = near.ravel(), far.ravel()
    top = pick_best(flat_near, np.tile(order, len(seeds)))
    mature_flat = np.tile(mature, len(seeds))
    cutoff = float(np.percentile(flat_far[mature_flat], 80))
    lines += ["", f"The one snapshot with the highest validation score of all ({flat_near[top]:.1f}, run {seeds[top // n_snap]} "
              f"ck {top % n_snap + 1}) scored {flat_far[top]:.1f} at density 0.80. The 80th percentile of mature snapshots is {cutoff:.1f}."]

    b_last, b_chosen = blocked[:, -1], blocked[rows, pick_near]
    b_gain = b_chosen - b_last
    b_se = float(b_gain.std(ddof=1) / np.sqrt(len(b_gain)))
    lines += ["", "## An unrelated condition: left 5 beams blocked", "",
              f"Last snapshot {b_last.mean():.1f}, snapshot chosen by validation at 0.50 {b_chosen.mean():.1f}, "
              f"difference {b_gain.mean():+.1f} (standard error {b_se:.1f})."]

    def verdict(ok: bool) -> str:
        return "Held" if ok else "Wrong"

    drifting = int((span > 15).sum())
    sd_ratio = float(chosen.std(ddof=1) / last.std(ddof=1)) if last.std(ddof=1) > 0 else float("nan")
    c2, c3 = bool(room > 0 and share >= 0.5), bool(gain.mean() > 2 * se_gain)
    lines += ["", "## Scorecard against docs/prereg_m10.md", "", "| Prediction | Verdict | Measured |", "|---|---|---|",
              f"| C1: far-range skill drifts inside a run: mature snapshots span more than 15 points in at least 7 of {len(seeds)} runs | "
              f"{verdict(drifting >= 0.7 * len(seeds))} | {drifting} of {len(seeds)}, mean span {span.mean():.1f} |",
              f"| C2: the chosen snapshot recovers at least half of the gap between the last snapshot and the best possible | "
              f"{verdict(c2)} | {gain.mean():+.1f} of {room:.1f} points, {100 * share:.0f}% |",
              f"| C3: the gain over the last snapshot is more than twice its standard error | {verdict(c3)} | "
              f"{gain.mean():+.1f}, standard error {se_gain:.1f} |",
              f"| C4: choosing by in-range validation recovers less than a quarter of the gap | "
              f"{verdict(room > 0 and share_in < 0.25)} | {gain_in.mean():+.1f} points, {100 * share_in:.0f}% |",
              f"| C5: selection narrows the spread across runs to at most 0.7 of the last-snapshot spread | "
              f"{verdict(sd_ratio <= 0.7)} | {chosen.std(ddof=1):.1f} against {last.std(ddof=1):.1f}, ratio {sd_ratio:.2f} |",
              f"| C6: near-range and far-range scores move together on separate forests: at least +0.60 pooled and +0.40 inside runs | "
              f"{verdict(rho_pooled >= 0.6 and bool(within) and np.mean(within) >= 0.4)} | {rho_pooled:+.2f} pooled, "
              f"{np.mean(within) if within else float('nan'):+.2f} inside runs |",
              f"| C7: no gain on the unrelated fault beyond one standard error | {verdict(b_gain.mean() <= b_se)} | "
              f"{b_gain.mean():+.1f}, standard error {b_se:.1f} |",
              f"| C8: the single best snapshot by validation is above the 80th percentile at 0.80 | "
              f"{verdict(flat_far[top] > cutoff)} | {flat_far[top]:.1f} against {cutoff:.1f} |",
              "", f"Supported only if C2 and C3 both hold: {'yes' if c2 and c3 else 'no'}."]

    text = "\n".join(lines) + "\n"
    results.mkdir(parents=True, exist_ok=True)
    (results / "summary.md").write_text(text)
    print(text)
    print(f"saved {(results / 'summary.md').relative_to(ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, nargs="+", default=[1000 + 100 * i for i in range(10)],
                        help="training seeds, at least 4 apart so that no two runs share training forests")
    parser.add_argument("--steps", type=int, default=5_200_000)
    parser.add_argument("--snapshots", type=int, default=10)
    parser.add_argument("--envs", type=int, default=4, help="parallel environments in training")
    parser.add_argument("--episodes", type=int, default=200, help="forests per cell")
    parser.add_argument("--validation-seed", type=int, default=VALIDATION_FORESTS)
    parser.add_argument("--test-seed", type=int, default=TEST_FORESTS)
    parser.add_argument("--workers", type=int, default=3, help="processes used for evaluation")
    parser.add_argument("--analyze", action="store_true", help="only rebuild the summary")
    parser.add_argument("--tag", default="", help="write to separate folders, for trial runs of the script")
    args = parser.parse_args()
    assert args.steps % (args.snapshots * args.envs) == 0, "--steps must divide evenly into snapshots and environments"
    assert all(abs(a - b) >= args.envs for i, a in enumerate(args.seeds) for b in args.seeds[i + 1:]), \
        "seeds closer than the number of environments would share training forests"
    policies, results, runs = folders(args.tag)

    if not args.analyze:
        start = time.time()
        for seed in args.seeds:
            train_run(seed, args, policies, runs)
        evaluate_all(args, policies, results)
        print(f"total time {(time.time() - start) / 3600:.2f} hours", flush=True)
    analyze(policies, results)


if __name__ == "__main__":
    main()
