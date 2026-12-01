"""Tightened three-way fault isolation with unlatching for WindConsistencyMonitor (M30).

    python scripts/wind_isolation_v2.py              # fly all 280 sealed cells, summarise
    python scripts/wind_isolation_v2.py --analyze    # only rebuild the summary
    python scripts/wind_isolation_v2.py --tag trial --episodes 2 --max-policies 2 --test-seed 5000 --workers 1
                                                     # short dry run in separate folders

Nothing is trained. Flies `unified` (M25 last snapshot, 10) and `both_estimate` (M20
chosen snapshot, 10) on 200 sealed forests per cell from seed 35,000,000 at density 0.80,
70 ms lag, linear drag 0.25 s^-1, comparing tightened unlatchable isolation (`isolate_v2`)
head-to-head against M28 `isolate_v1`, `fallback="blank"`, `fallback="reference"`, and
unmonitored flight across primary faults, reference faults, and dual faults.

The predictions and bars are fixed in docs/prereg_m30.md.

Resumable: a saved cell is not flown again. A second copy refuses to start.

Outputs:
    results/wind_isolation_v2/results.jsonl     one line per (policy, cell)
    results/wind_isolation_v2/summary.md        tables and the scorecard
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

TEST_FORESTS = 35_000_000
LAG = 0.07
DRAG = 0.25
IMU_NOISE = 0.3
IMU_BIAS = 0.2
IMU_SMOOTH = 0.2
VEL_NOISE = 0.02
VEL_SMOOTH = 0.2
TILT_SMOOTH = 0.8
MON_THRESHOLD = 0.15
MON_TRIP_STEPS = 5
MON_WARMUP = 10

# M28 baseline isolation params
V1_MARGIN = 0.10
V1_MAX_ERR = 0.15
V1_STEPS = 5
V1_WARMUP = 50

# M30 tightened unlatchable isolation params (calibrated on training seeds 5000..5039)
V2_MARGIN = 0.12
V2_MAX_ERR = 0.13
V2_STEPS = 15
V2_WARMUP = 25
V2_UNLATCH_ERR = 0.20
V2_UNLATCH_STEPS = 15

MID_FLIP_STEP = 75  # 1.5 s at 50 Hz
FREEZE_STEP = 50  # 1.0 s at 50 Hz
LARGE_BIAS = 0.30  # share of weight

UNIFIED = "unified"
BOTH_EST = "both_estimate"
GROUPS = (UNIFIED, BOTH_EST)

CALM_RAW = "calm, imu, unmonitored"
CALM_V2 = "calm, imu, isolate_v2"
W20_RAW = "wind 20%, imu, unmonitored"
W20_V2 = "wind 20%, imu, isolate_v2"
FLIP_BLANK = "wind 20%, flipped, blank_fallback"
FLIP_REF = "wind 20%, flipped, ref_fallback"
FLIP_V1 = "wind 20%, flipped, isolate_v1"
FLIP_V2 = "wind 20%, flipped, isolate_v2"
BIAS_BLANK = "wind 20%, large bias, blank_fallback"
BIAS_V2 = "wind 20%, large bias, isolate_v2"
MFLIP_BLANK = "wind 20%, mid-flight flip, blank_fallback"
MFLIP_V2 = "wind 20%, mid-flight flip, isolate_v2"
FRZ_RAW = "wind 20%, frozen, unmonitored"
FRZ_V2 = "wind 20%, frozen, isolate_v2"
RFLIP_BLANK = "wind 20%, ref flipped, blank_fallback"
RFLIP_REF = "wind 20%, ref flipped, ref_fallback"
RFLIP_V1 = "wind 20%, ref flipped, isolate_v1"
RFLIP_V2 = "wind 20%, ref flipped, isolate_v2"
RBIAS_REF = "wind 20%, ref large bias, ref_fallback"
RBIAS_V2 = "wind 20%, ref large bias, isolate_v2"
DUAL_BLANK = "wind 20%, dual fault, blank_fallback"
DUAL_V1 = "wind 20%, dual fault, isolate_v1"
DUAL_V2 = "wind 20%, dual fault, isolate_v2"

UNIFIED_CELLS = (
    CALM_RAW, CALM_V2,
    W20_RAW, W20_V2,
    FLIP_BLANK, FLIP_REF, FLIP_V1, FLIP_V2,
    BIAS_BLANK, BIAS_V2,
    MFLIP_BLANK, MFLIP_V2,
    FRZ_RAW, FRZ_V2,
    RFLIP_BLANK, RFLIP_REF, RFLIP_V1, RFLIP_V2,
    RBIAS_REF, RBIAS_V2,
    DUAL_BLANK, DUAL_V1, DUAL_V2,
)

BOTH_EST_CELLS = (
    FLIP_BLANK, FLIP_V2,
    RFLIP_REF, RFLIP_V2,
    DUAL_V2,
)

# cell -> (wind, primary_mode, ref_mode, mode)
# mode: None (unmonitored), "blank", "reference", "isolate_v1", or "isolate_v2"
CELL_SPEC = {
    CALM_RAW: (0.00, "normal", "normal", None),
    CALM_V2: (0.00, "normal", "normal", "isolate_v2"),
    W20_RAW: (0.20, "normal", "normal", None),
    W20_V2: (0.20, "normal", "normal", "isolate_v2"),
    FLIP_BLANK: (0.20, "flipped", "normal", "blank"),
    FLIP_REF: (0.20, "flipped", "normal", "reference"),
    FLIP_V1: (0.20, "flipped", "normal", "isolate_v1"),
    FLIP_V2: (0.20, "flipped", "normal", "isolate_v2"),
    BIAS_BLANK: (0.20, "bias", "normal", "blank"),
    BIAS_V2: (0.20, "bias", "normal", "isolate_v2"),
    MFLIP_BLANK: (0.20, "mid_flip", "normal", "blank"),
    MFLIP_V2: (0.20, "mid_flip", "normal", "isolate_v2"),
    FRZ_RAW: (0.20, "frozen", "normal", None),
    FRZ_V2: (0.20, "frozen", "normal", "isolate_v2"),
    RFLIP_BLANK: (0.20, "normal", "flipped", "blank"),
    RFLIP_REF: (0.20, "normal", "flipped", "reference"),
    RFLIP_V1: (0.20, "normal", "flipped", "isolate_v1"),
    RFLIP_V2: (0.20, "normal", "flipped", "isolate_v2"),
    RBIAS_REF: (0.20, "normal", "bias", "reference"),
    RBIAS_V2: (0.20, "normal", "bias", "isolate_v2"),
    DUAL_BLANK: (0.20, "flipped", "bias", "blank"),
    DUAL_V1: (0.20, "flipped", "bias", "isolate_v1"),
    DUAL_V2: (0.20, "flipped", "bias", "isolate_v2"),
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


def make_monitor(mode: str | None):
    from forest_flight.estimator import WindConsistencyMonitor

    if mode is None:
        return None
    if mode in ("blank", "reference"):
        return WindConsistencyMonitor(
            threshold=MON_THRESHOLD,
            trip_steps=MON_TRIP_STEPS,
            warmup_steps=MON_WARMUP,
            latch=True,
            fallback=mode,
        )
    if mode == "isolate_v1":
        return WindConsistencyMonitor(
            threshold=MON_THRESHOLD,
            trip_steps=MON_TRIP_STEPS,
            warmup_steps=MON_WARMUP,
            latch=True,
            fallback="isolate",
            isolate_margin=V1_MARGIN,
            isolate_max_err=V1_MAX_ERR,
            isolate_steps=V1_STEPS,
            isolate_warmup=V1_WARMUP,
            isolate_unlatch_err=None,
        )
    if mode == "isolate_v2":
        return WindConsistencyMonitor(
            threshold=MON_THRESHOLD,
            trip_steps=MON_TRIP_STEPS,
            warmup_steps=MON_WARMUP,
            latch=True,
            fallback="isolate",
            isolate_margin=V2_MARGIN,
            isolate_max_err=V2_MAX_ERR,
            isolate_steps=V2_STEPS,
            isolate_warmup=V2_WARMUP,
            isolate_unlatch_err=V2_UNLATCH_ERR,
            isolate_unlatch_steps=V2_UNLATCH_STEPS,
        )
    raise ValueError(f"unknown mode: {mode}")


def fly_cell(group: str, name: str, path: str, cell: str, episodes: int, first_seed: int) -> dict:
    from forest_flight.env import ForestFlightEnv
    from forest_flight.estimator import AccelWindEstimator, TiltWindEstimator, WindEstimator
    from forest_flight.policy import load_policy

    policy = load_policy(path)
    wind, p_mode, r_mode, mode = CELL_SPEC[cell]
    monitored = mode is not None
    uses_arbiter = mode in ("isolate_v1", "isolate_v2")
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
    est_v = WindEstimator(motor_lag=LAG, smoothing=VEL_SMOOTH, velocity_noise=VEL_NOISE) if monitored else None
    est_t = TiltWindEstimator(motor_lag=LAG, smoothing=TILT_SMOOTH) if uses_arbiter else None
    mon = make_monitor(mode)

    outcomes = {"success": [], "crashed": [], "out_of_bounds": [], "timed_out": []}
    tripped_list, trip_steps = [], []
    iso_p, iso_r, iso_b, ever_iso, unlatched, iso_steps = [], [], [], [], [], []
    for k in range(episodes):
        forest = first_seed + k
        obs, _ = env.reset(seed=forest, options={"forest_seed": forest})
        est_a.reset(forest)
        if est_v is not None:
            est_v.reset(forest)
        if est_t is not None:
            est_t.reset(forest)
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
                elif r_mode == "bias":
                    rv = rv + env.sim.rot.T @ bias_world
                ta = est_t.update(obs) if est_t is not None else None
                p = mon.check(p, rv, arbiter=ta)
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
            if uses_arbiter:
                iso_p.append(int(mon.isolated == "primary"))
                iso_r.append(int(mon.isolated == "reference"))
                iso_b.append(int(mon.tripped and mon.isolated is None))
                ever_iso.append(int(mon.ever_isolated is not None))
                unlatched.append(int(mon.unlatch_count > 0))
                if mon.isolate_step is not None:
                    iso_steps.append(mon.isolate_step)
    return {
        "pilot": name,
        "group": group,
        "cell": cell,
        "episodes": episodes,
        "first_seed": first_seed,
        **outcomes,
        "trip_rate": float(np.mean(tripped_list)) if tripped_list else None,
        "mean_trip_step": float(np.mean(trip_steps)) if trip_steps else None,
        "iso_primary_rate": float(np.mean(iso_p)) if iso_p else None,
        "iso_reference_rate": float(np.mean(iso_r)) if iso_r else None,
        "iso_blank_rate": float(np.mean(iso_b)) if iso_b else None,
        "ever_iso_rate": float(np.mean(ever_iso)) if ever_iso else None,
        "unlatch_rate": float(np.mean(unlatched)) if unlatched else None,
        "mean_isolate_step": float(np.mean(iso_steps)) if iso_steps else None,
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
    s, trips, iso = {}, {}, {}
    for g in GROUPS:
        cells = cells_for(g)
        s[g] = {c: np.array([100 * float(np.mean(rows[(n, c)]["success"])) for n, _ in policies[g]]) for c in cells}
        trips[g] = {
            c: np.array([100 * float(rows[(n, c)]["trip_rate"]) for n, _ in policies[g]])
            for c in cells
            if CELL_SPEC[c][3] is not None
        }
        iso[g] = {
            c: {
                "primary": np.array([100 * float(rows[(n, c)]["iso_primary_rate"]) for n, _ in policies[g]]),
                "reference": np.array([100 * float(rows[(n, c)]["iso_reference_rate"]) for n, _ in policies[g]]),
                "blank": np.array([100 * float(rows[(n, c)]["iso_blank_rate"]) for n, _ in policies[g]]),
                "ever": np.array([100 * float(rows[(n, c)]["ever_iso_rate"]) for n, _ in policies[g]]),
                "unlatch": np.array([100 * float(rows[(n, c)]["unlatch_rate"]) for n, _ in policies[g]]),
            }
            for c in cells
            if CELL_SPEC[c][3] in ("isolate_v1", "isolate_v2")
        }
    return (s, trips, iso), rows


def analyze(results: Path, policies: dict) -> None:
    se = m15.se
    loaded, rows = load(results, policies)
    if loaded is None:
        print("not complete yet: some cells still to fly")
        return
    s, trips, iso = loaded
    ep = next(iter(rows.values()))["episodes"]
    fseed = next(iter(rows.values()))["first_seed"]

    u, be = s[UNIFIED], s[BOTH_EST]
    tu = trips[UNIFIED]
    iu, ibe = iso[UNIFIED], iso[BOTH_EST]

    def iso_str(d: dict, c: str) -> str:
        return f"P:{d[c]['primary'].mean():.0f}% R:{d[c]['reference'].mean():.0f}% B:{d[c]['blank'].mean():.0f}%"

    lines = [
        "# Tightened three-way wind fault isolation with unlatching (M30): results",
        "",
        f"Nothing was trained. `unified` ({len(policies[UNIFIED])}) and `both_estimate` ({len(policies[BOTH_EST])}) "
        f"on {ep} sealed test forests per cell from seed {fseed:,}. Density 0.80, 70 ms motor lag, linear drag "
        f"{DRAG} s^-1. `isolate_v2`: margin {V2_MARGIN}, max_err {V2_MAX_ERR}, confirm {V2_STEPS} steps, "
        f"warm-up {V2_WARMUP} steps, unlatch_err {V2_UNLATCH_ERR} ({V2_UNLATCH_STEPS} steps). "
        f"`isolate_v1` (M28): margin {V1_MARGIN}, max_err {V1_MAX_ERR}, confirm {V1_STEPS}, warm-up {V1_WARMUP}, permanent latch.",
        "",
        "## Primary group (`unified`, M25 last snapshot)",
        "",
        "| Condition | Unmonitored | Blank | Ref | M28 v1 | M30 v2 | v2 - Blank (SE) | v2 End (P/R/B) |",
        "|---|---|---|---|---|---|---|---|",
        f"| calm, imu | {u[CALM_RAW].mean():.1f} | | | | {u[CALM_V2].mean():.1f} | | trips {tu[CALM_V2].mean():.1f}% |",
        f"| wind 20%, imu | {u[W20_RAW].mean():.1f} | | | | {u[W20_V2].mean():.1f} | | trips {tu[W20_V2].mean():.1f}% |",
        f"| wind 20%, flipped (-imu) | | {u[FLIP_BLANK].mean():.1f} | {u[FLIP_REF].mean():.1f} | {u[FLIP_V1].mean():.1f} | {u[FLIP_V2].mean():.1f} | {(u[FLIP_V2] - u[FLIP_BLANK]).mean():+.1f} ({se(u[FLIP_V2] - u[FLIP_BLANK]):.1f}) | {iso_str(iu, FLIP_V2)} |",
        f"| wind 20%, large bias (+0.30) | | {u[BIAS_BLANK].mean():.1f} | | | {u[BIAS_V2].mean():.1f} | {(u[BIAS_V2] - u[BIAS_BLANK]).mean():+.1f} ({se(u[BIAS_V2] - u[BIAS_BLANK]):.1f}) | {iso_str(iu, BIAS_V2)} |",
        f"| wind 20%, mid-flight flip (1.5 s) | | {u[MFLIP_BLANK].mean():.1f} | | | {u[MFLIP_V2].mean():.1f} | {(u[MFLIP_V2] - u[MFLIP_BLANK]).mean():+.1f} ({se(u[MFLIP_V2] - u[MFLIP_BLANK]):.1f}) | {iso_str(iu, MFLIP_V2)} |",
        f"| wind 20%, frozen (1.0 s) | {u[FRZ_RAW].mean():.1f} | | | | {u[FRZ_V2].mean():.1f} | vs raw {(u[FRZ_V2] - u[FRZ_RAW]).mean():+.1f} ({se(u[FRZ_V2] - u[FRZ_RAW]):.1f}) | {iso_str(iu, FRZ_V2)} |",
        f"| wind 20%, ref flipped (-vel) | | {u[RFLIP_BLANK].mean():.1f} | {u[RFLIP_REF].mean():.1f} | {u[RFLIP_V1].mean():.1f} | {u[RFLIP_V2].mean():.1f} | {(u[RFLIP_V2] - u[RFLIP_BLANK]).mean():+.1f} ({se(u[RFLIP_V2] - u[RFLIP_BLANK]):.1f}) | {iso_str(iu, RFLIP_V2)} |",
        f"| wind 20%, ref large bias (+0.30) | | | {u[RBIAS_REF].mean():.1f} | | {u[RBIAS_V2].mean():.1f} | vs ref {(u[RBIAS_V2] - u[RBIAS_REF]).mean():+.1f} ({se(u[RBIAS_V2] - u[RBIAS_REF]):.1f}) | {iso_str(iu, RBIAS_V2)} |",
        f"| wind 20%, dual fault (-imu, ref +0.30) | | {u[DUAL_BLANK].mean():.1f} | | {u[DUAL_V1].mean():.1f} | {u[DUAL_V2].mean():.1f} | {(u[DUAL_V2] - u[DUAL_BLANK]).mean():+.1f} ({se(u[DUAL_V2] - u[DUAL_BLANK]):.1f}) | {iso_str(iu, DUAL_V2)} (ever {iu[DUAL_V2]['ever'].mean():.1f}%, unl {iu[DUAL_V2]['unlatch'].mean():.1f}%) |",
        "",
        "## Continuity group (`both_estimate`, M20 chosen snapshot)",
        "",
        "| Condition | Blank | Ref | M30 v2 | v2 Diff (SE) | v2 End (P/R/B) |",
        "|---|---|---|---|---|---|",
        f"| wind 20%, flipped (-imu) | {be[FLIP_BLANK].mean():.1f} | | {be[FLIP_V2].mean():.1f} | vs blk {(be[FLIP_V2] - be[FLIP_BLANK]).mean():+.1f} ({se(be[FLIP_V2] - be[FLIP_BLANK]):.1f}) | {iso_str(ibe, FLIP_V2)} |",
        f"| wind 20%, ref flipped (-vel) | | {be[RFLIP_REF].mean():.1f} | {be[RFLIP_V2].mean():.1f} | vs ref {(be[RFLIP_V2] - be[RFLIP_REF]).mean():+.1f} ({se(be[RFLIP_V2] - be[RFLIP_REF]):.1f}) | {iso_str(ibe, RFLIP_V2)} |",
        f"| wind 20%, dual fault (-imu, ref +0.30) | | | {be[DUAL_V2].mean():.1f} | | {iso_str(ibe, DUAL_V2)} (ever {ibe[DUAL_V2]['ever'].mean():.1f}%, unl {ibe[DUAL_V2]['unlatch'].mean():.1f}%) |",
        "",
        "## Spread across runs (`unified`)",
        "",
    ]
    for c in (W20_RAW, FLIP_V1, FLIP_V2, BIAS_V2, MFLIP_V2, FRZ_V2, RFLIP_REF, RFLIP_V1, RFLIP_V2, RBIAS_V2, DUAL_BLANK, DUAL_V1, DUAL_V2):
        v = u[c]
        lines.append(f"- {c}: {v.min():.1f} to {v.max():.1f}, sd {v.std(ddof=1):.1f}")

    def verdict(ok: bool) -> str:
        return "Held" if ok else "Wrong"

    j1_c = u[CALM_V2] - u[CALM_RAW]
    j1_w = u[W20_V2] - u[W20_RAW]
    j1_tc, j1_tw = tu[CALM_V2].mean(), tu[W20_V2].mean()
    j2_r = u[RFLIP_V2] - u[RFLIP_REF]
    j2_b = u[RFLIP_V2] - u[RFLIP_BLANK]
    j3_r = u[RBIAS_V2] - u[RBIAS_REF]
    j4_b = u[FLIP_V2] - u[FLIP_BLANK]
    j4_r = u[FLIP_V2] - u[FLIP_REF]
    j5_bias = u[BIAS_V2] - u[BIAS_BLANK]
    j5_mflip = u[MFLIP_V2] - u[MFLIP_BLANK]
    j6_raw = u[FRZ_V2] - u[FRZ_RAW]
    j7_b = u[DUAL_V2] - u[DUAL_BLANK]
    j7_wrong_v2 = (iu[DUAL_V2]["primary"] + iu[DUAL_V2]["reference"]).mean()
    j7_wrong_v1 = (iu[DUAL_V1]["primary"] + iu[DUAL_V1]["reference"]).mean()
    j7_drop = j7_wrong_v1 - j7_wrong_v2
    j8_pf = be[FLIP_V2] - be[FLIP_BLANK]
    j8_rr = be[RFLIP_V2] - be[RFLIP_REF]
    j8_dual_wrong = (ibe[DUAL_V2]["primary"] + ibe[DUAL_V2]["reference"]).mean()

    ok1 = bool(j1_c.mean() >= -1.0 and j1_tc < 2.0 and j1_w.mean() >= -1.5 and j1_tw < 5.0)
    ok2 = bool(j2_r.mean() >= 40.0 and j2_b.mean() >= 15.0)
    ok3 = bool(j3_r.mean() >= 15.0)
    ok4 = bool(j4_b.mean() >= 15.0 and j4_r.mean() >= -6.0)
    ok5 = bool(j5_bias.mean() >= 15.0 and j5_mflip.mean() >= 10.0)
    ok6 = bool(j6_raw.mean() >= 2.0)
    ok7 = bool(j7_b.mean() >= -3.0 and j7_wrong_v2 < 10.0 and j7_drop >= 10.0)
    ok8 = bool(j8_pf.mean() >= 12.0 and j8_rr.mean() >= 30.0 and j8_dual_wrong < 10.0)

    lines += [
        "",
        "## Scorecard against docs/prereg_m30.md",
        "",
        "| Prediction | Verdict | Measured |",
        "|---|---|---|",
        f"| J1: normal calm (<=1 pt, <2% trips) and 20% wind (<=1.5 pts, <5% trips) | {verdict(ok1)} | calm {j1_c.mean():+.2f} ({se(j1_c):.1f}) {j1_tc:.1f}%, wind {j1_w.mean():+.2f} ({se(j1_w):.1f}) {j1_tw:.1f}% |",
        f"| J2: ref flipped (-vel) v2 beats ref >=40 and blank >=15 pts | {verdict(ok2)} | vs ref {j2_r.mean():+.2f} ({se(j2_r):.1f}), vs blank {j2_b.mean():+.2f} ({se(j2_b):.1f}) |",
        f"| J3: ref large bias (+0.30) v2 beats ref >=15 pts | {verdict(ok3)} | vs ref {j3_r.mean():+.2f} ({se(j3_r):.1f}) |",
        f"| J4: flipped (-imu) v2 beats blank >=15 and within 6 of ref | {verdict(ok4)} | vs blank {j4_b.mean():+.2f} ({se(j4_b):.1f}), vs ref {j4_r.mean():+.2f} ({se(j4_r):.1f}) |",
        f"| J5: large bias (>=15 vs blank) and mid-flip (>=10 vs blank) | {verdict(ok5)} | bias {j5_bias.mean():+.2f} ({se(j5_bias):.1f}), mid-flip {j5_mflip.mean():+.2f} ({se(j5_mflip):.1f}) |",
        f"| J6: frozen (1.0 s) v2 beats unmonitored >=2 pts | {verdict(ok6)} | vs raw {j6_raw.mean():+.2f} ({se(j6_raw):.1f}) |",
        f"| J7: dual fault within 3 pts of blank, end wrong-latch <10%, and >=10 pts below v1 | {verdict(ok7)} | vs blank {j7_b.mean():+.2f} ({se(j7_b):.1f}), end wrong {j7_wrong_v2:.1f}% vs v1 {j7_wrong_v1:.1f}% (drop {j7_drop:+.1f}) |",
        f"| J8: both_estimate flip >=12 vs blk, rflip >=30 vs ref, dual wrong <10% | {verdict(ok8)} | flip {j8_pf.mean():+.2f} ({se(j8_pf):.1f}), rflip {j8_rr.mean():+.2f} ({se(j8_rr):.1f}), dual wrong {j8_dual_wrong:.1f}% |",
        "",
        f"Tightened three-way tilt-arbiter isolation eliminates M27's reference-fault collapse while preserving primary-fault recovery at negligible normal-flight cost (J1 to J5): {'yes' if (ok1 and ok2 and ok3 and ok4 and ok5) else 'no'}.",
        f"Stricter confirmation plus continuous unlatching keeps simultaneous dual-sensor faults safely on the blank floor (<10% wrong-latch) (J7): {'yes' if ok7 else 'no'}. {j7_b.mean():+.1f} ({se(j7_b):.1f}), end wrong {j7_wrong_v2:.1f}% (ever {iu[DUAL_V2]['ever'].mean():.1f}%, unlatched {iu[DUAL_V2]['unlatch'].mean():.1f}%).",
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
    results = ROOT / "results" / f"wind_isolation_v2{suffix}"
    runs = ROOT / "runs" / f"wind_isolation_v2{suffix}"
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
