"""Build representative streamer case studies."""

import csv
import json
from collections import Counter, defaultdict

import numpy as np

from players_common import (FLOW_PATH, OUT, PART2_META_PATH, PARTITIONS_PATH, PROFILE_PATH,
                    REPRESENTATIVES_PATH, WEIGHTS, load_communities, load_g1, ranks, read_csv,
                    write_csv, write_text)

ROLES = {"core": ("G1", "internal_strength"), "bridge": ("G2", "cross_switches")}


def load_partitions(sids):
    meta = json.loads(PART2_META_PATH.read_text(encoding="utf-8"))
    chosen = (meta["chosen_method"], meta["chosen_seed"])
    with open(PARTITIONS_PATH, newline="", encoding="utf-8") as f:
        header, *rows = list(csv.reader(f))
    table = np.array(rows, dtype=int)
    assert table[:, 0].tolist() == sids
    result = {}
    for k, name in enumerate(header[1:], start=1):
        method, seed = name.split("_")
        if (method, int(seed)) != chosen:
            result[method, int(seed)] = table[:, k]
    return result


def main():
    g1, sids = load_g1()
    vertex = {s: i for i, s in enumerate(sids)}
    community = load_communities()
    players = {int(r["sid"]): r for r in read_csv(OUT / "key_players.csv")}
    evidence = {int(r["sid"]): r for r in read_csv(OUT / "bridge_evidence.csv")}
    windows = read_csv(OUT / "bridge_windows.csv")
    profile = {int(r["community_id"]): r for r in read_csv(PROFILE_PATH)}
    flow = [(int(r["src"]), int(r["dst"]), int(r["count"]), int(r["viewer_count"]))
            for r in read_csv(FLOW_PATH)]
    representatives = [int(r["community_id"]) for r in read_csv(REPRESENTATIVES_PATH)]
    partitions = load_partitions(sids)

    print("[1/3] 选取案例", flush=True)
    cases = []
    for c in representatives:
        ids = [s for s in sids if community[s] == c]
        core = min(ids, key=lambda s: (-float(players[s]["g1_internal_strength"]), s))
        bridge = min(ids, key=lambda s: (-int(players[s]["g2_cross_switches"]), s))
        cases.append((c, "core", core))
        if players[bridge]["g2_cross_status"] == "observed":
            cases.append((c, "bridge", bridge))

    print("[2/3] 在其他划分和其他时间上限下重算名次", flush=True)
    src, dst, count = (np.array([e[k] for e in flow]) for k in range(3))
    src, dst = np.array([vertex[s] for s in src]), np.array([vertex[s] for s in dst])
    robust_rows, robust = [], defaultdict(list)
    for c in representatives:
        target = np.array([community[s] == c for s in sids])
        here = [(role, s) for cc, role, s in cases if cc == c]
        for (method, seed), labels in partitions.items():
            def jaccard(d):
                return (target & (labels == d)).sum() / (target | (labels == d)).sum()
            best = max(np.unique(labels[target]).tolist(), key=lambda d: (jaccard(d), -d))
            inside = np.flatnonzero(labels == best)
            sub = g1.subgraph(inside.tolist())
            core_rank = ranks(dict(zip((int(v["sid"]) for v in sub.vs),
                                       (round(x, 9) for x in sub.strength(weights=WEIGHTS)))))
            across = labels[src] != labels[dst]
            cross = (np.bincount(src[across], count[across], len(sids))
                     + np.bincount(dst[across], count[across], len(sids)))
            bridge_rank = ranks({sids[i]: cross[i] for i in inside if cross[i]})
            for role, s in here:
                member = bool(labels[vertex[s]] == best)
                rank = (core_rank if role == "core" else bridge_rank).get(s)
                robust[c, role, method].append((member, rank))
                robust_rows.append((c, role, s, players[s]["streamer"], method, seed, len(inside),
                                    f"{jaccard(best):.6f}", int(member), "" if rank is None else rank))
    write_csv(OUT / "case_robustness.csv",
              ["community_id", "role", "sid", "streamer", "method", "seed", "matched_community_size",
               "matched_jaccard", "in_matched_community", "rank_in_matched_community"], robust_rows)

    def tally(c, role, method):
        seen = robust[c, role, method]
        return (len(seen), sum(m for m, _ in seen), sum(r == 1 for _, r in seen),
                sum(r is not None and r <= 5 for _, r in seen))

    columns = [k for k in windows[0] if k != "sid"]
    window_rows, window_range = [], {}
    for c, role, s in cases:
        places = []
        for k in columns:
            here = {int(r["sid"]): int(r[k]) for r in windows if community[int(r["sid"])] == c}
            place = ranks({t: n for t, n in here.items() if n}).get(s, "")
            places.append(place)
            window_rows.append((c, role, s, players[s]["streamer"], *k.split("_")[1:], here[s], place))
        window_range[c, role] = min(places), max(places)
    write_csv(OUT / "case_windows.csv",
              ["community_id", "role", "sid", "streamer", "max_rounds", "max_overlap_rounds",
               "g2_cross_switches", "g2_cross_rank"], window_rows)

    print("[3/3] 写出案例", flush=True)
    sends, receives = defaultdict(Counter), defaultdict(Counter)
    edge_support = defaultdict(list)
    for a, b, n, v in flow:
        if community[a] != community[b]:
            sends[a][community[b]] += n
            receives[b][community[a]] += n
            edge_support[a].append((n, v, "流出至", b))
            edge_support[b].append((n, v, "流入自", a))
    copied = ["g1_internal_degree", "g1_internal_degree_rank", "g1_internal_strength",
              "g1_internal_strength_rank", "g1_mean_edge_weight", "g1_internal_betweenness_norm",
              "g1_internal_betweenness_rank", "g2_total_switches", "g2_cross_in", "g2_cross_out",
              "g2_cross_switches", "g2_cross_share", "g2_cross_rank", "g2_cross_direct",
              "g2_cross_direct_rank"]
    proof = ["g2_cross_viewers", "g2_cross_max_by_one_viewer", "g2_cross_top10pct_viewers_share"]
    partner_rows, case_rows = [], []
    for c, role, s in cases:
        p = players[s]
        both = sends[s] + receives[s]
        order = sorted(both, key=lambda d: (-both[d], d))
        if role == "bridge":
            partner_rows += [(c, s, p["streamer"], d, sends[s][d], receives[s][d], both[d]) for d in order]
        case_rows.append((c, role, s, p["streamer"], p["viewers"], *ROLES[role],
                          *(p[k] for k in copied), *(evidence[s][k] for k in proof),
                          profile[c]["cross_share_endpoint"],
                          ";".join(f"{d}:{both[d]}" for d in order[:3]),
                          *tally(c, role, "Leiden"), *tally(c, role, "Louvain"), *window_range[c, role]))
    write_csv(OUT / "case_partners.csv",
              ["community_id", "sid", "streamer", "partner_community", "cross_out", "cross_in",
               "cross_switches"], partner_rows)
    write_csv(OUT / "cases.csv",
              ["community_id", "role", "sid", "streamer", "viewers", "ranking_graph", "ranking_metric",
               *copied, *proof, "community_cross_share_endpoint", "g2_top3_partners",
               *(f"{m}_{k}" for m in ("leiden", "louvain")
                 for k in ("runs", "in_community", "rank1", "top5")),
               "window_bridge_rank_min", "window_bridge_rank_max"], case_rows)

    streamer = {s: p["streamer"] for s, p in players.items()}
    n_windows = len(columns)
    lines = ["# 两个代表社区的关键主播案例", "",
             "核心按 G1 圈内加权度、桥梁按 G2 跨圈次数各取社区内第一名，社区编号来自 "
             "`output/communities/communities.csv`。", ""]
    for c in representatives:
        size = sum(x == c for x in community.values())
        base = float(profile[c]["cross_share_endpoint"])
        lines += [f"## 社区 {c}（{size} 名主播）", "",
                  f"社区内全部主播合计的跨圈占比为 {base:.1%}（端点口径，与逐主播占比可比）。", ""]
        chosen = {role: s for cc, role, s in cases if cc == c}
        for role in ("core", "bridge"):
            if role not in chosen:
                lines += ["### 跨圈桥梁", "", "现有记录中没有跨圈切换，不选桥梁。", ""]
                continue
            s = chosen[role]
            p, e = players[s], evidence[s]
            crossing = (f"跨圈 {int(p['g2_cross_switches']):,} 次（流出 {int(p['g2_cross_out']):,}，"
                        f"流入 {int(p['g2_cross_in']):,}），占全部进出 {int(p['g2_total_switches']):,} 次的 "
                        f"{float(p['g2_cross_share']):.1%}，圈内第 {p['g2_cross_rank']}")
            people = (f"这些跨圈切换来自 {int(e['g2_cross_viewers']):,} 名不同观众，单人最多 "
                      f"{e['g2_cross_max_by_one_viewer']} 次，次数最多的 10% 观众占 "
                      f"{float(e['g2_cross_top10pct_viewers_share']):.1%}")
            core_text = (f"圈内加权度 {float(p['g1_internal_strength']):.2f}，圈内第 "
                         f"{p['g1_internal_strength_rank']}；圈内邻居 {p['g1_internal_degree']} 名，圈内第 "
                         f"{p['g1_internal_degree_rank']}；平均每条边权重 {float(p['g1_mean_edge_weight']):.3f}")
            between = (f"圈内介数第 {p['g1_internal_betweenness_rank']}"
                       f"（归一化 {float(p['g1_internal_betweenness_norm']):.4f}）")
            lines += [f"### {'圈内核心' if role == 'core' else '跨圈桥梁'}：{p['streamer']}", "",
                      f"- 观众数：{int(p['viewers']):,}"]
            if role == "core":
                lines += [f"- 依据（G1）：{core_text}", f"- 对照（G1）：{between}",
                          f"- 对照（G2）：{crossing}"]
            else:
                both = sends[s] + receives[s]
                top3 = sorted(both, key=lambda d: (-both[d], d))[:3]
                biggest = sorted(edge_support[s], key=lambda x: (-x[0], x[3]))[:3]
                lo, hi = window_range[c, role]
                lines += [
                    f"- 依据（G2）：{crossing}",
                    f"- 观众支持（G2）：{people}",
                    "- 主要连接社区（G2）：" + "、".join(
                        f"社区 {d}（{both[d]:,} 次，流出 {sends[s][d]:,}、流入 {receives[s][d]:,}）" for d in top3),
                    "- 次数最多的跨圈边（G2）：" + "、".join(
                        f"{kind} {streamer[o]}（社区 {community[o]}，{n:,} 次，{v:,} 名观众）"
                        for n, v, kind, o in biggest),
                    f"- 只计直接转向（G2）：{int(p['g2_cross_direct']):,} 次，圈内第 {p['g2_cross_direct_rank']}",
                    f"- 换时间上限（G2）：{n_windows} 组时间上限下，圈内名次"
                    + (f"都是第 {lo}" if lo == hi else f"为第 {lo}–{hi}"),
                    f"- 对照（G1）：{core_text}；{between}",
                ]
            for method in ("Leiden", "Louvain"):
                runs, inside, top1, top5 = tally(c, role, method)
                other = "其余 " if method == "Leiden" else ""
                lines.append(f"- 对划分的依赖（{method}）：{other}{runs} 次划分中有 {inside} 次属于对应社区，"
                             f"其中 {top1} 次排第一，{top5} 次在前五")
            lines.append("")
    lines += ["## 解释范围", "",
              "圈内加权度高表示与圈内其他主播共享观众的程度高，不等于邻居最多。桥梁表示观测到的跨社区频道切换多，"
              "切换次数与观众数有关，观众多的频道更容易排在前列。两者都不表示合作、引流或因果影响。"]
    write_text("cases.md", lines)
    for c, role, s in cases:
        print(f"      社区 {c} {role:6s} {streamer[s]}：其余 Leiden {tally(c, role, 'Leiden')}，"
              f"Louvain {tally(c, role, 'Louvain')}，时间窗口名次 {window_range[c, role]}")


if __name__ == "__main__":
    main()
