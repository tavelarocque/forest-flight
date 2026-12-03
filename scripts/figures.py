"""Regenerate the figures used by the walkthroughs in docs/.

    python scripts/figures.py

Everything is drawn from the simulator, the saved policies, or the saved logs in
policies/, so the figures cannot drift from the numbers they illustrate.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from forest_flight import CascadedController, QuadParams, QuadSim, generate_forest

ROOT = Path(__file__).resolve().parent.parent
FIG = ROOT / "docs" / "figures"
BLUE, RED, ORANGE, GREEN, BROWN = "#1f77b4", "#d62728", "#ff7f0e", "#2ca02c", "#5c4026"


def step_response() -> None:
    """Hover, then a 1 m step forward: the controller's signature."""
    sim = QuadSim()
    ctrl = CascadedController(sim.params)
    t, x, z, tilt = [], [], [], []
    for k in range(int(4.0 / sim.params.timestep)):
        target = np.array([0.0, 0.0, 1.0]) if sim.time < 0.5 else np.array([1.0, 0.0, 1.0])
        sim.step(ctrl(sim.pos, sim.vel, sim.rot, sim.omega, target))
        t.append(sim.time)
        x.append(sim.pos[0])
        z.append(sim.pos[2])
        tilt.append(math.degrees(math.acos(min(1.0, sim.rot[2, 2]))))
    fig, (a, b) = plt.subplots(2, 1, figsize=(8, 3.7), sharex=True)
    a.plot(t, x, color=BLUE, label="x position")
    a.plot(t, z, color=GREEN, label="altitude")
    a.step([0, 0.5, 4], [0, 1, 1], where="post", color="grey", ls="--", lw=1, label="x target")
    a.set_ylabel("metres")
    a.legend(loc="center right", fontsize=8)
    b.plot(t, tilt, color=RED)
    b.set_ylabel("tilt (degrees)")
    b.set_xlabel("time (s)")
    fig.tight_layout()
    fig.savefig(FIG / "m1_step.png", dpi=150)
    plt.close(fig)


def blind_route() -> None:
    """The milestone 1 demo: a fixed route flown with no sensing."""
    route = [(0.0, 0.0, 1.0), (2.2, 0.9, 1.2), (4.6, -1.1, 1.2), (6.8, 1.6, 1.4), (9.0, 0.0, 1.0)]
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))
    for ax, seed in zip(axes, (0, 1)):
        trees = generate_forest(seed=seed, x_range=(1.0, 8.0), keep_clear=[(*w[:2], 0.6) for w in route])
        sim = QuadSim(trees=trees)
        ctrl = CascadedController(sim.params)
        path, crashed = [sim.pos], False
        for target in route:
            for _ in range(int(3.5 / sim.params.timestep)):
                sim.step(ctrl(sim.pos, sim.vel, sim.rot, sim.omega, np.asarray(target)))
                path.append(sim.pos)
                if sim.collided:
                    crashed = True
                    break
            if crashed:
                break
        path = np.array(path)
        for tr in trees:
            ax.add_patch(plt.Circle((tr.x, tr.y), tr.radius, color=BROWN))
        ax.plot(path[:, 0], path[:, 1], color=BLUE, lw=1.8)
        ax.scatter(*np.array(route)[:, :2].T, color=RED, zorder=3, s=22)
        if crashed:
            ax.scatter(*path[-1, :2], marker="x", s=110, color=RED, zorder=4)
        ax.set_aspect("equal")
        ax.set_xlim(-0.5, 9.8)
        ax.set_ylim(-4.2, 4.2)
        ax.set_title(f"forest seed {seed}: " + ("crash" if crashed else "route completed"), fontsize=10)
    fig.tight_layout()
    fig.savefig(FIG / "m1_route.png", dpi=150)
    plt.close(fig)


def beam_geometry() -> None:
    """Why a ring of 8 beams cannot see a thin trunk, and why the fan can."""
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.9))
    trunk = (1.4, 0.2, 0.08)
    layouts = (
        ("ring of 8 beams, 45 degrees apart", tuple(range(0, 360, 45))),
        ("fan of 21 beams, 6 degrees apart, plus 5 side and rear", QuadParams().beam_angles),
    )
    for ax, (title, angles) in zip(axes, layouts):
        for a in angles:
            th = math.radians(a)
            d = np.array([math.cos(th), math.sin(th)])
            # ray against the trunk circle
            c = np.array(trunk[:2])
            b = d @ c
            disc = b * b - (c @ c - trunk[2] ** 2)
            hit = disc >= 0 and b - math.sqrt(disc) > 0
            length = b - math.sqrt(disc) if hit else 2.6
            ax.plot([0, d[0] * length], [0, d[1] * length], color=RED if hit else "#9aa7b4", lw=1.6 if hit else 0.8)
        ax.add_patch(plt.Circle(trunk[:2], trunk[2], color=BROWN, zorder=3))
        ax.add_patch(plt.Circle((0, 0), 0.065, color="black", zorder=4))
        ax.annotate("16 cm trunk", (trunk[0], trunk[1] + 0.1), ha="center", fontsize=9)
        ax.set_xlim(-0.6, 2.4)
        ax.set_ylim(-1.2, 1.2)
        ax.set_aspect("equal")
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("metres ahead of the vehicle")
    fig.tight_layout()
    fig.savefig(FIG / "m2_beams.png", dpi=150)
    plt.close(fig)


def training_curves() -> None:
    fig, ax = plt.subplots(figsize=(8, 2.9))
    for name, color in (("forest_v1", BLUE), ("forest_v2", ORANGE)):
        steps, rate = [], []
        for line in (ROOT / "policies" / f"{name}.train.log").read_text().splitlines():
            m = re.match(r"\s*([\d,]+) steps .* success\s+([\d.]+)%", line)
            if m:
                steps.append(int(m.group(1).replace(",", "")) / 1e6)
                rate.append(float(m.group(2)))
        ax.plot(steps, rate, color=color, label=f"{name} (seed {name[-1] == '2' and 1 or 0})")
    ax.set_xlabel("training steps (millions)")
    ax.set_ylabel("success in training (%)")
    ax.set_ylim(0, 102)
    ax.legend(loc="lower right", fontsize=9)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m2_training.png", dpi=150)
    plt.close(fig)


def parse_eval(path: Path) -> dict[str, dict[float, float]]:
    out: dict[str, dict[float, float]] = {}
    density = None
    for line in path.read_text().splitlines():
        m = re.match(r"density ([\d.]+) trees", line)
        if m:
            density = float(m.group(1))
            continue
        m = re.match(r"(blind straight line|classical gap pilot|learned \S+)\s+([\d.]+)", line)
        if m and density is not None:
            out.setdefault(m.group(1), {})[density] = float(m.group(2))
    return out


def density_sweep() -> None:
    rows = parse_eval(ROOT / "policies" / "eval_heldout_v1.log")
    rows.update(parse_eval(ROOT / "policies" / "eval_heldout_v2.log"))
    style = {
        "blind straight line": (RED, "o", "blind straight line"),
        "classical gap pilot": (ORANGE, "s", "classical gap pilot"),
        "learned forest_v1": (BLUE, "^", "learned, seed 0"),
        "learned forest_v2": ("#17becf", "v", "learned, seed 1"),
    }
    fig, ax = plt.subplots(figsize=(8, 4))
    for key, (color, marker, label) in style.items():
        d = sorted(rows[key])
        ax.plot(d, [rows[key][x] for x in d], color=color, marker=marker, label=label)
    ax.axvspan(0.2, 0.31, color="grey", alpha=0.12)
    ax.text(0.205, 8, "denser than\nany training forest", fontsize=8, color="#444")
    ax.set_xlabel("trees per square metre")
    ax.set_ylabel("success on 200 held-out forests (%)")
    ax.set_ylim(0, 103)
    ax.set_xlim(-0.005, 0.31)
    ax.legend(loc="lower left", fontsize=9)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m3_density.png", dpi=150)
    plt.close(fig)


def m4_density() -> None:
    rows = parse_eval(ROOT / "policies" / "eval_heldout_v1.log")
    for k, v in parse_eval(ROOT / "policies" / "eval_heldout_v2.log").items():
        rows.setdefault(k, {}).update(v)
    for k, v in parse_eval(ROOT / "policies" / "eval_m4_density.log").items():
        rows.setdefault(k, {}).update(v)
    style = {
        "blind straight line": (RED, "o", "blind straight line"),
        "classical gap pilot": (ORANGE, "s", "classical gap pilot"),
        "learned forest_v1": (BLUE, "^", "learned, seed 0"),
        "learned forest_v2": ("#17becf", "v", "learned, seed 1"),
    }
    fig, ax = plt.subplots(figsize=(8, 3.8))
    for key, (color, marker, label) in style.items():
        d = sorted(rows[key])
        ax.plot(d, [rows[key][x] for x in d], color=color, marker=marker, label=label)
    ax.axvspan(0.2, 0.82, color="grey", alpha=0.12)
    ax.text(0.57, 92, "denser than any\ntraining forest", fontsize=8, color="#444")
    ax.set_xlabel("trees per square metre")
    ax.set_ylabel("success on 200 held-out forests (%)")
    ax.set_ylim(0, 103)
    ax.set_xlim(-0.01, 0.82)
    ax.legend(loc="lower left", fontsize=8)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m4_density.png", dpi=150)
    plt.close(fig)


def parse_blocks(path: Path, key_pattern: str) -> dict[str, dict[str, float]]:
    """Like parse_eval, but keyed by a field of the header line (fault name, and so on)."""
    out: dict[str, dict[str, float]] = {}
    block = None
    for line in path.read_text().splitlines():
        m = re.search(key_pattern, line)
        if line.startswith("density") and m:
            block = m.group(1)
            continue
        m = re.match(r"(classical gap pilot|learned \S+)\s+([\d.]+)", line)
        if m and block is not None:
            out.setdefault(block, {})[m.group(1)] = float(m.group(2))
    return out


def m4_faults() -> None:
    faults = parse_blocks(ROOT / "policies" / "eval_m4_faults.log", r"fault (\w+),")
    base = {"classical gap pilot": 97.0, "learned forest_v1": 99.0, "learned forest_v2": 99.0}
    base_v1 = parse_eval(ROOT / "policies" / "eval_heldout_v1.log")
    base_v2 = parse_eval(ROOT / "policies" / "eval_heldout_v2.log")
    base = {
        "classical gap pilot": base_v1["classical gap pilot"][0.15],
        "learned forest_v1": base_v1["learned forest_v1"][0.15],
        "learned forest_v2": base_v2["learned forest_v2"][0.15],
    }
    groups = [("all beams\nworking", base), ("5 random\nbeams dead", faults["random5"]),
              ("left half\nof fan dead", faults["left_half"]), ("5 centre\nbeams dead", faults["centre5"])]
    pilots = [("classical gap pilot", ORANGE, "classical gap pilot"),
              ("learned forest_v1", BLUE, "learned, seed 0"), ("learned forest_v2", "#17becf", "learned, seed 1")]
    fig, ax = plt.subplots(figsize=(8, 3.4))
    for j, (key, color, label) in enumerate(pilots):
        xs = [i + (j - 1) * 0.26 for i in range(len(groups))]
        vals = [g[1][key] for g in groups]
        ax.bar(xs, vals, width=0.24, color=color, label=label)
        for x, v in zip(xs, vals):
            ax.text(x, v + 0.6, f"{v:.0f}", ha="center", fontsize=7.5)
    ax.set_xticks(range(len(groups)))
    ax.set_xticklabels([g[0] for g in groups], fontsize=9)
    ax.set_ylabel("success (%)")
    ax.set_ylim(60, 104)
    ax.legend(loc="lower left", fontsize=8)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m4_faults.png", dpi=150)
    plt.close(fig)


def m4_speed() -> None:
    v1 = parse_eval(ROOT / "policies" / "eval_heldout_v1.log")
    s35 = parse_eval(ROOT / "policies" / "eval_m4_speed35.log")
    s50 = parse_eval(ROOT / "policies" / "eval_m4_speed50.log")
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.3), sharey=True)
    for ax, density in zip(axes, (0.15, 0.3)):
        classical = [v1["classical gap pilot"][density], s35["classical gap pilot"][density], s50["classical gap pilot"][density]]
        learned = [v1["learned forest_v1"][density], s35["learned forest_v3_speed35"][density], s50["learned forest_v4_speed50"][density]]
        ax.plot([2.5, 3.5, 5.0], classical, color=ORANGE, marker="s", label="classical gap pilot")
        ax.plot([2.5, 3.5, 5.0], learned, color=BLUE, marker="^", label="learned (one policy per speed)")
        ax.set_title(f"{density} trees per square metre", fontsize=10)
        ax.set_xlabel("speed limit (m/s)")
        ax.set_xticks([2.5, 3.5, 5.0])
        ax.set_ylim(60, 102)
        ax.grid(alpha=0.25)
    axes[0].set_ylabel("success (%)")
    axes[0].legend(loc="lower left", fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "m4_speed.png", dpi=150)
    plt.close(fig)


def m5_census() -> None:
    """Every seed as a dot, per condition, with the classical pilot for reference."""
    import json

    path = ROOT / "results" / "census" / "results.jsonl"
    if not path.exists():
        print("  (no census results yet, skipping m5_census)")
        return
    rate: dict[tuple[str, str], float] = {}
    for line in path.read_text().splitlines():
        if line.strip():
            cell = json.loads(line)
            rate[(cell["pilot"], cell["condition"])] = 100 * float(np.mean(cell["success"]))
    conditions = [
        ("density 0.15 (in training range)", "density 0.15\n(in training range)"),
        ("density 0.30", "density 0.30"),
        ("density 0.50", "density 0.50"),
        ("density 0.80", "density 0.80"),
        ("left half of fan dead, density 0.15", "left half of\nfan dead"),
        ("centre 5 beams dead, density 0.15", "centre 5\nbeams dead"),
    ]
    seeds = sorted({p for p, _ in rate if p != "classical"}, key=lambda n: int(n.split("_")[1]))
    fig, ax = plt.subplots(figsize=(9, 3.9))
    rng = np.random.default_rng(0)
    for i, (key, _) in enumerate(conditions):
        vals = np.array([rate[(s, key)] for s in seeds])
        ax.scatter(i + rng.uniform(-0.13, 0.13, len(vals)), vals, color=BLUE, s=26, alpha=0.8,
                   label="learned policy, one dot per seed" if i == 0 else None, zorder=3)
        ax.plot([i - 0.25, i + 0.25], [np.median(vals)] * 2, color=BLUE, lw=1.5, zorder=2)
        ax.scatter(i, rate[("classical", key)], color=ORANGE, marker="s", s=55,
                   label="classical gap pilot" if i == 0 else None, zorder=4)
    ax.axvspan(0.5, 5.5, color="grey", alpha=0.10)
    ax.text(0.55, 3, "outside the training conditions", fontsize=8, color="#444")
    ax.set_xticks(range(len(conditions)))
    ax.set_xticklabels([label for _, label in conditions], fontsize=8.5)
    ax.set_ylabel("success on 200 held-out forests (%)")
    ax.set_ylim(0, 103)
    ax.legend(loc="lower left", bbox_to_anchor=(0.0, 0.08), fontsize=8)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m5_census.png", dpi=150)
    plt.close(fig)


