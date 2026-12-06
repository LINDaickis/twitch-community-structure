"""Rank internal hubs and cross-community connectors."""

import math
from collections import Counter, defaultdict

import numpy as np
from scipy.stats import rankdata, spearmanr

from players_common import (BOOTSTRAP_DRAWS, BOOTSTRAP_SEED, FLOW_PATH, METRICS, MIN_OVERLAP_SIZE,
                    NODES_PATH, OUT, PAIRS, TOP_K, WEIGHTS, fmt, load_communities, load_g1, overlap,
                    possible_lists, ranks, read_csv, top_group, write_csv)


def rho(x, y):
    return None if len(set(x)) < 2 or len(set(y)) < 2 else float(spearmanr(x, y).statistic)


def partial_rho(x, y, z):
    xy, xz, yz = rho(x, y), rho(x, z), rho(y, z)
    if None in (xy, xz, yz) or abs(xz) == 1 or abs(yz) == 1:
        return None
    return (xy - xz * yz) / math.sqrt((1 - xz ** 2) * (1 - yz ** 2))


def main():
    g1, sids = load_g1()
    nodes = {int(r["sid"]): r for r in read_csv(NODES_PATH)}
    viewers = {s: int(r["viewers"]) for s, r in nodes.items()}
    streamer = {s: r["streamer"] for s, r in nodes.items()}
    community = load_communities()
    assert set(community) == set(sids) == set(nodes), "三张表的 sid 不一致"
    members = defaultdict(list)
    for s in sids:
        members[community[s]].append(s)
    vertex = {s: i for i, s in enumerate(sids)}

    print("[1/4] G1 圈内邻居数、加权度与介数", flush=True)
    degree, strength, betweenness, normalized = {}, {}, {}, {}
    for c in sorted(members):
        sub = g1.subgraph([vertex[s] for s in members[c]])
        ids = [int(v["sid"]) for v in sub.vs]
        n = len(ids)
        degree.update(zip(ids, sub.degree()))
        strength.update(zip(ids, sub.strength(weights=WEIGHTS)))

        raw = [round(b, 9) for b in sub.betweenness(directed=False, weights=None)]
        betweenness.update(zip(ids, raw))
        normalized.update(zip(ids, (2 * b / ((n - 1) * (n - 2)) if n > 2 else 0.0 for b in raw)))

    print("[2/4] G2 跨圈次数与占比", flush=True)
    total, cross_in, cross_out, direct = Counter(), Counter(), Counter(), Counter()
    partner = defaultdict(Counter)
    for r in read_csv(FLOW_PATH):
        a, b, n = int(r["src"]), int(r["dst"]), int(r["count"])
        total[a] += n
        total[b] += n
        if community[a] != community[b]:
            cross_out[a] += n
            cross_in[b] += n
            partner[a][community[b]] += n
            partner[b][community[a]] += n
            for s in (a, b):
                direct[s] += int(r["direct_count"])
    cross = {s: cross_in[s] + cross_out[s] for s in sids}
    share = {s: cross[s] / total[s] if total[s] else None for s in sids}

    values = {"core": {s: round(strength[s], 9) for s in sids}, "neighbors": degree,
              "betweenness": betweenness, "bridge": cross,
              "bridge_direct": {s: direct[s] for s in sids}, "viewers": viewers}

    rank = {m: {} for m in METRICS}
    for ids in members.values():
        linked = [s for s in ids if degree[s]]
        rank["core"].update(ranks({s: values["core"][s] for s in linked}))
        rank["neighbors"].update(ranks({s: degree[s] for s in linked}))
        if any(betweenness[s] for s in ids):
            rank["betweenness"].update(ranks({s: betweenness[s] for s in linked}))
        rank["bridge"].update(ranks({s: cross[s] for s in ids if cross[s]}))
        rank["bridge_direct"].update(ranks({s: direct[s] for s in ids if direct[s]}))

    def status(s):
        return "no_switches" if not total[s] else "no_cross_evidence" if not cross[s] else "observed"

    rows = []
    for s in sorted(sids, key=lambda s: (community[s], rank["core"].get(s, math.inf), s)):
        best = min(partner[s], key=lambda c: (-partner[s][c], c)) if partner[s] else ""
        rows.append((
            s, streamer[s], community[s], len(members[community[s]]), viewers[s],
            "observed" if degree[s] else "no_internal_edges",
            degree[s], rank["neighbors"].get(s, ""), fmt(strength[s]), rank["core"].get(s, ""),
            fmt(strength[s] / degree[s] if degree[s] else None),
            fmt(betweenness[s]), fmt(normalized[s]), rank["betweenness"].get(s, ""),
            total[s], cross_in[s], cross_out[s], cross[s], fmt(share[s]), rank["bridge"].get(s, ""),
            status(s), direct[s], rank["bridge_direct"].get(s, ""), best,
            partner[s][best] if partner[s] else 0,
        ))
    write_csv(OUT / "key_players.csv",
              ["sid", "streamer", "community_id", "community_size", "viewers", "g1_internal_status",
               "g1_internal_degree", "g1_internal_degree_rank", "g1_internal_strength",
               "g1_internal_strength_rank", "g1_mean_edge_weight", "g1_internal_betweenness",
               "g1_internal_betweenness_norm", "g1_internal_betweenness_rank", "g2_total_switches",
               "g2_cross_in", "g2_cross_out", "g2_cross_switches", "g2_cross_share", "g2_cross_rank",
               "g2_cross_status", "g2_cross_direct", "g2_cross_direct_rank",
               "g2_top_partner_community", "g2_top_partner_switches"], rows)

    print("[3/4] 每个社区的核心与桥梁第一名", flush=True)

    def first(metric, ids):
        tops = [s for s in ids if rank[metric].get(s) == 1]
        return (tops[0], len(tops)) if tops else (None, 0)

    leaders, same_all = [], []
    for c in sorted(members):
        ids = members[c]
        (core, core_tied), (bridge, bridge_tied) = first("core", ids), first("bridge", ids)
        partial = (partial_rho(*([values[m][s] for s in ids] for m in ("core", "bridge", "viewers")))
                   if len(ids) >= MIN_OVERLAP_SIZE else None)
        if core is not None and core == bridge:
            same_all.append(c)
        bp = max(partner[bridge], key=lambda d: (partner[bridge][d], -d)) if bridge is not None else ""
        leaders.append((
            c, len(ids),
            *(("", "", "", "", "", 0) if core is None else
              (core, streamer[core], viewers[core], fmt(strength[core]), degree[core], core_tied)),
            *(("", "", "", "", "", "", 0) if bridge is None else
              (bridge, streamer[bridge], viewers[bridge], cross[bridge], fmt(share[bridge]), bp, bridge_tied)),
            int(core is not None and core == bridge), fmt(partial),
            "" if len(ids) > 1 else "单人社区，没有圈内边",
        ))
    write_csv(OUT / "community_leaders.csv",
              ["community_id", "n_streamers", "core_sid", "core_streamer", "core_viewers",
               "core_g1_internal_strength", "core_g1_internal_degree", "core_tied", "bridge_sid",
               "bridge_streamer", "bridge_viewers", "bridge_g2_cross_switches",
               "bridge_g2_cross_share", "bridge_g2_top_partner_community", "bridge_tied",
               "same_person", "partial_spearman_core_bridge_given_viewers", "note"], leaders)

    print("[4/4] 两种角色的比较", flush=True)
    compared = [c for c in sorted(members) if len(members[c]) >= MIN_OVERLAP_SIZE]
    groups = {(c, m): top_group({s: values[m][s] for s in members[c]})
              for c in compared for m in METRICS}
    write_csv(OUT / "top_lists.csv",
              ["community_id", "metric", "graph", "measure", "status", "tied_slots", "rank", "sid",
               "streamer", "value"],
              [(c, m, *METRICS[m], kind, slots if kind == "tied" else "", place, s, streamer[s],
                f"{values[m][s]:g}" if isinstance(values[m][s], int) else fmt(values[m][s]))
               for c in compared for m in METRICS
               for sure, tied, slots in [groups[c, m]]
               for kind, place, s in [("sure", ranks({t: values[m][t] for t in sure})[s], s) for s in sure]
               + [("tied", len(sure) + 1, s) for s in tied]])

    def within(m):
        return np.concatenate([rankdata([values[m][s] for s in members[c]]) / len(members[c])
                               for c in compared])

    pooled = {m: within(m) for m in METRICS}
    detail, summary = [], []
    for a, b in PAIRS:
        low = high = expected = 0
        for c in compared:
            n = len(members[c])
            lo, hi, mean = overlap(groups[c, a], groups[c, b])
            low, high, expected = low + lo, high + hi, expected + mean
            detail.append((c, n, a, b, lo, hi, fmt(mean), fmt(TOP_K * TOP_K / n),
                           fmt(rho(*([values[m][s] for s in members[c]] for m in (a, b))))))
        summary.append((a, b, len(compared), TOP_K * len(compared), low, high, fmt(expected),
                        fmt(sum(TOP_K * TOP_K / len(members[c]) for c in compared)),
                        fmt(rho(pooled[a], pooled[b]))))
    write_csv(OUT / "role_overlap.csv",
              ["community_id", "n_streamers", "metric_a", "metric_b", "overlap_min", "overlap_max",
               "overlap_expected", "random_expected", "spearman"], detail)
    write_csv(OUT / "role_summary.csv",
              ["metric_a", "metric_b", "communities", "top_slots", "overlap_min", "overlap_max",
               "overlap_expected", "random_expected", "within_community_spearman"], summary)


    triple = [[len(x & y & z) for x in possible_lists(groups[c, "core"])
               for y in possible_lists(groups[c, "bridge"]) for z in possible_lists(groups[c, "viewers"])]
              for c in compared]

    start = np.cumsum([0] + [len(members[c]) for c in compared])
    blocks = [np.arange(start[i], start[i + 1]) for i in range(len(compared))]
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    draws = []
    for _ in range(BOOTSTRAP_DRAWS):
        idx = np.concatenate([blocks[i] for i in rng.integers(0, len(blocks), len(blocks))])
        draws.append(partial_rho(*(pooled[m][idx] for m in ("core", "bridge", "viewers"))))
    low, high = np.quantile(draws, [0.025, 0.975])
    multi = [c for c in members if len(members[c]) > 1]
    tied_lists = [c for c in compared if groups[c, "betweenness"][1]]
    same_direct = sum(first("bridge", members[c])[0] == first("bridge_direct", members[c])[0] for c in multi)
    partials = [r[-2] for r in leaders if r[-2] != ""]
    write_csv(OUT / "role_facts.csv", ["item", "value"], [
        ("communities_total", len(members)),
        ("communities_multi_streamer", len(multi)),
        ("communities_compared", len(compared)),
        ("streamers_compared", len(pooled["core"])),
        ("partial_core_bridge_given_viewers", fmt(partial_rho(*(pooled[m] for m in ("core", "bridge", "viewers"))))),
        ("partial_ci_low", fmt(float(low))),
        ("partial_ci_high", fmt(float(high))),
        ("partial_negative_communities", sum(float(p) < 0 for p in partials)),
        ("core_bridge_viewers_min", sum(min(t) for t in triple)),
        ("core_bridge_viewers_max", sum(max(t) for t in triple)),
        ("core_bridge_viewers_expected", fmt(sum(sum(t) / len(t) for t in triple))),
        ("same_top1_compared", sum(c in compared for c in same_all)),
        ("same_top1_multi_streamer", len(same_all)),
        ("same_top1_bridge_direct_multi_streamer", same_direct),
        ("betweenness_top5_tied_communities", ";".join(map(str, tied_lists))),
        ("streamers_without_internal_edges", sum(not degree[s] for s in sids)),
        ("streamers_without_cross_evidence", sum(status(s) == "no_cross_evidence" for s in sids)),
        ("streamers_without_switches", sum(status(s) == "no_switches" for s in sids)),
    ])
    a, b, _, slots, lo, hi, mean, chance, r = summary[0]
    print(f"完成：{len(rows)} 名主播，{len(compared)} 个社区参与比较；核心与桥梁的前 {TOP_K} 名重合 "
          f"{lo}–{hi}/{slots}（随机期望 {float(chance):.1f}）")


if __name__ == "__main__":
    main()
