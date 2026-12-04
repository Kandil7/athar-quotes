from athar_quotes.domain.models import ReferenceRecord
from athar_quotes.infrastructure.matching.index import InvertedWordIndex
from athar_quotes.infrastructure.matching.windows import SameGroupWindow, SingleRecordWindow


def _records(groups):
    return [ReferenceRecord(ref=str(i), text="x", group=g) for i, g in enumerate(groups)]


def test_same_group_window_stops_at_group_boundary():
    records = _records(["a", "a", "b", "b"])
    assert [list(w) for w in SameGroupWindow(3).windows(records, 0)] == [[0], [0, 1]]
    assert [list(w) for w in SameGroupWindow(3).windows(records, 3)] == [[3]]


def test_single_window():
    assert [list(w) for w in SingleRecordWindow().windows(_records(["a"]), 0)] == [[0]]


def test_inverted_index_votes_and_df_cap():
    docs = [["a", "b"], ["a", "c"], ["a", "b", "c"]] + [["common"]] * 100
    index = InvertedWordIndex(docs, max_df_ratio=0.01)
    assert index.candidates(["b", "c"], limit=2)[0] == 2
    assert index.candidates(["common"], limit=5) == []


def test_inverted_index_breaks_ties_by_document_order():
    index = InvertedWordIndex([["a"], ["a"], ["b"]], max_df_ratio=1.0)
    assert index.candidates(["a"], limit=2) == [0, 1]


def test_inverted_index_exposes_size_and_document_frequencies():
    index = InvertedWordIndex([["a", "b"], ["a"], ["c"]], max_df_ratio=1.0)
    assert index.size == 3
    assert index.document_frequencies() == {"a": 2, "b": 1, "c": 1}