def m7_ensemble() -> None:
    """The ten members as dots, with the two ensembles of those same ten on top."""
    import json

    path = ROOT / "results" / "assurance" / "results.jsonl"
    if not path.exists():
        print("  (no assurance results yet, skipping m7_ensemble)")
        return
    rate: dict[tuple[str, str], float] = {}
    for line in path.read_text().splitlines():
        if line.strip():
            cell = json.loads(line)
            rate[(cell["arm"], cell["condition"])] = 100 * float(np.mean(cell["success"]))
    conditions = [
        ("density 0.15 (in training range)", "density 0.15\n(in training range)"),
        ("density 0.30", "density 0.30"),
        ("density 0.50", "density 0.50"),
        ("density 0.80", "density 0.80"),
        ("left half of fan dead, density 0.15", "left half of\nfan dead"),
        ("centre 5 beams dead, density 0.15", "centre 5\nbeams dead"),
    ]
    fig, ax = plt.subplots(figsize=(9, 3.9))
    rng = np.random.default_rng(0)
    for i, (key, _) in enumerate(conditions):
        vals = np.array([rate[(f"single:seed_{k}", key)] for k in range(10)])
        ax.scatter(i - 0.12 + rng.uniform(-0.10, 0.10, len(vals)), vals, color=BLUE, s=24, alpha=0.75,
                   label="one policy alone, one dot per seed" if i == 0 else None, zorder=3)
        ax.plot([i - 0.30, i + 0.06], [np.median(vals)] * 2, color=BLUE, lw=1.5, zorder=2)
        ax.scatter(i + 0.20, rate[("ensemble_mean", key)], color=ORANGE, marker="D", s=50,
                   label="all ten, actions averaged" if i == 0 else None, zorder=4)
        ax.scatter(i + 0.34, rate[("ensemble_medoid", key)], color=GREEN, marker="^", s=60,
                   label="all ten, most central action" if i == 0 else None, zorder=4)
    ax.axvspan(0.5, 5.5, color="grey", alpha=0.10)
    ax.text(0.55, 3, "outside the training conditions", fontsize=8, color="#444")
    ax.set_xticks(range(len(conditions)))
    ax.set_xticklabels([label for _, label in conditions], fontsize=8.5)
    ax.set_ylabel("success on 200 fresh forests (%)")
    ax.set_ylim(0, 103)
    ax.legend(loc="lower left", bbox_to_anchor=(0.0, 0.08), fontsize=8)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m7_ensemble.png", dpi=150)
    plt.close(fig)


def m7_disagreement() -> None:
    """Why the whole-flight disagreement score looked good and was not."""
    import json

    from forest_flight.stats import auc

    path = ROOT / "results" / "assurance" / "traces.json"
    if not path.exists():
        print("  (no disagreement traces yet, skipping m7_disagreement)")
        return
    cells = {c["condition"]: c for c in json.loads(path.read_text())}
    hz, back = 50, 100
    fig, (left, right) = plt.subplots(1, 2, figsize=(9, 3.6), gridspec_kw={"width_ratios": [1.25, 1]})

    cell = cells["density 0.80"]
    ok = np.array(cell["success"], dtype=bool)
    t = -np.arange(back, 0, -1) / hz
    for flag, colour, label in ((True, BLUE, "flights that reached the goal"), (False, RED, "flights that crashed")):
        rows = [np.array(tr[-back:]) for tr, s in zip(cell["traces"], ok) if s == flag and len(tr) >= back]
        left.plot(t, np.mean(rows, axis=0), color=colour, lw=1.8, label=f"{label} ({len(rows)})")
    left.set_xlabel("seconds before the flight ended")
    left.set_ylabel("disagreement between the ten members")
    left.set_title("Density 0.80: disagreement near the end of a flight", fontsize=9.5)
    left.legend(fontsize=8, loc="upper left")
    left.grid(alpha=0.25)

    names = ["density 0.15 (in training range)", "density 0.30", "density 0.50", "density 0.80",
             "left half of fan dead, density 0.15", "centre 5 beams dead, density 0.15"]
    short = ["0.15", "0.30", "0.50", "0.80", "left half\ndead", "centre\ndead"]
    whole, early = [], []
    for name in names:
        c = cells[name]
        ok = np.array(c["success"], dtype=bool)
        traces = [np.array(tr) for tr in c["traces"]]
        whole.append(auc([tr.mean() for tr in traces], ~ok))
        keep = np.array([len(tr) > hz for tr in traces])
        early.append(auc([tr[:hz].mean() for tr, k in zip(traces, keep) if k], ~ok[keep]))
    x = np.arange(len(names))
    right.bar(x - 0.2, whole, 0.4, color=ORANGE, label="averaged over the whole flight")
    right.bar(x + 0.2, early, 0.4, color=BLUE, label="first second only")
    right.axhline(0.5, color="k", lw=1, ls="--")
    right.text(5.45, 0.515, "coin flip", fontsize=7.5, ha="right")
    right.set_xticks(x)
    right.set_xticklabels(short, fontsize=8)
    right.set_ylim(0, 1.3)
    right.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    right.set_ylabel("how well it separates failures (AUC)")
    right.set_title("Does disagreement predict failure?", fontsize=9.5)
    right.legend(fontsize=7.5, loc="upper left")
    right.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m7_disagreement.png", dpi=150)
    plt.close(fig)


def m8_selection() -> None:
    """Selection score against far-range success, for the new ten and the earlier ten."""
    import json

    new_path = ROOT / "results" / "selection" / "results.jsonl"
    if not new_path.exists():
        print("  (no selection results yet, skipping m8_selection)")
        return

    def load(path, key):
        out = {}
        for line in path.read_text().splitlines():
            if line.strip():
                cell = json.loads(line)
                out[(cell[key[0]], cell[key[1]])] = 100 * float(np.mean(cell["success"]))
        return out

    new = load(new_path, ("pilot", "cell"))
    seeds = list(range(10, 20))
    target = np.array([new[(f"seed_{k}", "test 0.80")] for k in seeds])
    old_x, old_y = {}, None
    census_path, m7_path = ROOT / "results" / "census" / "results.jsonl", ROOT / "results" / "assurance" / "results.jsonl"
    if census_path.exists() and m7_path.exists():
        census, m7 = load(census_path, ("pilot", "condition")), load(m7_path, ("arm", "condition"))
        old_x = {"select 0.15 (in training range)": [census[(f"seed_{k}", "density 0.15 (in training range)")] for k in range(10)],
                 "select 0.50": [census[(f"seed_{k}", "density 0.50")] for k in range(10)]}
        old_y = [m7[(f"single:seed_{k}", "density 0.80")] for k in range(10)]

    fig, axes = plt.subplots(1, 2, figsize=(9, 3.9), sharey=True)
    panels = [("select 0.15 (in training range)", "selection score at density 0.15, inside the training range (%)"),
              ("select 0.50", "selection score at density 0.50, just outside it (%)")]
    for ax, (cell, label) in zip(axes, panels):
        x = np.array([new[(f"seed_{k}", cell)] for k in seeds])
        if old_y is not None:
            ax.scatter(old_x[cell], old_y, facecolors="none", edgecolors="grey", s=30,
                       label="earlier ten (where the idea came from)", zorder=2)
        ax.scatter(x, target, color=BLUE, s=34, label="ten new policies", zorder=3)
        if cell == "select 0.50":
            pick = int(np.argmax(x))
            ax.scatter(x[pick], target[pick], facecolors="none", edgecolors=RED, s=190, lw=1.8,
                       label="the policy the rule picked", zorder=4)
            for k, xi, yi in zip(seeds, x, target):
                ax.annotate(str(k), (xi, yi), textcoords="offset points", xytext=(5, -9), fontsize=7, color="#333")
        ax.set_xlabel(label, fontsize=8.5)
        ax.grid(alpha=0.25)
        ax.legend(fontsize=7.5, loc="lower right" if cell == "select 0.50" else "lower left")
    axes[0].set_ylabel("success at density 0.80 on separate forests (%)")
    fig.tight_layout()
    fig.savefig(FIG / "m8_selection.png", dpi=150)
    plt.close(fig)


def _retrain_rates() -> dict | None:
    import json

    path = ROOT / "results" / "retrain" / "results.jsonl"
    if not path.exists():
        return None
    rate = {}
    for line in path.read_text().splitlines():
        if line.strip():
            cell = json.loads(line)
            rate[(cell["pilot"], cell["condition"])] = 100 * float(np.mean(cell["success"]))
    return rate


def m9_faults() -> None:
    """Baseline policies against fault-trained ones, condition by condition."""
    rate = _retrain_rates()
    if rate is None:
        print("  (no retraining results yet, skipping m9_faults)")
        return
    conditions = [("left half of fan dead", "left half\ndead"), ("centre 5 beams dead", "centre 5\ndead"),
                  ("centre 5 beams frozen after 1 s", "centre 5 frozen\nafter 1 s"), ("left 5 beams blocked", "left 5\nblocked"),
                  ("density 0.50", "clean,\ndensity 0.50"), ("density 0.80", "clean,\ndensity 0.80")]
    fig, ax = plt.subplots(figsize=(9, 3.9))
    rng = np.random.default_rng(0)
    for i, (key, _) in enumerate(conditions):
        base = np.array([rate[(f"base_seed_{k}", key)] for k in range(20)])
        fault = np.array([rate[(f"fault_seed_{k}", key)] for k in range(20, 30)])
        ax.scatter(i - 0.2 + rng.uniform(-0.09, 0.09, len(base)), base, color=BLUE, s=20, alpha=0.7,
                   label="baseline, 20 policies" if i == 0 else None, zorder=3)
        ax.scatter(i + 0.2 + rng.uniform(-0.09, 0.09, len(fault)), fault, color=ORANGE, s=20, alpha=0.8,
                   label="trained on dead beams, 10 policies" if i == 0 else None, zorder=3)
        ax.plot([i - 0.36, i - 0.04], [base.mean()] * 2, color=BLUE, lw=2, zorder=4)
        ax.plot([i + 0.04, i + 0.36], [fault.mean()] * 2, color=ORANGE, lw=2, zorder=4)
        ax.plot([i - 0.42, i + 0.42], [rate[("classical", key)]] * 2, color="k", lw=1, ls="--",
                label="classical pilot" if i == 0 else None, zorder=2)
    ax.axvspan(-0.5, 1.5, color="grey", alpha=0.10)
    ax.text(-0.45, 3, "faults of the trained kind", fontsize=8, color="#444")
    ax.text(1.55, 3, "faults never trained", fontsize=8, color="#444")
    ax.axvline(3.5, color="grey", lw=0.8)
    ax.set_xticks(range(len(conditions)))
    ax.set_xticklabels([label for _, label in conditions], fontsize=8.5)
    ax.set_ylabel("success on 200 fresh forests (%)")
    ax.set_ylim(-3, 104)
    ax.legend(loc="lower right", fontsize=7.5)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m9_faults.png", dpi=150)
    plt.close(fig)


def m9_drift() -> None:
    """The same ten policies at one, two and three times the training."""
    rate = _retrain_rates()
    if rate is None or ("long3_seed_10", "density 0.80") not in rate:
        print("  (no retraining results yet, skipping m9_drift)")
        return
    seeds = list(range(10, 20))
    far = np.array([[rate[(f"{p}_seed_{k}", "density 0.80")] for p in ("base", "long2", "long3")] for k in seeds])
    near = np.array([[rate[(f"{p}_seed_{k}", "density 0.50")] for p in ("base", "long2", "long3")] for k in seeds])
    fig, (left, right) = plt.subplots(1, 2, figsize=(9, 3.9), gridspec_kw={"width_ratios": [1.15, 1]})
    colours = plt.cm.tab10(np.linspace(0, 1, 10))
    for row, k, colour in zip(far, seeds, colours):
        left.plot([1, 2, 3], row, marker="o", ms=4, lw=1.3, color=colour)
        left.annotate(str(k), (3, row[2]), textcoords="offset points", xytext=(6, -3), fontsize=7, color=colour)
    left.plot([1, 2, 3], far.mean(axis=0), color="k", lw=2.5, marker="s", ms=5, label="mean of the ten")
    left.set_xticks([1, 2, 3])
    left.set_xticklabels(["2.6 million steps\n(original)", "5.2 million", "7.8 million"], fontsize=8.5)
    left.set_xlim(0.8, 3.35)
    left.set_ylabel("success at density 0.80 (%)")
    left.set_title("Ten policies, each trained on", fontsize=9.5)
    left.legend(fontsize=8, loc="lower left")
    left.grid(alpha=0.25)

    d_near = np.concatenate([near[:, 1] - near[:, 0], near[:, 2] - near[:, 1]])
    d_far = np.concatenate([far[:, 1] - far[:, 0], far[:, 2] - far[:, 1]])
    right.axhline(0, color="grey", lw=0.8)
    right.axvline(0, color="grey", lw=0.8)
    right.scatter(d_near, d_far, color=BLUE, s=28, zorder=3)
    right.set_xlabel("change in success at density 0.50 (points)")
    right.set_ylabel("change at density 0.80 (points)")
    right.set_title("Each training step: near range against far range", fontsize=9.5)
    right.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m9_drift.png", dpi=150)
    plt.close(fig)


def _checkpoint_tables():
    import json

    path = ROOT / "results" / "checkpoints" / "results.jsonl"
    if not path.exists():
        return None
    cells = {}
    for line in path.read_text().splitlines():
        if line.strip():
            cell = json.loads(line)
            cells[(cell["pilot"], cell["cell"])] = cell["success"]
    seeds = sorted({int(p.split("_")[1]) for p, _ in cells})
    snaps = max(int(p.split("_")[3]) for p, _ in cells)

    def table(cell):
        return np.array([[cells[(f"run_{s}_ck_{k}", cell)] for k in range(1, snaps + 1)] for s in seeds])

    return seeds, table("validation 0.50"), table("test 0.80"), table("validation 0.15 (in training range)")


def m10_runs() -> None:
    """Every run: near-range and far-range success at each snapshot, and the snapshot the rule kept."""
    tables = _checkpoint_tables()
    if tables is None:
        print("  (no checkpoint results yet, skipping m10_runs)")
        return
    seeds, near_raw, far_raw, _ = tables
    near, far = 100 * near_raw.mean(axis=2), 100 * far_raw.mean(axis=2)
    x = 0.52 * np.arange(1, far.shape[1] + 1)
    fig, axes = plt.subplots(2, 5, figsize=(9.4, 4.3), sharex=True, sharey=True)
    for i, (ax, seed) in enumerate(zip(axes.ravel(), seeds)):
        pick = int(np.argmax(near[i] + 1e-6 * np.arange(len(x))))
        ax.plot(x, near[i], color="grey", lw=1.1, ls="--", label="validation, density 0.50")
        ax.plot(x, far[i], color=BLUE, lw=1.5, label="test, density 0.80")
        ax.scatter(x[-1], far[i, -1], marker="s", s=34, color="k", zorder=4, label="last snapshot")
        ax.scatter(x[pick], far[i, pick], s=95, facecolors="none", edgecolors=RED, lw=1.8, zorder=5, label="snapshot the rule kept")
        ax.set_title(f"run {seed}", fontsize=8.5)
        ax.set_ylim(0, 103)
        ax.grid(alpha=0.25)
        ax.tick_params(labelsize=7.5)
    for ax in axes[1]:
        ax.set_xlabel("million training steps", fontsize=8)
    for ax in axes[:, 0]:
        ax.set_ylabel("success (%)", fontsize=8)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=4, fontsize=8, frameon=False)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(FIG / "m10_runs.png", dpi=150)
    plt.close(fig)


def m10_rules() -> None:
    """What each way of choosing a snapshot gets, and how the gain depends on the validation budget."""
    tables = _checkpoint_tables()
    if tables is None:
        print("  (no checkpoint results yet, skipping m10_rules)")
        return
    seeds, near_raw, far_raw, in_raw = tables
    near, far, inside = (100 * t.mean(axis=2) for t in (near_raw, far_raw, in_raw))
    runs, order = np.arange(len(seeds)), np.arange(far.shape[1])
    mature = order + 1 >= 0.4 * len(order)
    pick = (near + 1e-6 * order).argmax(axis=1)
    pick_in = (inside + 1e-6 * order).argmax(axis=1)
    groups = [("average\nmature\nsnapshot", far[:, mature].mean(axis=1), "grey"),
              ("last\nsnapshot", far[:, -1], "k"),
              ("best by\nin-range\nvalidation", far[runs, pick_in], ORANGE),
              ("best by\nnear-range\nvalidation", far[runs, pick], RED),
              ("best\npossible", far.max(axis=1), GREEN)]
    fig, (left, right) = plt.subplots(1, 2, figsize=(9, 3.9), gridspec_kw={"width_ratios": [1.35, 1]})
    rng = np.random.default_rng(0)
    for i, (label, values, colour) in enumerate(groups):
        left.scatter(i + rng.uniform(-0.12, 0.12, len(values)), values, color=colour, s=22, alpha=0.75, zorder=3)
        left.plot([i - 0.28, i + 0.28], [values.mean()] * 2, color=colour, lw=2.4, zorder=4)
        left.text(i, 97.2, f"mean {values.mean():.1f}", ha="center", fontsize=8, color=colour, fontweight="bold")
    left.set_xticks(range(len(groups)))
    left.set_xticklabels([g[0] for g in groups], fontsize=8)
    left.set_ylabel("success at density 0.80 (%)")
    left.set_ylim(50, 100)
    left.set_title("Ten runs, five ways of choosing a snapshot", fontsize=9.5)
    left.grid(axis="y", alpha=0.25)

    last, best = far[:, -1].mean(), far.max(axis=1).mean()
    sizes, shares = [5, 10, 25, 50, 100, 150, 200], []
    total = near_raw.shape[2]
    for size in sizes:
        means = []
        for _ in range(1 if size == total else 600):
            idx = np.arange(total) if size == total else rng.choice(total, size, replace=False)
            sub = near_raw[:, :, idx].mean(axis=2)
            chosen = (sub + 1e-6 * order).argmax(axis=1)
            means.append(far[runs, chosen].mean())
        shares.append(100 * (np.mean(means) - last) / (best - last))
    right.plot(sizes, shares, color=RED, marker="o", ms=4, lw=1.6)
    right.axhline(100, color=GREEN, lw=1, ls="--")
    right.axhline(0, color="k", lw=1, ls="--")
    right.text(200, 102, "best possible", fontsize=7.5, ha="right", color=GREEN)
    right.text(200, 2, "keeping the last snapshot", fontsize=7.5, ha="right")
    right.set_xlabel("validation forests flown per snapshot")
    right.set_ylabel("share of the available gain recovered (%)")
    right.set_ylim(-8, 112)
    right.set_title("How many validation flights it takes", fontsize=9.5)
    right.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m10_rules.png", dpi=150)
    plt.close(fig)


