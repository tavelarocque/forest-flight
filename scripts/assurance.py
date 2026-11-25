"""Run-time assurance experiment: does flying ten policies as one tame the seed lottery?

    python scripts/assurance.py --tune       # choose monitor settings on TRAINING forests
    python scripts/assurance.py              # fly every arm on fresh held-out forests
    python scripts/assurance.py --analyze    # rebuild the summary from saved results

Arms, each flown on the same forests under the six census conditions:
    single:seed_K        one census policy alone (the baseline, ten of them)
    ensemble_mean        all ten policies, actions averaged
    ensemble_medoid      all ten policies, the most central member's action

The brake monitor (forest_flight/assurance.py) was tuned with --tune and rejected: it
lowered success under every setting tried. It is kept for reference and not flown here.

The forests are seeds 2,000,000 upward: never used for training, tuning, or any earlier
milestone. Everything is resumable, like scripts/census.py.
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
sys.path.insert(0, str(ROOT / "scripts"))
from census import CONDITIONS, POLICIES  # noqa: E402

RESULTS = ROOT / "results" / "assurance"
RESULTS_FILE = RESULTS / "results.jsonl"
FRESH_FORESTS = 2_000_000
SEEDS = list(range(10))
# The least harmful of the six monitor settings tried on training forests. Kept so that
# --tune and the monitored arm can be rerun. It is not part of the held-out experiment.
MONITOR = {"corridor": 0.10, "margin": 0.0}


def arms() -> list[str]:
    # The brake monitor was rejected at the tuning stage (it lowered success under every
    # setting tried, see docs/prereg_m7.md), so it is not flown on the held-out forests.
    return [f"single:seed_{k}" for k in SEEDS] + ["ensemble_mean", "ensemble_medoid"]


def fly_cell(arm: str, condition: str, episodes: int, first_seed: int, monitor_kwargs: dict | None = None) -> dict:
    from forest_flight.assurance import BrakeMonitor, Ensemble, fly_forests_assured, load_fast_policy
    from forest_flight.env import ForestFlightEnv

    env = ForestFlightEnv(**CONDITIONS[condition])
    name, _, member = arm.partition(":")
    if name.startswith("ensemble"):
        mode = "medoid" if "medoid" in name else "mean"
        policy = Ensemble([load_fast_policy(POLICIES / f"seed_{k}.zip") for k in SEEDS], mode=mode)
    else:
        policy = load_fast_policy(POLICIES / f"{member}.zip")
    monitor = None
    if name == "monitored" or name.endswith("+monitor"):
        monitor = BrakeMonitor(env, **(monitor_kwargs or MONITOR))
    records = fly_forests_assured(env, episodes, policy, monitor, first_seed=first_seed)
    out = {"arm": arm, "condition": condition, "episodes": episodes, "first_seed": first_seed}
    for key in ("success", "crashed", "out_of_bounds", "timed_out"):
        out[key] = [int(r[key]) for r in records]
    out["time"] = [round(r["time"], 3) for r in records]
    out["interventions"] = [r["interventions"] for r in records]
    out["brake_fraction"] = [round(r["brake_fraction"], 4) for r in records]
    out["disagreement"] = [round(r["disagreement"], 5) for r in records]
    return out


def load_results() -> dict[tuple[str, str], dict]:
    cells = {}
    if RESULTS_FILE.exists():
        for line in RESULTS_FILE.read_text().splitlines():
            if line.strip():
                cell = json.loads(line)
                cells[(cell["arm"], cell["condition"])] = cell
    return cells


def run(episodes: int, workers: int) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    done = load_results()
    todo = [(a, c) for a in arms() for c in CONDITIONS if (a, c) not in done]
    print(f"{len(todo)} cells of {episodes} forests on {workers} workers", flush=True)
    start = time.time()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(fly_cell, a, c, episodes, FRESH_FORESTS) for a, c in todo]
        for i, future in enumerate(as_completed(futures), 1):
            cell = future.result()
            with RESULTS_FILE.open("a") as out:
                out.write(json.dumps(cell) + "\n")
            print(f"  [{i}/{len(todo)}] {cell['arm']:<22} {cell['condition']:<38} "
                  f"{100 * np.mean(cell['success']):5.1f}%  ({(time.time() - start) / 60:.1f} min)", flush=True)


def tune(workers: int) -> None:
    """Pick the monitor's two settings on training forests only (seeds 0 to 99)."""
    grid = [{"corridor": c, "margin": m} for c in (0.15, 0.25) for m in (0.10, 0.30)]
    conditions = ["density 0.15 (in training range)", "density 0.50"]
    jobs = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for seed in (0, 1, 2):
            for cond in conditions:
                jobs.append((None, seed, cond, pool.submit(fly_cell, f"single:seed_{seed}", cond, 100, 0)))
                for setting in grid:
                    jobs.append((setting, seed, cond,
                                 pool.submit(fly_cell, f"monitored:seed_{seed}", cond, 100, 0, setting)))
        rows: dict[str, dict[str, list[float]]] = {}
        for setting, seed, cond, future in jobs:
            key = "no monitor" if setting is None else f"corridor {setting['corridor']}, margin {setting['margin']}"
            cell = future.result()
            rows.setdefault(key, {}).setdefault(cond, []).append(100 * float(np.mean(cell["success"])))
            rows[key].setdefault("time " + cond, []).append(float(np.mean(cell["time"])))
    print("Tuning on 100 TRAINING forests, mean over seeds 0, 1 and 2")
    print(f"{'setting':<30}{'success 0.15':>14}{'success 0.50':>14}{'time 0.15':>11}{'time 0.50':>11}")
    for key, r in rows.items():
        print(f"{key:<30}{np.mean(r[conditions[0]]):>14.1f}{np.mean(r[conditions[1]]):>14.1f}"
              f"{np.mean(r['time ' + conditions[0]]):>11.2f}{np.mean(r['time ' + conditions[1]]):>11.2f}")


