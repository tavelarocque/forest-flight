"""Fly the C++ flight code inside the Python simulator (software-in-the-loop).

The C++ library in cpp/ holds ports of the classical pilot, the controllers, the
policy network, and the unified flight stack (wind estimators, consistency monitor,
ego-centric range memory filter, and 96-float observation builder). This module loads
it through ctypes so the same MuJoCo episodes can be flown by either implementation
and compared step for step.

Build the library first:
    cmake -S cpp -B cpp/build && cmake --build cpp/build
"""
from __future__ import annotations

import ctypes
import os
from pathlib import Path

import numpy as np

_ROOT = Path(__file__).resolve().parent.parent
_NAMES = ("libforest_flight.so", "libforest_flight.dylib")
_dbl = ctypes.POINTER(ctypes.c_double)
_flt = ctypes.POINTER(ctypes.c_float)

_FALLBACK_TO_INT = {"blank": 0, "reference": 1, "isolate": 2}
_INT_TO_ISOLATED = {0: None, 1: "primary", 2: "reference"}


def library_path() -> Path | None:
    override = os.environ.get("FOREST_FLIGHT_NATIVE_LIB")  # used by scripts/planted_bugs.py
    if override:
        return Path(override) if Path(override).exists() else None
    for name in _NAMES:
        path = _ROOT / "cpp" / "build" / name
        if path.exists():
            return path
    return None


