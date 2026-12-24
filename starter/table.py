"""Read-only harness shared by candidates. All data are synthetic and local."""
from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter_ns

from planner import Planner


@dataclass(frozen=True, slots=True)
class Span:
    sid: str
    lo: int
    hi: int


@dataclass(frozen=True, slots=True)
class Shard:
    span: Span
    version: int
    rows: tuple[tuple[int, str | None], ...]


class Table:
    """Atomic replacement batches. Read your last successful write."""

    def __init__(self) -> None:
        self._planner = Planner()
        self._data: dict[str, Shard] = {}
        self.touched: tuple[str, ...] = ()
        self.rebuild_entries = 0
        self.rebuild_ns = 0

    def apply(self, removed=(), added=()) -> None:
        removed, added = tuple(removed), tuple(added)
        if len(set(removed)) != len(removed) or not set(removed) <= self._data.keys():
            raise ValueError("unknown or repeated removal")
        keep = self._data.keys() - set(removed)
        for shard in added:
            span = shard.span
            if span.lo >= span.hi or not span.sid or span.sid in keep:
                raise ValueError("invalid or repeated span")
            keep.add(span.sid)
            if any(not span.lo <= key < span.hi for key, _ in shard.rows):
                raise ValueError("row outside span")
            if len({key for key, _ in shard.rows}) != len(shard.rows):
                raise ValueError("repeated key in one shard")
        spans = tuple(shard.span for shard in added)
        before = perf_counter_ns()
        work = self._planner.update(removed, spans)
        self.rebuild_ns = perf_counter_ns() - before
        if not isinstance(work, int) or isinstance(work, bool) or work < 0:
            raise ValueError("invalid index work counter")
        self.rebuild_entries = work
        for sid in removed:
            del self._data[sid]
        for shard in added:
            self._data[shard.span.sid] = shard

    def read(self, lo: int, hi: int, left=True, right=False):
        """Return sorted (key, value) rows, skipping the winning tombstones."""
        start, stop = lo + int(not left), hi + int(right)
        self.touched = ()
        winners = {}
        if start >= stop:
            return []
        seen = set()
        fetched = []
        for sid in self._planner.overlap(start, stop):
            if sid in seen:
                raise ValueError("duplicate candidate")
            seen.add(sid)
            shard = self._data[sid]
            fetched.append(sid)
            if shard.span.hi <= start or shard.span.lo >= stop:
                continue
            rank = (shard.version, sid)
            for key, value in shard.rows:
                if start <= key < stop and (key not in winners or rank > winners[key][0]):
                    winners[key] = rank, value
        self.touched = tuple(fetched)
        return [(key, row[1]) for key, row in sorted(winners.items()) if row[1] is not None]
