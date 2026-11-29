"""Dissimilar-sensor wind consistency monitor: rescue against wrong inputs vs false alarms.

    python scripts/wind_monitor.py              # fly all 280 sealed cells, summarise
    python scripts/wind_monitor.py --analyze    # only rebuild the summary
    python scripts/wind_monitor.py --tag trial --episodes 2 --max-policies 2 --test-seed 5000 --workers 1
                                                # short dry run in separate folders

Nothing is trained. Flies `both_estimate` (10), `both_truth` (10) and `history` (10) on
200 sealed forests per cell from seed 28,000,000, with linear drag (0.25 s^-1) and
`WindConsistencyMonitor(threshold=0.15, trip_steps=5, warmup_steps=10, latch=True)`
comparing `AccelWindEstimator` against `WindEstimator`.

The predictions and bars are fixed in docs/prereg_m24.md.

Resumable: a saved cell is not flown again. A second copy refuses to start.

Outputs:
    results/wind_monitor/results.jsonl     one line per (policy, cell)
    results/wind_monitor/summary.md        tables and the scorecard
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
import both_inputs as m20  # noqa: E402
import checkpoints as m10  # noqa: E402
import lag_training as m15  # noqa: E402

TEST_FORESTS = 28_000_000
LAG = 0.07
DRAG = 0.25
IMU_NOISE = 0.3
IMU_BIAS = 0.2
IMU_SMOOTH = 0.2
VEL_NOISE = 0.02
VEL_SMOOTH = 0.2
MON_THRESHOLD = 0.15
MON_TRIP_STEPS = 5
MON_WARMUP = 10
MID_FLIP_STEP = 75  # 1.5 s at 50 Hz
FREEZE_STEP = 50  # 1.0 s at 50 Hz
LARGE_BIAS = 0.30  # share of weight

HISTORY = m20.HISTORY
BOTH_EST = m20.BOTH_EST
BOTH_TRUTH = m20.BOTH_TRUTH
GROUPS = (HISTORY, BOTH_EST, BOTH_TRUTH)
WIND_GROUPS = (BOTH_EST, BOTH_TRUTH)
LABEL = {
    HISTORY: "velocity history",
    BOTH_EST: "both, trained on the estimate",
    BOTH_TRUTH: "both, trained on the truth",
}

CALM_RAW = "calm, imu, unmonitored"
CALM_MON = "calm, imu, monitored"
W20_RAW = "wind 20%, imu, unmonitored"
W20_MON = "wind 20%, imu, monitored"
FLIP_RAW = "wind 20%, flipped, unmonitored"
FLIP_MON = "wind 20%, flipped, monitored"
BIAS_RAW = "wind 20%, large bias, unmonitored"
BIAS_MON = "wind 20%, large bias, monitored"
MFLIP_RAW = "wind 20%, mid-flight flip, unmonitored"
MFLIP_MON = "wind 20%, mid-flight flip, monitored"
FRZ_RAW = "wind 20%, frozen, unmonitored"
FRZ_MON = "wind 20%, frozen, monitored"
W20_BLANK = "wind 20%, blank"

ALL_CELLS = (
    CALM_RAW, CALM_MON,
    W20_RAW, W20_MON,
    FLIP_RAW, FLIP_MON,
    BIAS_RAW, BIAS_MON,
    MFLIP_RAW, MFLIP_MON,
    FRZ_RAW, FRZ_MON,
    W20_BLANK,
)
HISTORY_CELLS = (CALM_RAW, W20_RAW)

# cell -> (wind, fault_mode, monitored)
CELL_SPEC = {
    CALM_RAW: (0.0, "normal", False),
    CALM_MON: (0.0, "normal", True),
    W20_RAW: (0.20, "normal", False),
    W20_MON: (0.20, "normal", True),
    FLIP_RAW: (0.20, "flipped", False),
    FLIP_MON: (0.20, "flipped", True),
    BIAS_RAW: (0.20, "bias", False),
    BIAS_MON: (0.20, "bias", True),
    MFLIP_RAW: (0.20, "mid_flip", False),
    MFLIP_MON: (0.20, "mid_flip", True),
    FRZ_RAW: (0.20, "frozen", False),
    FRZ_MON: (0.20, "frozen", True),
    W20_BLANK: (0.20, "blank", False),
}


def chosen_policies(max_policies: int = 0) -> dict[str, list[tuple[str, str]]]:
    _, pilots20 = m21.milestone20()
    out = {g: pilots20[g] for g in GROUPS}
    if max_policies > 0:
        out = {g: v[:max_policies] for g, v in out.items()}
    return out


def jobs_for(policies: dict[str, list[tuple[str, str]]]) -> list[tuple[str, str, str, str]]:
    out = []
    for g in GROUPS:
        cells = HISTORY_CELLS if g == HISTORY else ALL_CELLS
        for name, path in policies[g]:
            for cell in cells:
                out.append((g, name, path, cell))
    return out


def fly_cell(group: str, name: str, path: str, cell: str, episodes: int, first_seed: int) -> dict:
    from forest_flight.env import ForestFlightEnv
    from forest_flight.estimator import AccelWindEstimator, WindConsistencyMonitor, WindEstimator
    from forest_flight.policy import load_policy

    policy = load_policy(path)
    wind, mode, monitored = CELL_SPEC[cell]
    has_wind = group != HISTORY
    env = ForestFlightEnv(
        density=0.80,
        motor_lag=LAG,
        wind=wind,
        drag=DRAG,
        action_history=8,
        velocity_history=8,
        wind_shown=has_wind,
    )
    est_a = AccelWindEstimator(motor_lag=LAG, smoothing=IMU_SMOOTH, accel_noise=IMU_NOISE, accel_bias=IMU_BIAS) if (has_wind and mode != "blank") else None
    est_v = WindEstimator(motor_lag=LAG, smoothing=VEL_SMOOTH, velocity_noise=VEL_NOISE) if (has_wind and monitored) else None
    mon = WindConsistencyMonitor(threshold=MON_THRESHOLD, trip_steps=MON_TRIP_STEPS, warmup_steps=MON_WARMUP, latch=True) if (has_wind and monitored) else None

    outcomes = {"success": [], "crashed": [], "out_of_bounds": [], "timed_out": []}
    tripped_list, trip_steps = [], []
    for k in range(episodes):
        forest = first_seed + k
        obs, _ = env.reset(seed=forest, options={"forest_seed": forest})
        if est_a is not None:
            est_a.reset(forest)
        if est_v is not None:
            est_v.reset(forest)
        if mon is not None:
            mon.reset()
        bias_dir = np.random.default_rng(forest + 918273).uniform(0.0, 2.0 * np.pi)
        bias_world = LARGE_BIAS * np.array([np.cos(bias_dir), np.sin(bias_dir), 0.0])
        frozen_val = None
        step = 0
        while True:
            if has_wind:
                seen = obs.copy()
                if est_a is not None:
                    pa = est_a.update(obs, env.specific_force)
                    if mode == "flipped":
                        p = -pa
                    elif mode == "bias":
                        p = pa + env.sim.rot.T @ bias_world
                    elif mode == "mid_flip":
                        p = -pa if step >= MID_FLIP_STEP else pa
                    elif mode == "frozen":
                        if step >= FREEZE_STEP:
                            if frozen_val is None:
                                frozen_val = pa.copy()
                            p = frozen_val
                        else:
                            p = pa
                    else:
                        p = pa
                    if mon is not None and est_v is not None:
                        rv = est_v.update(obs)
                        p = mon.check(p, rv)
                    seen[-3:] = p
                else:
                    seen[-3:] = 0.0
                action = policy(seen)
            else:
                action = policy(obs)
            obs, _, terminated, truncated, info = env.step(action)
            step += 1
            if terminated or truncated:
                break
        outcomes["success"].append(int(info["is_success"]))
        outcomes["crashed"].append(int(info["crashed"]))
        outcomes["out_of_bounds"].append(int(info["out_of_bounds"]))
        outcomes["timed_out"].append(int(truncated))
        if mon is not None:
            tripped_list.append(int(mon.tripped))
            if mon.trip_step is not None:
                trip_steps.append(mon.trip_step)
    return {
        "pilot": name,
        "group": group,
        "cell": cell,
        "episodes": episodes,
        "first_seed": first_seed,
        **outcomes,
        "trip_rate": float(np.mean(tripped_list)) if tripped_list else None,
        "mean_trip_step": float(np.mean(trip_steps)) if trip_steps else None,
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
                f"  [{i}/{len(todo)}] {row['pilot']:<18} {row['cell']:<36} {100 * np.mean(row['success']):5.1f}%  "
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
                    f"  [{i}/{len(todo)}] {row['pilot']:<18} {row['cell']:<36} {100 * np.mean(row['success']):5.1f}%  "
                    f"({(time.time() - start) / 60:.1f} min)",
                    flush=True,
                )


def load(results: Path, policies: dict):
    rows = m10.load_results(results)
    if any((n, c) not in rows for _, n, _, c in jobs_for(policies)):
        return None, rows
    s, trips = {}, {}
    for g in GROUPS:
        cells = HISTORY_CELLS if g == HISTORY else ALL_CELLS
        s[g] = {c: np.array([100 * float(np.mean(rows[(n, c)]["success"])) for n, _ in policies[g]]) for c in cells}
        trips[g] = {
            c: np.array([100 * float(rows[(n, c)]["trip_rate"]) for n, _ in policies[g]])
            for c in cells
            if CELL_SPEC[c][2] and g != HISTORY
        }
    return (s, trips), rows


def analyze(results: Path, policies: dict) -> None:
    se, gap = m15.se, m15.gap
    loaded, rows = load(results, policies)
    if loaded is None:
        print("not complete yet: some cells still to fly")
        return
    s, trips = loaded
    ep = next(iter(rows.values()))["episodes"]
    fseed = next(iter(rows.values()))["first_seed"]

    pairs = [
        ("calm, imu", CALM_RAW, CALM_MON),
        ("wind 20%, imu", W20_RAW, W20_MON),
        ("wind 20%, flipped (-imu)", FLIP_RAW, FLIP_MON),
        ("wind 20%, large bias (+0.30)", BIAS_RAW, BIAS_MON),
        ("wind 20%, mid-flight flip (1.5 s)", MFLIP_RAW, MFLIP_MON),
        ("wind 20%, frozen (1.0 s)", FRZ_RAW, FRZ_MON),
    ]
    lines = [
        "# Dissimilar-sensor wind consistency monitor: results",
        "",
        f"Nothing was trained. `both_estimate` ({len(policies[BOTH_EST])}), `both_truth` ({len(policies[BOTH_TRUTH])}) and "
        f"`history` ({len(policies[HISTORY])}) on {ep} sealed test forests per cell from seed {fseed:,}. Density 0.80, "
        f"70 ms motor lag, linear drag {DRAG} s^-1. Monitor: threshold {MON_THRESHOLD}, {MON_TRIP_STEPS} consecutive steps, "
        f"warm-up {MON_WARMUP} steps, latched.",
        "",
        "## Success and trip rate",
        "",
        "| Group | Condition | Unmonitored | Monitored | Difference (SE) | Trip rate (%) |",
        "|---|---|---|---|---|---|",
    ]
    for g in WIND_GROUPS:
        for title, raw, mon in pairs:
            d = s[g][mon] - s[g][raw]
            lines.append(
                f"| {LABEL[g]} | {title} | {s[g][raw].mean():.1f} | {s[g][mon].mean():.1f} | "
                f"{d.mean():+.1f} ({se(d):.1f}) | {trips[g][mon].mean():.1f} |"
            )
        lines.append(f"| {LABEL[g]} | wind 20%, whole-flight blank (floor) | {s[g][W20_BLANK].mean():.1f} | | | |")
    lines += [
        f"| {LABEL[HISTORY]} | calm (no wind input) | {s[HISTORY][CALM_RAW].mean():.1f} | | | |",
        f"| {LABEL[HISTORY]} | wind 20% (no wind input) | {s[HISTORY][W20_RAW].mean():.1f} | | | |",
        "",
        "## Spread across runs (`both_estimate`)",
        "",
    ]
    for c in (CALM_MON, W20_MON, FLIP_RAW, FLIP_MON, BIAS_RAW, BIAS_MON, MFLIP_MON, FRZ_MON, W20_BLANK):
        v = s[BOTH_EST][c]
        lines.append(f"- {c}: {v.min():.1f} to {v.max():.1f}, sd {v.std(ddof=1):.1f}")

    def verdict(ok: bool) -> str:
        return "Held" if ok else "Wrong"

    be, bt = s[BOTH_EST], s[BOTH_TRUTH]
    tb_e = trips[BOTH_EST]
    m1_d, m1_t = be[CALM_MON] - be[CALM_RAW], tb_e[CALM_MON].mean()
    m2_d, m2_t = be[W20_MON] - be[W20_RAW], tb_e[W20_MON].mean()
    m3_d, m3_t = be[FLIP_MON] - be[FLIP_RAW], tb_e[FLIP_MON].mean()
    m4_d = be[FLIP_MON] - be[W20_BLANK]
    m5_d, m5_t = be[BIAS_MON] - be[BIAS_RAW], tb_e[BIAS_MON].mean()
    m6_d = be[MFLIP_MON] - be[MFLIP_RAW]
    m7_d = be[FRZ_MON] - be[FRZ_RAW]
    m8_d = bt[FLIP_MON] - bt[FLIP_RAW]
    m8_vs_be = gap(bt[FLIP_MON], be[FLIP_MON])

    ok1 = bool(m1_d.mean() >= -1.0 and m1_t < 2.0)
    ok2 = bool(m2_d.mean() >= -1.5 and m2_t < 5.0)
    ok3 = bool(m3_d.mean() >= 15.0 and m3_t >= 95.0)
    ok4 = bool(m4_d.mean() >= -4.0)
    ok5 = bool(m5_d.mean() >= 10.0 and m5_t >= 95.0)
    ok6 = bool(m6_d.mean() >= 8.0)
    ok7 = bool(m7_d.mean() <= -3.0)
    ok8 = bool(m8_d.mean() >= 20.0 and abs(m8_vs_be[0]) <= 4.0)

    lines += [
        "",
        "## Scorecard against docs/prereg_m24.md",
        "",
        "| Prediction | Verdict | Measured |",
        "|---|---|---|",
        f"| M1: normal calm costs <= 1 pt and trips < 2% (both_estimate) | {verdict(ok1)} | {m1_d.mean():+.2f} ({se(m1_d):.1f}), trips {m1_t:.1f}% |",
        f"| M2: normal 20% wind costs <= 1.5 pts and trips < 5% (both_estimate) | {verdict(ok2)} | {m2_d.mean():+.2f} ({se(m2_d):.1f}), trips {m2_t:.1f}% |",
        f"| M3: sign-flipped rescued >= 15 pts and trips >= 95% (both_estimate) | {verdict(ok3)} | {m3_d.mean():+.2f} ({se(m3_d):.1f}), trips {m3_t:.1f}% |",
        f"| M4: monitored sign-flipped within 4 pts of whole-flight blank (both_estimate) | {verdict(ok4)} | {m4_d.mean():+.2f} ({se(m4_d):.1f}) |",
        f"| M5: large bias (+0.30) rescued >= 10 pts and trips >= 95% (both_estimate) | {verdict(ok5)} | {m5_d.mean():+.2f} ({se(m5_d):.1f}), trips {m5_t:.1f}% |",
        f"| M6: mid-flight flip (1.5 s) rescued >= 8 pts (both_estimate) | {verdict(ok6)} | {m6_d.mean():+.2f} ({se(m6_d):.1f}) |",
        f"| M7: frozen (1.0 s) costs >= 3 pts when monitored (both_estimate) | {verdict(ok7)} | {m7_d.mean():+.2f} ({se(m7_d):.1f}) |",
        f"| M8: both_truth sign-flipped rescued >= 20 pts and within 4 pts of monitored both_estimate | {verdict(ok8)} | {m8_d.mean():+.2f} ({se(m8_d):.1f}), vs be {m8_vs_be[0]:+.2f} ({m8_vs_be[1]:.1f}) |",
        "",
        f"A dissimilar-sensor consistency monitor neutralises actively wrong wind inputs at negligible cost in normal flight (M1, M2, M3 and M5): {'yes' if (ok1 and ok2 and ok3 and ok5) else 'no'}.",
        f"Monitoring carries a real trade-off on mild stale-sensor failures (M7): {'yes' if ok7 else 'no'}. {m7_d.mean():+.1f} ({se(m7_d):.1f}).",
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
    results = ROOT / "results" / f"wind_monitor{suffix}"
    runs = ROOT / "runs" / f"wind_monitor{suffix}"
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
