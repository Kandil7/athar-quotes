from athar_quotes.domain.normalization import ArabicNormalizer

n = ArabicNormalizer()


def test_strips_diacritics_and_tatweel():
    assert n.normalize("ٱلرَّحْمَٰنِ") == "الرحمن"
    assert n.normalize("اللـــه") == "الله"


def test_unifies_hamza_and_letter_variants():
    assert n.normalize("آمنوا") == n.normalize("ءامنوا") == "امنوا"
    assert n.normalize("مدرسة") == "مدرسه"
    assert n.normalize("هدى") == "هدي"


def test_expands_honorific_ligature_and_drops_punctuation():
    assert (
        n.normalize("قال ﷺ: «نعم»")
        == n.normalize("قال صلى الله عليه وسلم نعم")
        == "قال صلي الله عليه وسلم نعم"
    )


def test_words_and_empty_input():
    assert n.words("  بسم  الله ") == ["بسم", "الله"]
    assert n.normalize("123 abc !!!") == ""