def _load() -> ctypes.CDLL:
    path = library_path()
    if path is None:
        raise FileNotFoundError("C++ library not built: run cmake -S cpp -B cpp/build && cmake --build cpp/build")
    lib = ctypes.CDLL(str(path))
    lib.ff_gap_pilot_create.restype = ctypes.c_void_p
    lib.ff_gap_pilot_create.argtypes = [ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_int]
    lib.ff_gap_pilot_destroy.argtypes = [ctypes.c_void_p]
    lib.ff_gap_pilot_reset.argtypes = [ctypes.c_void_p]
    lib.ff_gap_pilot_plan_due.argtypes = [ctypes.c_void_p]
    lib.ff_gap_pilot_plan_due.restype = ctypes.c_int
    lib.ff_gap_pilot_plan.argtypes = [ctypes.c_void_p, _dbl, _dbl, _dbl, ctypes.c_int, _dbl]
    lib.ff_gap_pilot_control.argtypes = [ctypes.c_void_p, _dbl, _dbl, _dbl, _dbl, _dbl, _dbl]
    lib.ff_gap_pilot_heading.argtypes = [ctypes.c_void_p]
    lib.ff_gap_pilot_heading.restype = ctypes.c_double
    lib.ff_gap_pilot_speed.argtypes = [ctypes.c_void_p]
    lib.ff_gap_pilot_speed.restype = ctypes.c_double
    lib.ff_cascaded_control.argtypes = [_dbl, _dbl, _dbl, _dbl, _dbl, ctypes.c_double, _dbl]
    lib.ff_rate_control.argtypes = [ctypes.c_double, _dbl, _dbl, _dbl]
    lib.ff_policy_load.restype = ctypes.c_void_p
    lib.ff_policy_load.argtypes = [ctypes.c_char_p]
    lib.ff_policy_destroy.argtypes = [ctypes.c_void_p]
    lib.ff_policy_observation_size.argtypes = [ctypes.c_void_p]
    lib.ff_policy_act.argtypes = [ctypes.c_void_p, _flt, _flt]

    lib.ff_wind_estimator_create.restype = ctypes.c_void_p
    lib.ff_wind_estimator_create.argtypes = [ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_int]
    lib.ff_wind_estimator_destroy.argtypes = [ctypes.c_void_p]
    lib.ff_wind_estimator_reset.argtypes = [ctypes.c_void_p]
    lib.ff_wind_estimator_update_obs.argtypes = [ctypes.c_void_p, _flt, ctypes.c_int, _dbl]

    lib.ff_accel_wind_estimator_create.restype = ctypes.c_void_p
    lib.ff_accel_wind_estimator_create.argtypes = [ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_int]
    lib.ff_accel_wind_estimator_destroy.argtypes = [ctypes.c_void_p]
    lib.ff_accel_wind_estimator_reset.argtypes = [ctypes.c_void_p]
    lib.ff_accel_wind_estimator_update_obs.argtypes = [ctypes.c_void_p, _flt, ctypes.c_int, _dbl, _dbl]

    lib.ff_tilt_wind_estimator_create.restype = ctypes.c_void_p
    lib.ff_tilt_wind_estimator_create.argtypes = [ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_int]
    lib.ff_tilt_wind_estimator_destroy.argtypes = [ctypes.c_void_p]
    lib.ff_tilt_wind_estimator_reset.argtypes = [ctypes.c_void_p]
    lib.ff_tilt_wind_estimator_update_obs.argtypes = [ctypes.c_void_p, _flt, ctypes.c_int, _dbl]

    lib.ff_wind_monitor_create.restype = ctypes.c_void_p
    lib.ff_wind_monitor_create.argtypes = [
        ctypes.c_double, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, ctypes.c_double, ctypes.c_double,
        ctypes.c_int, ctypes.c_int, ctypes.c_double, ctypes.c_int,
    ]
    lib.ff_wind_monitor_destroy.argtypes = [ctypes.c_void_p]
    lib.ff_wind_monitor_reset.argtypes = [ctypes.c_void_p]
    lib.ff_wind_monitor_check.argtypes = [ctypes.c_void_p, _dbl, _dbl, _dbl, _dbl]
    lib.ff_wind_monitor_tripped.argtypes = [ctypes.c_void_p]
    lib.ff_wind_monitor_tripped.restype = ctypes.c_int
    lib.ff_wind_monitor_trip_step.argtypes = [ctypes.c_void_p]
    lib.ff_wind_monitor_trip_step.restype = ctypes.c_int
    lib.ff_wind_monitor_isolated.argtypes = [ctypes.c_void_p]
    lib.ff_wind_monitor_isolated.restype = ctypes.c_int
    lib.ff_wind_monitor_isolate_step.argtypes = [ctypes.c_void_p]
    lib.ff_wind_monitor_isolate_step.restype = ctypes.c_int
    lib.ff_wind_monitor_ever_isolated.argtypes = [ctypes.c_void_p]
    lib.ff_wind_monitor_ever_isolated.restype = ctypes.c_int
    lib.ff_wind_monitor_unlatch_count.argtypes = [ctypes.c_void_p]
    lib.ff_wind_monitor_unlatch_count.restype = ctypes.c_int

    lib.ff_range_memory_create.restype = ctypes.c_void_p
    lib.ff_range_memory_create.argtypes = [
        ctypes.c_double, ctypes.c_double, ctypes.c_double,
        ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_int,
    ]
    lib.ff_range_memory_destroy.argtypes = [ctypes.c_void_p]
    lib.ff_range_memory_reset.argtypes = [ctypes.c_void_p]
    lib.ff_range_memory_update.argtypes = [ctypes.c_void_p, _dbl, _dbl, _dbl, ctypes.c_int, _dbl]

    lib.ff_unified_obs_create.restype = ctypes.c_void_p
    lib.ff_unified_obs_create.argtypes = []
    lib.ff_unified_obs_destroy.argtypes = [ctypes.c_void_p]
    lib.ff_unified_obs_reset.argtypes = [ctypes.c_void_p]
    lib.ff_unified_obs_record_action.argtypes = [ctypes.c_void_p, _dbl]
    lib.ff_unified_obs_build.argtypes = [
        ctypes.c_void_p, _dbl, _dbl, _dbl, _dbl, _dbl, _dbl, ctypes.c_int, _dbl, _flt,
    ]
    return lib


def _d(array) -> ctypes.POINTER(ctypes.c_double):
    return np.ascontiguousarray(array, dtype=np.float64).ctypes.data_as(_dbl)


