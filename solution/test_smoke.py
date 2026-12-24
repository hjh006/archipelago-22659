import unittest

from table import Shard, Span, Table


class SmokeTest(unittest.TestCase):
    def test_read(self):
        table = Table()
        table.apply(added=[Shard(Span("base", -1, 4), 1, ((-1, "a"), (3, "b")))])
        self.assertEqual(table.read(-1, 3), [(-1, "a")])
        self.assertEqual(table.read(3, 3, True, True), [(3, "b")])


if __name__ == "__main__":
    unittest.main()
