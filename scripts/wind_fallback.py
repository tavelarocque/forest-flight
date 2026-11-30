"""Reference-switching fallback for WindConsistencyMonitor: recovery vs reference-fault risk.

    python scripts/wind_fallback.py              # fly all 260 sealed cells, summarise
    python scripts/wind_fallback.py --analyze    # only rebuild the summary
    python scripts/wind_fallback.py --tag trial --episodes 2 --max-policies 2 --test-seed 5000 --workers 1
                                                 # short dry run in separate folders

Nothing is trained. Flies `unified` (M25 last snapshot, 10) and `both_estimate` (M20
chosen snapshot, 10) on 200 sealed forests per cell from seed 32,000,000 at density 0.80,
70 ms lag, linear drag 0.25 s^-1, comparing `WindConsistencyMonitor(fallback="reference")`
against `fallback="blank"` and unmonitored flight.

The predictions and bars are fixed in docs/prereg_m27.md.

Resumable: a saved cell is not flown again. A second copy refuses to start.

Outputs:
    results/wind_fallback/results.jsonl     one line per (policy, cell)
    results/wind_fallback/summary.md        tables and the scorecard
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

TEST_FORESTS = 32_000_000
LAG = 0.07
DRAG = 0.25
IMU_NOISE = 0.3
IMU_BIAS = 0.2
IMU_SMOOTH = 0.2
VEL_NOISE = 0.02
VEL_NOISE_HIGH = 0.05
VEL_SMOOTH = 0.2
MON_THRESHOLD = 0.15
MON_TRIP_STEPS = 5
MON_WARMUP = 10
MID_FLIP_STEP = 75  # 1.5 s at 50 Hz
FREEZE_STEP = 50  # 1.0 s at 50 Hz
LARGE_BIAS = 0.30  # share of weight

UNIFIED = "unified"
BOTH_EST = "both_estimate"
GROUPS = (UNIFIED, BOTH_EST)
LABEL = {
    UNIFIED: "unified (M25 last)",
    BOTH_EST: "both_estimate (M20 chosen)",
}

CALM_RAW = "calm, imu, unmonitored"
CALM_REF = "calm, imu, ref_fallback"
W20_RAW = "wind 20%, imu, unmonitored"
W20_REF = "wind 20%, imu, ref_fallback"
FLIP_RAW = "wind 20%, flipped, unmonitored"
FLIP_BLANK = "wind 20%, flipped, blank_fallback"
FLIP_REF = "wind 20%, flipped, ref_fallback"
BIAS_RAW = "wind 20%, large bias, unmonitored"
BIAS_BLANK = "wind 20%, large bias, blank_fallback"
BIAS_REF = "wind 20%, large bias, ref_fallback"
MFLIP_BLANK = "wind 20%, mid-flight flip, blank_fallback"
MFLIP_REF = "wind 20%, mid-flight flip, ref_fallback"
FRZ_RAW = "wind 20%, frozen, unmonitored"
FRZ_BLANK = "wind 20%, frozen, blank_fallback"
FRZ_REF = "wind 20%, frozen, ref_fallback"
FLIP_NOISY_REF = "wind 20%, flipped, noisy ref 0.05, ref_fallback"
REFFLIP_BLANK = "wind 20%, ref flipped, blank_fallback"
REFFLIP_REF = "wind 20%, ref flipped, ref_fallback"

UNIFIED_CELLS = (
    CALM_RAW, CALM_REF,
    W20_RAW, W20_REF,
    FLIP_RAW, FLIP_BLANK, FLIP_REF,
    BIAS_RAW, BIAS_BLANK, BIAS_REF,
    MFLIP_BLANK, MFLIP_REF,
    FRZ_RAW, FRZ_BLANK, FRZ_REF,
    FLIP_NOISY_REF,
    REFFLIP_BLANK, REFFLIP_REF,
)

BOTH_EST_CELLS = (
    W20_RAW,
    FLIP_BLANK, FLIP_REF,
    BIAS_RAW, BIAS_BLANK, BIAS_REF,
    FRZ_RAW, FRZ_REF,
)

# cell -> (wind, primary_mode, ref_mode, ref_noise, fallback)
# fallback: None (unmonitored), "blank", or "reference"
CELL_SPEC = {
    CALM_RAW: (0.00, "normal", "normal", VEL_NOISE, None),
    CALM_REF: (0.00, "normal", "normal", VEL_NOISE, "reference"),
    W20_RAW: (0.20, "normal", "normal", VEL_NOISE, None),
    W20_REF: (0.20, "normal", "normal", VEL_NOISE, "reference"),
    FLIP_RAW: (0.20, "flipped", "normal", VEL_NOISE, None),
    FLIP_BLANK: (0.20, "flipped", "normal", VEL_NOISE, "blank"),
    FLIP_REF: (0.20, "flipped", "normal", VEL_NOISE, "reference"),
    BIAS_RAW: (0.20, "bias", "normal", VEL_NOISE, None),
    BIAS_BLANK: (0.20, "bias", "normal", VEL_NOISE, "blank"),
    BIAS_REF: (0.20, "bias", "normal", VEL_NOISE, "reference"),
    MFLIP_BLANK: (0.20, "mid_flip", "normal", VEL_NOISE, "blank"),
    MFLIP_REF: (0.20, "mid_flip", "normal", VEL_NOISE, "reference"),
    FRZ_RAW: (0.20, "frozen", "normal", VEL_NOISE, None),
    FRZ_BLANK: (0.20, "frozen", "normal", VEL_NOISE, "blank"),
    FRZ_REF: (0.20, "frozen", "normal", VEL_NOISE, "reference"),
    FLIP_NOISY_REF: (0.20, "flipped", "normal", VEL_NOISE_HIGH, "reference"),
    REFFLIP_BLANK: (0.20, "normal", "flipped", VEL_NOISE, "blank"),
    REFFLIP_REF: (0.20, "normal", "flipped", VEL_NOISE, "reference"),
}


def chosen_policies(max_policies: int = 0) -> dict[str, list[tuple[str, str]]]:
    _, pilots20 = m21.milestone20()
    uni_dir = ROOT / "policies" / "unified_recipe"
    out = {
        UNIFIED: [(m10.name(15000 + 100 * i, 20), str(uni_dir / f"{m10.name(15000 + 100 * i, 20)}.zip")) for i in range(10)],
        BOTH_EST: pilots20[BOTH_EST],
    }
    if max_policies > 0:
        out = {g: v[:max_policies] for g, v in out.items()}
    return out


def cells_for(group: str) -> tuple[str, ...]:
    return UNIFIED_CELLS if group == UNIFIED else BOTH_EST_CELLS


def jobs_for(policies: dict[str, list[tuple[str, str]]]) -> list[tuple[str, str, str, str]]:
    return [(g, name, path, cell) for g in GROUPS for name, path in policies[g] for cell in cells_for(g)]


def fly_cell(group: str, name: str, path: str, cell: str, episodes: int, first_seed: int) -> dict:
    from forest_flight.env import ForestFlightEnv
    from forest_flight.estimator import AccelWindEstimator, WindConsistencyMonitor, WindEstimator
    from forest_flight.policy import load_policy

    policy = load_policy(path)
    wind, p_mode, r_mode, r_noise, fallback = CELL_SPEC[cell]
    monitored = fallback is not None
    env = ForestFlightEnv(
        density=0.80,
        motor_lag=LAG,
        wind=wind,
        drag=DRAG,
        action_history=8,
        velocity_history=8,
        wind_shown=True,
    )
    est_a = AccelWindEstimator(motor_lag=LAG, smoothing=IMU_SMOOTH, accel_noise=IMU_NOISE, accel_bias=IMU_BIAS)
    est_v = WindEstimator(motor_lag=LAG, smoothing=VEL_SMOOTH, velocity_noise=r_noise) if monitored else None
    mon = (
        WindConsistencyMonitor(
            threshold=MON_THRESHOLD,
            trip_steps=MON_TRIP_STEPS,
            warmup_steps=MON_WARMUP,
            latch=True,
            fallback=fallback,
        )
        if monitored
        else None
    )

    outcomes = {"success": [], "crashed": [], "out_of_bounds": [], "timed_out": []}
    tripped_list, trip_steps = [], []
    for k in range(episodes):
        forest = first_seed + k
        obs, _ = env.reset(seed=forest, options={"forest_seed": forest})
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
            seen = obs.copy()
            pa = est_a.update(obs, env.specific_force)
            if p_mode == "flipped":
                p = -pa
            elif p_mode == "bias":
                p = pa + env.sim.rot.T @ bias_world
            elif p_mode == "mid_flip":
                p = -pa if step >= MID_FLIP_STEP else pa
            elif p_mode == "frozen":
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
                if r_mode == "flipped":
                    rv = -rv
                p = mon.check(p, rv)
            seen[-3:] = p
            action = policy(seen)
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
                f"  [{i}/{len(todo)}] {row['pilot']:<16} {row['cell']:<44} {100 * np.mean(row['success']):5.1f}%  "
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
                    f"  [{i}/{len(todo)}] {row['pilot']:<16} {row['cell']:<44} {100 * np.mean(row['success']):5.1f}%  "
                    f"({(time.time() - start) / 60:.1f} min)",
                    flush=True,
                )


def load(results: Path, policies: dict):
    rows = m10.load_results(results)
    if any((n, c) not in rows for _, n, _, c in jobs_for(policies)):
        return None, rows
    s, trips = {}, {}
    for g in GROUPS:
        cells = cells_for(g)
        s[g] = {c: np.array([100 * float(np.mean(rows[(n, c)]["success"])) for n, _ in policies[g]]) for c in cells}
        trips[g] = {
            c: np.array([100 * float(rows[(n, c)]["trip_rate"]) for n, _ in policies[g]])
            for c in cells
            if CELL_SPEC[c][4] is not None
        }
    return (s, trips), rows


def analyze(results: Path, policies: dict) -> None:
    se = m15.se
    loaded, rows = load(results, policies)
    if loaded is None:
        print("not complete yet: some cells still to fly")
        return
    s, trips = loaded
    ep = next(iter(rows.values()))["episodes"]
    fseed = next(iter(rows.values()))["first_seed"]

    u, be = s[UNIFIED], s[BOTH_EST]
    tu, tbe = trips[UNIFIED], trips[BOTH_EST]

    lines = [
        "# Reference-switching fallback for WindConsistencyMonitor: results",
        "",
        f"Nothing was trained. `unified` ({len(policies[UNIFIED])}) and `both_estimate` ({len(policies[BOTH_EST])}) "
        f"on {ep} sealed test forests per cell from seed {fseed:,}. Density 0.80, 70 ms motor lag, linear drag "
        f"{DRAG} s^-1. Monitor: threshold {MON_THRESHOLD}, {MON_TRIP_STEPS} consecutive steps, warm-up {MON_WARMUP} "
        f"steps, latched.",
        "",
        "## Primary group (`unified`, M25 last snapshot)",
        "",
        "| Condition | Unmonitored | Blank fallback | Ref fallback | Ref - Blank (SE) | Ref trip rate (%) |",
        "|---|---|---|---|---|---|",
        f"| calm, imu | {u[CALM_RAW].mean():.1f} | | {u[CALM_REF].mean():.1f} | | {tu[CALM_REF].mean():.1f} |",
        f"| wind 20%, imu | {u[W20_RAW].mean():.1f} | | {u[W20_REF].mean():.1f} | | {tu[W20_REF].mean():.1f} |",
        f"| wind 20%, flipped (-imu) | {u[FLIP_RAW].mean():.1f} | {u[FLIP_BLANK].mean():.1f} | {u[FLIP_REF].mean():.1f} | {(u[FLIP_REF] - u[FLIP_BLANK]).mean():+.1f} ({se(u[FLIP_REF] - u[FLIP_BLANK]):.1f}) | {tu[FLIP_REF].mean():.1f} |",
        f"| wind 20%, large bias (+0.30) | {u[BIAS_RAW].mean():.1f} | {u[BIAS_BLANK].mean():.1f} | {u[BIAS_REF].mean():.1f} | {(u[BIAS_REF] - u[BIAS_BLANK]).mean():+.1f} ({se(u[BIAS_REF] - u[BIAS_BLANK]):.1f}) | {tu[BIAS_REF].mean():.1f} |",
        f"| wind 20%, mid-flight flip (1.5 s) | | {u[MFLIP_BLANK].mean():.1f} | {u[MFLIP_REF].mean():.1f} | {(u[MFLIP_REF] - u[MFLIP_BLANK]).mean():+.1f} ({se(u[MFLIP_REF] - u[MFLIP_BLANK]):.1f}) | {tu[MFLIP_REF].mean():.1f} |",
        f"| wind 20%, frozen (1.0 s) | {u[FRZ_RAW].mean():.1f} | {u[FRZ_BLANK].mean():.1f} | {u[FRZ_REF].mean():.1f} | {(u[FRZ_REF] - u[FRZ_BLANK]).mean():+.1f} ({se(u[FRZ_REF] - u[FRZ_BLANK]):.1f}) | {tu[FRZ_REF].mean():.1f} |",
        f"| wind 20%, flipped, noisy ref 0.05 | {u[FLIP_RAW].mean():.1f} | {u[FLIP_BLANK].mean():.1f} | {u[FLIP_NOISY_REF].mean():.1f} | {(u[FLIP_NOISY_REF] - u[FLIP_BLANK]).mean():+.1f} ({se(u[FLIP_NOISY_REF] - u[FLIP_BLANK]):.1f}) | {tu[FLIP_NOISY_REF].mean():.1f} |",
        f"| wind 20%, ref flipped (-vel) | {u[W20_RAW].mean():.1f} | {u[REFFLIP_BLANK].mean():.1f} | {u[REFFLIP_REF].mean():.1f} | {(u[REFFLIP_REF] - u[REFFLIP_BLANK]).mean():+.1f} ({se(u[REFFLIP_REF] - u[REFFLIP_BLANK]):.1f}) | {tu[REFFLIP_REF].mean():.1f} |",
        "",
        "## Continuity group (`both_estimate`, M20 chosen snapshot)",
        "",
        "| Condition | Unmonitored | Blank fallback | Ref fallback | Ref - Blank (SE) | Ref trip rate (%) |",
        "|---|---|---|---|---|---|",
        f"| wind 20%, imu | {be[W20_RAW].mean():.1f} | | | | |",
        f"| wind 20%, flipped (-imu) | | {be[FLIP_BLANK].mean():.1f} | {be[FLIP_REF].mean():.1f} | {(be[FLIP_REF] - be[FLIP_BLANK]).mean():+.1f} ({se(be[FLIP_REF] - be[FLIP_BLANK]):.1f}) | {tbe[FLIP_REF].mean():.1f} |",
        f"| wind 20%, large bias (+0.30) | {be[BIAS_RAW].mean():.1f} | {be[BIAS_BLANK].mean():.1f} | {be[BIAS_REF].mean():.1f} | {(be[BIAS_REF] - be[BIAS_BLANK]).mean():+.1f} ({se(be[BIAS_REF] - be[BIAS_BLANK]):.1f}) | {tbe[BIAS_REF].mean():.1f} |",
        f"| wind 20%, frozen (1.0 s) | {be[FRZ_RAW].mean():.1f} | | {be[FRZ_REF].mean():.1f} | | {tbe[FRZ_REF].mean():.1f} |",
        "",
        "## Spread across runs (`unified`)",
        "",
    ]
    for c in (W20_RAW, FLIP_BLANK, FLIP_REF, BIAS_RAW, BIAS_REF, MFLIP_REF, FRZ_RAW, FRZ_REF, FLIP_NOISY_REF, REFFLIP_BLANK, REFFLIP_REF):
        v = u[c]
        lines.append(f"- {c}: {v.min():.1f} to {v.max():.1f}, sd {v.std(ddof=1):.1f}")

    def verdict(ok: bool) -> str:
        return "Held" if ok else "Wrong"

    s1_c = u[CALM_REF] - u[CALM_RAW]
    s1_w = u[W20_REF] - u[W20_RAW]
    s1_tc, s1_tw = tu[CALM_REF].mean(), tu[W20_REF].mean()
    s2_b = u[FLIP_REF] - u[FLIP_BLANK]
    s2_n = u[FLIP_REF] - u[W20_RAW]
    s3_raw = u[BIAS_REF] - u[BIAS_RAW]
    s3_blk = u[BIAS_REF] - u[BIAS_BLANK]
    s4_d = u[MFLIP_REF] - u[MFLIP_BLANK]
    s5_blk = u[FRZ_REF] - u[FRZ_BLANK]
    s5_raw = u[FRZ_REF] - u[FRZ_RAW]
    s6_d = u[FLIP_NOISY_REF] - u[FLIP_BLANK]
    s7_d = u[REFFLIP_REF] - u[REFFLIP_BLANK]
    s8_flp = be[FLIP_REF] - be[FLIP_BLANK]
    s8_bis = be[BIAS_REF] - be[BIAS_BLANK]

    ok1 = bool(s1_c.mean() >= -1.0 and s1_tc < 2.0 and s1_w.mean() >= -1.5 and s1_tw < 5.0)
    ok2 = bool(s2_b.mean() >= 15.0 and s2_n.mean() >= -5.0)
    ok3 = bool(s3_raw.mean() >= 15.0 and s3_blk.mean() >= 15.0)
    ok4 = bool(s4_d.mean() >= 10.0)
    ok5 = bool(s5_blk.mean() >= 8.0 and s5_raw.mean() >= 2.0)
    ok6 = bool(s6_d.mean() >= 12.0)
    ok7 = bool(s7_d.mean() <= -15.0)
    ok8 = bool(s8_flp.mean() >= 15.0 and s8_bis.mean() >= 15.0)

    lines += [
        "",
        "## Scorecard against docs/prereg_m27.md",
        "",
        "| Prediction | Verdict | Measured |",
        "|---|---|---|",
        f"| S1: normal calm (<=1 pt, <2% trips) and 20% wind (<=1.5 pts, <5% trips) | {verdict(ok1)} | calm {s1_c.mean():+.2f} ({se(s1_c):.1f}) {s1_tc:.1f}%, wind {s1_w.mean():+.2f} ({se(s1_w):.1f}) {s1_tw:.1f}% |",
        f"| S2: flipped ref beats blank >=15 pts and within 5 pts of normal IMU | {verdict(ok2)} | vs blank {s2_b.mean():+.2f} ({se(s2_b):.1f}), vs normal {s2_n.mean():+.2f} ({se(s2_n):.1f}) |",
        f"| S3: large bias (+0.30) ref beats unmonitored >=15 and blank >=15 pts | {verdict(ok3)} | vs raw {s3_raw.mean():+.2f} ({se(s3_raw):.1f}), vs blank {s3_blk.mean():+.2f} ({se(s3_blk):.1f}) |",
        f"| S4: mid-flight flip (1.5 s) ref beats blank >=10 pts | {verdict(ok4)} | {s4_d.mean():+.2f} ({se(s4_d):.1f}) |",
        f"| S5: frozen (1.0 s) ref beats blank >=8 pts and unmonitored >=2 pts | {verdict(ok5)} | vs blank {s5_blk.mean():+.2f} ({se(s5_blk):.1f}), vs raw {s5_raw.mean():+.2f} ({se(s5_raw):.1f}) |",
        f"| S6: flipped with noisy ref (0.05 m/s) beats blank >=12 pts | {verdict(ok6)} | {s6_d.mean():+.2f} ({se(s6_d):.1f}) |",
        f"| S7: reference flipped (-vel) loses >=15 pts vs blank | {verdict(ok7)} | {s7_d.mean():+.2f} ({se(s7_d):.1f}) |",
        f"| S8: both_estimate ref beats blank >=15 pts on flipped and large bias | {verdict(ok8)} | flipped {s8_flp.mean():+.2f} ({se(s8_flp):.1f}), bias {s8_bis.mean():+.2f} ({se(s8_bis):.1f}) |",
        "",
        f"Switching to the dissimilar reference estimate on monitor trip recovers near-normal performance across primary accelerometer faults, removing the blank-floor ceiling and the frozen-sensor trade-off (S1 to S5): {'yes' if (ok1 and ok2 and ok3 and ok4 and ok5) else 'no'}.",
        f"Switching to an unverified reference carries a severe failure mode when the reference itself is the faulty sensor (S7): {'yes' if ok7 else 'no'}. {s7_d.mean():+.1f} ({se(s7_d):.1f}).",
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
    results = ROOT / "results" / f"wind_fallback{suffix}"
    runs = ROOT / "runs" / f"wind_fallback{suffix}"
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
