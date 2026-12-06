"""Plot the distribution of community sizes."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

from communities_common import OUT, read_csv

COLOR_BASE = "#4C72B0"
COLOR_REP = "#C44E52"

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def main():
    rows = read_csv(OUT / "community_sizes.csv")
    representative = [int(r["community_id"]) for r in read_csv(OUT / "representative_communities.csv")]
    ids = [int(r["community_id"]) for r in rows]
    sizes = [int(r["n_streamers"]) for r in rows]

    fig, ax = plt.subplots(figsize=(10, 5.5), dpi=200)
    bars = ax.bar(ids, sizes, width=0.75,
                  color=[COLOR_REP if c in representative else COLOR_BASE for c in ids])
    ax.bar_label(bars, fontsize=8, padding=2)
    ax.set_title(f"{len(ids)} 个社区的主播数", fontsize=15, pad=12)
    ax.set_xlabel("社区编号", fontsize=12)
    ax.set_ylabel("主播数", fontsize=12)
    ax.set_xticks(ids)
    ax.tick_params(axis="x", labelsize=8)
    ax.set_ylim(0, max(sizes) * 1.12)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_axisbelow(True)
    ax.grid(axis="y", alpha=0.25, linestyle="--")
    ax.legend(handles=[Patch(facecolor=COLOR_BASE, label="其他社区"),
                       Patch(facecolor=COLOR_REP,
                             label=f"代表社区（{'、'.join(map(str, representative))}）")],
              loc="upper right", frameon=False, fontsize=10)
    fig.tight_layout()
    fig.savefig(OUT / "community_sizes.png", bbox_inches="tight")
    plt.close(fig)
    print(f"完成：{len(ids)} 个社区，最大 {max(sizes)} 人")


if __name__ == "__main__":
    main()
