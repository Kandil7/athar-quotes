import pytest

from athar_quotes.infrastructure.matching.similarity import (
    WeightedWordSimilarity,
    WordSimilarity,
)


def test_weighted_similarity_scores_identical_text_as_full_coverage():
    sim = WeightedWordSimilarity({"a": 1.0}, default_weight=5.0)
    assert sim.score("a b", "a b").coverage == 1.0


def test_weighted_similarity_charges_an_unmatched_rare_word_heavily():
    sim = WeightedWordSimilarity({"common": 1.0}, default_weight=5.0)
    # only the common word matched: 1 of 6 total query weight
    assert sim.score("common absent", "common other").coverage == pytest.approx(1 / 6)


def test_weighted_similarity_prefers_matching_the_rare_word():
    sim = WeightedWordSimilarity.from_document_frequencies({"common": 100, "rare": 1}, 100)
    rare_hit = sim.score("rare common", "rare")
    common_hit = sim.score("rare common", "common")
    assert rare_hit.coverage > common_hit.coverage


def test_weighted_similarity_unseen_words_take_the_default_weight():
    sim = WeightedWordSimilarity.from_document_frequencies({}, 0)
    assert sim.score("one two", "one other").coverage == pytest.approx(0.5)


def test_weighted_similarity_agrees_with_plain_coverage_when_all_weights_equal():
    sim = WeightedWordSimilarity({}, default_weight=1.0)
    query = "one two three four"
    target = "zero one two three five"
    assert sim.score(query, target).coverage == pytest.approx(
        WordSimilarity().score(query, target).coverage
    )
