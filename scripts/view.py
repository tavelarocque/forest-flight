"""Watch a flight in MuJoCo's 3D viewer. The green ball is the goal.

On macOS the viewer must be started with mjpython, which is installed with mujoco:
    mjpython scripts/view.py                                   # blind baseline
    mjpython scripts/view.py --pilot gap                       # classical sense-and-avoid
    mjpython scripts/view.py --model policies/forest_v1.zip    # learned policy
    mjpython scripts/view.py --model policies/forest_v1.zip --density 0.2 --seed 7
On Linux and Windows use python instead of mjpython.

The same forest replays in a loop. Close the window to stop.
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import mujoco.viewer

from forest_flight.env import EVAL_SEED_START, ForestFlightEnv
from forest_flight.pilots import BlindPilot, GapPilot
from forest_flight.policy import load_policy


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, default=None, help="policy to fly")
    parser.add_argument("--pilot", choices=["blind", "gap"], default="blind",
                        help="classical pilot to fly when no --model is given")
    parser.add_argument("--density", type=float, default=0.15)
    parser.add_argument("--seed", type=int, default=0, help="which held-out forest")
    parser.add_argument("--slow", type=float, default=1.0, help="2 plays at half speed")
    args = parser.parse_args()

    env = ForestFlightEnv(density=args.density)
    options = {"forest_seed": EVAL_SEED_START + args.seed}
    obs, _ = env.reset(options=options)

    if args.model is not None:
        policy = load_policy(args.model)
        act = lambda o: env.step(policy(o))  # noqa: E731
    else:
        pilot = GapPilot(env) if args.pilot == "gap" else BlindPilot(env)
        act = lambda o: env.step_pilot(pilot)  # noqa: E731

    dt = env.substeps * env.params.timestep * args.slow
    with mujoco.viewer.launch_passive(env.sim.model, env.sim.data) as viewer:
        viewer.cam.lookat[:] = (5.0, 0.0, 1.0)
        viewer.cam.distance = 11.0
        viewer.cam.elevation = -40
        viewer.cam.azimuth = 90
        while viewer.is_running():
            tick = time.time()
            obs, _, terminated, truncated, info = act(obs)
            viewer.sync()
            time.sleep(max(0.0, dt - (time.time() - tick)))
            if terminated or truncated:
                outcome = "reached the goal" if info["is_success"] else (
                    "crashed" if info["crashed"] else "left the area" if info["out_of_bounds"] else "timed out")
                print(f"{outcome} after {info['time']:.1f} s")
                time.sleep(1.0)
                obs, _ = env.reset(options=options)  # same forest, same model: viewer stays valid
                if args.model is None:
                    pilot.reset()


if __name__ == "__main__":
    main()
