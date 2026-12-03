"""Exploratory control for prediction L8 of milestone 33, flown after the results existed.

    python scripts/dead_beam_recurrent_reset_check.py

L8 found that wiping the recurrent policy's memory at every control step, with the centre
five beams dead, cost 44.8 points. That can mean the policy remembers what the dead beams
hid, or only that a network trained with a running memory flies badly when the memory is
wiped, whatever the beams do. This check separates the two: the same ten recurrent
policies fly clean sparse forest (no dead beams) with their memory kept and with it wiped
at every step. If wiping costs about as much here, L8 measures dependence on the memory in
general, not memory of dead beams.

Not pre-registered. Forests from seed 38,500,000, away from the milestone 33 test forests
(38,000,000 to 38,000,199). Same conditions as milestone 33: 70 ms motor lag, linear drag
0.25 s^-1, AccelWindEstimator(0.3, 0.2, 0.2).

Output: results/dead_beam_recurrent/reset_check.jsonl and reset_check.md
"""
from __future__ import annotations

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
import dead_beam_recurrent as m33  # noqa: E402
import lag_training as m15  # noqa: E402

FORESTS = 38_500_000
EPISODES = 200
KEPT, WIPED = "clean, sparse 0.15, calm", "clean, sparse 0.15, calm, reset memory"
SPEC = {KEPT: (0.15, 0.00, None, False), WIPED: (0.15, 0.00, None, True)}


def fly(name: str, path: str, cell: str) -> dict:
    m33.CELL_SPEC.update(SPEC)  # in the worker process, which imports the module fresh
    return m33.fly_cell(m33.RECURRENT_MEM, name, path, cell, EPISODES, FORESTS)


def main() -> None:
    out_dir = ROOT / "results" / "dead_beam_recurrent"
    out = out_dir / "reset_check.jsonl"
    lock = m10.only_one_copy(ROOT / "runs" / "dead_beam_recurrent_reset_check")
    seeds = [19000 + 100 * i for i in range(10)]
    pilots = [(m33.pilot_name(s), str(ROOT / "policies" / "dead_beam_recurrent" / f"{m33.pilot_name(s)}.zip")) for s in seeds]
    done = set()
    if out.exists():
        done = {(r["pilot"], r["cell"]) for r in map(json.loads, filter(str.strip, out.read_text().splitlines()))}
    todo = [(n, p, c) for n, p in pilots for c in SPEC if (n, c) not in done]
    print(f"flying {len(todo)} cells", flush=True)
    start = time.time()
    with ProcessPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(fly, n, p, c) for n, p, c in todo]
        for i, f in enumerate(as_completed(futures), 1):
            row = f.result()
            with out.open("a") as fh:
                fh.write(json.dumps(row) + "\n")
            print(f"  [{i}/{len(todo)}] {row['pilot']:<25} {row['cell']:<40} {100 * np.mean(row['success']):5.1f}%  "
                  f"({(time.time() - start) / 60:.1f} min)", flush=True)
    lock.close()

    rows = {(r["pilot"], r["cell"]): r for r in map(json.loads, filter(str.strip, out.read_text().splitlines()))}
    kept = np.array([100 * np.mean(rows[(n, KEPT)]["success"]) for n, _ in pilots])
    wiped = np.array([100 * np.mean(rows[(n, WIPED)]["success"]) for n, _ in pilots])
    diff = wiped - kept
    res = m33.load(out_dir, m33.policy_groups(type("A", (), {"seeds": seeds, "max_ref": 0})(), ROOT / "policies" / "dead_beam_recurrent"))[0]
    c5_drop = res[m33.RECURRENT_MEM][m33.C5_RESET] - res[m33.RECURRENT_MEM][m33.C5_SP]
    text = "\n".join([
        "# Milestone 33: does wiping the memory cost as much without dead beams? (exploratory)",
        "",
        f"Not pre-registered. Flown after the results existed, on {EPISODES} forests per cell from seed {FORESTS:,}. "
        "The ten `recurrent_mem` policies, clean sparse forest (density 0.15, calm, no fault), 70 ms lag, linear drag 0.25 s^-1, "
        "AccelWindEstimator(0.3, 0.2, 0.2).",
        "",
        "| Policy | Memory kept | Memory wiped every step | Wiped minus kept |",
        "|---|---|---|---|",
        *[f"| {n} | {k:.1f} | {w:.1f} | {w - k:+.1f} |" for (n, _), k, w in zip(pilots, kept, wiped)],
        f"| mean | {kept.mean():.1f} | {wiped.mean():.1f} | {diff.mean():+.2f} (SE {m15.se(diff):.1f}) |",
        "",
        f"For comparison, L8 on the milestone 33 test forests (centre 5 dead, sparse 0.15, calm): wiped minus kept {c5_drop.mean():+.2f} "
        f"(SE {m15.se(c5_drop):.1f}).",
        "",
        f"Drop with dead beams minus drop without: {(c5_drop - diff).mean():+.2f} (SE {m15.se(c5_drop - diff):.1f}), paired by policy, "
        "different forests.",
    ]) + "\n"
    (out_dir / "reset_check.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
