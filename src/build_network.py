"""Clean viewing records and build the G1 and G2 networks."""

from pathlib import Path
import sys
import csv
import gzip
import hashlib
import json
import math
import random
import time
from collections import Counter, defaultdict
import numpy as np
import scipy
from scipy.sparse import csr_matrix
from scipy.stats import hypergeom, spearmanr
import igraph as ig
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "output" / "network"


PARAMETERS = dict(
    seed=20261130,
    min_selection_viewers=50,
    min_shared=5,
    alpha=0.01,
    transition_max_rounds=3,
    overlap_max_rounds=3,
    sensitivity_max_rounds=(1, 2, 3),
    block_size=256,
)


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def save_graphs(out):
    with (out / "nodes.csv").open(newline="", encoding="utf-8") as file:
        nodes = sorted(csv.DictReader(file), key=lambda r: int(r["sid"]))
    sid_to_index = {int(row["sid"]): i for i, row in enumerate(nodes)}
    graphs = {}
    for filename, edge_file, directed, endpoints, attributes in [
        ("g1.graphml", "edges_coaudience.csv", False, ("sid_a", "sid_b"),
         {"shared": int, "cosine": float, "p_adjusted": float, "log_p_adjusted": float}),
        ("g2.graphml", "edges_flow.csv", True, ("src", "dst"),
         {"count": int, "viewer_count": int, "direct_count": int, "overlap_count": int}),
    ]:
        with (out / edge_file).open(newline="", encoding="utf-8") as file:
            edges = list(csv.DictReader(file))
        graph = ig.Graph(n=len(nodes), directed=directed)

        graph.vs["name"] = [str(row["sid"]) for row in nodes]
        graph.vs["streamer"] = [row["streamer"] for row in nodes]
        for key in ["sid", "viewers", "viewers_selection", "viewers_evaluation"]:
            graph.vs[key] = [int(row[key]) for row in nodes]
        graph.add_edges([
            (sid_to_index[int(row[endpoints[0]])], sid_to_index[int(row[endpoints[1]])])
            for row in edges
        ])
        for key, convert in attributes.items():
            graph.es[key] = [convert(row[key]) for row in edges]
        graph["description"] = "shared audience" if not directed else "observed clear channel turns: direct or bounded two-channel overlap"
        graph["interval_convention"] = "[start, stop)"
        graph["weight_attribute"] = "cosine" if not directed else "count"
        graph["parameters_json"] = json.dumps(PARAMETERS, sort_keys=True)
        graph.write_graphml(str(out / filename))
        graphs["G2" if directed else "G1"] = graph
        print(f"已保存 {filename}：{graph.vcount()} 节点，{graph.ecount()} 边", flush=True)
    return graphs


def transitions(sessions, max_rounds, counts, max_overlap_rounds=3):
    changes = defaultdict(Counter)
    for _, channel, start, stop in sessions:
        if start == stop:
            counts["empty_intervals"] += 1
            continue
        changes[start][channel] += 1
        changes[stop][channel] -= 1
    times = sorted(changes)
    active = Counter()
    origin = None
    origin_end = None
    phase = "blocked"
    pair = None
    pair_start = None
    for i, start in enumerate(times[:-1]):
        for channel, change in changes[start].items():
            active[channel] += change
            if active[channel] == 0:
                del active[channel]
        end = times[i + 1]
        state = frozenset(active)
        kind = "singleton_ticks" if len(state) == 1 else "multi_ticks" if state else "empty_ticks"
        counts[kind] += end - start
        if len(state) == 1:
            target = next(iter(state))
            if origin is not None and target != origin:
                if phase in ("single", "empty"):
                    delta = start - origin_end + 1
                    if delta <= max_rounds:
                        yield origin, target, delta, "direct"
                elif phase == "pair" and target in pair:
                    duration = start - pair_start
                    if duration <= max_overlap_rounds:
                        yield origin, target, duration, "overlap"

            origin, origin_end, phase = target, end, "single"
            pair = pair_start = None
        elif not state:

            phase = "empty" if phase in ("single", "empty") else "blocked"
        elif len(state) == 2 and origin is not None:
            if phase == "single" and origin in state:
                pair, pair_start, phase = state, start, "pair"
            elif not (phase == "pair" and state == pair):
                phase = "blocked"
        else:
            phase = "blocked"


