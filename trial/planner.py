"""An interval tree over shard metadata. Only Table resolves row versions."""
from __future__ import annotations

from operator import attrgetter
from typing import TYPE_CHECKING, Iterator

if TYPE_CHECKING:
    from table import Span


# Keep short, contiguous runs as leaves to avoid a Python object per interval.
_LEAF_SIZE = 16


class _Branch:
    """The pivot's intervals, sorted for entry from either side."""

    __slots__ = ("pivot", "by_lo", "by_hi", "left", "right")

    def __init__(self, spans: list[Span]) -> None:
        pivot = self.pivot = spans[len(spans) // 2].lo
        left, middle, right = [], [], []
        for span in spans:  # Stable partition preserves increasing lo.
            if span.hi <= pivot:
                left.append(span)
            elif span.lo > pivot:
                right.append(span)
            else:
                middle.append(span)
        self.by_lo = middle
        self.by_hi = sorted(middle, key=attrgetter("hi"), reverse=True)
        self.left = _build(left)
        self.right = _build(right)


def _build(spans: list[Span]) -> _Branch | list[Span]:
    return spans if len(spans) <= _LEAF_SIZE else _Branch(spans)


class Planner:
    """Rebuild a balanced, centered interval tree after each nonempty batch."""

    def __init__(self) -> None:
        self._spans: dict[str, Span] = {}
        self._root: _Branch | list[Span] = []

    def update(self, removed: tuple[str, ...], added: tuple[Span, ...]) -> int:
        """Count each removal and each live interval indexed, once per batch."""
        if not removed and not added:
            return 0
        for sid in removed:
            del self._spans[sid]
        for span in added:
            self._spans[span.sid] = span
        self._root = _build(sorted(self._spans.values(), key=attrgetter("lo")))
        return len(removed) + len(self._spans)

    def overlap(self, start: int, stop: int) -> Iterator[str]:
        """Yield each intersecting ID once, pruning by both query endpoints."""
        stack = [self._root]
        while stack:
            node = stack.pop()
            if isinstance(node, list):
                for span in node:
                    if span.lo >= stop:
                        break
                    if start < span.hi:
                        yield span.sid
            elif stop <= node.pivot:
                # Every middle span ends beyond the query.
                for span in node.by_lo:
                    if span.lo >= stop:
                        break
                    yield span.sid
                stack.append(node.left)
            elif start >= node.pivot:
                # Every middle span begins at or before the query.
                for span in node.by_hi:
                    if span.hi <= start:
                        break
                    yield span.sid
                stack.append(node.right)
            else:
                # The pivot itself is in the query and every middle span.
                for span in node.by_lo:
                    yield span.sid
                stack.extend((node.left, node.right))
