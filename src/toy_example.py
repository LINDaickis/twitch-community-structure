"""Illustrate internal hubs and cross-community connectors."""

from collections import Counter

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, FancyArrowPatch

from players_common import OUT, fmt, write_csv

BLUE, ORANGE, INK, MUTED = "#2a78d6", "#eb6834", "#0b0b0b", "#52514e"
CIRCLE_FILL, EDGE = {"甲": "#eef4fc", "乙": "#f3f1fb"}, "#8f8e89"
CIRCLES = {"甲": ((3.15, 3.05), 2.55), "乙": ((9.35, 3.05), 2.25)}

NODES = {"A1": ("甲", (2.75, 3.15)), "A2": ("甲", (1.35, 4.15)), "A3": ("甲", (1.25, 2.15)),
         "A4": ("甲", (3.35, 1.25)), "A5": ("甲", (4.95, 3.35)), "A6": ("甲", (3.30, 4.85)),
         "B1": ("乙", (9.85, 3.15)), "B2": ("乙", (10.75, 4.35)), "B3": ("乙", (10.95, 2.20)),
         "B4": ("乙", (9.15, 1.40)), "B5": ("乙", (7.85, 3.35))}

SHARED = {("A1", "A2"): 0.30, ("A1", "A3"): 0.28, ("A1", "A6"): 0.26, ("A1", "A4"): 0.25,
          ("A1", "A5"): 0.15, ("A2", "A6"): 0.14, ("A2", "A3"): 0.12, ("A3", "A4"): 0.10,
          ("A5", "A6"): 0.10, ("B1", "B2"): 0.27, ("B1", "B3"): 0.25, ("B1", "B4"): 0.22,
          ("B1", "B5"): 0.14, ("B2", "B3"): 0.11, ("B3", "B4"): 0.09, ("A5", "B5"): 0.05}

SWITCHES = {("A5", "B5"): 4, ("B5", "A5"): 3, ("A4", "B4"): 1, ("A1", "A5"): 2, ("A5", "A1"): 1,
            ("B1", "B5"): 1, ("B5", "B1"): 2}

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def measure():
    ring = {v: NODES[v][0] for v in NODES}
    strength, cross, total = Counter(), Counter(), Counter()
    for (a, b), w in SHARED.items():
        if ring[a] == ring[b]:
            strength[a] += w
            strength[b] += w
    for (a, b), n in SWITCHES.items():
        for v in (a, b):
            total[v] += n
            cross[v] += n * (ring[a] != ring[b])
    core = {r: max((v for v in NODES if ring[v] == r), key=lambda v: strength[v]) for r in CIRCLES}
    bridge = {r: max((v for v in NODES if ring[v] == r), key=lambda v: cross[v]) for r in CIRCLES}
    return ring, strength, cross, total, core, bridge


def main():
    ring, strength, cross, total, core, bridge = measure()
    write_csv(OUT / "toy_example.csv",
              ["node", "ring", "role", "internal_strength", "cross_switches", "total_switches", "cross_share"],
              [(v, ring[v], "core" if v == core[ring[v]] else "bridge" if v == bridge[ring[v]] else "",
                fmt(strength[v], 2), cross[v], total[v], fmt(cross[v] / total[v] if total[v] else None, 2))
               for v in NODES])

    fig, ax = plt.subplots(figsize=(11.2, 6.2), dpi=220)
    for r, (center, radius) in CIRCLES.items():
        ax.add_patch(Circle(center, radius, facecolor=CIRCLE_FILL[r], edgecolor="#c9c7c0", linewidth=1.2, zorder=0))
        ax.text(center[0], center[1] + radius + 0.12, f"圈{r}", ha="center", va="bottom", fontsize=19,
                color=INK, fontweight="bold")
    for (a, b), w in SHARED.items():
        (x1, y1), (x2, y2) = NODES[a][1], NODES[b][1]
        ax.plot([x1, x2], [y1, y2], color=EDGE, linewidth=1 + 18 * w, alpha=0.75, zorder=1,
                solid_capstyle="round")
        if {a, b} & set(core.values()):
            t = 0.52
            ax.text(x1 + t * (x2 - x1), y1 + t * (y2 - y1), f"{w:.2f}", fontsize=13.5, color=INK, ha="center",
                    va="center", zorder=4, bbox=dict(boxstyle="round,pad=0.16", facecolor="white",
                                                     edgecolor="none", alpha=0.9))
    for (a, b), n in SWITCHES.items():
        between = ring[a] != ring[b]
        rad = -0.28 if between else -0.35
        if (a, b) == ("A4", "B4"):
            rad = 0.12
        color = ORANGE if between else MUTED
        arrow = FancyArrowPatch(NODES[a][1], NODES[b][1], connectionstyle=f"arc3,rad={rad}", arrowstyle="-|>",
                                mutation_scale=17, linestyle=(0, (5, 3)), linewidth=2.2 if between else 1.4,
                                color=color, shrinkA=17, shrinkB=17, zorder=2)
        ax.add_patch(arrow)
        (x1, y1), (x2, y2) = NODES[a][1], NODES[b][1]

        mx, my = (x1 + x2) / 2 + rad * (y2 - y1) / 2, (y1 + y2) / 2 - rad * (x2 - x1) / 2
        ax.text(mx, my, f"{n} 次", fontsize=15 if between else 12.5, color=color, ha="center", va="center",
                fontweight="bold" if between else "normal", zorder=5,
                bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="none", alpha=0.95))
    for v, (r, (x, y)) in NODES.items():
        role = "core" if v == core[r] else "bridge" if v == bridge[r] else None
        color, marker, size = {"core": (BLUE, "o", 1150), "bridge": (ORANGE, "s", 950),
                               None: ("#b5b3ad", "o", 640)}[role]
        ax.scatter([x], [y], s=size * 1.12, color=color, marker=marker, edgecolors="white", linewidths=2, zorder=6)
        ax.text(x, y, v, ha="center", va="center", fontsize=14.5, color="white", fontweight="bold", zorder=7)
    ax.legend(handles=[
        Line2D([], [], color=EDGE, linewidth=4, label="共同观众 G1（越粗权重越大）"),
        Line2D([], [], color=ORANGE, linewidth=2.2, linestyle=(0, (5, 3)), label="跨圈切换 G2"),
        Line2D([], [], color=MUTED, linewidth=1.4, linestyle=(0, (5, 3)), label="圈内切换 G2"),
        Line2D([], [], marker="o", color="none", markerfacecolor=BLUE, markeredgecolor="none", markersize=14, label="圈内核心"),
        Line2D([], [], marker="s", color="none", markerfacecolor=ORANGE, markeredgecolor="none", markersize=13, label="跨圈桥梁"),
    ], loc="lower center", bbox_to_anchor=(0.5, -0.075), ncol=5, frameon=False, fontsize=14, labelcolor=INK,
        handletextpad=0.5, columnspacing=1.3)
    ax.set_xlim(0.2, 12.0)
    ax.set_ylim(0.1, 6.25)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.tight_layout(pad=0.4)
    fig.savefig(OUT / "toy_example.png", facecolor="white")
    plt.close(fig)
    print("完成：" + "；".join(f"圈{r} 核心 {core[r]}（加权度 {strength[core[r]]:.2f}），桥梁 {bridge[r]}"
                              f"（跨圈 {cross[bridge[r]]} 次，占 {cross[bridge[r]] / total[bridge[r]]:.0%}）"
                              for r in CIRCLES))


if __name__ == "__main__":
    main()