def m11_matrix() -> None:
    """What choosing by each validation score does to each test condition, against a typical snapshot."""
    try:
        import fault_validation_posthoc as post
        seeds, val, _, test, near, picks, _ = post.load()
    except (FileNotFoundError, KeyError, ValueError):
        print("  (no fault validation results yet, skipping m11_matrix)")
        return
    rows = ["left half dead", "centre 5 dead", "left 5 blocked", "density 0.50"]
    cols = ["left half dead", "centre 5 dead", "left 5 blocked", "centre 5 frozen", "right half dead", "density 0.80"]
    runs, order = np.arange(len(seeds)), np.arange(near.shape[1])
    mature = order + 1 >= 0.4 * len(order)
    gain, z = np.zeros((len(rows), len(cols))), np.zeros((len(rows), len(cols)))
    for i, r in enumerate(rows):
        for j, c in enumerate(cols):
            d = test[c][runs, picks[r]] - test[c][:, mature].mean(axis=1)
            gain[i, j], z[i, j] = d.mean(), d.mean() / (d.std(ddof=1) / np.sqrt(len(d)))
    fig, ax = plt.subplots(figsize=(9, 3.5))
    image = ax.imshow(np.clip(z, -5, 5), cmap="RdBu", vmin=-5, vmax=5, aspect="auto")
    for i in range(len(rows)):
        for j in range(len(cols)):
            ax.text(j, i, f"{gain[i, j]:+.1f}", ha="center", va="center", fontsize=10,
                    color="white" if abs(z[i, j]) > 3.2 else "black", fontweight="bold" if abs(z[i, j]) > 2 else "normal")
    ax.set_xticks(range(len(cols)))
    ax.set_xticklabels([c.replace(" dead", "\ndead").replace(" blocked", "\nblocked").replace(" frozen", "\nfrozen")
                        .replace("density ", "density\n") for c in cols], fontsize=8.5)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels(rows, fontsize=8.5)
    ax.set_xlabel("tested on", fontsize=9)
    ax.set_ylabel("snapshot chosen by\nvalidation on", fontsize=9)
    ax.xaxis.set_label_position("top")
    ax.xaxis.tick_top()
    bar = fig.colorbar(image, ax=ax, fraction=0.03, pad=0.02)
    bar.set_label("gain in standard errors", fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "m11_matrix.png", dpi=150)
    plt.close(fig)


def m11_tradeoffs() -> None:
    """Mirror faults pull against each other, and no single rule gets dense forest and the blocked beams."""
    try:
        import fault_validation_posthoc as post
        from forest_flight.stats import mean_rank, pick_best
        seeds, val, _, test, near, picks, _ = post.load()
    except (FileNotFoundError, KeyError, ValueError):
        print("  (no fault validation results yet, skipping m11_tradeoffs)")
        return
    runs, order = np.arange(len(seeds)), np.arange(near.shape[1])
    mature = order + 1 >= 0.4 * len(order)
    fig, (left, right) = plt.subplots(1, 2, figsize=(9, 3.9), gridspec_kw={"width_ratios": [1, 1.35]})

    a, b = test["left half dead"][:, mature], test["right half dead"][:, mature]
    da, db = (a - a.mean(axis=1, keepdims=True)).ravel(), (b - b.mean(axis=1, keepdims=True)).ravel()
    left.axhline(0, color="grey", lw=0.8)
    left.axvline(0, color="grey", lw=0.8)
    left.scatter(da, db, color=BLUE, s=20, alpha=0.75, zorder=3)
    slope = np.polyfit(da, db, 1)
    xs = np.array([da.min(), da.max()])
    left.plot(xs, np.polyval(slope, xs), color=RED, lw=1.5)
    left.set_xlabel("left half dead: points above the run's average", fontsize=8.5)
    left.set_ylabel("right half dead: points above the run's average", fontsize=8.5)
    left.set_title("Mirror faults pull against each other", fontsize=9.5)
    left.grid(alpha=0.25)

    blocked_ok = val["left 5 blocked"] >= 90
    staged = np.array([pick_best(np.where(blocked_ok[i], near[i], -1.0) if blocked_ok[i].any() else near[i], order) for i in runs])
    both = np.array([pick_best(mean_rank([test["density 0.80"][i], test["left 5 blocked"][i]]), order) for i in runs])
    options = [("the last\nsnapshot", np.full(len(seeds), len(order) - 1)), ("chosen for\ndense\nforest", picks["density 0.50"]),
               ("chosen for\nblocked\nbeams", picks["left 5 blocked"]), ("pre-\nregistered\nall-four rule", picks["all four"]),
               ("two-stage\nrule (devised\nafterwards)", staged), ("best\npossible\nfor both", both)]
    x = np.arange(len(options))
    dense = [test["density 0.80"][runs, pick].mean() for _, pick in options]
    block = [test["left 5 blocked"][runs, pick].mean() for _, pick in options]
    right.bar(x - 0.2, dense, 0.4, color=BLUE, label="density 0.80")
    right.bar(x + 0.2, block, 0.4, color=ORANGE, label="left 5 beams blocked")
    for xi, d, bl in zip(x, dense, block):
        right.text(xi - 0.2, d + 1.5, f"{d:.0f}", ha="center", fontsize=7.5)
        right.text(xi + 0.2, bl + 1.5, f"{bl:.0f}", ha="center", fontsize=7.5)
    right.set_xticks(x)
    right.set_xticklabels([name for name, _ in options], fontsize=7.5)
    right.set_ylabel("success (%)")
    right.set_ylim(0, 112)
    right.set_title("Two skills, six ways of keeping one snapshot", fontsize=9.5)
    right.legend(fontsize=7.5, loc="upper left", ncol=2)
    right.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m11_tradeoffs.png", dpi=150)
    plt.close(fig)


def _staged_tables():
    try:
        import staged_posthoc as post
        seeds, n_snap, val, test, _, picks, stopped_at, _ = post.load()
    except (FileNotFoundError, KeyError, ValueError):
        return None
    return (seeds, n_snap, val, test, picks, stopped_at) if len(seeds) >= 2 else None


def m12_grid() -> None:
    """Every snapshot of every new run: which blocked sensors it copes with, and its dense-forest score."""
    from matplotlib.patches import Patch

    tables = _staged_tables()
    if tables is None:
        print("  (no staged selection results yet, skipping m12_grid)")
        return
    seeds, n_snap, val, test, picks, _ = tables
    left, right = test["left 5 blocked"] >= 90, test["right 5 blocked"] >= 90
    state = left.astype(int) + 2 * right.astype(int)  # 0 neither, 1 left only, 2 right only, 3 both
    colours = ["#e6e6e6", "#f4b183", "#9dc3e6", "#70ad47"]
    far = test["density 0.80"]
    fig, ax = plt.subplots(figsize=(9.6, 4.3))
    for i in range(len(seeds)):
        for k in range(n_snap):
            ax.add_patch(plt.Rectangle((k - 0.5, i - 0.5), 1, 1, color=colours[state[i, k]], ec="white", lw=1.2))
            ax.text(k, i + 0.08, f"{far[i, k]:.0f}", ha="center", va="center", fontsize=6.3, color="#222222")
        ks, kd = picks["Staged, both checks"][i], picks["Best at density 0.50"][i]
        ax.add_patch(plt.Rectangle((ks - 0.46, i - 0.46), 0.92, 0.92, fill=False, ec="k", lw=1.8, zorder=4))
        ax.plot(kd, i - 0.33, marker="v", color=RED, ms=4.5, zorder=5)
    ax.set_xlim(-0.5, n_snap - 0.5)
    ax.set_ylim(len(seeds) - 0.5, -0.5)
    ax.set_xticks(range(n_snap))
    ax.set_xticklabels(range(1, n_snap + 1), fontsize=7.5)
    ax.set_yticks(range(len(seeds)))
    ax.set_yticklabels([f"run {s}" for s in seeds], fontsize=8)
    ax.set_xlabel("snapshot (one every 260,000 training steps)", fontsize=9)
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0)
    handles = [Patch(color=colours[3], label="copes with both blocked sensors"), Patch(color=colours[1], label="left only"),
               Patch(color=colours[2], label="right only"), Patch(color=colours[0], label="neither"),
               plt.Line2D([], [], marker="s", mfc="none", mec="k", mew=1.8, ls="", ms=8, label="kept by the staged rule"),
               plt.Line2D([], [], marker="v", color=RED, ls="", ms=5, label="best at density 0.50")]
    ax.legend(handles=handles, fontsize=7.5, ncol=6, loc="upper center", bbox_to_anchor=(0.5, 1.11), frameon=False,
              columnspacing=1.0, handletextpad=0.4)
    fig.tight_layout()
    fig.savefig(FIG / "m12_grid.png", dpi=150)
    plt.close(fig)


def m12_rules() -> None:
    """Left: checkpoint selection in all twenty runs. Right: what each rule keeps in the ten new ones."""
    tables = _staged_tables()
    if tables is None:
        print("  (no staged selection results yet, skipping m12_rules)")
        return
    seeds, n_snap, val, test, picks, _ = tables
    runs = np.arange(len(seeds))
    far = test["density 0.80"]
    fig, (left, right) = plt.subplots(1, 2, figsize=(9.6, 3.9), gridspec_kw={"width_ratios": [1, 1.45]})
    new_last, new_best = far[:, -1], far[runs, picks["Best at density 0.50"]]
    old = _checkpoint_tables()
    if old is not None:
        _, near_raw, far_raw, _ = old
        near_old, far_old = 100 * near_raw.mean(axis=2), 100 * far_raw.mean(axis=2)
        pick_old = (near_old + 1e-6 * np.arange(far_old.shape[1])).argmax(axis=1)
        old_last, old_best = far_old[:, -1], far_old[np.arange(len(far_old)), pick_old]
        for a, b in zip(old_last, old_best):
            left.plot([0, 1], [a, b], color="grey", lw=1, marker="o", ms=3.5, alpha=0.8)
        left.plot([], [], color="grey", lw=1, marker="o", ms=3.5, label=f"milestone 10 runs: {old_last.mean():.1f} to {old_best.mean():.1f}")
    for a, b in zip(new_last, new_best):
        left.plot([0, 1], [a, b], color=RED, lw=1.1, marker="o", ms=3.5, alpha=0.85)
    left.plot([], [], color=RED, lw=1.1, marker="o", ms=3.5, label=f"new runs: {new_last.mean():.1f} to {new_best.mean():.1f}")
    left.set_xticks([0, 1])
    left.set_xticklabels(["last snapshot", "best at density 0.50\non validation forests"], fontsize=8.5)
    left.set_xlim(-0.3, 1.3)
    left.set_ylim(28, 100)
    left.set_ylabel("success at density 0.80 (%)")
    left.set_title("Checkpoint selection, twenty runs", fontsize=9.5)
    left.legend(fontsize=7.5, loc="lower right")
    left.grid(axis="y", alpha=0.25)

    both = (test["left 5 blocked"] >= 90) & (test["right 5 blocked"] >= 90)
    options = [("last\nsnapshot", "Last snapshot"), ("best at\ndensity 0.50", "Best at density 0.50"),
               ("staged,\nleft check only", "Staged, left check only"), ("staged,\nboth checks", "Staged, both checks")]
    x = np.arange(len(options))
    series = [("density 0.80", BLUE, -0.26), ("left 5 beams blocked", ORANGE, 0.0), ("right 5 beams blocked", GREEN, 0.26)]
    keys = {"density 0.80": "density 0.80", "left 5 beams blocked": "left 5 blocked", "right 5 beams blocked": "right 5 blocked"}
    for label, colour, shift in series:
        values = [test[keys[label]][runs, picks[rule]].mean() for _, rule in options]
        right.bar(x + shift, values, 0.26, color=colour, label=label)
        for xi, v in zip(x, values):
            right.text(xi + shift, v + 1.5, f"{v:.0f}", ha="center", fontsize=7.5)
    for xi, (_, rule) in zip(x, options):
        right.text(xi, 109, f"copes with both\nin {int(both[runs, picks[rule]].sum())} of {len(seeds)} runs", ha="center", fontsize=7.5)
    right.set_xticks(x)
    right.set_xticklabels([name for name, _ in options], fontsize=8)
    right.set_ylabel("success (%)")
    right.set_ylim(0, 124)
    right.set_yticks(range(0, 101, 20))
    right.set_title("Ten new runs, four ways of keeping one snapshot", fontsize=9.5)
    right.legend(fontsize=7.5, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.36), frameon=False)
    right.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m12_rules.png", dpi=150)
    plt.close(fig)


def _blocked_training_tables():
    try:
        import blocked_training as m13
        import blocked_training_posthoc as post
        arms, _, _ = post.load()
    except (FileNotFoundError, KeyError, ValueError):
        return None
    if arms[m13.BASELINE] is None or arms[m13.TRAINED] is None:
        return None
    return arms, m13


def m13_grids() -> None:
    """Every snapshot of both arms: which blocked sensors it copes with, and its dense-forest score."""
    from matplotlib.patches import Patch

    tables = _blocked_training_tables()
    if tables is None:
        print("  (no blocked-beam training results yet, skipping m13_grids)")
        return
    arms, m13 = tables
    colours = ["#e6e6e6", "#f4b183", "#9dc3e6", "#70ad47"]
    fig, axes = plt.subplots(2, 1, figsize=(9.6, 8.0))
    for ax, (arm, title) in zip(axes, ((m13.BASELINE, "Trained as before (the milestone 12 runs)"),
                                       (m13.TRAINED, "Trained with blocked beams on half the flights"))):
        data = arms[arm]
        seeds, n_snap, test = data["seeds"], data["n_snap"], data["test"]
        state = (test[m13.LEFT] >= 90).astype(int) + 2 * (test[m13.RIGHT] >= 90).astype(int)
        picks = m13.choose(data["val"], n_snap)["Staged, both checks"]
        for i in range(len(seeds)):
            for k in range(n_snap):
                ax.add_patch(plt.Rectangle((k - 0.5, i - 0.5), 1, 1, color=colours[state[i, k]], ec="white", lw=1.2))
                ax.text(k, i + 0.08, f"{test[m13.DENSE][i, k]:.0f}", ha="center", va="center", fontsize=6.3, color="#222222")
            ax.add_patch(plt.Rectangle((picks[i] - 0.46, i - 0.46), 0.92, 0.92, fill=False, ec="k", lw=1.8, zorder=4))
        ax.set_xlim(-0.5, n_snap - 0.5)
        ax.set_ylim(len(seeds) - 0.5, -0.5)
        ax.set_xticks(range(n_snap))
        ax.set_xticklabels(range(1, n_snap + 1), fontsize=7.5)
        ax.set_yticks(range(len(seeds)))
        ax.set_yticklabels([f"run {s}" for s in seeds], fontsize=8)
        ax.set_title(title, fontsize=9.5, loc="left")
        for side in ("top", "right", "left", "bottom"):
            ax.spines[side].set_visible(False)
        ax.tick_params(length=0)
    axes[1].set_xlabel("snapshot (one every 260,000 training steps)", fontsize=9)
    handles = [Patch(color=colours[3], label="copes with left and with right blocked"), Patch(color=colours[1], label="left only"),
               Patch(color=colours[2], label="right only"), Patch(color=colours[0], label="neither"),
               plt.Line2D([], [], marker="s", mfc="none", mec="k", mew=1.8, ls="", ms=8, label="kept by the staged rule")]
    fig.legend(handles=handles, fontsize=7.8, ncol=5, loc="upper center", bbox_to_anchor=(0.5, 0.995), frameon=False,
               columnspacing=1.2, handletextpad=0.4)
    fig.tight_layout(rect=(0, 0, 1, 0.965))
    fig.savefig(FIG / "m13_grids.png", dpi=150)
    plt.close(fig)


