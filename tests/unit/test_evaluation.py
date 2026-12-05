from dataclasses import replace

import pytest

from athar_quotes.application.evaluation import (
    expand_equivalent_refs,
    expect_too_short_below_min_words,
    sample_per_group,
    summarise,
)
from athar_quotes.application.evaluation_cases import synthetic_cases
from athar_quotes.config import Settings
from athar_quotes.domain.evaluation import CaseOutcome, EvalCase
from athar_quotes.domain.models import QuoteKind, ReferenceRecord, Verdict
from athar_quotes.domain.normalization import ArabicNormalizer
from athar_quotes.infrastructure.loaders.graph_eval import case_from_row, cases_from_rows


def _outcome(group, expected, got, refs=(), expected_refs=(), ms=1.0, ambiguous=False):
    case = EvalCase("c", group, "x", QuoteKind.QURAN, expected, frozenset(expected_refs))
    return CaseOutcome(case, got, frozenset(refs), ambiguous, ms)


def test_outcome_pass_requires_verdict_and_reference():
    ok = _outcome("g", Verdict.EXACT, Verdict.EXACT, {"1:2"}, {"1:2"})
    wrong_ref = _outcome("g", Verdict.EXACT, Verdict.EXACT, {"2:9"}, {"1:2"})
    wrong_verdict = _outcome("g", Verdict.EXACT, Verdict.NEAR, {"1:2"}, {"1:2"})
    no_ref_expectation = _outcome("g", Verdict.NOT_FOUND, Verdict.NOT_FOUND)
    assert [o.passed for o in (ok, wrong_ref, wrong_verdict, no_ref_expectation)] == [
        True,
        False,
        False,
        True,
    ]
    assert no_ref_expectation.ref_ok is None


def test_summary_metrics_are_computed_per_group_and_verdict():
    outcomes = [
        _outcome("a", Verdict.EXACT, Verdict.EXACT, {"1"}, {"1"}, ms=10),
        _outcome("a", Verdict.EXACT, Verdict.NEAR, {"2"}, {"2"}, ms=30),
        _outcome("b", Verdict.NOT_FOUND, Verdict.NOT_FOUND, ms=5),
        _outcome("b", Verdict.NOT_FOUND, Verdict.EXACT, {"9"}, ms=7, ambiguous=True),
    ]
    report = summarise(outcomes)
    assert report.total == 4 and report.pass_rate == 0.5
    assert report.groups["a"].pass_rate == 0.5 and report.groups["a"].ref_accuracy == 1.0
    assert report.groups["a"].p50_ms == 10 and report.groups["a"].p95_ms == 30
    assert report.groups["b"].ref_accuracy is None and report.groups["b"].ambiguous == 1
    exact = report.per_verdict["EXACT"]
    assert (exact.precision, exact.recall, exact.support) == (0.5, 0.5, 2)
    assert report.per_verdict["NEAR"].recall is None
    assert report.confusion["EXACT"] == {"EXACT": 1, "NEAR": 1}
    assert report.to_dict()["groups"]["a"]["n"] == 2


def test_graph_rows_are_mapped_and_unrelated_categories_skipped():
    quran_row = {
        "eval_id": "q_exact_1:1",
        "category": "exact_quote_check",
        "expected_behavior": '{"required_quote": "Ø¨Ø³Ù… Ø§Ù„Ù„Ù‡", "allowed_keys": ["1:1"]}',
    }
    hadith_row = {
        "eval_id": "hold_h_nasai:18",
        "category": "source_holdout",
        "context": '[{"key": "nasai:18", "text": "Ù†Øµ Ø§Ù„Ø­Ø¯ÙŠØ«"}]',
        "expected_behavior": '{"allowed_keys": ["nasai:18"]}',
    }
    llm_row = {"eval_id": "x", "category": "fake_hadith_reference", "expected_behavior": "{}"}
    cases, skipped = cases_from_rows([quran_row, hadith_row, llm_row])
    assert [(c.group, c.kind, c.expected_refs) for c in cases] == [
        ("graph/exact_quote_check", QuoteKind.QURAN, frozenset({"1:1"})),
        ("graph/source_holdout", QuoteKind.HADITH, frozenset({"nasai:18"})),
    ]
    assert skipped == {"fake_hadith_reference": 1}
    assert case_from_row({"category": "source_holdout", "expected_behavior": "not json"}) is None


def test_source_holdout_routes_by_dataset_column():
    quran_row = {
        "eval_id": "hold_q_19:1",
        "dataset": "quran",
        "category": "source_holdout",
        "context": '[{"key": "19:1", "text": "ÙƒÙ‡ÙŠØ¹Øµ"}]',
        "expected_behavior": '{"allowed_keys": ["19:1"]}',
    }
    hadith_row = {
        "eval_id": "hold_h_nasai:18",
        "dataset": "hadith",
        "category": "source_holdout",
        "context": '[{"key": "nasai:18", "text": "Ù†Øµ Ø§Ù„Ø­Ø¯ÙŠØ«"}]',
        "expected_behavior": '{"allowed_keys": ["nasai:18"]}',
    }
    cases, _ = cases_from_rows([quran_row, hadith_row])
    assert [(c.kind, c.expected_refs) for c in cases] == [
        (QuoteKind.QURAN, frozenset({"19:1"})),
        (QuoteKind.HADITH, frozenset({"nasai:18"})),
    ]


