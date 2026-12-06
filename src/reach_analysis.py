"""Compute held-out coverage, exit risk, and community concentration."""

import argparse
import csv
import gzip
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import to_rgba
from matplotlib.patches import FancyArrowPatch
from matplotlib.ticker import MaxNLocator, PercentFormatter

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = ROOT
COLORS = {"popularity": "#68758D", "greedy": "#6437C9"}
LABELS = {"popularity": "Popularity", "greedy": "Greedy coverage"}


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_rows(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def read_audiences(root, channels):
    audiences = {split: {sid: set() for sid in channels}
                 for split in ("selection", "evaluation")}
    viewer_splits = {}
    with gzip.open(root / "viewer_streamer.csv.gz", "rt", encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            viewer, sid, split = int(row["viewer_id"]), int(row["sid"]), row["split"]
            if split not in audiences or sid not in channels:
                raise ValueError(f"Invalid split or channel: {row}")
            if viewer_splits.setdefault(viewer, split) != split:
                raise ValueError(f"Viewer {viewer} occurs in both splits")
            viewers = audiences[split][sid]
            if viewer in viewers:
                raise ValueError(f"Duplicate viewer–channel pair: {row}")
            viewers.add(viewer)
    return audiences


def select_channels(selection, budget):
    popularity = sorted(selection, key=lambda sid: (-len(selection[sid]), sid))[:budget]
    greedy = []
    remaining = set(selection)
    covered = set()
    for _ in range(budget):
        sid = min(remaining, key=lambda s: (-len(selection[s] - covered), s))
        greedy.append(sid)
        remaining.remove(sid)
        covered.update(selection[sid])
    return {"popularity": popularity, "greedy": greedy}


def evaluate(lists, audiences, channels, denominator):
    selections, curves, exits, summary = [], [], [], {}
    for strategy, sids in lists.items():
        selected_viewers, evaluation_viewers = set(), set()
        frequencies = Counter(v for sid in sids for v in audiences["evaluation"][sid])
        for step, sid in enumerate(sids, 1):
            viewers = audiences["selection"][sid]
            marginal = len(viewers - selected_viewers)
            selected_viewers.update(viewers)
            evaluation_viewers.update(audiences["evaluation"][sid])
            selections.append(dict(strategy=strategy, step=step, sid=sid, channel=channels[sid],
                                   selection_viewers=len(viewers), selection_increment=marginal,
                                   selection_cumulative=len(selected_viewers)))
            curves.append(dict(strategy=strategy, k=step, covered=len(evaluation_viewers),
                               denominator=denominator, coverage_rate=len(evaluation_viewers) / denominator))
        total = len(evaluation_viewers)
        scenarios = []
        for sid in sids:
            loss = sum(frequencies[v] == 1 for v in audiences["evaluation"][sid])
            scenarios.append(dict(strategy=strategy, removed_sid=sid, removed_channel=channels[sid],
                                  baseline_covered=total, lost_viewers=loss, remaining_covered=total-loss,
                                  remaining_coverage_rate=(total-loss)/denominator))
        exits.extend(scenarios)
        worst = min(scenarios, key=lambda row: (-row["lost_viewers"], row["removed_sid"]))
        summary[strategy] = dict(covered=total, coverage_rate=total/denominator,
                                 average_loss=sum(r["lost_viewers"] for r in scenarios)/len(scenarios),
                                 worst_loss=worst["lost_viewers"], worst_channel=worst["removed_channel"],
                                 worst_remaining=worst["remaining_covered"])
    return selections, curves, exits, summary


def coverage_figures(out, curves, summary, denominator, budget):
    fig, ax = plt.subplots(figsize=(9, 4.3), layout="constrained")
    for strategy, color in COLORS.items():
        rows = [r for r in curves if r["strategy"] == strategy]
        ax.plot([r["k"] for r in rows], [r["coverage_rate"] for r in rows], "o-",
                color=color, label=LABELS[strategy], linewidth=2.2, markersize=3.5)
    ax.set(xlabel="Number of selected channels", ylabel="Held-out viewer coverage",
           title="Unique reach by channel budget")
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    for strategy, row in summary.items():
        ax.annotate(f"{row['coverage_rate']:.2%}", (budget, row["coverage_rate"]),
                    xytext=(7, 0), textcoords="offset points", va="center",
                    color=COLORS[strategy])
    ax.set_xlim(.5, budget + max(.9, budget*.09))
    ax.legend(frameon=False)
    ax.grid(axis="y", alpha=.2)
    fig.savefig(out / "coverage.png", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 4.3), layout="constrained")
    for i, (strategy, color) in enumerate(COLORS.items()):
        row = summary[strategy]
        low, high = row["worst_remaining"] / denominator, row["coverage_rate"]
        ax.barh(i, low, color=color, height=.38)
        ax.barh(i, high-low, left=low, color=to_rgba(color, .25), height=.38)
        ax.text(high + .004, i, f"{high:.1%}  (−{row['worst_loss']:,})", va="center")
    ax.set_yticks(range(len(COLORS)), [LABELS[s] for s in COLORS])
    ax.invert_yaxis()
    ax.set(xlim=(0, min(1.16, max(r["coverage_rate"] for r in summary.values())+.16)),
           xlabel="Held-out viewer coverage", title=f"Worst single-channel exit · {budget} channels")
    ax.xaxis.set_major_formatter(PercentFormatter(1))
    ax.text(0, -.23, "Solid: worst-case remaining   |   Pale: reach lost   |   No replacement",
            transform=ax.transAxes, color="#46546B")
    fig.savefig(out / "exit_risk.png", dpi=180)
    plt.close(fig)


def community_outputs(root, out, lists):
    profiles = read_rows(root / "output" / "communities" / "community_profile.csv")
    membership = {int(r["sid"]): int(r["community_id"])
                  for r in read_rows(root / "output" / "communities" / "communities.csv")}
    community_counts = {strategy: Counter(membership[sid] for sid in sids)
                        for strategy, sids in lists.items()}
    write_rows(out / "selection_communities.csv", [
        dict(strategy=strategy, community_id=community, selected_channels=count,
             selection_share=count / len(lists[strategy]))
        for strategy, counts in community_counts.items()
        for community, count in sorted(counts.items())
    ])
    concentration = {}
    for strategy, counts in community_counts.items():
        community = min(counts, key=lambda c: (-counts[c], c))
        concentration[strategy] = dict(communities=len(counts), largest_community=community,
                                       largest_count=counts[community],
                                       largest_share=counts[community] / len(lists[strategy]))
    events = Counter()
    for row in read_rows(root / "output" / "network" / "edges_flow.csv"):
        a, b = (membership[int(row[key])] for key in ("src", "dst"))
        events[a, b] += int(row["count"])
    cross = Counter({pair: count for pair, count in events.items() if pair[0] != pair[1]})
    strongest = sorted(cross, key=lambda p: (-cross[p], p))[:20]
    write_rows(out / "community_flow.csv", [
        dict(source=a, target=b, events=count, kind="within" if a == b else "cross",
             shown=int((a, b) in strongest)) for (a, b), count in sorted(events.items())
    ])
    ids = sorted({int(row["community_id"]) for row in profiles})
    sizes = {int(row["community_id"]): int(row["n_streamers"]) for row in profiles}
    positions = {c: (math.cos(2*math.pi*i/len(ids)), math.sin(2*math.pi*i/len(ids)))
                 for i, c in enumerate(ids)}
    fig, ax = plt.subplots(figsize=(7, 6.6), layout="constrained")
    for a, b in reversed(strongest):
        weight = cross[a, b] / cross[strongest[0]]
        ax.add_patch(FancyArrowPatch(positions[a], positions[b], connectionstyle="arc3,rad=.12",
                                     color="#8055CC", alpha=.25+.65*weight, linewidth=.5+3*weight,
                                     arrowstyle="-|>", mutation_scale=12, shrinkA=9, shrinkB=12))
    for c, (x, y) in positions.items():
        highlight = c in (0, 10)
        ax.scatter(x, y, s=24+1.4*sizes[c], color="#6437C9" if highlight else "#B6BCCB",
                   edgecolors="white", linewidths=.8, zorder=3, alpha=.9)
        ax.text(1.10*x, 1.10*y, str(c), ha="center", va="center",
                color="#492399" if highlight else "#46546B", weight="bold" if highlight else "normal")
    ax.set(xlim=(-1.22, 1.22), ylim=(-1.22, 1.22), aspect="equal",
           title="Observed cross-community transitions")
    ax.text(0, -.01, "Node area ∝ community size (with a minimum marker size)\nArrows show the 20 highest-volume community pairs",
            transform=ax.transAxes, fontsize=9, color="#46546B")
    ax.axis("off")
    fig.savefig(out / "community_flow.png", dpi=180)
    plt.close(fig)
    cases = read_rows(root / "output" / "key_players" / "cases.csv")
    cards = []
    for c in (0, 10):
        profile = next(r for r in profiles if int(r["community_id"]) == c)
        roles = {r["role"]: r for r in cases if int(r["community_id"]) == c}
        core, bridge = roles["core"], roles["bridge"]
        cards.append(dict(community=c, channels=sizes[c], density=float(profile["internal_density"]),
                          core=core["streamer"], core_strength=float(core["g1_internal_strength"]),
                          bridge=bridge["streamer"], bridge_events=int(bridge["g2_cross_switches"]),
                          bridge_share=float(bridge["g2_cross_share"]),
                          bridge_viewers=int(bridge["g2_cross_viewers"])))
    return cards, sum(events.values()), sum(cross.values()), concentration


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="Part 1–3 handoff root")
    parser.add_argument("--output", type=Path, default=ROOT / "output" / "reach")
    parser.add_argument("--budget", type=int, default=20)
    args = parser.parse_args()
    network_dir = args.input / "output" / "network"
    channels = {int(r["sid"]): r["streamer"] for r in read_rows(network_dir / "nodes.csv")}
    if not 1 <= args.budget <= len(channels):
        parser.error("budget must be between 1 and the number of candidate channels")
    audiences = read_audiences(network_dir, channels)
    denominator = len(set().union(*audiences["evaluation"].values()))
    if denominator == 0:
        raise ValueError("No held-out viewers among candidate channels")
    # Lock both lists using selection viewers before evaluating held-out reach.
    lists = select_channels(audiences["selection"], args.budget)
    selections, curves, exits, summary = evaluate(lists, audiences, channels, denominator)
    args.output.mkdir(parents=True, exist_ok=True)
    for name, rows in (("selection_rounds", selections), ("reach_curves", curves), ("exit_scenarios", exits)):
        write_rows(args.output / f"{name}.csv", rows)
    comparison = None
    for step, (popular, greedy) in enumerate(zip(lists["popularity"], lists["greedy"]), 1):
        if popular != greedy:
            selection = audiences["selection"]
            previous = set().union(*(selection[sid] for sid in lists["greedy"][:step-1]))
            comparison = dict(step=step, candidates=[
                dict(channel=channels[sid], total=len(selection[sid]),
                     increment=len(selection[sid]-previous))
                for sid in (popular, greedy)
            ])
            break
    coverage_figures(args.output, curves, summary, denominator, args.budget)
    # Community labels explain the locked lists after selection.
    cards, total_events, cross_events, concentration = community_outputs(args.input, args.output, lists)
    result = dict(budget=args.budget, channels=len(channels), denominator=denominator,
                  strategies=summary, first_divergence=comparison,
                  difference_viewers=summary["greedy"]["covered"]-summary["popularity"]["covered"],
                  difference_worst_remaining=(summary["greedy"]["worst_remaining"]
                                              - summary["popularity"]["worst_remaining"]),
                  community_cards=cards, transition_events=total_events, cross_events=cross_events,
                  selection_concentration=concentration)
    output = json.dumps(result, ensure_ascii=False, indent=2)
    (args.output / "summary.json").write_text(output + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