def write_flow_sensitivity(out, flows, viewer_counts, all_events, type_flows, node_count, primary):
    def strength(edges):
        values = np.zeros(node_count, dtype=np.int64)
        for (a, b), count in edges.items():
            values[a] += count
            values[b] += count
        return values

    baseline = flows[primary]
    base_strength = strength(baseline)
    top_n = min(20, node_count)
    base_top = set(sorted(range(node_count), key=lambda s: (-base_strength[s], s))[:top_n])
    rows = []
    for setting, edges in sorted(flows.items()):
        values = strength(edges)
        top = set(sorted(range(node_count), key=lambda s: (-values[s], s))[:top_n])
        union = set(edges) | set(baseline)
        correlation = spearmanr(base_strength, values).statistic if np.ptp(values) and np.ptp(base_strength) else None
        rows.append((*setting, setting == primary, all_events[setting], sum(edges.values()),
                     sum(type_flows[setting]["direct"].values()), sum(type_flows[setting]["overlap"].values()),
                     len(edges), sum(viewer_counts[setting].values()),
                     len(set(edges) & set(baseline)) / len(union) if union else 1.0,
                     correlation, len(top & base_top)))
    write_csv(out / "g2_window_sensitivity.csv",
              ["max_rounds", "max_overlap_rounds", "is_primary", "all_channel_events", "candidate_events", "direct_events", "overlap_events", "edges",
               "edge_viewer_pairs", "edge_jaccard_vs_primary", "incident_strength_spearman_vs_primary",
               "common_top20_incident_strength"], rows)


