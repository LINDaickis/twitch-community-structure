"""Audit viewer support and G2 window sensitivity."""

import csv
import importlib.util
import sys
from collections import Counter, defaultdict

from scipy.stats import spearmanr

from players_common import (FLOW_PATH, MIN_OVERLAP_SIZE, OUT, PART1_DIR, RAW_PATH, TOP_K, fmt,
                    load_communities, load_streamers, overlap, read_csv, top_group, write_csv)

OUTPUTS = ("bridge_evidence.csv", "bridge_windows.csv", "bridge_window_check.csv")


def load_network_module():
    spec = importlib.util.spec_from_file_location("build_network", PART1_DIR / "build_network.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    if not RAW_PATH.exists():
        if all((OUT / name).exists() for name in OUTPUTS):
            print(f"没有原始文件 {RAW_PATH.name}，沿用已有的桥梁证据。")
            return
        sys.exit(f"缺少原始文件 {RAW_PATH.name}，无法生成桥梁证据。")

    network = load_network_module()
    cfg = network.PARAMETERS
    primary = (cfg["transition_max_rounds"], cfg["overlap_max_rounds"])
    steps = cfg["sensitivity_max_rounds"]
    settings = sorted({primary, (primary[0], 0)} | {(h, primary[1]) for h in steps}
                      | {(primary[0], h) for h in steps})
    streamer, community = load_streamers(), load_communities()
    sid_of = {name: s for s, name in streamer.items()}

    print("[1/3] 读取原始记录", flush=True)
    sessions = defaultdict(set)
    with RAW_PATH.open(newline="", encoding="utf-8-sig") as f:
        for viewer, broadcast, channel, start, stop in csv.reader(f):
            sessions[int(viewer)].add((broadcast, sys.intern(channel), int(start), int(stop)))

    print("[2/3] 识别切换，统计不同观众与各组时间上限", flush=True)
    cross = {w: Counter() for w in settings}
    edges = {w: Counter() for w in settings}
    by_viewer = defaultdict(list)
    widest = max(w[0] for w in settings), max(w[1] for w in settings)
    for viewer in sorted(sessions):
        own = Counter()
        for a, b, span, kind in network.transitions(sessions[viewer], widest[0], Counter(), widest[1]):
            if a not in sid_of or b not in sid_of:
                continue
            a, b = sid_of[a], sid_of[b]
            for w in settings:
                if span <= w[0 if kind == "direct" else 1]:
                    edges[w][a, b] += 1
                    if community[a] != community[b]:
                        cross[w][a] += 1
                        cross[w][b] += 1
                        if w == primary:
                            own[a] += 1
                            own[b] += 1
        for s, n in own.items():
            by_viewer[s].append(n)
    flow = {(int(r["src"]), int(r["dst"])): int(r["count"]) for r in read_csv(FLOW_PATH)}
    assert dict(edges[primary]) == flow, "重建的 G2 与 edges_flow.csv 不一致"

    print("[3/3] 写出结果", flush=True)
    rows = []
    for s in sorted(streamer):
        counts = sorted(by_viewer[s], reverse=True)
        n, total = len(counts), sum(counts)
        top = sum(counts[:max(1, n // 10)]) if n else 0
        rows.append((s, streamer[s], community[s], total, n, counts[0] if n else 0,
                     fmt(top / total if total else None)))
    write_csv(OUT / "bridge_evidence.csv",
              ["sid", "streamer", "community_id", "g2_cross_switches", "g2_cross_viewers",
               "g2_cross_max_by_one_viewer", "g2_cross_top10pct_viewers_share"], rows)
    write_csv(OUT / "bridge_windows.csv", ["sid"] + [f"cross_{d}_{o}" for d, o in settings],
              [(s, *(cross[w][s] for w in settings)) for s in sorted(streamer)])

    members = defaultdict(list)
    for s in sorted(streamer):
        members[community[s]].append(s)
    compared = [c for c in sorted(members) if len(members[c]) >= MIN_OVERLAP_SIZE]
    multi = [c for c in sorted(members) if len(members[c]) > 1]
    core = {}
    for r in read_csv(OUT / "key_players.csv"):
        core[int(r["sid"])] = float(r["g1_internal_strength"])

    def leaders(w, c):
        best = max(cross[w][s] for s in members[c])
        return {s for s in members[c] if cross[w][s] == best and best}

    table = []
    for w in settings:
        kept, with_core, lowest = [0, 0, 0.0], [0, 0, 0.0], 1.0
        for c in compared:
            here = top_group({s: cross[w][s] for s in members[c]})
            for box, other in ((kept, top_group({s: cross[primary][s] for s in members[c]})),
                               (with_core, top_group({s: core[s] for s in members[c]}))):
                for i, x in enumerate(overlap(here, other)):
                    box[i] += x
            lowest = min(lowest, float(spearmanr([cross[w][s] for s in members[c]],
                                                 [cross[primary][s] for s in members[c]]).statistic))
        if w == primary:
            kept = [TOP_K * len(compared)] * 2 + [float(TOP_K * len(compared))]
        changed = [c for c in multi if not leaders(w, c) & leaders(primary, c)]
        table.append((*w, int(w == primary), sum(edges[w].values()), len(edges[w]),
                      sum(cross[w].values()) // 2, TOP_K * len(compared), kept[0], kept[1], fmt(kept[2]),
                      len(multi), len(multi) - len(changed), ";".join(map(str, changed)), fmt(lowest),
                      with_core[0], with_core[1], fmt(with_core[2])))
    write_csv(OUT / "bridge_window_check.csv",
              ["max_rounds", "max_overlap_rounds", "is_primary", "candidate_events", "edges",
               "cross_community_events", "top_slots", "top5_kept_min", "top5_kept_max",
               "top5_kept_expected", "multi_streamer_communities", "top1_unchanged",
               "top1_changed_communities", "min_spearman_vs_primary", "overlap_core_bridge_min",
               "overlap_core_bridge_max", "overlap_core_bridge_expected"], table)
    others = [r for r in table if not r[2]]
    print(f"完成：重建的 G2 与边表一致；其余 {len(others)} 组时间上限下，前 {TOP_K} 名保留 "
          f"{min(r[7] for r in others)}–{max(r[8] for r in others)}/{others[0][6]}，"
          f"榜首不变的社区 {min(r[11] for r in others)}–{max(r[11] for r in others)}/{others[0][10]}")


if __name__ == "__main__":
    main()
