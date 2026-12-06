"""Shared paths, parameters, and helpers."""

import csv
from collections import defaultdict
from pathlib import Path

import igraph as ig
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
PART1_OUT = ROOT / "output" / "network"
OUT = ROOT / "output" / "communities"

G1_PATH = PART1_OUT / "g1.graphml"
G2_PATH = PART1_OUT / "g2.graphml"
NODES_PATH = PART1_OUT / "nodes.csv"
FLOW_PATH = PART1_OUT / "edges_flow.csv"

METHODS = ("Leiden", "Louvain")
SEEDS = list(range(1130, 1180))
RESOLUTION = 1
WEIGHTS = "cosine"
LEIDEN_ITERATIONS = 2
GROUP_SIZE = 10
SUBSET_DRAWS = 5000
SUBSET_SEED = 20261201
STABLE_JACCARD = 0.75
MIN_REPRESENTATIVE_SIZE = 20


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


def load_g1():
    g1 = ig.Graph.Read_GraphML(str(G1_PATH))
    return g1, [int(v["sid"]) for v in g1.vs]


def load_communities():
    return {int(r["sid"]): int(r["community_id"]) for r in read_csv(OUT / "communities.csv")}


def load_partitions():
    with open(OUT / "partitions_all.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    table = np.array(rows[1:], dtype=int)
    partitions = defaultdict(dict)
    for k, column in enumerate(rows[0][1:], start=1):
        method, seed = column.split("_")
        partitions[method][int(seed)] = table[:, k]
    return table[:, 0].tolist(), partitions


def load_ari_matrix(method):
    position = {s: i for i, s in enumerate(SEEDS)}
    matrix = np.full((len(SEEDS), len(SEEDS)), np.nan)
    for r in read_csv(OUT / "ari_pairs.csv"):
        if r["method"] == method:
            i, j = position[int(r["seed_a"])], position[int(r["seed_b"])]
            matrix[i, j] = matrix[j, i] = float(r["ari"])
    return matrix


def mean_ari(matrix):
    return float(np.nanmean(matrix))
