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
    r"(?:(?:قال|يقول|روى|ذكر)\s+(?:رسول\s+الله|النبي)(?:\s*(?:ﷺ|صلى\s+الله\s+عليه\s+و?سلم))?"
    r"|(?:أن\s+)?(?:رسول\s+الله|النبي)(?:\s*(?:ﷺ|صلى\s+الله\s+عليه\s+و?سلم))?\s+(?:قال|يقول|روى|ذكر)"
    r"|(?:قال|يقول)\s+(?:ﷺ|صلى\s+الله\s+عليه\s+و?سلم)"
    r"|(?:ﷺ|صلى\s+الله\s+عليه\s+و?سلم)\s+(?:قال|يقول)"
    r"|عن\s+(?:رسول\s+الله|النبي)(?:\s*ﷺ)?|في\s+الحديث|الحديث\s+الشريف|حديث\s+شريف"
    r"|أخرج(?:ه)?\s+(?:البخاري|مسلم|الترمذي|أبو داود|النسائي|ابن ماجه|أحمد|مالك|الدارمي))"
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
            (_quoted_pattern(o, c, self._cfg.min_quoted_chars, self._cfg.max_quoted_chars), forced)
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
                body = m.group(1)
                # reject prose/noise captures (unbalanced quotes, markdown, short tokens)
                if "\n" in body or "**" in body:
                    continue
                # straight-quote mispairing can capture prose between two quoted tokens
                if body.rstrip().endswith((":", "：")):
                    continue
                if '"' in body or "“" in body or "”" in body:
                    continue
                norm_words = self._normalizer.normalize(body).split()
                context = text[max(0, m.start() - self._cfg.context_chars) : m.start()]
                kind = forced or self._kind_from_context(context)
                # <=2 words are almost always prose tokens; 3 words are borderline.
                # Keep 3-word spans only when strongly cued/bracketed or Quran-forced.
                if len(norm_words) < 3:
                    continue
                if len(norm_words) == 3 and forced is None and kind is QuoteKind.UNKNOWN:
                    continue
                spans.append(Span(m.start(1), m.end(1), body, kind, DetectionMethod.QUOTED))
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
                body = text[start:end].strip()
                if end - start < self._cfg.min_cue_chars or _overlaps(taken, start, end):
                    continue
                if "\n" in body or "**" in body:
                    continue
                norm_words = self._normalizer.normalize(body).split()
                if len(norm_words) < 4:
                    continue
                # skip intro tails that end with a colon (the quote comes after)
                if body.endswith(":") or body.endswith("："):
                    continue
                # skip reference-only intro/header like "في سورة الأعراف:" / "سورة البقرة الآية 255"
                if re.fullmatch(r"[\s:،\-\d\(\)\[\]]*(?:سورة\s+\S+)?[\s:،\-\d\(\)\[\]]*", body):
                    continue
                ref_header = bool(re.search(r"\b(?:سورة|الآية|الاية|آية|رقم|حديث\s+رقم)\b", body))
                has_brackets = bool(re.search(r"[\uFD3F\uFD3E\{\}«»]", body))
                ref_like = (
                    re.search(r"^\s*(?:في\s+)?(?:سورة|الآية|الاية|آية|رقم)\b", body)
                    or re.search(r"\bالآية\s*\(?\d", body)
                    or body.rstrip().endswith(":")
                )
                if ref_header and len(norm_words) <= 10 and not has_brackets and ref_like:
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
