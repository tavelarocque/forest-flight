"""Realism: do the finished policies survive a simulator that is less kind?

    python scripts/realism.py              # fly every pilot under every condition, summarise
    python scripts/realism.py --analyze    # only rebuild the summary

No training. Policies that were trained and chosen in an ideal simulator are flown,
unchanged, in one where five things are made more like hardware, one at a time at three
strengths and then all together:

    motor lag      rotors take time to reach the thrust they are asked for
    sensor rate    range readings refresh less often than the policy acts
    sensor range   beams see less far
    wind           a steady push with gusts
    extra mass     the vehicle is heavier than the controller believes

Four groups of pilots fly the same new forests (seeds from 12,000,000):

    final      the snapshot chosen from each of the ten blocked-trained runs (milestone 13)
    last       the last snapshot of those same ten runs
    before     the snapshot chosen from each of the ten runs trained as before (milestone 12)
    classical  the gap-following pilot

Which snapshot is "chosen" is worked out from the validation results already saved by
scripts/staged.py and scripts/blocked_training.py. Nothing in this script chooses anything.

The predictions and bars are fixed in docs/prereg_m14.md.

Resumable: a saved cell is not flown again.

Outputs:
    results/realism/results.jsonl   one line per (pilot, density, condition)
    results/realism/summary.md      tables and the scorecard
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

import blocked_training as m13  # noqa: E402
import checkpoints as m10  # noqa: E402

TEST_FORESTS = 12_000_000
DENSITIES = {"density 0.15": 0.15, "density 0.80": 0.80}
IN_RANGE, DENSE = "density 0.15", "density 0.80"
STRENGTHS = ["low", "middle", "high"]
# factor -> (environment setting, its value at the three strengths, how each is described)
FACTORS = {
    "motor lag": ("motor_lag", [0.02, 0.04, 0.08], ["20 ms", "40 ms", "80 ms"]),
    "sensor rate": ("range_hold", [2, 3, 5], ["25 a second", "17 a second", "10 a second"]),
    "sensor range": ("range_limit", [3.0, 2.0, 1.5], ["3 m", "2 m", "1.5 m"]),
    "wind": ("wind", [0.05, 0.10, 0.20], ["5% of weight", "10% of weight", "20% of weight"]),
    "extra mass": ("mass_error", [0.05, 0.10, 0.20], ["5%", "10%", "20%"]),
}
NOISE = [0.01, 0.02, 0.04]  # range noise in metres, added only when everything is on together
IDEAL = "ideal"


def single(factor: str, level: int) -> str:
    return f"{factor}, {FACTORS[factor][2][level]}"


def everything(level: int) -> str:
    return f"everything at the {STRENGTHS[level]} strength"


CONDITIONS: dict[str, dict] = {IDEAL: {}}
for _factor, (_key, _values, _) in FACTORS.items():
    for _level, _value in enumerate(_values):
        CONDITIONS[single(_factor, _level)] = {_key: _value}
for _level in range(3):
    CONDITIONS[everything(_level)] = {**{key: values[_level] for key, values, _ in FACTORS.values()}, "range_noise": NOISE[_level]}

# Flown in this order, so the cells the predictions rest on are saved first.
ORDER = ([IDEAL, everything(0), everything(1)] + [single(f, 1) for f in FACTORS] + [everything(2)]
         + [single(f, 0) for f in FACTORS] + [single(f, 2) for f in FACTORS])
assert sorted(ORDER) == sorted(CONDITIONS)

FINAL, LAST, BEFORE, CLASSICAL = "final", "last", "before", "classical"
GROUPS = {FINAL: "Blocked-trained, chosen", LAST: "Blocked-trained, last snapshot", BEFORE: "Trained as before, chosen",
          CLASSICAL: "Classical pilot"}


def pilots(seeds: list[int], baseline_seeds: list[int], stand_in: str | None) -> list[tuple[str, str, int, str | None]]:
    """(group, label, run seed, policy file) for every pilot. The classical pilot has no file."""
    where = m13.folders("")
    arms, _ = m13.load(where, seeds, baseline_seeds)
    new, base = arms[m13.TRAINED], arms[m13.BASELINE]
    assert new is not None and base is not None, "the saved results of milestones 12 and 13 are needed to know which snapshots were chosen"
    chosen = m13.choose(new["val"], new["n_snap"])["Staged, both checks"]
    before = m13.choose(base["val"], base["n_snap"])["Best at density 0.50"]
    out = []
    for i, s in enumerate(new["seeds"]):
        out.append((FINAL, f"{FINAL}:{m10.name(s, int(chosen[i]) + 1)}", s, str(where["policies"] / f"{m10.name(s, int(chosen[i]) + 1)}.zip")))
        out.append((LAST, f"{LAST}:{m10.name(s, new['n_snap'])}", s, str(where["policies"] / f"{m10.name(s, new['n_snap'])}.zip")))
    for i, s in enumerate(base["seeds"]):
        out.append((BEFORE, f"{BEFORE}:{m10.name(s, int(before[i]) + 1)}", s, str(where["baseline_policies"] / f"{m10.name(s, int(before[i]) + 1)}.zip")))
    out.append((CLASSICAL, CLASSICAL, 0, None))
    if stand_in is not None:
        out = [(g, label, s, stand_in if path is not None else None) for g, label, s, path in out]
    return out


def fly_cell(group: str, pilot: str, run: int, policy_zip: str | None, density: str, condition: str, episodes: int, first_seed: int) -> dict:
    """One (pilot, density, condition). Runs in a worker process."""
    from forest_flight.env import ForestFlightEnv
    from forest_flight.evaluate import fly_forests
    from forest_flight.pilots import GapPilot
    from forest_flight.policy import load_policy

    env = ForestFlightEnv(density=DENSITIES[density], **CONDITIONS[condition])
    if policy_zip is None:
        records = fly_forests(env, episodes, pilot=GapPilot(env), first_seed=first_seed)
    else:
        records = fly_forests(env, episodes, policy=load_policy(policy_zip), first_seed=first_seed)
    return {
        "group": group, "pilot": pilot, "run": run, "density": density, "condition": condition,
        "episodes": episodes, "first_seed": first_seed,
        "success": [int(r["success"]) for r in records],
        "crashed": [int(r["crashed"]) for r in records],
        "out_of_bounds": [int(r["out_of_bounds"]) for r in records],
        "timed_out": [int(r["timed_out"]) for r in records],
    }


def load_results(results: Path) -> dict[tuple[str, str, str], dict]:
    cells = {}
    path = results / "results.jsonl"
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip():
                cell = json.loads(line)
                cells[(cell["pilot"], cell["density"], cell["condition"])] = cell
    return cells


def evaluate_all(args, results: Path) -> None:
    results.mkdir(parents=True, exist_ok=True)
    done = load_results(results)
    everyone = pilots(args.seeds, args.baseline_seeds, args.stand_in)
    missing = [path for _, _, _, path in everyone if path is not None and not Path(path).exists()]
    assert not missing, f"policy files not found, for example {missing[0]}"
    todo = [(g, label, s, path, d, c) for c in ORDER for d in DENSITIES for g, label, s, path in everyone
            if (label, d, c) not in done or done[(label, d, c)]["episodes"] != args.episodes or done[(label, d, c)]["first_seed"] != args.test_seed]
    if not todo:
        print("evaluation: nothing left to fly", flush=True)
        return
    print(f"evaluation: {len(todo)} cells on {args.workers} workers", flush=True)
    start = time.time()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(fly_cell, g, label, s, path, d, c, args.episodes, args.test_seed) for g, label, s, path, d, c in todo]
        for i, future in enumerate(as_completed(futures), 1):
            cell = future.result()
            with (results / "results.jsonl").open("a") as out:
                out.write(json.dumps(cell) + "\n")
            print(f"  [{i}/{len(todo)}] {cell['pilot']:<26} {cell['density']:<13} {cell['condition']:<34} "
                  f"{100 * np.mean(cell['success']):5.1f}%  ({(time.time() - start) / 60:.1f} min)", flush=True)


def tables(results: Path):
    """score[group][density][condition]: success in percent, one value per run (one value for the classical pilot)."""
    cells = load_results(results)
    score: dict = {g: {d: {} for d in DENSITIES} for g in GROUPS}
    for d in DENSITIES:
        for c in CONDITIONS:
            for g in GROUPS:
                rows = sorted((cell["run"], 100 * float(np.mean(cell["success"]))) for (p, dd, cc), cell in cells.items()
                              if cell["group"] == g and dd == d and cc == c)
                score[g][d][c] = np.array([v for _, v in rows])
    return score, cells


def se(x) -> float:
    x = np.asarray(x, dtype=float)
    return float(x.std(ddof=1) / np.sqrt(len(x))) if len(x) > 1 else float("nan")


def analyze(results: Path) -> None:
    score, cells = tables(results)
    sizes = {g: {len(score[g][d][c]) for d in DENSITIES for c in CONDITIONS} for g in GROUPS}
    if any(len(v) != 1 or 0 in v for v in sizes.values()):
        have = sum(len(score[g][d][c]) for g in GROUPS for d in DENSITIES for c in CONDITIONS)
        print(f"not complete yet: {have} cells saved")
        return
    n = len(score[FINAL][DENSE][IDEAL])
    episodes = next(iter(cells.values()))["episodes"]

    def mean(g, d, c) -> float:
        return float(score[g][d][c].mean())

    def drop(g, d, c) -> np.ndarray:
        return score[g][d][IDEAL] - score[g][d][c]

    lines = ["# Realism results", "",
             f"{n} policies in each learned group and the classical pilot, {episodes} forests per cell, forests from seed "
             f"{next(iter(cells.values()))['first_seed']:,}. Success rate in percent. No policy was retrained or chosen again for this test.", ""]
    for d in DENSITIES:
        lines += [f"## {d.capitalize()}", "",
                  "| Condition | " + " | ".join(GROUPS.values()) + " | Points the blocked-trained, chosen policy loses against ideal |",
                  "|---|" + "---|" * (len(GROUPS) + 1)]
        for c in [IDEAL] + [everything(k) for k in range(3)] + [single(f, k) for f in FACTORS for k in range(3)]:
            lost = "" if c == IDEAL else f"{drop(FINAL, d, c).mean():.1f} ({se(drop(FINAL, d, c)):.1f})"
            lines.append(f"| {c} | " + " | ".join(f"{mean(g, d, c):.1f}" for g in GROUPS) + f" | {lost} |")
        lines.append("")

    lines += ["## Chosen against last snapshot, the same ten runs", "",
              "| Condition | Density | Chosen minus last |", "|---|---|---|"]
    edge = {}
    for c in [IDEAL] + [everything(k) for k in range(3)]:
        for d in DENSITIES:
            diff = score[FINAL][d][c] - score[LAST][d][c]
            edge[(c, d)] = diff
            lines.append(f"| {c} | {d} | {diff.mean():+.1f} ({se(diff):.1f}) |")

    def verdict(ok: bool) -> str:
        return "Held" if ok else "Wrong"

    t1 = edge[(IDEAL, DENSE)]
    low_range, low_dense = mean(FINAL, IN_RANGE, everything(0)), drop(FINAL, DENSE, everything(0))
    mid_dense = drop(FINAL, DENSE, everything(1))
    t4 = edge[(everything(0), DENSE)]
    middle = {f: float(drop(FINAL, DENSE, single(f, 1)).mean()) for f in FACTORS}
    worst = max(middle, key=middle.get)
    mass_range, mass_dense = drop(FINAL, IN_RANGE, single("extra mass", 1)), drop(FINAL, DENSE, single("extra mass", 1))
    learned_loss = float(drop(FINAL, IN_RANGE, everything(1)).mean())
    classical_loss = float(drop(CLASSICAL, IN_RANGE, everything(1))[0])
    helped = [f for f in FACTORS if -drop(FINAL, DENSE, single(f, 2)).mean() > 2 * se(drop(FINAL, DENSE, single(f, 2)))]
    t2 = bool(low_range >= 90 and low_dense.mean() <= 10)
    lines += ["", "## Scorecard against docs/prereg_m14.md", "", "| Prediction | Verdict | Measured |", "|---|---|---|",
              f"| T1: on new forests in the ideal simulator the chosen snapshot beats the last one at density 0.80 by more than twice "
              f"its standard error | {verdict(t1.mean() > 2 * se(t1))} | {t1.mean():+.1f} ({se(t1):.1f}) |",
              f"| T2: everything at the low strength is survivable: at least 90% in range and no more than 10 points lost at density "
              f"0.80 | {verdict(t2)} | {low_range:.1f}% in range, {low_dense.mean():.1f} points lost |",
              f"| T3: everything at the middle strength is not: more than 15 points lost at density 0.80 | "
              f"{verdict(mid_dense.mean() > 15)} | {mid_dense.mean():.1f} points lost ({se(mid_dense):.1f}) |",
              f"| T4: choosing the snapshot still pays with everything at the low strength: chosen beats last at density 0.80 by more "
              f"than twice its standard error | {verdict(t4.mean() > 2 * se(t4))} | {t4.mean():+.1f} ({se(t4):.1f}) |",
              f"| T5: at the middle strength, sensor range costs the most at density 0.80 of the five factors | "
              f"{verdict(worst == 'sensor range')} | " + ", ".join(f"{f} {v:.1f}" for f, v in middle.items()) + " |",
              f"| T6: 10% extra mass is nearly free: no more than 3 points lost in range and 5 at density 0.80 | "
              f"{verdict(mass_range.mean() <= 3 and mass_dense.mean() <= 5)} | {mass_range.mean():.1f} and {mass_dense.mean():.1f} |",
              f"| T7: in range with everything at the middle strength, the learned policy loses more than the classical pilot | "
              f"{verdict(learned_loss > classical_loss)} | {learned_loss:.1f} against {classical_loss:.1f} points |",
              f"| T8: no factor at its high strength helps at density 0.80 by more than twice its standard error | "
              f"{verdict(not helped)} | " + ("none helps" if not helped else "helps: " + ", ".join(helped)) + " |",
              "", f"The result survives a mildly realistic simulator (T2): {'yes' if t2 else 'no'}. "
              f"Choosing the snapshot still pays there (T4): {'yes' if t4.mean() > 2 * se(t4) else 'no'}."]

    text = "\n".join(lines) + "\n"
    (results / "summary.md").write_text(text)
    print(text)
    print(f"saved {results / 'summary.md'}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, nargs="+", default=[3000 + 100 * i for i in range(10)], help="the blocked-trained runs")
    parser.add_argument("--baseline-seeds", type=int, nargs="+", default=[2000 + 100 * i for i in range(10)], help="the runs trained as before")
    parser.add_argument("--episodes", type=int, default=200, help="forests per cell")
    parser.add_argument("--test-seed", type=int, default=TEST_FORESTS)
    parser.add_argument("--workers", type=int, default=3, help="processes used for evaluation")
    parser.add_argument("--analyze", action="store_true", help="only rebuild the summary")
    parser.add_argument("--tag", default="", help="write to a separate folder, for trial runs of the script")
    parser.add_argument("--stand-in", default=None, help="for trial runs: fly this one policy file in place of every learned pilot")
    args = parser.parse_args()
    results = ROOT / "results" / ("realism" + (f"_{args.tag}" if args.tag else ""))

    if not args.analyze:
        start = time.time()
        evaluate_all(args, results)
        print(f"total time {(time.time() - start) / 3600:.2f} hours", flush=True)
    analyze(results)


if __name__ == "__main__":
    main()
