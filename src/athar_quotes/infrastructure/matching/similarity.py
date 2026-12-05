from __future__ import annotations

import difflib
import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class Score:
    coverage: float  # share of the query explained by the target
    selection: float  # value used to rank candidate targets


class SimilarityStrategy(Protocol):
    def score(self, query: str, target: str) -> Score: ...


class CharSimilarity:
    """Character-level; tolerates one-letter errors. Ranks by symmetric ratio."""

    def score(self, query: str, target: str) -> Score:
        matcher = difflib.SequenceMatcher(None, query, target, autojunk=False)
        matched = sum(block.size for block in matcher.get_matching_blocks())
        return Score(matched / len(query), 2 * matched / (len(query) + len(target)))


class WordSimilarity:
    """Word-level; suited to long texts where the query is a fragment. Ranks by coverage."""

    def score(self, query: str, target: str) -> Score:
        q_words, t_words = query.split(), target.split()
        matcher = difflib.SequenceMatcher(None, q_words, t_words, autojunk=False)
        coverage = sum(block.size for block in matcher.get_matching_blocks()) / len(q_words)
        return Score(coverage, coverage)


class WeightedWordSimilarity:
    """Word coverage where each query word counts by rarity (inverse document frequency).

    A quote built from frequent words scores low, so shared phrasing alone cannot
    clear the threshold. An unmatched word that is absent from the corpus takes
    the maximum weight, because a rare miss should hurt more than a common one.
    """

    def __init__(self, weights: Mapping[str, float], default_weight: float) -> None:
        self._weights = dict(weights)
        self._default = default_weight

    @classmethod
    def from_document_frequencies(
        cls, document_frequencies: Mapping[str, int], document_count: int
    ) -> WeightedWordSimilarity:
        weights = {
            word: math.log((document_count + 1) / (count + 1)) + 1.0
            for word, count in document_frequencies.items()
        }
        default = math.log(document_count + 1) + 1.0
        return cls(weights, default)

    def score(self, query: str, target: str) -> Score:
        q_words, t_words = query.split(), target.split()
        matcher = difflib.SequenceMatcher(None, q_words, t_words, autojunk=False)
        total = sum(self._weight(word) for word in q_words)
        matched = sum(
            self._weight(word)
            for block in matcher.get_matching_blocks()
            for word in q_words[block.a : block.a + block.size]
        )
        coverage = matched / total if total else 0.0
        return Score(coverage, coverage)

    def weight(self, word: str) -> float:
        """Public weight for upper-bound pruning (IDF-style rarity weight)."""
        return self._weights.get(word, self._default)

    def _weight(self, word: str) -> float:
        return self._weights.get(word, self._default)
