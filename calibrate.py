"""Separate pre-freeze diagnostic: disjoint, equal-width ranges only."""
import bisect
import platform
import random
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "starter"))
import planner  # noqa: E402
import table  # noqa: E402


class Filter(planner.Planner):
    def overlap(self, start, stop):
        return (s.sid for s in self._spans.values() if s.lo < stop and s.hi > start)


class Disjoint(planner.Planner):
    """Calibration control only, invalid for general overlapping intervals."""

    def update(self, removed, added):
        super().update(removed, added)
        self.order = sorted(self._spans.values(), key=lambda item: item.lo)
        self.starts = [item.lo for item in self.order]
        return len(self.order) + len(removed)

    def overlap(self, start, stop):
        i = max(0, bisect.bisect_right(self.starts, start) - 1)
        j = bisect.bisect_left(self.starts, stop)
        return (s.sid for s in self.order[i:j] if s.hi > start)


def measure(cls, shards, queries):
    table.Planner = cls
    model = table.Table()
    model.apply(added=shards)
    update_ns = model.rebuild_ns
    results = []
    visits = 0
    before = time.perf_counter_ns()
    for lo, hi in queries:
        results.append(model.read(lo, hi))
        visits += len(model.touched)
    short_ns = time.perf_counter_ns() - before
    before = time.perf_counter_ns()
    for _ in range(3):
        results.append(model.read(-1, 40960))
    wide_ns = time.perf_counter_ns() - before
    return results, (short_ns, wide_ns, update_ns, visits)


def main():
    rng = random.Random(91377)
    shards = [table.Shard(table.Span(str(i), 40*i, 40*i+30), 1,
                          ((40*i, str(i)), (40*i+15, "x"))) for i in range(1024)]
    rng.shuffle(shards)
    queries = [(i, i+7) for i in (rng.randrange(40960) for _ in range(128))]
    classes = [planner.Planner, Filter, Disjoint]
    data = {cls: [] for cls in classes}
    expected = measure(classes[0], shards, queries)[0]
    print(platform.system(), platform.machine(), platform.python_version())
    print("seed=91377 n=1024 short=128 wide=3 columns=round control short_ns wide_ns init_ns visits")
    for k in range(8):
        for cls in classes[::1 if k % 2 else -1]:
            result, row = measure(cls, shards, queries)
            if result != expected:
                raise RuntimeError("control mismatch")
            if k:
                data[cls].append(row)
                print(k, cls.__name__, *row)
    for cls in classes:
        print("median", cls.__name__, *(statistics.median(c) for c in zip(*data[cls])))


if __name__ == "__main__":
    main()
