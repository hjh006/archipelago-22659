"""A flat range tree over ordered shard metadata, rebuilt once per batch."""
from __future__ import annotations

from bisect import bisect_left
from typing import TYPE_CHECKING, Iterator

if TYPE_CHECKING:
    from table import Span


class Planner:
    """Each internal node records the largest exclusive end in its subtree."""

    def __init__(self) -> None:
        self._spans: dict[str, Span] = {}
        self._ordered: list[Span] = []
        self._starts: list[int] = []
        self._size = 1
        self._ends: list[int | None] = [None, None]

    def update(self, removed: tuple[str, ...], added: tuple[Span, ...]) -> int:
        """Rebuild from the new state after removing old incarnations."""
        if not removed and not added:
            return 0
        for sid in removed:
            del self._spans[sid]
        for span in added:
            self._spans[span.sid] = span

        spans = sorted(self._spans.values(), key=lambda s: (s.lo, s.sid))
        n = len(spans)
        size = 1 << max(0, (n - 1).bit_length()) if n else 1
        ends: list[int | None] = [None] * (size * 2)
        for i, span in enumerate(spans, size):
            ends[i] = span.hi
        for i in range(size - 1, 0, -1):
            a, b = ends[2 * i], ends[2 * i + 1]
            # Leaves are packed to the left. A nonempty right child implies a left.
            ends[i] = a if b is None else max(a, b)
        self._ordered = spans
        self._starts = [s.lo for s in spans]
        self._size, self._ends = size, ends
        return len(removed) + n

    def overlap(self, start: int, stop: int) -> Iterator[str]:
        """Restrict by start, then prune subtrees ending before the query."""
        limit = bisect_left(self._starts, stop)
        if limit == 0:
            return
        if limit == len(self._ordered) and start <= self._starts[0]:
            # Every valid end lies strictly beyond its own start.
            for span in self._ordered:
                yield span.sid
            return
        stack = [(1, 0, self._size)]
        while stack:
            node, left, right = stack.pop()
            if left >= limit:
                continue
            end = self._ends[node]
            if end is None or end <= start:
                continue
            if right - left == 1:
                yield self._ordered[left].sid
                continue
            mid = (left + right) // 2
            stack.append((node * 2 + 1, mid, right))
            stack.append((node * 2, left, mid))
