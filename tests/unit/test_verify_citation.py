import pytest

from athar_quotes.composition import build_service
from athar_quotes.domain.models import CitationStatus, QuoteKind, ReferenceRecord


@pytest.fixture()
def svc(quran_records, hadith_records):
    return build_service(quran_records, hadith_records)


def test_confirmed_exact_hadith(svc, hadith_records):
    text = "إنما الأعمال بالنيات وإنما لكل امرئ ما نوى"
    r = svc.verify_citation(text, "bukhari:1")
    assert r.status is CitationStatus.CONFIRMED_EXACT
    assert r.claimed_ref == "bukhari:1"
    assert "bukhari:1" in r.actual_refs
    assert r.shown_refs[0] == "bukhari:1"


def test_confirmed_near_hadith(svc):
    text = "إنما الأعمال بالنيات وإنما لكل إنسان ما نوى فمن كانت هجرته إلى دنيا يصيبها"
    r = svc.verify_citation(text, "bukhari:1")
    assert r.status is CitationStatus.CONFIRMED_NEAR
    assert r.claimed_ref == "bukhari:1"
    assert r.score is not None and r.score >= 0.75


def test_wrong_ref_returns_actual_refs(svc):
    text = "إنما الأعمال بالنيات وإنما لكل امرئ ما نوى"
    r = svc.verify_citation(text, "bukhari:2")
    assert r.status is CitationStatus.WRONG_REF
    assert r.claimed_ref == "bukhari:2"
    assert "bukhari:1" in r.actual_refs


def test_invalid_reference_unknown_key(svc):
    assert (
        svc.verify_citation("some text here enough words", "bukhari:99999").status
        is CitationStatus.INVALID_REFERENCE
    )


def test_invalid_reference_quran_out_of_bounds(svc):
    assert (
        svc.verify_citation("بسم الله الرحمن الرحيم", "2:293").status
        is CitationStatus.INVALID_REFERENCE
    )


def test_invalid_reference_malformed(svc):
    assert svc.verify_citation("text", "not-a-ref").status is CitationStatus.INVALID_REFERENCE
    assert svc.verify_citation("text", "2:").status is CitationStatus.INVALID_REFERENCE
    assert svc.verify_citation("text", ":1").status is CitationStatus.INVALID_REFERENCE
    assert svc.verify_citation("text", "bukhari:").status is CitationStatus.INVALID_REFERENCE


def test_too_short(svc):
    assert svc.verify_citation("إنما الأعمال", "bukhari:1").status is CitationStatus.TOO_SHORT


def test_collection_scope_correct(svc):
    text = "إنما الأعمال بالنيات وإنما لكل امرئ ما نوى"
    r = svc.verify_citation(text, "bukhari")
    assert r.status is CitationStatus.CONFIRMED_EXACT
    assert "bukhari:1" in r.actual_refs


def test_collection_scope_wrong(svc):
    # claim it's in a different collection scope; only bukhari exists in fixture
    # build a service with two collections
    records = [
        ReferenceRecord(
            "bukhari:1",
            "إنما الأعمال بالنيات وإنما لكل امرئ ما نوى فمن كانت هجرته",
            group="bukhari",
        ),
        ReferenceRecord(
            "muslim:1", "من حسن اسلام المرء تركه ما لا يعنيه وهو حديث آخر طويل", group="muslim"
        ),
    ]
    s = build_service(hadith=records)
    r = s.verify_citation("إنما الأعمال بالنيات وإنما لكل امرئ ما نوى فمن كانت هجرته", "muslim")
    assert r.status is CitationStatus.WRONG_REF
    assert "bukhari:1" in r.actual_refs


def test_dotted_hadith_ref_is_valid_when_present():
    records = [
        ReferenceRecord(
            "bukhari:774.2",
            "إنما الأعمال بالنيات وإنما لكل امرئ ما نوى فمن كانت هجرته",
            group="bukhari",
        ),
    ]
    s = build_service(hadith=records)
    r = s.verify_citation(
        "إنما الأعمال بالنيات وإنما لكل امرئ ما نوى فمن كانت هجرته", "bukhari:774.2"
    )
    assert r.status is CitationStatus.CONFIRMED_EXACT


