"""Use cases: check a whole text, or verify one quotation."""


from collections.abc import Mapping

from athar_quotes.domain.errors import UnsupportedKindError
from athar_quotes.domain.models import (
    DetectionMethod,
    MatchResult,
    QuoteKind,
    Span,
    Verification,
)
from athar_quotes.domain.ports import QuoteMatcher, SpanDetector

_DEFAULT_ORDER = (QuoteKind.QURAN, QuoteKind.HADITH)
UNTAGGED_NOTE = "possible_untagged_quran"


class QuoteVerificationService:
    def __init__(self, detector: SpanDetector, matchers: Mapping[QuoteKind, QuoteMatcher]) -> None:
        if not matchers:
            raise ValueError("at least one matcher is required")
        self._detector = detector
        self._matchers = dict(matchers)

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
