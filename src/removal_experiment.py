"""Compare targeted and random node removal."""

import math

import numpy as np

from players_common import (OUT, RANDOM_RUNS, RANDOM_SEED, REMOVAL_PERCENTS, TIE_DRAWS, TIE_SEED, fmt,
                    load_communities, load_g1, load_streamers, write_csv)

METHODS = ("degree", "betweenness")


def main():
    g1, sids = load_g1()
    streamer, community = load_streamers(), load_communities()
    n, m = g1.vcount(), g1.ecount()
    isolated = {v for v, d in enumerate(g1.degree()) if d == 0}
    removed_counts = [math.floor(n * p / 100 + 0.5) for p in REMOVAL_PERCENTS]

    def measure(removed):
        gone = set(removed)
        rest = g1.subgraph([v for v in range(n) if v not in gone])
        sizes = rest.connected_components().sizes()
        alone = len(isolated - gone)
        return max(sizes), len(sizes), alone, n - len(gone) - max(sizes) - alone, rest.ecount()

    print("[1/3] 全图度与介数", flush=True)
    value = {"degree": g1.degree(),
             "betweenness": [round(b, 6) for b in g1.betweenness(directed=False, weights=None)]}
    order = {k: sorted(range(n), key=lambda v: (-value[k][v], sids[v])) for k in METHODS}
    place = {k: {v: i for i, v in enumerate(order[k], start=1)} for k in METHODS}
    write_csv(OUT / "removal_ranking.csv",
              ["sid", "streamer", "community_id", "g1_degree", "g1_degree_order", "g1_betweenness",
               "g1_betweenness_order"],
              [(sids[v], streamer[sids[v]], community[sids[v]], value["degree"][v], place["degree"][v],
                f"{value['betweenness'][v]:.6f}", place["betweenness"][v]) for v in order["degree"]])

    print(f"[2/3] 删点，随机基线 {RANDOM_RUNS} 次", flush=True)
    rows, fixed = [], {}
    for k in METHODS:
        for p, size in zip(REMOVAL_PERCENTS, removed_counts):
            lcc, parts, alone, newly, edges = fixed[k, p] = measure(order[k][:size])
            rows.append((k, p, size, n - size, lcc, fmt(lcc / n), "", "", "", parts, alone, newly,
                         edges, fmt(edges / m), 1, fmt((n - size) / n)))
    rng = np.random.default_rng(RANDOM_SEED)
    result = np.zeros((RANDOM_RUNS, len(removed_counts), 5))
    runs = []
    for run in range(RANDOM_RUNS):
        shuffled = rng.permutation(n).tolist()
        for j, (p, size) in enumerate(zip(REMOVAL_PERCENTS, removed_counts)):
            lcc, parts, alone, newly, edges = result[run, j] = measure(shuffled[:size])
            runs.append((run + 1, p, size, int(lcc), fmt(lcc / n), int(parts), int(alone), int(newly),
                         int(edges), fmt(edges / m)))
    for j, (p, size) in enumerate(zip(REMOVAL_PERCENTS, removed_counts)):
        share, mean = result[:, j, 0] / n, result[:, j].mean(axis=0)
        rows.append(("random", p, size, n - size, fmt(mean[0], 4), fmt(share.mean()),
                     fmt(share.std(ddof=1)), fmt(share.min()), fmt(share.max()), fmt(mean[1], 4),
                     fmt(mean[2], 4), fmt(mean[3], 4), fmt(mean[4], 4), fmt(mean[4] / m), RANDOM_RUNS,
                     fmt((n - size) / n)))
    write_csv(OUT / "removal_curves.csv",
              ["strategy", "removed_percent", "removed_nodes", "remaining_nodes", "largest_component",
               "lcc_fraction", "lcc_fraction_sd", "lcc_fraction_min", "lcc_fraction_max", "components",
               "original_isolates_left", "newly_detached", "edges_left", "edge_fraction", "runs",
               "upper_bound"], rows)
    write_csv(OUT / "removal_random_runs.csv",
              ["run", "removed_percent", "removed_nodes", "largest_component", "lcc_fraction",
               "components", "original_isolates_left", "newly_detached", "edges_left", "edge_fraction"],
              runs)

    print(f"[3/3] 边界并列，随机打破 {TIE_DRAWS} 次", flush=True)
    rng = np.random.default_rng(TIE_SEED)
    checks = []
    for k, other in (METHODS, METHODS[::-1]):
        for p, size in zip(REMOVAL_PERCENTS, removed_counts):
            if not size:
                continue
            cut = value[k][order[k][size - 1]]
            above = [v for v in order[k] if value[k][v] > cut]
            tied = [v for v in order[k] if value[k][v] == cut]
            slots = size - len(above)
            draws = 1 if slots == len(tied) else TIE_DRAWS
            seen = []
            for _ in range(draws):
                extra = tied if draws == 1 else rng.choice(tied, slots, replace=False).tolist()
                lcc, _, _, newly, _ = measure(above + extra)
                seen.append((lcc, newly))
            lccs, newlys = zip(*seen)
            checks.append((k, p, size, len(tied), slots, draws, fixed[k, p][0], min(lccs), max(lccs),
                           fixed[k, p][3], min(newlys), max(newlys),
                           fmt(sum(x == fixed[k, p][3] for x in newlys) / draws),
                           len(set(order[k][:size]) & set(order[other][:size]))))
    write_csv(OUT / "removal_tie_check.csv",
              ["strategy", "removed_percent", "removed_nodes", "tied_at_cutoff", "tied_slots", "draws",
               "lcc_reported", "lcc_min", "lcc_max", "newly_detached_reported", "newly_detached_min",
               "newly_detached_max", "share_equal_reported", "overlap_with_other_list"], checks)
    for r in rows:
        print(f"      {r[0]:12s} {r[1]:2d}%  删 {r[2]:3d}  最大分量占比 {r[5]}  因删点脱离 {r[11]}  剩余边 {r[13]}")


if __name__ == "__main__":
    main()
