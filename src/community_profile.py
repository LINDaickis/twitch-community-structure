"""Summarize communities and select representative cases."""

from collections import Counter, defaultdict

import numpy as np

from communities_common import (FLOW_PATH, HERE, MIN_REPRESENTATIVE_SIZE, NODES_PATH, OUT, STABLE_JACCARD,
                    WEIGHTS, load_communities, load_g1, read_csv, write_csv, write_text)


def top(counter, k):
    return sorted(counter.items(), key=lambda x: (-x[1], x[0]))[:k]


def main():
    g1, sids = load_g1()
    communities = load_communities()
    nodes = read_csv(NODES_PATH)
    name = {int(r["sid"]): r["streamer"] for r in nodes}
    viewers = {int(r["sid"]): int(r["viewers"]) for r in nodes}
    assert set(communities) == set(name), "社区表与节点表的 sid 不一致"
    members = defaultdict(list)
    for v, sid in enumerate(sids):
        members[communities[sid]].append(v)


    internal, cross_out, cross_in = Counter(), Counter(), Counter()
    to_partner, from_partner = defaultdict(Counter), defaultdict(Counter)
    for r in read_csv(FLOW_PATH):
        a, b, n = communities[int(r["src"])], communities[int(r["dst"])], int(r["count"])
        if a == b:
            internal[a] += n
        else:
            cross_out[a] += n
            cross_in[b] += n
            to_partner[a][b] += n
            from_partner[b][a] += n

    profile = {}
    for c in sorted(members):
        sub = g1.subgraph(members[c])
        n = sub.vcount()
        cross = cross_out[c] + cross_in[c]
        partner, switches = top(to_partner[c] + from_partner[c], 1)[0] if cross else ("", 0)
        profile[c] = dict(
            n=n, density=2 * sub.ecount() / (n * (n - 1)) if n > 1 else 0.0, cross=cross,

            share=cross / (internal[c] + cross) if internal[c] + cross else None,

            endpoint=cross / (2 * internal[c] + cross) if internal[c] + cross else None,
            partner=partner, switches=switches)

    def ratio(x):
        return "" if x is None else f"{x:.6f}"

    write_csv(OUT / "community_profile.csv",
              ["community_id", "n_streamers", "internal_density", "internal_switches", "cross_out",
               "cross_in", "cross_share", "cross_share_endpoint", "top_partner_community",
               "top_partner_switches"],
              [(c, p["n"], f"{p['density']:.6f}", internal[c], cross_out[c], cross_in[c],
                ratio(p["share"]), ratio(p["endpoint"]), p["partner"], p["switches"])
               for c, p in profile.items()])
    write_csv(OUT / "community_sizes.csv", ["community_id", "n_streamers"],
              [(c, p["n"]) for c, p in profile.items()])


    largest = max(profile, key=lambda c: profile[c]["n"])
    eligible = [c for c in profile if profile[c]["n"] >= MIN_REPRESENTATIVE_SIZE and c != largest]
    outward = max(eligible, key=lambda c: profile[c]["share"])
    roles = [("largest", largest, "规模最大"), ("highest_cross_share", outward, "跨圈占比最高")]
    stability = {int(r["community_id"]): r for r in read_csv(OUT / "community_stability.csv")}
    evidence = read_csv(HERE / "channel_evidence.csv")

    write_csv(OUT / "representative_communities.csv",
              ["community_id", "role", "n_streamers", "internal_density", "cross_share",
               "cross_share_endpoint", "leiden_share_stable", "louvain_share_stable"],
              [(c, role, profile[c]["n"], f"{profile[c]['density']:.6f}", ratio(profile[c]["share"]),
                ratio(profile[c]["endpoint"]), stability[c]["leiden_share_stable"],
                stability[c]["louvain_share_stable"]) for role, c, _ in roles])

    lines = [
        "# 两个代表社区", "",
        f"选取规则：规模最大的社区，以及主播数不少于 {MIN_REPRESENTATIVE_SIZE} 的社区中跨圈占比最高的社区。",
        "社区编号来自 `communities.csv`。", "",
    ]
    for _, c, label in roles:
        p, s = profile[c], stability[c]
        ids = [sids[v] for v in members[c]]
        counts = [viewers[i] for i in ids]
        sub = g1.subgraph(members[c])
        strength = dict(zip((int(v["sid"]) for v in sub.vs), sub.strength(weights=WEIGHTS)))
        by_viewers = sorted(ids, key=lambda i: (-viewers[i], i))[:5]
        by_strength = sorted(ids, key=lambda i: (-strength[i], i))[:5]
        rank = {name[i]: k + 1 for k, i in enumerate(sorted(ids, key=lambda i: (-viewers[i], i)))}
        lines += [
            f"## 社区 {c} · {label}", "",
            f"- 主播数：{p['n']}",
            f"- 观众数：中位数 {np.median(counts):g}，范围 {min(counts):,}–{max(counts):,}（`nodes.csv`）",
            f"- G1 内部密度：{p['density']:.3f}",
            f"- 圈内切换 {internal[c]:,} 次，跨圈流出 {cross_out[c]:,} 次，跨圈流入 {cross_in[c]:,} 次（G2）",
            f"- 跨圈占比：按事件计 {p['share']:.1%}；按端点计 {p['endpoint']:.1%}（与逐主播口径一致）",
            "- 跨圈流出前三：" + "、".join(f"社区 {k}（{v:,} 次）" for k, v in top(to_partner[c], 3)),
            "- 跨圈流入前三：" + "、".join(f"社区 {k}（{v:,} 次）" for k, v in top(from_partner[c], 3)),
            f"- 主要连接社区：社区 {p['partner']}（流入流出合计 {p['switches']:,} 次）",
            "- 观众数前五：" + "、".join(f"{name[i]}（{viewers[i]:,}）" for i in by_viewers),
            "- 圈内加权度前五：" + "、".join(f"{name[i]}（{strength[i]:.2f}）" for i in by_strength),
            f"- 划分稳定性：在其余 49 次 Leiden 中有 {float(s['leiden_share_stable']):.0%} 能较好重现"
            f"（Jaccard ≥ {STABLE_JACCARD}），在 50 次 Louvain 中为 {float(s['louvain_share_stable']):.0%}", "",
            "频道资料：", "", "| 频道 | 社区内观众数排名 | 可核实的资料 | 来源 |", "|---|---:|---|---|",
        ]
        for e in (e for e in evidence if int(e["community_id"]) == c):
            assert e["streamer"] in rank, f"{e['streamer']} 不在社区 {c}"
            lines.append(f"| {e['streamer']} | {rank[e['streamer']]} | {e['fact']} "
                         f"| [维基百科]({e['source_url']})（{e['checked_on']} 核对） |")
        lines.append("")
    lines += [
        "## 解释范围", "",
        "频道资料只说明所列频道，不外推到整个社区。资料描述频道主的公开经历，不等于数据采集期间直播的内容。", "",
    ]
    write_text("representative_communities.md", lines)
    print(f"完成：{len(profile)} 个社区，代表社区 {[c for _, c, _ in roles]}")


if __name__ == "__main__":
    main()
