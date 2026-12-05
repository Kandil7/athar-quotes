from collections import Counter
from collections.abc import Iterable, Sequence

from athar_quotes.config import MatcherConfig
from athar_quotes.domain.models import Match, MatchResult, QuoteKind, ReferenceRecord, Verdict
from athar_quotes.domain.ports import TextNormalizer
from athar_quotes.infrastructure.matching.index import InvertedWordIndex
from athar_quotes.infrastructure.matching.similarity import (
    Score,
    SimilarityStrategy,
    WeightedWordSimilarity,
)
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
        self._ref_to_index: dict[str, int] = {r.ref: i for i, r in enumerate(self._records)}
        self._by_group: dict[str, list[int]] = {}
        for i, record in enumerate(self._records):
            group = record.group or record.ref.partition(":")[0]
            if group:
                self._by_group.setdefault(group, []).append(i)
        self._equiv_by_norm: dict[str, list[str]] = {}
        for record, norm in zip(self._records, self._norm, strict=True):
            self._equiv_by_norm.setdefault(norm, []).append(record.ref)
        self._index_set_cache: dict[int, set[int]] = {}

    @property
    def kind(self) -> QuoteKind:
        return self._kind

    def enable_weighted_coverage(self) -> None:
        """Score fuzzy matches by IDF-weighted coverage over this corpus.

        Rare words then dominate the score, so a quote made of common words no
        longer clears the NEAR threshold on shared phrasing alone.
        """
        self._similarity = WeightedWordSimilarity.from_document_frequencies(
            self._index.document_frequencies(), self._index.size
        )

    def verify(self, text: str) -> MatchResult:
        query = self._normalizer.normalize(text)
        words = query.split()
        if len(words) < self._cfg.min_words:
            return self._short_whole_record(query)
        exact = self._exact_records(query)
        if exact:
            hits = exact[: self._cfg.max_exact_matches]
            matches = tuple(self._match(range(i, i + 1), 1.0) for i in hits)
            return MatchResult(Verdict.EXACT, matches, ambiguous=len(exact) > 1)
        return self._fuzzy(query, words)

    def _short_whole_record(self, query: str) -> MatchResult:
        if not (self._cfg.allow_short_whole_record and query):
            return MatchResult(Verdict.TOO_SHORT)
        whole = [i for i, norm in enumerate(self._norm) if norm == query or self._alt[i] == query]
        if not whole:
            return MatchResult(Verdict.TOO_SHORT)
        matches = tuple(
            self._match(range(i, i + 1), 1.0) for i in whole[: self._cfg.max_exact_matches]
        )
        return MatchResult(Verdict.EXACT, matches, ambiguous=len(whole) > 1)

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

    # --- citation support ---

    def has_ref(self, ref: str) -> bool:
        return ref in self._ref_to_index or self._resolve_range(ref) is not None

    def has_collection(self, collection: str) -> bool:
        return collection in self._by_group

    def collections(self) -> set[str]:
        return set(self._by_group)

    def ref_keys(self) -> set[str]:
        return set(self._ref_to_index)

    def equivalent_refs(self, ref: str) -> frozenset[str]:
        index = self._ref_to_index.get(ref)
        if index is None:
            return frozenset({ref})
        return frozenset(self._equiv_by_norm.get(self._norm[index], [ref]))

    def record_count(self) -> int:
        return len(self._records)

    def max_group_number(self) -> dict[int, int]:
        bounds: dict[int, int] = {}
        for group, indices in self._by_group.items():
            if group.isdigit():
                # for Quran groups are surah numbers; max ayah is count from refs like "2:286"
                max_n = 0
                for i in indices:
                    ref = self._records[i].ref
                    _, _, tail = ref.partition(":")
                    if tail.isdigit():
                        max_n = max(max_n, int(tail))
                if max_n:
                    bounds[int(group)] = max_n
        return bounds

    def compare_ref(self, text: str, ref: str) -> MatchResult:
        """Direct comparison against a specific ref or range ref (no candidate index)."""
        query = self._normalizer.normalize(text)
        words = query.split()
        if len(words) < self._cfg.min_words:
            return self._short_whole_record(query)
        window = self._window_for_ref(ref)
        if window is None:
            return MatchResult(Verdict.NOT_FOUND)
        return self._compare_window(query, window)

    def compare_collection(self, text: str, collection: str) -> MatchResult:
        """Direct comparison against all records in one collection (no candidate index)."""
        query = self._normalizer.normalize(text)
        words = query.split()
        if len(words) < self._cfg.min_words:
            return self._short_whole_record(query)
        indices = self._by_group.get(collection)
        if not indices:
            return MatchResult(Verdict.NOT_FOUND)
        return self._compare_indices(query, indices)

    def _window_for_ref(self, ref: str) -> range | None:
        index = self._ref_to_index.get(ref)
        if index is not None:
            return range(index, index + 1)
        return self._resolve_range(ref)

    def _resolve_range(self, ref: str) -> range | None:
        # supports "s:a-s:b" (same group) window ranges; both endpoints must exist
        if ref.count("-") != 1 or ref.count(":") < 2:
            return None
        left, right = ref.split("-", 1)
        start = self._ref_to_index.get(left)
        end = self._ref_to_index.get(right)
        if start is None or end is None or end < start:
            return None
        # must stay within same group
        start_group = self._records[start].group
        end_group = self._records[end].group
        if not start_group or start_group != end_group:
            return None
        # ensure contiguous within same group (no gaps / other groups)
        for i in range(start, end + 1):
            if self._records[i].group != start_group:
                return None
        return range(start, end + 1)

    def _compare_window(self, query: str, window: range) -> MatchResult:
        target = " ".join(self._norm[i] for i in window)
        alt = None
        if len(window) == 1:
            alt = self._alt[window.start]
        if _contains(target, query) or (alt is not None and _contains(alt, query)):
            return MatchResult(Verdict.EXACT, (self._match(window, 1.0),))
        score = self._similarity.score(query, target)
        if score.coverage >= self._cfg.near_threshold:
            return MatchResult(Verdict.NEAR, (self._match(window, score.coverage),))
        return MatchResult(Verdict.NOT_FOUND, (self._match(window, score.coverage),))

    def _compare_indices(self, query: str, indices: Sequence[int]) -> MatchResult:
        # Direct scan used for collection-scope claims.
        # Provably-lossless upper-bound pruning (Option A contract): keep only records
        # whose word-presence bound can reach near_threshold. Records below bound cannot
        # be CONFIRMED, and collection-scope NOT_FOUND does not expose a best-miss score.
        survivors = self._bound_survivors(query, indices)
        scored: list[tuple[Score, range]] = []
        seen: set[tuple[int, int]] = set()
        for index in survivors:
            for window in self._windows.windows(self._records, index):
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
        return MatchResult(Verdict.NOT_FOUND)

    def _bound_survivors(self, query: str, indices: Sequence[int]) -> Sequence[int]:
        """Return indices whose word-presence upper bound can reach near_threshold.

        Upper bound: sum(weight(query_word) for query_word present in record) / total.
        This is >= actual weighted coverage, so filtering is lossless for confirmations.
        Only applied when similarity exposes IDF weights (WeightedWordSimilarity).
        """
        if not isinstance(self._similarity, WeightedWordSimilarity):
            return indices
        # Windowed collections need union bounds across window members; hadith scope is 1.
        if self._cfg.max_window > 1:
            return indices
        words = query.split()
        if not words:
            return indices
        total = sum(self._similarity.weight(w) for w in words)
        if total <= 0:
            return indices
        threshold_weight = self._cfg.near_threshold * total
        index_set = self._index_set(indices)
        bounds: dict[int, float] = {}
        # Count per query occurrence (duplicates count) but add once per posting hit.
        for word, count in Counter(words).items():
            w = self._similarity.weight(word) * count
            for doc_id in self._index.postings(word):
                if doc_id in index_set:
                    bounds[doc_id] = bounds.get(doc_id, 0.0) + w
        # Preserve original scan order for deterministic exact-containment/tie behavior.
        return [i for i in indices if bounds.get(i, 0.0) >= threshold_weight]

    def _index_set(self, indices: Sequence[int]) -> set[int]:
        # Cache per object identity of the group list (group lists are stable).
        key = id(indices)
        existing = self._index_set_cache.get(key)
        if existing is None:
            existing = set(indices)
            self._index_set_cache[key] = existing
        return existing
