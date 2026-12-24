"""Candidate selection only. The table owns values and version resolution."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from table import Span


class Planner:
    """Correct but expensive baseline: read all shards in every nonempty query."""

    def __init__(self) -> None:
        self._spans: dict[str, Span] = {}

    def update(self, removed: tuple[str, ...], added: tuple[Span, ...]) -> int:
        """Apply one batch. Return the number of span entries rebuilt or touched."""
        for sid in removed:
            del self._spans[sid]
        for span in added:
            self._spans[span.sid] = span
        return len(removed) + len(added)

    def overlap(self, start: int, stop: int):
        """Yield distinct candidate IDs for a nonempty half-open query."""
        return iter(self._spans)
