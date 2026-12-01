"""Temporal range-reading memory for dead range beams (milestone 31).

    python scripts/dead_beam_memory.py              # train range_mem, fly all 280 sealed cells, summarise
    python scripts/dead_beam_memory.py --analyze    # only rebuild the summary
    python scripts/dead_beam_memory.py --tag trial --steps 16000 --episodes 2 --seeds 18000 18100 --max-ref 2 --test-seed 5000 --workers 1 --single-process
                                                    # short dry run in separate folders

Trains 10 runs of `range_mem` (seeds 18000..18900, 2.6M steps) on the exact M29
`dead_unflagged` recipe (`mixed_dead_blocked`, linear LR decay, 8-step action/velocity
history, truth_blank wind, linear drag 0.25 s^-1), adding only `--range-history 5
--range-history-stride 6` (current frame + 4 past frames at -0.12, -0.24, -0.36, -0.48 s).

Compares `range_mem` against existing `dead_unflagged` (M29, 2.6M steps, 10 policies)
and `unified` (M25 last snapshot, 5.2M steps, 10 policies) on 200 sealed forests per cell
from seed 36,000,000 under 70 ms lag, linear drag 0.25 s^-1, and
`AccelWindEstimator(0.3, 0.2, 0.2)`.

The predictions and bars are fixed in docs/prereg_m31.md.

Resumable: a finished run is not retrained and a saved cell is not flown again. A second
copy refuses to start while one is running.

Outputs:
    policies/dead_beam_memory/range_mem_seed_S.zip  final policy for seed S
    results/dead_beam_memory/results.jsonl          one line per (pilot, cell)
    results/dead_beam_memory/summary.md             tables and the scorecard
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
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
import staged as m12  # noqa: E402

TEST_FORESTS = 36_000_000
LAG = 0.07
DRAG = 0.25
IMU_NOISE = 0.3
IMU_BIAS = 0.2
IMU_SMOOTH = 0.2
RANGE_HISTORY = 5
RANGE_STRIDE = 6

RANGE_MEM = "range_mem"
UNFLAGGED = "dead_unflagged"
UNIFIED = "unified"
GROUPS = (RANGE_MEM, UNFLAGGED, UNIFIED)

BASE_RECIPE = (
    "--fault", "mixed_dead_blocked",
    "--motor-lag", "0.03", "0.13",
    "--action-history", "8",
    "--wind", "0.0", "0.15",
    "--velocity-history", "8",
    "--range-history", str(RANGE_HISTORY),
    "--range-history-stride", str(RANGE_STRIDE),
    "--show-wind",
    "--wind-source", "truth",
    "--wind-blank", "0.2",
    "--drag", str(DRAG),
    "--lr-schedule", "linear",
)

LHALF_SP = "left half dead, sparse 0.15, calm"
RHALF_SP = "right half dead, sparse 0.15, calm"
C5_SP = "centre 5 dead, sparse 0.15, calm"
C5_D50 = "centre 5 dead, dense 0.50, wind 10%"
LHALF_D50 = "left half dead, dense 0.50, wind 10%"
FRZ_SP = "centre 5 frozen (1.0 s), sparse 0.15, calm"
BLK_SP = "left 5 blocked, sparse 0.15, wind 10%"
CLEAN_CALM = "clean, dense 0.80, calm"
CLEAN_W20 = "clean, dense 0.80, wind 20%"
C5_STATIC = "centre 5 dead, static history, sparse 0.15, calm"

SHARED_CELLS = (LHALF_SP, RHALF_SP, C5_SP, C5_D50, LHALF_D50, FRZ_SP, BLK_SP, CLEAN_CALM, CLEAN_W20)
MEM_CELLS = SHARED_CELLS + (C5_STATIC,)

# cell -> (density, wind, fault, static_history)
CELL_SPEC = {
    LHALF_SP: (0.15, 0.00, "left_half", False),
    RHALF_SP: (0.15, 0.00, "right_half", False),
    C5_SP: (0.15, 0.00, "centre5", False),
    C5_D50: (0.50, 0.10, "centre5", False),
    LHALF_D50: (0.50, 0.10, "left_half", False),
    FRZ_SP: (0.15, 0.00, "frozen_centre5", False),
    BLK_SP: (0.15, 0.10, "blocked_left5", False),
    CLEAN_CALM: (0.80, 0.00, None, False),
    CLEAN_W20: (0.80, 0.20, None, False),
    C5_STATIC: (0.15, 0.00, "centre5", True),
}


def folders(tag: str) -> dict[str, Path]:
    suffix = f"_{tag}" if tag else ""
    return {
        "policies": ROOT / "policies" / f"dead_beam_memory{suffix}",
        "results": ROOT / "results" / f"dead_beam_memory{suffix}",
        "runs": ROOT / "runs" / f"dead_beam_memory{suffix}",
    }


def pilot_name(seed: int) -> str:
    return f"range_mem_seed_{seed}"


def train_seed(seed: int, args, policies_dir: Path, runs_dir: Path) -> None:
    name = pilot_name(seed)
    dest = policies_dir / f"{name}.zip"
    if dest.exists():
        print(f"already trained: {name}", flush=True)
        return
    policies_dir.mkdir(parents=True, exist_ok=True)
    run_dir = runs_dir / name
    cmd = [
        sys.executable, str(ROOT / "scripts" / "train.py"),
        "--density", "0.0", "0.2",
        "--steps", str(args.steps),
        "--envs", str(args.envs),
        "--seed", str(seed),
        "--out", str(run_dir),
        *BASE_RECIPE,
    ]
    if args.single_process:
        cmd.append("--single-process")
    print(f"training {name} ({args.steps:,} steps)...", flush=True)
    t0 = time.time()
    log_path = policies_dir / f"{name}.train.log"
    with log_path.open("w") as log:
        subprocess.run(cmd, check=True, stdout=log, stderr=subprocess.STDOUT)
    shutil.copy2(run_dir / "policy.zip", dest)
    print(f"  finished {name} in {(time.time() - t0) / 60:.1f} min", flush=True)


def policy_groups(args, policies_dir: Path) -> dict[str, list[tuple[str, str]]]:
    uf_dir = ROOT / "policies" / "dead_beam_flag"
    uni_dir = ROOT / "policies" / "unified_recipe"
    uf = [(f"unflagged_seed_{17000 + 100 * i}", str(uf_dir / f"unflagged_seed_{17000 + 100 * i}.zip")) for i in range(10)]
    uni = [(m10.name(15000 + 100 * i, 20), str(uni_dir / f"{m10.name(15000 + 100 * i, 20)}.zip")) for i in range(10)]
    if args.max_ref > 0:
        uf = uf[: args.max_ref]
        uni = uni[: args.max_ref]
    return {
        RANGE_MEM: [(pilot_name(s), str(policies_dir / f"{pilot_name(s)}.zip")) for s in args.seeds],
        UNFLAGGED: uf,
        UNIFIED: uni,
    }


def cells_for(group: str) -> tuple[str, ...]:
    return MEM_CELLS if group == RANGE_MEM else SHARED_CELLS


def jobs_for(policies: dict[str, list[tuple[str, str]]]) -> list[tuple[str, str, str, str]]:
    return [(g, name, path, cell) for g in GROUPS for name, path in policies[g] for cell in cells_for(g)]


def fly_cell(group: str, name: str, path: str, cell: str, episodes: int, first_seed: int) -> dict:
    from forest_flight.env import ForestFlightEnv
    from forest_flight.estimator import AccelWindEstimator
    from forest_flight.policy import load_policy

    policy = load_policy(path)
    density, wind, fault, static_history = CELL_SPEC[cell]
    use_mem = group == RANGE_MEM
    env = ForestFlightEnv(
        density=density,
        motor_lag=LAG,
        wind=wind,
        drag=DRAG,
        fault=fault,
        action_history=8,
        velocity_history=8,
        range_history=RANGE_HISTORY if use_mem else 1,
        range_history_stride=RANGE_STRIDE if use_mem else 1,
        wind_shown=True,
    )
    est_a = AccelWindEstimator(motor_lag=LAG, smoothing=IMU_SMOOTH, accel_noise=IMU_NOISE, accel_bias=IMU_BIAS)
    n_ranges = env.params.n_ranges
    hist_frames = RANGE_HISTORY - 1

    outcomes = {"success": [], "crashed": [], "out_of_bounds": [], "timed_out": []}
    for k in range(episodes):
        forest = first_seed + k
        obs, _ = env.reset(seed=forest, options={"forest_seed": forest})
        est_a.reset(forest)
        while True:
            seen = obs.copy()
            seen[-3:] = est_a.update(obs, env.specific_force)
            if static_history and use_mem:
                cur_r = seen[13 : 13 + n_ranges]
                seen[-3 - hist_frames * n_ranges : -3] = np.tile(cur_r, hist_frames)
            action = policy(seen)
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


def evaluate_all(args, results: Path, policies: dict[str, list[tuple[str, str]]]) -> None:
    results.mkdir(parents=True, exist_ok=True)
    done = m10.load_results(results)
    jobs = jobs_for(policies)
    for _, _, path, _ in jobs:
        assert Path(path).exists(), f"policy not found: {path}"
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
                f"  [{i}/{len(todo)}] {row['pilot']:<22} {row['cell']:<44} {100 * np.mean(row['success']):5.1f}%  "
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
                    f"  [{i}/{len(todo)}] {row['pilot']:<22} {row['cell']:<44} {100 * np.mean(row['success']):5.1f}%  "
                    f"({(time.time() - start) / 60:.1f} min)",
                    flush=True,
                )


def load(results: Path, policies: dict[str, list[tuple[str, str]]]):
    rows = m10.load_results(results)
    if any((n, c) not in rows for _, n, _, c in jobs_for(policies)):
        return None, rows
    s = {}
    for g in GROUPS:
        s[g] = {c: np.array([100 * float(np.mean(rows[(n, c)]["success"])) for n, _ in policies[g]]) for c in cells_for(g)}
    return s, rows


def analyze(results: Path, policies: dict[str, list[tuple[str, str]]]) -> None:
    se, gap = m15.se, m15.gap
    s, rows = load(results, policies)
    if s is None:
        print("not complete yet: some cells still to fly")
        return
    ep = next(iter(rows.values()))["episodes"]
    fseed = next(iter(rows.values()))["first_seed"]
    rm, uf, un = s[RANGE_MEM], s[UNFLAGGED], s[UNIFIED]
    nm = len(policies[RANGE_MEM])

    lines = [
        "# Temporal range-reading memory for dead range beams (M31): results",
        "",
        f"`range_mem` ({nm}, 2.6M, `range_history={RANGE_HISTORY}`, stride `{RANGE_STRIDE}`), "
        f"`dead_unflagged` ({len(policies[UNFLAGGED])}, M29, 2.6M) and `unified` ({len(policies[UNIFIED])}, M25, 5.2M) "
        f"on {ep} sealed test forests per cell from seed {fseed:,}. 70 ms motor lag, linear drag {DRAG} s^-1, "
        "`AccelWindEstimator(0.3, 0.2, 0.2)`.",
        "",
        "## Test results",
        "",
        "| Condition | range_mem | dead_unflagged | unified (M25) | Mem - Unflagged (SE) | Mem - Unified (SE) |",
        "|---|---|---|---|---|---|",
    ]
    for c in SHARED_CELLS:
        du = gap(rm[c], uf[c])
        dn = gap(rm[c], un[c])
        lines.append(
            f"| {c} | {rm[c].mean():.1f} | {uf[c].mean():.1f} | {un[c].mean():.1f} | "
            f"{du[0]:+.1f} ({du[1]:.1f}) | {dn[0]:+.1f} ({dn[1]:.1f}) |"
        )
    k8_diff = rm[C5_STATIC] - rm[C5_SP]
    lines.append(
        f"| {C5_STATIC} | {rm[C5_STATIC].mean():.1f} | | | "
        f"vs real hist {k8_diff.mean():+.1f} ({se(k8_diff):.1f}) | |"
    )

    lines += ["", "## Spread across runs (`range_mem`)", ""]
    for c in MEM_CELLS:
        v = rm[c]
        lines.append(f"- {c}: {v.min():.1f} to {v.max():.1f}, sd {v.std(ddof=1):.1f}")

    def verdict(ok: bool) -> str:
        return "Held" if ok else "Wrong"

    k1_uf = gap(rm[C5_SP], uf[C5_SP])
    k1_un = gap(rm[C5_SP], un[C5_SP])
    half_rm = 0.5 * (rm[LHALF_SP] + rm[RHALF_SP])
    half_uf = 0.5 * (uf[LHALF_SP] + uf[RHALF_SP])
    k2_uf = gap(half_rm, half_uf)
    d50_rm = 0.5 * (rm[C5_D50] + rm[LHALF_D50])
    d50_uf = 0.5 * (uf[C5_D50] + uf[LHALF_D50])
    d50_un = 0.5 * (un[C5_D50] + un[LHALF_D50])
    k3_uf = gap(d50_rm, d50_uf)
    k3_un = gap(d50_rm, d50_un)
    k4_uf = gap(rm[FRZ_SP], uf[FRZ_SP])
    k5_c = gap(rm[CLEAN_CALM], uf[CLEAN_CALM])
    k5_w = gap(rm[CLEAN_W20], uf[CLEAN_W20])
    copes = int((rm[BLK_SP] >= m12.COPES).sum())
    sp3_uf = (uf[LHALF_SP] + uf[RHALF_SP] + uf[C5_SP]) / 3.0
    sp3_un = (un[LHALF_SP] + un[RHALF_SP] + un[C5_SP]) / 3.0
    k7_g = gap(sp3_uf, sp3_un)

    ok1 = bool(k1_uf[0] >= 5.0 and k1_un[0] >= 5.0)
    ok2 = bool(k2_uf[0] >= 4.0 and half_rm.mean() >= 93.0)
    ok3 = bool(k3_uf[0] >= 6.0 and k3_un[0] >= 6.0)
    ok4 = bool(k4_uf[0] >= 4.0)
    ok5 = bool(k5_c[0] >= -5.0 and k5_w[0] >= -5.0)
    ok6 = bool(copes >= int(np.ceil(0.9 * nm)))
    ok7 = bool(k7_g[0] < 5.0)
    ok8 = bool(k8_diff.mean() <= -3.0)

    lines += [
        "",
        "## Scorecard against docs/prereg_m31.md",
        "",
        "| Prediction | Verdict | Measured |",
        "|---|---|---|",
        f"| K1: sparse centre5 beats unflagged >=5 and unified >=5 pts | {verdict(ok1)} | vs unflagged {k1_uf[0]:+.2f} ({k1_uf[1]:.1f}), vs unified {k1_un[0]:+.2f} ({k1_un[1]:.1f}) |",
        f"| K2: sparse half-fan avg beats unflagged >=4 pts and >=93% | {verdict(ok2)} | {half_rm.mean():.1f}%, vs unflagged {k2_uf[0]:+.2f} ({k2_uf[1]:.1f}) |",
        f"| K3: dense 0.50 wind 10% dead avg beats unflagged >=6 and unified >=6 pts | {verdict(ok3)} | vs unflagged {k3_uf[0]:+.2f} ({k3_uf[1]:.1f}), vs unified {k3_un[0]:+.2f} ({k3_un[1]:.1f}) |",
        f"| K4: frozen centre5 beats unflagged >=4 pts | {verdict(ok4)} | vs unflagged {k4_uf[0]:+.2f} ({k4_uf[1]:.1f}) |",
        f"| K5: clean dense 0.80 within 5 pts of unflagged (calm & wind 20%) | {verdict(ok5)} | calm {k5_c[0]:+.2f} ({k5_c[1]:.1f}), wind 20% {k5_w[0]:+.2f} ({k5_w[1]:.1f}) |",
        f"| K6: left 5 blocked copes (>=90%) in >=9 of {nm} runs | {verdict(ok6)} | {copes} of {nm} (mean {rm[BLK_SP].mean():.1f}%) |",
        f"| K7: unflagged sparse 3-cell dead avg improves over unified <5 pts | {verdict(ok7)} | {k7_g[0]:+.2f} ({k7_g[1]:.1f}) |",
        f"| K8: static-history ablation drops >=3 pts vs real history (paired) | {verdict(ok8)} | {k8_diff.mean():+.2f} ({se(k8_diff):.1f}) |",
        "",
        f"Temporal range-reading memory unlocks dead-beam tolerance across sparse and dense windy forests without severely hurting clean dense-forest flight or blocked-beam tolerance (K1, K2, K3, K5 and K6): {'yes' if (ok1 and ok2 and ok3 and ok5 and ok6) else 'no'}.",
        f"range_mem genuinely relies on past range readings rather than single-frame features alone (K8): {'yes' if ok8 else 'no'}. {k8_diff.mean():+.1f} ({se(k8_diff):.1f}).",
        "",
    ]
    text = "\n".join(lines)
    (results / "summary.md").write_text(text)
    print(text)
    print(f"saved {results / 'summary.md'}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, nargs="+", default=[18000 + 100 * i for i in range(10)])
    parser.add_argument("--steps", type=int, default=2_600_000)
    parser.add_argument("--envs", type=int, default=8, help="parallel environments in training")
    parser.add_argument("--episodes", type=int, default=200, help="forests per test cell")
    parser.add_argument("--test-seed", type=int, default=TEST_FORESTS)
    parser.add_argument("--max-ref", type=int, default=0, help="for trial runs: cap reference policies")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--single-process", action="store_true", help="pass --single-process to train.py")
    parser.add_argument("--analyze", action="store_true", help="only rebuild the summary")
    parser.add_argument("--tag", default="", help="separate folders for trial runs")
    args = parser.parse_args()
    seeds_sorted = sorted(args.seeds)
    assert all(b - a >= args.envs for a, b in zip(seeds_sorted, seeds_sorted[1:])), "seeds must be spaced by at least --envs"
    assert min(seeds_sorted) > 17900 + args.envs, "new seeds must not overlap earlier milestones"
    where = folders(args.tag)

    if not args.analyze:
        lock = m10.only_one_copy(where["runs"])
        start = time.time()
        for seed in args.seeds:
            train_seed(seed, args, where["policies"], where["runs"])
        policies = policy_groups(args, where["policies"])
        evaluate_all(args, where["results"], policies)
        print(f"total time {(time.time() - start) / 3600:.2f} hours", flush=True)
        lock.close()
    else:
        policies = policy_groups(args, where["policies"])
    analyze(where["results"], policies)


if __name__ == "__main__":
    main()
