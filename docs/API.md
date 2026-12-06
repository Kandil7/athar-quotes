# API

## Entry points

```python
from athar_quotes import build_service, QuoteVerificationService
from athar_quotes.config import Settings
```

## Service

### `build_service(quran=None, hadith=None, settings=None) -> QuoteVerificationService`

Builds a service with indexed Quran/Hadith matchers.

- `quran`: iterable of `ReferenceRecord` (or loader records) for Quran.
- `hadith`: iterable of `ReferenceRecord` for Hadith.
- `settings`: optional `Settings`.

### `QuoteVerificationService.check_text(text, scan_untagged=True) -> list[Verification]`

Detects spans in text and verifies each span.

- `scan_untagged`: when true, uses n-gram probing for untagged Quran-like phrases.

### `QuoteVerificationService.verify_quote(text, kind=None, prefer_refs=None) -> VerificationResult`

Verifies a provided text span.

- `kind`: `QuoteKind.QURAN`, `QuoteKind.HADITH`, or `QuoteKind.UNKNOWN`.

### `QuoteVerificationService.verify_citation(text, claimed_ref, kind=None) -> CitationResult`

Verifies text against a claimed reference.

Accepted claimed refs:
- Quran: `2:255`, `1:1-1:3`
- Hadith specific: `bukhari:1`, `muslim:534`, `bukhari:774.2`
- Hadith collection scope: `bukhari`, `muslim`, `abudawud`, ...

## Models

- `Span`: detected text span (`start`, `end`, `text`, `claimed_kind`, `method`).
- `Verification`: span + source + result (+ note).
- `MatchResult`: `verdict`, `matches`, `ambiguous`.
- `CitationResult`: `status`, `claimed_ref`, `actual_refs`, `shown_refs`, `score`.

## Status/ verdict meanings

### Quote verification (`Verdict`)

- `EXACT`: normalized text matches a loaded reference.
- `NEAR`: close match (review wording).
- `NOT_FOUND`: not confirmed in loaded sources.
- `TOO_SHORT`: too short to verify safely.

### Citation verification (`CitationStatus`)

- `CONFIRMED_EXACT`: matches claimed ref (or equivalent-matn ref) exactly after normalization.
- `CONFIRMED_NEAR`: close match to claimed ref; compare wording.
- `WRONG_REF`: claimed ref not confirmed, but another ref matched.
- `NOT_FOUND`: not confirmed.
- `INVALID_REFERENCE`: invalid/conflicting reference.
- `TOO_SHORT`: too short to verify safely.

## Contract notes

- `NOT_FOUND` is not proof of fabrication.
- Collection-scope `NOT_FOUND` does not return a best-miss score/ref.
- Specific-ref `NOT_FOUND` may include direct compare score for review.
- Quran ranges must be same-surah, ascending, and existing.
- Hadith ranges are not supported.
- Non-Bukhari numbering may differ across schemes; record numbering source.