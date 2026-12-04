import pytest

from athar_quotes.domain.detection import RegexSpanDetector
from athar_quotes.domain.models import DetectionMethod, QuoteKind
from athar_quotes.domain.normalization import ArabicNormalizer
from athar_quotes.infrastructure.ngram_probe import NgramSetProbe


@pytest.fixture()
def detector(quran_records):
    norm = ArabicNormalizer()
    return RegexSpanDetector(norm, ngram_probe=NgramSetProbe.from_records(quran_records, norm, 4))


def test_quoted_quran_in_ornate_brackets(detector):
    (span,) = detector.detect("قال تعالى: ﴿الحمد لله رب العالمين﴾", scan_untagged=False)
    assert (span.claimed_kind, span.method) == (QuoteKind.QURAN, DetectionMethod.QUOTED)
    assert span.text == "الحمد لله رب العالمين"


def test_kind_inferred_from_preceding_cue(detector):
    spans = detector.detect("قال رسول الله ﷺ: «إنما الأعمال بالنيات»", scan_untagged=False)
    assert spans[0].claimed_kind is QuoteKind.HADITH


def test_quoted_without_cue_is_unknown(detector):
    (span,) = detector.detect("كتب «نص عادي بلا سياق واضح» ثم انصرف", scan_untagged=False)
    assert span.claimed_kind is QuoteKind.UNKNOWN


def test_cue_without_quotes_takes_rest_of_sentence(detector):
    (span,) = detector.detect(
        "قال رسول الله ﷺ إنما الأعمال بالنيات وإنما لكل امرئ ما نوى. ثم شرح", scan_untagged=False
    )
    assert span.method is DetectionMethod.CUE and span.text.startswith("إنما الأعمال")


def test_untagged_scan_finds_quranic_phrase(detector):
    spans = detector.detect("وكما نعلم فإن الحمد لله رب العالمين هي البداية")
    assert [(s.method, s.text) for s in spans] == [
        (DetectionMethod.UNTAGGED, "الحمد لله رب العالمين")
    ]


def test_untagged_scan_can_be_disabled(detector):
    assert (
        detector.detect("وكما نعلم فإن الحمد لله رب العالمين هي البداية", scan_untagged=False) == []
    )


def test_no_probe_means_no_untagged_spans():
    plain = RegexSpanDetector(ArabicNormalizer())
    assert plain.detect("الحمد لله رب العالمين") == []


def test_spans_do_not_overlap_and_are_sorted(detector):
    text = "قال تعالى: ﴿اهدنا الصراط المستقيم﴾ وقال رسول الله ﷺ: «إنما الأعمال بالنيات»"
    spans = detector.detect(text)
    assert all(a.end <= b.start for a, b in zip(spans, spans[1:], strict=False))
    assert len(spans) == 2
