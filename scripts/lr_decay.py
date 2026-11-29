"""Decaying learning rate: does linear LR decay tame late-training wander?

    python scripts/lr_decay.py              # train, fly, summarise
    python scripts/lr_decay.py --analyze    # only rebuild the summary
    python scripts/lr_decay.py --tag trial --steps 16000 --snapshots 4 --episodes 3 --gate-episodes 3 --seeds 14000 14100 --workers 1
                                            # short dry run in separate folders

Milestone 17 trained ten runs for 5.2 million steps (20 snapshots) with a constant
learning rate (3e-4) and found that late-training dense-forest skill wandered by 7.7
points per snapshot step and spanned 26.1 points across snapshots 11 to 20. This
milestone trains ten new runs (seeds 14000 to 14900) on the exact same recipe with one
change: --lr-schedule linear (3e-4 decaying linearly to 0).

Validation forests (17,000,000) and test forests (18,000,000) are reused from milestone
17 so the comparison against constant_lr (read from results/long_training/) is free of
forest-to-forest variation.

The predictions and bars are fixed in docs/prereg_m23.md.

Resumable: a finished run is not retrained and a saved cell is not flown again. A second
copy refuses to start while one is running.

Outputs:
    policies/lr_decay/run_S_ck_K.zip     snapshot K of the run with seed S
    results/lr_decay/results.jsonl       one line per (snapshot, cell)
    results/lr_decay/summary.md          tables and the scorecard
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
import long_training as m17  # noqa: E402
import staged as m12  # noqa: E402
import wind_training as m16  # noqa: E402

LIN = "linear_lr"
CONST = "constant_lr"
RECIPE = m17.RECIPE + ("--lr-schedule", "linear")
M17_SEEDS = [8000 + 100 * i for i in range(10)]

# Cells flown on every snapshot (for validation + wander measurement)
ALL_SNAP_CELLS = (m16.V_DENSE, m16.V_LEFT, m16.V_RIGHT, f"test {m17.DENSE}", f"test {m17.CALM}")
# Extra test cells flown on each run's chosen snapshot and last snapshot
KEPT_ONLY_CELLS = (f"test {m17.IN_RANGE}", f"test {m17.STRONG}", f"test {m17.BLOCKED}", f"test {m17.LONG_LAG}")


def folders(tag: str) -> dict[str, Path]:
    suffix = f"_{tag}" if tag else ""
    return {
        "policies": ROOT / "policies" / f"lr_decay{suffix}",
        "results": ROOT / "results" / f"lr_decay{suffix}",
        "runs": ROOT / "runs" / f"lr_decay{suffix}",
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
    for path, *_ in todo:
        assert Path(path).exists(), f"snapshot not found: {path}"
    print(f"{what}: {len(todo)} cells on {workers} workers", flush=True)
    start = time.time()
    if workers <= 1:
        for i, job in enumerate(todo, 1):
            cell = m16.fly_cell(*job)
            with (results / "results.jsonl").open("a") as out:
                out.write(json.dumps(cell) + "\n")
            print(
                f"  [{i}/{len(todo)}] {cell['pilot']:<16} {cell['cell']:<42} {100 * np.mean(cell['success']):5.1f}%  "
                f"({(time.time() - start) / 60:.1f} min)",
                flush=True,
            )
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(m16.fly_cell, *job) for job in todo]
            for i, future in enumerate(as_completed(futures), 1):
                cell = future.result()
                with (results / "results.jsonl").open("a") as out:
                    out.write(json.dumps(cell) + "\n")
                print(
                    f"  [{i}/{len(todo)}] {cell['pilot']:<16} {cell['cell']:<42} {100 * np.mean(cell['success']):5.1f}%  "
                    f"({(time.time() - start) / 60:.1f} min)",
                    flush=True,
                )


def load_group(results: Path, seeds: list[int], n_snap: int, require_all_test: bool = False):
    cells = m10.load_results(results)
    if not all((m10.name(s, k), c) in cells for s in seeds for k in range(1, n_snap + 1) for c in ALL_SNAP_CELLS):
        return None, cells

    def tbl(cell: str) -> np.ndarray:
        return np.array([[100 * float(np.mean(cells[(m10.name(s, k), cell)]["success"])) for k in range(1, n_snap + 1)] for s in seeds])

    val = {"density": tbl(m16.V_DENSE), "left": tbl(m16.V_LEFT), "right": tbl(m16.V_RIGHT)}
    picks = m15.choose(val, n_snap)
    dense = tbl(f"test {m17.DENSE}")
    calm = tbl(f"test {m17.CALM}")
    kept = {}
    for rule in ("Chosen", "Last snapshot"):
        idx = picks[rule]
        kept[rule] = {m17.DENSE: dense[np.arange(len(seeds)), idx], m17.CALM: calm[np.arange(len(seeds)), idx]}
        for t in (m17.IN_RANGE, m17.STRONG, m17.BLOCKED, m17.LONG_LAG):
            c = f"test {t}"
            if all((m10.name(s, int(k) + 1), c) in cells for s, k in zip(seeds, idx)):
                kept[rule][t] = np.array([100 * float(np.mean(cells[(m10.name(s, int(k) + 1), c)]["success"])) for s, k in zip(seeds, idx)])
            elif require_all_test:
                return None, cells
    return {"seeds": seeds, "val": val, "picks": picks, "dense": dense, "calm": calm, "kept": kept}, cells


def wander_metrics(series: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Second half of snapshots (half:end): per-run mean |step change| and (max - min) span."""
    half = series.shape[1] // 2
    sub = series[:, half:]
    step_move = np.abs(np.diff(sub, axis=1)).mean(axis=1)
    span = sub.max(axis=1) - sub.min(axis=1)
    return step_move, span