def _f(array) -> ctypes.POINTER(ctypes.c_float):
    return np.ascontiguousarray(array, dtype=np.float32).ctypes.data_as(_flt)


class NativeGapPilot:
    """The C++ classical pilot. A drop-in replacement for forest_flight.pilots.GapPilot."""

    def __init__(self, env, cruise: float = 2.5, clearance: float = 0.35, horizon: float = 2.5,
                 plan_every: int = 10):
        self.env = env
        self._lib = _load()
        self._handle = self._lib.ff_gap_pilot_create(cruise, clearance, horizon, plan_every)
        self._n = env.params.n_beams
        self._out = np.zeros(4)

    def reset(self) -> None:
        self._lib.ff_gap_pilot_reset(self._handle)

    def plan(self, sim) -> tuple[float, float]:
        """Run one planning step now and return the chosen (heading, speed)."""
        ranges = self.env.sense()[: self._n]
        self._lib.ff_gap_pilot_plan(self._handle, _d(sim.pos), _d(sim.rot), _d(ranges), self._n, _d(self.env.goal))
        return self._lib.ff_gap_pilot_heading(self._handle), self._lib.ff_gap_pilot_speed(self._handle)

    def __call__(self, sim) -> np.ndarray:
        pos, rot, goal = sim.pos, sim.rot, self.env.goal
        if self._lib.ff_gap_pilot_plan_due(self._handle):
            ranges = self.env.sense()[: self._n]
            self._lib.ff_gap_pilot_plan(self._handle, _d(pos), _d(rot), _d(ranges), self._n, _d(goal))
        self._lib.ff_gap_pilot_control(self._handle, _d(pos), _d(sim.vel), _d(rot), _d(sim.omega),
                                       _d(goal), self._out.ctypes.data_as(_dbl))
        return self._out.copy()

    def __del__(self):
        if getattr(self, "_handle", None):
            self._lib.ff_gap_pilot_destroy(self._handle)
            self._handle = None


class NativePolicy:
    """The C++ policy network. Call it with an observation to get an action."""

    def __init__(self, weights: str | Path):
        self._lib = _load()
        self._handle = self._lib.ff_policy_load(str(weights).encode())
        if not self._handle:
            raise ValueError(f"could not load policy weights from {weights}")
        self._n_obs = self._lib.ff_policy_observation_size(self._handle)
        self._out = np.zeros(4, dtype=np.float32)

    def __call__(self, obs: np.ndarray) -> np.ndarray:
        obs = np.ascontiguousarray(obs, dtype=np.float32)
        assert obs.shape == (self._n_obs,)
        self._lib.ff_policy_act(self._handle, obs.ctypes.data_as(_flt), self._out.ctypes.data_as(_flt))
        return self._out.copy()

    def __del__(self):
        if getattr(self, "_handle", None):
            self._lib.ff_policy_destroy(self._handle)
            self._handle = None


class NativeWindEstimator:
    """The C++ velocity-differencing wind estimator."""

    def __init__(self, motor_lag: float = 0.07, smoothing: float = 0.0, control_step: float = 0.02, n_ranges: int = 27):
        self._lib = _load()
        self._handle = self._lib.ff_wind_estimator_create(motor_lag, smoothing, control_step, n_ranges)
        self._out = np.zeros(3, dtype=np.float64)

    def reset(self) -> None:
        self._lib.ff_wind_estimator_reset(self._handle)

    def update(self, obs: np.ndarray) -> np.ndarray:
        arr = np.ascontiguousarray(obs, dtype=np.float32)
        self._lib.ff_wind_estimator_update_obs(self._handle, arr.ctypes.data_as(_flt), len(arr),
                                               self._out.ctypes.data_as(_dbl))
        return self._out.copy()

    def __del__(self):
        if getattr(self, "_handle", None):
            self._lib.ff_wind_estimator_destroy(self._handle)
            self._handle = None


