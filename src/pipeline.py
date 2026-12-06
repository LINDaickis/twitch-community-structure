"""Run the Twitch analysis pipeline from a selected stage."""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STAGES = (
    ("network", ("test_transitions.py", "build_network.py")),
    ("communities", ("community_detection.py", "stability_analysis.py", "community_profile.py",
                     "compare_partitions.py", "plot_community_sizes.py")),
    ("key_players", ("key_players.py", "bridge_evidence.py", "cases.py", "removal_experiment.py",
                     "toy_example.py", "plot_figures.py", "write_metadata.py")),
    ("reach", ("reach_analysis.py",)),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-stage", choices=[stage for stage, _ in STAGES], default="network")
    args = parser.parse_args()
    start = next(i for i, (stage, _) in enumerate(STAGES) if stage == args.from_stage)
    for stage, scripts in STAGES[start:]:
        for script in scripts:
            path = ROOT / "src" / script
            print(f"==> {path.relative_to(ROOT)}", flush=True)
            subprocess.run([sys.executable, "-B", "-X", "utf8", str(path)], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
