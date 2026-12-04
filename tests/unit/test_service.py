import pytest

from athar_quotes import QuoteKind, Verdict, build_service
from athar_quotes.domain.errors import UnsupportedKindError


def test_check_text_end_to_end(service):
    text = "قال تعالى: ﴿اهدنا الصراط المستقيم﴾ وقال رسول الله ﷺ: «إنما الأعمال بالنيات وإنما لكل امرئ ما نوى»"
    results = service.check_text(text)
    assert [(r.source, r.verdict) for r in results] == [
        (QuoteKind.QURAN, Verdict.EXACT),
        (QuoteKind.HADITH, Verdict.EXACT),
    ]


def test_unknown_kind_tries_quran_then_hadith(service):
    assert (
        service.verify_quote("إنما الأعمال بالنيات وإنما لكل امرئ ما نوى").source
        is QuoteKind.HADITH
    )


def test_claimed_kind_is_respected(service):
    v = service.verify_quote("إنما الأعمال بالنيات وإنما لكل امرئ ما نوى", QuoteKind.QURAN)
    assert v.verdict is Verdict.NOT_FOUND and v.source is QuoteKind.QURAN


def test_untagged_hit_is_flagged(service):
    (v,) = service.check_text("وكما نعلم فإن الحمد لله رب العالمين هي البداية")
    assert v.note == "possible_untagged_quran"


def test_unsupported_kind_raises(quran_records):
    only_quran = build_service(quran=quran_records)
    with pytest.raises(UnsupportedKindError):
        only_quran.verify_quote("إنما الأعمال بالنيات وإنما لكل امرئ", QuoteKind.HADITH)


def test_service_requires_a_matcher():
    from athar_quotes.application.service import QuoteVerificationService

    with pytest.raises(ValueError):
        QuoteVerificationService(detector=None, matchers={})  # type: ignore[arg-type]
