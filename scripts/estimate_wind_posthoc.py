"""Exploratory checks on milestone 19, written after the results existed.

    python scripts/estimate_wind_posthoc.py            # read the saved results, write posthoc.md
    python scripts/estimate_wind_posthoc.py --sweep    # first fly the smoothing check, then write posthoc.md

None of this was pre-registered. Everything here is labelled exploratory in
results/estimate_wind/posthoc.md and is not a result of the milestone.

The smoothing check flies the ten told policies on forests never used before (from seed
24,000,000), with a velocity error of 0.02 m/s and three smoothing times, plus the true
wind on the same forests for a paired comparison. It asks whether the miss on E4 came
from the smoothing time chosen before the run.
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
import estimate_wind as m19  # noqa: E402
import lag_training as m15  # noqa: E402

SWEEP_FORESTS = 24_000_000
SMOOTHING = (0.1, 0.2, 0.4)
SWEEP_CELLS = (m19.WIND10, m19.WIND20)
TOLD_SEEDS = m19.M18_SEEDS[m19.TOLD]


def sweep_mode(smoothing: float) -> str:
    return f"noise 2, {smoothing:.1f} s"


def fly_sweep_cell(name: str, path: str, mode: str, cell: str, episodes: int, first_seed: int) -> dict:
    """One cell of the smoothing check. Runs in a worker process, so the setting is added here."""
    if mode != m19.TRUTH:
        m19.ESTIMATORS[mode] = (0.02, float(mode.split(", ")[1].split(" ")[0]))
    return m19.fly_cell(m19.TOLD, name, path, mode, cell, episodes, first_seed)


def run_sweep(where: Path, told: list[tuple[str, str]], episodes: int, workers: int) -> None:
    lock = m10.only_one_copy(ROOT / "runs" / "estimate_wind_sweep")
    path = where / "sweep.jsonl"
    done = set()
    if path.exists():
        done = {(r["pilot"], r["cell"]) for r in map(json.loads, filter(str.strip, path.read_text().splitlines()))}
    modes = [m19.TRUTH] + [sweep_mode(s) for s in SMOOTHING]
    todo = [(n, p, mode, c) for n, p in told for mode in modes for c in SWEEP_CELLS if (f"{n} [{mode}]", c) not in done]
    print(f"flying {len(todo)} cells on {workers} workers", flush=True)
    start = time.time()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(fly_sweep_cell, n, p, mode, c, episodes, SWEEP_FORESTS) for n, p, mode, c in todo]
        for i, future in enumerate(as_completed(futures), 1):
            row = future.result()
            with path.open("a") as out:
                out.write(json.dumps(row) + "\n")
            print(f"  [{i}/{len(todo)}] {row['pilot']:<34} {row['cell']:<24} {100 * np.mean(row['success']):5.1f}%  "
                  f"({(time.time() - start) / 60:.1f} min)", flush=True)
    lock.close()


def analyze(where: Path, policies: dict) -> str:
    se = m15.se
    rows = m10.load_results(where)
    told = [n for n, _ in policies[m19.TOLD]]

    def flights(name, mode, cell, field="success"):
        return np.array(rows[(f"{name} [{mode}]", cell)][field])

    def score(names, mode, cell):
        return np.array([100 * flights(n, mode, cell).mean() for n in names])

    out = ["# Milestone 19: exploratory checks", "",
           "Written after the results existed. None of this was pre-registered and none of it is a result of the milestone.", ""]

    # 1. Calm air: blank and truth are the same input, so the flights must be the same.
    same = all(np.array_equal(flights(n, m19.BLANK, m19.CALM), flights(n, m19.TRUTH, m19.CALM)) for n in told)
    out += ["## 1. A check on the plumbing", "",
            "In calm air the true wind is zero, so a told policy with its input left blank sees exactly what it sees when told "
            f"the truth. Its flights should be identical, forest by forest. All 2,000 identical: {'yes' if same else 'no'}.", ""]
    changed = {mode: sum(int((flights(n, mode, m19.CALM) != flights(n, m19.TRUTH, m19.CALM)).sum()) for n in told)
               for mode in (m19.EXACT, m19.NOISE2, m19.NOISE5)}
    out += ["With the estimate in calm air the input is not exactly zero, and some flights end differently. Out of 2,000: "
            + ", ".join(f"{m19.INPUT_LABEL[k]} {v}" for k, v in changed.items())
            + ". The success rates still agree within about a point, so these are flights that were close either way.", ""]

    # 2. How flights end.
    out += ["## 2. How flights end at density 0.80", "",
            "Share of the 2,000 flights of the told policies (4,000 for the ordinary group), in percent.", "",
            "| Policies | Wind input | Wind | Success | Crash | Out of bounds | Timed out |", "|---|---|---|---|---|---|---|"]
    for cell in (m19.WIND10, m19.WIND20):
        for group, mode in [(m19.TOLD, m) for m in m19.ESTIMATORS] + [(m19.BASE, m19.PLAIN), (m19.HISTORY, m19.PLAIN)]:
            names = [n for n, _ in policies[group]]
            f = {k: np.concatenate([flights(n, mode, cell, k) for n in names]) for k in ("success", "crashed", "out_of_bounds", "timed_out")}
            label = {m19.TOLD: "trained with the wind", m19.BASE: "ordinary", m19.HISTORY: "velocity history"}[group]
            out.append(f"| {label} | {m19.INPUT_LABEL.get(mode, 'none')} | {cell.split(', ')[1]} | " + " | ".join(f"{100 * f[k].mean():.1f}" for k in f) + " |")
    out.append("")

    # 3. Paired flips.
    out += ["## 3. Which flights the estimate loses", "",
            "Forest by forest against the same policy told the truth. Lost: succeeded with the truth and failed with the estimate. "
            "Won: the other way. Out of 2,000 flights.", "", "| Wind input | Wind | Lost | Won | Net |", "|---|---|---|---|---|"]
    for cell in (m19.WIND10, m19.WIND20):
        for mode in (m19.EXACT, m19.NOISE2, m19.NOISE5, m19.BLANK):
            lost = sum(int(((flights(n, m19.TRUTH, cell) == 1) & (flights(n, mode, cell) == 0)).sum()) for n in told)
            won = sum(int(((flights(n, m19.TRUTH, cell) == 0) & (flights(n, mode, cell) == 1)).sum()) for n in told)
            out.append(f"| {m19.INPUT_LABEL[mode]} | {cell.split(', ')[1]} | {lost} | {won} | {won - lost:+d} |")
    out.append("")

    # 4. Error of the estimate against loss of success.
    out += ["## 4. Estimate error against what it costs", "",
            "Each row is one input and condition at density 0.80, means over the ten told policies.", "",
            "| Wind input | Condition | Mean error, share of weight | Success against the truth |", "|---|---|---|---|"]
    pairs = []
    for mode in (m19.EXACT, m19.NOISE2, m19.NOISE5):
        for cell in (m19.CALM, m19.WIND10, m19.WIND20, m19.LAG110):
            err = float(np.mean([rows[(f"{n} [{mode}]", cell)]["wind_error"] for n in told]))
            diff = score(told, mode, cell) - score(told, m19.TRUTH, cell)
            pairs.append((err, diff.mean()))
            out.append(f"| {m19.INPUT_LABEL[mode]} | {cell.split(', ', 1)[1]} | {err:.3f} | {diff.mean():+.1f} ({se(diff):.1f}) |")
    e, d = np.array(pairs).T
    out += ["", f"Rank correlation between error and loss over these twelve rows: {_spearman(e, -d):+.2f}. "
            "The exact estimate with motors at 110 ms has the largest error of the exact rows (the motor model is wrong) and loses nothing, "
            "so the size of the error alone does not set the loss.", ""]

    # 5. Per policy.
    out += ["## 5. Policy by policy at 20% wind, density 0.80", "", "| Policy | Truth | Exact | Error 0.02 | Error 0.05 | Blank |", "|---|---|---|---|---|---|"]
    for n in told:
        out.append(f"| {n} | " + " | ".join(f"{100 * flights(n, mode, m19.WIND20).mean():.1f}" for mode in (m19.TRUTH, m19.EXACT, m19.NOISE2, m19.NOISE5, m19.BLANK)) + " |")
    worse = sum(1 for n in told if flights(n, m19.NOISE5, m19.WIND20).mean() < flights(n, m19.TRUTH, m19.WIND20).mean())
    above = sum(1 for n in told if flights(n, m19.NOISE5, m19.WIND20).mean() > score([b for b, _ in policies[m19.BASE]], m19.PLAIN, m19.WIND20).mean() / 100)
    out += ["", f"With a velocity error of 0.05 m/s, {worse} of 10 policies score below their own truth at 20% wind, and {above} of 10 "
            "score above the ordinary group's mean.", ""]

    # 6. Replication of milestone 18.
    m18 = {(m19.TOLD, m19.TRUTH): (70.0, 68.3, 61.5), (m19.BASE, m19.PLAIN): (69.3, 59.5, 38.2), (m19.HISTORY, m19.PLAIN): (76.1, 68.5, 46.4)}
    out += ["## 6. The same policies on new forests", "",
            "Milestone 18 test forests (from seed 20,000,000) against these (from 22,000,000), density 0.80.", "",
            "| Policies | Calm | Wind 10% | Wind 20% |", "|---|---|---|---|"]
    for (group, mode), old in m18.items():
        names = [n for n, _ in policies[group]]
        new = [score(names, mode, c).mean() for c in (m19.CALM, m19.WIND10, m19.WIND20)]
        label = {m19.TOLD: "told the true wind", m19.BASE: "ordinary", m19.HISTORY: "velocity history"}[group]
        out.append(f"| {label} | " + " | ".join(f"{o:.1f} then {v:.1f}" for o, v in zip(old, new)) + " |")
    out.append("")

    # 7. Smoothing check.
    sweep = where / "sweep.jsonl"
    if sweep.exists():
        srows = {}
        for line in sweep.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                srows[(r["pilot"], r["cell"])] = r
        modes = [m19.TRUTH] + [sweep_mode(s) for s in SMOOTHING]
        if all((f"{n} [{mode}]", c) in srows for n in told for mode in modes for c in SWEEP_CELLS):
            first = next(iter(srows.values()))
            out += ["## 7. Smoothing time, on new forests", "",
                    f"Flown after the results, on {first['episodes']} forests a cell from seed {first['first_seed']:,}, never used before. "
                    "Velocity error 0.02 m/s. Success against the same policy told the truth on the same forests, mean over the ten policies.", "",
                    "| Smoothing | Wind 10% | Wind 20% | Mean error at 10% | Mean error at 20% |", "|---|---|---|---|---|"]
            truth = {c: np.array([100 * np.mean(srows[(f"{n} [{m19.TRUTH}]", c)]["success"]) for n in told]) for c in SWEEP_CELLS}
            out.append("| told the truth | " + " | ".join(f"{truth[c].mean():.1f}%" for c in SWEEP_CELLS) + " | | |")
            for s in SMOOTHING:
                mode = sweep_mode(s)
                diffs = {c: np.array([100 * np.mean(srows[(f"{n} [{mode}]", c)]["success"]) for n in told]) - truth[c] for c in SWEEP_CELLS}
                errs = {c: np.mean([srows[(f"{n} [{mode}]", c)]["wind_error"] for n in told]) for c in SWEEP_CELLS}
                out.append(f"| {s:.1f} s | " + " | ".join(f"{diffs[c].mean():+.1f} ({se(diffs[c]):.1f})" for c in SWEEP_CELLS)
                           + " | " + " | ".join(f"{errs[c]:.3f}" for c in SWEEP_CELLS) + " |")
            out.append("")
    return "\n".join(out) + "\n"


def _spearman(a, b) -> float:
    ra, rb = np.argsort(np.argsort(a)), np.argsort(np.argsort(b))
    return float(np.corrcoef(ra, rb)[0, 1])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sweep", action="store_true", help="fly the smoothing check first")
    parser.add_argument("--episodes", type=int, default=200)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    where = ROOT / "results" / "estimate_wind"
    policies = m19.chosen_policies()
    if args.sweep:
        run_sweep(where, policies[m19.TOLD], args.episodes, args.workers)
    text = analyze(where, policies)
    (where / "posthoc.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
