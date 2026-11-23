"""Score pilots on held-out forests that no policy trained on and no pilot was tuned on.

Examples:
    python scripts/evaluate.py --model policies/forest_v1.zip --density 0 0.1 0.2 0.3
    python scripts/evaluate.py --density 0.15                      # classical pilots only
    python scripts/evaluate.py --model policies/forest_v1.zip policies/forest_v2.zip
    python scripts/evaluate.py --model policies/forest_v1.zip --noise 0.2 --dropout 0.3
"""
from __future__ import annotations

import argparse
from pathlib import Path

from forest_flight.env import ForestFlightEnv
from forest_flight.evaluate import HEADER, evaluate
from forest_flight.pilots import BlindPilot, GapPilot
from forest_flight.policy import load_policy


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, nargs="*", default=[], help="policies to score")
    parser.add_argument("--density", type=float, nargs="+", default=[0.15])
    parser.add_argument("--episodes", type=int, default=200)
    parser.add_argument("--noise", type=float, default=0.0, help="range noise std, m")
    parser.add_argument("--dropout", type=float, default=0.0, help="beam dropout probability")
    parser.add_argument("--fault", choices=["centre5", "left_half", "random5"], default=None,
                        help="beams dead for the whole flight")
    parser.add_argument("--speed-limit", type=float, default=2.5,
                        help="m/s: sets the classical pilot's cruise speed and planning horizon")
    parser.add_argument("--skip-classical", action="store_true")
    parser.add_argument("--skip-blind", action="store_true")
    args = parser.parse_args()

    policies = [(path.stem, load_policy(path)) for path in args.model]

    for density in args.density:
        env = ForestFlightEnv(density=density, range_noise=args.noise, range_dropout=args.dropout,
                              fault=args.fault, speed_limit=args.speed_limit)
        print(f"\ndensity {density} trees/m^2, {args.episodes} held-out forests, "
              f"range noise {args.noise} m, dropout {args.dropout}, fault {args.fault}, "
              f"speed limit {args.speed_limit} m/s", flush=True)
        print(HEADER)
        if not args.skip_classical:
            if not args.skip_blind:
                print(evaluate(env, args.episodes, pilot=BlindPilot(env)).row("blind straight line"), flush=True)
            # The planning horizon is one second of travel, capped just inside sensor range.
            gap = GapPilot(env, cruise=args.speed_limit, horizon=min(args.speed_limit * 1.0, 3.9))
            print(evaluate(env, args.episodes, pilot=gap).row("classical gap pilot"), flush=True)
        for name, policy in policies:
            print(evaluate(env, args.episodes, policy=policy).row(f"learned {name}"), flush=True)


if __name__ == "__main__":
    main()
