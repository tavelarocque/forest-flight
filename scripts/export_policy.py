"""Export a trained policy's network to a flat binary file the C++ code can load.

    python scripts/export_policy.py policies/forest_v1.zip cpp/weights/forest_v1.bin

Format (little-endian): 8-byte magic "FFPOL1\\0\\0", int32 layer count, then for each
layer: int32 rows, int32 cols, float32 weights (row-major), float32 biases.
Only the action network is exported. The value network is a training aid and is not
needed to fly.
"""
from __future__ import annotations

import io
import struct
import sys
import zipfile
from pathlib import Path

import numpy as np
import torch


def export(policy_zip: Path, out: Path) -> None:
    with zipfile.ZipFile(policy_zip) as archive:
        state = torch.load(io.BytesIO(archive.read("policy.pth")), map_location="cpu", weights_only=True)
    names = sorted(k[: -len(".weight")] for k in state if k.startswith("mlp_extractor.policy_net") and k.endswith(".weight"))
    names.append("action_net")
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("wb") as f:
        f.write(b"FFPOL1\x00\x00")
        f.write(struct.pack("<i", len(names)))
        for name in names:
            weight = state[f"{name}.weight"].numpy().astype("<f4")
            bias = state[f"{name}.bias"].numpy().astype("<f4")
            f.write(struct.pack("<ii", *weight.shape))
            f.write(np.ascontiguousarray(weight).tobytes())
            f.write(bias.tobytes())
    shapes = ", ".join(f"{tuple(state[f'{n}.weight'].shape)}" for n in names)
    print(f"wrote {out} ({out.stat().st_size} bytes): layers {shapes}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    export(Path(sys.argv[1]), Path(sys.argv[2]))
