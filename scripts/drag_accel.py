"""Air drag, an accelerometer wind estimate, and partial or wrong wind inputs.

    python scripts/drag_accel.py              # fly every cell, summarise
    python scripts/drag_accel.py --analyze    # only rebuild the summary
    python scripts/drag_accel.py --tag trial --episodes 3 --max-policies 2
                                              # short dry run in separate folders

Nothing is trained. Four existing groups of ten policies fly sealed forests (from seed
27,000,000) with linear aerodynamic drag (0.25 s^-1) and a body-frame accelerometer wind
estimator (noise 0.3 m/s^2, per-flight bias 0.2 m/s^2, smoothing 0.2 s), plus mid-flight
blank, frozen and sign-flipped failure modes.

The predictions and bars are fixed in docs/prereg_m22.md.

Resumable: a saved cell is not flown again. A second copy refuses to start.

Outputs:
    results/drag_accel/results.jsonl     one line per (policy, cell)
    results/drag_accel/summary.md        tables and the scorecard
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

TEST_FORESTS = 27_000_000
LAG = 0.07
DRAG = 0.25
IMU_NOISE = 0.3
IMU_BIAS = 0.2
IMU_SMOOTH = 0.2
MID_BLANK_STEP = 75  # 1.5 s at 50 Hz
FREEZE_STEP = 50  # 1.0 s at 50 Hz

HISTORY = m20.HISTORY
BOTH_TRUTH = m20.BOTH_TRUTH
BOTH_EST = m20.BOTH_EST
TRUTH_BLANK = m21.TB
GROUPS = (HISTORY, BOTH_EST, TRUTH_BLANK, BOTH_TRUTH)
WIND_GROUPS = (BOTH_EST, TRUTH_BLANK, BOTH_TRUTH)
LABEL = {
    HISTORY: "velocity history",
    BOTH_EST: "both, trained on the estimate",
    TRUTH_BLANK: "both, trained on the truth with blank flights",
    BOTH_TRUTH: "both, trained on the truth",
}

CALM_DRAG = "dense, calm, drag"
W10_DRAG = "dense, wind 10%, drag"
W20_DRAG = "dense, wind 20%, drag"
W20_EXACT = "dense, wind 20%, drag, exact accel"
W20_NODRAG = "dense, wind 20%, no drag, imu"
W20_MIDBLANK = "dense, wind 20%, drag, mid-flight blank"
W20_FROZEN = "dense, wind 20%, drag, frozen"
W20_FLIPPED = "dense, wind 20%, drag, flipped"
W20_BLANK = "dense, wind 20%, drag, blank"
SPARSE_DRAG = "sparse, wind 10%, drag"

ALL_CELLS = (
    CALM_DRAG,
    W10_DRAG,
    W20_DRAG,
    W20_EXACT,
    W20_NODRAG,
    W20_MIDBLANK,
    W20_FROZEN,
    W20_FLIPPED,
    W20_BLANK,
    SPARSE_DRAG,
)
HISTORY_CELLS = (CALM_DRAG, W10_DRAG, W20_DRAG, W20_NODRAG, SPARSE_DRAG)
SAME_AS = {
    W20_EXACT: W20_DRAG,
    W20_MIDBLANK: W20_DRAG,
    W20_FROZEN: W20_DRAG,
    W20_FLIPPED: W20_DRAG,
    W20_BLANK: W20_DRAG,
}

# cell -> (env_kwargs, mode)
CELL_SPEC = {
    CALM_DRAG: ({"density": 0.80, "motor_lag": LAG, "wind": 0.0, "drag": DRAG}, "imu"),
    W10_DRAG: ({"density": 0.80, "motor_lag": LAG, "wind": 0.10, "drag": DRAG}, "imu"),
    W20_DRAG: ({"density": 0.80, "motor_lag": LAG, "wind": 0.20, "drag": DRAG}, "imu"),
    W20_EXACT: ({"density": 0.80, "motor_lag": LAG, "wind": 0.20, "drag": DRAG}, "exact"),
    W20_NODRAG: ({"density": 0.80, "motor_lag": LAG, "wind": 0.20, "drag": 0.0}, "imu"),
    W20_MIDBLANK: ({"density": 0.80, "motor_lag": LAG, "wind": 0.20, "drag": DRAG}, "mid_blank"),
    W20_FROZEN: ({"density": 0.80, "motor_lag": LAG, "wind": 0.20, "drag": DRAG}, "frozen"),
    W20_FLIPPED: ({"density": 0.80, "motor_lag": LAG, "wind": 0.20, "drag": DRAG}, "flipped"),
    W20_BLANK: ({"density": 0.80, "motor_lag": LAG, "wind": 0.20, "drag": DRAG}, "blank"),
    SPARSE_DRAG: ({"density": 0.15, "motor_lag": LAG, "wind": 0.10, "drag": DRAG}, "imu"),
}


def chosen_policies(max_policies: int = 0) -> dict[str, list[tuple[str, str]]]:
    _, pilots20 = m21.milestone20()
    rows21 = m10.load_results(m21.folders("")["results"])
    tb = m21.chosen_new(rows21, [13000 + 100 * i for i in range(10)], 10, m21.folders("")["policies"])
    assert tb is not None, "milestone 21 results are needed"
    out = {
        HISTORY: pilots20[HISTORY],
        BOTH_EST: pilots20[BOTH_EST],
        TRUTH_BLANK: tb,
        BOTH_TRUTH: pilots20[BOTH_TRUTH],
    }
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
    from forest_flight.estimator import AccelWindEstimator
    from forest_flight.policy import load_policy

    policy = load_policy(path)
    env_kw, mode = CELL_SPEC[cell]
    has_wind = group != HISTORY
    env = ForestFlightEnv(
        **env_kw,
        action_history=8,
        velocity_history=8,
        wind_shown=has_wind,
    )
    if has_wind and mode != "blank":
        if mode == "exact":
            est = AccelWindEstimator(motor_lag=LAG, smoothing=0.0, accel_noise=0.0, accel_bias=0.0)
        else:
            est = AccelWindEstimator(motor_lag=LAG, smoothing=IMU_SMOOTH, accel_noise=IMU_NOISE, accel_bias=IMU_BIAS)
    else:
        est = None

    outcomes = {"success": [], "crashed": [], "out_of_bounds": [], "timed_out": []}
    errors = []
    for k in range(episodes):
        forest = first_seed + k
        obs, _ = env.reset(seed=forest, options={"forest_seed": forest})
        if est is not None:
            est.reset(forest)
        flight_err = []
        frozen_val = None
        step = 0
        while True:
            if has_wind:
                seen = obs.copy()
                if est is not None:
                    val = est.update(obs, env.specific_force)
                    flight_err.append(float(np.linalg.norm(val - obs[-3:])))
                    if mode == "mid_blank" and step >= MID_BLANK_STEP:
                        seen[-3:] = 0.0
                    elif mode == "frozen":
                        if step >= FREEZE_STEP:
                            if frozen_val is None:
                                frozen_val = val.copy()
                            seen[-3:] = frozen_val
                        else:
                            seen[-3:] = val
                    elif mode == "flipped":
                        seen[-3:] = -val
                    else:
                        seen[-3:] = val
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
        if flight_err:
            errors.append(float(np.mean(flight_err)))
    return {
        "pilot": name,
        "group": group,
        "cell": cell,
        "episodes": episodes,
        "first_seed": first_seed,
        **outcomes,
        "wind_error": float(np.mean(errors)) if errors else None,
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
                f"  [{i}/{len(todo)}] {row['pilot']:<18} {row['cell']:<40} {100 * np.mean(row['success']):5.1f}%  "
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
                    f"  [{i}/{len(todo)}] {row['pilot']:<18} {row['cell']:<40} {100 * np.mean(row['success']):5.1f}%  "
                    f"({(time.time() - start) / 60:.1f} min)",
                    flush=True,
                )


def load(results: Path, policies: dict):
    rows = m10.load_results(results)
    if any((n, c) not in rows for _, n, _, c in jobs_for(policies)):
        return None, rows
    s = {}
    for g in GROUPS:
        s[g] = {}
        for c in ALL_CELLS:
            actual = SAME_AS[c] if (g == HISTORY and c in SAME_AS) else c
            s[g][c] = np.array([100 * float(np.mean(rows[(n, actual)]["success"])) for n, _ in policies[g]])
        s[g]["drag_avg"] = np.mean([s[g][CALM_DRAG], s[g][W10_DRAG], s[g][W20_DRAG]], axis=0)
    return s, rows


def analyze(results: Path, policies: dict) -> None:
    se, gap = m15.se, m15.gap
    s, rows = load(results, policies)
    if s is None:
        print("not complete yet: some cells still to fly")
        return
    ep = next(iter(rows.values()))["episodes"]
    fseed = next(iter(rows.values()))["first_seed"]
    cols = list(ALL_CELLS)

    lines = [
        "# Air drag, an accelerometer wind estimate, and partial or wrong inputs: results",
        "",
        f"Nothing was trained. Four existing groups of {len(policies[BOTH_EST])} policies each, at the snapshots chosen in "
        f"milestones 18, 20 and 21. {ep} sealed test forests per cell from seed {fseed:,}. Success in percent, mean over runs. "
        f"70 ms of motor lag throughout. Drag is {DRAG} s^-1 unless stated. The default wind input is the body-frame "
        f"accelerometer estimator (noise {IMU_NOISE} m/s^2, per-flight bias {IMU_BIAS} m/s^2, smoothing {IMU_SMOOTH} s). "
        "Velocity history has no wind input and repeats its matching physical condition in brackets.",
        "",
        "## Success",
        "",
        "| Group | " + " | ".join(cols) + " | drag+IMU mean |",
        "|---|" + "---|" * (len(cols) + 1),
    ]
    for g in GROUPS:
        cells = []
        for c in cols:
            if g == HISTORY and c in SAME_AS:
                cells.append(f"({s[g][c].mean():.1f})")
            else:
                cells.append(f"{s[g][c].mean():.1f}")
        lines.append(f"| {LABEL[g]} ({len(policies[g])}) | " + " | ".join(cells) + f" | {s[g]['drag_avg'].mean():.1f} |")

    lines += ["", "## Spread across runs (both, trained on the estimate)", ""]
    for c in (CALM_DRAG, W20_DRAG, W20_MIDBLANK, W20_FROZEN, W20_FLIPPED, W20_BLANK):
        v = s[BOTH_EST][c]
        lines.append(f"- {c}: {v.min():.1f} to {v.max():.1f}, sd {v.std(ddof=1):.1f}")

    lines += [
        "",
        "## Estimator error in flight (mean distance from true wind, share of weight)",
        "",
        "| Group | " + " | ".join([CALM_DRAG, W10_DRAG, W20_DRAG, W20_EXACT, W20_NODRAG]) + " |",
        "|---|---|---|---|---|---|",
    ]
    for g in WIND_GROUPS:
        errs = [
            f"{np.mean([rows[(n, c)]['wind_error'] for n, _ in policies[g]]):.3f}"
            for c in (CALM_DRAG, W10_DRAG, W20_DRAG, W20_EXACT, W20_NODRAG)
        ]
        lines.append(f"| {LABEL[g]} | " + " | ".join(errs) + " |")

    def verdict(ok: bool) -> str:
        return "Held" if ok else "Wrong"

    be = s[BOTH_EST]
    hi = s[HISTORY]
    d1 = gap(be[W20_DRAG], hi[W20_DRAG])
    d2 = gap(be[CALM_DRAG], hi[CALM_DRAG])
    d3_v = be[W20_DRAG] - be[W20_NODRAG]
    d4_v = be[W20_DRAG] - be[W20_EXACT]
    d5_lo = be[W20_MIDBLANK] - be[W20_BLANK]
    d5_hi = be[W20_DRAG] - be[W20_MIDBLANK]
    d6_v = be[W20_FROZEN] - be[W20_BLANK]
    d7_v = be[W20_FLIPPED] - be[W20_BLANK]
    d8_m = float(be[SPARSE_DRAG].mean())
    imu_vs_blank = be[W20_DRAG] - be[W20_BLANK]
    bt_lead = gap(s[BOTH_TRUTH]["drag_avg"], be["drag_avg"])
    tb_lead = gap(s[TRUTH_BLANK]["drag_avg"], be["drag_avg"])

    lines += [
        "",
        "## Scorecard against docs/prereg_m22.md",
        "",
        "| Prediction | Verdict | Measured |",
        "|---|---|---|",
        f"| D1: both_estimate at least 5 points above history in 20% wind with drag and IMU | {verdict(d1[0] >= 5)} | {d1[0]:+.2f} ({d1[1]:.1f}): {be[W20_DRAG].mean():.1f}% vs {hi[W20_DRAG].mean():.1f}% |",
        f"| D2: both_estimate no more than 4 points below history in calm air with drag and IMU | {verdict(d2[0] >= -4)} | {d2[0]:+.2f} ({d2[1]:.1f}): {be[CALM_DRAG].mean():.1f}% vs {hi[CALM_DRAG].mean():.1f}% |",
        f"| D3: drag costs both_estimate at least 3 points in 20% wind with IMU (paired) | {verdict(d3_v.mean() <= -3)} | {d3_v.mean():+.2f} ({se(d3_v):.1f}) |",
        f"| D4: IMU noise and bias cost both_estimate no more than 5 points under drag in 20% wind (paired) | {verdict(d4_v.mean() >= -5)} | {d4_v.mean():+.2f} ({se(d4_v):.1f}) |",
        f"| D5: mid-flight blank lands at least 5 below IMU and at least 5 above whole-flight blank (paired) | {verdict(d5_hi.mean() >= 5 and d5_lo.mean() >= 5)} | {(-d5_hi).mean():+.2f} ({se(d5_hi):.1f}) vs IMU, {d5_lo.mean():+.2f} ({se(d5_lo):.1f}) vs blank |",
        f"| D6: frozen at 1.0 s beats whole-flight blank by at least 5 points in 20% wind with drag (paired) | {verdict(d6_v.mean() >= 5)} | {d6_v.mean():+.2f} ({se(d6_v):.1f}) |",
        f"| D7: sign-flipped input is at least 15 points below whole-flight blank in 20% wind with drag (paired) | {verdict(d7_v.mean() <= -15)} | {d7_v.mean():+.2f} ({se(d7_v):.1f}) |",
        f"| D8: sparse forest with 10% wind and drag stays at least 97% | {verdict(d8_m >= 97)} | {d8_m:.1f}% |",
        "",
    ]

    earns = bool(d1[0] >= 5 and d2[0] >= -4 and imu_vs_blank.mean() >= 10)
    wrong_mode = bool(d7_v.mean() <= -15)
    truth_lead = bool(bt_lead[0] >= 3 and tb_lead[0] >= 3)
    lines += [
        f"The accelerometer wind estimate still earns its keep when air drag is in the simulator (D1, D2, and IMU at least 10 above blank at 20% wind with drag): "
        f"{'yes' if earns else 'no'}. D1 {d1[0]:+.1f}, D2 {d2[0]:+.1f}, IMU minus blank {imu_vs_blank.mean():+.1f} ({se(imu_vs_blank):.1f}).",
        f"An actively wrong wind input is a failure mode that blank-input resilience does not cover (D7): {'yes' if wrong_mode else 'no'}. {d7_v.mean():+.1f} ({se(d7_v):.1f}).",
        f"Training on the true wind keeps its lead over both_estimate under drag and IMU noise (both_truth and truth_blank each at least 3 above on the 3-condition drag+IMU mean): "
        f"{'yes' if truth_lead else 'no'}. both_truth {bt_lead[0]:+.1f} ({bt_lead[1]:.1f}), truth_blank {tb_lead[0]:+.1f} ({tb_lead[1]:.1f}).",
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
    parser.add_argument("--tag", default="", help="write to separate folders, for trial runs of the script")
    args = parser.parse_args()
    suffix = f"_{args.tag}" if args.tag else ""
    results = ROOT / "results" / f"drag_accel{suffix}"
    runs = ROOT / "runs" / f"drag_accel{suffix}"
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
