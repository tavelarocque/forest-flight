"""Milestone 34: fly forest-flight's pilots through PX4 SITL in Gazebo (docs/prereg_m34.md).

One flight per forest. For each one this script writes the scaled Gazebo world, starts the
Gazebo server and PX4 (standalone mode, airframe 4013 attached to sim_models/x500_lidar_2d_ff),
takes off under PX4 offboard position control to the forest-flight start (1 m up, scaled),
turns to the start heading, then hands control to the pilot:

    gap      the GapPilot planner. Its heading and speed become PX4 velocity setpoints
             (altitude held at the goal's height, nose along the heading); inside 0.8 m
             of the goal, a position setpoint at the goal, as GapPilot itself does.
    learned  the C++20 unified stack (M25 policy, M30 isolate_v2 wind monitor). Its
             thrust and body-rate commands go to PX4's rate controller.

Both pilots only ever see Crazyflie units (forest_flight.px4 does every conversion), and
read PX4's own estimate of the vehicle state (EKF2), not simulator truth. Outcomes are
judged on Gazebo's true pose with forest-flight's own rules, scaled: success within 0.4 m
of the goal, out of bounds outside the flight box, a crash on touching a trunk (the
0.065 m collision radius, scaled), a timeout after 15 s of model time.

    .venv/bin/python scripts/px4_flight.py --pilot gap --density 0.15 --seeds 39000000:39000050 --out results/m34_px4/flights.jsonl
"""
from __future__ import annotations

import argparse
import json
import math
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("MAVLINK20", "1")

from pymavlink import mavutil  # noqa: E402

from forest_flight.env import SUCCESS_RADIUS, Y_LIMIT, Z_LIMITS, ForestFlightEnv  # noqa: E402
from forest_flight.native import (  # noqa: E402
    NativeAccelWindEstimator,
    NativePolicy,
    NativeTiltWindEstimator,
    NativeUnifiedObsBuilder,
    NativeWindConsistencyMonitor,
    NativeWindEstimator,
)
from forest_flight.pilots import GapPilot  # noqa: E402
from forest_flight.px4 import (  # noqa: E402
    PX4_ROOT,
    SCALE,
    TIME,
    ff_rates_to_frd,
    ff_to_ned_position,
    ff_to_ned_velocity,
    ff_yaw_to_ned,
    forest_world_sdf,
    lidar_to_beams,
    px4_to_ff,
)

CONTROL_DT_MODEL = 0.02  # s, forest-flight's 50 Hz control step
CONTROL_DT = CONTROL_DT_MODEL * TIME  # s of simulated PX4 time per step
MAX_STEPS = int(15.0 / CONTROL_DT_MODEL)  # forest-flight's 15 s limit, in steps
WEIGHTS = ROOT / "cpp" / "weights" / "unified_run_15000.bin"
MODEL_NAME = "x500_ff"
PX4_BUILD = PX4_ROOT / "build" / "px4_sitl_default"
MAX_RATES = np.array([6.0, 6.0, 3.0])  # forest_flight.env.MAX_RATES
HANDOVER_TIMEOUT = 60.0  # s of wall time allowed for takeoff and settling


def unified_env(density: float) -> ForestFlightEnv:
    """The milestone 25 unified recipe's environment, calm. Used for the forest, goal and start heading."""
    return ForestFlightEnv(density=density, motor_lag=0.07, wind=0.0, drag=0.25,
                           action_history=8, velocity_history=8, wind_shown=True)


def gz_env() -> dict[str, str]:
    script = PX4_ROOT / ".venv" / "bin" / "px4-gz-env.sh"
    out = subprocess.run(["/bin/zsh", "-c", f'source "{script}"; env -0'], capture_output=True, check=True).stdout
    env = dict(item.split("=", 1) for item in out.decode().split("\0") if "=" in item)
    gz = PX4_ROOT / "Tools" / "simulation" / "gz"
    env["GZ_IP"] = "127.0.0.1"
    env["GZ_SIM_RESOURCE_PATH"] = f"{ROOT / 'sim_models'}:{gz / 'models'}:{gz / 'worlds'}"
    env["GZ_SIM_SERVER_CONFIG_PATH"] = str(gz / "server.config")
    return env


def kill_everything() -> None:
    for pattern in ("bin/px4", "gz sim", "gz topic -e", "gz-transport-service"):
        subprocess.run(["pkill", "-f", pattern], check=False)
    time.sleep(1.5)


