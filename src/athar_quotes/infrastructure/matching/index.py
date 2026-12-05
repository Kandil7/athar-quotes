from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence


class InvertedWordIndex:
    """Word -> document postings with a document-frequency cap to ignore very common words."""

    def __init__(self, documents: Sequence[Sequence[str]], max_df_ratio: float) -> None:
        self._postings: dict[str, set[int]] = defaultdict(set)
        for doc_id, words in enumerate(documents):
            for word in set(words):
                self._postings[word].add(doc_id)
        self._size = len(documents)
        self._cap = max(50, int(self._size * max_df_ratio))

    @property
    def size(self) -> int:
        """Number of indexed documents."""
        return self._size

    def document_frequencies(self) -> dict[str, int]:
        """Word -> number of documents containing it (used to weight rarity)."""
        return {word: len(docs) for word, docs in self._postings.items()}

    def candidates(self, words: Iterable[str], limit: int) -> list[int]:
        votes: Counter[int] = Counter()
        for word in set(words):
            postings = self._postings.get(word)
            if postings and len(postings) <= self._cap:
                votes.update(postings)
        # Break ties by document id so results do not depend on set iteration order.
        ranked = sorted(votes.items(), key=lambda item: (-item[1], item[0]))
        return [doc_id for doc_id, _ in ranked[:limit]]

    def postings(self, word: str) -> set[int]:
        """Uncapped postings for a word (used for provably-lossless scope pruning)."""
        return self._postings.get(word, set())