def m13_conditions() -> None:
    """Left: a typical mature snapshot of each arm on every test condition. Right: the snapshot that would be shipped."""
    tables = _blocked_training_tables()
    if tables is None:
        print("  (no blocked-beam training results yet, skipping m13_conditions)")
        return
    arms, m13 = tables
    labels = {m13.DENSE: "density\n0.80", m13.LEFT: "left 5\nblocked", m13.RIGHT: "right 5\nblocked", m13.BOTH: "both edges\nblocked",
              m13.HALF: "left half\ndead", m13.IN_RANGE: "density 0.15\nno fault"}
    fig, (left, right) = plt.subplots(1, 2, figsize=(9.6, 3.9), gridspec_kw={"width_ratios": [1.25, 1]})
    x = np.arange(len(m13.TARGETS))
    for arm, colour, shift, label in ((m13.BASELINE, "grey", -0.2, "trained as before"), (m13.TRAINED, GREEN, 0.2, "trained with blocked beams")):
        data = arms[arm]
        mature = np.arange(data["n_snap"]) + 1 >= 0.4 * data["n_snap"]
        per_run = np.array([data["test"][t][:, mature].mean(axis=1) for t in m13.TARGETS])
        means, errs = per_run.mean(axis=1), per_run.std(axis=1, ddof=1) / np.sqrt(per_run.shape[1])
        left.bar(x + shift, means, 0.4, yerr=errs, color=colour, label=label, error_kw={"lw": 1, "capsize": 2})
        for xi, v, e in zip(x, means, errs):
            left.text(xi + shift, v + e + 2.0, f"{v:.0f}", ha="center", fontsize=7.5)
    left.set_xticks(x)
    left.set_xticklabels([labels[t] for t in m13.TARGETS], fontsize=7.8)
    left.set_ylim(0, 118)
    left.set_yticks(range(0, 101, 20))
    left.set_ylabel("success (%)")
    left.set_title("A typical mature snapshot", fontsize=9.5)
    left.legend(fontsize=7.5, loc="lower center", ncol=2, bbox_to_anchor=(0.5, -0.36), frameon=False)
    left.grid(axis="y", alpha=0.25)

    shown = [m13.DENSE, m13.LEFT, m13.BOTH]
    options = [(m13.BASELINE, "Last snapshot", "as before,\nlast snapshot", "#bfbfbf"),
               (m13.BASELINE, "Best at density 0.50", "as before,\nchosen", "grey"),
               (m13.TRAINED, "Last snapshot", "blocked beams,\nlast snapshot", "#a9d18e"),
               (m13.TRAINED, "Staged, both checks", "blocked beams,\nchosen", GREEN)]
    xs = np.arange(len(shown))
    for j, (arm, rule, label, colour) in enumerate(options):
        data = arms[arm]
        pick = m13.choose(data["val"], data["n_snap"])[rule]
        values = [data["test"][t][np.arange(len(pick)), pick].mean() for t in shown]
        right.bar(xs + (j - 1.5) * 0.2, values, 0.2, color=colour, label=label.replace("\n", " "))
        for xi, v in zip(xs, values):
            right.text(xi + (j - 1.5) * 0.2, v + 1.5, f"{v:.0f}", ha="center", fontsize=7)
    right.set_xticks(xs)
    right.set_xticklabels([labels[t].replace("\n", " ") for t in shown], fontsize=8)
    right.set_ylim(0, 118)
    right.set_yticks(range(0, 101, 20))
    right.set_title("The snapshot each approach would ship", fontsize=9.5)
    right.legend(fontsize=7, loc="lower center", ncol=2, bbox_to_anchor=(0.5, -0.36), frameon=False)
    right.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m13_conditions.png", dpi=150)
    plt.close(fig)


def m14_ladder() -> None:
    """Success against the strength of each realism effect, in range and in dense forest."""
    try:
        import realism as m14
        score, _ = m14.tables(ROOT / "results" / "realism")
        assert len(score[m14.FINAL][m14.DENSE][m14.IDEAL]) > 1
    except (FileNotFoundError, KeyError, AssertionError):
        print("  (no realism results yet, skipping m14_ladder)")
        return
    columns = list(m14.FACTORS) + ["everything together"]
    fig, axes = plt.subplots(2, len(columns), figsize=(10.4, 4.7), sharey=True)
    styles = [(m14.FINAL, GREEN, "o", "blocked-trained, chosen"), (m14.BEFORE, "grey", "s", "trained as before, chosen"),
              (m14.CLASSICAL, ORANGE, "^", "classical pilot")]
    for row, d in enumerate(m14.DENSITIES):
        for col, name in enumerate(columns):
            ax = axes[row, col]
            conditions = [m14.IDEAL] + [m14.everything(k) if name == "everything together" else m14.single(name, k) for k in range(3)]
            for group, colour, marker, label in styles:
                values = [score[group][d][c].mean() for c in conditions]
                ax.plot(range(4), values, color=colour, marker=marker, ms=3.5, lw=1.4, label=label)
            ax.set_xticks(range(4))
            ticks = ["ideal", "low", "middle", "high"] if name == "everything together" else ["ideal"] + [t.replace(" of weight", "").replace(" a second", "/s") for t in m14.FACTORS[name][2]]
            ax.set_xticklabels(ticks, fontsize=6.3, rotation=30)
            ax.set_ylim(-3, 103)
            ax.grid(alpha=0.25)
            if row == 0:
                ax.set_title(name, fontsize=8.5)
            if col == 0:
                ax.set_ylabel(f"success (%)\n{d}", fontsize=8)
            ax.tick_params(axis="y", labelsize=7)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, fontsize=8, ncol=3, loc="lower center", frameon=False)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(FIG / "m14_ladder.png", dpi=150)
    plt.close(fig)


def m15_lag() -> None:
    """Left: the chosen snapshot of each arm at the measured motor lag and around it. Right: success during training."""
    try:
        import lag_training as m15
        import lag_training_posthoc as post
        arms, _, picks = post.load()
        assert all(v is not None for v in arms.values())
    except (FileNotFoundError, KeyError, AssertionError, TypeError):
        print("  (no motor-lag training results yet, skipping m15_lag)")
        return
    styles = {m15.BEFORE: ("grey", "trained without lag"), m15.LAG: (ORANGE, "trained with lag"),
              m15.LAG_HISTORY: (GREEN, "trained with lag, shown 8 past commands")}
    shown = [(m15.IN_RANGE, "density 0.15\n70 ms"), (m15.IDEAL, "density 0.80\nno lag"), (m15.DENSE, "density 0.80\n70 ms (measured)"),
             (m15.BEYOND, "density 0.80\n110 ms")]
    fig, (left, right) = plt.subplots(1, 2, figsize=(10.2, 4.0), gridspec_kw={"width_ratios": [1.3, 1]})
    x = np.arange(len(shown))
    for j, (arm, (colour, label)) in enumerate(styles.items()):
        pick = picks[arm]["Chosen"]
        per_run = np.array([arms[arm]["test"][t][np.arange(len(pick)), pick] for t, _ in shown])
        means, errs = per_run.mean(axis=1), per_run.std(axis=1, ddof=1) / np.sqrt(per_run.shape[1])
        left.bar(x + (j - 1) * 0.27, means, 0.27, yerr=errs, color=colour, label=label, error_kw={"lw": 1, "capsize": 2})
        for xi, v, e in zip(x, means, errs):
            left.text(xi + (j - 1) * 0.27, v + e + 2, f"{v:.0f}", ha="center", fontsize=7.5)
        right.plot(range(1, 11), arms[arm]["test"][m15.DENSE].mean(axis=0), color=colour, marker="o", ms=3.5, lw=1.5, label=label)
    left.set_xticks(x)
    left.set_xticklabels([label for _, label in shown], fontsize=8)
    left.set_ylim(0, 116)
    left.set_yticks(range(0, 101, 20))
    left.set_ylabel("success (%)")
    left.set_title("The snapshot chosen from each run", fontsize=9.5)
    left.legend(fontsize=7.5, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.36), frameon=False, columnspacing=1.0)
    left.grid(axis="y", alpha=0.25)
    right.set_xticks(range(1, 11))
    right.set_xlabel("snapshot (one every 260,000 training steps)", fontsize=8.5)
    right.set_ylabel("success at density 0.80 with 70 ms of lag (%)", fontsize=8.5)
    right.set_ylim(0, 100)
    right.set_title("Every snapshot, mean of ten runs", fontsize=9.5)
    right.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m15_lag.png", dpi=150)
    plt.close(fig)


def m16_wind() -> None:
    """Left: the chosen snapshot of each arm in wind and around it. Right: success during training, in wind and in calm air."""
    try:
        import wind_training as m16
        import wind_training_posthoc as post
        arms, _, picks = post.load()
        assert all(v is not None for v in arms.values())
    except (FileNotFoundError, KeyError, AssertionError, TypeError):
        print("  (no wind training results yet, skipping m16_wind)")
        return
    styles = {m16.BASE: ("grey", "no wind in training"), m16.WIND_ARM: (ORANGE, "wind in training"),
              m16.WIDE: (GREEN, "wind and a wider lag range in training")}
    dense, calm, in_range, strong, _, long_lag = m16.TARGETS
    shown = [(in_range, "density 0.15\nwind 10%"), (calm, "density 0.80\ncalm"), (dense, "density 0.80\nwind 10%"),
             (strong, "density 0.80\nwind 20%"), (long_lag, "density 0.80\ncalm, 110 ms")]
    fig, (left, right) = plt.subplots(1, 2, figsize=(10.4, 4.0), gridspec_kw={"width_ratios": [1.45, 1]})
    x = np.arange(len(shown))
    for j, (arm, (colour, label)) in enumerate(styles.items()):
        pick = picks[arm]["Chosen"]
        per_run = np.array([arms[arm]["test"][t][np.arange(len(pick)), pick] for t, _ in shown])
        means, errs = per_run.mean(axis=1), per_run.std(axis=1, ddof=1) / np.sqrt(per_run.shape[1])
        left.bar(x + (j - 1) * 0.27, means, 0.27, yerr=errs, color=colour, label=label, error_kw={"lw": 1, "capsize": 2})
        for xi, v, e in zip(x, means, errs):
            left.text(xi + (j - 1) * 0.27, v + e + 2, f"{v:.0f}", ha="center", fontsize=7.5)
        right.plot(range(1, 11), arms[arm]["test"][dense].mean(axis=0), color=colour, marker="o", ms=3.5, lw=1.5)
        right.plot(range(1, 11), arms[arm]["test"][calm].mean(axis=0), color=colour, lw=1.1, ls="--")
    right.plot([], [], color="black", marker="o", ms=3.5, lw=1.5, label="wind at 10% of weight")
    right.plot([], [], color="black", lw=1.1, ls="--", label="calm air")
    right.legend(fontsize=7.5, loc="upper left", frameon=False)
    left.set_xticks(x)
    left.set_xticklabels([label for _, label in shown], fontsize=8)
    left.set_ylim(0, 116)
    left.set_yticks(range(0, 101, 20))
    left.set_ylabel("success (%)")
    left.set_title("The snapshot chosen from each run, 70 ms of motor lag unless stated", fontsize=9.5)
    left.legend(fontsize=7.5, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.36), frameon=False, columnspacing=1.0)
    left.grid(axis="y", alpha=0.25)
    right.set_xticks(range(1, 11))
    right.set_xlabel("snapshot (one every 260,000 training steps)", fontsize=8.5)
    right.set_ylabel("success at density 0.80, 70 ms of lag (%)", fontsize=8.5)
    right.set_ylim(0, 100)
    right.set_title("Every snapshot, mean of ten runs", fontsize=9.5)
    right.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m16_wind.png", dpi=150)
    plt.close(fig)


def m17_long() -> None:
    """Left: the snapshot chosen at half and at full budget. Right: every snapshot of the longer runs, in wind and in calm air."""
    try:
        import long_training as m17
        import long_training_posthoc as post
        arms, _, picks = post.load()
        assert all(v is not None for v in arms.values())
    except (FileNotFoundError, KeyError, AssertionError, TypeError):
        print("  (no longer-training results yet, skipping m17_long)")
        return
    dense, calm, in_range, strong, _, long_lag = m17.TARGETS
    test = arms[m17.NEW]["test"]
    shown = [(in_range, "density 0.15\nwind 10%"), (calm, "density 0.80\ncalm"), (dense, "density 0.80\nwind 10%"),
             (strong, "density 0.80\nwind 20%"), (long_lag, "density 0.80\ncalm, 110 ms")]
    fig, (left, right) = plt.subplots(1, 2, figsize=(10.4, 4.0), gridspec_kw={"width_ratios": [1.25, 1]})
    x = np.arange(len(shown))
    for j, (group, colour, label) in enumerate(((m17.HALF, "grey", "chosen from the first 2.6 million steps"),
                                                (m17.FULL, GREEN, "chosen from all 5.2 million steps"))):
        pick = picks[group]["Chosen"]
        per_run = np.array([test[t][np.arange(len(pick)), pick] for t, _ in shown])
        means, errs = per_run.mean(axis=1), per_run.std(axis=1, ddof=1) / np.sqrt(per_run.shape[1])
        left.bar(x + (j - 0.5) * 0.36, means, 0.36, yerr=errs, color=colour, label=label, error_kw={"lw": 1, "capsize": 2})
        for xi, v, e in zip(x, means, errs):
            left.text(xi + (j - 0.5) * 0.36, v + e + 2, f"{v:.0f}", ha="center", fontsize=7.5)
    left.set_xticks(x)
    left.set_xticklabels([label for _, label in shown], fontsize=8)
    left.set_ylim(0, 116)
    left.set_yticks(range(0, 101, 20))
    left.set_ylabel("success (%)")
    left.set_title("The snapshot chosen from each run, 70 ms of motor lag unless stated", fontsize=9.5)
    left.legend(fontsize=7.5, loc="lower center", ncol=2, bbox_to_anchor=(0.5, -0.36), frameon=False, columnspacing=1.0)
    left.grid(axis="y", alpha=0.25)
    k = np.arange(1, test[dense].shape[1] + 1)
    right.fill_between(k, test[dense].min(axis=0), test[dense].max(axis=0), color=GREEN, alpha=0.15, lw=0, label="lowest to highest run, in wind")
    right.plot(k, test[dense].mean(axis=0), color=GREEN, marker="o", ms=3.5, lw=1.5, label="wind at 10% of weight, mean")
    right.plot(k, test[calm].mean(axis=0), color="grey", lw=1.2, ls="--", label="calm air, mean")
    right.axvline(10.5, color="black", lw=0.8, ls=":")
    right.text(10.3, 3, "old budget", ha="right", fontsize=7.5)
    right.set_xticks(range(2, 21, 2))
    right.set_xlabel("snapshot (one every 260,000 training steps)", fontsize=8.5)
    right.set_ylabel("success at density 0.80, 70 ms of lag (%)", fontsize=8.5)
    right.set_ylim(0, 100)
    right.set_title("Every snapshot of the ten longer runs", fontsize=9.5)
    right.legend(fontsize=7.5, loc="upper left", frameon=False)
    right.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m17_long.png", dpi=150)
    plt.close(fig)


