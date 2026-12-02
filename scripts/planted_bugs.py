"""Check that the differential tests catch real bugs.

    python scripts/planted_bugs.py

For each planted bug this copies cpp/ to a temporary folder, breaks one line, rebuilds,
and runs tests/test_native.py against the broken library. A bug counts as caught when
the tests fail. A test suite that passes on broken code is not testing that code.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# (description, file, original text, broken text)
BUGS = [
    ("mixer: pitch row has the wrong sign", "src/controller.cpp",
     "m[8 + i] = -x[i];", "m[8 + i] = x[i];"),
    ("attitude error: wrong matrix element", "src/controller.cpp",
     "0.5 * (a[2] - b[2])", "0.5 * (a[6] - b[6])"),
    ("rate loop: error has the wrong sign", "src/controller.cpp",
     "hadamard(k_, rate_cmd - omega)", "hadamard(k_, rate_cmd + omega)"),
    ("angle wrap: negative angles not lifted", "include/forest_flight/math.hpp",
     "if (m < 0.0) m += 2.0 * kPi;", ""),
    ("planner: ground returns treated as obstacles", "src/gap_pilot.cpp",
     "if (!(r < ground - 0.15)) continue;", ""),
    ("planner: heading hysteresis weight changed", "src/gap_pilot.cpp",
     "0.3 * std::fabs(wrap_angle(heading - previous))", "0.2 * std::fabs(wrap_angle(heading - previous))"),
    ("planner: plans one step late", "include/forest_flight/gap_pilot.hpp",
     "count_ % config_.plan_every == 0", "count_ % config_.plan_every == 1"),
    ("policy: hidden layers lose their tanh", "src/policy.cpp",
     "out[r] = hidden ? std::tanh(sum) : sum;", "out[r] = sum;"),
    ("wind estimator: Rodrigues rotation sign flipped", "src/estimator.cpp",
     "const Vec3 neg_turned = -1.0 * turned;", "const Vec3 neg_turned = turned;"),
    ("accel estimator: modelled thrust sign flipped", "src/estimator.cpp",
     "const Vec3 push = specific_force - Vec3{0.0, 0.0, thrust / params_.mass};",
     "const Vec3 push = specific_force + Vec3{0.0, 0.0, thrust / params_.mass};"),
    ("tilt estimator: thrust reaction sign flipped", "src/estimator.cpp",
     "Vec3 raw = {0.0, 0.0, -(thrust / weight_)};",
     "Vec3 raw = {0.0, 0.0, (thrust / weight_)};"),
    ("monitor: M30 unlatching disabled", "src/estimator.cpp",
     "if (unlatch_above_ >= cfg_.isolate_unlatch_steps) {",
     "if (unlatch_above_ >= cfg_.isolate_unlatch_steps + 1000) {"),
    ("range memory: blocked-beam min_store_range guard dropped", "src/estimator.cpp",
     "if (r >= min_store_range_ && r <= max_store_range_) {",
     "if (r <= max_store_range_) {"),
    ("unified obs: down vector sign flipped", "src/estimator.cpp",
     "const Vec3 down = {-rot[6], -rot[7], -rot[8]};",
     "const Vec3 down = {rot[6], rot[7], rot[8]};"),
]


def main() -> None:
    caught = 0
    for description, rel, original, broken in BUGS:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "cpp"
            shutil.copytree(ROOT / "cpp", work, ignore=shutil.ignore_patterns("build"))
            source = work / rel
            text = source.read_text()
            assert text.count(original) == 1, f"cannot plant: {description}"
            source.write_text(text.replace(original, broken))
            build = work / "build"
            subprocess.run(["cmake", "-S", str(work), "-B", str(build)], check=True, capture_output=True)
            subprocess.run(["cmake", "--build", str(build), "--target", "forest_flight"], check=True,
                           capture_output=True)
            lib = next(build.glob("libforest_flight.*"))
            env = dict(os.environ, FOREST_FLIGHT_NATIVE_LIB=str(lib))
            result = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "tests/test_native.py"],
                                    cwd=ROOT, env=env, capture_output=True, text=True)
            is_caught = result.returncode != 0
            caught += is_caught
            print(f"{'caught' if is_caught else 'MISSED'}  {description}", flush=True)
    print(f"\n{caught} of {len(BUGS)} planted bugs caught")
    sys.exit(0 if caught == len(BUGS) else 1)


if __name__ == "__main__":
    main()
