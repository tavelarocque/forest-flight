"""Wind training: can the policy be trained to hold its dense-forest result in wind,
and does a wider range of motor lag in training stop it falling off past the old range?

    python scripts/wind_training.py              # train, fly every snapshot, summarise
    python scripts/wind_training.py --analyze    # only rebuild the summary

Milestone 14 found wind was the effect that cost the finished policies most in dense
forest. Milestone 15 trained for motor lag and found the policy fell away quickly once
the lag went past the range it had trained on. This milestone takes both up, on the
same 21-beam vehicle, one change at a time.

Three arms at the same training budget, all with blocked beams, motor lag and a history
of eight commands in training:

    base        the ten lag+history runs of milestone 15 (seeds 5000 to 5900), no wind
    wind        ten new runs (seeds 6000 to 6900), the same recipe with a wind drawn for
                every training flight between 0 and 15% of the vehicle's weight
    wind+wide   ten new runs (seeds 7000 to 7900), the same as "wind" with the motor lag
                drawn between 30 and 130 ms instead of 30 and 90 ms

Every snapshot flies validation forests (seeds from 15,000,000) and test forests (seeds
from 16,000,000), all at the measured motor lag of 70 ms unless stated. The snapshot
kept from each run is chosen by the staged rule on validation flights with wind at 10%
of weight.

The predictions and bars are fixed in docs/prereg_m16.md.

Resumable: a finished run is not retrained and a saved cell is not flown again.

Outputs:
    policies/wind_training/run_S_ck_K.zip   snapshot K of the run with seed S
    results/wind_training/results.jsonl     one line per (snapshot, cell)
    results/wind_training/summary.md        tables and the scorecard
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
import lag_training as m15  # noqa: E402
import staged as m12  # noqa: E402

VALIDATION_FORESTS = 15_000_000
TEST_FORESTS = 16_000_000
LAG = m15.MEASURED_LAG  # 0.07 s, flown in every cell unless stated
WIND = 0.10  # share of weight, the strength chosen and tested at
STRONG_WIND = 0.20  # outside the range trained on
TRAINING_WIND = (0.0, 0.15)
WIDE_LAG = (0.03, 0.13)
BEYOND_LAG = m15.BEYOND_LAG  # 0.11 s
HISTORY = m15.HISTORY

BASE, WIND_ARM, WIDE = "base", "wind", "wind+wide"
_common = ("--fault", m15.TRAINING_FAULT, "--action-history", str(HISTORY), "--wind", str(TRAINING_WIND[0]), str(TRAINING_WIND[1]))
ARMS = {
    BASE: None,
    WIND_ARM: _common + ("--motor-lag", str(m15.TRAINING_LAG[0]), str(m15.TRAINING_LAG[1])),
    WIDE: _common + ("--motor-lag", str(WIDE_LAG[0]), str(WIDE_LAG[1])),
}
FLY = {"action_history": HISTORY}  # every arm's policies take the same input

DENSE, CALM, IN_RANGE, STRONG, BLOCKED, LONG_LAG = ("density 0.80, wind 10%", "density 0.80, no wind", "density 0.15, wind 10%",
                                                   "density 0.80, wind 20%", "left 5 blocked, wind 10%", "density 0.80, no wind, lag 110 ms")
TARGETS = [DENSE, CALM, IN_RANGE, STRONG, BLOCKED, LONG_LAG]
V_DENSE, V_LEFT, V_RIGHT = "validation density 0.50, wind 10%", "validation left 5 blocked, wind 10%", "validation right 5 blocked, wind 10%"
# name -> (environment settings, which set of forests, "full" or "gate" number of forests)
CELLS = {
    V_DENSE: ({"density": 0.50, "motor_lag": LAG, "wind": WIND}, "validation", "full"),
    V_LEFT: ({"density": 0.15, "fault": "blocked_left5", "motor_lag": LAG, "wind": WIND}, "validation", "gate"),
    V_RIGHT: ({"density": 0.15, "fault": "blocked_right5", "motor_lag": LAG, "wind": WIND}, "validation", "gate"),
    f"test {DENSE}": ({"density": 0.80, "motor_lag": LAG, "wind": WIND}, "test", "full"),
    f"test {CALM}": ({"density": 0.80, "motor_lag": LAG}, "test", "full"),
    f"test {IN_RANGE}": ({"density": 0.15, "motor_lag": LAG, "wind": WIND}, "test", "full"),
    f"test {STRONG}": ({"density": 0.80, "motor_lag": LAG, "wind": STRONG_WIND}, "test", "full"),
    f"test {BLOCKED}": ({"density": 0.15, "fault": "blocked_left5", "motor_lag": LAG, "wind": WIND}, "test", "full"),
    f"test {LONG_LAG}": ({"density": 0.80, "motor_lag": BEYOND_LAG}, "test", "full"),
}


def folders(tag: str) -> dict[str, Path]:
    suffix = f"_{tag}" if tag else ""
    return {"policies": ROOT / "policies" / f"wind_training{suffix}", "results": ROOT / "results" / f"wind_training{suffix}",
            "runs": ROOT / "runs" / f"wind_training{suffix}", "base_policies": ROOT / "policies" / f"lag_training{suffix}"}


def arm_seeds(args) -> dict[str, list[int]]:
    return {BASE: args.base_seeds, WIND_ARM: args.wind_seeds, WIDE: args.wide_seeds}


def fly_cell(policy_zip: str, pilot: str, arm: str, cell: str, episodes: int, first_seed: int) -> dict:
    """One (snapshot, cell). Runs in a worker process."""
    from forest_flight.env import ForestFlightEnv
    from forest_flight.evaluate import fly_forests
    from forest_flight.policy import load_policy

    records = fly_forests(ForestFlightEnv(**CELLS[cell][0], **FLY), episodes, policy=load_policy(policy_zip), first_seed=first_seed)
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
        folder = where["base_policies"] if arm == BASE else where["policies"]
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
            print(f"  [{i}/{len(todo)}] {cell['pilot']:<16} {cell['cell']:<42} {100 * np.mean(cell['success']):5.1f}%  "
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


def analyze(where: dict[str, Path], seeds_by_arm: dict[str, list[int]], n_snap: int) -> None:
    se, gap = m15.se, m15.gap
    arms, cells = load(where["results"], seeds_by_arm, n_snap)
    if any(v is None for v in arms.values()):
        print("not complete yet: " + ", ".join(a for a, v in arms.items() if v is None) + " still has cells to fly")
        return
    mature = np.arange(n_snap) + 1 >= m10.MATURE_FROM * n_snap
    kept, picks = {}, {}
    n = len(arms[BASE]["seeds"])
    runs = np.arange(n)
    for arm, data in arms.items():
        picks[arm] = m15.choose(data["val"], n_snap)
        for rule, pick in picks[arm].items():
            kept[(arm, rule)] = {t: data["test"][t][runs, pick] for t in TARGETS}
        kept[(arm, "Typical mature snapshot")] = {t: data["test"][t][:, mature].mean(axis=1) for t in TARGETS}

    lines = ["# Wind training results", "",
             f"{n} runs in each arm, {n_snap} snapshots each, the same training budget in every arm. 200 forests per cell, except the two "
             f"blocked-sensor validation checks, which use {cells[(m10.name(arms[BASE]['seeds'][0], 1), V_LEFT)]['episodes']}. Success rate in "
             "percent. Every flight has 70 ms of motor lag unless stated. Wind is a share of the vehicle's weight. \"Chosen\" is the "
             "snapshot kept by the staged rule on validation flights with wind at 10%.", ""]
    for rule in ("Chosen", "Last snapshot", "Typical mature snapshot"):
        lines += [f"## {rule}", "", "| Arm | " + " | ".join(TARGETS) + " |", "|---|" + "---|" * len(TARGETS)]
        for arm in ARMS:
            lines.append(f"| {arm} | " + " | ".join(f"{kept[(arm, rule)][t].mean():.1f}" for t in TARGETS) + " |")
        lines.append("")

    lines += ["## Differences between arms, chosen snapshot", "", "With the standard error for two separate groups of runs.", "",
              "| Comparison | " + " | ".join(TARGETS) + " |", "|---|" + "---|" * len(TARGETS)]
    for a, b in ((WIND_ARM, BASE), (WIDE, BASE), (WIDE, WIND_ARM)):
        row = [gap(kept[(a, "Chosen")][t], kept[(b, "Chosen")][t]) for t in TARGETS]
        lines.append(f"| {a} minus {b} | " + " | ".join(f"{d:+.1f} ({e:.1f})" for d, e in row) + " |")

    lines += ["", "## Inside each arm", "",
              "| Arm | What wind at 10% costs the chosen snapshot at density 0.80 | Chosen minus last at density 0.80 with wind | "
              "Runs whose chosen snapshot copes with the left sensor blocked in wind | Snapshot kept |", "|---|---|---|---|---|"]
    copes, cost = {}, {}
    for arm in ARMS:
        c = kept[(arm, "Chosen")]
        cost[arm] = c[CALM] - c[DENSE]
        diff = c[DENSE] - kept[(arm, "Last snapshot")][DENSE]
        copes[arm] = int((c[BLOCKED] >= m12.COPES).sum())
        lines.append(f"| {arm} | {cost[arm].mean():.1f} ({se(cost[arm]):.1f}) | {diff.mean():+.1f} ({se(diff):.1f}) | {copes[arm]} of {n} | "
                     f"{', '.join(str(int(k) + 1) for k in picks[arm]['Chosen'])} |")

    def verdict(ok: bool) -> str:
        return "Held" if ok else "Wrong"

    c = {arm: kept[(arm, "Chosen")] for arm in ARMS}
    w2 = gap(c[WIND_ARM][DENSE], c[BASE][DENSE])
    lost = cost[BASE].mean()
    share = w2[0] / lost if lost >= 5 else float("nan")
    w4 = gap(c[WIND_ARM][CALM], c[BASE][CALM])
    w6 = gap(c[WIND_ARM][STRONG], c[BASE][STRONG])
    drop = c[WIDE][CALM] - c[WIDE][LONG_LAG]
    w7b = gap(c[WIDE][LONG_LAG], c[WIND_ARM][LONG_LAG])
    w8 = gap(c[WIDE][DENSE], c[WIND_ARM][DENSE])
    w2_ok = bool(not np.isnan(share) and share >= 0.5)
    w3_ok = bool(c[WIND_ARM][IN_RANGE].mean() >= 95)
    lines += ["", "## Scorecard against docs/prereg_m16.md", "", "| Prediction | Verdict | Measured |", "|---|---|---|",
              f"| W1: wind at 10% of weight costs the base arm at least 10 points at density 0.80 | {verdict(lost >= 10)} | "
              f"{lost:.1f} ({se(cost[BASE]):.1f}): {c[BASE][CALM].mean():.1f}% calm, {c[BASE][DENSE].mean():.1f}% in wind |",
              f"| W2: wind training wins back at least half of that | {verdict(w2_ok)} | "
              + ("not scored: wind cost the base arm under 5 points" if np.isnan(share) else f"{100 * share:.0f}%")
              + f", {w2[0]:+.1f} ({w2[1]:.1f}), to {c[WIND_ARM][DENSE].mean():.1f}% |",
              f"| W3: in the training range with wind at 10%, the wind arm keeps at least 95% | {verdict(w3_ok)} | "
              f"{c[WIND_ARM][IN_RANGE].mean():.1f}%; base {c[BASE][IN_RANGE].mean():.1f}% |",
              f"| W4: wind training costs no more than 5 points in calm air at density 0.80 | {verdict(w4[0] >= -5)} | "
              f"{w4[0]:+.1f} ({w4[1]:.1f}) |",
              f"| W5: blocked-sensor tolerance survives wind: the wind arm's chosen snapshot copes in at least 9 of {n} runs | "
              f"{verdict(copes[WIND_ARM] >= 0.9 * n)} | {copes[WIND_ARM]} of {n}; base {copes[BASE]}, wind+wide {copes[WIDE]} |",
              f"| W6: past the trained range, with wind at 20%, the wind arm beats the base arm by at least 10 points | "
              f"{verdict(w6[0] >= 10)} | {w6[0]:+.1f} ({w6[1]:.1f}): {c[WIND_ARM][STRONG].mean():.1f}% against {c[BASE][STRONG].mean():.1f}% |",
              f"| W7: trained on lag up to 130 ms, the policy loses no more than 15 points at 110 ms, and beats the wind arm there by at "
              f"least 10 | {verdict(drop.mean() <= 15 and w7b[0] >= 10)} | loses {drop.mean():.1f} ({se(drop):.1f}); {w7b[0]:+.1f} ({w7b[1]:.1f}) "
              f"against the wind arm |",
              f"| W8: the wider lag range costs no more than 5 points at density 0.80 with wind | {verdict(w8[0] >= -5)} | "
              f"{w8[0]:+.1f} ({w8[1]:.1f}) |",
              "", f"The policy can be trained to hold its dense-forest result in wind (W2 and W3): {'yes' if w2_ok and w3_ok else 'no'}."]

    text = "\n".join(lines) + "\n"
    (where["results"] / "summary.md").write_text(text)
    print(text)
    print(f"saved {where['results'] / 'summary.md'}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-seeds", type=int, nargs="+", default=[5000 + 100 * i for i in range(10)])
    parser.add_argument("--wind-seeds", type=int, nargs="+", default=[6000 + 100 * i for i in range(10)])
    parser.add_argument("--wide-seeds", type=int, nargs="+", default=[7000 + 100 * i for i in range(10)])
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
    parser.add_argument("--train-base", action="store_true", help="for trial runs: also train stand-ins for the base arm")
    args = parser.parse_args()
    assert args.steps % (args.snapshots * args.envs) == 0, "--steps must divide evenly into snapshots and environments"
    every = sorted(args.base_seeds + args.wind_seeds + args.wide_seeds)
    assert all(b - a >= args.envs for a, b in zip(every, every[1:])), "seeds closer than the number of environments would share training forests"
    where = folders(args.tag)

    if not args.analyze:
        start = time.time()
        if args.train_base:
            for seed in args.base_seeds:
                m10.train_run(seed, args, where["base_policies"], where["runs"], extra=m15.ARMS[m15.LAG_HISTORY]["train"])
        for arm in (WIND_ARM, WIDE):
            for seed in arm_seeds(args)[arm]:
                m10.train_run(seed, args, where["policies"], where["runs"], extra=ARMS[arm])
        evaluate_all(args, where)
        print(f"total time {(time.time() - start) / 3600:.2f} hours", flush=True)
    analyze(where, arm_seeds(args), args.snapshots)


if __name__ == "__main__":
    main()
