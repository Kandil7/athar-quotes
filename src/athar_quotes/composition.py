"""Composition root: the only place that wires concrete adapters together."""

from collections.abc import Iterable

from athar_quotes.application.service import QuoteVerificationService
from athar_quotes.config import Settings
from athar_quotes.domain.detection import RegexSpanDetector
from athar_quotes.domain.models import QuoteKind, ReferenceRecord
from athar_quotes.domain.normalization import ArabicNormalizer
from athar_quotes.domain.ports import QuoteMatcher, TextNormalizer
from athar_quotes.infrastructure.matching.matcher import IndexedMatcher
from athar_quotes.infrastructure.matching.similarity import CharSimilarity, WordSimilarity
from athar_quotes.infrastructure.matching.windows import SameGroupWindow, SingleRecordWindow
from athar_quotes.infrastructure.ngram_probe import NgramSetProbe


def build_service(
    quran: Iterable[ReferenceRecord] | None = None,
    hadith: Iterable[ReferenceRecord] | None = None,
    settings: Settings | None = None,
    normalizer: TextNormalizer | None = None,
) -> QuoteVerificationService:
    settings = settings or Settings()
    normalizer = normalizer or ArabicNormalizer()
    quran_records = list(quran or [])
    hadith_records = list(hadith or [])
    matchers: dict[QuoteKind, QuoteMatcher] = {}
    probe = None
    if quran_records:
        matchers[QuoteKind.QURAN] = IndexedMatcher(
            QuoteKind.QURAN,
            quran_records,
            normalizer=normalizer,
            similarity=CharSimilarity(),
            windows=SameGroupWindow(settings.quran.max_window),
            config=settings.quran,
        )
        probe = NgramSetProbe.from_records(
            quran_records, normalizer, settings.detector.untagged_ngram
        )
    if hadith_records:
        hadith_matcher = IndexedMatcher(
            QuoteKind.HADITH,
            hadith_records,
            normalizer=normalizer,
            similarity=WordSimilarity(),
            windows=SingleRecordWindow(),
            config=settings.hadith,
        )
        hadith_matcher.enable_weighted_coverage()
        matchers[QuoteKind.HADITH] = hadith_matcher
    detector = RegexSpanDetector(normalizer, settings.detector, probe)
    return QuoteVerificationService(detector, matchers)