def analyze(args, where: dict[str, Path]) -> None:
    se, gap = m15.se, m15.gap
    lin, lin_cells = load_group(where["results"], args.seeds, args.snapshots, require_all_test=True)
    if lin is None:
        print("not complete yet: some cells still to fly")
        return
    const, _ = load_group(m17.folders("")["results"], M17_SEEDS, 20, require_all_test=True)
    assert const is not None, "milestone 17 results are needed"

    n = len(args.seeds)
    ep = lin_cells[(m10.name(args.seeds[0], 1), f"test {m17.DENSE}")]["episodes"]
    lin_move, lin_span = wander_metrics(lin["dense"])
    con_move, con_span = wander_metrics(const["dense"])

    lines = [
        "# Decaying learning rate: results",
        "",
        f"{n} new runs (`linear_lr`, seeds {args.seeds[0]} to {args.seeds[-1]}), {args.snapshots} snapshots each, "
        "exact milestone 17 recipe with `--lr-schedule linear` (3e-4 decaying linearly to 0). Compared against milestone 17's "
        "10 constant-LR runs (`constant_lr`, seeds 8000 to 8900) on milestone 17's validation (17,000,000) and test (18,000,000) "
        f"forests, {ep} forests per test cell. Success in percent, 70 ms of motor lag unless stated.",
        "",
        "## Chosen and last snapshot",
        "",
        "| Group | Snapshot | " + " | ".join(m17.TARGETS) + " |",
        "|---|---|" + "---|" * len(m17.TARGETS),
    ]
    for label, grp in (("constant_lr (M17, 10)", const), ("linear_lr (10)", lin)):
        for rule in ("Chosen", "Last snapshot"):
            vals = [f"{grp['kept'][rule][t].mean():.1f}" for t in m17.TARGETS]
            lines.append(f"| {label} | {rule} | " + " | ".join(vals) + " |")

    lines += [
        "",
        "## Late-training wander (second half of snapshots, density 0.80, wind 10%)",
        "",
        "| Group | Mean |step change| (SE) | Mean span max-min (SE) | Chosen minus last (SE) |",
        "|---|---|---|---|",
    ]
    lin_gap = lin["kept"]["Chosen"][m17.DENSE] - lin["kept"]["Last snapshot"][m17.DENSE]
    con_gap = const["kept"]["Chosen"][m17.DENSE] - const["kept"]["Last snapshot"][m17.DENSE]
    lines.append(f"| constant_lr (M17) | {con_move.mean():.1f} ({se(con_move):.1f}) | {con_span.mean():.1f} ({se(con_span):.1f}) | {con_gap.mean():+.1f} ({se(con_gap):.1f}) |")
    lines.append(f"| linear_lr | {lin_move.mean():.1f} ({se(lin_move):.1f}) | {lin_span.mean():.1f} ({se(lin_span):.1f}) | {lin_gap.mean():+.1f} ({se(lin_gap):.1f}) |")

    lines += ["", "## Spread across linear_lr runs (density 0.80)", ""]
    for label, arr in (
        ("Chosen, wind 10%", lin["kept"]["Chosen"][m17.DENSE]),
        ("Last snapshot, wind 10%", lin["kept"]["Last snapshot"][m17.DENSE]),
        ("Chosen, calm", lin["kept"]["Chosen"][m17.CALM]),
        ("Last snapshot, calm", lin["kept"]["Last snapshot"][m17.CALM]),
    ):
        lines.append(f"- {label}: {arr.min():.1f} to {arr.max():.1f}, sd {arr.std(ddof=1):.1f}")
    lines.append("- Snapshot kept per run: " + ", ".join(str(int(k) + 1) for k in lin["picks"]["Chosen"]) + ".")

    def verdict(ok: bool) -> str:
        return "Held" if ok else "Wrong"

    r1 = gap(con_move, lin_move)  # how much smaller linear_lr step change is
    r2 = gap(con_span, lin_span)  # how much smaller linear_lr span is
    r3 = gap(lin["kept"]["Last snapshot"][m17.DENSE], const["kept"]["Last snapshot"][m17.DENSE])
    r4 = gap(con_gap, lin_gap)  # how much smaller linear_lr selection gap is
    r5 = gap(lin["kept"]["Chosen"][m17.DENSE], const["kept"]["Chosen"][m17.DENSE])
    r6 = gap(lin["kept"]["Last snapshot"][m17.CALM], const["kept"]["Last snapshot"][m17.CALM])
    copes = int((lin["kept"]["Chosen"][m17.BLOCKED] >= m12.COPES).sum())
    r7 = bool(lin["kept"]["Chosen"][m17.IN_RANGE].mean() >= 97 and copes >= 0.9 * n)
    w_cost = lin["kept"]["Chosen"][m17.CALM] - lin["kept"]["Chosen"][m17.DENSE]

    lines += [
        "",
        "## Scorecard against docs/prereg_m23.md",
        "",
        "| Prediction | Verdict | Measured |",
        "|---|---|---|",
        f"| R1: second-half mean |step change| in 10% wind at least 3 points smaller than constant_lr | {verdict(r1[0] >= 3)} | {r1[0]:+.2f} ({r1[1]:.1f}): {lin_move.mean():.1f} vs {con_move.mean():.1f} |",
        f"| R2: second-half span (max-min) in 10% wind at least 8 points smaller than constant_lr | {verdict(r2[0] >= 8)} | {r2[0]:+.2f} ({r2[1]:.1f}): {lin_span.mean():.1f} vs {con_span.mean():.1f} |",
        f"| R3: final snapshot beats constant_lr's final snapshot by at least 6 points in 10% wind | {verdict(r3[0] >= 6)} | {r3[0]:+.2f} ({r3[1]:.1f}): {lin['kept']['Last snapshot'][m17.DENSE].mean():.1f}% vs {const['kept']['Last snapshot'][m17.DENSE].mean():.1f}% |",
        f"| R4: chosen minus last gap in 10% wind at least 5 points smaller than constant_lr | {verdict(r4[0] >= 5)} | {r4[0]:+.2f} ({r4[1]:.1f}): {lin_gap.mean():+.1f} vs {con_gap.mean():+.1f} |",
        f"| R5: chosen snapshot no more than 3 points below constant_lr in 10% wind | {verdict(r5[0] >= -3)} | {r5[0]:+.2f} ({r5[1]:.1f}): {lin['kept']['Chosen'][m17.DENSE].mean():.1f}% vs {const['kept']['Chosen'][m17.DENSE].mean():.1f}% |",
        f"| R6: final snapshot beats constant_lr's final snapshot by at least 5 points in calm air | {verdict(r6[0] >= 5)} | {r6[0]:+.2f} ({r6[1]:.1f}): {lin['kept']['Last snapshot'][m17.CALM].mean():.1f}% vs {const['kept']['Last snapshot'][m17.CALM].mean():.1f}% |",
        f"| R7: chosen snapshot keeps at least 97% sparse 10% wind and copes left-blocked in at least 9 of {n} runs | {verdict(r7)} | {lin['kept']['Chosen'][m17.IN_RANGE].mean():.1f}%, {copes} of {n} |",
        f"| R8: 10% wind still costs chosen snapshot at least 6 points against calm air (paired) | {verdict(w_cost.mean() >= 6)} | {w_cost.mean():.2f} ({se(w_cost):.1f}) |",
        "",
    ]

    wander_ok = bool(r1[0] >= 3 and r2[0] >= 8)
    no_sel_ok = bool(r3[0] >= 6 and lin_gap.mean() <= 3)
    lines += [
        f"A constant learning rate is a major cause of late-training wander (R1 and R2): {'yes' if wander_ok else 'no'}. "
        f"Step change {lin_move.mean():.1f} vs {con_move.mean():.1f}, span {lin_span.mean():.1f} vs {con_span.mean():.1f}.",
        f"Linear learning-rate decay removes the need for checkpoint selection (R3 and chosen minus last <= 3): {'yes' if no_sel_ok else 'no'}. "
        f"Last {r3[0]:+.1f}, chosen minus last {lin_gap.mean():+.1f} ({se(lin_gap):.1f}).",
        "",
    ]
    text = "\n".join(lines)
    (where["results"] / "summary.md").write_text(text)
    print(text)
    print(f"saved {where['results'] / 'summary.md'}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, nargs="+", default=[14000 + 100 * i for i in range(10)])
    parser.add_argument("--steps", type=int, default=5_200_000)
    parser.add_argument("--snapshots", type=int, default=20)
    parser.add_argument("--envs", type=int, default=4, help="parallel environments in training")
    parser.add_argument("--episodes", type=int, default=200, help="forests per test/val cell")
    parser.add_argument("--gate-episodes", type=int, default=50, help="forests per blocked-sensor validation gate")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--analyze", action="store_true", help="only rebuild the summary")
    parser.add_argument("--tag", default="", help="separate folders for trial runs")
    args = parser.parse_args()
    assert args.snapshots % 2 == 0 and args.steps % (args.snapshots * args.envs) == 0
    assert all(b - a >= args.envs for a, b in zip(sorted(args.seeds), sorted(args.seeds)[1:]))
    assert min(args.seeds) > 13900 + args.envs, "new seeds must not overlap earlier milestones"
    where = folders(args.tag)

    if not args.analyze:
        lock = m10.only_one_copy(where["runs"])
        start = time.time()
        for seed in args.seeds:
            m10.train_run(seed, args, where["policies"], where["runs"], extra=RECIPE)
        first = {"validation": m17.VALIDATION_FORESTS, "test": m17.TEST_FORESTS}
        size = {"full": args.episodes, "gate": args.gate_episodes}
        jobs = [
            (str(where["policies"] / f"{m10.name(s, k)}.zip"), m10.name(s, k), LIN, c, size[m16.CELLS[c][2]], first[m16.CELLS[c][1]])
            for s in args.seeds
            for k in range(1, args.snapshots + 1)
            for c in ALL_SNAP_CELLS
        ]
        fly_jobs(jobs, where["results"], args.workers, "all snapshots (val + primary test)")
        lin, _ = load_group(where["results"], args.seeds, args.snapshots, require_all_test=False)
        assert lin is not None
        kept_snaps = sorted({
            (s, int(k) + 1)
            for rule in ("Chosen", "Last snapshot")
            for s, k in zip(args.seeds, lin["picks"][rule])
        })
        extra_jobs = [
            (str(where["policies"] / f"{m10.name(s, k)}.zip"), m10.name(s, k), LIN, c, args.episodes, m17.TEST_FORESTS)
            for s, k in kept_snaps
            for c in KEPT_ONLY_CELLS
        ]
        fly_jobs(extra_jobs, where["results"], args.workers, "chosen and last snapshots (secondary test)")
        print(f"total time {(time.time() - start) / 3600:.2f} hours", flush=True)
        lock.close()
    analyze(args, where)


if __name__ == "__main__":
    main()