def m18_sense() -> None:
    """Left: each group in calm air and in two winds. Right: success in wind for every snapshot during training."""
    try:
        import sense_wind as m18
        import sense_wind_posthoc as post
        arms, _, picks = post.load()
        assert all(v is not None for v in arms.values())
    except (FileNotFoundError, KeyError, AssertionError, TypeError):
        print("  (no wind-sensing results yet, skipping m18_sense)")
        return
    styles = {m18.BASE: ("grey", "nothing added (20 runs)"), m18.HISTORY: (GREEN, "velocity history (10 runs)"),
              m18.SHOWN: (ORANGE, "told the wind, a diagnostic (10 runs)")}
    dense, calm, _, strong, _, _ = m18.TARGETS
    shown = [(calm, "calm air"), (dense, "wind 10% of weight"), (strong, "wind 20% of weight")]
    fig, (left, right) = plt.subplots(1, 2, figsize=(10.4, 4.0), gridspec_kw={"width_ratios": [1.2, 1]})
    x = np.arange(len(shown))
    for j, (arm, (colour, label)) in enumerate(styles.items()):
        pick = picks[arm]["Chosen"]
        per_run = np.array([arms[arm]["test"][t][np.arange(len(pick)), pick] for t, _ in shown])
        means, errs = per_run.mean(axis=1), per_run.std(axis=1, ddof=1) / np.sqrt(per_run.shape[1])
        left.bar(x + (j - 1) * 0.27, means, 0.27, yerr=errs, color=colour, label=label, error_kw={"lw": 1, "capsize": 2})
        for xi, v, e in zip(x, means, errs):
            left.text(xi + (j - 1) * 0.27, v + e + 2, f"{v:.0f}", ha="center", fontsize=7.5)
        right.plot(range(1, 11), arms[arm]["test"][dense].mean(axis=0), color=colour, marker="o", ms=3.5, lw=1.5, label=label.split(" (")[0])
    left.set_xticks(x)
    left.set_xticklabels([label for _, label in shown], fontsize=8.5)
    left.set_ylim(0, 100)
    left.set_yticks(range(0, 101, 20))
    left.set_ylabel("success at density 0.80 (%)")
    left.set_title("The snapshot chosen from each run, 70 ms of motor lag", fontsize=9.5)
    left.legend(fontsize=7.5, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.30), frameon=False, columnspacing=1.0)
    left.grid(axis="y", alpha=0.25)
    right.set_xticks(range(1, 11))
    right.set_xlabel("snapshot (one every 260,000 training steps)", fontsize=8.5)
    right.set_ylabel("success at density 0.80, wind 10% (%)", fontsize=8.5)
    right.set_ylim(0, 100)
    right.set_title("Every snapshot, mean over the runs of each group", fontsize=9.5)
    right.legend(fontsize=7.5, loc="lower right", frameon=False)
    right.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m18_sense.png", dpi=150)
    plt.close(fig)


def m19_estimate() -> None:
    """Left: success against wind strength for every wind input and the two reference groups. Right: estimate error against what it costs."""
    try:
        import estimate_wind as m19
        policies = m19.chosen_policies()
        table, rows = m19.load(ROOT / "results" / "estimate_wind", policies)
        assert table is not None
    except (FileNotFoundError, KeyError, AssertionError, TypeError):
        print("  (no wind-estimate results yet, skipping m19_estimate)")
        return
    cells = [m19.CALM, m19.WIND10, m19.WIND20]
    lines = [((m19.BASE, m19.PLAIN), "grey", "-", "o", "ordinary (20 policies)"),
             ((m19.HISTORY, m19.PLAIN), GREEN, "-", "o", "velocity history (10)"),
             ((m19.TOLD, m19.TRUTH), ORANGE, "--", "s", "told the true wind (10), a ceiling"),
             ((m19.TOLD, m19.EXACT), BLUE, "-", "s", "estimate, exact velocity"),
             ((m19.TOLD, m19.NOISE2), BLUE, "-", "^", "estimate, velocity error 0.02 m/s"),
             ((m19.TOLD, m19.NOISE5), BLUE, ":", "v", "estimate, velocity error 0.05 m/s"),
             ((m19.TOLD, m19.BLANK), RED, "-", "x", "told nothing")]
    fig, (left, right) = plt.subplots(1, 2, figsize=(10.4, 4.2), gridspec_kw={"width_ratios": [1.25, 1]})
    for key, colour, style, marker, label in lines:
        y = [table[key][c].mean() for c in cells]
        left.plot([0, 10, 20], y, color=colour, ls=style, marker=marker, ms=4.5, lw=1.5, label=label)
    left.set_xticks([0, 10, 20])
    left.set_xticklabels(["calm air", "wind 10%", "wind 20%"], fontsize=8.5)
    left.set_xlim(-2, 22)
    left.set_ylim(0, 100)
    left.set_ylabel("success at density 0.80 (%)")
    left.set_title("Same forests, 70 ms of motor lag, wind as a share of weight", fontsize=9.5)
    left.legend(fontsize=7, loc="lower left", frameon=False)
    left.grid(alpha=0.25)
    told = [n for n, _ in policies[m19.TOLD]]
    marks = {m19.CALM: "o", m19.WIND10: "s", m19.WIND20: "^", m19.LAG110: "D"}
    colours = {m19.EXACT: BLUE, m19.NOISE2: "#9467bd", m19.NOISE5: BROWN}
    for mode, colour in colours.items():
        for cell, marker in marks.items():
            err = np.mean([rows[(f"{n} [{mode}]", cell)]["wind_error"] for n in told])
            diff = table[(m19.TOLD, mode)][cell] - table[(m19.TOLD, m19.TRUTH)][cell]
            right.errorbar(err, diff.mean(), yerr=diff.std(ddof=1) / np.sqrt(len(diff)), color=colour, marker=marker, ms=5, lw=1, capsize=2)
    right.axhline(0, color="black", lw=0.8)
    for mode, colour in colours.items():
        right.plot([], [], color=colour, marker="o", ls="", label=m19.INPUT_LABEL[mode].replace("estimate, ", ""))
    for cell, marker in marks.items():
        right.plot([], [], color="grey", marker=marker, ls="", label=cell.split(", ", 1)[1])
    right.set_xlabel("mean error of the estimate (share of weight)", fontsize=8.5)
    right.set_ylabel("success against the true wind (points)", fontsize=8.5)
    right.set_title("What the error costs, same policies and forests", fontsize=9.5)
    right.legend(fontsize=6.8, loc="lower left", frameon=False, ncol=2)
    right.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m19_estimate.png", dpi=150)
    plt.close(fig)


def m20_both() -> None:
    """Left: each group in calm air and two winds, with the estimate as wind input. Right: the wind-input groups in a 20% wind by what fills the input."""
    try:
        import both_inputs as m20
        import both_inputs_posthoc as post
        _, _, _, s = post.load()
    except (FileNotFoundError, KeyError, AssertionError, TypeError):
        print("  (no both-inputs results yet, skipping m20_both)")
        return
    styles = {m20.ORDINARY: ("grey", "-", "o", "ordinary (20 runs)"), m20.HISTORY: (GREEN, "-", "o", "velocity history (10)"),
              m20.TOLD: (ORANGE, "--", "s", "wind input, trained on the truth (10)"),
              m20.BOTH_TRUTH: (BLUE, "-", "D", "both, trained on the truth (10)"),
              m20.BOTH_EST: ("#9467bd", "-", "^", "both, trained on the estimate (10)")}
    fig, (left, right) = plt.subplots(1, 2, figsize=(10.4, 4.3), gridspec_kw={"width_ratios": [1.1, 1]})
    for g, (colour, style, marker, label) in styles.items():
        y = [s[g][c].mean() for c in (m20.CALM, m20.W10, m20.W20)]
        e = [s[g][c].std(ddof=1) / np.sqrt(len(s[g][c])) for c in (m20.CALM, m20.W10, m20.W20)]
        left.errorbar([0, 10, 20], y, yerr=e, color=colour, ls=style, marker=marker, ms=4.5, lw=1.5, capsize=2, label=label)
    left.set_xticks([0, 10, 20])
    left.set_xticklabels(["calm air", "wind 10%", "wind 20%"], fontsize=8.5)
    left.set_xlim(-2, 22)
    left.set_ylim(0, 100)
    left.set_ylabel("success at density 0.80 (%)")
    left.set_title("Wind input filled by the estimate (0.02 m/s), 70 ms of lag", fontsize=9.5)
    left.legend(fontsize=7, loc="lower left", frameon=False)
    left.grid(alpha=0.25)
    inputs = [(m20.W20_TRUTH, "true wind"), (m20.W20, "estimate\n0.02 m/s"), (m20.W20_EST5, "estimate\n0.05 m/s"), (m20.W20_BLANK, "blank")]
    x = np.arange(len(inputs))
    for j, g in enumerate((m20.TOLD, m20.BOTH_TRUTH, m20.BOTH_EST)):
        colour, _, _, label = styles[g]
        means = [s[g][c].mean() for c, _ in inputs]
        errs = [s[g][c].std(ddof=1) / np.sqrt(len(s[g][c])) for c, _ in inputs]
        right.bar(x + (j - 1) * 0.26, means, 0.26, yerr=errs, color=colour, label=label.split(" (")[0], error_kw={"lw": 1, "capsize": 2})
    for g, ls in ((m20.HISTORY, "-"), (m20.ORDINARY, "--")):
        right.axhline(s[g][m20.W20].mean(), color=styles[g][0], ls=ls, lw=1.2, label=styles[g][3].split(" (")[0] + " (no wind input)")
    right.set_xticks(x)
    right.set_xticklabels([l for _, l in inputs], fontsize=8.5)
    right.set_ylim(0, 100)
    right.set_ylabel("success at density 0.80, wind 20% (%)", fontsize=8.5)
    right.set_title("What fills the wind input, same forests", fontsize=9.5)
    right.legend(fontsize=6.8, loc="upper right", frameon=False)
    right.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m20_both.png", dpi=150)
    plt.close(fig)


def m21_blank() -> None:
    """Left: the three both-input groups and velocity history across the four averaged conditions. Right: average with an input, run by run."""
    try:
        import blank_training as m21
        import blank_training_posthoc as post
        import both_inputs as m20
        _, _, _, _, s = post.load()
    except (FileNotFoundError, KeyError, AssertionError, TypeError):
        print("  (no blank-training results yet, skipping m21_blank)")
        return
    styles = {
        m20.HISTORY: (GREEN, "-", "o", "velocity history"),
        m20.BOTH_EST: ("#9467bd", "-", "^", "both, trained on the estimate"),
        m21.TB: (ORANGE, "-", "s", "both, truth with blank flights"),
        m20.BOTH_TRUTH: (BLUE, "-", "D", "both, trained on the truth"),
    }
    conds = [(m20.CALM, "calm air"), (m20.W10, "wind 10%"), (m20.W20, "wind 20%"), (m20.LAG110, "wind 10%\n110 ms")]
    fig, (left, right) = plt.subplots(1, 2, figsize=(10.4, 4.2), gridspec_kw={"width_ratios": [1.2, 1]})
    x = np.arange(len(conds))
    order = (m20.HISTORY, m20.BOTH_EST, m21.TB, m20.BOTH_TRUTH)
    for j, g in enumerate(order):
        colour, _, _, label = styles[g]
        means = [s[g][c].mean() for c, _ in conds]
        errs = [s[g][c].std(ddof=1) / np.sqrt(len(s[g][c])) for c, _ in conds]
        left.bar(x + (j - 1.5) * 0.2, means, 0.2, yerr=errs, color=colour, label=label, error_kw={"lw": 1, "capsize": 2})
    left.set_xticks(x)
    left.set_xticklabels([l for _, l in conds], fontsize=8.5)
    left.set_ylim(0, 100)
    left.set_ylabel("success at density 0.80 (%)")
    left.set_title("Four conditions in the average, estimate at 0.02 m/s", fontsize=9.5)
    left.legend(fontsize=7, loc="upper center", ncol=2, bbox_to_anchor=(0.5, -0.18), frameon=False)
    left.grid(axis="y", alpha=0.25)

    rng = np.random.default_rng(0)
    for i, g in enumerate(order):
        colour, _, marker, label = styles[g]
        vals = s[g]["average"]
        mean = vals.mean()
        err = vals.std(ddof=1) / np.sqrt(len(vals))
        right.scatter(i + rng.uniform(-0.14, 0.14, len(vals)), vals, color=colour, marker=marker, s=26, alpha=0.75, zorder=3)
        right.errorbar(i, mean, yerr=err, color="black", marker="_", ms=14, mew=2, lw=1.4, capsize=3, zorder=4)
        right.text(i, 92.5, f"{mean:.1f}", ha="center", fontsize=8.5, color=colour, fontweight="bold")
    right.set_xticks(range(len(order)))
    right.set_xticklabels(["velocity\nhistory", "both,\nestimate", "both, truth\n+ blank", "both,\ntruth"], fontsize=8.5)
    right.set_ylim(40, 98)
    right.set_ylabel("average with an input (%)", fontsize=8.5)
    right.set_title("Each run's average over the four conditions", fontsize=9.5)
    right.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m21_blank.png", dpi=150)
    plt.close(fig)


def m22_drag_accel() -> None:
    """Left: drag+IMU across calm, 10%, 20% wind and 20% no-drag. Right: failure modes in 20% wind with drag."""
    try:
        import drag_accel as m22
        import drag_accel_posthoc as post
        _, s, _ = post.load()
    except (FileNotFoundError, KeyError, AssertionError, TypeError):
        print("  (no drag-accel results yet, skipping m22_drag_accel)")
        return
    styles = {
        m22.HISTORY: (GREEN, "velocity history"),
        m22.BOTH_EST: ("#9467bd", "both, trained on the estimate"),
        m22.TRUTH_BLANK: (ORANGE, "both, truth with blank flights"),
        m22.BOTH_TRUTH: (BLUE, "both, trained on the truth"),
    }
    fig, (left, right) = plt.subplots(1, 2, figsize=(10.6, 4.4), gridspec_kw={"width_ratios": [1.05, 1.25]})
    conds = [
        (m22.CALM_DRAG, "calm\ndrag"),
        (m22.W10_DRAG, "wind 10%\ndrag"),
        (m22.W20_DRAG, "wind 20%\ndrag"),
        (m22.W20_NODRAG, "wind 20%\nno drag"),
    ]
    x = np.arange(len(conds))
    for j, g in enumerate(m22.GROUPS):
        colour, label = styles[g]
        means = [s[g][c].mean() for c, _ in conds]
        errs = [s[g][c].std(ddof=1) / np.sqrt(len(s[g][c])) for c, _ in conds]
        left.bar(x + (j - 1.5) * 0.2, means, 0.2, yerr=errs, color=colour, label=label, error_kw={"lw": 1, "capsize": 2})
    left.set_xticks(x)
    left.set_xticklabels([l for _, l in conds], fontsize=8.5)
    left.set_ylim(0, 100)
    left.set_ylabel("success at density 0.80 (%)")
    left.set_title("IMU accelerometer estimate with and without drag", fontsize=9.5)
    left.legend(fontsize=7, loc="upper center", ncol=2, bbox_to_anchor=(0.5, -0.18), frameon=False)
    left.grid(axis="y", alpha=0.25)

    modes = [
        (m22.W20_EXACT, "exact\naccel"),
        (m22.W20_DRAG, "IMU\nestimate"),
        (m22.W20_FROZEN, "frozen\nat 1.0 s"),
        (m22.W20_MIDBLANK, "blank\nat 1.5 s"),
        (m22.W20_BLANK, "blank\nall flight"),
        (m22.W20_FLIPPED, "flipped\n(-IMU)"),
    ]
    xm = np.arange(len(modes))
    for j, g in enumerate(m22.WIND_GROUPS):
        colour, label = styles[g]
        means = [s[g][c].mean() for c, _ in modes]
        errs = [s[g][c].std(ddof=1) / np.sqrt(len(s[g][c])) for c, _ in modes]
        right.bar(xm + (j - 1) * 0.26, means, 0.26, yerr=errs, color=colour, label=label, error_kw={"lw": 1, "capsize": 2})
    right.axhline(s[m22.HISTORY][m22.W20_DRAG].mean(), color=GREEN, ls="--", lw=1.3, label="velocity history (no wind input)")
    right.set_xticks(xm)
    right.set_xticklabels([l for _, l in modes], fontsize=8)
    right.set_ylim(0, 100)
    right.set_ylabel("success at density 0.80, wind 20%, drag (%)", fontsize=8.5)
    right.set_title("Estimator failure modes in 20% wind with drag", fontsize=9.5)
    right.legend(fontsize=7, loc="upper right", frameon=False)
    right.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m22_drag_accel.png", dpi=150)
    plt.close(fig)