class TruthPose(threading.Thread):
    """Gazebo's true vehicle pose, streamed from the dynamic pose topic."""

    def __init__(self, world: str, env: dict[str, str]):
        super().__init__(daemon=True)
        self.proc = subprocess.Popen(
            ["gz", "topic", "-e", "-t", f"/world/{world}/dynamic_pose/info", "--json-output"],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1,
        )
        self.pos = None  # ENU, world units
        self.stamp = 0.0
        self.start()

    def run(self) -> None:
        for line in self.proc.stdout:
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue
            for p in msg.get("pose", []):
                if p.get("name") == MODEL_NAME:
                    q = p.get("position", {})
                    self.pos = np.array([q.get("x", 0.0), q.get("y", 0.0), q.get("z", 0.0)])
                    self.stamp = time.time()

    def stop(self) -> None:
        self.proc.terminate()


class Link:
    """MAVLink to PX4's onboard port, with the latest state kept from a reader thread."""

    def __init__(self):
        self.m = mavutil.mavlink_connection("udpin:0.0.0.0:14540", source_system=245)
        self.state: dict[str, object] = {}
        self.text: list[str] = []
        self.acks: dict[int, int] = {}
        self.params: dict[str, float] = {}
        self._run = True
        self._t = threading.Thread(target=self._read, daemon=True)
        self._t.start()

    def _read(self) -> None:
        while self._run:
            try:
                msg = self.m.recv_match(blocking=True, timeout=0.5)
            except OSError:
                return  # the socket was closed at the end of the flight
            if msg is None:
                continue
            kind = msg.get_type()
            if kind == "STATUSTEXT":
                self.text.append(msg.text)
            elif kind == "COMMAND_ACK":
                self.acks[msg.command] = msg.result
            elif kind == "PARAM_VALUE":
                self.params[msg.param_id] = msg.param_value
            else:
                self.state[kind] = msg

    def close(self) -> None:
        self._run = False
        self.m.close()

    def wait_heartbeat(self, timeout: float) -> bool:
        t0 = time.time()
        while time.time() - t0 < timeout:
            if "HEARTBEAT" in self.state and self.m.target_system:
                return True
            time.sleep(0.1)
        return False

    def command(self, cmd: int, *p: float) -> None:
        p = list(p) + [0.0] * (7 - len(p))
        self.m.mav.command_long_send(self.m.target_system, self.m.target_component, cmd, 0, *p)

    def wait_ack(self, cmd: int, timeout: float = 3.0) -> int | None:
        t0 = time.time()
        while time.time() - t0 < timeout:
            if cmd in self.acks:
                return self.acks.pop(cmd)
            time.sleep(0.02)
        return None

    def param(self, name: str, timeout: float = 5.0) -> float | None:
        self.m.mav.param_request_read_send(self.m.target_system, self.m.target_component, name.encode(), -1)
        t0 = time.time()
        while time.time() - t0 < timeout:
            if name in self.params:
                return float(self.params[name])
            time.sleep(0.05)
        return None

    def stream(self, msg_id: int, hz: float) -> None:
        self.command(mavutil.mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, msg_id, 1e6 / hz)

    def ff_state(self):
        lp = self.state.get("LOCAL_POSITION_NED")
        aq = self.state.get("ATTITUDE_QUATERNION")
        imu = self.state.get("HIGHRES_IMU")
        if lp is None or aq is None or imu is None:
            return None
        return px4_to_ff(
            [lp.x, lp.y, lp.z], [lp.vx, lp.vy, lp.vz], (aq.q1, aq.q2, aq.q3, aq.q4),
            [aq.rollspeed, aq.pitchspeed, aq.yawspeed], [imu.xacc, imu.yacc, imu.zacc],
        )

    def boot_ms(self) -> int:
        return int(getattr(self.state.get("LOCAL_POSITION_NED"), "time_boot_ms", 0))

    # Setpoints. type_mask bits: 1 x 2 y 4 z 8 vx 16 vy 32 vz 64 ax 128 ay 256 az 1024 yaw 2048 yaw rate.
    def position(self, ned, yaw_ned: float) -> None:
        self.m.mav.set_position_target_local_ned_send(
            0, self.m.target_system, self.m.target_component, mavutil.mavlink.MAV_FRAME_LOCAL_NED,
            8 | 16 | 32 | 64 | 128 | 256 | 2048,  # use x, y, z and yaw
            ned[0], ned[1], ned[2], 0, 0, 0, 0, 0, 0, yaw_ned, 0)

    def velocity_hold_z(self, vn: float, ve: float, z: float, yaw_ned: float) -> None:
        mask = 1 | 2 | 32 | 64 | 128 | 256 | 2048  # use z position, vx, vy and yaw
        self.m.mav.set_position_target_local_ned_send(
            0, self.m.target_system, self.m.target_component, mavutil.mavlink.MAV_FRAME_LOCAL_NED,
            mask, 0, 0, z, vn, ve, 0, 0, 0, 0, yaw_ned, 0)

    def rates_thrust(self, rates_frd, thrust: float) -> None:
        self.m.mav.set_attitude_target_send(
            0, self.m.target_system, self.m.target_component, 0b1000_0000,  # ignore attitude
            [1.0, 0.0, 0.0, 0.0], float(rates_frd[0]), float(rates_frd[1]), float(rates_frd[2]), float(thrust))


