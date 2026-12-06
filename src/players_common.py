"""Shared paths, parameters, and helpers."""

import csv
import itertools
from pathlib import Path

import igraph as ig

ROOT = Path(__file__).resolve().parent.parent
PART1_DIR = ROOT / "src"
PART1_OUT = ROOT / "output" / "network"
PART2_OUT = ROOT / "output" / "communities"
OUT = ROOT / "output" / "key_players"

RAW_PATH = ROOT / "data" / "100k_a.csv"
G1_PATH = PART1_OUT / "g1.graphml"
NODES_PATH = PART1_OUT / "nodes.csv"
FLOW_PATH = PART1_OUT / "edges_flow.csv"
COMMUNITIES_PATH = PART2_OUT / "communities.csv"
PROFILE_PATH = PART2_OUT / "community_profile.csv"
REPRESENTATIVES_PATH = PART2_OUT / "representative_communities.csv"
PARTITIONS_PATH = PART2_OUT / "partitions_all.csv"
PART2_META_PATH = PART2_OUT / "run_metadata.json"

WEIGHTS = "cosine"
TOP_K = 5
MIN_OVERLAP_SIZE = 20
BOOTSTRAP_DRAWS = 2000
BOOTSTRAP_SEED = 20261204
REMOVAL_PERCENTS = (0, 5, 10, 15, 20)
RANDOM_RUNS = 30
RANDOM_SEED = 20261202
TIE_DRAWS = 300
TIE_SEED = 20261203


METRICS = {
    "core": ("G1", "internal_strength"),
    "neighbors": ("G1", "internal_degree"),
    "betweenness": ("G1", "internal_betweenness"),
    "bridge": ("G2", "cross_switches"),
    "bridge_direct": ("G2", "cross_direct"),
    "viewers": ("nodes", "viewers"),
}
PAIRS = [("core", "bridge"), ("core", "betweenness"), ("betweenness", "bridge"),
         ("neighbors", "core"), ("neighbors", "betweenness"), ("neighbors", "bridge"),
         ("viewers", "core"), ("viewers", "betweenness"), ("viewers", "bridge"),
         ("bridge", "bridge_direct")]


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write_csv(path, header, rows):
    OUT.mkdir(exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def write_text(name, lines):
    OUT.mkdir(exist_ok=True)
    (OUT / name).write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def fmt(x, digits=6):
    return "" if x is None else f"{x:.{digits}f}"


def load_g1():
    g1 = ig.Graph.Read_GraphML(str(G1_PATH))
    return g1, [int(v["sid"]) for v in g1.vs]


def load_communities():
    return {int(r["sid"]): int(r["community_id"]) for r in read_csv(COMMUNITIES_PATH)}


def load_streamers():
    return {int(r["sid"]): r["streamer"] for r in read_csv(NODES_PATH)}


def ranks(values):
    order = sorted(values, key=lambda s: (-values[s], s))
    result = {}
    for i, s in enumerate(order, start=1):
        tied = i > 1 and values[s] == values[order[i - 2]]
        result[s] = result[order[i - 2]] if tied else i
    return result


def top_group(values, k=TOP_K):
    order = sorted((s for s in values if values[s] > 0), key=lambda s: (-values[s], s))
    if len(order) <= k or values[order[k - 1]] != values[order[k]]:
        return order[:k], [], 0
    cut = values[order[k - 1]]
    sure = [s for s in order if values[s] > cut]
    return sure, [s for s in order if values[s] == cut], k - len(sure)


def overlap(a, b):
    sure_a, tied_a, need_a = set(a[0]), set(a[1]), a[2]
    sure_b, tied_b, need_b = set(b[0]), set(b[1]), b[2]
    fixed = len(sure_a & sure_b)
    one_a, one_b, joint = len(tied_a & sure_b), len(tied_b & sure_a), len(tied_a & tied_b)

    def picks(need, one, tied):
        return [(x, j) for x in range(min(one, need) + 1) for j in range(min(joint, need - x) + 1)
                if need - x - j <= tied - one - joint]

    low, high = [], []
    for x, j in picks(need_a, one_a, len(tied_a)):
        for y, h in picks(need_b, one_b, len(tied_b)):
            low.append(fixed + x + y + max(0, j + h - joint))
            high.append(fixed + x + y + min(j, h))
    chance_a = need_a / len(tied_a) if tied_a else 0.0
    chance_b = need_b / len(tied_b) if tied_b else 0.0
    expected = fixed + one_a * chance_a + one_b * chance_b + joint * chance_a * chance_b
    return min(low), max(high), expected


def possible_lists(group):
    sure, tied, slots = group
    return [set(sure) | set(extra) for extra in itertools.combinations(tied, slots)]
