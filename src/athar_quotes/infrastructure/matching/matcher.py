from collections.abc import Iterable, Sequence

from athar_quotes.config import MatcherConfig
from athar_quotes.domain.models import Match, MatchResult, QuoteKind, ReferenceRecord, Verdict
from athar_quotes.domain.ports import TextNormalizer
from athar_quotes.infrastructure.matching.index import InvertedWordIndex
from athar_quotes.infrastructure.matching.similarity import Score, SimilarityStrategy
from athar_quotes.infrastructure.matching.windows import WindowPolicy


def _contains(haystack: str, needle: str) -> bool:
    return f" {needle} " in f" {haystack} "


class IndexedMatcher:
    """Exact-then-fuzzy verification of a quotation against an indexed reference corpus."""

    def __init__(
        self,
        kind: QuoteKind,
        records: Iterable[ReferenceRecord],
        *,
        normalizer: TextNormalizer,
        similarity: SimilarityStrategy,
        windows: WindowPolicy,
        config: MatcherConfig,
    ) -> None:
        self._kind = kind
        self._records: Sequence[ReferenceRecord] = list(records)
        self._normalizer = normalizer
        self._similarity = similarity
        self._windows = windows
        self._cfg = config
        self._norm = [normalizer.normalize(r.text) for r in self._records]
        self._alt = [
            normalizer.normalize(r.alt_text) if r.alt_text else None for r in self._records
        ]
        self._index = InvertedWordIndex([n.split() for n in self._norm], config.max_df_ratio)

    @property
    def kind(self) -> QuoteKind:
        return self._kind

    def verify(self, text: str) -> MatchResult:
        query = self._normalizer.normalize(text)
        words = query.split()
        if len(words) < self._cfg.min_words:
            return MatchResult(Verdict.TOO_SHORT)
        exact = self._exact_records(query)
        if exact:
            hits = exact[: self._cfg.max_exact_matches]
            matches = tuple(self._match(range(i, i + 1), 1.0) for i in hits)
            return MatchResult(Verdict.EXACT, matches, ambiguous=len(exact) > 1)
        return self._fuzzy(query, words)

    def _exact_records(self, query: str) -> list[int]:
        found: list[int] = []
        for i, norm in enumerate(self._norm):
            alt = self._alt[i]
            if _contains(norm, query) or (alt is not None and _contains(alt, query)):
                found.append(i)
        return found

    def _fuzzy(self, query: str, words: list[str]) -> MatchResult:
        scored: list[tuple[Score, range]] = []
        seen: set[tuple[int, int]] = set()
        for start in self._index.candidates(words, self._cfg.candidate_limit):
            for window in self._windows.windows(self._records, start):
                key = (window.start, window.stop)
                if key in seen:
                    continue
                seen.add(key)
                target = " ".join(self._norm[i] for i in window)
                if _contains(target, query):
                    return MatchResult(Verdict.EXACT, (self._match(window, 1.0),))
                scored.append((self._similarity.score(query, target), window))
        if not scored:
            return MatchResult(Verdict.NOT_FOUND)
        scored.sort(key=lambda item: item[0].selection, reverse=True)
        threshold = self._cfg.near_threshold
        near = [(s, w) for s, w in scored if s.coverage >= threshold][: self._cfg.max_results]
        if near and scored[0][0].coverage >= threshold:
            return MatchResult(Verdict.NEAR, tuple(self._match(w, s.coverage) for s, w in near))
        best_score, best_window = scored[0]
        return MatchResult(Verdict.NOT_FOUND, (self._match(best_window, best_score.coverage),))

    def _match(self, window: range, score: float) -> Match:
        first, last = self._records[window.start], self._records[window.stop - 1]
        ref = first.ref if len(window) == 1 else f"{first.ref}-{last.ref}"
        text = " ".join(self._records[i].text for i in window)
        metadata = first.metadata if len(window) == 1 else {}
        return Match(ref, text, round(score, 3), metadata)