def test_source_holdout_falls_back_to_numeric_keys_without_dataset():
    verse_row = {
        "eval_id": "hold_19:1",
        "category": "source_holdout",
        "context": '[{"key": "19:1", "text": "ÙƒÙ‡ÙŠØ¹Øµ"}]',
        "expected_behavior": '{"allowed_keys": ["19:1"]}',
    }
    named_row = {
        "eval_id": "hold_nasai:18",
        "category": "source_holdout",
        "context": '[{"key": "nasai:18", "text": "Ù†Øµ Ø§Ù„Ø­Ø¯ÙŠØ«"}]',
        "expected_behavior": '{"allowed_keys": ["nasai:18"]}',
    }
    assert case_from_row(verse_row).kind is QuoteKind.QURAN
    assert case_from_row(named_row).kind is QuoteKind.HADITH


def test_equivalent_refs_expand_to_identical_normalized_text():
    records = [
        ReferenceRecord("26:144", "فما كان جواب قومه"),
        ReferenceRecord("77:49", "فما كان جواب قومه"),
        ReferenceRecord("1:1", "بسم الله الرحمن الرحيم"),
    ]
    case = EvalCase(
        "c", "g", "فما كان جواب قومه", QuoteKind.QURAN, Verdict.EXACT, frozenset({"26:144"})
    )
    [expanded] = expand_equivalent_refs([case], records, ArabicNormalizer())
    assert expanded.expected_refs == frozenset({"26:144", "77:49"})
    assert expanded.exact_refs == frozenset({"26:144"})


def test_equivalent_refs_leave_unknown_refs_untouched():
    case = EvalCase("c", "g", "x", QuoteKind.QURAN, Verdict.EXACT, frozenset({"9:9"}))
    [expanded] = expand_equivalent_refs([case], [], ArabicNormalizer())
    assert expanded.expected_refs == frozenset({"9:9"})


def test_sub_minimum_quotes_expect_too_short_by_default():
    short = EvalCase("s", "g", "يس", QuoteKind.QURAN, Verdict.EXACT, frozenset({"36:1"}))
    normal = EvalCase(
        "n", "g", "اهدنا الصراط المستقيم", QuoteKind.QURAN, Verdict.EXACT, frozenset({"1:6"})
    )
    adjusted = expect_too_short_below_min_words([short, normal], Settings(), ArabicNormalizer())
    assert [c.expected_verdict for c in adjusted] == [Verdict.TOO_SHORT, Verdict.EXACT]
    assert adjusted[0].expected_refs == frozenset()
    assert adjusted[1].expected_refs == frozenset({"1:6"})


def test_sub_minimum_quotes_keep_expectation_when_short_matching_enabled():
    settings = replace(Settings(), quran=replace(Settings().quran, allow_short_whole_record=True))
    short = EvalCase("s", "g", "ÙŠØ³", QuoteKind.QURAN, Verdict.EXACT, frozenset({"36:1"}))
    [adjusted] = expect_too_short_below_min_words([short], settings, ArabicNormalizer())
    assert adjusted.expected_verdict is Verdict.EXACT


def test_sampling_caps_each_group_and_is_deterministic():
    cases = [
        EvalCase(str(i), "g1" if i < 10 else "g2", "x", QuoteKind.QURAN, Verdict.EXACT)
        for i in range(15)
    ]
    first, second = sample_per_group(cases, 3, seed=1), sample_per_group(cases, 3, seed=1)
    assert first == second and len(first) == 6


def test_synthetic_cases_are_deterministic_and_labelled(quran_records, hadith_records):
    norm = ArabicNormalizer()
    a = synthetic_cases(quran_records, hadith_records, norm, per_type=3, seed=5)
    b = synthetic_cases(quran_records, hadith_records, norm, per_type=3, seed=5)
    assert a == b
    groups = {c.group for c in a}
    assert groups == {
        "synthetic/hadith_fragment",
        "synthetic/hadith_one_word_changed",
        "synthetic/hadith_shuffled",
        "synthetic/hadith_spliced",
        "synthetic/quran_one_letter_changed",
        "synthetic/quran_fabricated",
    }
    by_ref = {r.ref: r for r in [*quran_records, *hadith_records]}
    for case in a:
        if case.group == "synthetic/hadith_fragment":
            assert case.text in by_ref[next(iter(case.expected_refs))].text
        if case.group == "synthetic/quran_one_letter_changed":
            original = by_ref[next(iter(case.expected_refs))].text
            assert norm.normalize(case.text) != norm.normalize(original)


def test_exact_fragments_are_recovered_by_the_real_service(service, quran_records, hadith_records):
    from athar_quotes.application.evaluation import run_cases

    cases = [
        c
        for c in synthetic_cases(
            quran_records, hadith_records, ArabicNormalizer(), per_type=5, seed=3
        )
        if c.group == "synthetic/hadith_fragment"
    ]
    report = summarise(run_cases(service, cases))
    assert report.groups["synthetic/hadith_fragment"].pass_rate == pytest.approx(1.0)


def test_expand_equivalent_refs_preserves_exact_ref():
    records = [
        ReferenceRecord("26:144", "فما تنقمون"),
        ReferenceRecord("77:49", "فما تنقمون"),
    ]
    case = EvalCase("c", "g", "فما تنقمون", QuoteKind.QURAN, Verdict.EXACT, frozenset({"26:144"}))
    [expanded] = expand_equivalent_refs([case], records, ArabicNormalizer())
    assert expanded.expected_refs == frozenset({"26:144", "77:49"})
    assert expanded.exact_refs == frozenset({"26:144"})


def test_ref_exact_and_matn_identified_are_separate():
    case = EvalCase(
        "c",
        "g",
        "x",
        QuoteKind.QURAN,
        Verdict.EXACT,
        expected_refs=frozenset({"26:144", "77:49"}),
        exact_refs=frozenset({"26:144"}),
    )
    outcome = CaseOutcome(case, Verdict.EXACT, frozenset({"77:49"}), False, 1.0)
    assert outcome.ref_ok is True
    assert outcome.ref_exact_ok is False
    assert outcome.passed is True
