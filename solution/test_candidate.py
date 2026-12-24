"""Behavioral regressions for the range tree, using only the public interface."""
import unittest

from table import Shard, Span, Table


def segment(name, lo, hi, version, *rows):
    return Shard(Span(name, lo, hi), version, rows)


class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.t = Table()

    def test_endpoint_modes_and_empty(self):
        self.t.apply(added=[segment("a", -3, 1, 0, (-3, "a"), (0, "b")),
                            segment("b", 1, 4, 1, (1, "c"))])
        for left in (True, False):
            for right in (True, False):
                with self.subTest(left=left, right=right):
                    want = ([(0, "b")] if left else []) + ([(1, "c")] if right else [])
                    self.assertEqual(self.t.read(0, 1, left, right), want)
        self.assertEqual(self.t.read(0, 0, True, True), [(0, "b")])
        self.assertEqual(self.t.read(0, 0), [])
        self.assertEqual(self.t.touched, ())
        self.assertEqual(self.t.read(5, -1), [])

    def test_migration_ties_and_gaps(self):
        self.t.apply(added=[
            segment("old", -100, 100, -4, (9, "gone"), (8, "keep"), (7, "old")),
            segment("aa", 6, 10, 4, (7, "second"), (9, "show")),
            segment("zz", 6, 10, 4, (7, ""), (9, None)),
            segment("empty", 8, 12, 9),
        ])
        self.assertEqual(self.t.read(7, 10), [(7, ""), (8, "keep")])
        self.assertIn("empty", self.t.touched)
        self.t.apply(["zz"])
        self.assertEqual(self.t.read(7, 10), [(7, "second"), (8, "keep"), (9, "show")])

    def test_moving_id_and_rejected_update(self):
        self.t.apply(added=[segment("a", 6, 7, 1, (6, "old"))])
        self.t.apply(["a"], [segment("a", -9, -2, 1, (-3, "new"))])
        self.assertEqual(self.t.read(-9, 0), [(-3, "new")])
        self.assertEqual(self.t.read(6, 10), [])
        with self.assertRaises(ValueError):
            self.t.apply(["a"], [segment("b", 2, 2, 1)])
        self.assertEqual(self.t.read(-4, -2), [(-3, "new")])
        self.t.apply(["a"])
        self.assertEqual(self.t.read(-20, 20), [])

    def test_nested_nonlocal_and_sparse_io(self):
        far = 10**45
        shards = [segment(str(i), i, i+1, 0, (i, "x")) for i in range(500)]
        shards.append(segment("long", -far, far, 1, (499, "x2")))
        self.t.apply(added=shards)
        self.assertEqual(self.t.read(499, 500), [(499, "x2")])
        self.assertCountEqual(self.t.touched, ("499", "long"))
        self.assertEqual(self.t.read(far, far+2), [])
        self.assertEqual(self.t.touched, ())

    def test_split_merge_no_read_gap(self):
        whole = segment("w", -1, 1, 2, (-1, "a"), (0, "b"))
        halves = [segment("l", -1, 0, 3, (-1, "a")), segment("r", 0, 1, 3, (0, "b"))]
        self.t.apply(added=[whole])
        for deleted, added in [(["w"], halves), (["l", "r"], [whole]), ([], [])]:
            self.t.apply(deleted, added)
            self.assertEqual(self.t.read(-1, 1), [(-1, "a"), (0, "b")])


if __name__ == "__main__":
    unittest.main()
