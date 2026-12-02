"""Milestone 32 evaluation: Unified stack hardening (Track A RangeMemoryFilter + Track B VIO faults).

Runs zero-shot on the 10 Milestone 25 unified last snapshots (run_15000_ck_20.zip .. run_15900_ck_20.zip)
on sealed forests (seed 37,000,000, 200 forests/cell). Resumable via per-cell JSONL records and guarded
against concurrent duplicate runs via an exclusive lockfile.

Usage:
    .venv/bin/python scripts/m32_hardening.py
    .venv/bin/python scripts/m32_hardening.py --analyze
    .venv/bin/python scripts/m32_hardening.py --tag trial --episodes 3 --seed 5000
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np

from forest_flight.env import ForestFlightEnv
from forest_flight.estimator import (
    AccelWindEstimator,
    RangeMemoryFilter,
    TiltWindEstimator,
    WindConsistencyMonitor,
    WindEstimator,
)
from forest_flight.policy import load_policy

ROOT = Path(__file__).resolve().parent.parent
SEALED_SEED = 37_000_000
DEFAULT_EPISODES = 200
POLICY_DIR = ROOT / "policies" / "unified_recipe"
POLICY_NAMES = [f"run_{15000 + 100 * i}_ck_20" for i in range(10)]

# Locked Track A RangeMemoryFilter parameters (calibrated on training seeds 5000..5019).
RANGE_MEM_KWARGS = dict(
    ttl=1.0,
    half_width_deg=2.5,
    min_store_range=0.35,
    max_store_range=3.95,
    min_project_range=0.15,
    z_band=0.50,
    only_fill_clear=True,
)

# Locked M30 isolate_v2 monitor parameters.
MONITOR_KWARGS = dict(
    threshold=0.15,
    trip_steps=5,
    warmup_steps=10,
    latch=True,
    fallback="isolate",
    isolate_margin=0.10,
    isolate_max_err=0.15,
    isolate_steps=5,
    isolate_warmup=50,
    isolate_unlatch_err=0.15,
    isolate_unlatch_steps=15,
)


def build_cells() -> list[dict]:
    cells: list[dict] = []

    # Track A: 6 scenarios x {no_mem, range_mem} = 12 cells.
    track_a_scenarios = [
        ("clean_dense_w20", None, 0.80, 0.20),
        ("centre5_sparse_calm", "centre5", 0.15, 0.0),
        ("centre5_dense_w10", "centre5", 0.50, 0.10),
        ("left_half_dense_w10", "left_half", 0.50, 0.10),
        ("right_half_dense_w10", "right_half", 0.50, 0.10),
        ("blocked_left5_sparse_w10", "blocked_left5", 0.15, 0.10),
    ]
    for sc_name, fault, density, wind in track_a_scenarios:
        for use_mem in (False, True):
            suffix = "range_mem" if use_mem else "no_mem"
            cells.append({
                "track": "A",
                "scenario": sc_name,
                "cell": f"A_{sc_name}_{suffix}",
                "use_mem": use_mem,
                "use_monitor": False,
                "env_kwargs": {
                    "density": density,
                    "fault": fault,
                    "wind": wind,
                    "motor_lag": 0.07,
                    "drag": 0.25,
                    "action_history": 8,
                    "velocity_history": 8,
                    "wind_shown": True,
                },
            })

    # Track B: 12 VIO degradation and monitor-interaction cells on dense 0.80, wind 20%.
    base_b = {
        "density": 0.80,
        "fault": None,
        "wind": 0.20,
        "motor_lag": 0.07,
        "drag": 0.25,
        "action_history": 8,
        "velocity_history": 8,
        "wind_shown": True,
    }
    track_b_specs = [
        ("vio_clean_mon", {}, True),
        ("vio_drift_0.05", {"velocity_drift_rate": 0.05}, False),
        ("vio_drift_0.10", {"velocity_drift_rate": 0.10}, False),
        ("vio_drift_0.20", {"velocity_drift_rate": 0.20}, False),
        ("vio_scale_p15", {"velocity_scale_error": 0.15}, False),
        ("vio_scale_m15", {"velocity_scale_error": -0.15}, False),
        ("vio_scale_p30", {"velocity_scale_error": 0.30}, False),
        ("vio_freeze_0.5s_nomon", {"velocity_dropout_time": 1.5, "velocity_dropout_duration": 0.5, "velocity_dropout_mode": "freeze"}, False),
        ("vio_freeze_0.5s_mon", {"velocity_dropout_time": 1.5, "velocity_dropout_duration": 0.5, "velocity_dropout_mode": "freeze"}, True),
        ("vio_freeze_1.0s_mon", {"velocity_dropout_time": 1.5, "velocity_dropout_duration": 1.0, "velocity_dropout_mode": "freeze"}, True),
        ("vio_zero_0.5s_nomon", {"velocity_dropout_time": 1.5, "velocity_dropout_duration": 0.5, "velocity_dropout_mode": "zero"}, False),
        ("vio_zero_0.5s_mon", {"velocity_dropout_time": 1.5, "velocity_dropout_duration": 0.5, "velocity_dropout_mode": "zero"}, True),
    ]
    for name, vio_kw, use_mon in track_b_specs:
        env_kw = dict(base_b)
        env_kw.update(vio_kw)
        cells.append({
            "track": "B",
            "scenario": name,
            "cell": f"B_{name}",
            "use_mem": False,
            "use_monitor": use_mon,
            "env_kwargs": env_kw,
        })
    return cells


def eval_one(policy_name: str, cell_spec: dict, seed_start: int, episodes: int) -> dict:
    policy_path = POLICY_DIR / f"{policy_name}.zip"
    policy = load_policy(policy_path)
    env = ForestFlightEnv(**cell_spec["env_kwargs"])
    use_mem = bool(cell_spec["use_mem"])
    use_mon = bool(cell_spec["use_monitor"])

    successes = 0
    crashes = 0
    oob = 0
    timeouts = 0
    trips = 0
    iso_primary = 0
    iso_reference = 0
    unlatches = 0

    for i in range(episodes):
        s = seed_start + i
        obs, _ = env.reset(seed=s, options={"forest_seed": s})
        acc = AccelWindEstimator(motor_lag=0.07, smoothing=0.2, accel_noise=0.3, accel_bias=0.2)
        acc.reset(s)
        vel = WindEstimator(motor_lag=0.07, smoothing=0.2) if use_mon else None
        tilt = TiltWindEstimator(motor_lag=0.07, smoothing=0.8) if use_mon else None
        mon = WindConsistencyMonitor(**MONITOR_KWARGS) if use_mon else None
        if vel is not None:
            vel.reset(s)
            tilt.reset(s)
        mem = RangeMemoryFilter(**RANGE_MEM_KWARGS) if use_mem else None
        if mem is not None:
            mem.reset()

        while True:
            obs = obs.copy()
            if mem is not None:
                obs[13:40] = mem.update(env.sim.rot, obs[0:3].astype(float) * 5.0, obs[13:40].astype(float))
            p = acc.update(obs, env.specific_force)
            if mon is not None:
                r = vel.update(obs)
                a = tilt.update(obs)
                obs[-3:] = mon.check(p, r, a)
            else:
                obs[-3:] = p
            obs, _, terminated, truncated, info = env.step(policy(obs))
            if terminated or truncated:
                if info["is_success"]:
                    successes += 1
                elif info["crashed"]:
                    crashes += 1
                elif info["out_of_bounds"]:
                    oob += 1
                else:
                    timeouts += 1
                if mon is not None:
                    trips += int(mon.tripped)
                    iso_primary += int(mon.ever_isolated == "primary")
                    iso_reference += int(mon.ever_isolated == "reference")
                    unlatches += int(mon.unlatch_count > 0)
                break

    return {
        "policy": policy_name,
        "track": cell_spec["track"],
        "scenario": cell_spec["scenario"],
        "cell": cell_spec["cell"],
        "use_mem": use_mem,
        "use_monitor": use_mon,
        "seed_start": seed_start,
        "episodes": episodes,
        "success_rate": 100.0 * successes / episodes,
        "successes": successes,
        "crashes": crashes,
        "out_of_bounds": oob,
        "timeouts": timeouts,
        "trip_rate": 100.0 * trips / episodes,
        "iso_primary_rate": 100.0 * iso_primary / episodes,
        "iso_reference_rate": 100.0 * iso_reference / episodes,
        "unlatch_rate": 100.0 * unlatches / episodes,
    }


def _worker(args: tuple[str, dict, int, int]) -> dict:
    return eval_one(*args)


def load_records(jsonl_path: Path) -> list[dict]:
    if not jsonl_path.exists():
        return []
    out = []
    with jsonl_path.open() as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def analyze(jsonl_path: Path) -> None:
    rows = load_records(jsonl_path)
    if not rows:
        print(f"No results found at {jsonl_path}")
        return
    by_cell: dict[str, list[dict]] = {}
    for r in rows:
        by_cell.setdefault(r["cell"], []).append(r)

    print(f"\n=== Milestone 32 Analysis ({len(rows)} records from {jsonl_path.name}) ===")
    print("\n--- Track A: RangeMemoryFilter (zero-shot on unified) ---")
    print(f"{'Scenario':26s} {'No Mem (mean [min-max])':26s} {'Range Mem (mean [min-max])':26s} {'Delta':>8s}")
    scenarios_a = [
        "clean_dense_w20",
        "centre5_sparse_calm",
        "centre5_dense_w10",
        "left_half_dense_w10",
        "right_half_dense_w10",
        "blocked_left5_sparse_w10",
    ]
    for sc in scenarios_a:
        r0 = by_cell.get(f"A_{sc}_no_mem", [])
        r1 = by_cell.get(f"A_{sc}_range_mem", [])
        if not r0 or not r1:
            continue
        v0 = [x["success_rate"] for x in r0]
        v1 = [x["success_rate"] for x in r1]
        m0, m1 = float(np.mean(v0)), float(np.mean(v1))
        s0 = f"{m0:5.1f}% [{min(v0):4.1f}-{max(v0):4.1f}%]"
        s1 = f"{m1:5.1f}% [{min(v1):4.1f}-{max(v1):4.1f}%]"
        print(f"{sc:26s} {s0:26s} {s1:26s} {m1 - m0:+7.1f}pp")

    print("\n--- Track B: VIO Drift, Scale Error, and Dropouts (dense 0.80, wind 20%) ---")
    print(f"{'Cell':24s} {'SR mean [min-max]':24s} {'Trip%':>7s} {'IsoP%':>7s} {'IsoR%':>7s} {'Unlat%':>7s}")
    b_cells = [c["cell"] for c in build_cells() if c["track"] == "B"]
    clean_rows = by_cell.get("A_clean_dense_w20_no_mem", [])
    if clean_rows:
        vc = [x["success_rate"] for x in clean_rows]
        print(f"{'(baseline clean nomon)':24s} {np.mean(vc):5.1f}% [{min(vc):4.1f}-{max(vc):4.1f}%]     n/a     n/a     n/a     n/a")
    for cell in b_cells:
        rc = by_cell.get(cell, [])
        if not rc:
            continue
        vs = [x["success_rate"] for x in rc]
        tr = float(np.mean([x["trip_rate"] for x in rc]))
        ip = float(np.mean([x["iso_primary_rate"] for x in rc]))
        ir = float(np.mean([x["iso_reference_rate"] for x in rc]))
        ul = float(np.mean([x["unlatch_rate"] for x in rc]))
        s_str = f"{np.mean(vs):5.1f}% [{min(vs):4.1f}-{max(vs):4.1f}%]"
        mon_str = f"{tr:6.1f}% {ip:6.1f}% {ir:6.1f}% {ul:6.1f}%" if rc[0]["use_monitor"] else "    n/a     n/a     n/a     n/a"
        print(f"{cell[2:]:24s} {s_str:24s} {mon_str}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", default="m32_hardening")
    parser.add_argument("--episodes", type=int, default=DEFAULT_EPISODES)
    parser.add_argument("--seed", type=int, default=SEALED_SEED)
    parser.add_argument("--workers", type=int, default=max(1, min(8, (os.cpu_count() or 4))))
    parser.add_argument("--analyze", action="store_true")
    args = parser.parse_args()

    out_dir = ROOT / "runs" / args.tag
    out_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = out_dir / "results.jsonl"

    if args.analyze:
        analyze(jsonl_path)
        return

    lock_path = out_dir / ".lock"
    with lock_path.open("w") as lock_file:
        try:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit(f"Another m32_hardening.py instance holds {lock_path}")

        done = {(r["policy"], r["cell"]) for r in load_records(jsonl_path)}
        cells = build_cells()
        jobs = [
            (pol, cell, args.seed, args.episodes)
            for pol in POLICY_NAMES
            for cell in cells
            if (pol, cell["cell"]) not in done
        ]
        total = len(POLICY_NAMES) * len(cells)
        completed = len(done)
        print(f"M32 hardening ({args.tag}): {completed}/{total} already done, {len(jobs)} to run "
              f"({args.episodes} ep/cell, seed={args.seed}, workers={args.workers})", flush=True)

        t0 = time.time()
        if jobs:
            def _write_rec(out_f, rec: dict) -> None:
                nonlocal completed
                out_f.write(json.dumps(rec) + "\n")
                out_f.flush()
                completed += 1
                elapsed = (time.time() - t0) / 60.0
                print(
                    f"[{completed}/{total}] {rec['policy']}  {rec['cell']:32s}  "
                    f"{rec['success_rate']:5.1f}%  ({elapsed:.1f} min)",
                    flush=True,
                )

            with jsonl_path.open("a") as out_f:
                if args.workers <= 1:
                    for j in jobs:
                        _write_rec(out_f, _worker(j))
                else:
                    try:
                        with ProcessPoolExecutor(max_workers=args.workers) as pool:
                            futs = [pool.submit(_worker, j) for j in jobs]
                            for fut in as_completed(futs):
                                _write_rec(out_f, fut.result())
                    except PermissionError:
                        for j in jobs:
                            _write_rec(out_f, _worker(j))
        analyze(jsonl_path)


if __name__ == "__main__":
    main()
