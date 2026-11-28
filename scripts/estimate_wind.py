"""A wind estimate in place of the true wind: how much of the gain survives?

    python scripts/estimate_wind.py              # fly every cell, summarise
    python scripts/estimate_wind.py --analyze    # only rebuild the summary

Milestone 18 trained ten policies that are told the wind force exactly, and they lose
almost nothing to wind. No vehicle is told the wind. This milestone gives those same ten
policies, with no retraining, a wind input worked out from what they already sense
(forest_flight/estimator.py), and measures how much of the gain is left.

Nothing is trained. The ten policies are the snapshots milestone 18 chose. Each flies
the same new forests five times, with its wind input filled five ways:

    truth      the true wind, as in milestone 18. The ceiling.
    exact      the estimate, worked out from the exact velocity the policy sees
    noise 2    the estimate, from a velocity with an error of 0.02 m/s on every reading
    noise 5    the estimate, from a velocity with an error of 0.05 m/s on every reading
    blank      zero. What these policies do when told nothing.

The twenty ordinary policies and the ten velocity-history policies of milestone 18 fly
the same forests as references. Test forests start at seed 22,000,000.

The predictions and bars are fixed in docs/prereg_m19.md.

Resumable: a saved cell is not flown again. A second copy refuses to start.

Outputs:
    results/estimate_wind/results.jsonl     one line per (policy, input, cell)
    results/estimate_wind/summary.md        tables and the scorecard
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
import sense_wind as m18  # noqa: E402

TEST_FORESTS = 22_000_000
LAG = 0.07
BASE, HISTORY, TOLD = m18.BASE, m18.HISTORY, m18.SHOWN
TRUTH, EXACT, NOISE2, NOISE5, BLANK, PLAIN = "truth", "exact", "noise 2", "noise 5", "blank", "plain"
# how the wind input of a told policy is filled: (velocity error in m/s, smoothing in s). None means no estimator.
ESTIMATORS = {TRUTH: None, EXACT: (0.0, 0.0), NOISE2: (0.02, 0.2), NOISE5: (0.05, 0.4), BLANK: None}
INPUT_LABEL = {TRUTH: "told the true wind", EXACT: "estimate, exact velocity", NOISE2: "estimate, velocity error 0.02 m/s",
               NOISE5: "estimate, velocity error 0.05 m/s", BLANK: "told nothing"}
CALM, WIND10, WIND20, LAG110, SPARSE = ("density 0.80, no wind", "density 0.80, wind 10%", "density 0.80, wind 20%",
                                        "density 0.80, wind 10%, lag 110 ms", "density 0.15, wind 10%")
CELLS = {
    CALM: {"density": 0.80, "motor_lag": LAG},
    WIND10: {"density": 0.80, "motor_lag": LAG, "wind": 0.10},
    WIND20: {"density": 0.80, "motor_lag": LAG, "wind": 0.20},
    LAG110: {"density": 0.80, "motor_lag": 0.11, "wind": 0.10},
    SPARSE: {"density": 0.15, "motor_lag": LAG, "wind": 0.10},
}
M18_SEEDS = {BASE: [7000 + 100 * i for i in range(10)] + [8000 + 100 * i for i in range(10)],
             HISTORY: [9000 + 100 * i for i in range(10)], TOLD: [10000 + 100 * i for i in range(10)]}


def chosen_policies() -> dict[str, list[tuple[str, str]]]:
    """The snapshot milestone 18 chose from every run: group -> [(name, path)]."""
    arms, _ = m18.load(ROOT / "results" / "sense_wind", M18_SEEDS, 10)
    assert all(v is not None for v in arms.values()), "milestone 18 results are needed to know which snapshots it chose"
    out = {}
    for arm, seeds in M18_SEEDS.items():
        picks = m15.choose(arms[arm]["val"], 10)["Chosen"]
        out[arm] = []
        for seed, k in zip(seeds, picks):
            folder = "sense_wind" if arm != BASE else "wind_training" if seed < 8000 else "long_training"
            out[arm].append((m10.name(seed, int(k) + 1), str(ROOT / "policies" / folder / f"{m10.name(seed, int(k) + 1)}.zip")))
    return out


def jobs_for(policies: dict[str, list[tuple[str, str]]]) -> list[tuple[str, str, str, str, str]]:
    """Every (group, policy name, path, input, cell) to fly."""
    out = []
    for group, entries in policies.items():
        for name, path in entries:
            for mode in (ESTIMATORS if group == TOLD else (PLAIN,)):
                out += [(group, name, path, mode, cell) for cell in CELLS]
    return out


def fly_cell(group: str, name: str, path: str, mode: str, cell: str, episodes: int, first_seed: int) -> dict:
    """One (policy, input, cell). Runs in a worker process."""
    from forest_flight.env import ForestFlightEnv
    from forest_flight.estimator import WindEstimator
    from forest_flight.policy import load_policy

    policy = load_policy(path)
    env = ForestFlightEnv(**CELLS[cell], **m18.ARMS[group]["fly"])
    setting = ESTIMATORS.get(mode)
    estimator = WindEstimator(motor_lag=LAG, velocity_noise=setting[0], smoothing=setting[1]) if setting else None
    outcomes = {"success": [], "crashed": [], "out_of_bounds": [], "timed_out": []}
    errors = []
    for k in range(episodes):
        forest = first_seed + k
        obs, _ = env.reset(seed=forest, options={"forest_seed": forest})
        if estimator is not None:
            estimator.reset(forest)
        flight_error = []
        while True:
            if group == TOLD and mode != TRUTH:
                seen = obs.copy()
                if estimator is not None:
                    estimate = estimator.update(obs)  # reads velocity, tilt, spin and the last command, never the wind entries
                    flight_error.append(float(np.linalg.norm(estimate - obs[-3:])))
                    seen[-3:] = estimate
                else:
                    seen[-3:] = 0.0
                action = policy(seen)
            else:
                action = policy(obs)
            obs, _, terminated, truncated, info = env.step(action)
            if terminated or truncated:
                break
        outcomes["success"].append(int(info["is_success"]))
        outcomes["crashed"].append(int(info["crashed"]))
        outcomes["out_of_bounds"].append(int(info["out_of_bounds"]))
        outcomes["timed_out"].append(int(truncated))
        if flight_error:
            errors.append(float(np.mean(flight_error)))
    return {"pilot": f"{name} [{mode}]", "group": group, "name": name, "mode": mode, "cell": cell, "episodes": episodes, "first_seed": first_seed,
            **outcomes, "wind_error": float(np.mean(errors)) if errors else None}


def evaluate_all(args, results: Path, policies: dict) -> None:
    results.mkdir(parents=True, exist_ok=True)
    done = m10.load_results(results)
    for _, _, path, _, _ in jobs_for(policies):
        assert Path(path).exists(), f"snapshot not found: {path}"
    todo = [j for j in jobs_for(policies) if (f"{j[1]} [{j[3]}]", j[4]) not in done
            or done[(f"{j[1]} [{j[3]}]", j[4])]["episodes"] != args.episodes or done[(f"{j[1]} [{j[3]}]", j[4])]["first_seed"] != args.test_seed]
    if not todo:
        print("nothing left to fly", flush=True)
        return
    print(f"flying {len(todo)} cells on {args.workers} workers", flush=True)
    start = time.time()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(fly_cell, g, n, p, mode, cell, args.episodes, args.test_seed) for g, n, p, mode, cell in todo]
        for i, future in enumerate(as_completed(futures), 1):
            row = future.result()
            with (results / "results.jsonl").open("a") as out:
                out.write(json.dumps(row) + "\n")
            print(f"  [{i}/{len(todo)}] {row['pilot']:<26} {row['cell']:<36} {100 * np.mean(row['success']):5.1f}%  "
                  f"({(time.time() - start) / 60:.1f} min)", flush=True)


def load(results: Path, policies: dict):
    """Scores in percent: (group, input) -> cell -> one value per policy. None if anything is missing."""
    rows = m10.load_results(results)
    if any((f"{n} [{mode}]", cell) not in rows for _, n, _, mode, cell in jobs_for(policies)):
        return None, rows
    table = {}
    for group, entries in policies.items():
        for mode in (ESTIMATORS if group == TOLD else (PLAIN,)):
            table[(group, mode)] = {cell: np.array([100 * float(np.mean(rows[(f"{n} [{mode}]", cell)]["success"])) for n, _ in entries])
                                    for cell in CELLS}
    return table, rows


def analyze(results: Path, policies: dict) -> None:
    se, gap = m15.se, m15.gap
    table, rows = load(results, policies)
    if table is None:
        print("not complete yet: some cells still to fly")
        return
    base, hist = table[(BASE, PLAIN)], table[(HISTORY, PLAIN)]
    told = {mode: table[(TOLD, mode)] for mode in ESTIMATORS}
    n_told = len(policies[TOLD])

    def cost(scores, wind=WIND10):
        return scores[CALM] - scores[wind]

    lines = ["# A wind estimate in place of the true wind: results", "",
             f"Nothing was trained. {n_told} policies that were trained with the true wind as an input, flown with that input filled five ways. "
             f"{len(policies[BASE])} ordinary policies and {len(policies[HISTORY])} velocity-history policies fly the same forests for reference. "
             f"All are the snapshots milestone 18 chose. {next(iter(rows.values()))['episodes']} forests per cell. Success rate in percent, mean "
             "over the policies of a group. 70 ms of motor lag unless stated. Wind is a share of the vehicle's weight. The estimator always "
             "assumes 70 ms of motor lag.", "",
             "## Success", "", "| Policies | Wind input | " + " | ".join(CELLS) + " |", "|---|---|" + "---|" * len(CELLS)]
    for mode in ESTIMATORS:
        lines.append(f"| trained with the wind | {INPUT_LABEL[mode]} | " + " | ".join(f"{told[mode][c].mean():.1f}" for c in CELLS) + " |")
    lines.append("| ordinary | none | " + " | ".join(f"{base[c].mean():.1f}" for c in CELLS) + " |")
    lines.append("| velocity history | none | " + " | ".join(f"{hist[c].mean():.1f}" for c in CELLS) + " |")

    lines += ["", "## Against the true wind, the same policies and forests", "",
              "Mean of the differences policy by policy, with its standard error.", "",
              "| Wind input | " + " | ".join(CELLS) + " |", "|---|" + "---|" * len(CELLS)]
    for mode in (EXACT, NOISE2, NOISE5, BLANK):
        lines.append(f"| {INPUT_LABEL[mode]} | " + " | ".join(f"{(told[mode][c] - told[TRUTH][c]).mean():+.1f} ({se(told[mode][c] - told[TRUTH][c]):.1f})" for c in CELLS) + " |")

    lines += ["", "## What wind costs", "", "The score in calm air minus the score in wind, at density 0.80, for the same policies with the same input.", "",
              "| Policies | Wind input | Calm | Cost of a 10% wind | Cost of a 20% wind |", "|---|---|---|---|---|"]
    for mode in ESTIMATORS:
        lines.append(f"| trained with the wind | {INPUT_LABEL[mode]} | {told[mode][CALM].mean():.1f} | {cost(told[mode]).mean():.1f} ({se(cost(told[mode])):.1f}) | "
                     f"{cost(told[mode], WIND20).mean():.1f} ({se(cost(told[mode], WIND20)):.1f}) |")
    for label, scores in (("ordinary", base), ("velocity history", hist)):
        lines.append(f"| {label} | none | {scores[CALM].mean():.1f} | {cost(scores).mean():.1f} ({se(cost(scores)):.1f}) | "
                     f"{cost(scores, WIND20).mean():.1f} ({se(cost(scores, WIND20)):.1f}) |")

    lines += ["", "## How far the estimate is from the truth", "",
              "Mean distance between the estimate and the true wind during the flights, as a share of weight.", "",
              "| Wind input | " + " | ".join(CELLS) + " |", "|---|" + "---|" * len(CELLS)]
    for mode in (EXACT, NOISE2, NOISE5):
        lines.append(f"| {INPUT_LABEL[mode]} | " + " | ".join(
            f"{np.mean([rows[(f'{n} [{mode}]', c)]['wind_error'] for n, _ in policies[TOLD]]):.3f}" for c in CELLS) + " |")

    def verdict(ok: bool) -> str:
        return "Held" if ok else "Wrong"

    d = {mode: {c: told[mode][c] - told[TRUTH][c] for c in CELLS} for mode in (EXACT, NOISE2, NOISE5, BLANK)}
    e8 = gap(told[TRUTH][WIND20], base[WIND20])
    blank_base = gap(told[BLANK][WIND20], base[WIND20])
    n5_base = gap(told[NOISE5][WIND20], base[WIND20])
    e1 = bool(abs(d[EXACT][WIND10].mean()) <= 2 and abs(d[EXACT][WIND20].mean()) <= 2)
    e5, e6 = bool(n5_base[0] >= 10), bool(d[NOISE5][CALM].mean() >= -4)
    kept = told[NOISE5][WIND20] - told[BLANK][WIND20]  # the same policies and forests, with the noisy estimate and with nothing
    vs_hist = {c: gap(told[NOISE2][c], hist[c]) for c in (CALM, WIND10, WIND20)}
    lines += ["", "## Scorecard against docs/prereg_m19.md", "", "| Prediction | Verdict | Measured |", "|---|---|---|",
              f"| E1: the estimate from an exact velocity matches the true wind within 2 points at 10% and at 20% wind | {verdict(e1)} | "
              f"{d[EXACT][WIND10].mean():+.1f} ({se(d[EXACT][WIND10]):.1f}) and {d[EXACT][WIND20].mean():+.1f} ({se(d[EXACT][WIND20]):.1f}) |",
              f"| E2: told nothing, these policies lose at least 15 points at 20% wind | {verdict(d[BLANK][WIND20].mean() <= -15)} | "
              f"{d[BLANK][WIND20].mean():+.1f} ({se(d[BLANK][WIND20]):.1f}): {told[BLANK][WIND20].mean():.1f}% against {told[TRUTH][WIND20].mean():.1f}% |",
              f"| E3: told nothing, they are no more than 5 points above the ordinary policies at 20% wind | {verdict(blank_base[0] <= 5)} | "
              f"{blank_base[0]:+.1f} ({blank_base[1]:.1f}): ordinary {base[WIND20].mean():.1f}% |",
              f"| E4: with a velocity error of 0.02 m/s the estimate is within 3 points of the true wind at 10% wind and within 5 at 20% | "
              f"{verdict(d[NOISE2][WIND10].mean() >= -3 and d[NOISE2][WIND20].mean() >= -5)} | "
              f"{d[NOISE2][WIND10].mean():+.1f} ({se(d[NOISE2][WIND10]):.1f}) and {d[NOISE2][WIND20].mean():+.1f} ({se(d[NOISE2][WIND20]):.1f}) |",
              f"| E5: with a velocity error of 0.05 m/s the estimate still beats the ordinary policies by at least 10 points at 20% wind | "
              f"{verdict(e5)} | {n5_base[0]:+.1f} ({n5_base[1]:.1f}): {told[NOISE5][WIND20].mean():.1f}% |",
              f"| E6: that noisier estimate costs no more than 4 points in calm air, where the true wind is zero | {verdict(e6)} | "
              f"{d[NOISE5][CALM].mean():+.1f} ({se(d[NOISE5][CALM]):.1f}) |",
              f"| E7: with motors at 110 ms and 70 ms assumed, the exact-velocity estimate is within 3 points of the true wind | "
              f"{verdict(abs(d[EXACT][LAG110].mean()) <= 3)} | {d[EXACT][LAG110].mean():+.1f} ({se(d[EXACT][LAG110]):.1f}) |",
              f"| E8: on these new forests, told the true wind beats the ordinary policies by at least 15 points at 20% wind and loses no more "
              f"than 5 to a 10% wind | {verdict(e8[0] >= 15 and cost(told[TRUTH]).mean() <= 5)} | {e8[0]:+.1f} ({e8[1]:.1f}); cost "
              f"{cost(told[TRUTH]).mean():.1f} ({se(cost(told[TRUTH])):.1f}) |",
              "", f"The wind input can be worked out from what the policy already senses (E1): {'yes' if e1 else 'no'}.",
              f"The estimate is still worth having with a velocity error of 0.05 m/s (at 20% wind it keeps these policies at least 10 points "
              f"above what they score told nothing, and E6 holds): {'yes' if kept.mean() >= 10 and e6 else 'no'}. "
              f"{kept.mean():+.1f} ({se(kept):.1f}) at 20% wind, {d[NOISE5][CALM].mean():+.1f} in calm air.",
              f"The estimator recipe replaces the velocity history as the best usable recipe (with a velocity error of 0.02 m/s, at least as "
              f"good at 10% wind and no more than 3 points below in calm air): "
              f"{'yes' if vs_hist[WIND10][0] >= 0 and vs_hist[CALM][0] >= -3 else 'no'}. Against the velocity-history policies: "
              + ", ".join(f"{vs_hist[c][0]:+.1f} ({vs_hist[c][1]:.1f}) at {c.split(', ')[1]}" for c in vs_hist) + "."]

    text = "\n".join(lines) + "\n"
    (results / "summary.md").write_text(text)
    print(text)
    print(f"saved {results / 'summary.md'}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--episodes", type=int, default=200, help="forests per cell")
    parser.add_argument("--test-seed", type=int, default=TEST_FORESTS)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--analyze", action="store_true", help="only rebuild the summary")
    parser.add_argument("--tag", default="", help="write to separate folders, for trial runs of the script")
    parser.add_argument("--policies", default="", help="for trial runs: a JSON file of group -> [[name, path], ...] to use in place of milestone 18's choices")
    args = parser.parse_args()
    suffix = f"_{args.tag}" if args.tag else ""
    results, runs = ROOT / "results" / f"estimate_wind{suffix}", ROOT / "runs" / f"estimate_wind{suffix}"
    policies = {g: [tuple(e) for e in v] for g, v in json.loads(Path(args.policies).read_text()).items()} if args.policies else chosen_policies()

    if not args.analyze:
        lock = m10.only_one_copy(runs)  # held until the process ends
        start = time.time()
        evaluate_all(args, results, policies)
        print(f"total time {(time.time() - start) / 3600:.2f} hours", flush=True)
        lock.close()
    analyze(results, policies)


if __name__ == "__main__":
    main()
