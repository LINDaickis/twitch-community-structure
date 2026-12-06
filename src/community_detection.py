"""Compare Leiden and Louvain and select the shared partition."""

import hashlib
import json
import platform
import random
from collections import Counter
from itertools import combinations

import igraph as ig
import leidenalg as la
import numpy as np
import sklearn
from sklearn.metrics import adjusted_rand_score

from communities_common import (FLOW_PATH, G1_PATH, G2_PATH, HERE, LEIDEN_ITERATIONS, METHODS, NODES_PATH, OUT,
                    RESOLUTION, SEEDS, WEIGHTS, load_g1, read_csv, write_csv)


def run_once(g1, method, seed):
    if method == "Leiden":

        part = la.find_partition(
            g1, la.RBConfigurationVertexPartition, weights=WEIGHTS,
            resolution_parameter=RESOLUTION, n_iterations=LEIDEN_ITERATIONS, seed=seed,
        )
    else:
        ig.set_random_number_generator(random.Random(seed))
        part = g1.community_multilevel(weights=WEIGHTS, resolution=RESOLUTION)
    return list(part.membership)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    print("[1/4] 读取 G1", flush=True)
    g1, sids = load_g1()
    assert sids == sorted(sids), "G1 顶点应按 sid 升序排列"
    assert set(sids) == {int(r["sid"]) for r in read_csv(NODES_PATH)}, "G1 与节点表的 sid 不一致"

    print(f"[2/4] 运行 Leiden 与 Louvain，各 {len(SEEDS)} 个种子", flush=True)
    labels = {m: [run_once(g1, m, s) for s in SEEDS] for m in METHODS}

    print("[3/4] 计算种子间 ARI", flush=True)
    ari = {}
    pair_rows = []
    for m in METHODS:
        matrix = np.full((len(SEEDS), len(SEEDS)), np.nan)
        for i, j in combinations(range(len(SEEDS)), 2):
            matrix[i, j] = matrix[j, i] = adjusted_rand_score(labels[m][i], labels[m][j])
            pair_rows.append((m, SEEDS[i], SEEDS[j], repr(float(matrix[i, j]))))
        ari[m] = matrix
        print(f"      {m:8s} 均值 {np.nanmean(matrix):.4f}", flush=True)

    print("[4/4] 选定划分并写出结果", flush=True)

    chosen = int(np.argmax(np.nanmean(ari["Leiden"], axis=1)))
    membership = labels["Leiden"][chosen]

    write_csv(OUT / "partitions_all.csv",
              ["sid"] + [f"{m}_{s}" for m in METHODS for s in SEEDS],
              zip(sids, *(labels[m][k] for m in METHODS for k in range(len(SEEDS)))))
    write_csv(OUT / "ari_pairs.csv", ["method", "seed_a", "seed_b", "ari"], pair_rows)
    write_csv(OUT / "communities.csv", ["sid", "community_id"], zip(sids, membership))

    rows = []
    for m in METHODS:
        for k, seed in enumerate(SEEDS):
            others = np.delete(ari[m][k], k)
            sizes = sorted(Counter(labels[m][k]).values(), reverse=True)
            rows.append((
                "G1", WEIGHTS, RESOLUTION, m, seed,
                f"{g1.modularity(labels[m][k], weights=WEIGHTS):.6f}", len(sizes),
                f"{others.mean():.6f}", f"{others.std(ddof=1):.6f}",
                sizes[0], f"{np.median(sizes):g}", ";".join(map(str, sizes)),
                int(m == "Leiden" and k == chosen),
            ))
    write_csv(OUT / "method_comparison.csv",
              ["graph", "weights", "resolution", "method", "seed", "modularity", "n_communities",
               "mean_ari_vs_others", "std_ari_vs_others", "largest_community",
               "median_community_size", "size_distribution", "is_chosen"], rows)

    root = ROOT
    meta = {
        "seeds": SEEDS,
        "resolution": RESOLUTION,
        "weight_attribute": WEIGHTS,
        "methods": list(METHODS),
        "leiden_partition_type": "RBConfigurationVertexPartition",
        "leiden_n_iterations": LEIDEN_ITERATIONS,
        "louvain_implementation": "igraph.Graph.community_multilevel",
        "chosen_method": "Leiden",
        "chosen_seed": SEEDS[chosen],
        "chosen_mean_ari": float(np.nanmean(ari["Leiden"][chosen])),
        "chosen_modularity": g1.modularity(membership, weights=WEIGHTS),
        "chosen_n_communities": len(set(membership)),
        "n_nodes": g1.vcount(),
        "n_edges_g1": g1.ecount(),
        "n_edges_g2": len(read_csv(FLOW_PATH)),
        "modularity_convention": "igraph Graph.modularity(weights='cosine')",
        "ari_implementation": "sklearn.metrics.adjusted_rand_score",
        "versions": {"python": platform.python_version(), "igraph": ig.__version__,
                     "leidenalg": la.__version__, "numpy": np.__version__,
                     "scikit-learn": sklearn.__version__},
        "inputs_sha256": {p.relative_to(root).as_posix(): sha256(p)
                          for p in (G1_PATH, G2_PATH, NODES_PATH, FLOW_PATH)},
    }
    (OUT / "run_metadata.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"完成：Leiden seed={meta['chosen_seed']}，{meta['chosen_n_communities']} 个社区，"
          f"模块度 {meta['chosen_modularity']:.4f}，平均 ARI {meta['chosen_mean_ari']:.4f}")


if __name__ == "__main__":
    main()
