"""Follow-up checks on the M9 retraining results. Exploratory, written after the results.

Two questions the pre-registered tables raise and do not answer:

A. Fault training bought no fault tolerance. Was the fault training actually switched on,
   and do the fault-trained policies cope better even with the faults they trained on?
B. Policies changed a great deal when trained for longer. How large are the changes
   against the measurement noise, and does a score just outside the training range move
   with the score far outside it?

    python scripts/retrain_posthoc.py

Part A flies training forests (seeds 1,000 to 1,149), never the held-out ones.
"""
from __future__ import annotations

import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from retrain import CONDITIONS, load_results  # noqa: E402

RESULTS = ROOT / "results" / "retrain"
CHECK = RESULTS / "posthoc_faults.json"
DENSE, NEAR = "density 0.80", "density 0.50"
FAULT_CHECKS = {
    "clean sensors": {},
    "the training faults, on every flight": {"fault": "random", "fault_prob": 1.0},
    "five scattered beams dead": {"fault": "random5"},
    "left half of fan dead": {"fault": "left_half"},
    "centre 5 beams dead": {"fault": "centre5"},
}


def fly(job: tuple[str, str, str]) -> tuple[str, str, float]:
    path, name, cond = job
    from forest_flight.assurance import load_fast_policy
    from forest_flight.env import ForestFlightEnv
    from forest_flight.evaluate import fly_forests

    env = ForestFlightEnv(density=0.15, **FAULT_CHECKS[cond])
    records = fly_forests(env, 150, policy=load_fast_policy(path), first_seed=1000)
    return name, cond, 100 * float(np.mean([r["success"] for r in records]))


def training_curve(path: Path) -> np.ndarray:
    return np.array([float(m.group(1)) for m in re.finditer(r"success\s+([\d.]+)%", path.read_text())])