def write_world(env: ForestFlightEnv, name: str, folder: Path, yaw_ff: float) -> Path:
    trees = env.sim.trees if env.density > 0 else []
    yaw_gz = yaw_ff  # Gazebo's world frame is ENU, like forest-flight's
    vehicle = (f'    <include><uri>model://x500_lidar_2d_ff</uri><name>{MODEL_NAME}</name>'
               f"<pose>0 0 0.25 0 0 {yaw_gz:.6f}</pose></include>\n")
    path = folder / f"{name}.sdf"
    path.write_text(forest_world_sdf(trees, name, vehicle))
    return path


class GapAdapter:
    """GapPilot's planner, reading the mapped lidar instead of MuJoCo's beams."""

    class _Sim:
        pos = rot = None

    class _Env:
        def __init__(self, env):
            self.params, self.goal, self.beams = env.params, env.goal, None

        def sense(self):
            return self.beams

    def __init__(self, env: ForestFlightEnv):
        self.shim_env = self._Env(env)
        self.pilot = GapPilot(self.shim_env)
        self.sim = self._Sim()

    def plan(self, pos, rot, beams):
        self.sim.pos, self.sim.rot = pos, rot
        self.shim_env.beams = beams
        self.pilot._plan(self.sim)
        return self.pilot._heading, self.pilot._speed


class LearnedAdapter:
    """The C++20 unified stack, wired as in scripts/demo_unified.py with the monitor on."""

    def __init__(self):
        self.policy = NativePolicy(WEIGHTS)
        self.obs = NativeUnifiedObsBuilder()
        self.acc = NativeAccelWindEstimator(motor_lag=0.07, smoothing=0.2)
        self.vel = NativeWindEstimator(motor_lag=0.07, smoothing=0.2)
        self.tilt = NativeTiltWindEstimator(motor_lag=0.07, smoothing=0.8)
        self.mon = NativeWindConsistencyMonitor(
            threshold=0.15, trip_steps=5, warmup_steps=10, latch=True, fallback="isolate",
            isolate_margin=0.12, isolate_max_err=0.13, isolate_steps=15, isolate_warmup=25,
            isolate_unlatch_err=0.20, isolate_unlatch_steps=15,
        )

    def act(self, pos, vel, rot, omega, accel, goal, beams):
        vel_body = rot.T @ vel
        obs = self.obs.build(vel_body, rot, omega, pos, goal, beams / 4.0, np.zeros(3))
        w = self.mon.check(self.acc.update(obs, accel), self.vel.update(obs), self.tilt.update(obs))
        obs[-3:] = w
        action = np.clip(self.policy(obs), -1.0, 1.0)
        self.obs.record_action(action)
        return action, bool(self.mon.tripped)


def judge(truth_enu, env: ForestFlightEnv, trees) -> str | None:
    """forest-flight's own outcome rules, on the true pose, in Crazyflie units."""
    p = truth_enu / SCALE
    for t in trees:
        if math.hypot(p[0] - t.x, p[1] - t.y) < t.radius + env.params.body_radius and p[2] < t.height:
            return "crashed"
    out = (not (-2.0 <= p[0] <= env.goal_distance + 2.0) or abs(p[1]) > Y_LIMIT
           or not (Z_LIMITS[0] <= p[2] <= Z_LIMITS[1]))
    if out:
        return "out_of_bounds"
    if float(np.linalg.norm(env.goal - p)) < SUCCESS_RADIUS:
        return "success"
    return None


