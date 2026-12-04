"""Finds quotation spans in free Arabic text using quotes, cue phrases and n-gram probing."""

import re
from collections.abc import Sequence

from athar_quotes.config import DetectorConfig
from athar_quotes.domain.models import DetectionMethod, QuoteKind, Span
from athar_quotes.domain.ports import NgramProbe, TextNormalizer

_QURAN_CUE = (
    r"(?:قال\s+(?:الله\s+)?(?:تعالى|عز\s+وجل|سبحانه)"
    r"|(?:في|من)\s+(?:القرآن|كتاب\s+الله)|قوله\s+تعالى|الآية|الاية)"
)
_HADITH_CUE = (
    r"(?:قال\s+(?:رسول\s+الله|النبي)(?:\s*(?:ﷺ|صلى\s+الله\s+عليه\s+و?سلم))?"
    r"|عن\s+(?:رسول\s+الله|النبي)(?:\s*ﷺ)?|في\s+الحديث|الحديث\s+الشريف|حديث\s+شريف)"
)
_CUE_TAIL = r"\s*[:：،,\-–]?\s*"
_SENTENCE_END = re.compile(r"[.؟!\n]")
_QUOTE_PAIRS: tuple[tuple[str, str, QuoteKind | None], ...] = (
    ("﴿", "﴾", QuoteKind.QURAN),
    ("{", "}", None),
    ("«", "»", None),
    ("“", "”", None),
    ('"', '"', None),
)


def _quoted_pattern(opener: str, closer: str, min_chars: int, max_chars: int) -> re.Pattern[str]:
    body = r"([^" + re.escape(opener + closer) + r"]{" + f"{min_chars},{max_chars}" + r"}?)"
    return re.compile(re.escape(opener) + body + re.escape(closer))


def _overlaps(spans: Sequence[Span], start: int, end: int) -> bool:
    return any(start < s.end and end > s.start for s in spans)


class RegexSpanDetector:
    def __init__(
        self,
        normalizer: TextNormalizer,
        config: DetectorConfig | None = None,
        ngram_probe: NgramProbe | None = None,
    ) -> None:
        self._normalizer = normalizer
        self._cfg = config or DetectorConfig()
        self._probe = ngram_probe
        self._quoted = [
            (
                re.compile(
                    re.escape(o)
                    + r"([^"
                    + re.escape(o + c)
                    + r"]{"
                    + f"{self._cfg.min_quoted_chars},{self._cfg.max_quoted_chars}"
                    + r"}?)"
                    + re.escape(c)
                ),
                forced,
            )
            for o, c, forced in _QUOTE_PAIRS
        ]
        self._cues = (
            (QuoteKind.QURAN, re.compile(_QURAN_CUE + _CUE_TAIL)),
            (QuoteKind.HADITH, re.compile(_HADITH_CUE + _CUE_TAIL)),
        )

    def detect(self, text: str, *, scan_untagged: bool = True) -> list[Span]:
        spans = self._find_quoted(text)
        spans += self._find_cued(text, spans)
        if scan_untagged and self._probe is not None:
            spans += self._find_untagged(text, spans, self._probe)
        return sorted(spans, key=lambda s: (s.start, s.end))

    def _kind_from_context(self, context: str) -> QuoteKind:
        if re.search(_QURAN_CUE, context):
            return QuoteKind.QURAN
        if re.search(_HADITH_CUE, context):
            return QuoteKind.HADITH
        return QuoteKind.UNKNOWN

    def _find_quoted(self, text: str) -> list[Span]:
        spans: list[Span] = []
        for pattern, forced in self._quoted:
            for m in pattern.finditer(text):
                if _overlaps(spans, m.start(1), m.end(1)):
                    continue
                context = text[max(0, m.start() - self._cfg.context_chars) : m.start()]
                kind = forced or self._kind_from_context(context)
                spans.append(Span(m.start(1), m.end(1), m.group(1), kind, DetectionMethod.QUOTED))
        return spans

    def _find_cued(self, text: str, existing: Sequence[Span]) -> list[Span]:
        taken = list(existing)
        found: list[Span] = []
        for kind, pattern in self._cues:
            for m in pattern.finditer(text):
                start = m.end()
                tail = text[start : start + self._cfg.max_cue_chars]
                stop = _SENTENCE_END.search(tail)
                end = start + (stop.start() if stop else len(tail))
                if end - start < self._cfg.min_cue_chars or _overlaps(taken, start, end):
                    continue
                span = Span(start, end, text[start:end], kind, DetectionMethod.CUE)
                taken.append(span)
                found.append(span)
        return found

    def _find_untagged(self, text: str, existing: Sequence[Span], probe: NgramProbe) -> list[Span]:
        n = self._cfg.untagged_ngram
        tokens = [
            (m.start(), m.end(), self._normalizer.normalize(m.group()))
            for m in re.finditer(r"\S+", text)
        ]
        hit = [False] * len(tokens)
        for i in range(len(tokens) - n + 1):
            words = [t[2] for t in tokens[i : i + n]]
            if all(words) and probe.contains(words):
                hit[i : i + n] = [True] * n
        found: list[Span] = []
        i = 0
        while i < len(tokens):
            if not hit[i]:
                i += 1
                continue
            j = i
            while j + 1 < len(tokens) and hit[j + 1]:
                j += 1
            start, end = tokens[i][0], tokens[j][1]
            if not _overlaps([*existing, *found], start, end):
                found.append(
                    Span(start, end, text[start:end], QuoteKind.QURAN, DetectionMethod.UNTAGGED)
                )
            i = j + 1
        return found
