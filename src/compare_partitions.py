"""Compare membership across algorithms."""

import numpy as np
from scipy.optimize import linear_sum_assignment
from sklearn.metrics import adjusted_rand_score

from communities_common import OUT, load_partitions, read_csv, write_text


def main():
    sids, partitions = load_partitions()
    seed = next(int(r["seed"]) for r in read_csv(OUT / "method_comparison.csv") if r["is_chosen"] == "1")
    leiden, louvain = partitions["Leiden"][seed], partitions["Louvain"][seed]
    table = np.zeros((leiden.max() + 1, louvain.max() + 1), dtype=int)
    np.add.at(table, (leiden, louvain), 1)
    rows, cols = linear_sum_assignment(-table)
    partner = dict(zip(rows.tolist(), cols.tolist()))
    n, same = len(sids), int(table[rows, cols].sum())

    lines = [
        "# 两种算法的划分差异", "",
        f"同一 seed={seed}、同一 G1、cosine 权重、分辨率 1。",
        f"Leiden 有 {table.shape[0]} 个社区（即 `communities.csv`），Louvain 有 {table.shape[1]} 个，"
        f"两者 ARI = {adjusted_rand_score(leiden, louvain):.4f}。", "",
        f"一对一匹配后，{same:,}/{n:,} 名主播（{same / n:.1%}）归属一致，"
        f"{n - same} 名（{(n - same) / n:.1%}）不同。", "",
        "## 归属有差异的 Leiden 社区", "",
        "| Leiden 社区 | 主播数 | 匹配的 Louvain 社区 | 一致人数 | 在 Louvain 中的全部去向 |",
        "|---:|---:|---|---:|---|",
    ]

    def spread(counts):
        order = sorted(np.flatnonzero(counts), key=lambda k: (-counts[k], k))
        return "、".join(f"社区 {k}（{counts[k]} 人）" for k in order)

    changed = []
    for c in range(table.shape[0]):
        d = partner.get(c)
        kept = int(table[c, d]) if d is not None else 0
        size = int(table[c].sum())
        if kept == size:
            continue
        changed.append(c)
        lines.append(f"| {c} | {size} | {'无' if d is None else d} | {kept} | {spread(table[c])} |")
    lines += ["", f"其余 {table.shape[0] - len(changed)} 个社区的成员在 Louvain 中全部落入各自匹配的社区。", "",
              "## 由多个 Leiden 社区组成的 Louvain 社区", "",
              "按来自非主体社区的人数从多到少排列。", "",
              "| Louvain 社区 | 主播数 | 来源 |", "|---:|---:|---|"]
    mixed = [d for d in range(table.shape[1]) if (table[:, d] > 0).sum() > 1]
    for d in sorted(mixed, key=lambda d: (table[:, d].max() - table[:, d].sum(), d)):
        lines.append(f"| {d} | {table[:, d].sum()} | {spread(table[:, d])} |")
    write_text("partition_comparison.md", lines)
    print(f"完成：一对一匹配一致 {same}/{n}（{same / n:.1%}），不同 {n - same}")


if __name__ == "__main__":
    main()
