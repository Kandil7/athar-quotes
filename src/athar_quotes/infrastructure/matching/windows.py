

from collections.abc import Iterator, Sequence
from typing import Protocol

from athar_quotes.domain.models import ReferenceRecord


class WindowPolicy(Protocol):
    def windows(self, records: Sequence[ReferenceRecord], start: int) -> Iterator[range]: ...


class SingleRecordWindow:
    def windows(self, records: Sequence[ReferenceRecord], start: int) -> Iterator[range]:
        yield range(start, start + 1)


class SameGroupWindow:
    """Consecutive records sharing a group (e.g. consecutive verses of one surah)."""

    def __init__(self, max_size: int) -> None:
        self._max_size = max_size

    def windows(self, records: Sequence[ReferenceRecord], start: int) -> Iterator[range]:
        for size in range(1, self._max_size + 1):
            end = start + size
            if end > len(records) or records[end - 1].group != records[start].group:
                return
            yield range(start, end)
