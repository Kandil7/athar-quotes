"""Arabic text normalisation used for matching (never for display)."""

import re

_STRIP = re.compile(
    "[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640\u200b-\u200f\u202a-\u202e\u2066-\u2069]"
)
_NON_ARABIC = re.compile("[^\u0620-\u064a]+")
_CHAR_MAP = str.maketrans(
    {
        "\u0623": "\u0627",  # alef hamza above
        "\u0625": "\u0627",  # alef hamza below
        "\u0622": "\u0627",  # alef madda
        "\u0671": "\u0627",  # alef wasla
        "\u0649": "\u064a",  # alef maqsura -> yeh
        "\u0629": "\u0647",  # teh marbuta -> heh
        "\u0624": "\u0648",  # waw hamza
        "\u0626": "\u064a",  # yeh hamza
        "\u0621": "",  # hamza
    }
)
_EXPANSIONS = {
    "\ufdfa": " صلى الله عليه وسلم ",
    "\ufdfd": " بسم الله الرحمن الرحيم ",
}


class ArabicNormalizer:
    """Strips diacritics/tatweel/control marks, unifies letter variants, keeps letters only."""

    def normalize(self, text: str) -> str:
        for symbol, expansion in _EXPANSIONS.items():
            text = text.replace(symbol, expansion)
        text = _STRIP.sub("", text).translate(_CHAR_MAP)
        return _NON_ARABIC.sub(" ", text).strip()

    def words(self, text: str) -> list[str]:
        return self.normalize(text).split()
