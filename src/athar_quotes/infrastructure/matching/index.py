

from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence


class InvertedWordIndex:
    """Word -> document postings with a document-frequency cap to ignore very common words."""

    def __init__(self, documents: Sequence[Sequence[str]], max_df_ratio: float) -> None:
        self._postings: dict[str, set[int]] = defaultdict(set)
        for doc_id, words in enumerate(documents):
            for word in set(words):
                self._postings[word].add(doc_id)
        self._cap = max(50, int(len(documents) * max_df_ratio))

    def candidates(self, words: Iterable[str], limit: int) -> list[int]:
        votes: Counter[int] = Counter()
        for word in set(words):
            postings = self._postings.get(word)
            if postings and len(postings) <= self._cap:
                votes.update(postings)
        return [doc_id for doc_id, _ in votes.most_common(limit)]
