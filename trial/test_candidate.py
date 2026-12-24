"""Regression tests against a row-by-row model independent of the index."""
from itertools import product
from random import Random
import unittest

from table import Shard, Span, Table


def shard(sid, lo, hi, rows=(), version=1):
    return Shard(Span(sid, lo, hi), version, tuple(rows))


def oracle(live, lo, hi, left, right):
    """Use the original endpoint flags and select rows in precedence order."""
    def selected(key):
        return (key > lo or (left and key == lo)) and (
            key < hi or (right and key == hi)
        )

    ids = set()
    values = {}
    for sid in sorted(live, key=lambda name: (live[name].version, name)):
        item = live[sid]
        # First integer possibly shared by this shard and the request.
        first = max(item.span.lo, lo if left else lo + 1)
        if first < item.span.hi and selected(first):
            ids.add(sid)
        for key, value in item.rows:
            if selected(key):
                if value is None:
                    values.pop(key, None)
                else:
                    values[key] = value
    return sorted(values.items()), ids


class IntervalTests(unittest.TestCase):
    def setUp(self):
        self.table = Table()
        self.live = {}

    def apply(self, removed=(), added=()):
        self.table.apply(removed, added)
        for sid in removed:
            del self.live[sid]
        for item in added:
            self.live[item.span.sid] = item
        cost = len(removed) + len(self.live) if removed or added else 0
        self.assertEqual(self.table.rebuild_entries, cost)

    def check(self, lo, hi, left=True, right=False):
        expected, ids = oracle(self.live, lo, hi, left, right)
        rows = self.table.read(lo, hi, left, right)
        self.assertEqual(rows, expected)
        self.assertCountEqual(self.table.touched, ids)
        return rows

    def test_all_endpoint_flags_and_adjacent_intervals(self):
        self.apply(added=[
            shard(str(i), i, i + 1, [(i, str(i))]) for i in range(-40, 40)
        ])
        for lo, hi in [(-1, 0), (0, 0), (-21, -20), (20, 17), (-40, 40)]:
            for left, right in product([False, True], repeat=2):
                with self.subTest(bounds=(lo, hi, left, right)):
                    self.check(lo, hi, left, right)

    def test_shadow_reveal_sparse_rows_and_empty_shard(self):
        self.apply(added=[
            shard("old", -4, 9, [(2, "two"), (1, "one"), (0, "zero")], -2),
            shard("a", 0, 3, [(0, "tie"), (1, "lower")], 3),
            shard("z", 0, 3, [(1, None), (0, "")], 3),
            shard("empty", 0, 3, version=99),
        ])
        self.assertEqual(self.check(0, 3), [(0, ""), (2, "two")])
        self.apply(["z"])
        self.assertEqual(self.check(1, 2, True, True), [(1, "lower"), (2, "two")])
        self.apply(["a"])
        self.assertEqual(self.check(1, 3), [(1, "one"), (2, "two")])

    def test_split_merge_move_clear_and_reuse(self):
        far = 1 << 200
        self.apply(added=[shard("whole", -far, far, [(0, "before")])])
        self.apply(["whole"], [
            shard("left", -far, 0, [(-far, "first")]),
            shard("right", 0, far, [(far - 1, "last")]),
        ])
        self.check(-far, far)
        self.apply(["left", "right"], [shard("right", -10, 10, [(0, "merged")])])
        self.assertEqual(self.check(0, 1), [(0, "merged")])
        self.apply(["right"], [shard("right", far, far + 1, [(far, "moved")])])
        self.apply()
        self.check(-far, far)
        self.check(far, far, True, True)
        self.apply(["right"])
        self.check(-far, far + 1)
        self.apply(added=[shard("right", -1, 0, [(-1, "reused")])])
        self.check(-1, 0)

    def test_invalid_batch_does_not_change_old_index(self):
        self.apply(added=[shard(str(i), i, i + 1, [(i, "old")]) for i in range(60)])
        valid = shard("fresh", 8, 9)
        for removed, added in [
            (["0", "0"], []), (["missing"], []), (["0"], [valid, valid]),
            (["0"], [valid, shard("1", -2, 2)]),
            (["0"], [valid, shard("0", 1, 1)]),
            (["0"], [valid, shard("0", -1, 1, [(1, "out")])]),
            (["0"], [valid, shard("0", 0, 1, [(0, "a"), (0, None)])]),
        ]:
            with self.assertRaises(ValueError):
                self.table.apply(removed, added)
            self.check(-2, 65)
            self.check(0, 1)

    def test_nested_intervals_and_repeated_endpoints(self):
        self.apply(added=[
            shard(f"{side}{i}", lo, hi)
            for i in range(1, 80)
            for side, lo, hi in [("L", -i, 1), ("R", 0, i), ("N", -i, i)]
        ])
        for point in [-80, -79, -12, -1, 0, 1, 12, 78, 79]:
            self.check(point, point + 1)
        self.check(-90, 90)

    def test_sparse_open_count_and_distant_cover(self):
        far = 10**80
        base = [shard(str(i), i * 5, i * 5 + 2) for i in range(1024)]
        self.apply(added=base + [shard("cover", -far, far, [(5000, "hit")])])
        self.assertEqual(self.check(5000, 5001), [(5000, "hit")])
        self.assertEqual(len(self.table.touched), 2)
        self.check(5002, 5005)
        self.assertEqual(self.table.touched, ("cover",))
        self.apply(["cover"], [shard("cover", -far, -far + 1)])
        self.check(5002, 5005)
        self.assertEqual(self.table.touched, ())

    def test_deterministic_online_replay(self):
        rng = Random(7219)
        names = [f"item-{i}" for i in range(100)]
        for turn in range(50):
            removed = rng.sample(sorted(self.live), min(len(self.live), rng.randrange(9)))
            free = sorted(set(names) - set(self.live) | set(removed))
            added = []
            count = 60 if turn == 0 else min(len(free), rng.randrange(9))
            for sid in rng.sample(free, count):
                lo = rng.randrange(-80, 80)
                hi = lo + rng.randrange(1, 70)
                keys = rng.sample(range(lo, hi), rng.randrange(min(hi - lo, 5) + 1))
                rows = [(key, rng.choice([None, "", sid])) for key in keys]
                added.append(shard(sid, lo, hi, rows, rng.randrange(-2, 3)))
            self.apply(removed, added)
            for _ in range(12):
                start = rng.randrange(-90, 145)
                self.check(start, start + rng.randrange(-2, 45),
                           rng.choice([False, True]), rng.choice([False, True]))
            self.check(-100, 160)


if __name__ == "__main__":
    unittest.main()