def m23_lr_decay() -> None:
    """Left: snapshot-by-snapshot learning curves (1 to 20) for constant_lr vs linear_lr. Right: chosen vs last snapshot."""
    try:
        import long_training as m17
        import lr_decay_posthoc as post
        lin, _, const, _ = post.load()
    except (FileNotFoundError, KeyError, AssertionError, TypeError):
        print("  (no lr-decay results yet, skipping m23_lr_decay)")
        return
    fig, (left, right) = plt.subplots(1, 2, figsize=(10.6, 4.3), gridspec_kw={"width_ratios": [1.3, 1]})
    k = np.arange(1, 21)
    for grp, colour, label in ((const, "grey", "constant LR (M17)"), (lin, GREEN, "linear LR decay")):
        m_w = grp["dense"].mean(axis=0)
        e_w = grp["dense"].std(axis=0, ddof=1) / np.sqrt(len(grp["dense"]))
        left.fill_between(k, m_w - e_w, m_w + e_w, color=colour, alpha=0.15, lw=0)
        left.plot(k, m_w, color=colour, marker="o", ms=3.2, lw=1.6, label=f"{label}, wind 10%")
        left.plot(k, grp["calm"].mean(axis=0), color=colour, ls="--", lw=1.2, label=f"{label}, calm")
    left.axvline(10.5, color="black", lw=0.8, ls=":")
    left.text(10.7, 5, "second half", fontsize=7.5, ha="left")
    left.set_xticks(range(2, 21, 2))
    left.set_xlabel("snapshot (one every 260,000 training steps)", fontsize=8.5)
    left.set_ylabel("success at density 0.80, 70 ms lag (%)", fontsize=8.5)
    left.set_ylim(0, 100)
    left.set_title("Mean of ten runs across training", fontsize=9.5)
    left.legend(fontsize=7, loc="lower right", frameon=False)
    left.grid(alpha=0.25)

    conds = [(m17.DENSE, "wind 10%"), (m17.CALM, "calm air"), (m17.STRONG, "wind 20%"), (m17.LONG_LAG, "calm\n110 ms")]
    x = np.arange(len(conds))
    bars = [
        (const, "Last snapshot", "#b0b0b0", "constant LR, last"),
        (const, "Chosen", "grey", "constant LR, chosen"),
        (lin, "Last snapshot", "#8fd18f", "linear LR, last"),
        (lin, "Chosen", GREEN, "linear LR, chosen"),
    ]
    for j, (grp, rule, colour, label) in enumerate(bars):
        means = [grp["kept"][rule][c].mean() for c, _ in conds]
        errs = [grp["kept"][rule][c].std(ddof=1) / np.sqrt(len(grp["kept"][rule][c])) for c, _ in conds]
        right.bar(x + (j - 1.5) * 0.2, means, 0.2, yerr=errs, color=colour, label=label, error_kw={"lw": 1, "capsize": 2})
    right.set_xticks(x)
    right.set_xticklabels([l for _, l in conds], fontsize=8.5)
    right.set_ylim(0, 100)
    right.set_ylabel("success at density 0.80 (%)", fontsize=8.5)
    right.set_title("Last snapshot vs chosen snapshot", fontsize=9.5)
    right.legend(fontsize=7, loc="upper center", ncol=2, bbox_to_anchor=(0.5, -0.18), frameon=False)
    right.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m23_lr_decay.png", dpi=150)
    plt.close(fig)


def m24_wind_monitor() -> None:
    """Left: both_estimate unmonitored vs monitored across normal air and four faults. Right: both_truth."""
    try:
        import wind_monitor as m24
        policies = m24.chosen_policies()
        loaded, _ = m24.load(ROOT / "results" / "wind_monitor", policies)
        if loaded is None:
            raise FileNotFoundError
        s, trips = loaded
    except (FileNotFoundError, KeyError, AssertionError, TypeError):
        print("  (no wind-monitor results yet, skipping m24_wind_monitor)")
        return
    conds = [
        ("calm", m24.CALM_RAW, m24.CALM_MON),
        ("wind 20%", m24.W20_RAW, m24.W20_MON),
        ("flipped\n(-imu)", m24.FLIP_RAW, m24.FLIP_MON),
        ("large bias\n(+0.30)", m24.BIAS_RAW, m24.BIAS_MON),
        ("mid-flip\n(1.5 s)", m24.MFLIP_RAW, m24.MFLIP_MON),
        ("frozen\n(1.0 s)", m24.FRZ_RAW, m24.FRZ_MON),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.4), sharey=True)
    x = np.arange(len(conds))
    w = 0.36
    for ax, g, title in (
        (axes[0], m24.BOTH_EST, "both, trained on the estimate"),
        (axes[1], m24.BOTH_TRUTH, "both, trained on the truth"),
    ):
        raw_m = [s[g][r].mean() for _, r, _ in conds]
        raw_e = [s[g][r].std(ddof=1) / np.sqrt(len(s[g][r])) for _, r, _ in conds]
        mon_m = [s[g][m].mean() for _, _, m in conds]
        mon_e = [s[g][m].std(ddof=1) / np.sqrt(len(s[g][m])) for _, _, m in conds]
        tr = [trips[g][m].mean() for _, _, m in conds]

        ax.bar(x - w / 2, raw_m, w, yerr=raw_e, color="#9a9a9a", label="unmonitored", error_kw={"lw": 1, "capsize": 2})
        ax.bar(x + w / 2, mon_m, w, yerr=mon_e, color=GREEN, label="monitored", error_kw={"lw": 1, "capsize": 2})
        blank_lvl = s[g][m24.W20_BLANK].mean()
        ax.axhline(blank_lvl, color="#c44e52", ls="--", lw=1.1, label=f"blank floor ({blank_lvl:.1f}%)")
        hist_lvl = s[m24.HISTORY][m24.W20_RAW].mean()
        ax.axhline(hist_lvl, color="#4c72b0", ls=":", lw=1.1, label=f"history, wind 20% ({hist_lvl:.1f}%)")
        for i, (mval, merr, tval) in enumerate(zip(mon_m, mon_e, tr)):
            ax.text(x[i] + w / 2, mval + merr + 1.8, f"{tval:.0f}%", ha="center", va="bottom", fontsize=7.2, color="#1f4d1f")
        ax.set_xticks(x)
        ax.set_xticklabels([l for l, _, _ in conds], fontsize=8)
        ax.set_ylim(0, 100)
        ax.set_title(title, fontsize=9.5)
        ax.grid(axis="y", alpha=0.25)
    axes[0].set_ylabel("success at density 0.80, drag 0.25 s^-1 (%)", fontsize=8.5)
    axes[0].legend(fontsize=7.3, loc="upper right", frameon=False)
    fig.text(0.5, 0.01, "Green labels above monitored bars show monitor trip rate (% of flights).", ha="center", fontsize=7.5, color="#333333")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(FIG / "m24_wind_monitor.png", dpi=150)
    plt.close(fig)


def m25_unified_recipe() -> None:
    """Left: 4-condition drag+IMU comparison across groups. Right: 20% wind fault resilience (IMU, blank, flip+monitor)."""
    try:
        import unified_recipe as m25
        seeds = [15000 + 100 * i for i in range(10)]
        bases = m25.base_policies()
        data, _ = m25.load_all(ROOT / "results" / "unified_recipe", seeds, 20, bases)
        if data is None:
            raise FileNotFoundError
    except (FileNotFoundError, KeyError, AssertionError, TypeError):
        print("  (no unified-recipe results yet, skipping m25_unified_recipe)")
        return
    uni, base = data["uni"], data["base"]
    fig, (left, right) = plt.subplots(1, 2, figsize=(11.2, 4.4), gridspec_kw={"width_ratios": [1.35, 1]}, sharey=True)

    conds = [
        (m25.T_CALM, "calm"),
        (m25.T_W10, "wind 10%"),
        (m25.T_W20, "wind 20%"),
        (m25.T_LAG110, "wind 10%\n110 ms"),
    ]
    groups_l = [
        (base[m25.HISTORY], "#9a9a9a", "history (M18)"),
        (base[m25.BOTH_EST], "#4c72b0", "both_estimate (M20)"),
        (base[m25.BOTH_TRUTH], "#dd8452", "both_truth (M20)"),
        (uni["Chosen"], "#8fd18f", "unified, chosen"),
        (uni["Last snapshot"], GREEN, "unified, last"),
    ]
    x = np.arange(len(conds))
    w = 0.16
    for j, (d, colour, label) in enumerate(groups_l):
        means = [d[c].mean() for c, _ in conds]
        errs = [d[c].std(ddof=1) / np.sqrt(len(d[c])) for c, _ in conds]
        left.bar(x + (j - 2) * w, means, w, yerr=errs, color=colour, label=label, error_kw={"lw": 0.9, "capsize": 2})
    left.set_xticks(x)
    left.set_xticklabels([l for _, l in conds], fontsize=8.5)
    left.set_ylim(0, 100)
    left.set_ylabel("success at density 0.80, drag 0.25 s^-1 (%)", fontsize=8.5)
    left.set_title("Sealed test: four drag+IMU conditions", fontsize=9.5)
    left.legend(fontsize=7.0, loc="lower left", frameon=True, framealpha=0.9)
    left.grid(axis="y", alpha=0.25)

    r_conds = [
        (m25.T_W20, "wind 20%\nIMU"),
        (m25.T_BLANK, "wind 20%\nblank"),
        (m25.T_FLIP_MON, "wind 20%\nflip + monitor"),
    ]
    groups_r = [
        (base[m25.BOTH_EST], "#4c72b0", "both_estimate (M20)"),
        (base[m25.BOTH_TRUTH], "#dd8452", "both_truth (M20)"),
        (uni["Last snapshot"], GREEN, "unified, last"),
    ]
    xr = np.arange(len(r_conds))
    wr = 0.24
    for j, (d, colour, label) in enumerate(groups_r):
        means = [d[c].mean() for c, _ in r_conds]
        errs = [d[c].std(ddof=1) / np.sqrt(len(d[c])) for c, _ in r_conds]
        right.bar(xr + (j - 1) * wr, means, wr, yerr=errs, color=colour, label=label, error_kw={"lw": 0.9, "capsize": 2})
    hist_w20 = base[m25.HISTORY][m25.T_W20].mean()
    right.axhline(hist_w20, color="#9a9a9a", ls="--", lw=1.1, label=f"history, wind 20% ({hist_w20:.1f}%)")
    right.set_xticks(xr)
    right.set_xticklabels([l for _, l in r_conds], fontsize=8.5)
    right.set_title("20% wind fallback and monitor compatibility", fontsize=9.5)
    right.legend(fontsize=7.2, loc="upper right", frameon=True, framealpha=0.9)
    right.grid(axis="y", alpha=0.25)

    fig.tight_layout()
    fig.savefig(FIG / "m25_unified_recipe.png", dpi=150)
    plt.close(fig)


def m26_velocity_noise() -> None:
    """Left: calm air across exact, noisy and biased velocity for unified, history and linear_lr. Right: wind 20%."""
    try:
        import velocity_noise as m26
        policies = m26.chosen_policies()
        s, _ = m26.load(ROOT / "results" / "velocity_noise", policies)
        if s is None:
            raise FileNotFoundError
    except (FileNotFoundError, KeyError, AssertionError, TypeError):
        print("  (no velocity-noise results yet, skipping m26_velocity_noise)")
        return
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.3), sharey=True)
    x = np.arange(5)
    labels = ["exact", "noise\n0.05", "noise\n0.15", "noise\n0.30", "0.05 +\nbias 0.10"]
    styles = [
        (m26.UNIFIED, GREEN, "o", "unified (8-vel + IMU)"),
        (m26.LINEAR_LR, "#4c72b0", "s", "linear_lr (1-vel)"),
        (m26.HISTORY, "#dd8452", "^", "history (8-vel)"),
    ]
    panels = [
        (axes[0], "Calm air (density 0.80, drag 0.25 s^-1)", (m26.CALM_EXACT, m26.CALM_N05, m26.CALM_N15, m26.CALM_N30, m26.CALM_BIAS)),
        (axes[1], "Wind 20% (density 0.80, drag 0.25 s^-1)", (m26.W20_EXACT, m26.W20_N05, m26.W20_N15, m26.W20_N30, m26.W20_BIAS)),
    ]
    for ax, title, cells in panels:
        for g, colour, marker, label in styles:
            means = np.array([s[g][c].mean() for c in cells])
            errs = np.array([s[g][c].std(ddof=1) / np.sqrt(len(s[g][c])) for c in cells])
            # Plot zero-mean sweep (indices 0..3) as connected line, and bias (index 4) as distinct marker
            ax.errorbar(x[:4], means[:4], yerr=errs[:4], color=colour, marker=marker, ms=5.5, lw=1.7, capsize=2.5, label=label)
            ax.errorbar([x[4]], [means[4]], yerr=[errs[4]], color=colour, marker=marker, ms=6.5, lw=0, capsize=2.5)
        ax.axvline(3.5, color="#888888", ls=":", lw=0.9)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=8.2)
        ax.set_ylim(30, 100)
        ax.set_title(title, fontsize=9.5)
        ax.grid(axis="y", alpha=0.25)
    axes[0].set_ylabel("success at density 0.80 (%)", fontsize=8.5)
    axes[1].legend(fontsize=7.6, loc="lower left", frameon=True, framealpha=0.9)
    fig.tight_layout()
    fig.savefig(FIG / "m26_velocity_noise.png", dpi=150)
    plt.close(fig)


def m27_wind_fallback() -> None:
    """Left: unified across primary accelerometer faults (unmonitored vs blank vs reference fallback). Right: reference-fault collapse and both_estimate continuity."""
    try:
        import wind_fallback as m27
        policies = m27.chosen_policies()
        loaded, _ = m27.load(ROOT / "results" / "wind_fallback", policies)
        if loaded is None:
            raise FileNotFoundError
        s, _ = loaded
    except (FileNotFoundError, KeyError, AssertionError, TypeError):
        print("  (no wind-fallback results yet, skipping m27_wind_fallback)")
        return
    u, be = s[m27.UNIFIED], s[m27.BOTH_EST]
    fig, (left, right) = plt.subplots(1, 2, figsize=(11.4, 4.5), gridspec_kw={"width_ratios": [1.45, 1]}, sharey=True)

    # Left panel: unified primary faults
    p_conds = [
        ("flipped\n(-imu)", m27.FLIP_RAW, m27.FLIP_BLANK, m27.FLIP_REF),
        ("large bias\n(+0.30)", m27.BIAS_RAW, m27.BIAS_BLANK, m27.BIAS_REF),
        ("mid-flip\n(1.5 s)", None, m27.MFLIP_BLANK, m27.MFLIP_REF),
        ("frozen\n(1.0 s)", m27.FRZ_RAW, m27.FRZ_BLANK, m27.FRZ_REF),
        ("flipped +\nref 0.05", m27.FLIP_RAW, m27.FLIP_BLANK, m27.FLIP_NOISY_REF),
    ]
    x = np.arange(len(p_conds))
    w = 0.25
    for i, (_, raw_c, blk_c, ref_c) in enumerate(p_conds):
        if raw_c is not None:
            m = u[raw_c].mean()
            e = u[raw_c].std(ddof=1) / np.sqrt(len(u[raw_c]))
            left.bar(x[i] - w, m, w, yerr=e, color="#9a9a9a", label="unmonitored" if i == 0 else None, error_kw={"lw": 0.9, "capsize": 2})
        mb = u[blk_c].mean()
        eb = u[blk_c].std(ddof=1) / np.sqrt(len(u[blk_c]))
        left.bar(x[i], mb, w, yerr=eb, color=ORANGE, label="blank fallback (M24)" if i == 0 else None, error_kw={"lw": 0.9, "capsize": 2})
        mr = u[ref_c].mean()
        er = u[ref_c].std(ddof=1) / np.sqrt(len(u[ref_c]))
        left.bar(x[i] + w, mr, w, yerr=er, color=GREEN, label="reference fallback (M27)" if i == 0 else None, error_kw={"lw": 0.9, "capsize": 2})
    norm_u = u[m27.W20_RAW].mean()
    left.axhline(norm_u, color="#333333", ls="--", lw=1.1, label=f"normal 20% wind IMU ({norm_u:.1f}%)")
    left.set_xticks(x)
    left.set_xticklabels([l for l, *_ in p_conds], fontsize=8.2)
    left.set_ylim(0, 100)
    left.set_ylabel("success at density 0.80, wind 20%, drag (%)", fontsize=8.5)
    left.set_title("unified: primary accelerometer faults", fontsize=9.5)
    left.legend(fontsize=7.3, loc="upper right", frameon=True, framealpha=0.9)
    left.grid(axis="y", alpha=0.25)

    # Right panel: honest failure mode (ref flipped) + both_estimate continuity
    r_conds = [
        ("unified:\nref flipped\n(-vel)", u, m27.W20_RAW, m27.REFFLIP_BLANK, m27.REFFLIP_REF),
        ("both_est:\nflipped\n(-imu)", be, None, m27.FLIP_BLANK, m27.FLIP_REF),
        ("both_est:\nlarge bias\n(+0.30)", be, m27.BIAS_RAW, m27.BIAS_BLANK, m27.BIAS_REF),
    ]
    xr = np.arange(len(r_conds))
    for i, (_, grp, raw_c, blk_c, ref_c) in enumerate(r_conds):
        if raw_c is not None:
            m = grp[raw_c].mean()
            e = grp[raw_c].std(ddof=1) / np.sqrt(len(grp[raw_c]))
            right.bar(xr[i] - w, m, w, yerr=e, color="#9a9a9a", error_kw={"lw": 0.9, "capsize": 2})
        mb = grp[blk_c].mean()
        eb = grp[blk_c].std(ddof=1) / np.sqrt(len(grp[blk_c]))
        right.bar(xr[i], mb, w, yerr=eb, color=ORANGE, error_kw={"lw": 0.9, "capsize": 2})
        mr = grp[ref_c].mean()
        er = grp[ref_c].std(ddof=1) / np.sqrt(len(grp[ref_c]))
        bar_col = RED if i == 0 else GREEN
        right.bar(xr[i] + w, mr, w, yerr=er, color=bar_col, label="ref fallback on ref fault" if i == 0 else None, error_kw={"lw": 0.9, "capsize": 2})
    right.axvline(0.5, color="#888888", ls=":", lw=1.0)
    right.set_xticks(xr)
    right.set_xticklabels([l for l, *_ in r_conds], fontsize=8.0)
    right.set_title("Reference fault risk vs M24 continuity", fontsize=9.5)
    right.legend(fontsize=7.3, loc="upper right", frameon=True, framealpha=0.9)
    right.grid(axis="y", alpha=0.25)

    fig.tight_layout()
    fig.savefig(FIG / "m27_wind_fallback.png", dpi=150)
    plt.close(fig)


