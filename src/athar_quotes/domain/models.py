"""Entities and value objects. Pure Python: no I/O and no third-party imports."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum


class QuoteKind(str, Enum):
    QURAN = "quran"
    HADITH = "hadith"
    UNKNOWN = "unknown"


class Verdict(str, Enum):
    EXACT = "EXACT"
    NEAR = "NEAR"
    NOT_FOUND = "NOT_FOUND"
    TOO_SHORT = "TOO_SHORT"


class CitationStatus(str, Enum):
    CONFIRMED_EXACT = "CONFIRMED_EXACT"
    CONFIRMED_NEAR = "CONFIRMED_NEAR"
    WRONG_REF = "WRONG_REF"
    NOT_FOUND = "NOT_FOUND"
    INVALID_REFERENCE = "INVALID_REFERENCE"
    TOO_SHORT = "TOO_SHORT"


class DetectionMethod(str, Enum):
    QUOTED = "quoted"
    CUE = "cue"
    UNTAGGED = "untagged"


@dataclass(frozen=True, slots=True)
class Span:
    start: int
    end: int
    text: str
    claimed_kind: QuoteKind
    method: DetectionMethod


@dataclass(frozen=True, slots=True)
class ReferenceRecord:
    ref: str
    text: str
    group: str | None = None
    alt_text: str | None = None
    metadata: Mapping[str, str | None] = field(default_factory=dict, compare=False, hash=False)


@dataclass(frozen=True, slots=True)
class Match:
    ref: str
    text: str
    score: float
    metadata: Mapping[str, str | None] = field(default_factory=dict, compare=False, hash=False)


@dataclass(frozen=True, slots=True)
class MatchResult:
    verdict: Verdict
    matches: tuple[Match, ...] = ()
    ambiguous: bool = False

    @property
    def is_hit(self) -> bool:
        return self.verdict in (Verdict.EXACT, Verdict.NEAR)


@dataclass(frozen=True, slots=True)
class Verification:
    span: Span
    source: QuoteKind
    result: MatchResult
    note: str | None = None

    @property
    def verdict(self) -> Verdict:
        return self.result.verdict


@dataclass(frozen=True, slots=True)
class CitationResult:
    status: CitationStatus
    claimed_ref: str
    actual_refs: tuple[str, ...] = ()
    shown_refs: tuple[str, ...] = ()
    score: float | None = None
