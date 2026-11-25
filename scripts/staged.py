"""Staged selection: can one snapshot be both protected against a blocked sensor and
good in dense forest, if the choice is made in two stages?

    python scripts/staged.py              # train, fly every snapshot, summarise
    python scripts/staged.py --analyze    # only rebuild the summary from saved results

Ten new training runs, with seeds that share no training forest with any earlier run.
Each run trains without interruption for twice the usual length and saves twenty
snapshots on the way. Every snapshot then flies two separate sets of forests:

    validation forests   seeds from 10,000,000   density 0.50, left 5 beams blocked,
                                                 right 5 beams blocked
    test forests         seeds from 11,000,000   density 0.80, both blocked faults, and two
                                                 faults that are never validated on: left
                                                 half of the fan dead, right half dead

The staged rule fixed in docs/prereg_m12.md keeps, for each run, the snapshot with the
best validation score at density 0.50 among those that pass both blocked-sensor checks.
Nothing from the test forests enters any choice. The same snapshots are then replayed in
order to see what a rule that stops training early would have kept.

Resumable: a finished run is not retrained and a saved cell is not flown again.

Outputs:
    policies/staged/run_S_ck_K.zip   snapshot K of the run with seed S
    results/staged/results.jsonl     one line per (snapshot, cell)
    results/staged/summary.md        tables and the scorecard

On macOS, with the lid open and the charger in:
    caffeinate -i nice -n 10 python scripts/staged.py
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

VALIDATION_FORESTS = 10_000_000
TEST_FORESTS = 11_000_000

GATE_BAR = 90.0  # percent of validation flights a snapshot must complete to pass a check
COPES = 90.0  # percent of test flights at which a snapshot counts as coping with a fault
PATIENCE = 0.3  # the stopping rule waits this fraction of the full training for a better snapshot
EARLIEST_STOP = 0.5  # and never stops before this fraction of the full training

DENSE = "density 0.80"
LEFT, RIGHT = "left 5 blocked", "right 5 blocked"
UNSEEN = ["left half dead", "right half dead"]
TARGETS = [DENSE, LEFT, RIGHT] + UNSEEN
FAULTS = {LEFT: "blocked_left5", RIGHT: "blocked_right5", "left half dead": "left_half", "right half dead": "right_half"}

# name -> (environment settings, which set of forests, "full" or "gate" number of forests)
CELLS = {
    "validation density 0.50": ({"density": 0.50}, "validation", "full"),
    f"validation {LEFT}": ({"density": 0.15, "fault": FAULTS[LEFT]}, "validation", "gate"),
    f"validation {RIGHT}": ({"density": 0.15, "fault": FAULTS[RIGHT]}, "validation", "gate"),
    f"test {DENSE}": ({"density": 0.80}, "test", "full"),
}
CELLS.update({f"test {f}": ({"density": 0.15, "fault": FAULTS[f]}, "test", "full") for f in [LEFT, RIGHT] + UNSEEN})


def folders(tag: str) -> tuple[Path, Path, Path]:
    suffix = f"_{tag}" if tag else ""
    return ROOT / "policies" / f"staged{suffix}", ROOT / "results" / f"staged{suffix}", ROOT / "runs" / f"staged{suffix}"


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
    size = {"full": args.episodes, "gate": args.gate_episodes}
    done = m10.load_results(results)
    pilots = [m10.name(s, k) for s in args.seeds for k in range(1, args.snapshots + 1) if (policies / f"{m10.name(s, k)}.zip").exists()]
    todo = [(p, c) for p in pilots for c in CELLS
            if (p, c) not in done or done[(p, c)]["episodes"] != size[CELLS[c][2]] or done[(p, c)]["first_seed"] != first[CELLS[c][1]]]
    if not todo:
        print("evaluation: nothing left to fly", flush=True)
        return
    print(f"evaluation: {len(todo)} cells on {args.workers} workers", flush=True)
    start = time.time()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(fly_cell, str(policies / f"{p}.zip"), p, c, size[CELLS[c][2]], first[CELLS[c][1]]): (p, c) for p, c in todo}
        for i, future in enumerate(as_completed(futures), 1):
            cell = future.result()
            with (results / "results.jsonl").open("a") as out:
                out.write(json.dumps(cell) + "\n")
            print(f"  [{i}/{len(todo)}] {cell['pilot']:<18} {cell['cell']:<28} {100 * np.mean(cell['success']):5.1f}%  "
                  f"({(time.time() - start) / 60:.1f} min)", flush=True)


def load(results: Path):
    """Scores as arrays of shape runs x snapshots, in percent. Only complete runs are kept."""
    cells = m10.load_results(results)
    found: dict[int, set[int]] = {}
    for pilot, _ in cells:
        _, seed, _, k = pilot.split("_")
        found.setdefault(int(seed), set()).add(int(k))
    n_snap = max((max(ks) for ks in found.values()), default=0)
    seeds = [s for s in sorted(found) if all((m10.name(s, k), c) in cells for k in range(1, n_snap + 1) for c in CELLS)]

    def table(cell: str) -> np.ndarray:
        return np.array([[100 * float(np.mean(cells[(m10.name(s, k), cell)]["success"])) for k in range(1, n_snap + 1)] for s in seeds])

    if len(seeds) < 2:
        return seeds, n_snap, {}, {}, cells
    val = {"density": table("validation density 0.50"), LEFT: table(f"validation {LEFT}"), RIGHT: table(f"validation {RIGHT}")}
    test = {t: table(f"test {t}") for t in TARGETS}
    return seeds, n_snap, val, test, cells


def choose(val: dict, n_snap: int) -> tuple[dict[str, np.ndarray], np.ndarray, np.ndarray]:
    """The snapshot each rule keeps in each run, and what the stopping rule does."""
    from forest_flight.stats import pick_best, pick_staged, stop_early

    dense, left, right = val["density"], val[LEFT], val[RIGHT]
    runs, order = range(len(dense)), np.arange(n_snap)  # a tie goes to the later snapshot
    picks = {
        "Last snapshot": np.full(len(dense), n_snap - 1),
        "Best at density 0.50": np.array([pick_best(dense[i], order) for i in runs]),
        "Staged, left check only": np.array([pick_staged(dense[i], [left[i]], GATE_BAR, order) for i in runs]),
        "Staged, both checks": np.array([pick_staged(dense[i], [left[i], right[i]], GATE_BAR, order) for i in runs]),
    }
    patience, earliest = max(1, round(PATIENCE * n_snap)), max(1, round(EARLIEST_STOP * n_snap))
    stopped_at, stopped_pick = [], []
    for i in runs:
        running = [pick_staged(dense[i, : k + 1], [left[i, : k + 1], right[i, : k + 1]], GATE_BAR, order[: k + 1]) for k in range(n_snap)]
        ready = [min(left[i, c], right[i, c]) >= GATE_BAR for c in running]
        seen = stop_early(running, ready, patience, earliest)
        stopped_at.append(seen)
        stopped_pick.append(running[seen - 1])
    picks["Staged, both checks, stopping early"] = np.array(stopped_pick)
    return picks, np.array(stopped_at), np.array([patience, earliest])


def analyze(results: Path) -> None:
    seeds, n_snap, val, test, cells = load(results)
    if len(seeds) < 2:
        print("not enough complete runs yet")
        return
    runs, order = np.arange(len(seeds)), np.arange(n_snap)
    mature = order + 1 >= m10.MATURE_FROM * n_snap
    picks, stopped_at, (patience, earliest) = choose(val, n_snap)
    n_full = cells[(m10.name(seeds[0], 1), f"test {DENSE}")]["episodes"]
    n_gate = cells[(m10.name(seeds[0], 1), f"validation {LEFT}")]["episodes"]
    passes = (val[LEFT] >= GATE_BAR) & (val[RIGHT] >= GATE_BAR)
    copes = {side: test[side] >= COPES for side in (LEFT, RIGHT)}
    both = copes[LEFT] & copes[RIGHT]

    def se(x: np.ndarray) -> float:
        return float(np.std(x, ddof=1) / np.sqrt(len(x)))

    lines = ["# Staged selection results", "",
             f"{len(seeds)} training runs, {n_snap} snapshots each. {n_full} forests per cell, except the two blocked-sensor "
             f"validation checks, which use {n_gate}. Success rate in percent. Faults are flown at density 0.15. "
             f"Snapshots from number {int(np.argmax(mature)) + 1} on count as mature.", "",
             "## Where each test condition stands", "",
             "| Test condition | Average mature snapshot | Last snapshot | Best possible | Mean span of mature snapshots | "
             "Runs spanning more than 15 points |", "|---|---|---|---|---|---|"]
    span = {t: test[t][:, mature].max(axis=1) - test[t][:, mature].min(axis=1) for t in TARGETS}
    for t in TARGETS:
        lines.append(f"| {t} | {test[t][:, mature].mean():.1f} | {test[t][:, -1].mean():.1f} | {test[t].max(axis=1).mean():.1f} | "
                     f"{span[t].mean():.1f} | {int((span[t] > 15).sum())} of {len(seeds)} |")

    lines += ["", "## What each rule keeps", "",
              "Mean success on the test forests for the snapshot each rule keeps. The last three columns count runs in "
              f"which that snapshot copes with a blocked sensor, meaning at least {COPES:.0f}% of test flights completed.", "",
              "| Rule | " + " | ".join(TARGETS) + " | Copes, left | Copes, right | Copes, both |", "|---|" + "---|" * (len(TARGETS) + 3)]
    for rule, pick in picks.items():
        lines.append(f"| {rule} | " + " | ".join(f"{test[t][runs, pick].mean():.1f}" for t in TARGETS)
                     + f" | {int(copes[LEFT][runs, pick].sum())} | {int(copes[RIGHT][runs, pick].sum())} | {int(both[runs, pick].sum())} |")
    lines.append("| Average mature snapshot | " + " | ".join(f"{test[t][:, mature].mean():.1f}" for t in TARGETS)
                 + f" | {copes[LEFT][:, mature].mean() * len(seeds):.1f} | {copes[RIGHT][:, mature].mean() * len(seeds):.1f} | "
                 f"{both[:, mature].mean() * len(seeds):.1f} |")
    lines.append("| Best possible, each condition alone | " + " | ".join(f"{test[t].max(axis=1).mean():.1f}" for t in TARGETS)
                 + f" | {int(copes[LEFT].any(axis=1).sum())} | {int(copes[RIGHT].any(axis=1).sum())} | {int(both.any(axis=1).sum())} |")

    staged, dense_rule, left_only = picks["Staged, both checks"], picks["Best at density 0.50"], picks["Staged, left check only"]
    stop_pick = picks["Staged, both checks, stopping early"]
    far = test[DENSE]
    lines += ["", "## The staged rule, run by run", "",
              "| Run | Snapshots passing both checks | Snapshot kept | Density 0.80: last | best at 0.50 | staged | best possible | "
              "Staged with left blocked | with right blocked |", "|---|---|---|---|---|---|---|---|---|"]
    for i, s in enumerate(seeds):
        lines.append(f"| {s} | {int(passes[i].sum())} of {n_snap} | ck {staged[i] + 1} | {far[i, -1]:.1f} | "
                     f"{far[i, dense_rule[i]]:.1f} (ck {dense_rule[i] + 1}) | {far[i, staged[i]]:.1f} | {far[i].max():.1f} | "
                     f"{test[LEFT][i, staged[i]]:.1f} | {test[RIGHT][i, staged[i]]:.1f} |")
    lines.append(f"| **Mean** | {passes.sum(axis=1).mean():.1f} | | {far[:, -1].mean():.1f} | {far[runs, dense_rule].mean():.1f} | "
                 f"{far[runs, staged].mean():.1f} | {far.max(axis=1).mean():.1f} | {test[LEFT][runs, staged].mean():.1f} | "
                 f"{test[RIGHT][runs, staged].mean():.1f} |")

    gain_dense = far[runs, dense_rule] - far[:, -1]
    gain_staged = far[runs, staged] - far[:, -1]
    room = float(far.max(axis=1).mean() - far[:, -1].mean())
    share = float(gain_dense.mean() / room) if room >= 2 else float("nan")
    kept = float(gain_staged.mean() / gain_dense.mean()) if gain_dense.mean() >= 2 else float("nan")
    cost = far[runs, staged] - far[runs, dense_rule]
    lines += ["", "## Dense forest", "",
              f"- Keeping the best snapshot at density 0.50 changes the mean at density 0.80 by {gain_dense.mean():+.1f} points against "
              f"the last snapshot (standard error {se(gain_dense):.1f}), "
              + (f"{100 * share:.0f}% of the gap to the best possible ({room:.1f} points)." if not np.isnan(share)
                 else f"with a gap to the best possible of only {room:.1f} points."),
              f"- The staged rule changes it by {gain_staged.mean():+.1f} points (standard error {se(gain_staged):.1f}), "
              + (f"which keeps {100 * kept:.0f}% of that gain." if not np.isnan(kept) else "and there was no gain of 2 points to keep."),
              f"- Against choosing for dense forest alone, passing both checks first changes the mean at density 0.80 by "
              f"{cost.mean():+.1f} points (standard error {se(cost):.1f})."]

    m = mature
    counts = [int((copes[LEFT][:, m] & copes[RIGHT][:, m]).sum()), int((copes[LEFT][:, m] & ~copes[RIGHT][:, m]).sum()),
              int((~copes[LEFT][:, m] & copes[RIGHT][:, m]).sum()), int((~copes[LEFT][:, m] & ~copes[RIGHT][:, m]).sum())]
    agree = {side: float(((val[side] >= GATE_BAR) == copes[side]).mean()) for side in (LEFT, RIGHT)}
    lines += ["", "## The two blocked-sensor faults", "",
              f"- Of {int(m.sum()) * len(seeds)} mature snapshots on the test forests: {counts[0]} cope with both sides, {counts[1]} with the "
              f"left only, {counts[2]} with the right only, {counts[3]} with neither.",
              f"- Runs with no snapshot at all passing both validation checks: {int((~passes.any(axis=1)).sum())} of {len(seeds)}.",
              f"- The {n_gate}-forest validation check and the {n_full}-forest test agree on pass or fail for "
              f"{100 * agree[LEFT]:.0f}% of snapshots on the left and {100 * agree[RIGHT]:.0f}% on the right."]

    unseen = {t: test[t][runs, staged] - test[t][:, mature].mean(axis=1) for t in UNSEEN}
    lines += ["", "## Faults the rule never validated on", "",
              "The staged snapshot's success minus the average of that run's mature snapshots.", ""]
    lines += [f"- {t}: {d.mean():+.1f} points (standard error {se(d):.1f})." for t, d in unseen.items()]

    early = stopped_at < n_snap
    lines += ["", "## Stopping early", "",
              f"The snapshots are replayed in the order they were saved. Training stops once at least {earliest} snapshots exist, the "
              f"current staged choice passes both checks, and the next {patience} snapshots have all failed to replace it.", "",
              "| Run | Stops after snapshot | Keeps | Density 0.80: stopped | full staged rule | Copes with both: stopped | full |",
              "|---|---|---|---|---|---|---|"]
    for i, s in enumerate(seeds):
        lines.append(f"| {s} | {stopped_at[i]} of {n_snap} | ck {stop_pick[i] + 1} | {far[i, stop_pick[i]]:.1f} | {far[i, staged[i]]:.1f} | "
                     f"{'yes' if both[i, stop_pick[i]] else 'no'} | {'yes' if both[i, staged[i]] else 'no'} |")
    lines.append(f"| **Mean** | {stopped_at.mean():.1f} ({100 * stopped_at.mean() / n_snap:.0f}% of the training) | | "
                 f"{far[runs, stop_pick].mean():.1f} | {far[runs, staged].mean():.1f} | {int(both[runs, stop_pick].sum())} | "
                 f"{int(both[runs, staged].sum())} |")

    def verdict(ok: bool) -> str:
        return "Held" if ok else "Wrong"

    n = len(seeds)
    drifting = int((span[DENSE] > 15).sum())
    p2 = bool(not np.isnan(share) and share >= 0.5 and gain_dense.mean() > 2 * se(gain_dense))
    both_last, both_dense = int(both[:, -1].sum()), int(both[runs, dense_rule].sum())
    both_staged, both_stop = int(both[runs, staged].sum()), int(both[runs, stop_pick].sum())
    p4 = bool(both_staged >= 0.7 * n)
    p5 = bool(not np.isnan(kept) and kept >= 0.5)
    right_left_only, right_staged = int(copes[RIGHT][runs, left_only].sum()), int(copes[RIGHT][runs, staged].sum())
    p7 = all(abs(d.mean()) <= 2 * se(d) for d in unseen.values())
    drop = float(far[runs, staged].mean() - far[runs, stop_pick].mean())
    used = float(stopped_at.mean() / n_snap)
    p8 = bool(drop <= 3 and both_stop >= both_staged - 1 and used <= 0.9)
    lines += ["", "## Scorecard against docs/prereg_m12.md", "", "| Prediction | Verdict | Measured |", "|---|---|---|",
              f"| P1: dense-forest skill drifts in the new runs: mature snapshots span more than 15 points in at least 7 of {n} | "
              f"{verdict(drifting >= 0.7 * n)} | {drifting} of {n}, mean span {span[DENSE].mean():.1f} |",
              f"| P2: choosing by density 0.50 works again: at least half of the gap, and a gain of more than twice its standard error | "
              f"{verdict(p2)} | {gain_dense.mean():+.1f} of {room:.1f} points, standard error {se(gain_dense):.1f} |",
              f"| P3: choosing for dense forest alone does not protect against blocked sensors: copes with both in at most two runs "
              f"more than the last snapshot | {verdict(both_dense <= both_last + 2)} | {both_dense} against {both_last} of {n} |",
              f"| P4: the staged snapshot copes with both blocked sensors in at least 7 of {n} runs | {verdict(p4)} | "
              f"{both_staged} of {n} |",
              f"| P5: the staged rule keeps at least half of the dense-forest gain | {verdict(p5)} | "
              + ("no gain of 2 points to keep" if np.isnan(kept) else f"{100 * kept:.0f}%, {gain_staged.mean():+.1f} of {gain_dense.mean():+.1f} points") + " |",
              f"| P6: a check on the left side only leaves the right side open: its snapshot copes with the right sensor blocked in at "
              f"least two runs fewer than the staged snapshot | {verdict(right_left_only <= right_staged - 2)} | "
              f"{right_left_only} against {right_staged} of {n} |",
              f"| P7: no gain and no loss on the two faults never validated on, each within twice its standard error of the average "
              f"mature snapshot | {verdict(p7)} | " + ", ".join(f"{t} {d.mean():+.1f} ({se(d):.1f})" for t, d in unseen.items()) + " |",
              f"| P8: stopping early costs little: within 3 points at density 0.80, at most one run fewer coping with both, and "
              f"at most 90% of the training used on average | {verdict(p8)} | {0.0 - drop:+.1f} points against the full rule, {both_stop} "
              f"against {both_staged} runs, {100 * used:.0f}% of the training, early in {int(early.sum())} of {n} runs |",
              "", f"Checkpoint selection repeats on new runs (P2): {'yes' if p2 else 'no'}. "
              f"A staged rule gives one snapshot that has both skills (P4 and P5): {'yes' if p4 and p5 else 'no'}."]

    text = "\n".join(lines) + "\n"
    results.mkdir(parents=True, exist_ok=True)
    (results / "summary.md").write_text(text)
    print(text)
    print(f"saved {results / 'summary.md'}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, nargs="+", default=[2000 + 100 * i for i in range(10)],
                        help="training seeds, at least 4 apart so that no two runs share training forests")
    parser.add_argument("--steps", type=int, default=5_200_000)
    parser.add_argument("--snapshots", type=int, default=20)
    parser.add_argument("--envs", type=int, default=4, help="parallel environments in training")
    parser.add_argument("--episodes", type=int, default=200, help="forests per cell")
    parser.add_argument("--gate-episodes", type=int, default=50, help="forests in each blocked-sensor validation check")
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
            m10.train_run(seed, args, policies, runs)
        evaluate_all(args, policies, results)
        print(f"total time {(time.time() - start) / 3600:.2f} hours", flush=True)
    analyze(results)


if __name__ == "__main__":
    main()
