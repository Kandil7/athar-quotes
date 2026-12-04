

import difflib
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class Score:
    coverage: float  # share of the query explained by the target
    selection: float  # value used to rank candidate targets


class SimilarityStrategy(Protocol):
    def score(self, query: str, target: str) -> Score: ...


class CharSimilarity:
    """Character-level; tolerant to one-letter errors. Ranks by symmetric ratio (prefers tight windows)."""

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
