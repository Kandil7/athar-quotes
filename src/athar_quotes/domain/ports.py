"""Ports: the abstractions the inner layers depend on. Adapters implement them."""


from collections.abc import Iterable, Sequence
from typing import Protocol

from athar_quotes.domain.models import MatchResult, QuoteKind, ReferenceRecord, Span


class TextNormalizer(Protocol):
    def normalize(self, text: str) -> str: ...


class NgramProbe(Protocol):
    def contains(self, words: Sequence[str]) -> bool: ...


class SpanDetector(Protocol):
    def detect(self, text: str, *, scan_untagged: bool = True) -> list[Span]: ...


class QuoteMatcher(Protocol):
    @property
    def kind(self) -> QuoteKind: ...

    def verify(self, text: str) -> MatchResult: ...


class ReferenceSource(Protocol):
    def load(self) -> Iterable[ReferenceRecord]: ...
