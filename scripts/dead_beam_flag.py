"""Dead range beams with a per-beam health flag (milestone 29).

    python scripts/dead_beam_flag.py              # train both arms, fly all 280 sealed cells, summarise
    python scripts/dead_beam_flag.py --analyze    # only rebuild the summary
    python scripts/dead_beam_flag.py --tag trial --steps 16000 --episodes 2 --seeds-flagged 16000 16100 --seeds-unflagged 17000 17100 --max-unified 2 --test-seed 5000 --workers 1 --single-process
                                                  # short dry run in separate folders

Trains two matched 10-run arms on the unified recipe (2.6M steps, linear LR decay,
velocity history, truth_blank wind, linear drag 0.25 s^-1, fault="mixed_dead_blocked"):
  - `dead_flagged` (seeds 16000..16900): adds `--beam-health` (27-bit health flag)
  - `dead_unflagged` (seeds 17000..17900): identical recipe without `--beam-health`

Compares both against existing `unified` (M25 last snapshot, 10 policies) on 200 sealed
forests per cell from seed 34,000,000 under 70 ms lag, linear drag 0.25 s^-1, and
`AccelWindEstimator(0.3, 0.2, 0.2)`.

The predictions and bars are fixed in docs/prereg_m29.md.

Resumable: a finished run is not retrained and a saved cell is not flown again. A second
copy refuses to start while one is running.

Outputs:
    policies/dead_beam_flag/flagged_seed_S.zip     final policy for flagged seed S
    policies/dead_beam_flag/unflagged_seed_S.zip   final policy for unflagged seed S
    results/dead_beam_flag/results.jsonl           one line per (pilot, cell)
    results/dead_beam_flag/summary.md              tables and the scorecard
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

TEST_FORESTS = 34_000_000
LAG = 0.07
DRAG = 0.25
IMU_NOISE = 0.3
IMU_BIAS = 0.2
IMU_SMOOTH = 0.2

FLAGGED = "dead_flagged"
UNFLAGGED = "dead_unflagged"
UNIFIED = "unified"
GROUPS = (FLAGGED, UNFLAGGED, UNIFIED)
LABEL = {
    FLAGGED: "dead_flagged (2.6M, health flag)",
    UNFLAGGED: "dead_unflagged (2.6M, no flag)",
    UNIFIED: "unified (M25 last, 5.2M)",
}

BASE_RECIPE = (
    "--fault", "mixed_dead_blocked",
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

LHALF_SP = "left half dead, sparse 0.15, calm"
RHALF_SP = "right half dead, sparse 0.15, calm"
C5_SP = "centre 5 dead, sparse 0.15, calm"
C5_D50 = "centre 5 dead, dense 0.50, wind 10%"
LHALF_D50 = "left half dead, dense 0.50, wind 10%"
FRZ_SP = "centre 5 frozen (1.0 s), sparse 0.15, calm"
BLK_SP = "left 5 blocked, sparse 0.15, wind 10%"
CLEAN_CALM = "clean, dense 0.80, calm"
CLEAN_W20 = "clean, dense 0.80, wind 20%"
C5_UNFLAGGED = "centre 5 dead, unflagged (flag=1), sparse 0.15, calm"

SHARED_CELLS = (LHALF_SP, RHALF_SP, C5_SP, C5_D50, LHALF_D50, FRZ_SP, BLK_SP, CLEAN_CALM, CLEAN_W20)
FLAGGED_CELLS = SHARED_CELLS + (C5_UNFLAGGED,)

# cell -> (density, wind, fault, flag_lie)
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
    C5_UNFLAGGED: (0.15, 0.00, "centre5", True),
}


def folders(tag: str) -> dict[str, Path]:
    suffix = f"_{tag}" if tag else ""
    return {
        "policies": ROOT / "policies" / f"dead_beam_flag{suffix}",
        "results": ROOT / "results" / f"dead_beam_flag{suffix}",
        "runs": ROOT / "runs" / f"dead_beam_flag{suffix}",
    }


def pilot_name(arm: str, seed: int) -> str:
    prefix = "flagged" if arm == FLAGGED else "unflagged"
    return f"{prefix}_seed_{seed}"


def train_arm_seed(arm: str, seed: int, args, policies_dir: Path, runs_dir: Path) -> None:
    name = pilot_name(arm, seed)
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
    if arm == FLAGGED:
        cmd.append("--beam-health")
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
    uni_dir = ROOT / "policies" / "unified_recipe"
    uni = [(m10.name(15000 + 100 * i, 20), str(uni_dir / f"{m10.name(15000 + 100 * i, 20)}.zip")) for i in range(10)]
    if args.max_unified > 0:
        uni = uni[: args.max_unified]
    return {
        FLAGGED: [(pilot_name(FLAGGED, s), str(policies_dir / f"{pilot_name(FLAGGED, s)}.zip")) for s in args.seeds_flagged],
        UNFLAGGED: [(pilot_name(UNFLAGGED, s), str(policies_dir / f"{pilot_name(UNFLAGGED, s)}.zip")) for s in args.seeds_unflagged],
        UNIFIED: uni,
    }


def cells_for(group: str) -> tuple[str, ...]:
    return FLAGGED_CELLS if group == FLAGGED else SHARED_CELLS


def jobs_for(policies: dict[str, list[tuple[str, str]]]) -> list[tuple[str, str, str, str]]:
    return [(g, name, path, cell) for g in GROUPS for name, path in policies[g] for cell in cells_for(g)]


def fly_cell(group: str, name: str, path: str, cell: str, episodes: int, first_seed: int) -> dict:
    from forest_flight.env import ForestFlightEnv
    from forest_flight.estimator import AccelWindEstimator
    from forest_flight.policy import load_policy

    policy = load_policy(path)
    density, wind, fault, flag_lie = CELL_SPEC[cell]
    has_health = group == FLAGGED
    env = ForestFlightEnv(
        density=density,
        motor_lag=LAG,
        wind=wind,
        drag=DRAG,
        fault=fault,
        action_history=8,
        velocity_history=8,
        wind_shown=True,
        beam_health=has_health,
    )
    est_a = AccelWindEstimator(motor_lag=LAG, smoothing=IMU_SMOOTH, accel_noise=IMU_NOISE, accel_bias=IMU_BIAS)
    n_ranges = env.params.n_ranges

    outcomes = {"success": [], "crashed": [], "out_of_bounds": [], "timed_out": []}
    for k in range(episodes):
        forest = first_seed + k
        obs, _ = env.reset(seed=forest, options={"forest_seed": forest})
        est_a.reset(forest)
        while True:
            seen = obs.copy()
            seen[-3:] = est_a.update(obs, env.specific_force)
            if flag_lie and has_health:
                seen[-3 - n_ranges : -3] = 1.0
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
                f"  [{i}/{len(todo)}] {row['pilot']:<20} {row['cell']:<44} {100 * np.mean(row['success']):5.1f}%  "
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
                    f"  [{i}/{len(todo)}] {row['pilot']:<20} {row['cell']:<44} {100 * np.mean(row['success']):5.1f}%  "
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
    fl, uf, un = s[FLAGGED], s[UNFLAGGED], s[UNIFIED]
    nf = len(policies[FLAGGED])

    lines = [
        "# Dead range beams with a per-beam health flag: results",
        "",
        f"`dead_flagged` ({nf}), `dead_unflagged` ({len(policies[UNFLAGGED])}) and `unified` ({len(policies[UNIFIED])}) "
        f"on {ep} sealed test forests per cell from seed {fseed:,}. 70 ms motor lag, linear drag {DRAG} s^-1, "
        "`AccelWindEstimator(0.3, 0.2, 0.2)`.",
        "",
        "## Test results",
        "",
        "| Condition | dead_flagged | dead_unflagged | unified (M25) | Flagged - Unflagged (SE) | Flagged - Unified (SE) |",
        "|---|---|---|---|---|---|",
    ]
    for c in SHARED_CELLS:
        du = gap(fl[c], uf[c])
        dn = gap(fl[c], un[c])
        lines.append(
            f"| {c} | {fl[c].mean():.1f} | {uf[c].mean():.1f} | {un[c].mean():.1f} | "
            f"{du[0]:+.1f} ({du[1]:.1f}) | {dn[0]:+.1f} ({dn[1]:.1f}) |"
        )
    d8_diff = fl[C5_UNFLAGGED] - fl[C5_SP]
    lines.append(
        f"| {C5_UNFLAGGED} | {fl[C5_UNFLAGGED].mean():.1f} | | | "
        f"vs flagged {d8_diff.mean():+.1f} ({se(d8_diff):.1f}) | |"
    )

    lines += ["", "## Spread across runs (`dead_flagged`)", ""]
    for c in FLAGGED_CELLS:
        v = fl[c]
        lines.append(f"- {c}: {v.min():.1f} to {v.max():.1f}, sd {v.std(ddof=1):.1f}")

    def verdict(ok: bool) -> str:
        return "Held" if ok else "Wrong"

    # Pre-registered metrics
    d1_uf = gap(fl[C5_SP], uf[C5_SP])
    d1_un = gap(fl[C5_SP], un[C5_SP])
    half_fl = 0.5 * (fl[LHALF_SP] + fl[RHALF_SP])
    half_uf = 0.5 * (uf[LHALF_SP] + uf[RHALF_SP])
    d2_uf = gap(half_fl, half_uf)
    d50_fl = 0.5 * (fl[C5_D50] + fl[LHALF_D50])
    d50_uf = 0.5 * (uf[C5_D50] + uf[LHALF_D50])
    d50_un = 0.5 * (un[C5_D50] + un[LHALF_D50])
    d3_uf = gap(d50_fl, d50_uf)
    d3_un = gap(d50_fl, d50_un)
    sp3_uf = (uf[LHALF_SP] + uf[RHALF_SP] + uf[C5_SP]) / 3.0
    sp3_un = (un[LHALF_SP] + un[RHALF_SP] + un[C5_SP]) / 3.0
    d4_g = gap(sp3_uf, sp3_un)
    d5_c = gap(fl[CLEAN_CALM], uf[CLEAN_CALM])
    d5_w = gap(fl[CLEAN_W20], uf[CLEAN_W20])
    d5_un = gap(fl[CLEAN_CALM], un[CLEAN_CALM])
    copes = int((fl[BLK_SP] >= m12.COPES).sum())
    d7_g = gap(fl[FRZ_SP], un[FRZ_SP])

    ok1 = bool(d1_uf[0] >= 5.0 and d1_un[0] >= 8.0)
    ok2 = bool(d2_uf[0] >= 4.0 and half_fl.mean() >= 94.0)
    ok3 = bool(d3_uf[0] >= 8.0 and d3_un[0] >= 12.0)
    ok4 = bool(d4_g[0] < 5.0)
    ok5 = bool(d5_c[0] >= -2.0 and d5_w[0] >= -2.0 and d5_un[0] >= -6.0)
    ok6 = bool(copes >= int(np.ceil(0.9 * nf)))
    ok7 = bool(d7_g[0] >= -4.0)
    ok8 = bool(d8_diff.mean() <= -5.0)

    lines += [
        "",
        "## Scorecard against docs/prereg_m29.md",
        "",
        "| Prediction | Verdict | Measured |",
        "|---|---|---|",
        f"| D1: sparse centre5 beats unflagged >=5 and unified >=8 pts | {verdict(ok1)} | vs unflagged {d1_uf[0]:+.2f} ({d1_uf[1]:.1f}), vs unified {d1_un[0]:+.2f} ({d1_un[1]:.1f}) |",
        f"| D2: sparse half-fan avg beats unflagged >=4 pts and >=94% | {verdict(ok2)} | {half_fl.mean():.1f}%, vs unflagged {d2_uf[0]:+.2f} ({d2_uf[1]:.1f}) |",
        f"| D3: dense 0.50 wind 10% dead avg beats unflagged >=8 and unified >=12 pts | {verdict(ok3)} | vs unflagged {d3_uf[0]:+.2f} ({d3_uf[1]:.1f}), vs unified {d3_un[0]:+.2f} ({d3_un[1]:.1f}) |",
        f"| D4: unflagged sparse 3-cell avg improves over unified <5 pts | {verdict(ok4)} | {d4_g[0]:+.2f} ({d4_g[1]:.1f}) |",
        f"| D5: clean dense 0.80 within 2 pts of unflagged (calm & wind 20%) and within 6 pts of unified (calm) | {verdict(ok5)} | vs uf calm {d5_c[0]:+.2f} ({d5_c[1]:.1f}) w20 {d5_w[0]:+.2f} ({d5_w[1]:.1f}), vs uni calm {d5_un[0]:+.2f} ({d5_un[1]:.1f}) |",
        f"| D6: left 5 blocked copes (>=90%) in >=9 of {nf} runs | {verdict(ok6)} | {copes} of {nf} (mean {fl[BLK_SP].mean():.1f}%) |",
        f"| D7: frozen centre5 no more than 4 pts below unified | {verdict(ok7)} | {d7_g[0]:+.2f} ({d7_g[1]:.1f}) |",
        f"| D8: silent unflagged centre5 drops >=5 pts vs truthful flag (paired) | {verdict(ok8)} | {d8_diff.mean():+.2f} ({se(d8_diff):.1f}) |",
        "",
        f"Making dead range beams visible via a per-beam health flag unlocks dead-beam tolerance across sparse and dense windy forests without hurting clean flight or blocked-beam tolerance (D1, D2, D3, D5 and D6): {'yes' if (ok1 and ok2 and ok3 and ok5 and ok6) else 'no'}.",
        f"Relying on a per-beam health flag creates a silent-fault vulnerability if dead beams are misreported as healthy (D8): {'yes' if ok8 else 'no'}. {d8_diff.mean():+.1f} ({se(d8_diff):.1f}).",
        "",
    ]
    text = "\n".join(lines)
    (results / "summary.md").write_text(text)
    print(text)
    print(f"saved {results / 'summary.md'}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds-flagged", type=int, nargs="+", default=[16000 + 100 * i for i in range(10)])
    parser.add_argument("--seeds-unflagged", type=int, nargs="+", default=[17000 + 100 * i for i in range(10)])
    parser.add_argument("--steps", type=int, default=2_600_000)
    parser.add_argument("--envs", type=int, default=8, help="parallel environments in training")
    parser.add_argument("--episodes", type=int, default=200, help="forests per test cell")
    parser.add_argument("--test-seed", type=int, default=TEST_FORESTS)
    parser.add_argument("--max-unified", type=int, default=0, help="for trial runs: cap unified policies")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--single-process", action="store_true", help="pass --single-process to train.py")
    parser.add_argument("--analyze", action="store_true", help="only rebuild the summary")
    parser.add_argument("--tag", default="", help="separate folders for trial runs")
    args = parser.parse_args()
    all_seeds = sorted(args.seeds_flagged + args.seeds_unflagged)
    assert all(b - a >= args.envs for a, b in zip(all_seeds, all_seeds[1:])), "seeds must be spaced by at least --envs"
    assert min(all_seeds) > 15900 + args.envs, "new seeds must not overlap earlier milestones"
    where = folders(args.tag)

    if not args.analyze:
        lock = m10.only_one_copy(where["runs"])
        start = time.time()
        for seed in args.seeds_flagged:
            train_arm_seed(FLAGGED, seed, args, where["policies"], where["runs"])
        for seed in args.seeds_unflagged:
            train_arm_seed(UNFLAGGED, seed, args, where["policies"], where["runs"])
        policies = policy_groups(args, where["policies"])
        evaluate_all(args, where["results"], policies)
        print(f"total time {(time.time() - start) / 3600:.2f} hours", flush=True)
        lock.close()
    else:
        policies = policy_groups(args, where["policies"])
    analyze(where["results"], policies)


if __name__ == "__main__":
    main()
