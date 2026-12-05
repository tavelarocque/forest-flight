"""Milestone 34: the paired MuJoCo baseline (docs/prereg_m34.md).

The same forests, at the same densities, flown in forest-flight's own MuJoCo simulator at
native Crazyflie scale by the same two pilots: GapPilot (Python, env.step_pilot) and the
C++20 unified stack (M25 policy, isolate_v2 monitor, as in scripts/demo_unified.py with
the monitor on and no sensor fault). Calm air, the M25 unified environment (motor lag
0.07 s, linear drag 0.25 1/s, 8 past actions and velocities, wind input shown).

    .venv/bin/python scripts/px4_mujoco_baseline.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from px4_flight import LearnedAdapter, unified_env  # noqa: E402

from forest_flight.pilots import GapPilot  # noqa: E402

SETS = [(0.0, 39_200_000, 20), (0.15, 39_000_000, 50), (0.30, 39_100_000, 50)]
OUT = ROOT / "results" / "m34_px4" / "mujoco_baseline.jsonl"


def outcome(info: dict) -> str:
    if info["is_success"]:
        return "success"
    if info["crashed"]:
        return "crashed"
    if info["out_of_bounds"]:
        return "out_of_bounds"
    return "timed_out"


def fly_gap(seed: int, density: float) -> dict:
    env = unified_env(density)
    env.reset(seed=seed, options={"forest_seed": seed})
    pilot = GapPilot(env)
    while True:
        _, _, term, trunc, info = env.step_pilot(pilot)
        if term or trunc:
            return {"outcome": outcome(info), "model_time_s": round(info["time"], 3)}


def fly_learned(seed: int, density: float) -> dict:
    env = unified_env(density)
    env.reset(seed=seed, options={"forest_seed": seed})
    stack = LearnedAdapter()
    while True:
        sim = env.sim
        action, _ = stack.act(sim.pos, sim.vel, sim.rot, sim.omega, env.specific_force, env.goal, env.sense())
        _, _, term, trunc, info = env.step(action)
        if term or trunc:
            return {"outcome": outcome(info), "model_time_s": round(info["time"], 3)}


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w") as f:
        for density, first, n in SETS:
            for seed in range(first, first + n):
                for pilot, fly in (("gap", fly_gap), ("learned", fly_learned)):
                    rec = {"seed": seed, "density": density, "pilot": pilot, "sim": "mujoco", **fly(seed, density)}
                    f.write(json.dumps(rec) + "\n")
    rows = [json.loads(l) for l in OUT.read_text().splitlines()]
    for density, _, n in SETS:
        for pilot in ("gap", "learned"):
            sel = [r for r in rows if r["density"] == density and r["pilot"] == pilot]
            ok = sum(r["outcome"] == "success" for r in sel)
            print(f"MuJoCo {pilot:8} density {density:.2f}: {ok}/{len(sel)} reached the goal")


if __name__ == "__main__":
    main()
