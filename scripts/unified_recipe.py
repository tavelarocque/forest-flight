"""Unified recipe: linear LR decay + both inputs (truth_blank) + linear drag.

    python scripts/unified_recipe.py              # train, validate, test, summarise
    python scripts/unified_recipe.py --analyze    # only rebuild the summary
    python scripts/unified_recipe.py --tag trial --steps 16000 --snapshots 2 --episodes 2 --gate-episodes 2 --seeds 15000 15100 --max-base 2 --val-seed 5000 --test-seed 5100 --workers 1
                                                  # short dry run in separate folders

Combines the winning ingredients from milestones 13 to 24 into one training recipe
(`unified`, 10 runs, seeds 15000 to 15900, 5.2M steps, 20 snapshots):
  - blocked beams, lag 30 to 130 ms, 8 past commands, wind 0 to 15%
  - 8 past velocities + clean wind with 1 in 5 blank flights
  - linear aerodynamic drag (0.25 s^-1)
  - linear learning-rate decay (3e-4 to 0)

Evaluates `unified` (last snapshot and chosen snapshot) alongside `both_estimate` (10),
`both_truth` (10) and `history` (10) on 200 sealed forests per cell from seed 30,000,000
under linear drag (0.25 s^-1) with `AccelWindEstimator` and `WindConsistencyMonitor`.

The predictions and bars are fixed in docs/prereg_m25.md.

Resumable: a finished run is not retrained and a saved cell is not flown again. A second
copy refuses to start while one is running.

Outputs:
    policies/unified_recipe/run_S_ck_K.zip     snapshot K of the run with seed S
    results/unified_recipe/results.jsonl       one line per (pilot, cell)
    results/unified_recipe/summary.md          tables and the scorecard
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
import staged as m12  # noqa: E402
import wind_monitor as m24  # noqa: E402

VAL_FORESTS = 29_000_000
TEST_FORESTS = 30_000_000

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

UNIFIED = "unified"
HISTORY = m20.HISTORY
BOTH_EST = m20.BOTH_EST
BOTH_TRUTH = m20.BOTH_TRUTH
BASE_GROUPS = (HISTORY, BOTH_EST, BOTH_TRUTH)
LABEL = {
    UNIFIED: "unified (linear LR + both + drag)",
    BOTH_EST: "both, trained on the estimate (M20)",
    BOTH_TRUTH: "both, trained on the truth (M20)",
    HISTORY: "velocity history (M18)",
}

RECIPE = (
    "--fault", "blocked_edge",
    "--motor-lag", "0.03", "0.13",
    "--action-history", "8",
    "--wind", "0.0", "0.15",
    "--velocity-history", "8",
    "--show-wind",
    "--wind-source", "truth",
    "--wind-blank", "0.2",
    "--drag", str(DRAG),
    "--lr-schedule", "linear",
)

# Validation cells (flown on every snapshot of `unified`)
V_DENSE = "val dense, wind 10%, drag, imu"
V_LEFT = "val left blocked, wind 10%, drag, imu"
V_RIGHT = "val right blocked, wind 10%, drag, imu"
VAL_CELLS = (V_DENSE, V_LEFT, V_RIGHT)

# Test cells (flown on unified chosen & last, plus baselines)
T_CALM = "calm, drag, imu"
T_W10 = "wind 10%, drag, imu"
T_W20 = "wind 20%, drag, imu"
T_BLANK = "wind 20%, drag, blank"
T_FLIP_MON = "wind 20%, drag, flipped, monitored"
T_LAG110 = "wind 10%, drag, 110 ms, imu"
T_SPARSE = "sparse 10%, drag, imu"
T_BLOCKED = "left blocked, sparse 10%, drag, imu"

WIND_TEST_CELLS = (T_CALM, T_W10, T_W20, T_BLANK, T_FLIP_MON, T_LAG110, T_SPARSE, T_BLOCKED)
HISTORY_TEST_CELLS = (T_CALM, T_W10, T_W20, T_LAG110, T_SPARSE)
AVG4_CELLS = (T_CALM, T_W10, T_W20, T_LAG110)

# cell -> (density, wind, lag, fault, wind_mode, monitored, size_key)
CELL_SPEC = {
    V_DENSE: (0.50, 0.10, LAG, None, "imu", False, "full"),
    V_LEFT: (0.15, 0.10, LAG, "blocked_left5", "imu", False, "gate"),
    V_RIGHT: (0.15, 0.10, LAG, "blocked_right5", "imu", False, "gate"),
    T_CALM: (0.80, 0.00, LAG, None, "imu", False, "full"),
    T_W10: (0.80, 0.10, LAG, None, "imu", False, "full"),
    T_W20: (0.80, 0.20, LAG, None, "imu", False, "full"),
    T_BLANK: (0.80, 0.20, LAG, None, "blank", False, "full"),
    T_FLIP_MON: (0.80, 0.20, LAG, None, "flipped", True, "full"),
    T_LAG110: (0.80, 0.10, 0.11, None, "imu", False, "full"),
    T_SPARSE: (0.15, 0.10, LAG, None, "imu", False, "full"),
    T_BLOCKED: (0.15, 0.10, LAG, "blocked_left5", "imu", False, "full"),
}


def folders(tag: str) -> dict[str, Path]:
    suffix = f"_{tag}" if tag else ""
    return {
        "policies": ROOT / "policies" / f"unified_recipe{suffix}",
        "results": ROOT / "results" / f"unified_recipe{suffix}",
        "runs": ROOT / "runs" / f"unified_recipe{suffix}",
    }


def base_policies(max_base: int = 0) -> dict[str, list[tuple[str, str]]]:
    _, pilots20 = m21.milestone20()
    out = {g: pilots20[g] for g in BASE_GROUPS}
    if max_base > 0:
        out = {g: v[:max_base] for g, v in out.items()}
    return out


def fly_cell(group: str, name: str, path: str, cell: str, episodes: int, first_seed: int) -> dict:
    from forest_flight.env import ForestFlightEnv
    from forest_flight.estimator import AccelWindEstimator, WindConsistencyMonitor, WindEstimator
    from forest_flight.policy import load_policy

    policy = load_policy(path)
    density, wind, lag, fault, mode, monitored, _ = CELL_SPEC[cell]
    has_wind = group != HISTORY
    env = ForestFlightEnv(
        density=density,
        motor_lag=lag,
        wind=wind,
        drag=DRAG,
        fault=fault,
        action_history=8,
        velocity_history=8,
        wind_shown=has_wind,
    )
    est_a = (
        AccelWindEstimator(motor_lag=LAG, smoothing=IMU_SMOOTH, accel_noise=IMU_NOISE, accel_bias=IMU_BIAS)
        if (has_wind and mode != "blank")
        else None
    )
    est_v = WindEstimator(motor_lag=LAG, smoothing=VEL_SMOOTH, velocity_noise=VEL_NOISE) if (has_wind and monitored) else None
    mon = (
        WindConsistencyMonitor(threshold=MON_THRESHOLD, trip_steps=MON_TRIP_STEPS, warmup_steps=MON_WARMUP, latch=True)
        if (has_wind and monitored)
        else None
    )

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
        while True:
            if has_wind:
                seen = obs.copy()
                if est_a is not None:
                    pa = est_a.update(obs, env.specific_force)
                    p = -pa if mode == "flipped" else pa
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


def fly_jobs(jobs: list[tuple[str, str, str, str, int, int]], results: Path, workers: int, what: str) -> None:
    results.mkdir(parents=True, exist_ok=True)
    done = m10.load_results(results)
    todo = [
        j for j in jobs
        if (j[1], j[3]) not in done
        or done[(j[1], j[3])]["episodes"] != j[4]
        or done[(j[1], j[3])]["first_seed"] != j[5]
    ]
    if not todo:
        print(f"{what}: nothing left to fly", flush=True)
        return
    for _, _, path, *_ in todo:
        assert Path(path).exists(), f"snapshot not found: {path}"
    print(f"{what}: {len(todo)} cells on {workers} workers", flush=True)
    start = time.time()
    if workers <= 1:
        for i, job in enumerate(todo, 1):
            row = fly_cell(*job)
            with (results / "results.jsonl").open("a") as out:
                out.write(json.dumps(row) + "\n")
            print(
                f"  [{i}/{len(todo)}] {row['pilot']:<16} {row['cell']:<36} {100 * np.mean(row['success']):5.1f}%  "
                f"({(time.time() - start) / 60:.1f} min)",
                flush=True,
            )
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(fly_cell, *job) for job in todo]
            for i, future in enumerate(as_completed(futures), 1):
                row = future.result()
                with (results / "results.jsonl").open("a") as out:
                    out.write(json.dumps(row) + "\n")
                print(
                    f"  [{i}/{len(todo)}] {row['pilot']:<16} {row['cell']:<36} {100 * np.mean(row['success']):5.1f}%  "
                    f"({(time.time() - start) / 60:.1f} min)",
                    flush=True,
                )


def load_unified_val(results: Path, seeds: list[int], n_snap: int):
    rows = m10.load_results(results)
    if not all((m10.name(s, k), c) in rows for s in seeds for k in range(1, n_snap + 1) for c in VAL_CELLS):
        return None, rows

    def tbl(cell: str) -> np.ndarray:
        return np.array([[100 * float(np.mean(rows[(m10.name(s, k), cell)]["success"])) for k in range(1, n_snap + 1)] for s in seeds])

    val = {"density": tbl(V_DENSE), "left": tbl(V_LEFT), "right": tbl(V_RIGHT)}
    picks = m15.choose(val, n_snap)
    return {"val": val, "picks": picks}, rows


def load_all(results: Path, seeds: list[int], n_snap: int, bases: dict[str, list[tuple[str, str]]]):
    uval, rows = load_unified_val(results, seeds, n_snap)
    if uval is None:
        return None, rows
    picks = uval["picks"]
    uni = {}
    uni_trips = {}
    for rule in ("Last snapshot", "Chosen"):
        names = [m10.name(s, int(k) + 1) for s, k in zip(seeds, picks[rule])]
        if not all((n, c) in rows for n in names for c in WIND_TEST_CELLS):
            return None, rows
        uni[rule] = {c: np.array([100 * float(np.mean(rows[(n, c)]["success"])) for n in names]) for c in WIND_TEST_CELLS}
        uni[rule]["avg4"] = np.mean([uni[rule][c] for c in AVG4_CELLS], axis=0)
        uni_trips[rule] = np.array([100 * float(rows[(n, T_FLIP_MON)]["trip_rate"]) for n in names])

    base_scores = {}
    base_trips = {}
    for g in BASE_GROUPS:
        cells = HISTORY_TEST_CELLS if g == HISTORY else WIND_TEST_CELLS
        names = [n for n, _ in bases[g]]
        if not all((n, c) in rows for n in names for c in cells):
            return None, rows
        base_scores[g] = {c: np.array([100 * float(np.mean(rows[(n, c)]["success"])) for n in names]) for c in cells}
        base_scores[g]["avg4"] = np.mean([base_scores[g][c] for c in AVG4_CELLS], axis=0)
        if g != HISTORY:
            base_trips[g] = np.array([100 * float(rows[(n, T_FLIP_MON)]["trip_rate"]) for n in names])
    return {"val": uval["val"], "picks": picks, "uni": uni, "uni_trips": uni_trips, "base": base_scores, "base_trips": base_trips}, rows


def analyze(args, where: dict[str, Path], bases: dict[str, list[tuple[str, str]]]) -> None:
    se, gap = m15.se, m15.gap
    data, rows = load_all(where["results"], args.seeds, args.snapshots, bases)
    if data is None:
        print("not complete yet: some cells still to fly")
        return
    uni, base = data["uni"], data["base"]
    n = len(args.seeds)
    ep = rows[(m10.name(args.seeds[0], args.snapshots), T_W20)]["episodes"]
    fseed = rows[(m10.name(args.seeds[0], args.snapshots), T_W20)]["first_seed"]

    cols = (T_CALM, T_W10, T_W20, T_LAG110, "avg4", T_BLANK, T_FLIP_MON, T_SPARSE, T_BLOCKED)
    col_labels = ("Calm", "Wind 10%", "Wind 20%", "10%, 110 ms", "4-cond avg", "20% blank", "20% flip+mon", "Sparse 10%", "Left blocked")

    lines = [
        "# Unified recipe (linear LR decay + both inputs + linear drag): results",
        "",
        f"{n} new runs (`unified`, seeds {args.seeds[0]} to {args.seeds[-1]}), {args.snapshots} snapshots each, "
        f"5.2M steps, linear LR decay, both inputs (truth_blank), linear drag {DRAG} s^-1. Tested on {ep} sealed forests "
        f"per cell from seed {fseed:,} at density 0.80 (except sparse/blocked at 0.15), 70 ms lag unless stated, "
        "`AccelWindEstimator(0.3, 0.2, 0.2)`.",
        "",
        "## Test results",
        "",
        "| Group | " + " | ".join(col_labels) + " |",
        "|---|" + "---|" * len(cols),
    ]
    for label, d in (
        ("unified, last snapshot", uni["Last snapshot"]),
        ("unified, chosen snapshot", uni["Chosen"]),
        (LABEL[BOTH_EST], base[BOTH_EST]),
        (LABEL[BOTH_TRUTH], base[BOTH_TRUTH]),
        (LABEL[HISTORY], base[HISTORY]),
    ):
        vals = [f"{d[c].mean():.1f}" if c in d else "" for c in cols]
        lines.append(f"| {label} | " + " | ".join(vals) + " |")

    lines += ["", "## Spread across runs (`unified`, last snapshot)", ""]
    for label, c in (
        ("Calm, drag, imu", T_CALM),
        ("Wind 10%, drag, imu", T_W10),
        ("Wind 20%, drag, imu", T_W20),
        ("4-condition drag+IMU avg", "avg4"),
        ("Wind 20%, drag, blank", T_BLANK),
        ("Wind 20%, drag, flipped, monitored", T_FLIP_MON),
    ):
        v = uni["Last snapshot"][c]
        lines.append(f"- {label}: {v.min():.1f} to {v.max():.1f}, sd {v.std(ddof=1):.1f}")
    lines.append("- Snapshot kept by validation per run: " + ", ".join(str(int(k) + 1) for k in data["picks"]["Chosen"]) + ".")

    def verdict(ok: bool) -> str:
        return "Held" if ok else "Wrong"

    ul, uc = uni["Last snapshot"], uni["Chosen"]
    be, bt, hi = base[BOTH_EST], base[BOTH_TRUTH], base[HISTORY]

    u1 = gap(ul[T_W20], be[T_W20])
    u2 = gap(ul[T_CALM], be[T_CALM])
    u3 = gap(ul[T_W20], hi[T_W20])
    u4 = gap(ul["avg4"], bt["avg4"])
    u5_d = uc[T_W20] - ul[T_W20]
    u6 = gap(ul[T_BLANK], be[T_BLANK])
    copes = int((ul[T_BLOCKED] >= m12.COPES).sum())
    u7_ok = bool(ul[T_SPARSE].mean() >= 97.0 and copes >= 0.9 * n)
    u8_d = ul[T_FLIP_MON] - ul[T_BLANK]
    u8_t = float(data["uni_trips"]["Last snapshot"].mean())

    ok1 = bool(u1[0] >= 6.0)
    ok2 = bool(u2[0] >= 4.0)
    ok3 = bool(u3[0] >= 15.0)
    ok4 = bool(u4[0] >= -3.0)
    ok5 = bool(u5_d.mean() <= 3.0)
    ok6 = bool(u6[0] >= -4.0)
    ok7 = u7_ok
    ok8 = bool(u8_d.mean() >= -4.0 and u8_t >= 95.0)

    lines += [
        "",
        "## Scorecard against docs/prereg_m25.md",
        "",
        "| Prediction | Verdict | Measured |",
        "|---|---|---|",
        f"| U1: unified last beats both_estimate by >= 6 pts in 20% wind (drag, imu) | {verdict(ok1)} | {u1[0]:+.2f} ({u1[1]:.1f}): {ul[T_W20].mean():.1f}% vs {be[T_W20].mean():.1f}% |",
        f"| U2: unified last beats both_estimate by >= 4 pts in calm air (drag, imu) | {verdict(ok2)} | {u2[0]:+.2f} ({u2[1]:.1f}): {ul[T_CALM].mean():.1f}% vs {be[T_CALM].mean():.1f}% |",
        f"| U3: unified last beats history by >= 15 pts in 20% wind (drag, imu) | {verdict(ok3)} | {u3[0]:+.2f} ({u3[1]:.1f}): {ul[T_W20].mean():.1f}% vs {hi[T_W20].mean():.1f}% |",
        f"| U4: unified last within 3 pts of both_truth on 4-cond drag+IMU avg | {verdict(ok4)} | {u4[0]:+.2f} ({u4[1]:.1f}): {ul['avg4'].mean():.1f}% vs {bt['avg4'].mean():.1f}% |",
        f"| U5: unified chosen minus last <= 3 pts in 20% wind (paired) | {verdict(ok5)} | {u5_d.mean():+.2f} ({se(u5_d):.1f}) |",
        f"| U6: unified last no more than 4 pts below both_estimate when blank (20% wind) | {verdict(ok6)} | {u6[0]:+.2f} ({u6[1]:.1f}): {ul[T_BLANK].mean():.1f}% vs {be[T_BLANK].mean():.1f}% |",
        f"| U7: sparse 10% wind >= 97% and copes left-blocked in >= 9 of {n} runs | {verdict(ok7)} | {ul[T_SPARSE].mean():.1f}%, {copes} of {n} |",
        f"| U8: monitored flipped within 4 pts of blank (paired) and trips >= 95% | {verdict(ok8)} | {u8_d.mean():+.2f} ({se(u8_d):.1f}), trips {u8_t:.1f}% |",
        "",
        f"The unified recipe is the new best usable policy without needing checkpoint selection (U1, U2, U5 and U7): {'yes' if (ok1 and ok2 and ok5 and ok7) else 'no'}.",
        f"The unified recipe preserves blank-input fallback and monitor compatibility (U6 and U8): {'yes' if (ok6 and ok8) else 'no'}.",
        "",
    ]
    text = "\n".join(lines)
    (where["results"] / "summary.md").write_text(text)
    print(text)
    print(f"saved {where['results'] / 'summary.md'}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, nargs="+", default=[15000 + 100 * i for i in range(10)])
    parser.add_argument("--steps", type=int, default=5_200_000)
    parser.add_argument("--snapshots", type=int, default=20)
    parser.add_argument("--envs", type=int, default=4, help="parallel environments in training")
    parser.add_argument("--episodes", type=int, default=200, help="forests per full test/val cell")
    parser.add_argument("--gate-episodes", type=int, default=50, help="forests per blocked-sensor validation gate")
    parser.add_argument("--val-seed", type=int, default=VAL_FORESTS)
    parser.add_argument("--test-seed", type=int, default=TEST_FORESTS)
    parser.add_argument("--max-base", type=int, default=0, help="for trial runs: cap baseline policies per group")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--single-process", action="store_true", help="pass --single-process to train.py (for sandboxed trials)")
    parser.add_argument("--analyze", action="store_true", help="only rebuild the summary")
    parser.add_argument("--tag", default="", help="separate folders for trial runs")
    args = parser.parse_args()
    assert args.snapshots % 2 == 0 and args.steps % (args.snapshots * args.envs) == 0
    assert all(b - a >= args.envs for a, b in zip(sorted(args.seeds), sorted(args.seeds)[1:]))
    assert min(args.seeds) > 14900 + args.envs, "new seeds must not overlap earlier milestones"
    where = folders(args.tag)
    bases = base_policies(args.max_base)

    if not args.analyze:
        lock = m10.only_one_copy(where["runs"])
        start = time.time()
        extra = RECIPE + (("--single-process",) if args.single_process else ())
        for seed in args.seeds:
            m10.train_run(seed, args, where["policies"], where["runs"], extra=extra)
        size = {"full": args.episodes, "gate": args.gate_episodes}
        val_jobs = [
            (UNIFIED, m10.name(s, k), str(where["policies"] / f"{m10.name(s, k)}.zip"), c, size[CELL_SPEC[c][6]], args.val_seed)
            for s in args.seeds
            for k in range(1, args.snapshots + 1)
            for c in VAL_CELLS
        ]
        fly_jobs(val_jobs, where["results"], args.workers, "unified validation")
        uval, _ = load_unified_val(where["results"], args.seeds, args.snapshots)
        assert uval is not None
        kept_snaps = sorted({
            (s, int(k) + 1)
            for rule in ("Chosen", "Last snapshot")
            for s, k in zip(args.seeds, uval["picks"][rule])
        })
        test_jobs = [
            (UNIFIED, m10.name(s, k), str(where["policies"] / f"{m10.name(s, k)}.zip"), c, args.episodes, args.test_seed)
            for s, k in kept_snaps
            for c in WIND_TEST_CELLS
        ]
        for g in BASE_GROUPS:
            cells = HISTORY_TEST_CELLS if g == HISTORY else WIND_TEST_CELLS
            for name, path in bases[g]:
                for c in cells:
                    test_jobs.append((g, name, path, c, args.episodes, args.test_seed))
        fly_jobs(test_jobs, where["results"], args.workers, "sealed test (unified + baselines)")
        print(f"total time {(time.time() - start) / 3600:.2f} hours", flush=True)
        lock.close()
    analyze(args, where, bases)


if __name__ == "__main__":
    main()
