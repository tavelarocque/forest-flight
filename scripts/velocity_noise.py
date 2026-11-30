"""Noisy and biased policy velocity: zero-shot stress test on unified, history and linear_lr.

    python scripts/velocity_noise.py              # fly all 300 sealed cells, summarise
    python scripts/velocity_noise.py --analyze    # only rebuild the summary
    python scripts/velocity_noise.py --tag trial --episodes 2 --max-policies 2 --test-seed 5000 --workers 1
                                                  # short dry run in separate folders

Nothing is trained. Flies `unified` (M25 last snapshot, 10), `history` (M18 chosen, 10)
and `linear_lr` (M23 last snapshot, 10) on 200 sealed forests per cell from seed
31,000,000 at density 0.80, 70 ms lag, linear drag 0.25 s^-1, across exact, noisy and
biased on-board velocity observations.

The predictions and bars are fixed in docs/prereg_m26.md.

Resumable: a saved cell is not flown again. A second copy refuses to start.

Outputs:
    results/velocity_noise/results.jsonl     one line per (policy, cell)
    results/velocity_noise/summary.md        tables and the scorecard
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

import blank_training as m21  # noqa: E402
import checkpoints as m10  # noqa: E402
import lag_training as m15  # noqa: E402

TEST_FORESTS = 31_000_000
LAG = 0.07
DRAG = 0.25
IMU_NOISE = 0.3
IMU_BIAS = 0.2
IMU_SMOOTH = 0.2

UNIFIED = "unified"
HISTORY = "history"
LINEAR_LR = "linear_lr"
GROUPS = (UNIFIED, HISTORY, LINEAR_LR)
LABEL = {
    UNIFIED: "unified (M25 last, 8-vel + IMU)",
    HISTORY: "velocity history (M18, 8-vel)",
    LINEAR_LR: "linear_lr (M23 last, 1-vel)",
}

CALM_EXACT = "calm, exact"
CALM_N05 = "calm, noise 0.05"
CALM_N15 = "calm, noise 0.15"
CALM_N30 = "calm, noise 0.30"
CALM_BIAS = "calm, noise 0.05 + bias 0.10"
W20_EXACT = "wind 20%, exact"
W20_N05 = "wind 20%, noise 0.05"
W20_N15 = "wind 20%, noise 0.15"
W20_N30 = "wind 20%, noise 0.30"
W20_BIAS = "wind 20%, noise 0.05 + bias 0.10"

ALL_CELLS = (
    CALM_EXACT, CALM_N05, CALM_N15, CALM_N30, CALM_BIAS,
    W20_EXACT, W20_N05, W20_N15, W20_N30, W20_BIAS,
)

# cell -> (wind, velocity_noise, velocity_bias)
CELL_SPEC = {
    CALM_EXACT: (0.00, 0.00, 0.00),
    CALM_N05: (0.00, 0.05, 0.00),
    CALM_N15: (0.00, 0.15, 0.00),
    CALM_N30: (0.00, 0.30, 0.00),
    CALM_BIAS: (0.00, 0.05, 0.10),
    W20_EXACT: (0.20, 0.00, 0.00),
    W20_N05: (0.20, 0.05, 0.00),
    W20_N15: (0.20, 0.15, 0.00),
    W20_N30: (0.20, 0.30, 0.00),
    W20_BIAS: (0.20, 0.05, 0.10),
}


def chosen_policies(max_policies: int = 0) -> dict[str, list[tuple[str, str]]]:
    _, pilots20 = m21.milestone20()
    uni_dir = ROOT / "policies" / "unified_recipe"
    lin_dir = ROOT / "policies" / "lr_decay"
    out = {
        UNIFIED: [(m10.name(15000 + 100 * i, 20), str(uni_dir / f"{m10.name(15000 + 100 * i, 20)}.zip")) for i in range(10)],
        HISTORY: pilots20["history"],
        LINEAR_LR: [(m10.name(14000 + 100 * i, 20), str(lin_dir / f"{m10.name(14000 + 100 * i, 20)}.zip")) for i in range(10)],
    }
    if max_policies > 0:
        out = {g: v[:max_policies] for g, v in out.items()}
    return out


def jobs_for(policies: dict[str, list[tuple[str, str]]]) -> list[tuple[str, str, str, str]]:
    return [(g, name, path, cell) for g in GROUPS for name, path in policies[g] for cell in ALL_CELLS]


def fly_cell(group: str, name: str, path: str, cell: str, episodes: int, first_seed: int) -> dict:
    from forest_flight.env import ForestFlightEnv
    from forest_flight.estimator import AccelWindEstimator
    from forest_flight.policy import load_policy

    policy = load_policy(path)
    wind, v_noise, v_bias = CELL_SPEC[cell]
    has_wind = group == UNIFIED
    vel_hist = 1 if group == LINEAR_LR else 8
    env = ForestFlightEnv(
        density=0.80,
        motor_lag=LAG,
        wind=wind,
        drag=DRAG,
        velocity_noise=v_noise,
        velocity_bias=v_bias,
        action_history=8,
        velocity_history=vel_hist,
        wind_shown=has_wind,
    )
    est_a = (
        AccelWindEstimator(motor_lag=LAG, smoothing=IMU_SMOOTH, accel_noise=IMU_NOISE, accel_bias=IMU_BIAS)
        if has_wind
        else None
    )

    outcomes = {"success": [], "crashed": [], "out_of_bounds": [], "timed_out": []}
    for k in range(episodes):
        forest = first_seed + k
        obs, _ = env.reset(seed=forest, options={"forest_seed": forest})
        if est_a is not None:
            est_a.reset(forest)
        while True:
            if has_wind and est_a is not None:
                seen = obs.copy()
                seen[-3:] = est_a.update(obs, env.specific_force)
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
    return {
        "pilot": name,
        "group": group,
        "cell": cell,
        "episodes": episodes,
        "first_seed": first_seed,
        **outcomes,
    }


def evaluate_all(args, results: Path, policies: dict) -> None:
    results.mkdir(parents=True, exist_ok=True)
    done = m10.load_results(results)
    jobs = jobs_for(policies)
    for _, _, path, _ in jobs:
        assert Path(path).exists(), f"snapshot not found: {path}"
    todo = [
        j for j in jobs
        if (j[1], j[3]) not in done
        or done[(j[1], j[3])]["episodes"] != args.episodes
        or done[(j[1], j[3])]["first_seed"] != args.test_seed
    ]
    if not todo:
        print("nothing left to fly", flush=True)
        return
    print(f"flying {len(todo)} cells on {args.workers} workers", flush=True)
    start = time.time()
    if args.workers <= 1:
        for i, (g, n, p, c) in enumerate(todo, 1):
            row = fly_cell(g, n, p, c, args.episodes, args.test_seed)
            with (results / "results.jsonl").open("a") as out:
                out.write(json.dumps(row) + "\n")
            print(
                f"  [{i}/{len(todo)}] {row['pilot']:<16} {row['cell']:<32} {100 * np.mean(row['success']):5.1f}%  "
                f"({(time.time() - start) / 60:.1f} min)",
                flush=True,
            )
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = [pool.submit(fly_cell, g, n, p, c, args.episodes, args.test_seed) for g, n, p, c in todo]
            for i, future in enumerate(as_completed(futures), 1):
                row = future.result()
                with (results / "results.jsonl").open("a") as out:
                    out.write(json.dumps(row) + "\n")
                print(
                    f"  [{i}/{len(todo)}] {row['pilot']:<16} {row['cell']:<32} {100 * np.mean(row['success']):5.1f}%  "
                    f"({(time.time() - start) / 60:.1f} min)",
                    flush=True,
                )


def load(results: Path, policies: dict):
    rows = m10.load_results(results)
    if any((n, c) not in rows for _, n, _, c in jobs_for(policies)):
        return None, rows
    s = {
        g: {c: np.array([100 * float(np.mean(rows[(n, c)]["success"])) for n, _ in policies[g]]) for c in ALL_CELLS}
        for g in GROUPS
    }
    return s, rows


def analyze(results: Path, policies: dict) -> None:
    se, gap = m15.se, m15.gap
    s, rows = load(results, policies)
    if s is None:
        print("not complete yet: some cells still to fly")
        return
    ep = next(iter(rows.values()))["episodes"]
    fseed = next(iter(rows.values()))["first_seed"]

    lines = [
        "# Noisy and biased policy velocity (zero-shot): results",
        "",
        f"Nothing was trained. `unified` ({len(policies[UNIFIED])}), `history` ({len(policies[HISTORY])}) and "
        f"`linear_lr` ({len(policies[LINEAR_LR])}) on {ep} sealed test forests per cell from seed {fseed:,}. "
        f"Density 0.80, 70 ms motor lag, linear drag {DRAG} s^-1. `unified` uses `AccelWindEstimator(0.3, 0.2, 0.2)`.",
        "",
        "## Calm air (density 0.80, drag 0.25 s^-1)",
        "",
        "| Group | Exact | Noise 0.05 | Noise 0.15 | Noise 0.30 | Noise 0.05 + bias 0.10 |",
        "|---|---|---|---|---|---|",
    ]
    for g in GROUPS:
        vals = [f"{s[g][c].mean():.1f}" for c in (CALM_EXACT, CALM_N05, CALM_N15, CALM_N30, CALM_BIAS)]
        lines.append(f"| {LABEL[g]} | " + " | ".join(vals) + " |")

    lines += [
        "",
        "## Wind 20% (density 0.80, drag 0.25 s^-1)",
        "",
        "| Group | Exact | Noise 0.05 | Noise 0.15 | Noise 0.30 | Noise 0.05 + bias 0.10 |",
        "|---|---|---|---|---|---|",
    ]
    for g in GROUPS:
        vals = [f"{s[g][c].mean():.1f}" for c in (W20_EXACT, W20_N05, W20_N15, W20_N30, W20_BIAS)]
        lines.append(f"| {LABEL[g]} | " + " | ".join(vals) + " |")

    lines += ["", "## Spread across runs (`unified`, last snapshot)", ""]
    for c in ALL_CELLS:
        v = s[UNIFIED][c]
        lines.append(f"- {c}: {v.min():.1f} to {v.max():.1f}, sd {v.std(ddof=1):.1f}")

    def verdict(ok: bool) -> str:
        return "Held" if ok else "Wrong"

    u, h, l = s[UNIFIED], s[HISTORY], s[LINEAR_LR]
    n1_d = u[CALM_N05] - u[CALM_EXACT]
    n2_d = u[W20_N05] - u[W20_EXACT]
    n3_d = u[W20_N15] - u[W20_EXACT]
    n4_d = u[W20_N30] - u[W20_EXACT]
    n5_d = u[W20_BIAS] - u[W20_EXACT]
    n6_g = gap(u[W20_BIAS], h[W20_BIAS])
    h_drop = h[CALM_EXACT] - h[CALM_N15]
    l_drop = l[CALM_EXACT] - l[CALM_N15]
    n7_g = gap(h_drop, l_drop)
    n8_d = u[CALM_BIAS] - u[CALM_EXACT]

    ok1 = bool(n1_d.mean() >= -3.0)
    ok2 = bool(n2_d.mean() >= -3.0)
    ok3 = bool(n3_d.mean() >= -8.0)
    ok4 = bool(n4_d.mean() <= -8.0)
    ok5 = bool(n5_d.mean() >= -8.0)
    ok6 = bool(n6_g[0] >= 15.0)
    ok7 = bool(n7_g[0] >= 3.0)
    ok8 = bool(n8_d.mean() >= -8.0)

    lines += [
        "",
        "## Scorecard against docs/prereg_m26.md",
        "",
        "| Prediction | Verdict | Measured |",
        "|---|---|---|",
        f"| N1: calm, noise 0.05 costs unified <= 3 pts (paired) | {verdict(ok1)} | {n1_d.mean():+.2f} ({se(n1_d):.1f}) |",
        f"| N2: wind 20%, noise 0.05 costs unified <= 3 pts (paired) | {verdict(ok2)} | {n2_d.mean():+.2f} ({se(n2_d):.1f}) |",
        f"| N3: wind 20%, noise 0.15 costs unified <= 8 pts (paired) | {verdict(ok3)} | {n3_d.mean():+.2f} ({se(n3_d):.1f}) |",
        f"| N4: wind 20%, noise 0.30 costs unified >= 8 pts (paired) | {verdict(ok4)} | {n4_d.mean():+.2f} ({se(n4_d):.1f}) |",
        f"| N5: wind 20%, noise 0.05 + bias 0.10 costs unified <= 8 pts (paired) | {verdict(ok5)} | {n5_d.mean():+.2f} ({se(n5_d):.1f}) |",
        f"| N6: wind 20%, noise 0.05 + bias 0.10 unified beats history by >= 15 pts | {verdict(ok6)} | {n6_g[0]:+.2f} ({n6_g[1]:.1f}): {u[W20_BIAS].mean():.1f}% vs {h[W20_BIAS].mean():.1f}% |",
        f"| N7: calm, noise 0.15 costs history >= 3 pts more than linear_lr | {verdict(ok7)} | {n7_g[0]:+.2f} ({n7_g[1]:.1f}): {h_drop.mean():.1f} vs {l_drop.mean():.1f} |",
        f"| N8: calm, noise 0.05 + bias 0.10 costs unified <= 8 pts (paired) | {verdict(ok8)} | {n8_d.mean():+.2f} ({se(n8_d):.1f}) |",
        "",
        f"The unified policy's dense-forest result holds up under realistic on-board velocity noise and bias without retraining (N1, N2, N5 and N8): {'yes' if (ok1 and ok2 and ok5 and ok8) else 'no'}.",
        f"An 8-step velocity history amplifies per-step velocity noise relative to a single-step velocity input (N7): {'yes' if ok7 else 'no'}. {n7_g[0]:+.1f} ({n7_g[1]:.1f}).",
        "",
    ]
    text = "\n".join(lines)
    (results / "summary.md").write_text(text)
    print(text)
    print(f"saved {results / 'summary.md'}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--episodes", type=int, default=200, help="forests per cell")
    parser.add_argument("--test-seed", type=int, default=TEST_FORESTS)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--max-policies", type=int, default=0, help="for trial runs: cap policies per group")
    parser.add_argument("--analyze", action="store_true", help="only rebuild the summary")
    parser.add_argument("--tag", default="", help="separate folders for trial runs")
    args = parser.parse_args()
    suffix = f"_{args.tag}" if args.tag else ""
    results = ROOT / "results" / f"velocity_noise{suffix}"
    runs = ROOT / "runs" / f"velocity_noise{suffix}"
    policies = chosen_policies(args.max_policies)

    if not args.analyze:
        lock = m10.only_one_copy(runs)
        start = time.time()
        evaluate_all(args, results, policies)
        print(f"total time {(time.time() - start) / 3600:.2f} hours", flush=True)
        lock.close()
    analyze(results, policies)


if __name__ == "__main__":
    main()