def m28_wind_isolation() -> None:
    """Left: unified across primary, reference and dual faults (blank vs ref vs isolate). Right: isolation outcome breakdown (P/R/B/no-trip)."""
    try:
        import wind_isolation as m28
        policies = m28.chosen_policies()
        loaded, _ = m28.load(ROOT / "results" / "wind_isolation", policies)
        if loaded is None:
            raise FileNotFoundError
        s, trips, iso = loaded
    except (FileNotFoundError, KeyError, AssertionError, TypeError):
        print("  (no wind-isolation results yet, skipping m28_wind_isolation)")
        return
    u = s[m28.UNIFIED]
    iu = iso[m28.UNIFIED]
    tu = trips[m28.UNIFIED]

    fig, (left, right) = plt.subplots(1, 2, figsize=(11.8, 4.6), gridspec_kw={"width_ratios": [1.45, 1]})

    # Left panel: unified success across fault types
    conds = [
        ("flipped\n(-imu)", m28.FLIP_BLANK, m28.FLIP_REF, m28.FLIP_ISO, False),
        ("large bias\n(+0.30)", m28.BIAS_BLANK, None, m28.BIAS_ISO, False),
        ("mid-flip\n(1.5 s)", m28.MFLIP_BLANK, None, m28.MFLIP_ISO, False),
        ("frozen\n(1.0 s)", m28.FRZ_RAW, None, m28.FRZ_ISO, False),
        ("ref flipped\n(-vel)", m28.RFLIP_BLANK, m28.RFLIP_REF, m28.RFLIP_ISO, True),
        ("ref bias\n(+0.30)", None, m28.RBIAS_REF, m28.RBIAS_ISO, True),
        ("dual fault\n(-imu,+ref)", m28.DUAL_BLANK, None, m28.DUAL_ISO, False),
    ]
    x = np.arange(len(conds))
    w = 0.25
    seen_labels = set()

    def lbl(name: str) -> str | None:
        if name in seen_labels:
            return None
        seen_labels.add(name)
        return name

    for i, (_, blk_or_raw, ref_c, iso_c, ref_is_bad) in enumerate(conds):
        has_b = blk_or_raw is not None
        has_r = ref_c is not None
        if has_b and has_r:
            pb, pr, pi = x[i] - w, x[i], x[i] + w
        elif has_b and not has_r:
            pb, pr, pi = x[i] - w / 2, None, x[i] + w / 2
        else:
            pb, pr, pi = None, x[i] - w / 2, x[i] + w / 2

        if has_b:
            is_raw = blk_or_raw == m28.FRZ_RAW
            col = "#9a9a9a" if is_raw else ORANGE
            lab = lbl("unmonitored (frozen)") if is_raw else lbl("blank fallback")
            m = u[blk_or_raw].mean()
            e = u[blk_or_raw].std(ddof=1) / np.sqrt(len(u[blk_or_raw]))
            left.bar(pb, m, w, yerr=e, color=col, label=lab, error_kw={"lw": 0.9, "capsize": 2})
        if has_r:
            col = RED if ref_is_bad else BLUE
            lab = lbl("ref fallback (ref fault)") if ref_is_bad else lbl("ref fallback (primary fault)")
            m = u[ref_c].mean()
            e = u[ref_c].std(ddof=1) / np.sqrt(len(u[ref_c]))
            left.bar(pr, m, w, yerr=e, color=col, label=lab, error_kw={"lw": 0.9, "capsize": 2})
        mi = u[iso_c].mean()
        ei = u[iso_c].std(ddof=1) / np.sqrt(len(u[iso_c]))
        left.bar(pi, mi, w, yerr=ei, color=GREEN, label=lbl("isolate (M28)"), error_kw={"lw": 0.9, "capsize": 2})

    norm_u = u[m28.W20_RAW].mean()
    left.axhline(norm_u, color="#333333", ls="--", lw=1.1, label=f"normal 20% wind IMU ({norm_u:.1f}%)")
    left.axvline(3.5, color="#888888", ls=":", lw=1.0)
    left.axvline(5.5, color="#888888", ls=":", lw=1.0)
    left.set_xticks(x)
    left.set_xticklabels([c[0] for c in conds], fontsize=7.8)
    left.set_ylim(0, 108)
    left.set_yticks(range(0, 101, 20))
    left.set_ylabel("success at density 0.80, wind 20%, drag (%)", fontsize=8.5)
    left.set_title("unified: primary, reference and dual faults", fontsize=9.5)
    left.legend(fontsize=6.8, loc="upper right", frameon=True, framealpha=0.92, ncol=2)
    left.grid(axis="y", alpha=0.25)

    # Right panel: isolation outcome breakdown (stacked bars)
    iso_cells = [
        ("flipped\n(-imu)", m28.FLIP_ISO),
        ("large bias\n(+0.30)", m28.BIAS_ISO),
        ("mid-flip\n(1.5 s)", m28.MFLIP_ISO),
        ("frozen\n(1.0 s)", m28.FRZ_ISO),
        ("ref flipped\n(-vel)", m28.RFLIP_ISO),
        ("ref bias\n(+0.30)", m28.RBIAS_ISO),
        ("dual\nfault", m28.DUAL_ISO),
    ]
    xr = np.arange(len(iso_cells))
    p_vals = np.array([iu[c]["primary"].mean() for _, c in iso_cells])
    r_vals = np.array([iu[c]["reference"].mean() for _, c in iso_cells])
    b_vals = np.array([iu[c]["blank"].mean() for _, c in iso_cells])
    nt_vals = np.maximum(0.0, 100.0 - np.array([tu[c].mean() for _, c in iso_cells]))

    right.bar(xr, p_vals, 0.56, color=BLUE, label="kept primary (IMU)")
    right.bar(xr, r_vals, 0.56, bottom=p_vals, color=GREEN, label="kept reference (vel)")
    right.bar(xr, b_vals, 0.56, bottom=p_vals + r_vals, color=ORANGE, label="stayed blank")
    right.bar(xr, nt_vals, 0.56, bottom=p_vals + r_vals + b_vals, color="#cccccc", label="no trip")
    right.axvline(3.5, color="#666666", ls=":", lw=1.0)
    right.axvline(5.5, color="#666666", ls=":", lw=1.0)
    right.set_xticks(xr)
    right.set_xticklabels([l for l, _ in iso_cells], fontsize=7.6)
    right.set_ylim(0, 118)
    right.set_yticks(range(0, 101, 20))
    right.set_ylabel("share of flights (%)", fontsize=8.5)
    right.set_title("Arbiter isolation outcome (unified)", fontsize=9.5)
    right.legend(fontsize=7.0, loc="upper center", ncol=2, frameon=True, framealpha=0.92)
    right.grid(axis="y", alpha=0.25)

    fig.tight_layout()
    fig.savefig(FIG / "m28_wind_isolation.png", dpi=150)
    plt.close(fig)


def m29_dead_beam_flag() -> None:
    """Left: dead, frozen and blocked beam conditions across all three groups. Right: clean dense-forest penalty and flag-honesty check."""
    try:
        import dead_beam_flag as m29
        import dead_beam_flag_posthoc as post
        _, s, _ = post.load()
    except (FileNotFoundError, KeyError, AssertionError, TypeError):
        print("  (no dead-beam-flag results yet, skipping m29_dead_beam_flag)")
        return
    fl, uf, un = s[m29.FLAGGED], s[m29.UNFLAGGED], s[m29.UNIFIED]

    fig, (left, right) = plt.subplots(1, 2, figsize=(11.8, 4.5), gridspec_kw={"width_ratios": [1.55, 1]}, sharey=True)

    # Left panel: fault conditions
    l_conds = [
        ("left half\n0.15 calm", m29.LHALF_SP),
        ("right half\n0.15 calm", m29.RHALF_SP),
        ("centre 5\n0.15 calm", m29.C5_SP),
        ("centre 5\n0.50 w10", m29.C5_D50),
        ("left half\n0.50 w10", m29.LHALF_D50),
        ("frozen 5\n0.15 calm", m29.FRZ_SP),
        ("blocked 5\n0.15 w10", m29.BLK_SP),
    ]
    xl = np.arange(len(l_conds))
    w = 0.26
    groups = [
        (fl, GREEN, "dead_flagged (2.6M, flag)"),
        (uf, ORANGE, "dead_unflagged (2.6M, no flag)"),
        (un, BLUE, "unified (M25, 5.2M)"),
    ]
    for j, (grp, col, label) in enumerate(groups):
        means = [grp[c].mean() for _, c in l_conds]
        errs = [grp[c].std(ddof=1) / np.sqrt(len(grp[c])) for _, c in l_conds]
        left.bar(xl + (j - 1) * w, means, w, yerr=errs, color=col, label=label, error_kw={"lw": 0.9, "capsize": 2})
    left.axvline(4.5, color="#888888", ls=":", lw=1.0)
    left.set_xticks(xl)
    left.set_xticklabels([l for l, _ in l_conds], fontsize=7.8)
    left.set_ylim(0, 108)
    left.set_yticks(range(0, 101, 20))
    left.set_ylabel("success on 200 sealed forests (%)", fontsize=8.5)
    left.set_title("Dead, frozen and blocked range beams", fontsize=9.5)
    left.legend(fontsize=7.3, loc="lower left", frameon=True, framealpha=0.92)
    left.grid(axis="y", alpha=0.25)

    # Right panel: clean dense-forest penalty + paired flag-honesty check
    r_conds = [
        ("clean 0.80\ncalm", m29.CLEAN_CALM),
        ("clean 0.80\nwind 20%", m29.CLEAN_W20),
    ]
    xr = np.arange(len(r_conds))
    for j, (grp, col, label) in enumerate(groups):
        means = [grp[c].mean() for _, c in r_conds]
        errs = [grp[c].std(ddof=1) / np.sqrt(len(grp[c])) for _, c in r_conds]
        right.bar(xr + (j - 1) * w, means, w, yerr=errs, color=col, error_kw={"lw": 0.9, "capsize": 2})
        for xi, m, e in zip(xr, means, errs):
            right.text(xi + (j - 1) * w, m + e + 1.5, f"{m:.0f}", ha="center", fontsize=7.2)

    # Flag-honesty paired comparison at x = 2.15
    x_hon = 2.15
    m_true = fl[m29.C5_SP].mean()
    e_true = fl[m29.C5_SP].std(ddof=1) / np.sqrt(len(fl[m29.C5_SP]))
    m_lie = fl[m29.C5_UNFLAGGED].mean()
    e_lie = fl[m29.C5_UNFLAGGED].std(ddof=1) / np.sqrt(len(fl[m29.C5_UNFLAGGED]))
    right.bar(x_hon - w / 2, m_true, w, yerr=e_true, color=GREEN, error_kw={"lw": 0.9, "capsize": 2})
    right.bar(x_hon + w / 2, m_lie, w, yerr=e_lie, color=RED, label="dead_flagged, flag forced to 1.0", error_kw={"lw": 0.9, "capsize": 2})
    right.text(x_hon - w / 2, m_true + e_true + 1.5, f"{m_true:.1f}", ha="center", fontsize=7.2)
    right.text(x_hon + w / 2, m_lie + e_lie + 1.5, f"{m_lie:.1f}", ha="center", fontsize=7.2)
    right.axvline(1.5, color="#888888", ls=":", lw=1.0)
    right.set_xticks([0, 1, x_hon])
    right.set_xticklabels(["clean 0.80\ncalm", "clean 0.80\nwind 20%", "centre 5 dead\ntrue vs flag=1"], fontsize=8.0)
    right.set_title("Clean OOD cost and flag-honesty check", fontsize=9.5)
    right.legend(fontsize=7.3, loc="upper right", frameon=True, framealpha=0.92)
    right.grid(axis="y", alpha=0.25)

    fig.tight_layout()
    fig.savefig(FIG / "m29_dead_beam_flag.png", dpi=150)
    plt.close(fig)