def test_range_ref_quran(svc):
    # 1:6-1:7 is a real window in fixture
    r = svc.verify_citation("اهدنا الصراط المستقيم صراط الذين أنعمت عليهم", "1:6-1:7")
    assert r.status is CitationStatus.CONFIRMED_EXACT
    assert r.claimed_ref == "1:6-1:7"


def test_invalid_quran_range_cross_surah(svc):
    assert (
        svc.verify_citation("اهدنا الصراط المستقيم", "1:7-2:1").status
        is CitationStatus.INVALID_REFERENCE
    )


def test_invalid_quran_range_descending(svc):
    assert (
        svc.verify_citation("اهدنا الصراط المستقيم", "1:7-1:6").status
        is CitationStatus.INVALID_REFERENCE
    )


def test_conflicting_kind_is_invalid(svc):
    r = svc.verify_citation(
        "إنما الأعمال بالنيات وإنما لكل امرئ ما نوى", "bukhari:1", kind=QuoteKind.QURAN
    )
    assert r.status is CitationStatus.INVALID_REFERENCE


def test_spliced_claimed_as_one_half_is_not_confirmed():
    # splice two different hadiths; claiming one half's ref must not confirm
    a = "حدثنا عبد الله بن يوسف قال أخبرنا مالك عن هشام بن عروة عن أبيه عن عائشة"
    b = "إنما الأعمال بالنيات وإنما لكل امرئ ما نوى فمن كانت هجرته إلى دنيا يصيبها"
    records = [
        ReferenceRecord("bukhari:1", b, group="bukhari"),
        ReferenceRecord("bukhari:2", a, group="bukhari"),
    ]
    s = build_service(hadith=records)
    spliced = " ".join(b.split()[:8] + a.split()[:8])
    r = s.verify_citation(spliced, "bukhari:1")
    assert r.status in (CitationStatus.NOT_FOUND, CitationStatus.WRONG_REF)


def test_equivalent_matn_confirms_parallel_ref():
    # same normalized text under two refs
    records = [
        ReferenceRecord(
            "bukhari:10",
            "قال رسول الله صلى الله عليه وسلم من كذب علي متعمدا فليتبوأ مقعده من النار",
            group="bukhari",
        ),
        ReferenceRecord(
            "muslim:10",
            "قال رسول الله صلى الله عليه وسلم من كذب علي متعمدا فليتبوأ مقعده من النار",
            group="muslim",
        ),
    ]
    s = build_service(hadith=records)
    text = "قال رسول الله صلى الله عليه وسلم من كذب علي متعمدا فليتبوأ مقعده من النار"
    r = s.verify_citation(text, "muslim:10")
    assert r.status is CitationStatus.CONFIRMED_EXACT
    assert "muslim:10" in r.actual_refs


def test_not_found_specific_ref_keeps_direct_score():
    # direct compare against claimed ref falls below NEAR; score must still be exposed.
    original = "إنما الأعمال بالنيات وإنما لكل امرئ ما نوى فمن كانت هجرته إلى الله ورسوله"
    changed = "إنما الأعمال بالنيات وإنما لكل شخص ما قال فمن كانت رحلته إلى السوق والبضاعة"
    records = [ReferenceRecord("bukhari:1", original, group="bukhari")]
    s = build_service(hadith=records)
    r = s.verify_citation(changed, "bukhari:1")
    assert r.status is CitationStatus.NOT_FOUND
    assert r.score is not None
    assert 0.0 < r.score < 0.75


def test_collection_scope_not_found_has_no_best_miss_score():
    records = [
        ReferenceRecord(
            "bukhari:1",
            "إنما الأعمال بالنيات وإنما لكل امرئ ما نوى فمن كانت هجرته",
            group="bukhari",
        ),
        ReferenceRecord(
            "muslim:1", "من كان يؤمن بالله واليوم الآخر فليقل خيرا أو ليصمت", group="muslim"
        ),
    ]
    s = build_service(hadith=records)
    r = s.verify_citation("هذا نص مختلف تماما لا علاقة له بالحديثين المذكورين هنا", "bukhari")
    assert r.status is CitationStatus.NOT_FOUND
    assert r.score is None
    assert r.actual_refs == ()
    assert r.shown_refs == ()
