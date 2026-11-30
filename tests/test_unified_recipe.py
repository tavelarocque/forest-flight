"""Tests for milestone 25 unified recipe (--drag in train.py and unified_recipe.py)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import checkpoints as m10  # noqa: E402
import unified_recipe as m25  # noqa: E402


def test_train_cli_accepts_drag_and_logs(tmp_path):
    out = tmp_path / "run"
    proc = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "train.py"),
            "--density", "0.0", "0.1",
            "--steps", "16384",
            "--envs", "2",
            "--seed", "5000",
            "--drag", "0.25",
            "--velocity-history", "8",
            "--show-wind",
            "--wind-source", "truth",
            "--wind-blank", "0.2",
            "--lr-schedule", "linear",
            "--single-process",
            "--out", str(out),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "linear drag in training: 0.25 s^-1" in proc.stdout
    assert "learning rate: 0.0003 (linear)" in proc.stdout
    assert (out / "policy.zip").exists()


def test_unified_recipe_analysis_on_synthetic_rows(tmp_path):
    res = tmp_path / "results"
    res.mkdir()
    seeds = [15000, 15100]
    bases = {
        m25.HISTORY: [("h0", ""), ("h1", "")],
        m25.BOTH_EST: [("be0", ""), ("be1", "")],
        m25.BOTH_TRUTH: [("bt0", ""), ("bt1", "")],
    }

    def row(group, pilot, cell, rate, trip=None):
        n = 10
        succ = [1] * int(round(rate * n)) + [0] * (n - int(round(rate * n)))
        return {
            "pilot": pilot,
            "group": group,
            "cell": cell,
            "episodes": n,
            "first_seed": 30_000_000,
            "success": succ,
            "crashed": [1 - x for x in succ],
            "out_of_bounds": [0] * n,
            "timed_out": [0] * n,
            "trip_rate": trip,
            "mean_trip_step": 15.0 if trip else None,
        }

    rows = []
    for s in seeds:
        for k in (1, 2):
            p = m10.name(s, k)
            rows.append(row(m25.UNIFIED, p, m25.V_DENSE, 0.7 if k == 1 else 0.9))
            rows.append(row(m25.UNIFIED, p, m25.V_LEFT, 1.0))
            rows.append(row(m25.UNIFIED, p, m25.V_RIGHT, 1.0))
        p_last = m10.name(s, 2)
        for c, r, t in (
            (m25.T_CALM, 0.9, None),
            (m25.T_W10, 0.9, None),
            (m25.T_W20, 0.8, None),
            (m25.T_BLANK, 0.5, None),
            (m25.T_FLIP_MON, 0.5, 1.0),
            (m25.T_LAG110, 0.8, None),
            (m25.T_SPARSE, 1.0, None),
            (m25.T_BLOCKED, 1.0, None),
        ):
            rows.append(row(m25.UNIFIED, p_last, c, r, t))
    for g, rates in (
        (m25.BOTH_EST, {m25.T_CALM: 0.8, m25.T_W10: 0.7, m25.T_W20: 0.6, m25.T_BLANK: 0.5, m25.T_FLIP_MON: 0.4, m25.T_LAG110: 0.7, m25.T_SPARSE: 1.0, m25.T_BLOCKED: 1.0}),
        (m25.BOTH_TRUTH, {m25.T_CALM: 0.8, m25.T_W10: 0.8, m25.T_W20: 0.7, m25.T_BLANK: 0.5, m25.T_FLIP_MON: 0.4, m25.T_LAG110: 0.7, m25.T_SPARSE: 1.0, m25.T_BLOCKED: 1.0}),
        (m25.HISTORY, {m25.T_CALM: 0.8, m25.T_W10: 0.7, m25.T_W20: 0.5, m25.T_LAG110: 0.7, m25.T_SPARSE: 1.0}),
    ):
        for p, _ in bases[g]:
            for c, r in rates.items():
                rows.append(row(g, p, c, r, 1.0 if c == m25.T_FLIP_MON else None))

    (res / "results.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")

    class Args:
        pass

    args = Args()
    args.seeds = seeds
    args.snapshots = 2
    m25.analyze(args, {"results": res}, bases)
    summary = (res / "summary.md").read_text()
    assert "U1:" in summary and "U8:" in summary
    assert "The unified recipe is the new best usable policy without needing checkpoint selection (U1, U2, U5 and U7): yes." in summary
    assert "The unified recipe preserves blank-input fallback and monitor compatibility (U6 and U8): yes." in summary