def main() -> None:
    from forest_flight.stats import permutation_pvalue, spearman

    lines = ["# Retraining: follow-up checks", "",
             "Exploratory, run after the pre-registered results. Not pre-registered tests.", ""]

    # ---------------------------------------------------------------- part A
    fault_logs = [ROOT / "policies" / "retrain" / f"fault_seed_{k}.train.log" for k in range(20, 30)]
    base_logs = [ROOT / "policies" / "selection" / f"seed_{k}.train.log" for k in range(10, 20)]
    if all(p.exists() for p in fault_logs + base_logs):
        f = np.array([training_curve(p) for p in fault_logs])
        b = np.array([training_curve(p) for p in base_logs])
        lines += ["## Was the fault training switched on?", "",
                  "Success rate during training itself, averaged over ten runs of each recipe. Faults on half the "
                  "flights should pull it down.", "",
                  "| Part of training | Baseline recipe | Fault recipe |", "|---|---|---|"]
        for lo, hi, name in ((5, 13, "0.6 to 1.3 million steps"), (13, 21, "1.4 to 2.1 million steps"), (21, 26, "2.2 to 2.6 million steps")):
            lines.append(f"| {name} | {b[:, lo:hi].mean():.1f} | {f[:, lo:hi].mean():.1f} |")

    jobs = [(str(ROOT / "policies" / "census" / f"seed_{k}.zip"), f"base_{k}", c) for k in range(10) for c in FAULT_CHECKS]
    jobs += [(str(ROOT / "policies" / "retrain" / f"fault_seed_{k}.zip"), f"fault_{k}", c) for k in range(20, 30) for c in FAULT_CHECKS]
    if not CHECK.exists() and all(Path(j[0]).exists() for j in jobs):
        with ProcessPoolExecutor(max_workers=2) as pool:
            CHECK.write_text(json.dumps(list(pool.map(fly, jobs))))
    if CHECK.exists():
        out = json.loads(CHECK.read_text())
        lines += ["", "## Do fault-trained policies cope better with the faults they trained on?", "",
                  "Ten census policies against the ten fault-trained ones, 150 training forests at density 0.15.", "",
                  "| Sensor condition | Baseline mean (lowest to highest) | Fault-trained mean (lowest to highest) | Difference | "
                  "Standard error |", "|---|---|---|---|---|"]
        for cond in FAULT_CHECKS:
            b = np.array([s for n, c, s in out if c == cond and n.startswith("base")])
            f = np.array([s for n, c, s in out if c == cond and n.startswith("fault")])
            se = float(np.sqrt(b.var(ddof=1) / len(b) + f.var(ddof=1) / len(f)))
            lines.append(f"| {cond} | {b.mean():.1f} ({b.min():.1f} to {b.max():.1f}) | {f.mean():.1f} ({f.min():.1f} to {f.max():.1f}) | "
                         f"{f.mean() - b.mean():+.1f} | {se:.1f} |")

    # ---------------------------------------------------------------- part B
    cells = load_results(RESULTS)
    seeds = [k for k in range(10, 20) if all((f"{p}_seed_{k}", c) in cells for p in ("base", "long2", "long3") for c in CONDITIONS)]
    if seeds:
        def scores(prefix: str, cond: str) -> np.ndarray:
            return np.array([100 * float(np.mean(cells[(f"{prefix}_seed_{k}", cond)]["success"])) for k in seeds])

        def paired_se(a: str, b: str, cond: str) -> float:
            d = np.array(cells[(a, cond)]["success"]) - np.array(cells[(b, cond)]["success"])
            return 100 * float(d.std(ddof=1) / np.sqrt(len(d)))

        far = {name: scores(prefix, DENSE) for name, prefix in (("1x", "base"), ("2x", "long2"), ("3x", "long3"))}
        near = {name: scores(prefix, NEAR) for name, prefix in (("1x", "base"), ("2x", "long2"), ("3x", "long3"))}
        beyond = sum(abs(far["3x"][i] - far["1x"][i]) > 2 * paired_se(f"long3_seed_{k}", f"base_seed_{k}", DENSE)
                     for i, k in enumerate(seeds))
        lines += ["", "## How much did single policies move?", "",
                  "Success at density 0.80 on the same 200 forests. A change is counted as beyond noise when it is more "
                  "than twice its own standard error, computed forest by forest.", "",
                  "| Step | Mean change | Policies that moved more than 10 points | Rank correlation before and after |",
                  "|---|---|---|---|"]
        for a, b in (("1x", "2x"), ("2x", "3x"), ("1x", "3x")):
            d = far[b] - far[a]
            lines.append(f"| {a} to {b} | {d.mean():+.1f} | {int((np.abs(d) > 10).sum())} of {len(seeds)} | {spearman(far[a], far[b]):+.2f} |")
        lines += ["", f"Between 1x and 3x, {beyond} of {len(seeds)} policies changed by more than twice the standard error "
                  f"of their own change. The median change was {np.median(np.abs(far['3x'] - far['1x'])):.1f} points."]

        d_near = np.concatenate([near["2x"] - near["1x"], near["3x"] - near["2x"]])
        d_far = np.concatenate([far["2x"] - far["1x"], far["3x"] - far["2x"]])
        snap_near, snap_far = np.concatenate(list(near.values())), np.concatenate(list(far.values()))
        best = int(np.argmax(snap_near))
        p = permutation_pvalue(d_near, d_far)
        chance = "under 0.001" if p < 0.001 else f"{p:.3f}"
        lines += ["", "## Does the near-range score move with the far-range score?", "",
                  "Both scores here come from forests with the same seeds, and the forest at density 0.50 is the forest at 0.80 "
                  "with trees removed, so the two share their layouts. Milestone 8 used separate forests. Read these as a lead.", "",
                  f"- Across the 20 steps (ten policies, two steps each), the change in success at density 0.50 and the change at "
                  f"0.80 have a correlation of {np.corrcoef(d_near, d_far)[0, 1]:+.2f} (rank correlation {spearman(d_near, d_far):+.2f}, "
                  f"shuffled-pairing chance {chance}).",
                  f"- Across the 30 snapshots, success at 0.50 and at 0.80 have a rank correlation of {spearman(snap_near, snap_far):+.2f}.",
                  f"- The snapshot with the highest score at 0.50 ({snap_near[best]:.1f}) scored {snap_far[best]:.1f} at 0.80, place "
                  f"{int((snap_far > snap_far[best]).sum()) + 1} of {len(snap_far)}. The 30 snapshots average {snap_far.mean():.1f} at 0.80."]

    text = "\n".join(lines) + "\n"
    (RESULTS / "posthoc.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
