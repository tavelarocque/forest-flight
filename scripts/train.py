"""Train a flight policy with PPO.

Examples:
    python scripts/train.py --density 0.0 0.2 --steps 3000000 --out runs/forest
    python scripts/train.py --density 0.0 --steps 800000 --out runs/field
    python scripts/train.py --density 0.2 --steps 1000000 --out runs/dense --init policies/forest_v1.zip

Two numbers for --density mean a range: every episode draws its own density from it.
Mixing empty fields with forests lets the policy learn to fly and to avoid at once.
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import torch
from stable_baselines3 import PPO
from stable_baselines3.common.callbacks import BaseCallback, CheckpointCallback
from stable_baselines3.common.env_util import make_vec_env
from stable_baselines3.common.vec_env import DummyVecEnv, SubprocVecEnv

from forest_flight.env import ForestFlightEnv


class Progress(BaseCallback):
    """Print one line every `every` steps: reward, success rate, speed."""

    def __init__(self, every: int):
        super().__init__()
        self.every, self._next, self._t0 = every, every, time.time()

    def _on_step(self) -> bool:
        if self.num_timesteps >= self._next:
            self._next += self.every
            eps = list(self.model.ep_info_buffer)
            succ = list(self.model.ep_success_buffer)
            rew = sum(e["r"] for e in eps) / max(len(eps), 1)
            length = sum(e["l"] for e in eps) / max(len(eps), 1)
            rate = 100 * sum(succ) / max(len(succ), 1)
            sps = self.num_timesteps / (time.time() - self._t0)
            print(
                f"{self.num_timesteps:>9,} steps  reward {rew:7.2f}  success {rate:5.1f}%  "
                f"episode {length:5.0f} steps  {sps:6.0f} steps/s",
                flush=True,
            )
        return True


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--density", type=float, nargs="+", default=[0.0, 0.2],
        help="trees per square metre: one value, or a low and high to sample between",
    )
    parser.add_argument("--steps", type=int, default=3_000_000)
    parser.add_argument("--envs", type=int, default=8, help="parallel environments")
    parser.add_argument("--out", type=Path, default=Path("runs/forest"))
    parser.add_argument("--init", type=Path, default=None, help="continue from this policy")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--lr-schedule", default="constant", choices=["constant", "linear"],
                        help="learning rate schedule: constant (default) or linear decay to 0")
    parser.add_argument("--speed-limit", type=float, default=2.5, help="m/s")
    parser.add_argument("--fault", default=None,
                        help='sensor fault during training, e.g. "random" for a new random fault on half the flights')
    parser.add_argument("--motor-lag", type=float, nargs="+", default=[0.0],
                        help="motor time constant in seconds: one value, or a low and high to draw from for each flight")
    parser.add_argument("--wind", type=float, nargs="+", default=[0.0],
                        help="wind as a fraction of weight: one value, or a low and high to draw from for each flight")
    parser.add_argument("--action-history", type=int, default=1, help="how many of its past commands the policy is shown")
    parser.add_argument("--velocity-history", type=int, default=1, help="how many of its velocities the policy is shown, the current one included")
    parser.add_argument("--range-history", type=int, default=1, help="how many range frames the policy is shown, the current one included")
    parser.add_argument("--range-history-stride", type=int, default=1, help="control steps between stored range history frames")
    parser.add_argument("--show-wind", action="store_true", help="show the policy the wind force on it. A diagnostic: no real vehicle has this")
    parser.add_argument("--wind-source", default="truth", choices=["truth", "estimate"], help="what the wind input holds, with --show-wind")
    parser.add_argument("--estimate-noise", type=float, nargs="+", default=[0.0], help="m/s of velocity error the wind estimator works from: one value or a low and a high")
    parser.add_argument("--estimate-smoothing", type=float, default=0.2, help="seconds of smoothing in the wind estimator")
    parser.add_argument("--wind-blank", type=float, default=0.0, help="probability that the wind input reads zero for a whole flight")
    parser.add_argument("--drag", type=float, default=0.0, help="linear aerodynamic drag rate in s^-1 (0.0 disables drag)")
    parser.add_argument("--beam-health", action="store_true", help="append a per-beam health flag (1.0 healthy, 0.0 dead) to the observation")
    parser.add_argument("--recurrent", action="store_true", help="train with RecurrentPPO (MlpLstmPolicy) instead of feedforward PPO")
    parser.add_argument("--lstm-hidden-size", type=int, default=128, help="LSTM hidden state size when --recurrent is set")
    parser.add_argument("--n-lstm-layers", type=int, default=1, help="number of LSTM layers when --recurrent is set")
    parser.add_argument("--single-process", action="store_true")
    parser.add_argument("--checkpoint-every", type=int, default=0,
                        help="also save a snapshot of the policy every this many steps, under <out>/checkpoints")
    args = parser.parse_args()

    assert len(args.density) in (1, 2), "--density takes one value or a low and a high"
    density = args.density[0] if len(args.density) == 1 else tuple(args.density)
    torch.set_num_threads(1)
    assert len(args.motor_lag) in (1, 2), "--motor-lag takes one value or a low and a high"
    motor_lag = args.motor_lag[0] if len(args.motor_lag) == 1 else tuple(args.motor_lag)
    print(f"sensor fault in training: {args.fault}", flush=True)
    assert len(args.wind) in (1, 2), "--wind takes one value or a low and a high"
    wind = args.wind[0] if len(args.wind) == 1 else tuple(args.wind)
    print(f"motor lag in training: {motor_lag}  past commands shown: {args.action_history}  wind: {wind}", flush=True)
    if args.velocity_history > 1 or args.show_wind:
        print(f"velocities shown: {args.velocity_history}  wind shown to the policy: {args.show_wind}", flush=True)
    assert len(args.estimate_noise) in (1, 2), "--estimate-noise takes one value or a low and a high"
    estimate_noise = args.estimate_noise[0] if len(args.estimate_noise) == 1 else tuple(args.estimate_noise)
    wind_input = {}
    if args.wind_source != "truth" or args.wind_blank > 0.0:
        wind_input = {"wind_source": args.wind_source, "estimate_noise": estimate_noise,
                      "estimate_smoothing": args.estimate_smoothing, "wind_blank": args.wind_blank}
        print(f"wind input: {wind_input}", flush=True)
    if args.drag > 0.0:
        print(f"linear drag in training: {args.drag} s^-1", flush=True)
    if args.range_history > 1:
        print(f"range history: {args.range_history} frames (stride {args.range_history_stride})", flush=True)
    if args.beam_health:
        print("per-beam health flag enabled", flush=True)
    if args.recurrent:
        print(f"recurrent LSTM policy: hidden={args.lstm_hidden_size}, layers={args.n_lstm_layers}", flush=True)
    vec_cls = DummyVecEnv if args.single_process else SubprocVecEnv
    venv = make_vec_env(
        ForestFlightEnv,
        n_envs=args.envs,
        seed=args.seed,
        env_kwargs={"density": density, "speed_limit": args.speed_limit, "fault": args.fault,
                    "motor_lag": motor_lag, "action_history": args.action_history, "wind": wind,
                    "velocity_history": args.velocity_history, "range_history": args.range_history,
                    "range_history_stride": args.range_history_stride, "wind_shown": args.show_wind,
                    "drag": args.drag, "beam_health": args.beam_health, **wind_input},
        vec_env_cls=vec_cls,
    )

    lr_value = (lambda rem: args.lr * rem) if args.lr_schedule == "linear" else args.lr
    if args.lr_schedule != "constant":
        print(f"learning rate: {args.lr} ({args.lr_schedule})", flush=True)

    if args.recurrent:
        from sb3_contrib import RecurrentPPO

        if args.init is not None:
            model = RecurrentPPO.load(args.init, env=venv, learning_rate=lr_value, seed=args.seed)
        else:
            model = RecurrentPPO(
                "MlpLstmPolicy",
                venv,
                n_steps=8192 // args.envs,
                batch_size=1024,
                n_epochs=5,
                gamma=0.99,
                gae_lambda=0.95,
                learning_rate=lr_value,
                ent_coef=0.0,
                policy_kwargs={
                    "lstm_hidden_size": args.lstm_hidden_size,
                    "n_lstm_layers": args.n_lstm_layers,
                    "enable_critic_lstm": True,
                    "net_arch": {"pi": [128], "vf": [128]},
                    "log_std_init": -1.0,
                },
                seed=args.seed,
                device="cpu",
            )
    elif args.init is not None:
        model = PPO.load(args.init, env=venv, learning_rate=lr_value, seed=args.seed)
    else:
        model = PPO(
            "MlpPolicy",
            venv,
            n_steps=8192 // args.envs,  # 8192 steps collected per update
            batch_size=1024,
            n_epochs=5,
            gamma=0.99,
            gae_lambda=0.95,
            learning_rate=lr_value,
            ent_coef=0.0,
            policy_kwargs={"net_arch": [128, 128], "log_std_init": -1.0},
            seed=args.seed,
            device="cpu",
        )

    callbacks = [Progress(every=100_000)]
    if args.checkpoint_every > 0:
        assert args.checkpoint_every % args.envs == 0, "--checkpoint-every must be a multiple of --envs"
        # The callback counts calls, and each call advances every environment by one step.
        callbacks.append(CheckpointCallback(save_freq=args.checkpoint_every // args.envs,
                                            save_path=str(args.out / "checkpoints"), name_prefix="ckpt"))
    model.learn(total_timesteps=args.steps, callback=callbacks)
    args.out.mkdir(parents=True, exist_ok=True)
    model.save(args.out / "policy")
    print(f"saved {args.out / 'policy.zip'}")
    venv.close()


if __name__ == "__main__":
    main()
