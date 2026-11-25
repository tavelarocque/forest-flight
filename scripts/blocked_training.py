"""Blocked-beam training: if runs are trained with blocked range beams, does every run
learn to cope with them, and does choosing a snapshot then give one policy with both
skills?

    python scripts/blocked_training.py              # train, fly every snapshot, summarise
    python scripts/blocked_training.py --analyze    # only rebuild the summary

Two arms, compared on the same forests:

    baseline         the ten runs of scripts/staged.py (seeds 2000 to 2900), as they are
    blocked-trained  ten new runs (seeds 3000 to 3900), identical except that half the
                     training flights have 3 to 7 beams at one edge of the fan stuck on
                     a reading between 0.1 and 0.3 m

Every snapshot of the new arm flies the validation forests (seeds from 10,000,000) and
the test forests (seeds from 11,000,000) that the baseline flew in milestone 12, plus
two conditions that are new for both arms: both edges blocked at once, which no run
trains on, and the training range with no fault. Baseline scores that already exist are
read from results/staged/ and not flown again.

The predictions and bars are fixed in docs/prereg_m13.md.

Resumable: a finished run is not retrained and a saved cell is not flown again.

Outputs:
    policies/blocked_training/run_S_ck_K.zip   snapshot K of the run with seed S
    results/blocked_training/results.jsonl     one line per (snapshot, cell)
    results/blocked_training/summary.md        tables and the scorecard

On macOS, with the lid open and the charger in:
    caffeinate -i nice -n 10 python scripts/blocked_training.py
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

TRAINING_FAULT = "blocked_edge"
DENSE, LEFT, RIGHT = m12.DENSE, m12.LEFT, m12.RIGHT
BOTH, HALF, IN_RANGE = "both edges blocked", "left half dead", "density 0.15, no fault"
TARGETS = [DENSE, LEFT, RIGHT, BOTH, HALF, IN_RANGE]
BASELINE, TRAINED = "baseline", "blocked-trained"

# Cells that are new in this milestone, flown by both arms.
NEW_CELLS = {
    f"test {BOTH}": ({"density": 0.15, "fault": "blocked_both5"}, "test", "full"),
    f"test {IN_RANGE}": ({"density": 0.15}, "test", "full"),
}
# Cells the baseline already flew in milestone 12. The new arm flies them now.
OLD_CELLS = {c: m12.CELLS[c] for c in ("validation density 0.50", f"validation {LEFT}", f"validation {RIGHT}",
                                       f"test {DENSE}", f"test {LEFT}", f"test {RIGHT}", f"test {HALF}")}
CELLS = {**OLD_CELLS, **NEW_CELLS}


def folders(tag: str) -> dict[str, Path]:
    suffix = f"_{tag}" if tag else ""
    return {"policies": ROOT / "policies" / f"blocked_training{suffix}", "results": ROOT / "results" / f"blocked_training{suffix}",
            "runs": ROOT / "runs" / f"blocked_training{suffix}", "baseline_policies": ROOT / "policies" / f"staged{suffix}",
            "baseline_results": ROOT / "results" / f"staged{suffix}"}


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


def evaluate_all(args, where: dict[str, Path]) -> None:
    results = where["results"]
    results.mkdir(parents=True, exist_ok=True)
    first = {"validation": args.validation_seed, "test": args.test_seed}
    size = {"full": args.episodes, "gate": args.gate_episodes}
    done = m10.load_results(results)
    jobs = []  # (policy file, pilot, cell)
    for seed in args.seeds:
        for k in range(1, args.snapshots + 1):
            path = where["policies"] / f"{m10.name(seed, k)}.zip"
            if path.exists():
                jobs += [(path, m10.name(seed, k), c) for c in CELLS]
    for seed in args.baseline_seeds:
        for k in range(1, args.snapshots + 1):
            path = where["baseline_policies"] / f"{m10.name(seed, k)}.zip"
            if path.exists():
                jobs += [(path, m10.name(seed, k), c) for c in NEW_CELLS]
    todo = [(path, p, c) for path, p, c in jobs
            if (p, c) not in done or done[(p, c)]["episodes"] != size[CELLS[c][2]] or done[(p, c)]["first_seed"] != first[CELLS[c][1]]]
    if not todo:
        print("evaluation: nothing left to fly", flush=True)
        return
    print(f"evaluation: {len(todo)} cells on {args.workers} workers", flush=True)
    start = time.time()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(fly_cell, str(path), p, c, size[CELLS[c][2]], first[CELLS[c][1]]): (p, c) for path, p, c in todo}
        for i, future in enumerate(as_completed(futures), 1):
            cell = future.result()
            with (results / "results.jsonl").open("a") as out:
                out.write(json.dumps(cell) + "\n")
            print(f"  [{i}/{len(todo)}] {cell['pilot']:<18} {cell['cell']:<34} {100 * np.mean(cell['success']):5.1f}%  "
                  f"({(time.time() - start) / 60:.1f} min)", flush=True)


def load(where: dict[str, Path], seeds: list[int], baseline_seeds: list[int]):
    """For each arm: the runs that are complete, and every score as runs x snapshots in percent."""
    cells = {**m10.load_results(where["baseline_results"]), **m10.load_results(where["results"])}
    arms = {}
    for arm, wanted in ((BASELINE, baseline_seeds), (TRAINED, seeds)):
        ks = sorted({int(p.split("_")[3]) for p, _ in cells if int(p.split("_")[1]) in wanted})
        n_snap = max(ks, default=0)
        complete = [s for s in wanted if n_snap and all((m10.name(s, k), c) in cells for k in range(1, n_snap + 1) for c in CELLS)]

        def table(cell: str, complete=complete, n_snap=n_snap) -> np.ndarray:
            return np.array([[100 * float(np.mean(cells[(m10.name(s, k), cell)]["success"])) for k in range(1, n_snap + 1)] for s in complete])

        if len(complete) < 2:
            arms[arm] = None
            continue
        arms[arm] = {"seeds": complete, "n_snap": n_snap,
                     "val": {"density": table("validation density 0.50"), LEFT: table(f"validation {LEFT}"), RIGHT: table(f"validation {RIGHT}")},
                     "test": {t: table(f"test {t}") for t in TARGETS}}
    return arms, cells


def choose(val: dict, n_snap: int) -> dict[str, np.ndarray]:
    """The snapshot each rule keeps in each run."""
    from forest_flight.stats import pick_best, pick_staged

    dense, left, right = val["density"], val[LEFT], val[RIGHT]
    runs, order = range(len(dense)), np.arange(n_snap)  # a tie goes to the later snapshot
    return {
        "Last snapshot": np.full(len(dense), n_snap - 1),
        "Best at density 0.50": np.array([pick_best(dense[i], order) for i in runs]),
        "Staged, both checks": np.array([pick_staged(dense[i], [left[i], right[i]], m12.GATE_BAR, order, fallback="primary") for i in runs]),
        "Staged, as scored in milestone 12": np.array([pick_staged(dense[i], [left[i], right[i]], m12.GATE_BAR, order) for i in runs]),
    }


def se(x) -> float:
    x = np.asarray(x, dtype=float)
    return float(x.std(ddof=1) / np.sqrt(len(x)))


def gap(a, b) -> tuple[float, float]:
    """Mean of a minus mean of b for two separate groups of runs, with its standard error."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    return float(a.mean() - b.mean()), float(np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def analyze(where: dict[str, Path], seeds: list[int], baseline_seeds: list[int]) -> None:
    arms, cells = load(where, seeds, baseline_seeds)
    if arms[BASELINE] is None or arms[TRAINED] is None:
        print("not enough complete runs in both arms yet")
        return
    info = {}
    for arm, data in arms.items():
        n_snap, test, val = data["n_snap"], data["test"], data["val"]
        runs, order = np.arange(len(data["seeds"])), np.arange(n_snap)
        mature = order + 1 >= m10.MATURE_FROM * n_snap
        copes = {t: test[t] >= m12.COPES for t in (LEFT, RIGHT, BOTH)}
        info[arm] = {"runs": runs, "mature": mature, "picks": choose(val, n_snap), "copes": copes, "each": copes[LEFT] & copes[RIGHT],
                     "passes": (val[LEFT] >= m12.GATE_BAR) & (val[RIGHT] >= m12.GATE_BAR), "test": test, "n": len(runs), "n_snap": n_snap}
    base, new = info[BASELINE], info[TRAINED]
    n_full = cells[(m10.name(arms[TRAINED]["seeds"][0], 1), f"test {DENSE}")]["episodes"]
    n_gate = cells[(m10.name(arms[TRAINED]["seeds"][0], 1), f"validation {LEFT}")]["episodes"]

    lines = ["# Blocked-beam training results", "",
             f"{base['n']} baseline runs and {new['n']} blocked-trained runs, {new['n_snap']} snapshots each. {n_full} forests per cell, "
             f"except the two blocked-sensor validation checks, which use {n_gate}. Success rate in percent. Faults are flown at "
             f"density 0.15. Snapshots from number {int(np.argmax(new['mature'])) + 1} on count as mature. Both arms fly the same forests.", "",
             "## Does every run learn to cope with a blocked sensor?", "",
             "Share of mature snapshots that complete at least 90% of test flights, and runs with at least one snapshot passing both "
             "validation checks.", "",
             "| Arm | Left 5 blocked | Right 5 blocked | Each side on its own test | Both edges at once | Runs with a snapshot passing both checks |",
             "|---|---|---|---|---|---|"]
    for arm, a in info.items():
        m = a["mature"]
        lines.append(f"| {arm} | {100 * a['copes'][LEFT][:, m].mean():.0f}% | {100 * a['copes'][RIGHT][:, m].mean():.0f}% | "
                     f"{100 * a['each'][:, m].mean():.0f}% | {100 * a['copes'][BOTH][:, m].mean():.0f}% | "
                     f"{int(a['passes'].any(axis=1).sum())} of {a['n']} |")
    lines += ["", "Mature snapshots coping with each side on its own test, run by run:", ""]
    for arm, a in info.items():
        lines.append(f"- {arm}: {', '.join(str(int(x)) for x in a['each'][:, a['mature']].sum(axis=1))} of {int(a['mature'].sum())}")

    lines += ["", "## A typical mature snapshot", "", "Mean over runs of each run's average mature snapshot. The last column is the "
              "difference between the arms with its standard error.", "",
              "| Test condition | baseline | blocked-trained | Difference |", "|---|---|---|---|"]
    typical = {}
    for t in TARGETS:
        b, w = base["test"][t][:, base["mature"]].mean(axis=1), new["test"][t][:, new["mature"]].mean(axis=1)
        typical[t] = gap(w, b)
        lines.append(f"| {t} | {b.mean():.1f} | {w.mean():.1f} | {typical[t][0]:+.1f} ({typical[t][1]:.1f}) |")

    lines += ["", "## What each rule keeps", "", "Mean success on the test forests for the snapshot each rule keeps, and the number of "
              "runs in which that snapshot copes with each blocked sensor on its own test.", ""]
    kept = {}
    for arm, a in info.items():
        lines += [f"### {arm}", "", "| Rule | " + " | ".join(TARGETS) + " | Copes with each side |", "|---|" + "---|" * (len(TARGETS) + 1)]
        for rule, pick in a["picks"].items():
            kept[(arm, rule)] = {t: a["test"][t][a["runs"], pick] for t in TARGETS}
            kept[(arm, rule)]["copes"] = a["each"][a["runs"], pick]
            lines.append(f"| {rule} | " + " | ".join(f"{kept[(arm, rule)][t].mean():.1f}" for t in TARGETS)
                         + f" | {int(kept[(arm, rule)]['copes'].sum())} of {a['n']} |")
        lines.append("| Best possible, each condition alone | " + " | ".join(f"{a['test'][t].max(axis=1).mean():.1f}" for t in TARGETS)
                     + f" | {int(a['each'].any(axis=1).sum())} of {a['n']} |")
        lines.append("")

    def selection(arm: str) -> dict:
        a = info[arm]
        far = a["test"][DENSE]
        last, chosen, staged = far[:, -1], kept[(arm, "Best at density 0.50")][DENSE], kept[(arm, "Staged, both checks")][DENSE]
        gain, room = chosen - last, float(far.max(axis=1).mean() - last.mean())
        return {"gain": float(gain.mean()), "se": se(gain), "room": room, "share": float(gain.mean() / room) if room >= 2 else float("nan"),
                "kept": float((staged - last).mean() / gain.mean()) if gain.mean() >= 2 else float("nan"),
                "span": far[:, a["mature"]].max(axis=1) - far[:, a["mature"]].min(axis=1)}

    sel = {arm: selection(arm) for arm in info}
    lines += ["## Checkpoint selection inside each arm", "",
              "| Arm | Gain of the best at density 0.50 over the last snapshot, at density 0.80 | Share of the gap | "
              "Share of that gain the staged rule keeps | Mean span of mature snapshots |", "|---|---|---|---|---|"]
    for arm, s in sel.items():
        lines.append(f"| {arm} | {s['gain']:+.1f} ({s['se']:.1f}) | " + ("-" if np.isnan(s["share"]) else f"{100 * s['share']:.0f}%") + " | "
                     + ("-" if np.isnan(s["kept"]) else f"{100 * s['kept']:.0f}%") + f" | {s['span'].mean():.1f} |")

    def verdict(ok: bool) -> str:
        return "Held" if ok else "Wrong"

    m = new["mature"]
    share_each = float(new["each"][:, m].mean())
    runs_passing = int(new["passes"].any(axis=1).sum())
    b1 = bool(share_each >= 0.8 and runs_passing == new["n"])
    b2 = bool(typical[HALF][0] <= 2 * typical[HALF][1])
    share_both, base_both = float(new["copes"][BOTH][:, m].mean()), float(base["copes"][BOTH][:, base["mature"]].mean())
    b3 = bool(share_both >= 0.6 and share_both - base_both >= 0.3)
    dense_gap = gap(kept[(TRAINED, "Best at density 0.50")][DENSE], kept[(BASELINE, "Best at density 0.50")][DENSE])
    b4 = bool(dense_gap[0] >= -6)
    range_gap = gap(kept[(TRAINED, "Best at density 0.50")][IN_RANGE], kept[(BASELINE, "Best at density 0.50")][IN_RANGE])
    b5 = bool(range_gap[0] >= -2)
    s = sel[TRAINED]
    b6 = bool(not np.isnan(s["share"]) and s["share"] >= 0.5 and s["gain"] > 2 * s["se"])
    staged_copes = int(kept[(TRAINED, "Staged, both checks")]["copes"].sum())
    b7 = bool(staged_copes >= 0.9 * new["n"] and (np.isnan(s["kept"]) or s["kept"] >= 0.8))
    old_staged = kept[(BASELINE, "Staged, as scored in milestone 12")]
    final_gap = gap(kept[(TRAINED, "Staged, both checks")][DENSE], old_staged[DENSE])
    b8 = bool(final_gap[0] >= 5 and staged_copes - int(old_staged["copes"].sum()) >= 3)
    lines += ["", "## Scorecard against docs/prereg_m13.md", "", "| Prediction | Verdict | Measured |", "|---|---|---|",
              f"| B1: blocked-beam training takes: at least 80% of mature snapshots cope with each side, and every run has a snapshot "
              f"passing both checks | {verdict(b1)} | {100 * share_each:.0f}%, {runs_passing} of {new['n']} runs |",
              f"| B2: it does nothing for dead beams: with the left half dead a typical mature snapshot gains no more than twice the "
              f"standard error of the difference | "
              f"{verdict(b2)} | {typical[HALF][0]:+.1f} ({typical[HALF][1]:.1f}) |",
              f"| B3: it carries over to both edges blocked at once: at least 60% of mature snapshots cope, and at least 30 points "
              f"more than the baseline | {verdict(b3)} | {100 * share_both:.0f}% against {100 * base_both:.0f}% |",
              f"| B4: it costs little in dense forest: the best at density 0.50 is no more than 6 points below the baseline's at "
              f"density 0.80 | {verdict(b4)} | {dense_gap[0]:+.1f} ({dense_gap[1]:.1f}) |",
              f"| B5: it costs nothing in the training range: no more than 2 points below the baseline with no fault | {verdict(b5)} | "
              f"{range_gap[0]:+.1f} ({range_gap[1]:.1f}) |",
              f"| B6: checkpoint selection works in the blocked-trained runs too: at least half of the gap, and more than twice its "
              f"standard error | {verdict(b6)} | {s['gain']:+.1f} of {s['room']:.1f} points, standard error {s['se']:.1f} |",
              f"| B7: the staged rule now delivers: copes with each side in at least 9 of {new['n']} runs and keeps at least 80% of the "
              f"dense-forest gain | {verdict(b7)} | {staged_copes} of {new['n']} runs, "
              + ("no gain of 2 points to keep" if np.isnan(s["kept"]) else f"{100 * s['kept']:.0f}%") + " |",
              f"| B8: the end result beats milestone 12: the staged snapshot is at least 5 points better at density 0.80 and copes in "
              f"at least 3 more runs | {verdict(b8)} | {final_gap[0]:+.1f} ({final_gap[1]:.1f}), {staged_copes} against "
              f"{int(old_staged['copes'].sum())} runs |",
              "", f"A fault the policy can see can be trained in (B1): {'yes' if b1 else 'no'}. "
              f"Training plus staged selection gives one policy with both skills (B4 and B7): {'yes' if b4 and b7 else 'no'}."]

    text = "\n".join(lines) + "\n"
    where["results"].mkdir(parents=True, exist_ok=True)
    (where["results"] / "summary.md").write_text(text)
    print(text)
    print(f"saved {where['results'] / 'summary.md'}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, nargs="+", default=[3000 + 100 * i for i in range(10)],
                        help="training seeds of the new arm, at least 4 apart so that no two runs share training forests")
    parser.add_argument("--baseline-seeds", type=int, nargs="+", default=[2000 + 100 * i for i in range(10)],
                        help="seeds of the milestone 12 runs used as the baseline")
    parser.add_argument("--steps", type=int, default=5_200_000)
    parser.add_argument("--snapshots", type=int, default=20)
    parser.add_argument("--envs", type=int, default=4, help="parallel environments in training")
    parser.add_argument("--episodes", type=int, default=200, help="forests per cell")
    parser.add_argument("--gate-episodes", type=int, default=50, help="forests in each blocked-sensor validation check")
    parser.add_argument("--validation-seed", type=int, default=m12.VALIDATION_FORESTS)
    parser.add_argument("--test-seed", type=int, default=m12.TEST_FORESTS)
    parser.add_argument("--workers", type=int, default=3, help="processes used for evaluation")
    parser.add_argument("--analyze", action="store_true", help="only rebuild the summary")
    parser.add_argument("--tag", default="", help="read and write separate folders, for trial runs of the script")
    args = parser.parse_args()
    assert args.steps % (args.snapshots * args.envs) == 0, "--steps must divide evenly into snapshots and environments"
    every = sorted(args.seeds + args.baseline_seeds)
    assert all(b - a >= args.envs for a, b in zip(every, every[1:])), "seeds closer than the number of environments would share training forests"
    where = folders(args.tag)

    if not args.analyze:
        start = time.time()
        for seed in args.seeds:
            m10.train_run(seed, args, where["policies"], where["runs"], extra=("--fault", TRAINING_FAULT))
        evaluate_all(args, where)
        print(f"total time {(time.time() - start) / 3600:.2f} hours", flush=True)
    analyze(where, args.seeds, args.baseline_seeds)


if __name__ == "__main__":
    main()
