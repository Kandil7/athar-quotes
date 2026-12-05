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


def test_hadith_cue_an_nabi_form(detector):
    text = 'ذكر أن النبي ﷺ قال: "من كان يؤمن بالله واليوم الآخر فليقل خيرا أو ليصمت"'
    spans = detector.detect(text, scan_untagged=False)
    assert len(spans) == 1
    assert spans[0].claimed_kind is QuoteKind.HADITH
    assert spans[0].method is DetectionMethod.QUOTED


def test_hadith_cue_akhrajahu(detector):
    text = 'أخرجه البخاري: "إنما الأعمال بالنيات وإنما لكل امرئ ما نوى"'
    spans = detector.detect(text, scan_untagged=False)
    assert len(spans) == 1
    assert spans[0].claimed_kind is QuoteKind.HADITH


def test_reference_header_cue_tail_not_detected(detector):
    # cue introduces a reference header, not the verse text
    text = "قال الله تعالى في سورة الأعراف:"
    spans = detector.detect(text, scan_untagged=False)
    assert spans == []


def test_short_quoted_prose_not_detected(detector):
    assert detector.detect('هذا "الحاسوب" جيد', scan_untagged=False) == []
    assert detector.detect('قال "كلمة واحدة"', scan_untagged=False) == []


def test_three_word_unknown_quote_not_detected(detector):
    # 3 words but no cue/brackets -> likely prose token
    assert detector.detect('قال "واحد اثنان ثلاثة" هنا', scan_untagged=False) == []


def test_three_word_cued_quran_kept(detector):
    text = 'قال الله تعالى: "إنا أعطيناك الكوثر"'
    spans = detector.detect(text, scan_untagged=False)
    assert len(spans) == 1
    assert spans[0].claimed_kind is QuoteKind.QURAN
    assert len(spans[0].text.split()) == 3


def test_multiline_or_markdown_quote_rejected(detector):
    text = 'قال "سطر أول\nسطر ثاني"'
    assert detector.detect(text, scan_untagged=False) == []
    text2 = 'قال "**نص غامق** داخل اقتباس طويل هنا"'
    assert detector.detect(text2, scan_untagged=False) == []


def test_straight_quote_mispairing_does_not_capture_intro(detector):
    text = 'روى الإمام مسلم في "صحيحه" عن أبي هريرة رضي الله عنه أن النبي ﷺ قال: "الراحمون يرحمهم الرحمن ارحموا من في الأرض يرحمكم من في السماء"'
    spans = detector.detect(text, scan_untagged=False)
    # should not capture the isnad intro between two quoted tokens
    assert all("عن أبي هريرة" not in s.text for s in spans)
    assert all(not s.text.rstrip().endswith(":") for s in spans)
