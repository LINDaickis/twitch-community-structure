"""Check G2 transition rules against hand-written and randomized cases."""
from collections import Counter, defaultdict
import random
from build_network import transitions


def events(rows, gap=3, overlap=3):
    sessions = [(str(i), c, a, b) for i, (c, a, b) in enumerate(rows)]
    return list(transitions(sessions, gap, Counter(), overlap))


def brute_force(rows, gap=3, overlap=3):
    ticks = defaultdict(set)
    for channel, a, b in rows:
        for t in range(a, b):
            ticks[t].add(channel)
    runs = []
    for t, channels in sorted(ticks.items()):
        state = frozenset(channels)
        if runs and runs[-1][2] < t:
            runs.append((frozenset(), runs[-1][2], t))
        if runs and runs[-1][0] == state and runs[-1][2] == t:
            runs[-1] = (state, runs[-1][1], t + 1)
        else:
            runs.append((state, t, t + 1))
    singles = [i for i, (s, _, _) in enumerate(runs) if len(s) == 1]
    result = []
    for i, j in zip(singles, singles[1:]):
        origin, target = next(iter(runs[i][0])), next(iter(runs[j][0]))
        if origin == target:
            continue
        middle = runs[i + 1:j]
        if all(not s for s, _, _ in middle):
            delta = runs[j][1] - runs[i][2] + 1
            if delta <= gap:
                result.append((origin, target, delta, "direct"))
        elif len(middle) == 1 and middle[0][0] == frozenset((origin, target)):
            duration = middle[0][2] - middle[0][1]
            if duration <= overlap:
                result.append((origin, target, duration, "overlap"))
    return result


def state_rows(states):
    return [(c, t, t + 1) for t, state in enumerate(states) for c in state]


def main():

    cases = [
        (["A", "B"], [("A", "B", 1, "direct")]),
        (["A", "", "B"], [("A", "B", 2, "direct")]),
        (["A", "AB", "B"], [("A", "B", 1, "overlap")]),
        (["A", "AB", "A"], []),
        (["A", "AB"], []),
        (["A", "AC", "B"], []),
        (["A", "ABC", "B"], []),
        (["A", "AC", "A", "B"], [("A", "B", 1, "direct")]),
        (["A", "AB", "BC", "C"], []),
        (["A", "B", "C"], [("A", "B", 1, "direct"), ("B", "C", 1, "direct")]),
        (["A", "AB", "B", "BC", "C"], [("A", "B", 1, "overlap"), ("B", "C", 1, "overlap")]),
        (["A", "B", "A"], [("A", "B", 1, "direct"), ("B", "A", 1, "direct")]),
        (["AB", "B", "C"], [("B", "C", 1, "direct")]),
        (["A", "B", "A", "B"], [("A", "B", 1, "direct"), ("B", "A", 1, "direct"), ("A", "B", 1, "direct")]),
        (["A", "AB", "", "B"], []),
        (["A", "", "AB", "B"], []),
        (["A", "", "", "B"], [("A", "B", 3, "direct")]),
        (["A", "", "", "", "B"], []),
        (["A", "AB", "AB", "AB", "B"], [("A", "B", 3, "overlap")]),
        (["A", "AB", "AB", "AB", "AB", "B"], []),
    ]
    for states, expected in cases:
        rows = state_rows(states)
        assert events(rows) == expected, states
        assert brute_force(rows) == expected, states
    assert events([("A", 1, 8), ("B", 5, 6), ("C", 8, 10)]) == [("A", "C", 1, "direct")]
    assert events([("A", 1, 4), ("A", 2, 3), ("A", 1, 4), ("B", 4, 6)]) == [("A", "B", 1, "direct")]
    assert events([("A", 1, 3), ("X", 2, 2), ("B", 3, 4)]) == [("A", "B", 1, "direct")]
    raw = events(state_rows(["A", "X", "B"]))
    assert [(a,b) for a,b,_,_ in raw if a in {"A","B"} and b in {"A","B"}] == []

    assert events([("A",0,5),("A",2,3),("B",1,7)]) == []
    rng = random.Random(20261130)
    settings = [(1,3),(2,3),(3,3),(3,0),(3,1),(3,2)]
    for _ in range(500):
        rows = []
        for _ in range(rng.randint(1,15)):
            start = rng.randrange(20)
            rows.append((rng.choice("ABC"), start, start+rng.randrange(7)))
        for gap, overlap in settings:
            assert events(rows,gap,overlap) == brute_force(rows,gap,overlap), (rows,gap,overlap)
    print("20 个状态例子、额外区间边界例子及 500 组随机区间 × 6 种参数：全部通过")


if __name__ == "__main__":
    main()
