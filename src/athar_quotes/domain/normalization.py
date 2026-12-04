"""Arabic text normalisation used for matching (never for display)."""


import re

_STRIP = re.compile(
    "[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640"
    "\u200b-\u200f\u202a-\u202e\u2066-\u2069]"
)
_NON_ARABIC = re.compile("[^\u0620-\u064A]+")
_CHAR_MAP = str.maketrans(
    {
        "\u0623": "\u0627",  # alef hamza above
        "\u0625": "\u0627",  # alef hamza below
        "\u0622": "\u0627",  # alef madda
        "\u0671": "\u0627",  # alef wasla
        "\u0649": "\u064A",  # alef maqsura -> yeh
        "\u0629": "\u0647",  # teh marbuta -> heh
        "\u0624": "\u0648",  # waw hamza
        "\u0626": "\u064A",  # yeh hamza
        "\u0621": "",  # hamza
    }
)
_EXPANSIONS = {
    "\uFDFA": " \u0635\u0644\u0649 \u0627\u0644\u0644\u0647 \u0639\u0644\u064a\u0647 \u0648\u0633\u0644\u0645 ",
    "\uFDFD": " \u0628\u0633\u0645 \u0627\u0644\u0644\u0647 \u0627\u0644\u0631\u062d\u0645\u0646 \u0627\u0644\u0631\u062d\u064a\u0645 ",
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
