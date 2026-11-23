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


if __name__ == "__main__":
    FIG.mkdir(parents=True, exist_ok=True)
    for make in (step_response, blind_route, beam_geometry, training_curves, density_sweep,
                 m4_density, m4_faults, m4_speed):
        make()
        print("made", make.__name__)
