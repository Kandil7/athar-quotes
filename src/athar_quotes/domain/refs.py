"""Reference parsing for citation verification (pure, no I/O)."""

from __future__ import annotations

from dataclasses import dataclass

from athar_quotes.domain.models import QuoteKind


@dataclass(frozen=True, slots=True)
class ParsedRef:
    kind: QuoteKind
    raw: str
    ref: str | None = None
    collection: str | None = None
    is_collection_scope: bool = False
    start_ref: str | None = None
    end_ref: str | None = None

    @property
    def is_range(self) -> bool:
        return self.start_ref is not None and self.end_ref is not None


def _parse_int(token: str) -> int | None:
    if token.isdigit():
        return int(token)
    return None


def parse_claimed_ref(
    claimed_ref: str,
    *,
    quran_bounds: dict[int, int],
    hadith_keys: set[str],
    hadith_collections: set[str],
) -> ParsedRef | None:
    """Parse a claimed reference. Returns None when the shape or target is invalid.

    Accepted shapes:
    - Quran single: ``surah:ayah`` (both ints, within loaded bounds)
    - Quran range:  ``surah:ayah-surah:ayah`` (same surah, ascending, both exist)
    - Hadith single: ``collection:number`` (collection known, key exists; number may contain '.')
    - Collection scope: ``collection`` (known hadith collection name only)
    """
    raw = claimed_ref.strip()
    if not raw:
        return None

    # Collection scope (letters/underscores only, no colon).
    if ":" not in raw:
        if raw in hadith_collections:
            return ParsedRef(QuoteKind.HADITH, raw, collection=raw, is_collection_scope=True)
        return None

    # Quran range: s:a-s:b
    if raw.count(":") == 2 and raw.count("-") == 1:
        left, right = raw.split("-", 1)
        start = _parse_quran_point(left, quran_bounds)
        end = _parse_quran_point(right, quran_bounds)
        if start is None or end is None:
            return None
        s1, a1 = start
        s2, a2 = end
        if s1 != s2 or a1 > a2:
            return None
        # all ayahs in range must exist (bounds already guarantee max, but be explicit)
        max_ayah = quran_bounds.get(s1)
        if max_ayah is None or a2 > max_ayah:
            return None
        start_ref = f"{s1}:{a1}"
        end_ref = f"{s2}:{a2}"
        canonical = start_ref if start_ref == end_ref else f"{start_ref}-{end_ref}"
        return ParsedRef(
            QuoteKind.QURAN,
            raw,
            ref=canonical,
            collection=str(s1),
            start_ref=start_ref,
            end_ref=end_ref,
        )

    if raw.count(":") != 1:
        return None

    left, right = raw.split(":", 1)
    if not left or not right:
        return None

    # Quran single: both ints
    surah = _parse_int(left)
    ayah = _parse_int(right)
    if surah is not None and ayah is not None:
        max_ayah = quran_bounds.get(surah)
        if max_ayah is None or ayah < 1 or ayah > max_ayah:
            return None
        ref = f"{surah}:{ayah}"
        return ParsedRef(QuoteKind.QURAN, raw, ref=ref, collection=str(surah))

    # Hadith single: known collection + numeric-ish token (digits or digits.digits...)
    if left in hadith_collections and _is_hadith_number(right):
        if raw not in hadith_keys:
            return None
        return ParsedRef(QuoteKind.HADITH, raw, ref=raw, collection=left)

    return None


def _parse_quran_point(token: str, quran_bounds: dict[int, int]) -> tuple[int, int] | None:
    if token.count(":") != 1:
        return None
    left, right = token.split(":", 1)
    surah = _parse_int(left)
    ayah = _parse_int(right)
    if surah is None or ayah is None:
        return None
    max_ayah = quran_bounds.get(surah)
    if max_ayah is None or ayah < 1 or ayah > max_ayah:
        return None
    return surah, ayah


def _is_hadith_number(token: str) -> bool:
    # allows "1", "774.2", "1390.3" but not "", ".", "1.", ".2", "1..2"
    if not token or token.startswith(".") or token.endswith("."):
        return False
    parts = token.split(".")
    return all(part.isdigit() for part in parts) and len(parts) <= 2
