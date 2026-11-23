"""Fly the C++ flight code inside the Python simulator (software-in-the-loop).

The C++ library in cpp/ holds ports of the classical pilot, the controllers and the
policy network. This module loads it through ctypes so the same MuJoCo episodes can be
flown by either implementation and compared step for step.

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
    return lib


def _d(array) -> ctypes.POINTER(ctypes.c_double):
    return np.ascontiguousarray(array, dtype=np.float64).ctypes.data_as(_dbl)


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


def cascaded_control(pos, vel, rot, omega, target_pos, target_yaw: float = 0.0) -> np.ndarray:
    out = np.zeros(4)
    _load().ff_cascaded_control(_d(pos), _d(vel), _d(rot), _d(omega), _d(target_pos), target_yaw,
                                out.ctypes.data_as(_dbl))
    return out


def rate_control(thrust: float, rate_cmd, omega) -> np.ndarray:
    out = np.zeros(4)
    _load().ff_rate_control(thrust, _d(rate_cmd), _d(omega), out.ctypes.data_as(_dbl))
    return out
