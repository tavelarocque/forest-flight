"""Follow-up check on the M7 disagreement result. Exploratory, written after the results.

The pre-registered measure was the members' disagreement averaged over a whole flight,
and it separated failed flights from successful ones almost perfectly. That measure has
a flaw: a failed flight ends at the crash, so its average includes the last moments
before impact and none of the open air near the goal. This script asks the question
that matters for a warning signal: does disagreement tell you anything before the end?

It re-flies the mean ensemble on the same forests (the flights are deterministic, which
is checked), keeps disagreement at every step, and scores it over fixed windows.

    python scripts/assurance_posthoc.py
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from assurance import FRESH_FORESTS, POLICIES, RESULTS, SEEDS, load_results  # noqa: E402
from census import CONDITIONS  # noqa: E402
from forest_flight.stats import auc  # noqa: E402

TRACES = RESULTS / "traces.json"
HZ = 50


def fly_traces(condition: str, episodes: int = 200) -> dict:
    from forest_flight.assurance import Ensemble, load_fast_policy
    from forest_flight.env import ForestFlightEnv

    env = ForestFlightEnv(**CONDITIONS[condition])
    policy = Ensemble([load_fast_policy(POLICIES / f"seed_{k}.zip") for k in SEEDS], mode="mean")
    success, traces = [], []
    for k in range(episodes):
        obs, _ = env.reset(seed=FRESH_FORESTS + k, options={"forest_seed": FRESH_FORESTS + k})
        trace = []
        while True:
            obs, _, terminated, truncated, info = env.step(policy(obs))
            trace.append(round(float(policy.disagreement), 5))
            if terminated or truncated:
                break
        success.append(int(info["is_success"]))
        traces.append(trace)
    return {"condition": condition, "success": success, "traces": traces}


def main() -> None:
    if not TRACES.exists():
        with ProcessPoolExecutor(max_workers=2) as pool:
            cells = list(pool.map(fly_traces, list(CONDITIONS)))
        TRACES.write_text(json.dumps(cells))
    cells = json.loads(TRACES.read_text())
    registered = load_results()

    lines = ["# Disagreement as a warning signal: follow-up check", "",
             "Exploratory, run after the pre-registered results. Not a pre-registered test.", "",
             "AUC is the chance that a failed flight has higher disagreement than a successful one "
             "(0.5 is a coin, 1.0 is perfect). 'First N seconds' uses only flights that lasted longer "
             "than N seconds, and the same N seconds of each.", "",
             "| Condition | Same flights as registered run | Whole flight | First 1 s | First 2 s | "
             "Whole flight minus last 1 s | Failures used (first 1 s, first 2 s) |",
             "|---|---|---|---|---|---|---|"]
    profile = ["", "## Where the disagreement sits in a failed flight", "",
               "Mean disagreement of the mean ensemble at each stage.", "",
               "| Condition | Successful flights, whole | Failed flights, up to 1 s before the end | "
               "Failed flights, last 1 s | Failed flights, last 0.2 s |", "|---|---|---|---|---|"]
    for cell in cells:
        cond = cell["condition"]
        ok = np.array(cell["success"], dtype=bool)
        traces = [np.array(t) for t in cell["traces"]]
        same = "yes" if cell["success"] == registered[("ensemble_mean", cond)]["success"] else "NO"

        def window_auc(n_steps):
            keep = np.array([len(t) > n_steps for t in traces])
            score = np.array([t[:n_steps].mean() for t, k in zip(traces, keep) if k])
            return auc(score, ~ok[keep]), int((~ok[keep]).sum())

        whole = auc([t.mean() for t in traces], ~ok)
        a1, n1 = window_auc(HZ)
        a2, n2 = window_auc(2 * HZ)
        keep = np.array([len(t) > HZ + 5 for t in traces])
        trimmed = auc([t[:-HZ].mean() for t, k in zip(traces, keep) if k], ~ok[keep])
        lines.append(f"| {cond} | {same} | {whole:.2f} | {a1:.2f} | {a2:.2f} | {trimmed:.2f} | {n1}, {n2} |")

        failed = [t for t, s in zip(traces, ok) if not s and len(t) > HZ + 5]
        if failed:
            profile.append(f"| {cond} | {np.mean([t.mean() for t, s in zip(traces, ok) if s]):.3f} | "
                           f"{np.mean([t[:-HZ].mean() for t in failed]):.3f} | "
                           f"{np.mean([t[-HZ:].mean() for t in failed]):.3f} | "
                           f"{np.mean([t[-10:].mean() for t in failed]):.3f} |")
    text = "\n".join(lines + profile) + "\n"
    (RESULTS / "posthoc.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
