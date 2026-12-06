"""Measure partition and community stability."""

import math

import numpy as np
from scipy.optimize import linear_sum_assignment
from sklearn.metrics import adjusted_rand_score

from communities_common import (GROUP_SIZE, METHODS, OUT, SEEDS, STABLE_JACCARD, SUBSET_DRAWS, SUBSET_SEED,
                    load_ari_matrix, load_communities, load_partitions, mean_ari, read_csv,
                    write_csv, write_text)


def jackknife_se(matrix):
    n = len(matrix)
    total = np.nansum(matrix) / 2
    leave_one_out = (total - np.nansum(matrix, axis=1)) / ((n - 1) * (n - 2) / 2)
    return math.sqrt((n - 1) / n * ((leave_one_out - leave_one_out.mean()) ** 2).sum())


def subset_means(matrix, rng):
    return np.array([
        mean_ari(matrix[np.ix_(pick, pick)])
        for pick in (rng.choice(len(matrix), GROUP_SIZE, replace=False) for _ in range(SUBSET_DRAWS))
    ])


def best_jaccard(members, labels):
    return max(((members & (labels == d)).sum() / (members | (labels == d)).sum())
               for d in np.unique(labels[members]))


def matched_nodes(a, b):
    table = np.zeros((a.max() + 1, b.max() + 1), dtype=int)
    np.add.at(table, (a, b), 1)
    r, c = linear_sum_assignment(-table)
    return int(table[r, c].sum())