class NativeAccelWindEstimator:
    """The C++ accelerometer wind estimator."""

    def __init__(self, motor_lag: float = 0.07, smoothing: float = 0.2, control_step: float = 0.02, n_ranges: int = 27):
        self._lib = _load()
        self._handle = self._lib.ff_accel_wind_estimator_create(motor_lag, smoothing, control_step, n_ranges)
        self._out = np.zeros(3, dtype=np.float64)

    def reset(self) -> None:
        self._lib.ff_accel_wind_estimator_reset(self._handle)

    def update(self, obs: np.ndarray, specific_force: np.ndarray) -> np.ndarray:
        arr = np.ascontiguousarray(obs, dtype=np.float32)
        sf = np.ascontiguousarray(specific_force, dtype=np.float64)
        self._lib.ff_accel_wind_estimator_update_obs(self._handle, arr.ctypes.data_as(_flt), len(arr),
                                                     sf.ctypes.data_as(_dbl), self._out.ctypes.data_as(_dbl))
        return self._out.copy()

    def __del__(self):
        if getattr(self, "_handle", None):
            self._lib.ff_accel_wind_estimator_destroy(self._handle)
            self._handle = None


class NativeTiltWindEstimator:
    """The C++ attitude/thrust arbiter wind estimator."""

    def __init__(self, motor_lag: float = 0.07, smoothing: float = 0.8, control_step: float = 0.02, n_ranges: int = 27):
        self._lib = _load()
        self._handle = self._lib.ff_tilt_wind_estimator_create(motor_lag, smoothing, control_step, n_ranges)
        self._out = np.zeros(3, dtype=np.float64)

    def reset(self) -> None:
        self._lib.ff_tilt_wind_estimator_reset(self._handle)

    def update(self, obs: np.ndarray) -> np.ndarray:
        arr = np.ascontiguousarray(obs, dtype=np.float32)
        self._lib.ff_tilt_wind_estimator_update_obs(self._handle, arr.ctypes.data_as(_flt), len(arr),
                                                    self._out.ctypes.data_as(_dbl))
        return self._out.copy()

    def __del__(self):
        if getattr(self, "_handle", None):
            self._lib.ff_tilt_wind_estimator_destroy(self._handle)
            self._handle = None


class NativeWindConsistencyMonitor:
    """The C++ wind consistency monitor (including M30 continuous unlatching)."""

    def __init__(
        self,
        threshold: float = 0.15,
        trip_steps: int = 5,
        warmup_steps: int = 10,
        latch: bool = True,
        fallback: str = "blank",
        isolate_margin: float = 0.10,
        isolate_max_err: float = 0.15,
        isolate_steps: int = 5,
        isolate_warmup: int = 50,
        isolate_unlatch_err: float | None = None,
        isolate_unlatch_steps: int = 15,
    ):
        self._lib = _load()
        unlatch = 0.0 if isolate_unlatch_err is None else float(isolate_unlatch_err)
        self._handle = self._lib.ff_wind_monitor_create(
            threshold, trip_steps, warmup_steps, int(latch), _FALLBACK_TO_INT[fallback],
            isolate_margin, isolate_max_err, isolate_steps, isolate_warmup, unlatch, isolate_unlatch_steps,
        )
        self._out = np.zeros(3, dtype=np.float64)

    def reset(self) -> None:
        self._lib.ff_wind_monitor_reset(self._handle)

    def check(self, primary, reference, arbiter=None) -> np.ndarray:
        p = np.ascontiguousarray(primary, dtype=np.float64)
        r = np.ascontiguousarray(reference, dtype=np.float64)
        if arbiter is None:
            a_ptr = ctypes.cast(0, _dbl)
        else:
            a = np.ascontiguousarray(arbiter, dtype=np.float64)
            a_ptr = a.ctypes.data_as(_dbl)
        self._lib.ff_wind_monitor_check(self._handle, p.ctypes.data_as(_dbl), r.ctypes.data_as(_dbl),
                                        a_ptr, self._out.ctypes.data_as(_dbl))
        return self._out.copy()

    @property
    def tripped(self) -> bool:
        return bool(self._lib.ff_wind_monitor_tripped(self._handle))

    @property
    def trip_step(self) -> int | None:
        v = int(self._lib.ff_wind_monitor_trip_step(self._handle))
        return None if v == 0 else v

    @property
    def isolated(self) -> str | None:
        return _INT_TO_ISOLATED[int(self._lib.ff_wind_monitor_isolated(self._handle))]

    @property
    def isolate_step(self) -> int | None:
        v = int(self._lib.ff_wind_monitor_isolate_step(self._handle))
        return None if v == 0 else v

    @property
    def ever_isolated(self) -> str | None:
        return _INT_TO_ISOLATED[int(self._lib.ff_wind_monitor_ever_isolated(self._handle))]

    @property
    def unlatch_count(self) -> int:
        return int(self._lib.ff_wind_monitor_unlatch_count(self._handle))

    def __del__(self):
        if getattr(self, "_handle", None):
            self._lib.ff_wind_monitor_destroy(self._handle)
            self._handle = None


