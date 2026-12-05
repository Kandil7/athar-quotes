"""Use cases: check a whole text, or verify one quotation."""

from __future__ import annotations

from collections.abc import Mapping

from athar_quotes.domain.errors import UnsupportedKindError
from athar_quotes.domain.models import (
    CitationResult,
    CitationStatus,
    DetectionMethod,
    MatchResult,
    QuoteKind,
    Span,
    Verdict,
    Verification,
)
from athar_quotes.domain.ports import QuoteMatcher, SpanDetector
from athar_quotes.domain.refs import parse_claimed_ref

_DEFAULT_ORDER = (QuoteKind.QURAN, QuoteKind.HADITH)
UNTAGGED_NOTE = "possible_untagged_quran"


def _ref_sort_key(ref: str) -> tuple[str, tuple[tuple[int, object], ...]]:
    collection, sep, tail = ref.partition(":")
    if not sep:
        return (ref, ())
    parts: list[tuple[int, object]] = []
    for chunk in tail.replace("-", ":").split(":"):
        for piece in chunk.split("."):
            if piece.isdigit():
                parts.append((0, int(piece)))
            else:
                parts.append((1, piece))
    return (collection, tuple(parts))


def _ordered_refs(refs: set[str], *, claimed_ref: str | None = None) -> tuple[str, ...]:
    ordered = sorted(refs, key=_ref_sort_key)
    if claimed_ref and claimed_ref in refs:
        ordered = [claimed_ref] + [r for r in ordered if r != claimed_ref]
    return tuple(ordered)


class QuoteVerificationService:
    def __init__(self, detector: SpanDetector, matchers: Mapping[QuoteKind, QuoteMatcher]) -> None:
        if not matchers:
            raise ValueError("at least one matcher is required")
        self._detector = detector
        self._matchers = dict(matchers)
        self._indexed: dict[QuoteKind, QuoteMatcher] = dict(self._matchers)
        self._quran_bounds = self._build_quran_bounds()
        self._hadith_keys, self._hadith_collections = self._build_hadith_index()

    def check_text(self, text: str, *, scan_untagged: bool = True) -> list[Verification]:
        spans = self._detector.detect(text, scan_untagged=scan_untagged)
        return [self.verify_span(span) for span in spans]

    def verify_quote(self, quote: str, kind: QuoteKind = QuoteKind.UNKNOWN) -> Verification:
        span = Span(0, len(quote), quote, kind, DetectionMethod.QUOTED)
        return self.verify_span(span)

    def verify_span(self, span: Span) -> Verification:
        first_miss: MatchResult | None = None
        for kind in self._kinds_to_try(span.claimed_kind):
            result = self._matchers[kind].verify(span.text)
            if result.is_hit:
                return Verification(span, kind, result, self._note(span))
            first_miss = first_miss or result
        assert first_miss is not None
        return Verification(span, span.claimed_kind, first_miss)

    def verify_citation(
        self, text: str, claimed_ref: str, *, kind: QuoteKind | None = None
    ) -> CitationResult:
        parsed = parse_claimed_ref(
            claimed_ref,
            quran_bounds=self._quran_bounds,
            hadith_keys=self._hadith_keys,
            hadith_collections=self._hadith_collections,
        )
        if parsed is None:
            return CitationResult(CitationStatus.INVALID_REFERENCE, claimed_ref.strip())
        if kind is not None and kind not in (QuoteKind.UNKNOWN, parsed.kind):
            return CitationResult(CitationStatus.INVALID_REFERENCE, claimed_ref.strip())

        matcher = self._indexed.get(parsed.kind)
        if matcher is None:
            raise UnsupportedKindError(f"no matcher available for kind '{parsed.kind.value}'")

        claimed = parsed.ref or parsed.raw

        # Direct comparison bypasses the DF-capped candidate index.
        if parsed.is_collection_scope:
            direct = matcher.compare_collection(text, parsed.collection or claimed)
        else:
            direct = matcher.compare_ref(text, claimed)

        if direct.verdict is Verdict.TOO_SHORT:
            return CitationResult(CitationStatus.TOO_SHORT, claimed)

        if direct.verdict is Verdict.EXACT:
            actual = self._actual_refs(
                direct, claimed=claimed, collection_scope=parsed.is_collection_scope
            )
            if not parsed.is_collection_scope:
                equivalents = matcher.equivalent_refs(claimed)
                actual = _ordered_refs(set(actual) | equivalents, claimed_ref=claimed)
            return CitationResult(
                CitationStatus.CONFIRMED_EXACT,
                claimed,
                actual_refs=actual,
                shown_refs=actual[:3],
                score=direct.matches[0].score if direct.matches else 1.0,
            )

        if direct.verdict is Verdict.NEAR:
            actual = self._actual_refs(
                direct, claimed=claimed, collection_scope=parsed.is_collection_scope
            )
            if not parsed.is_collection_scope:
                equivalents = matcher.equivalent_refs(claimed)
                actual = _ordered_refs(set(actual) | equivalents, claimed_ref=claimed)
            return CitationResult(
                CitationStatus.CONFIRMED_NEAR,
                claimed,
                actual_refs=actual,
                shown_refs=actual[:3],
                score=direct.matches[0].score if direct.matches else None,
            )

        # Not confirmed against claimed ref/scope: normal retrieval.
        fallback = matcher.verify(text)
        if fallback.is_hit:
            actual = self._actual_refs(fallback)
            return CitationResult(
                CitationStatus.WRONG_REF,
                claimed,
                actual_refs=actual,
                shown_refs=actual[:3],
                score=fallback.matches[0].score if fallback.matches else None,
            )
        # Collection-scope has no single claimed record, so a "closest in collection"
        # score is not a claim-level signal. Specific-ref NOT_FOUND keeps direct score.
        if parsed.is_collection_scope:
            return CitationResult(CitationStatus.NOT_FOUND, claimed)
        return CitationResult(
            CitationStatus.NOT_FOUND,
            claimed,
            score=direct.matches[0].score if direct.matches else None,
        )

    def _actual_refs(
        self,
        result: MatchResult,
        *,
        claimed: str | None = None,
        collection_scope: bool = False,
    ) -> tuple[str, ...]:
        refs: set[str] = set()
        for match in result.matches:
            ref = match.ref
            # keep only refs inside the claimed collection scope
            if collection_scope and claimed and ref.partition(":")[0] != claimed:
                continue
            refs.add(ref)
        return _ordered_refs(refs, claimed_ref=None if collection_scope else claimed)

    def _build_quran_bounds(self) -> dict[int, int]:
        matcher = self._indexed.get(QuoteKind.QURAN)
        if matcher is None:
            return {}
        return matcher.max_group_number()

    def _build_hadith_index(self) -> tuple[set[str], set[str]]:
        matcher = self._indexed.get(QuoteKind.HADITH)
        if matcher is None:
            return set(), set()
        return matcher.ref_keys(), matcher.collections()

    def _kinds_to_try(self, claimed: QuoteKind) -> list[QuoteKind]:
        if claimed is QuoteKind.UNKNOWN:
            kinds = [k for k in _DEFAULT_ORDER if k in self._matchers]
        else:
            kinds = [claimed] if claimed in self._matchers else []
        if not kinds:
            raise UnsupportedKindError(f"no matcher available for kind '{claimed.value}'")
        return kinds

    @staticmethod
    def _note(span: Span) -> str | None:
        return UNTAGGED_NOTE if span.method is DetectionMethod.UNTAGGED else None