def main():
    sids, partitions = load_partitions()
    matrices = {m: load_ari_matrix(m) for m in METHODS}
    comparison = read_csv(OUT / "method_comparison.csv")
    chosen_seed = next(int(r["seed"]) for r in comparison if r["is_chosen"] == "1")
    n_pairs = len(SEEDS) * (len(SEEDS) - 1) // 2

    print("[1/4] 两种方法的总体稳定性", flush=True)
    rng = np.random.default_rng(SUBSET_SEED)
    stats = {}
    for m in METHODS:
        pairs = matrices[m][np.triu_indices(len(SEEDS), 1)]
        draws = subset_means(matrices[m], rng)
        stats[m] = dict(mean=pairs.mean(), low=pairs.min(), high=pairs.max(),
                        se=jackknife_se(matrices[m]), sd10=draws.std(ddof=1),
                        above=(draws > pairs.mean()).mean(),
                        gt=int((pairs > 0.9).sum()), lt=int((pairs < 0.8).sum()))
    write_csv(OUT / "stability_by_method.csv",
              ["method", "n_seeds", "n_pairs", "ari_mean", "ari_min", "ari_max", "jackknife_se",
               "n_above_0.9", "n_below_0.8", "subset10_sd", "subset10_share_above_mean"],
              [(m, len(SEEDS), n_pairs, f"{s['mean']:.6f}", f"{s['low']:.6f}", f"{s['high']:.6f}",
                f"{s['se']:.6f}", s["gt"], s["lt"], f"{s['sd10']:.6f}", f"{s['above']:.4f}")
               for m, s in stats.items()])

    print("[2/4] 分组与种子数检查", flush=True)
    grouped, group_means = [], {m: [] for m in METHODS}
    for g in range(len(SEEDS) // GROUP_SIZE):
        block = slice(g * GROUP_SIZE, (g + 1) * GROUP_SIZE)
        for m in METHODS:
            v = matrices[m][block, block][np.triu_indices(GROUP_SIZE, 1)]
            group_means[m].append(v.mean())
            grouped.append((g + 1, SEEDS[block][0], SEEDS[block][-1], m, len(v), f"{v.mean():.6f}",
                            f"{v.min():.6f}", f"{v.max():.6f}", int((v > 0.9).sum()),
                            int((v < 0.8).sum())))
    write_csv(OUT / "stability_grouped.csv",
              ["group", "seed_first", "seed_last", "method", "n_pairs", "ari_mean", "ari_min",
               "ari_max", "n_above_0.9", "n_below_0.8"], grouped)

    final = partitions["Leiden"][chosen_seed]
    count_rows = []
    for k in range(GROUP_SIZE, len(SEEDS) + 1, GROUP_SIZE):
        sub = {m: matrices[m][:k, :k] for m in METHODS}
        pick = SEEDS[int(np.argmax(np.nanmean(sub["Leiden"], axis=1)))]
        other = partitions["Leiden"][pick]
        count_rows.append((k, f"{mean_ari(sub['Leiden']):.6f}", f"{mean_ari(sub['Louvain']):.6f}",
                           f"{mean_ari(sub['Louvain']) - mean_ari(sub['Leiden']):.6f}", pick,
                           f"{adjusted_rand_score(other, final):.6f}",
                           len(sids) - matched_nodes(other, final)))
    write_csv(OUT / "seed_count_check.csv",
              ["n_seeds", "leiden_ari_mean", "louvain_ari_mean", "louvain_minus_leiden",
               "chosen_leiden_seed", "ari_vs_final", "nodes_different_from_final"], count_rows)

    print("[3/4] 逐社区重现程度", flush=True)
    communities = load_communities()
    labels = np.array([communities[s] for s in sids])
    assert (labels == final).all(), "communities.csv 与选中种子的归属不一致"
    reproduced = []
    for c in sorted(set(labels.tolist())):
        members = labels == c
        leiden = np.array([best_jaccard(members, p) for s, p in partitions["Leiden"].items()
                           if s != chosen_seed])
        louvain = np.array([best_jaccard(members, p) for p in partitions["Louvain"].values()])
        reproduced.append((c, int(members.sum()), f"{leiden.mean():.6f}", f"{leiden.min():.6f}",
                           f"{(leiden >= STABLE_JACCARD).mean():.6f}", f"{louvain.mean():.6f}",
                           f"{louvain.min():.6f}", f"{(louvain >= STABLE_JACCARD).mean():.6f}"))
    write_csv(OUT / "community_stability.csv",
              ["community_id", "n_streamers", "leiden_mean_jaccard", "leiden_min_jaccard",
               "leiden_share_stable", "louvain_mean_jaccard", "louvain_min_jaccard",
               "louvain_share_stable"], reproduced)

    print("[4/4] 写结论摘要", flush=True)
    le, lo = stats["Leiden"], stats["Louvain"]
    gap, se = lo["mean"] - le["mean"], math.hypot(le["se"], lo["se"])
    low, high = gap - 1.96 * se, gap + 1.96 * se
    unclear = low <= 0 <= high
    first = count_rows[0]
    unstable = [r for r in reproduced if float(r[4]) < STABLE_JACCARD]
    lines = [
        "# 划分稳定性摘要", "",
        f"两种方法各运行 {len(SEEDS)} 个种子（{SEEDS[0]}–{SEEDS[-1]}），各有 {n_pairs:,} 对 ARI。", "",
        "## 两种方法的总体稳定性", "",
        "| 方法 | ARI 均值 | 刀切标准误 | 最小 | 最大 | >0.9 的对数 | <0.8 的对数 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    lines += [f"| {m} | {s['mean']:.4f} | {s['se']:.4f} | {s['low']:.4f} | {s['high']:.4f} "
              f"| {s['gt']} | {s['lt']} |" for m, s in stats.items()]
    lines += [
        "", f"Louvain 减 Leiden 的差为 {gap:.4f}，标准误 {se:.4f}，近似 95% 区间 "
        f"[{low:.4f}, {high:.4f}]。" + ("区间包含 0，没有证据表明哪种方法更稳。" if unclear
                                       else "区间不含 0，两种方法的稳定性有差异。"),
        "各对 ARI 共用种子，不是独立样本，标准误按种子刀切得到。", "",
        "## 为什么用 50 个种子", "",
        f"从 {len(SEEDS)} 个种子中随机抽 {GROUP_SIZE} 个，重复 {SUBSET_DRAWS:,} 次，ARI 均值的标准差为 "
        f"Leiden {le['sd10']:.4f}、Louvain {lo['sd10']:.4f}，比两种方法的差距更大。",
        f"这些均值高于 {len(SEEDS)} 个种子总体均值的比例为 Leiden {le['above']:.0%}、Louvain {lo['above']:.0%}，"
        "即 10 个种子的均值波动大，但没有系统性偏高或偏低。", "",
        "| 种子数 | Leiden 均值 | Louvain 均值 | Louvain − Leiden | Leiden 选中的种子 | 与最终划分的 ARI | 归属不同的主播数 |",
        "|---:|---:|---:|---:|---:|---:|---:|",
    ]
    lines += [f"| {r[0]} | {float(r[1]):.4f} | {float(r[2]):.4f} | {float(r[3]):.4f} | {r[4]} "
              f"| {float(r[5]):.4f} | {r[6]} |" for r in count_rows]
    lines += [
        "", f"只用前 {first[0]} 个种子会选中 {first[4]}，用 {len(SEEDS)} 个选中 {chosen_seed}，"
        f"两份划分有 {first[6]} 名主播归属不同。", "",
        "## 分组观察", "",
        "| 组 | 种子 | Leiden 均值 | Louvain 均值 |", "|---:|---|---:|---:|",
    ]
    lines += [f"| {g + 1} | {SEEDS[g * GROUP_SIZE]}–{SEEDS[(g + 1) * GROUP_SIZE - 1]} "
              f"| {group_means['Leiden'][g]:.4f} | {group_means['Louvain'][g]:.4f} |"
              for g in range(len(group_means["Leiden"]))]
    lines += [
        "", "哪种方法的均值更高随组变化，与上面的区间一致。", "",
        "## 选定划分中各社区的重现程度", "",
        f"对每个社区，在其余 {len(SEEDS) - 1} 次 Leiden 中找最相近的社区并算 Jaccard 系数，"
        f"统计系数不低于 {STABLE_JACCARD} 的次数占比。占比低于 {STABLE_JACCARD:.0%} 的社区：", "",
        "| 社区 | 主播数 | 平均 Jaccard | 重现占比（Leiden） | 重现占比（Louvain，50 次） |",
        "|---:|---:|---:|---:|---:|",
    ]
    lines += [f"| {r[0]} | {r[1]} | {float(r[2]):.3f} | {float(r[4]):.0%} | {float(r[7]):.0%} |"
              for r in unstable]
    lines += ["", "引用这些社区的结论时应同时说明其边界随种子变化。全部社区见 `community_stability.csv`。"]
    write_text("stability_summary.md", lines)
    print(f"完成：差距 {gap:.4f}，标准误 {se:.4f}；重现占比偏低的社区 {[r[0] for r in unstable]}")


if __name__ == "__main__":
    main()
