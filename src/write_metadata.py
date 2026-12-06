"""Record parameters and input and output checksums."""

import hashlib
import json
import platform

import igraph as ig
import matplotlib
import numpy as np
import scipy

import players_common
from players_common import (COMMUNITIES_PATH, FLOW_PATH, G1_PATH, NODES_PATH, OUT, PART2_META_PATH,
                    PARTITIONS_PATH, PROFILE_PATH, RAW_PATH, REPRESENTATIVES_PATH, ROOT, read_csv)

INPUTS = (G1_PATH, NODES_PATH, FLOW_PATH, COMMUNITIES_PATH, PROFILE_PATH, REPRESENTATIVES_PATH,
          PARTITIONS_PATH, PART2_META_PATH)
PARAMETERS = ("WEIGHTS", "TOP_K", "MIN_OVERLAP_SIZE", "BOOTSTRAP_DRAWS", "BOOTSTRAP_SEED",
              "REMOVAL_PERCENTS", "RANDOM_RUNS", "RANDOM_SEED", "TIE_DRAWS", "TIE_SEED")
OUTPUTS = {
    "key_players.csv", "community_leaders.csv", "top_lists.csv", "role_overlap.csv",
    "role_summary.csv", "role_facts.csv", "bridge_evidence.csv", "bridge_windows.csv",
    "bridge_window_check.csv", "cases.csv", "case_partners.csv", "case_robustness.csv",
    "case_windows.csv", "cases.md", "removal_ranking.csv", "removal_curves.csv",
    "removal_random_runs.csv", "removal_tie_check.csv", "toy_example.csv", "toy_example.png",
    "removal_curves.png", "role_scatter.png",
}


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    expected = OUTPUTS | {f"role_scatter_c{r['community_id']}.png" for r in read_csv(REPRESENTATIVES_PATH)}
    found = {p.name for p in OUT.iterdir()} - {"run_metadata.json"}
    assert found == expected, f"输出文件不符：缺 {sorted(expected - found)}，多 {sorted(found - expected)}"
    meta = {
        "parameters": {k.lower(): getattr(common, k) for k in PARAMETERS},
        "versions": {"python": platform.python_version(), "igraph": ig.__version__,
                     "numpy": np.__version__, "scipy": scipy.__version__,
                     "matplotlib": matplotlib.__version__},
        "inputs_sha256": {p.relative_to(ROOT).as_posix(): sha256(p) for p in INPUTS},
        "raw_file_available": RAW_PATH.exists(),
        "outputs_sha256": {name: sha256(OUT / name) for name in sorted(expected)},
    }
    (OUT / "run_metadata.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"完成：记录 {len(INPUTS)} 个输入、{len(expected)} 个输出的校验和")


if __name__ == "__main__":
    main()
