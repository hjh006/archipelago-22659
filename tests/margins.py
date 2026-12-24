"""Five additional boundary regressions, separately weighted."""
from .cases import get, put
from .engine import run_case


def regressions(table):
    left = ("a", -1, 0, 1, ((-1, "left"),))
    right = ("b", 0, 1, 1, ((0, "right"),))
    outer = ("z", -10**120, 10**120, -1, ((0, "base"),))
    sequences = {
        "gap-between-integers": [put(left, right), get(-1, 0, False, False), get(-1, 0, False, True)],
        "single-vs-reversed": [put(right), get(0, 0, True, True), get(1, 0, True, True)],
        "empty-migration": [put(outer), put(("h", -1, 1, 5, ())), get(0, 1), put(drop=["h"]), get(0, 1)],
        "reuse-after-tombstone": [put(outer, ("b", 0, 1, 5, ((0, None),))), get(0, 1),
                                 put(right, drop=["b"]), get(0, 1), put(drop=["b"]), get(0, 1)],
        "rejected-late-add": [put(outer), put(left, right, left, drop=["z"]), get(0, 1),
                              put(left, right, drop=["z"]), get(-1, 1)],
    }
    return [run_case(table, name, "margin", seq) for name, seq in sequences.items()]


def interleaved(table):
    """An index shared by mistake between two tables must be detected."""
    one, two = table.Table(), table.Table()
    a = table.Shard(table.Span("same", -9, -4), 5, ((-8, "x"),))
    b = table.Shard(table.Span("same", 2, 11), -1, ((2, "y"),))
    rows = []
    one.apply(added=(a,))
    two.apply(added=(b,))
    rows.append(one.read(-10, 0))
    rows.append(two.read(2, 3))
    two.apply(("same",))
    rows.append(one.read(-10, 0))
    rows.append(two.read(-10, 11))
    expected = [[(-8, "x")], [(2, "y")], [(-8, "x")], []]
    return {"input": "two independent tables, equal IDs at disjoint ranges, then remove from second",
            "expected": expected, "actual": rows, "exit_code": int(rows != expected)}
