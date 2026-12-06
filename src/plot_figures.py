"""Plot role comparisons and network resilience."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MaxNLocator

from players_common import OUT, read_csv


BLUE, ORANGE = "#2a78d6", "#eb6834"
INK, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#ffffff"
STRATEGIES = {"degree": ("按度", "#6250d6", "o", "-"), "betweenness": ("按介数", "#c98500", "s", "-"),
              "random": ("随机（30 次均值）", "#7a7974", "^", (0, (5, 2)))}

plt.rcParams.update({
    "font.sans-serif": ["Microsoft YaHei", "SimHei", "SimSun", "DejaVu Sans"],
    "axes.unicode_minus": False, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
    "axes.edgecolor": MUTED, "text.color": INK, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED,
})


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_axisbelow(True)
    ax.grid(color=GRID, linewidth=0.8)
    ax.tick_params(length=0)


def place_labels(fig, ax, points, obstacles, size):
    renderer = fig.canvas.get_renderer()
    frame = ax.get_window_extent(renderer)
    scale = fig.dpi / 72
    taken = []
    for x, y in obstacles:
        px, py = ax.transData.transform((x, y))
        taken.append((px - 6 * scale, py - 6 * scale, px + 6 * scale, py + 6 * scale))
    options = [(9, 0, "left", "center"), (-9, 0, "right", "center"), (0, 9, "center", "bottom"),
               (0, -9, "center", "top"), (8, 8, "left", "bottom"), (-8, 8, "right", "bottom"),
               (8, -8, "left", "top"), (-8, -8, "right", "top")]
    for name, x, y in points:
        for dx, dy, ha, va in options:
            text = ax.annotate(name, (x, y), xytext=(dx, dy), textcoords="offset points", ha=ha,
                               va=va, fontsize=size, color=INK)
            box = text.get_window_extent(renderer)
            inside = (frame.x0 <= box.x0 and box.x1 <= frame.x1 and frame.y0 <= box.y0
                      and box.y1 <= frame.y1)
            if inside and not any(box.x0 < b[2] and b[0] < box.x1 and box.y0 < b[3] and b[1] < box.y1
                                  for b in taken):
                taken.append((box.x0, box.y0, box.x1, box.y1))
                break
            text.remove()


def end_labels(ax, items, gap=13.5):
    to_points = lambda y: ax.transData.transform((0, y))[1] * 72 / ax.figure.dpi
    items = sorted(items, key=lambda t: t[1])
    spots = [to_points(t[1]) for t in items]
    for _ in range(200):
        for i in range(len(spots) - 1):
            lack = gap - (spots[i + 1] - spots[i])
            if lack > 1e-6:
                spots[i] -= lack / 2
                spots[i + 1] += lack / 2
    for (x, y, text), spot in zip(items, spots):
        ax.annotate(text, (x, y), xytext=(9, spot - to_points(y)), textcoords="offset points",
                    va="center", fontsize=12, color=INK)


def removal():
    rows = read_csv(OUT / "removal_curves.csv")
    plt.rcParams["font.size"] = 11.5
    fig, axes = plt.subplots(1, 3, figsize=(13.4, 4.95), dpi=220)
    panels = [("最大连通分量占比", "最大连通分量节点数 / 初始节点数", "lcc_fraction", "{:.1%}"),
              ("因删点脱离最大连通分量的节点", "节点数（不含原有孤立点）", "newly_detached", "{:.3g}"),
              ("剩余的共同观众边", "剩余边数 / 初始边数", "edge_fraction", "{:.1%}")]
    ends = []
    for ax, (title, ylabel, column, form) in zip(axes, panels):
        tips = []
        for name, (label, color, marker, line) in STRATEGIES.items():
            r = [x for x in rows if x["strategy"] == name]
            x, y = [int(v["removed_percent"]) for v in r], [float(v[column]) for v in r]
            ax.plot(x, y, color=color, marker=marker, linestyle=line, linewidth=2, markersize=8,
                    markeredgecolor=SURFACE, markeredgewidth=1.5, label=label)
            tips.append((x[-1], y[-1], form.format(y[-1])))
        ax.set_title(title, fontsize=14.5, loc="left", pad=12)
        ax.set_ylabel(ylabel)
        ax.set_xlabel("删去的节点比例")
        ax.set_xticks([0, 5, 10, 15, 20], ["0%", "5%", "10%", "15%", "20%"])
        ax.set_xlim(-0.8, 24.2)
        style(ax)
        ends.append((ax, tips))
    r = [v for v in rows if v["strategy"] == "degree"]
    axes[0].plot([int(v["removed_percent"]) for v in r], [float(v["upper_bound"]) for v in r],
                 color=MUTED, linewidth=1, linestyle=(0, (1, 2)), label="上限：只少了被删节点", zorder=1)
    axes[0].set_ylim(0.7, 1.02)
    axes[1].set_ylim(-1, None)
    axes[1].yaxis.set_major_locator(MaxNLocator(integer=True))
    axes[2].set_ylim(0, 1.05)
    for ax in (axes[0], axes[2]):
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0%}"))
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=4, frameon=False, labelcolor=INK, fontsize=12.5,
               bbox_to_anchor=(0.5, 0.04))
    fig.text(0.012, 0.014, "G1 共同观众网：2,111 个节点、69,545 条边。名次在完整图上算好后固定。"
             "左图纵轴从 70% 起；中图不含删点之前就孤立的 3 个节点。", fontsize=10.5, color=MUTED)
    fig.tight_layout(rect=(0, 0.115, 1, 1), w_pad=2)
    fig.canvas.draw()
    for ax, tips in ends:
        end_labels(ax, tips)
    fig.savefig(OUT / "removal_curves.png")
    plt.close(fig)
    plt.rcParams["font.size"] = 10


def scatter_panel(ax, c, players, cases, point):
    group = [r for r in players if int(r["community_id"]) == c]
    xy = lambda r: (float(r["g1_internal_strength"]), int(r["g2_cross_switches"]))
    chosen = {r["sid"]: r["role"] for r in cases if int(r["community_id"]) == c}
    first3 = lambda r, k: r[k] != "" and int(r[k]) <= 3

    named = [r for r in group if r["sid"] in chosen or first3(r, "g1_internal_strength_rank")
             or first3(r, "g2_cross_rank")]
    named.sort(key=lambda r: r["sid"] not in chosen)
    rest = [r for r in group if r["sid"] not in chosen]
    ax.scatter(*zip(*map(xy, rest)), s=point, color="#a9a8a2", alpha=0.6, linewidths=0, label="其他主播")
    for role, color, marker, label in (("core", BLUE, "o", "圈内核心（圈内加权度第一）"),
                                       ("bridge", ORANGE, "s", "跨圈桥梁（跨圈次数第一）")):
        pts = [xy(r) for r in group if chosen.get(r["sid"]) == role]
        if pts:
            ax.scatter(*zip(*pts), s=point * 4.2, color=color, marker=marker, edgecolors=SURFACE,
                       linewidths=1.5, label=label, zorder=3)
    ax.set_yscale("symlog", linthresh=10)
    ax.set_ylim(0, max(xy(r)[1] for r in group) * 2.6)
    right = max(xy(r)[0] for r in group)
    ax.set_xlim(-0.02 * right, right * 1.14)
    style(ax)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.set_xlabel("圈内加权度（G1 共同观众）")
    ax.set_ylabel("跨圈次数（G2 观测到的频道切换，对称对数刻度）")
    return [(r["streamer"], *xy(r)) for r in named], [xy(r) for r in named]


def scatter():
    players, cases = read_csv(OUT / "key_players.csv"), read_csv(OUT / "cases.csv")
    order = list(dict.fromkeys(int(r["community_id"]) for r in cases))
    size = {c: sum(int(r["community_id"]) == c for r in players) for c in order}

    fig, axes = plt.subplots(1, len(order), figsize=(12, 5.4), dpi=200, squeeze=False)
    waiting = []
    for ax, c in zip(axes[0], order):
        waiting.append((ax, *scatter_panel(ax, c, players, cases, 22)))
        ax.set_title(f"社区 {c}（{size[c]} 名主播）", fontsize=14, loc="left", pad=12)
    handles, labels = axes[0][0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, frameon=False, labelcolor=INK)
    fig.tight_layout(rect=(0, 0.06, 1, 1), w_pad=3)
    fig.canvas.draw()
    for ax, points, obstacles in waiting:
        place_labels(fig, ax, points, obstacles, 9.5)
    fig.savefig(OUT / "role_scatter.png")
    plt.close(fig)

    for c in order:
        with plt.rc_context({"font.size": 12}):
            fig, ax = plt.subplots(figsize=(7.2, 5.6), dpi=200)
            points, obstacles = scatter_panel(ax, c, players, cases, 30)
            ax.legend(loc="lower right", frameon=True, facecolor=SURFACE, edgecolor=GRID, framealpha=1,
                      labelcolor=INK, fontsize=11)
            fig.tight_layout()
            fig.canvas.draw()
            place_labels(fig, ax, points, obstacles, 12)
            fig.savefig(OUT / f"role_scatter_c{c}.png")
            plt.close(fig)


def main():
    removal()
    scatter()
    print("完成：removal_curves.png、role_scatter.png 及各社区单图")


if __name__ == "__main__":
    main()
