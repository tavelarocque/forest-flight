"""Check that retraining a run from nothing reproduces its saved snapshots exactly.

    python scripts/long_training_integrity.py 8300

Written after the M17 run, because two copies of the experiment script ran at once for
part of the night and wrote into the same working folders (see
results/long_training/deviations.md). The named seeds must first be retrained on their
own into policies/long_training_check, with the same settings. This script then compares
every weight of every snapshot with the one the experiment used. If they are identical,
training is repeatable bit for bit and it does not matter which copy saved a snapshot.
"""
from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parent.parent
USED, CHECK = ROOT / "policies" / "long_training", ROOT / "policies" / "long_training_check"
WORK = ROOT / "runs" / "long_training_check"
EVERY = 260_000


def weights(path: Path) -> dict:
    with zipfile.ZipFile(path) as z:
        return torch.load(io.BytesIO(z.read("policy.pth")), map_location="cpu")


def main() -> None:
    for seed in [int(s) for s in sys.argv[1:]]:
        same, compared, worst = 0, 0, 0.0
        for k in range(1, 21):
            fresh = CHECK / f"run_{seed}_ck_{k}.zip"
            if not fresh.exists():
                fresh = WORK / f"run_{seed}" / "checkpoints" / f"ckpt_{k * EVERY}_steps.zip"  # still training
            if not fresh.exists():
                continue
            a, b = weights(USED / f"run_{seed}_ck_{k}.zip"), weights(fresh)
            assert a.keys() == b.keys()
            compared += 1
            identical = all(torch.equal(a[n], b[n]) for n in a)
            same += identical
            if not identical:
                worst = max(worst, max(float((a[n] - b[n]).abs().max()) for n in a))
        n_values = sum(v.numel() for v in a.values())
        print(f"run {seed}: {same} of {compared} snapshots identical in all {n_values:,} weights"
              + ("" if same == compared else f"; largest difference {worst:.3g}"))


if __name__ == "__main__":
    main()
