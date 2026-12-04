import pytest

from athar_quotes.config import Settings
from athar_quotes.domain.models import QuoteKind, Verdict
from athar_quotes.domain.normalization import ArabicNormalizer
from athar_quotes.infrastructure.matching.matcher import IndexedMatcher
from athar_quotes.infrastructure.matching.similarity import CharSimilarity, WordSimilarity
from athar_quotes.infrastructure.matching.windows import SameGroupWindow, SingleRecordWindow


@pytest.fixture()
def quran(quran_records):
    s = Settings().quran
    return IndexedMatcher(
        QuoteKind.QURAN,
        quran_records,
        normalizer=ArabicNormalizer(),
        similarity=CharSimilarity(),
        windows=SameGroupWindow(s.max_window),
        config=s,
    )


@pytest.fixture()
def hadith(hadith_records):
    s = Settings().hadith
    return IndexedMatcher(
        QuoteKind.HADITH,
        hadith_records,
        normalizer=ArabicNormalizer(),
        similarity=WordSimilarity(),
        windows=SingleRecordWindow(),
        config=s,
    )


def test_quran_exact(quran):
    r = quran.verify("اهدنا الصراط المستقيم")
    assert r.verdict is Verdict.EXACT and [m.ref for m in r.matches] == ["1:6"] and not r.ambiguous


def test_quran_exact_against_uthmani_alt_text(quran):
    r = quran.verify("يُخَٰدِعُونَ ٱللَّهَ وَٱلَّذِينَ ءَامَنُوا۟ وَمَا يَخْدَعُونَ")
    assert r.verdict is Verdict.EXACT and r.matches[0].ref == "2:9"


def test_quran_multi_verse_window(quran):
    r = quran.verify("اهدنا الصراط المستقيم صراط الذين أنعمت عليهم")
    assert r.verdict is Verdict.EXACT and r.matches[0].ref == "1:6-1:7"


def test_quran_one_letter_error_is_near_and_points_to_the_right_verse(quran):
    r = quran.verify("الحمد لله رب العالمون")
    assert r.verdict is Verdict.NEAR and r.matches[0].ref == "1:2" and r.matches[0].score >= 0.85


def test_quran_fabricated_text_not_found(quran):
    assert (
        quran.verify("إن مع العسر يسرا وإن الله يحب المتقين في كل وقت وحين").verdict
        is Verdict.NOT_FOUND
    )


def test_quran_duplicate_verse_is_ambiguous(quran):
    r = quran.verify("فبأي آلاء ربكما تكذبان")
    assert (
        r.verdict is Verdict.EXACT
        and r.ambiguous
        and [m.ref for m in r.matches] == ["55:13", "55:16"]
    )


def test_too_short_is_not_verified(quran, hadith):
    assert quran.verify("مالك يوم").verdict is Verdict.TOO_SHORT
    assert hadith.verify("إنما الأعمال بالنيات").verdict is Verdict.TOO_SHORT


def test_hadith_exact_returns_metadata(hadith):
    r = hadith.verify("إنما الأعمال بالنيات وإنما لكل امرئ ما نوى")
    assert r.verdict is Verdict.EXACT and r.matches[0].ref == "bukhari:1"
    assert r.matches[0].metadata["url"] == "https://sunnah.com/bukhari:1"


def test_hadith_altered_wording_is_near(hadith):
    r = hadith.verify("إنما الأعمال بالنيات وإنما لكل إنسان ما نوى فمن كانت هجرته إلى دنيا يصيبها")
    assert r.verdict is Verdict.NEAR and r.matches[0].ref == "bukhari:1"


def test_hadith_fabricated_text_not_found(hadith):
    r = hadith.verify("من قال سبحان الله مئة مرة بنى الله له قصرا في الجنة من ذهب خالص")
    assert r.verdict is Verdict.NOT_FOUND


def test_empty_corpus_returns_not_found():
    s = Settings().hadith
    m = IndexedMatcher(
        QuoteKind.HADITH,
        [],
        normalizer=ArabicNormalizer(),
        similarity=WordSimilarity(),
        windows=SingleRecordWindow(),
        config=s,
    )
    assert m.verify("إنما الأعمال بالنيات وإنما لكل امرئ").verdict is Verdict.NOT_FOUND
