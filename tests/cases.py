"""Deterministic update/read traces, independent of any candidate."""
from itertools import product
from random import Random


def put(*shards, drop=()):
    return ("apply", (tuple(drop), tuple(shards)))


def get(lo, hi, left=True, right=False):
    return ("read", (lo, hi, left, right))


def random_trace(seed):
    rng = Random(seed)
    live, trace = [], []
    for t in range(40):
        gone = rng.sample(live, rng.randrange(min(len(live), 3)+1))
        live = [name for name in live if name not in gone]
        additions = []
        names = gone[:rng.randrange(len(gone)+1)] + [f"new-{t}-{i}" for i in range(rng.randrange(4))]
        for name in names:
            lo = rng.randrange(-75, 70)
            hi = lo + rng.choice([1, 2, 12, 32, 88])
            rows = tuple((k, rng.choice([None, "", "v", str(t)]))
                         for k in rng.sample(range(lo, hi), rng.randrange(min(6, hi-lo)+1)))
            additions.append((name, lo, hi, rng.randrange(-4, 5), rows))
            live.append(name)
        trace.append(put(*additions, drop=gone))
        for _ in range(4):
            a = rng.randrange(-90, 150)
            trace.append(get(a, a+rng.randrange(-2, 35), bool(rng.getrandbits(1)), bool(rng.getrandbits(1))))
        if t % 7 == 0:
            trace.append(get(-1000, 1000))
    return trace


def traces():
    a = ("alpha", -5, 1, 1, ((0, "edge"), (-5, "left")))
    b = ("beta", 1, 6, 2, ((1, "right"), (5, "")))
    yield "limits", "closed-open-and-empty", [
        get(0, 5), put(), put(a, b),
        *(get(x, y, l, r) for x, y in [(-5, 0), (0, 1), (1, 1), (3, 2), (5, 6), (-6, -5)]
          for l, r in product([True, False], repeat=2)),
        get(-8, 8), get(2, 2)]
    far = 10**65
    yield "limits", "negative-unbounded-sparse", [
        put(("outer", -far, far, 0, ((-far, "n"), (far-1, "p"))),
            ("empty", 10, far, 8, ()), ("hole", -far-10, -far-2, 4, ())),
        get(-far, -far, True, True), get(far-1, far), get(-far-2, -far), get(-1, 0)]
    yield "overlap", "nested-not-nearest", [
        put(("root", -90, 90, -1, ((45, "lonely"),)),
            *((f"m-{i}", i, i+1, 2, ((i, "near"),)) for i in range(40)),
            ("x", -7, 50, 8, ()), ("y", 12, 50, 9, ())),
        get(45, 46), get(44, 45, True, True), get(40, 46), get(-90, 90), get(50, 51)]
    yield "overlap", "identical-geometry", [
        put(*((f"s-{i}", -20, 21, i, ((i, str(i)),)) for i in range(20))),
        get(-20, 21), get(19, 20), get(-2, -1),
        put(drop=[f"s-{i}" for i in range(0, 20, 2)]), get(-20, 21)]
    base = ("floor", -10, 8, 1, ((-1, "old"), (0, "keep"), (1, "hide"), (2, "base")))
    high = ("up", -2, 3, 9, ((1, None), (2, ""), (-1, "top")))
    yield "priority", "tombstone-sparse-restore", [
        put(high, base), get(-5, 6), get(1, 2), put(drop=["up"]), get(-5, 6),
        put(high), get(-5, 6), get(-5, 6), put(drop=["floor"]), get(-5, 6)]
    tie = [("az", 0, 3, 7, ((0, "az"), (1, None))),
           ("aa", 0, 3, 7, ((0, "aa"), (1, "one")))]
    yield "priority", "equal-version-order", [
        put(*tie), get(0, 2), put(*reversed(tie), drop=["az", "aa"]),
        get(0, 2), put(drop=["az"]), get(0, 2)]
    halves = [("l", -5, 0, 2, ((-5, "left"),)), ("r", 0, 1, 3, ((0, "edge"),))]
    yield "updates", "split-shadow-merge", [
        put(a, b), get(-10, 10), put(*halves), get(-10, 10), put(drop=["alpha"]),
        get(-10, 10), get(0, 0, True, True), put(a, drop=["l", "r"]),
        get(-10, 10), put(drop=["alpha", "beta"]), get(-10, 10), put(b), get(1, 6)]
    yield "updates", "same-id-new-range", [
        put(a), get(-5, 3), put(("alpha", 40, 42, -9, ((40, "moved"),)), drop=["alpha"]),
        get(-5, 3), get(40, 41), put(), get(40, 41), put(a, drop=["alpha"]), get(-5, 3)]
    bad = [put(a), put(drop=["alpha", "absent"]), put(drop=["beta", "beta"]),
           put(("oops", 2, 2, 0, ()), drop=["alpha"]),
           put(("oops", 0, 1, 1, ((1, "bad"),)), drop=["alpha"]),
           put(("oops", -1, 1, 1, ((0, "a"), (0, "b")))),
           put(("", 3, 9, 2, ()))]
    yield "atomic", "reject-without-side-effects", [
        put(a, b), *(step for invalid in bad for step in (invalid, get(-9, 9))),
        put(drop=["alpha"]), get(-9, 9)]
    for seed in (1103, 92473, 618159, 104729):
        yield "replay", f"generated-{seed}", random_trace(seed)