class NativeRangeMemoryFilter:
    """The C++ ego-centric range memory filter."""

    def __init__(
        self,
        ttl: float = 1.0,
        half_width_deg: float = 2.5,
        min_store_range: float = 0.35,
        max_store_range: float = 3.95,
        min_project_range: float = 0.15,
        z_band: float = 0.50,
        control_step: float = 0.02,
        only_fill_clear: bool = True,
    ):
        self._lib = _load()
        self._handle = self._lib.ff_range_memory_create(
            ttl, half_width_deg, min_store_range, max_store_range, min_project_range,
            z_band, control_step, int(only_fill_clear),
        )

    def reset(self) -> None:
        self._lib.ff_range_memory_reset(self._handle)

    def update(self, rot, vel_body, ranges_norm) -> np.ndarray:
        r_arr = np.ascontiguousarray(ranges_norm, dtype=np.float64)
        out = np.zeros_like(r_arr)
        self._lib.ff_range_memory_update(
            self._handle, _d(rot), _d(vel_body), r_arr.ctypes.data_as(_dbl), len(r_arr),
            out.ctypes.data_as(_dbl),
        )
        return out

    def __del__(self):
        if getattr(self, "_handle", None):
            self._lib.ff_range_memory_destroy(self._handle)
            self._handle = None


class NativeUnifiedObsBuilder:
    """The C++ 96-float unified observation builder."""

    def __init__(self):
        self._lib = _load()
        self._handle = self._lib.ff_unified_obs_create()
        self._out = np.zeros(96, dtype=np.float32)

    def reset(self) -> None:
        self._lib.ff_unified_obs_reset(self._handle)

    def record_action(self, action) -> None:
        self._lib.ff_unified_obs_record_action(self._handle, _d(action))

    def build(self, vel_body, rot, omega, pos, goal, ranges_norm, wind_shown) -> np.ndarray:
        r_arr = np.ascontiguousarray(ranges_norm, dtype=np.float64)
        self._lib.ff_unified_obs_build(
            self._handle, _d(vel_body), _d(rot), _d(omega), _d(pos), _d(goal),
            r_arr.ctypes.data_as(_dbl), len(r_arr), _d(wind_shown), self._out.ctypes.data_as(_flt),
        )
        return self._out.copy()

    def __del__(self):
        if getattr(self, "_handle", None):
            self._lib.ff_unified_obs_destroy(self._handle)
            self._handle = None


def cascaded_control(pos, vel, rot, omega, target_pos, target_yaw: float = 0.0) -> np.ndarray:
    out = np.zeros(4)
    _load().ff_cascaded_control(_d(pos), _d(vel), _d(rot), _d(omega), _d(target_pos), target_yaw,
                                out.ctypes.data_as(_dbl))
    return out


def rate_control(thrust: float, rate_cmd, omega) -> np.ndarray:
    out = np.zeros(4)
    _load().ff_rate_control(thrust, _d(rate_cmd), _d(omega), out.ctypes.data_as(_dbl))
    return out