def m30_wind_isolation_v2() -> None:
    """Left: unified success across faults (blank, ref, M28 v1, M30 v2). Right: head-to-head M28 v1 vs M30 v2 isolation outcomes and unlatching."""
    try:
        import wind_isolation_v2 as m30
        policies = m30.chosen_policies()
        loaded, _ = m30.load(ROOT / "results" / "wind_isolation_v2", policies)
        if loaded is None:
            raise FileNotFoundError
        s, trips, iso = loaded
    except (FileNotFoundError, KeyError, AssertionError, TypeError):
        print("  (no wind-isolation-v2 results yet, skipping m30_wind_isolation_v2)")
        return
    u = s[m30.UNIFIED]
    iu = iso[m30.UNIFIED]
    tu = trips[m30.UNIFIED]

    fig, (left, right) = plt.subplots(1, 2, figsize=(12.0, 4.7), gridspec_kw={"width_ratios": [1.45, 1]})

    # Left panel: unified success across fault types
    conds = [
        ("flipped\n(-imu)", m30.FLIP_BLANK, m30.FLIP_REF, m30.FLIP_V1, m30.FLIP_V2, False),
        ("large bias\n(+0.30)", m30.BIAS_BLANK, None, None, m30.BIAS_V2, False),
        ("mid-flip\n(1.5 s)", m30.MFLIP_BLANK, None, None, m30.MFLIP_V2, False),
        ("frozen\n(1.0 s)", m30.FRZ_RAW, None, None, m30.FRZ_V2, False),
        ("ref flipped\n(-vel)", m30.RFLIP_BLANK, m30.RFLIP_REF, m30.RFLIP_V1, m30.RFLIP_V2, True),
        ("ref bias\n(+0.30)", None, m30.RBIAS_REF, None, m30.RBIAS_V2, True),
        ("dual fault\n(-imu,+ref)", m30.DUAL_BLANK, None, m30.DUAL_V1, m30.DUAL_V2, False),
    ]
    x = np.arange(len(conds))
    w = 0.20
    seen_labels = set()

    def lbl(name: str) -> str | None:
        if name in seen_labels:
            return None
        seen_labels.add(name)
        return name

    for i, (_, blk_or_raw, ref_c, v1_c, v2_c, ref_is_bad) in enumerate(conds):
        bars = []
        if blk_or_raw is not None:
            is_raw = blk_or_raw == m30.FRZ_RAW
            bars.append((blk_or_raw, "#9a9a9a" if is_raw else ORANGE, lbl("unmonitored (frozen)") if is_raw else lbl("blank fallback")))
        if ref_c is not None:
            bars.append((ref_c, RED if ref_is_bad else BLUE, lbl("ref fallback (ref fault)") if ref_is_bad else lbl("ref fallback (primary fault)")))
        if v1_c is not None:
            bars.append((v1_c, "#9467bd", lbl("M28 isolate_v1")))
        bars.append((v2_c, GREEN, lbl("M30 isolate_v2")))
        n = len(bars)
        offsets = (np.arange(n) - (n - 1) / 2.0) * w
        for off, (cell, col, lab) in zip(offsets, bars):
            m = u[cell].mean()
            e = u[cell].std(ddof=1) / np.sqrt(len(u[cell]))
            left.bar(x[i] + off, m, w, yerr=e, color=col, label=lab, error_kw={"lw": 0.8, "capsize": 1.8})

    norm_u = u[m30.W20_RAW].mean()
    left.axhline(norm_u, color="#333333", ls="--", lw=1.1, label=f"normal 20% wind IMU ({norm_u:.1f}%)")
    left.axvline(3.5, color="#888888", ls=":", lw=1.0)
    left.axvline(5.5, color="#888888", ls=":", lw=1.0)
    left.set_xticks(x)
    left.set_xticklabels([c[0] for c in conds], fontsize=7.8)
    left.set_ylim(0, 112)
    left.set_yticks(range(0, 101, 20))
    left.set_ylabel("success at density 0.80, wind 20%, drag (%)", fontsize=8.5)
    left.set_title("unified: primary, reference and dual faults", fontsize=9.5)
    left.legend(fontsize=6.6, loc="upper right", frameon=True, framealpha=0.92, ncol=2)
    left.grid(axis="y", alpha=0.25)

    # Right panel: head-to-head M28 v1 vs M30 v2 end-of-flight isolation outcomes
    pairs = [
        ("flip\nv1", m30.FLIP_V1),
        ("flip\nv2", m30.FLIP_V2),
        ("rflip\nv1", m30.RFLIP_V1),
        ("rflip\nv2", m30.RFLIP_V2),
        ("dual\nv1", m30.DUAL_V1),
        ("dual\nv2", m30.DUAL_V2),
    ]
    xr = np.array([0.0, 0.82, 2.0, 2.82, 4.0, 4.82])
    p_vals = np.array([iu[c]["primary"].mean() for _, c in pairs])
    r_vals = np.array([iu[c]["reference"].mean() for _, c in pairs])
    b_vals = np.array([iu[c]["blank"].mean() for _, c in pairs])
    nt_vals = np.maximum(0.0, 100.0 - np.array([tu[c].mean() for _, c in pairs]))

    right.bar(xr, p_vals, 0.62, color=BLUE, label="kept primary (IMU)")
    right.bar(xr, r_vals, 0.62, bottom=p_vals, color=GREEN, label="kept reference (vel)")
    right.bar(xr, b_vals, 0.62, bottom=p_vals + r_vals, color=ORANGE, label="stayed blank")
    right.bar(xr, nt_vals, 0.62, bottom=p_vals + r_vals + b_vals, color="#cccccc", label="no trip")

    # Annotate unlatch rates on v2 bars and dual wrong-latch drop
    for idx in (1, 3, 5):
        cell = pairs[idx][1]
        unl = iu[cell]["unlatch"].mean()
        right.text(xr[idx], 101.5, f"unl {unl:.0f}%", ha="center", va="bottom", fontsize=7.0, color="#333333")
    wrong_v1 = (iu[m30.DUAL_V1]["primary"] + iu[m30.DUAL_V1]["reference"]).mean()
    wrong_v2 = (iu[m30.DUAL_V2]["primary"] + iu[m30.DUAL_V2]["reference"]).mean()
    right.text(xr[4], wrong_v1 / 2, f"{wrong_v1:.1f}%", ha="center", va="center", fontsize=7.2, color="white", fontweight="bold")
    right.text(xr[5], wrong_v2 + 3.0, f"{wrong_v2:.1f}%", ha="center", va="bottom", fontsize=7.2, color="#222222", fontweight="bold")

    right.axvline(1.41, color="#666666", ls=":", lw=1.0)
    right.axvline(3.41, color="#666666", ls=":", lw=1.0)
    right.set_xticks(xr)
    right.set_xticklabels([l for l, _ in pairs], fontsize=7.8)
    right.set_ylim(0, 126)
    right.set_yticks(range(0, 101, 20))
    right.set_ylabel("share of flights at end (%)", fontsize=8.5)
    right.set_title("Head-to-head outcomes: M28 v1 vs M30 v2", fontsize=9.5)
    right.legend(fontsize=6.9, loc="upper center", ncol=2, frameon=True, framealpha=0.92)
    right.grid(axis="y", alpha=0.25)

    fig.tight_layout()
    fig.savefig(FIG / "m30_wind_isolation_v2.png", dpi=150)
    plt.close(fig)


def m31_dead_beam_memory() -> None:
    """Left: dead, frozen and blocked range beams across range_mem, dead_unflagged and unified. Right: clean dense-forest OOD collapse and static-history ablation."""
    try:
        import dead_beam_memory as m31
        import dead_beam_memory_posthoc as post
        _, s, _ = post.load()
    except (FileNotFoundError, KeyError, AssertionError, TypeError):
        print("  (no dead-beam-memory results yet, skipping m31_dead_beam_memory)")
        return
    rm, uf, un = s[m31.RANGE_MEM], s[m31.UNFLAGGED], s[m31.UNIFIED]

    fig, (left, right) = plt.subplots(1, 2, figsize=(11.8, 4.5), gridspec_kw={"width_ratios": [1.55, 1]}, sharey=True)

    # Left panel: fault conditions
    l_conds = [
        ("left half\n0.15 calm", m31.LHALF_SP),
        ("right half\n0.15 calm", m31.RHALF_SP),
        ("centre 5\n0.15 calm", m31.C5_SP),
        ("centre 5\n0.50 w10", m31.C5_D50),
        ("left half\n0.50 w10", m31.LHALF_D50),
        ("frozen 5\n0.15 calm", m31.FRZ_SP),
        ("blocked 5\n0.15 w10", m31.BLK_SP),
    ]
    xl = np.arange(len(l_conds))
    w = 0.26
    groups = [
        (rm, GREEN, "range_mem (2.6M, 5-frame)"),
        (uf, ORANGE, "dead_unflagged (M29, 2.6M)"),
        (un, BLUE, "unified (M25, 5.2M)"),
    ]
    for j, (grp, col, label) in enumerate(groups):
        means = [grp[c].mean() for _, c in l_conds]
        errs = [grp[c].std(ddof=1) / np.sqrt(len(grp[c])) for _, c in l_conds]
        left.bar(xl + (j - 1) * w, means, w, yerr=errs, color=col, label=label, error_kw={"lw": 0.9, "capsize": 2})
    left.axvline(4.5, color="#888888", ls=":", lw=1.0)
    left.set_xticks(xl)
    left.set_xticklabels([l for l, _ in l_conds], fontsize=7.8)
    left.set_ylim(0, 108)
    left.set_yticks(range(0, 101, 20))
    left.set_ylabel("success on 200 sealed forests (%)", fontsize=8.5)
    left.set_title("Dead, frozen and blocked range beams", fontsize=9.5)
    left.legend(fontsize=7.3, loc="lower left", frameon=True, framealpha=0.92)
    left.grid(axis="y", alpha=0.25)

    # Right panel: clean dense-forest OOD collapse + paired static-history ablation
    r_conds = [
        ("clean 0.80\ncalm", m31.CLEAN_CALM),
        ("clean 0.80\nwind 20%", m31.CLEAN_W20),
    ]
    xr = np.arange(len(r_conds))
    for j, (grp, col, label) in enumerate(groups):
        means = [grp[c].mean() for _, c in r_conds]
        errs = [grp[c].std(ddof=1) / np.sqrt(len(grp[c])) for _, c in r_conds]
        right.bar(xr + (j - 1) * w, means, w, yerr=errs, color=col, error_kw={"lw": 0.9, "capsize": 2})
        for xi, m, e in zip(xr, means, errs):
            right.text(xi + (j - 1) * w, m + e + 1.5, f"{m:.0f}", ha="center", fontsize=7.2)

    x_ab = 2.15
    m_real = rm[m31.C5_SP].mean()
    e_real = rm[m31.C5_SP].std(ddof=1) / np.sqrt(len(rm[m31.C5_SP]))
    m_stat = rm[m31.C5_STATIC].mean()
    e_stat = rm[m31.C5_STATIC].std(ddof=1) / np.sqrt(len(rm[m31.C5_STATIC]))
    right.bar(x_ab - w / 2, m_real, w, yerr=e_real, color=GREEN, error_kw={"lw": 0.9, "capsize": 2})
    right.bar(x_ab + w / 2, m_stat, w, yerr=e_stat, color=RED, label="range_mem, static history", error_kw={"lw": 0.9, "capsize": 2})
    right.text(x_ab - w / 2, m_real + e_real + 1.5, f"{m_real:.1f}", ha="center", fontsize=7.2)
    right.text(x_ab + w / 2, m_stat + e_stat + 1.5, f"{m_stat:.1f}", ha="center", fontsize=7.2)
    right.axvline(1.5, color="#888888", ls=":", lw=1.0)
    right.set_xticks([0, 1, x_ab])
    right.set_xticklabels(["clean 0.80\ncalm", "clean 0.80\nwind 20%", "centre 5 dead\nreal vs static"], fontsize=8.0)
    right.set_title("Clean OOD collapse and memory ablation", fontsize=9.5)
    right.legend(fontsize=7.3, loc="upper right", frameon=True, framealpha=0.92)
    right.grid(axis="y", alpha=0.25)

    fig.tight_layout()
    fig.savefig(FIG / "m31_dead_beam_memory.png", dpi=150)
    plt.close(fig)


def m33_dead_beam_recurrent() -> None:
    """Left: dead, frozen and blocked range beams across recurrent_mem, dead_unflagged and unified. Right: clean dense forest, and wiping the memory with and without dead beams."""
    try:
        import json
        import dead_beam_recurrent as m33
        import dead_beam_recurrent_posthoc as post
        _, s, _ = post.load()
    except (FileNotFoundError, KeyError, AssertionError, TypeError):
        print("  (no dead-beam-recurrent results yet, skipping m33_dead_beam_recurrent)")
        return
    rm, uf, un = s[m33.RECURRENT_MEM], s[m33.UNFLAGGED], s[m33.UNIFIED]
    fig, (left, right) = plt.subplots(1, 2, figsize=(11.8, 4.5), gridspec_kw={"width_ratios": [1.55, 1]}, sharey=True)
    l_conds = [("left half\n0.15 calm", m33.LHALF_SP), ("right half\n0.15 calm", m33.RHALF_SP), ("centre 5\n0.15 calm", m33.C5_SP),
               ("centre 5\n0.50 w10", m33.C5_D50), ("left half\n0.50 w10", m33.LHALF_D50), ("frozen 5\n0.15 calm", m33.FRZ_SP),
               ("blocked 5\n0.15 w10", m33.BLK_SP)]
    xl = np.arange(len(l_conds))
    w = 0.26
    groups = [(rm, GREEN, "recurrent_mem (LSTM, 2.6M)"), (uf, ORANGE, "dead_unflagged (M29, MLP, 2.6M)"), (un, BLUE, "unified (M25, MLP, 5.2M)")]
    for j, (grp, col, label) in enumerate(groups):
        means = [grp[c].mean() for _, c in l_conds]
        errs = [grp[c].std(ddof=1) / np.sqrt(len(grp[c])) for _, c in l_conds]
        left.bar(xl + (j - 1) * w, means, w, yerr=errs, color=col, label=label, error_kw={"lw": 0.9, "capsize": 2})
    left.axvline(4.5, color="#888888", ls=":", lw=1.0)
    left.set_xticks(xl)
    left.set_xticklabels([l for l, _ in l_conds], fontsize=7.8)
    left.set_ylim(0, 108)
    left.set_yticks(range(0, 101, 20))
    left.set_ylabel("success on 200 sealed forests (%)", fontsize=8.5)
    left.set_title("Dead, frozen and blocked range beams", fontsize=9.5)
    left.legend(fontsize=7.3, loc="lower left", frameon=True, framealpha=0.92)
    left.grid(axis="y", alpha=0.25)

    r_conds = [("clean 0.80\ncalm", m33.CLEAN_CALM), ("clean 0.80\nwind 20%", m33.CLEAN_W20)]
    xr = np.arange(len(r_conds))
    for j, (grp, col, label) in enumerate(groups):
        means = [grp[c].mean() for _, c in r_conds]
        errs = [grp[c].std(ddof=1) / np.sqrt(len(grp[c])) for _, c in r_conds]
        right.bar(xr + (j - 1) * w, means, w, yerr=errs, color=col, error_kw={"lw": 0.9, "capsize": 2})
        for xi, m, e in zip(xr, means, errs):
            right.text(xi + (j - 1) * w, m + e + 1.5, f"{m:.0f}", ha="center", fontsize=7.2)
    pairs = [("centre 5 dead\n0.15 calm", rm[m33.C5_SP], rm[m33.C5_RESET])]
    check = ROOT / "results" / "dead_beam_recurrent" / "reset_check.jsonl"
    if check.exists():
        rows = {(r["pilot"], r["cell"]): r for r in map(json.loads, filter(str.strip, check.read_text().splitlines()))}
        names = [f"recurrent_mem_seed_{19000 + 100 * i}" for i in range(10)]
        try:
            kept = np.array([100 * np.mean(rows[(n, "clean, sparse 0.15, calm")]["success"]) for n in names])
            wiped = np.array([100 * np.mean(rows[(n, "clean, sparse 0.15, calm, reset memory")]["success"]) for n in names])
            pairs.append(("no dead beams\n0.15 calm", kept, wiped))
        except KeyError:
            pass
    x0 = 2.15
    ticks, labels = [0, 1], [l for l, _ in r_conds]
    for k, (label, kept, wiped) in enumerate(pairs):
        x = x0 + 0.95 * k
        for dx, vals, col, lab in ((-w / 2, kept, GREEN, None), (w / 2, wiped, RED, "recurrent_mem, memory wiped every step" if k == 0 else None)):
            m, e = vals.mean(), vals.std(ddof=1) / np.sqrt(len(vals))
            right.bar(x + dx, m, w, yerr=e, color=col, label=lab, error_kw={"lw": 0.9, "capsize": 2})
            right.text(x + dx, m + e + 1.5, f"{m:.0f}", ha="center", fontsize=7.2)
        ticks.append(x)
        labels.append(label)
    right.axvline(1.5, color="#888888", ls=":", lw=1.0)
    right.set_xticks(ticks)
    right.set_xticklabels(labels, fontsize=7.6)
    right.set_title("Clean dense forest, and wiping the memory", fontsize=9.5)
    right.legend(fontsize=7.3, loc="upper left", frameon=True, framealpha=0.92)
    right.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "m33_dead_beam_recurrent.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    FIG.mkdir(parents=True, exist_ok=True)
    for make in (step_response, blind_route, beam_geometry, training_curves, density_sweep,
                 m4_density, m4_faults, m4_speed, m5_census,
                 m7_ensemble, m7_disagreement, m8_selection,
                 m9_faults, m9_drift, m10_runs, m10_rules,
                 m11_matrix, m11_tradeoffs, m12_grid, m12_rules, m13_grids, m13_conditions, m14_ladder, m15_lag, m16_wind, m17_long, m18_sense, m19_estimate, m20_both, m21_blank, m22_drag_accel, m23_lr_decay, m24_wind_monitor, m25_unified_recipe, m26_velocity_noise, m27_wind_fallback, m28_wind_isolation, m29_dead_beam_flag, m30_wind_isolation_v2, m31_dead_beam_memory, m33_dead_beam_recurrent):
        make()
        print("made", make.__name__)