def main():
    input_file = ROOT / "data" / "100k_a.csv"
    out = BASE
    out.mkdir(parents=True, exist_ok=True)
    cfg = PARAMETERS
    start = time.time()


    print("1/5 读取并清洗数据", flush=True)
    sessions_by_viewer = defaultdict(list)
    stats = Counter(
        {
            key: 0
            for key in [
                "invalid_column_count",
                "missing_fields",
                "invalid_types",
                "negative_times",
                "reversed_times",
                "duplicates_removed",
                "zero_duration_raw_retained",
            ]
        }
    )
    raw_viewers = set()
    raw_channels = set()
    sha = hashlib.sha256()
    with input_file.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            sha.update(block)
    with input_file.open(newline="", encoding="utf-8-sig") as f:
        for r in csv.reader(f):
            stats["raw_rows"] += 1
            if len(r) != 5:
                stats["invalid_column_count"] += 1
                continue
            if r[0]:
                raw_viewers.add(r[0])
            if r[2]:
                raw_channels.add(r[2])
            if any(not x.strip() for x in r):
                stats["missing_fields"] += 1
                continue
            try:
                v, broadcast, channel, a, b = (
                    int(r[0]),
                    r[1],
                    r[2],
                    int(r[3]),
                    int(r[4]),
                )
                int(broadcast)
            except ValueError:
                stats["invalid_types"] += 1
                continue
            if a < 0 or b < 0:
                stats["negative_times"] += 1
                continue
            if b < a:
                stats["reversed_times"] += 1
                continue
            if a == b:
                stats["zero_duration_raw_retained"] += 1

            sessions_by_viewer[v].append((broadcast, sys.intern(channel), a, b))
    clean_channels = set()
    stats["clean_rows"] = 0
    stats["zero_duration_clean"] = 0
    for viewer, records in sessions_by_viewer.items():
        unique = set(records)
        stats["duplicates_removed"] += len(records) - len(unique)

        sessions_by_viewer[viewer] = sorted(
            unique, key=lambda r: (r[2], r[3], r[0], r[1])
        )
        stats["clean_rows"] += len(unique)
        stats["zero_duration_clean"] += sum(r[2] == r[3] for r in unique)
        clean_channels.update(r[1] for r in unique)
    stats["raw_viewers"] = len(raw_viewers)
    stats["raw_channels"] = len(raw_channels)
    stats["clean_viewers"] = len(sessions_by_viewer)
    stats["clean_channels"] = len(clean_channels)
    print(dict(stats), flush=True)

    print("2/5 划分观众并筛选主播", flush=True)
    viewers = sorted(sessions_by_viewer)
    shuffled = viewers.copy()
    random.Random(cfg["seed"]).shuffle(shuffled)
    selection = set(shuffled[: len(shuffled) // 2])
    split = {v: ("selection" if v in selection else "evaluation") for v in viewers}
    write_csv(
        out / "viewer_split.csv",
        ["viewer_id", "split"],
        ((v, split[v]) for v in viewers),
    )

    total_counts = Counter()
    selection_counts = Counter()
    for viewer, records in sessions_by_viewer.items():
        watched = {r[1] for r in records}
        total_counts.update(watched)
        if viewer in selection:
            selection_counts.update(watched)
    audiences = {}
    selection_n = {}
    for name, n in total_counts.items():
        ns = selection_counts[name]
        if ns >= cfg["min_selection_viewers"]:
            audiences[name] = n
            selection_n[name] = ns
    channels = sorted(audiences)
    ids = {c: i for i, c in enumerate(channels)}
    k = len(channels)
    if k < 2:
        raise ValueError("候选主播不足两名，请检查输入数据和观众筛选门槛。")
    write_csv(
        out / "nodes.csv",
        ["sid", "streamer", "viewers", "viewers_selection", "viewers_evaluation"],
        (
            (ids[c], c, audiences[c], selection_n[c], audiences[c] - selection_n[c])
            for c in channels
        ),
    )
    print("Candidate streamers:", k, flush=True)

    print("3/5 整理观众关系并建立 G2", flush=True)
    rows = []
    cols = []
    primary = (cfg["transition_max_rounds"], cfg["overlap_max_rounds"])

    settings = sorted({primary, (primary[0], 0)} |
                      {(h, primary[1]) for h in cfg["sensitivity_max_rounds"]} |
                      {(primary[0], h) for h in cfg["sensitivity_max_rounds"]})
    flows = {setting: Counter() for setting in settings}
    flow_viewers = {setting: Counter() for setting in settings}
    type_flows = {setting: {kind: Counter() for kind in ("direct", "overlap")} for setting in settings}
    all_flow_events = Counter()
    flow_stats = Counter()
    viewer_index = {v: i for i, v in enumerate(viewers)}

    def consume(v, sessions, writer):
        for channel in sorted({x[1] for x in sessions} & ids.keys()):
            sid = ids[channel]
            rows.append(sid)
            cols.append(viewer_index[v])
            writer.writerow((v, sid, split[v]))
        viewer_pairs = {setting: set() for setting in settings}
        for a, b, span, kind in transitions(sessions, max(s[0] for s in settings), flow_stats,
                                           max(s[1] for s in settings)):
            for setting in settings:
                if span <= setting[0 if kind == "direct" else 1]:
                    all_flow_events[setting] += 1
                    if a in ids and b in ids:
                        pair = (ids[a], ids[b])
                        flows[setting][pair] += 1
                        type_flows[setting][kind][pair] += 1
                        viewer_pairs[setting].add(pair)
        for setting in settings:

            flow_viewers[setting].update(viewer_pairs[setting])

    with gzip.open(
        out / "viewer_streamer.csv.gz", "wt", newline="", encoding="utf-8"
    ) as f:
        w = csv.writer(f)
        w.writerow(["viewer_id", "sid", "split"])
        for viewer in viewers:
            consume(viewer, sessions_by_viewer[viewer], w)
    del sessions_by_viewer
    flow = flows[primary]
    flow_stats["eligible_events_all_channels"] = all_flow_events[primary]
    flow_stats["retained_events"] = sum(flow.values())
    flow_stats["retained_direct_events"] = sum(type_flows[primary]["direct"].values())
    flow_stats["retained_overlap_events"] = sum(type_flows[primary]["overlap"].values())
    write_csv(
        out / "edges_flow.csv",
        ["src", "dst", "count", "viewer_count", "direct_count", "overlap_count"],
        ((a, b, n, flow_viewers[primary][a, b], type_flows[primary]["direct"][a,b],
          type_flows[primary]["overlap"][a,b]) for (a, b), n in sorted(flow.items())),
    )
    write_flow_sensitivity(out, flows, flow_viewers, all_flow_events, type_flows, k, primary)


    X = csr_matrix(
        (np.ones(len(rows), dtype=np.int32), (rows, cols)),
        shape=(k, len(viewers)),
        dtype=np.int32,
    )
    sizes = np.asarray(X.sum(axis=1)).ravel()
    m = k * (k - 1) // 2
    g1_edge_count = 0
    tested = 0
    print("4/5 建立 G1 共同观众网络", flush=True)
    with (out / "edges_coaudience.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            ["sid_a", "sid_b", "shared", "cosine", "p_adjusted", "log_p_adjusted"]
        )
        for lo in range(0, k, cfg["block_size"]):
            C = (X[lo : lo + cfg["block_size"]] @ X.T).tocoo()
            a = C.row + lo
            b = C.col
            mask = (a < b) & (C.data >= cfg["min_shared"])
            a = a[mask]
            b = b[mask]
            shared = C.data[mask]
            tested += len(a)


            logp = hypergeom.logsf(shared - 1, len(viewers), sizes[a], sizes[b])
            adjusted = np.minimum(0, logp + math.log(m))
            keep = adjusted < math.log(cfg["alpha"])
            for i, j, n, lp in zip(a[keep], b[keep], shared[keep], adjusted[keep]):
                w.writerow(
                    (
                        int(i),
                        int(j),
                        int(n),
                        float(n / math.sqrt(sizes[i] * sizes[j])),
                        float(math.exp(lp)),
                        float(lp),
                    )
                )
                g1_edge_count += 1
            print(
                f'G1 {min(lo+cfg["block_size"],k)}/{k}: {g1_edge_count} edges',
                flush=True,
            )

    print("5/5 计算网络概况并绘图", flush=True)
    graphs = save_graphs(out)
    summaries = []
    degree_rows = []
    for name, g in graphs.items():
        directed = g.is_directed()
        components = g.connected_components(mode="weak")
        largest = max(components, key=len) if k else []
        d = g.degree(mode="all")
        mean_path = (
            g.subgraph(largest).average_path_length(directed=False, unconn=False)
            if len(largest) > 1 and name == "G1"
            else None
        )
        summaries.append(
            dict(
                graph=name,
                nodes=k,
                edges=g.ecount(),
                density=g.density(loops=False),
                components=len(components),
                component_mode="weak" if directed else "undirected",
                isolates=sum(x == 0 for x in d),
                largest_component_nodes=len(largest),
                largest_component_fraction=len(largest) / k if k else 0,
                mean_degree=sum(d) / k if k else 0,
                largest_component_mean_unweighted_path=mean_path,
            )
        )
        if name == "G1":
            degree_rows = sorted(Counter(d).items())
    write_csv(
        out / "network_summary.csv",
        list(summaries[0]),
        ([s[key] for key in summaries[0]] for s in summaries),
    )
    write_csv(out / "g1_degree_distribution.csv", ["degree", "node_count"], degree_rows)
    plt.rcParams["font.family"] = "Microsoft YaHei"
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    dx, dy = zip(*degree_rows)
    ax[0].scatter(dx, dy, s=12, color="#2563a6")
    ax[0].set(
        xlabel="度（共同观众网络的邻居数）",
        ylabel="主播数",
        title="G1 度分布（包含孤立点）",
    )
    positive = [(x, y) for x, y in degree_rows if x > 0]
    if positive:
        px, py = zip(*positive)
        ax[1].scatter(px, py, s=12, color="#2563a6")
        ax[1].set_xscale("log")
        ax[1].set_yscale("log")
    ax[1].set(
        xlabel="度（对数坐标）", ylabel="主播数（对数坐标）", title="G1 非零度分布"
    )
    for axis in ax:
        axis.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(out / "g1_degree_distribution.png", dpi=180)
    plt.close(fig)
    meta = dict(
        input_file=input_file.name,
        input_bytes=input_file.stat().st_size,
        input_sha256=sha.hexdigest(),
        config=cfg,
        cleaning=dict(stats),
        flow=dict(flow_stats),
        selection_viewers=len(selection),
        evaluation_viewers=len(viewers) - len(selection),
        candidate_streamers=k,
        viewer_streamer_pairs=X.nnz,
        possible_pairs=m,
        pairs_shared_at_least_min=tested,
        network_summary=summaries,
        versions=dict(
            python=sys.version,
            numpy=np.__version__,
            scipy=scipy.__version__,
            igraph=ig.__version__,
            matplotlib=matplotlib.__version__,
        ),
        elapsed_seconds=time.time() - start,
    )
    (out / "metadata.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"完成：{k} 名主播，G1 {g1_edge_count} 条边，G2 {len(flow)} 条边。", flush=True
    )


if __name__ == "__main__":
    main()
