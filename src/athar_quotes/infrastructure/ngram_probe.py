from collections.abc import Iterable, Sequence

from athar_quotes.domain.models import ReferenceRecord
from athar_quotes.domain.ports import TextNormalizer


class NgramSetProbe:
    """Answers whether a word n-gram occurs anywhere in the reference corpus."""

    def __init__(self, n: int, ngrams: set[tuple[str, ...]]) -> None:
        self._n = n
        self._ngrams = ngrams

    @classmethod
    def from_records(
        cls, records: Iterable[ReferenceRecord], normalizer: TextNormalizer, n: int
    ) -> "NgramSetProbe":
        ngrams: set[tuple[str, ...]] = set()
        for record in records:
            words = normalizer.normalize(record.text).split()
            for i in range(len(words) - n + 1):
                ngrams.add(tuple(words[i : i + n]))
        return cls(n, ngrams)

    def contains(self, words: Sequence[str]) -> bool:
        return len(words) == self._n and tuple(words) in self._ngrams
