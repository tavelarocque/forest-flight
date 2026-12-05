"""Milestone 34: score the PX4 run against docs/prereg_m34.md (with Amendments 1 to 3).

Reads results/m34_px4/flights.jsonl (PX4 software-in-the-loop, Gazebo) and
results/m34_px4/mujoco_baseline.jsonl (the paired MuJoCo flights) and writes
results/m34_px4/summary.md. For each pilot, density and seed the one record that is not a
harness_error is scored (Amendment 3). --check rebuilds the summary and compares it with the
saved one byte for byte. --figure also draws docs/figures/m34_px4.png.

    .venv/bin/python scripts/px4_score.py
    .venv/bin/python scripts/px4_score.py --check
    .venv/bin/python scripts/px4_score.py --figure
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results" / "m34_px4"
FIGURE = ROOT / "docs" / "figures" / "m34_px4.png"
PILOTS = ("gap", "learned")
NAMES = {"gap": "Gap pilot (classical)", "learned": "Learned stack"}
DENSITIES = (0.0, 0.15, 0.3)
SEEDS = {0.0: range(39_200_000, 39_200_020), 0.15: range(39_000_000, 39_000_050),
         0.3: range(39_100_000, 39_100_050)}
OUTCOMES = ("success", "crashed", "out_of_bounds", "timeout")


def dlabel(d: float) -> str:
    return "empty field" if d == 0 else f"density {d:.2f}"


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, centre - half), min(1.0, centre + half))


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p value on the discordant pairs b and c."""
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(0, min(b, c) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def load():
    px4, errors = {}, []
    for line in (RESULTS / "flights.jsonl").read_text().splitlines():
        r = json.loads(line)
        key = (r["pilot"], round(r["density"], 2), r["seed"])
        if r["outcome"] == "harness_error":
            errors.append(r)
            continue
        if key in px4:
            raise SystemExit(f"two scored records for {key}")
        px4[key] = r
    mj = {}
    for line in (RESULTS / "mujoco_baseline.jsonl").read_text().splitlines():
        r = json.loads(line)
        if r["pilot"] in PILOTS:
            mj[(r["pilot"], round(r["density"], 2), r["seed"])] = r
    return px4, errors, mj


def build() -> tuple[str, dict]:
    px4, errors, mj = load()
    out: list[str] = []
    w = out.append
    stats: dict = {}

    missing = [(p, d, s) for p in PILOTS for d in DENSITIES for s in SEEDS[d] if (p, d, s) not in px4]
    extra = [k for k in px4 if k[2] not in SEEDS.get(k[1], ())]
    w("# Milestone 34 summary: forest-flight in PX4 software-in-the-loop")
    w("")
    w("Built by `scripts/px4_score.py` from `results/m34_px4/flights.jsonl` and "
      "`results/m34_px4/mujoco_baseline.jsonl`. PX4 v1.18.0 SITL with Gazebo Harmonic, x500 airframe "
      "with the lidar over the body centre, Froude scaling s = 5, calm air, MacBook Pro (Apple M5 Pro, 48 GB).")
    w("")
    w("## Completeness")
    w("")
    w(f"- Scored PX4 flights: {len(px4)} of {sum(len(SEEDS[d]) for d in DENSITIES) * len(PILOTS)}")
    w(f"- Missing seeds: {len(missing)}")
    w(f"- Records outside the scored seeds: {len(extra)}")
    w(f"- Harness errors (pilot never took control, re-flown under Amendment 3): {len(errors)}")
    for r in sorted(errors, key=lambda r: (r['pilot'], r['density'], r['seed'])):
        w(f"  - {r['pilot']}, {dlabel(round(r['density'], 2))}, seed {r['seed']}: {r['error']}")
    w("")

    rate = {}
    w("## Success")
    w("")
    w("| Pilot | Condition | MuJoCo | PX4 | PX4 95% interval | PX4 minus MuJoCo |")
    w("|---|---|---|---|---|---|")
    for p in PILOTS:
        for d in DENSITIES:
            seeds = SEEDS[d]
            k_px = sum(px4[(p, d, s)]["outcome"] == "success" for s in seeds if (p, d, s) in px4)
            n_px = sum((p, d, s) in px4 for s in seeds)
            k_mj = sum(mj[(p, d, s)]["outcome"] == "success" for s in seeds)
            n_mj = len(seeds)
            lo, hi = wilson(k_px, n_px)
            rate[(p, d, "px4")] = k_px / n_px
            rate[(p, d, "mj")] = k_mj / n_mj
            rate[(p, d, "n_px")] = n_px
            rate[(p, d, "k_px")] = k_px
            diff = 100 * (k_px / n_px - k_mj / n_mj)
            w(f"| {NAMES[p]} | {dlabel(d)} | {k_mj}/{n_mj} ({100 * k_mj / n_mj:.0f}%) | "
              f"{k_px}/{n_px} ({100 * k_px / n_px:.0f}%) | {100 * lo:.0f} to {100 * hi:.0f}% | {diff:+.0f} pts |")
    w("")

    w("## Paired by forest: PX4 against MuJoCo")
    w("")
    w("| Pilot | Condition | Both succeed | PX4 only | MuJoCo only | Both fail | Exact McNemar p |")
    w("|---|---|---|---|---|---|---|")
    for p in PILOTS:
        for d in (0.15, 0.3):
            cells = collections.Counter()
            for s in SEEDS[d]:
                a = px4[(p, d, s)]["outcome"] == "success"
                b = mj[(p, d, s)]["outcome"] == "success"
                cells[(a, b)] += 1
            w(f"| {NAMES[p]} | {dlabel(d)} | {cells[(True, True)]} | {cells[(True, False)]} | "
              f"{cells[(False, True)]} | {cells[(False, False)]} | "
              f"{mcnemar_exact(cells[(True, False)], cells[(False, True)]):.2f} |")
    w("")

    w("## Paired by forest in PX4: learned against gap")
    w("")
    w("| Condition | Both succeed | Learned only | Gap only | Both fail | Exact McNemar p |")
    w("|---|---|---|---|---|---|")
    for d in (0.15, 0.3):
        cells = collections.Counter()
        for s in SEEDS[d]:
            cells[(px4[("learned", d, s)]["outcome"] == "success", px4[("gap", d, s)]["outcome"] == "success")] += 1
        w(f"| {dlabel(d)} | {cells[(True, True)]} | {cells[(True, False)]} | {cells[(False, True)]} | "
          f"{cells[(False, False)]} | {mcnemar_exact(cells[(True, False)], cells[(False, True)]):.2f} |")
    w("")

    w("## How PX4 flights ended")
    w("")
    w("| Pilot | Condition | " + " | ".join(OUTCOMES) + " |")
    w("|---|---|" + "---|" * len(OUTCOMES))
    fails = {p: collections.Counter() for p in PILOTS}
    for p in PILOTS:
        for d in DENSITIES:
            c = collections.Counter(px4[(p, d, s)]["outcome"] for s in SEEDS[d])
            for o in OUTCOMES[1:]:
                fails[p][o] += c[o]
            w(f"| {NAMES[p]} | {dlabel(d)} | " + " | ".join(str(c[o]) for o in OUTCOMES) + " |")
    w("")
    w("Failed forests, by seed:")
    w("")
    for p in PILOTS:
        for d in (0.15, 0.3):
            bad = [f"{s} ({px4[(p, d, s)]['outcome']}, MuJoCo {mj[(p, d, s)]['outcome']})"
                   for s in SEEDS[d] if px4[(p, d, s)]["outcome"] != "success"]
            w(f"- {NAMES[p]}, {dlabel(d)}: " + ("; ".join(bad) if bad else "none"))
    w("")

    flights = list(px4.values())
    rtf = [r["real_time_factor"] for r in flights]
    take = [r["takeoff_s"] for r in flights]
    wall = sum(r["wall_s"] for r in flights)
    succ_t = {p: statistics.median(r["model_time_s"] for r in flights if r["pilot"] == p and r["outcome"] == "success")
              for p in PILOTS}
    clear = {p: [r["min_clearance"] for r in flights if r["pilot"] == p and r["outcome"] == "success"
                 and r.get("min_clearance") is not None] for p in PILOTS}
    hover = sorted({round(r["hover_thrust"], 4) for r in flights})
    w("## Timing and flight")
    w("")
    w(f"- Real-time factor over the {len(rtf)} scored flights: min {min(rtf):.4f}, median "
      f"{statistics.median(rtf):.4f}, max {max(rtf):.4f}")
    w(f"- Takeoff and settle before the pilot took control: median {statistics.median(take):.1f} s, "
      f"max {max(take):.1f} s (PX4 time)")
    w(f"- Wall time in the pilot loop, all scored flights: {wall / 60:.1f} min")
    w(f"- Hover thrust read from PX4 (MPC_THR_HOVER): {', '.join(f'{h:.4f}' for h in hover)}")
    for p in PILOTS:
        w(f"- {NAMES[p]}: median model time to the goal on successful flights {succ_t[p]:.2f} s; "
          f"median minimum clearance on successful forest flights {statistics.median(clear[p]):.3f} m (model units)")
    w("")

    lf = fails["learned"]
    n_lf = sum(lf.values())
    checks = {
        "P1": (all(rate[(p, 0.0, "k_px")] >= 19 for p in PILOTS),
               "empty field: " + ", ".join(f"{NAMES[p]} {rate[(p, 0.0, 'k_px')]}/20" for p in PILOTS)),
        "P2": (rate[("gap", 0.15, "px4")] >= 0.90, f"gap at 0.15: {100 * rate[('gap', 0.15, 'px4')]:.0f}%"),
        "P3": (all(abs(rate[("gap", d, "px4")] - rate[("gap", d, "mj")]) <= 0.10 + 1e-9 for d in (0.15, 0.3)),
               "gap PX4 minus MuJoCo: " + ", ".join(
                   f"{dlabel(d)} {100 * (rate[('gap', d, 'px4')] - rate[('gap', d, 'mj')]):+.0f} pts" for d in (0.15, 0.3))),
        "P4": (rate[("learned", 0.15, "px4")] >= 0.60, f"learned at 0.15: {100 * rate[('learned', 0.15, 'px4')]:.0f}%"),
        "P5": (rate[("learned", 0.15, "mj")] - rate[("learned", 0.15, "px4")] > 0.10 + 1e-9,
               f"learned MuJoCo minus PX4 at 0.15: {100 * (rate[('learned', 0.15, 'mj')] - rate[('learned', 0.15, 'px4')]):.0f} pts"),
        "P6": (all(rate[("learned", d, "px4")] < rate[("gap", d, "px4")] for d in (0.15, 0.3)),
               "learned against gap in PX4: " + ", ".join(
                   f"{dlabel(d)} {100 * rate[('learned', d, 'px4')]:.0f}% against {100 * rate[('gap', d, 'px4')]:.0f}%"
                   for d in (0.15, 0.3))),
        "P7": (n_lf > 0 and lf["crashed"] > n_lf / 2,
               f"learned failures: {lf['crashed']} tree collisions, {lf['out_of_bounds']} out of bounds, "
               f"{lf['timeout']} timeouts, of {n_lf}"),
        "P8": (min(rtf) >= 0.9, f"lowest real-time factor {min(rtf):.4f}"),
    }
    w("## Scorecard")
    w("")
    w("| ID | Result | Evidence |")
    w("|---|---|---|")
    for pid, (ok, ev) in checks.items():
        w(f"| {pid} | {'PASS' if ok else 'FAIL'} | {ev} |")
    held = sum(ok for ok, _ in checks.values())
    w("")
    w(f"{held} of {len(checks)} predictions held.")
    w("")
    stats.update(rate=rate, checks=checks, missing=missing, errors=errors)
    return "\n".join(out), stats


def figure(px4_rate: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 3.6))
    labels, x = [], 0.0
    colours = {"mj": "#9aa5b1", "px4": "#0f5e9c"}
    for d in (0.15, 0.3):
        for p in PILOTS:
            for j, sim in enumerate(("mj", "px4")):
                r = px4_rate[(p, d, sim)]
                n = 50
                lo, hi = wilson(round(r * n), n)
                ax.bar(x + 0.38 * j, 100 * r, width=0.36, color=colours[sim],
                       label={"mj": "MuJoCo", "px4": "PX4 SITL"}[sim] if (x == 0) else None)
                ax.errorbar(x + 0.38 * j, 100 * r, yerr=[[100 * (r - lo)], [100 * (hi - r)]], color="#1b1f24",
                            capsize=3, lw=1)
            labels.append((x + 0.19, f"{'Gap' if p == 'gap' else 'Learned'}\n{dlabel(d)}"))
            x += 1.0
        x += 0.4
    ax.set_xticks([l[0] for l in labels], [l[1] for l in labels], fontsize=8)
    ax.set_ylim(50, 102)
    ax.set_ylabel("Success, % of 50 forests")
    ax.legend(frameon=False, fontsize=8, loc="lower left")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title("Same forests, MuJoCo against PX4 software-in-the-loop (95% Wilson intervals)", fontsize=9)
    fig.tight_layout()
    FIGURE.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURE, dpi=200)
    print(f"saved {FIGURE}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="rebuild and compare with the saved summary")
    parser.add_argument("--figure", action="store_true", help="also draw docs/figures/m34_px4.png")
    args = parser.parse_args()
    text, stats = build()
    target = RESULTS / "summary.md"
    if args.check:
        same = target.read_bytes() == text.encode()
        print("summary rebuild: " + ("identical, byte for byte" if same else "DIFFERS"))
        raise SystemExit(0 if same else 1)
    target.write_text(text)
    print(f"saved {target}")
    if args.figure:
        figure(stats["rate"])


if __name__ == "__main__":
    main()