def fly_one(seed: int, density: float, pilot_name: str, gz: dict[str, str], keep_log: bool) -> dict:
    env = unified_env(density)
    env.reset(seed=seed, options={"forest_seed": seed})
    start_yaw = float(math.atan2(env.sim.rot[1, 0], env.sim.rot[0, 0]))
    trees = env.sim.trees if density > 0 else []
    world = f"m34_{pilot_name}_{seed}"
    record = {"seed": seed, "density": density, "pilot": pilot_name, "goal": env.goal.round(4).tolist(),
              "start_yaw": round(start_yaw, 4), "machine": "MacBook Pro M5 Pro 48 GB, macOS 26.7.3"}
    kill_everything()
    tmp = Path(tempfile.mkdtemp(prefix="m34_"))
    path = write_world(env, world, tmp, start_yaw)
    server = subprocess.Popen(["gz", "sim", "-s", "-r", str(path)], env=gz,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    t0 = time.time()
    while f"/world/{world}/clock" not in subprocess.run(["gz", "topic", "-l"], env=gz, capture_output=True, text=True).stdout:
        if time.time() - t0 > 120:
            record["outcome"] = "harness_error"; record["error"] = "gazebo did not start"
            kill_everything(); return record
        time.sleep(0.5)
    px4_env = dict(gz, PX4_SYS_AUTOSTART="4013", PX4_GZ_STANDALONE="1", PX4_GZ_WORLD=world,
                   PX4_GZ_MODEL_NAME=MODEL_NAME, HEADLESS="1")
    px4 = subprocess.Popen([str(PX4_BUILD / "bin" / "px4"), "-d"], cwd=PX4_BUILD / "rootfs", env=px4_env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    truth = TruthPose(world, gz)
    link = Link()
    try:
        if not link.wait_heartbeat(60):
            record["outcome"] = "harness_error"; record["error"] = "no heartbeat"; return record
        for msg_id in (32, 31, 105):  # LOCAL_POSITION_NED, ATTITUDE_QUATERNION, HIGHRES_IMU
            link.stream(msg_id, 100.0)
        hover = link.param("MPC_THR_HOVER")
        if hover is None:
            record["outcome"] = "harness_error"; record["error"] = "could not read MPC_THR_HOVER"; return record
        record["hover_thrust"] = hover
        start_ff = np.array([0.0, 0.0, 1.0])
        start_ned = ff_to_ned_position(start_ff)
        yaw_ned = ff_yaw_to_ned(start_yaw)

        # Takeoff: stream position setpoints, arm, switch to offboard, wait until settled at the start.
        t0 = time.time(); armed = False; settled_since = None
        while True:
            if time.time() - t0 > HANDOVER_TIMEOUT:
                record["outcome"] = "harness_error"; record["error"] = "takeoff timed out"
                record["px4_text"] = link.text[-8:]; return record
            link.position(start_ned, yaw_ned)
            if not armed and time.time() - t0 > 2.0 and int((time.time() - t0) * 10) % 10 == 0:
                link.command(mavutil.mavlink.MAV_CMD_DO_SET_MODE, 1, 6)  # custom mode: offboard
                link.command(mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, 1)
                hb = link.state.get("HEARTBEAT")
                armed = bool(hb and hb.base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED)
            st = link.ff_state()
            if armed and st is not None:
                pos, vel, rot, _, _ = st
                yaw = math.atan2(rot[1, 0], rot[0, 0])
                ok = (np.linalg.norm(pos - start_ff) < 0.03 and np.linalg.norm(vel) < 0.05
                      and abs((yaw - start_yaw + math.pi) % (2 * math.pi) - math.pi) < 0.05)
                settled_since = (settled_since or time.time()) if ok else None
                if settled_since and time.time() - settled_since > 2.0:
                    break
            time.sleep(0.05)
        record["takeoff_s"] = round(time.time() - t0, 1)

        # Hand over to the pilot.
        gap = GapAdapter(env) if pilot_name == "gap" else None
        learned = LearnedAdapter() if pilot_name == "learned" else None
        outcome, steps, min_clear, trips = None, 0, math.inf, 0
        t_next = wall0 = time.perf_counter()
        boot0 = link.boot_ms()
        while steps < MAX_STEPS:
            st = link.ff_state()
            pos, vel, rot, omega, accel = st
            beams = lidar_to_beams(lidar_ranges(gz, world), altitude=pos[2] * SCALE, params=env.params)
            if gap is not None:
                if float(np.linalg.norm((env.goal - pos)[:2])) < 0.8:
                    link.position(ff_to_ned_position(env.goal), ff_yaw_to_ned(start_yaw if gap.pilot._heading is None else gap.pilot._heading))
                else:
                    heading, speed = gap.plan(pos, rot, beams[: env.params.n_beams])
                    v_ned = ff_to_ned_velocity([speed * math.cos(heading), speed * math.sin(heading), 0.0])
                    link.velocity_hold_z(v_ned[0], v_ned[1], ff_to_ned_position(env.goal)[2], ff_yaw_to_ned(heading))
            else:
                action, tripped = learned.act(pos, vel, rot, omega, accel, env.goal, beams)
                trips += int(tripped)
                thrust = float(np.clip(hover * (1.0 + action[0]), 0.0, 1.0))
                link.rates_thrust(ff_rates_to_frd(action[1:] * MAX_RATES), thrust)
            steps += 1
            if truth.pos is not None:
                p = truth.pos / SCALE
                for t in trees:
                    min_clear = min(min_clear, math.hypot(p[0] - t.x, p[1] - t.y) - t.radius - env.params.body_radius)
                outcome = judge(truth.pos, env, trees)
                if outcome:
                    break
            t_next += CONTROL_DT
            time.sleep(max(0.0, t_next - time.perf_counter()))
        record["outcome"] = outcome or "timed_out"
        record["steps"] = steps
        record["model_time_s"] = round(steps * CONTROL_DT_MODEL, 3)
        record["px4_time_s"] = round((link.boot_ms() - boot0) / 1000.0, 3)
        record["wall_s"] = round(time.perf_counter() - wall0, 3)
        record["real_time_factor"] = round(record["px4_time_s"] / max(record["wall_s"], 1e-9), 4)
        record["min_clearance"] = None if not math.isfinite(min_clear) else round(min_clear, 4)
        if learned is not None:
            record["monitor_tripped_steps"] = trips
        record["final_pos"] = None if truth.pos is None else (truth.pos / SCALE).round(4).tolist()
        return record
    finally:
        link.close()
        truth.stop()
        try:
            os.killpg(os.getpgid(px4.pid), signal.SIGTERM)
        except ProcessLookupError:
            pass
        server.terminate()
        kill_everything()


_scan_procs: dict[str, "ScanStream"] = {}


class ScanStream(threading.Thread):
    """The vehicle's lidar scan, streamed from Gazebo."""

    def __init__(self, world: str, env: dict[str, str]):
        super().__init__(daemon=True)
        topic = f"/world/{world}/model/{MODEL_NAME}/link/link/sensor/lidar_2d_v2/scan"
        self.proc = subprocess.Popen(["gz", "topic", "-e", "-t", topic, "--json-output"], env=env,
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.ranges = None
        self.start()

    def run(self) -> None:
        for line in self.proc.stdout:
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue
            self.ranges = np.array([float(r) if not isinstance(r, str) else math.inf for r in msg["ranges"]])


def lidar_ranges(gz: dict[str, str], world: str) -> np.ndarray:
    s = _scan_procs.get(world)
    if s is None:
        s = _scan_procs[world] = ScanStream(world, gz)
    t0 = time.time()
    while s.ranges is None and time.time() - t0 < 10:
        time.sleep(0.02)
    return s.ranges


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot", choices=["gap", "learned"], required=True)
    ap.add_argument("--density", type=float, required=True)
    ap.add_argument("--seeds", required=True, help="first:stop, e.g. 39000000:39000050")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--keep-log", action="store_true")
    args = ap.parse_args()
    first, stop = (int(v) for v in args.seeds.split(":"))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if args.out.exists():
        for line in args.out.read_text().splitlines():
            r = json.loads(line)
            if r.get("outcome") != "harness_error":
                done.add((r["seed"], r["density"], r["pilot"]))
    gz = gz_env()
    for seed in range(first, stop):
        if (seed, args.density, args.pilot) in done:
            continue
        rec = fly_one(seed, args.density, args.pilot, gz, args.keep_log)
        for s in list(_scan_procs.values()):
            s.proc.terminate()
        _scan_procs.clear()
        with open(args.out, "a") as f:
            f.write(json.dumps(rec) + "\n")
        print(f"{args.pilot} {args.density} {seed}: {rec['outcome']} "
              f"{rec.get('model_time_s', '')} {rec.get('error', '')}", flush=True)


if __name__ == "__main__":
    main()