def analyze() -> None:
    from forest_flight.stats import auc, paired_counts, wilson_interval

    cells = load_results()
    if not cells:
        print("no results yet")
        return

    def rate(arm, cond):
        return 100 * float(np.mean(cells[(arm, cond)]["success"])) if (arm, cond) in cells else float("nan")

    lines = ["# Run-time assurance results: ensembles", "",
             "Success rate in percent on 200 fresh held-out forests per cell (forest seeds from "
             "2,000,000), the same forests for every arm in a row.", "",
             "## Ensemble against its members", "",
             "| Condition | Single: worst | Single: median | Single: best | Ensemble mean | 95% interval | "
             "Ensemble medoid | Members the mean ensemble beats |",
             "|---|---|---|---|---|---|---|---|"]
    for cond in CONDITIONS:
        single = np.array([rate(f"single:seed_{k}", cond) for k in SEEDS])
        mean = rate("ensemble_mean", cond)
        interval = "-"
        if ("ensemble_mean", cond) in cells:
            c = cells[("ensemble_mean", cond)]
            lo, hi = wilson_interval(int(sum(c["success"])), c["episodes"])
            interval = f"{100 * lo:.1f} to {100 * hi:.1f}"
        lines.append(f"| {cond} | {np.nanmin(single):.1f} | {np.nanmedian(single):.1f} | {np.nanmax(single):.1f} | "
                     f"{mean:.1f} | {interval} | {rate('ensemble_medoid', cond):.1f} | "
                     f"{int((mean > single).sum())} of {int((~np.isnan(single)).sum())} |")

    lines += ["", "## Forest by forest", "",
              "Pooled over the ten members: forests where only the mean ensemble succeeded, and "
              "forests where only the single member did.", "",
              "| Condition | Only the ensemble succeeded | Only the member succeeded |", "|---|---|---|"]
    for cond in CONDITIONS:
        if ("ensemble_mean", cond) not in cells:
            continue
        only_e = only_s = 0
        for k in SEEDS:
            if (f"single:seed_{k}", cond) in cells:
                _, a, b, _ = paired_counts(cells[("ensemble_mean", cond)]["success"],
                                           cells[(f"single:seed_{k}", cond)]["success"])
                only_e, only_s = only_e + a, only_s + b
        lines.append(f"| {cond} | {only_e} | {only_s} |")

    lines += ["", "## Disagreement between members as a warning signal", "",
              "Disagreement is the spread of the ten members' actions, averaged over a flight of the "
              "mean ensemble. The last column asks whether flights that failed had higher disagreement "
              "than flights that succeeded: 0.5 is no better than a coin, 1.0 is perfect.", "",
              "| Condition | Mean disagreement | On successful flights | On failed flights | Failure prediction (AUC) |",
              "|---|---|---|---|---|"]
    for cond in CONDITIONS:
        if ("ensemble_mean", cond) not in cells:
            continue
        c = cells[("ensemble_mean", cond)]
        d, ok = np.array(c["disagreement"]), np.array(c["success"], dtype=bool)
        fail = f"{d[~ok].mean():.3f}" if (~ok).any() else "-"
        score = auc(d, ~ok)
        shown = "-" if np.isnan(score) else f"{score:.2f} ({int((~ok).sum())} failures)"
        lines.append(f"| {cond} | {d.mean():.3f} | {d[ok].mean():.3f} | {fail} | {shown} |")

    def mean_time(arm, cond):
        if (arm, cond) not in cells:
            return float("nan")
        cell = cells[(arm, cond)]
        times = [t for t, ok in zip(cell["time"], cell["success"]) if ok]
        return float(np.mean(times)) if times else float("nan")

    lines += ["", "## Flight time on successful flights (seconds)", "",
              "| Condition | Single, mean over seeds | Ensemble mean | Ensemble medoid |", "|---|---|---|---|"]
    for cond in CONDITIONS:
        lines.append(f"| {cond} | {np.nanmean([mean_time(f'single:seed_{k}', cond) for k in SEEDS]):.2f} | "
                     f"{mean_time('ensemble_mean', cond):.2f} | {mean_time('ensemble_medoid', cond):.2f} |")

    text = "\n".join(lines) + "\n"
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "summary.md").write_text(text)
    print(text)
    print(f"saved {(RESULTS / 'summary.md').relative_to(ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tune", action="store_true")
    parser.add_argument("--analyze", action="store_true")
    parser.add_argument("--episodes", type=int, default=200)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    if args.tune:
        tune(args.workers)
        return
    if not args.analyze:
        run(args.episodes, args.workers)
    analyze()


if __name__ == "__main__":
    main()
