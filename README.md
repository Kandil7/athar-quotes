# athar-quotes

Deterministic detection and verification of Qur'an and Hadith quotations in Arabic text.
No LLM is used for verification: every verdict is a lookup/compare against a reference corpus.
The library is intended to sit behind an LLM (RAG, chatbots, answer checkers) as a citation verifier.

## Status (2026-12-05)

- **Code:** detector hardening + `verify_citation` implemented; tests/ruff/mypy passing.
- **Detector freeze tag:** `detector-freeze-2026-12-05` (commit `11c0c1b`).
- **Synthetic/contract eval:** passing (see `docs/eval/2026-12-05-verify-citation.md`).
- **Real LLM-output measurement:** **not complete**. v2 is calibration only; human labeling is required before any performance claim.
- **Blocked on human input:** blind human labeling of v2/held-out sheets, specialist review for uncertain hadith/matn-vs-riwaya, and final held-out scoring.

## What it does

| Verdict | Meaning |
|---|---|
| `EXACT` | Verbatim after normalization (diacritics/tatweel/letter variants ignored) |
| `NEAR` | Close wording; canonical text and reference are returned |
| `NOT_FOUND` | Not confirmed in the indexed sources (**not** proof of fabrication) |
| `TOO_SHORT` | Too few normalized words to verify safely |

The library verifies **wording/citation only**. It never grades a hadith. Grade data is lookup-only when present.

## Install

```bash
pip install -e ".[dev]"        # tests, lint, types
pip install -e ".[hf]"         # QuranLab datasets from Hugging Face
pip install -e ".[api]"        # FastAPI app
```

Python 3.10+. Package name: `athar-quotes`.

## Quick use

```python
from athar_quotes import build_service
from athar_quotes.infrastructure.loaders.huggingface import (
    HuggingFaceHadithSource,
    HuggingFaceQuranSource,
)

service = build_service(
    quran=HuggingFaceQuranSource().load(),
    hadith=HuggingFaceHadithSource().load(),
)

for item in service.check_text("قال تعالى: ﴿الحمد لله رب العالمين﴾"):
    print(item.source, item.verdict, [m.ref for m in item.result.matches])
```

## API surface

- `service.check_text(text, scan_untagged=True) -> list[VerificationItem]`  
  Detects spans and verifies them. `scan_untagged` uses n-gram probing for untagged Quran-like phrases (treat as possible/ambiguous).
- `service.verify_quote(text, kind=None, prefer_refs=None) -> VerificationResult`  
  Verifies a provided span. `kind` is `QuoteKind.QURAN|HADITH|UNKNOWN`.
- `service.verify_citation(text, claimed_ref, kind=None) -> CitationVerification`  
  Verifies a span against a claimed reference (Quran ref, hadith ref, or hadith collection scope).

## `verify_citation` contract

- **Specific ref** (`bukhari:1`, `2:255`): `CONFIRMED_EXACT/CONFIRMED_NEAR` means the text matches the claimed ref (or an equivalent-matn ref in the same/related record set). `WRONG_REF` means the claimed ref did not confirm but normal retrieval found a hit elsewhere. `NOT_FOUND` means not confirmed; for a specific ref the direct compare score is kept for review.
- **Collection scope** (`bukhari`, `muslim`, etc.): confirms only when a record in that collection reaches threshold. `NOT_FOUND` means not confirmed in that collection and no fallback hit; no best-miss score is returned because there is no single claimed record.
- **Reference parsing:** infers kind from ref shape; conflicting explicit kind => `INVALID_REFERENCE`; Quran range must be same-surah/ascending/existing; hadith ranges are not supported; hadith numbers may contain `.`.
- **UX rule:** `CONFIRMED_NEAR` means “close match to cited text; compare wording”, not a verified quotation. Only `CONFIRMED_EXACT` is a verified quotation.

## Detector

Span detection (`src/athar_quotes/domain/detection.py`) uses:
- Quoted spans (`﴿﴾`, `{}`, `«»`, `""`, `“”`, `"`) with cue-based kind inference.
- Cue phrases (Quran: قال الله/تعالى..., في القرآن..., الآية; Hadith: قال/روى/ذكر رسول الله/النبي..., أن النبي قال..., عن النبي..., أخرجه <collection>...).
- Optional untagged Quran n-gram probing.

Hardening (detector-freeze-2026-12-05): rejects newline/markdown quote captures, quote-mispairing prose (quote chars/colon tail), short/noise spans (<3 normalized words; 3-word only when cued/bracketed), and reference-header cue tails.

Known tradeoff: quranlab Quran has 600 verses with <=3 normalized words; uncued 3-word/short verses can be missed (precision over noisy recall).

## Architecture

```
interfaces/      CLI, FastAPI, presenters           (delivery)
composition.py   wires adapters (only place that knows concrete classes)
application/     QuoteVerificationService           (use cases)
domain/          models, ports, normalization, span detection, refs/grades (pure Python)
infrastructure/  indexed matchers, similarity strategies, loaders
tools/eval/      labeling workbook builder + scorer (evaluation only)
```

Dependencies point inwards only; `tests/test_architecture.py` enforces it and that `domain/` has no third-party imports.

## Verification pipeline

1. Detect spans (quoted/cued/optional untagged).
2. Normalize query and references.
3. Exact/substring/variant match (also alternate text such as Uthmani).
4. Fuzzy: word-vote candidate retrieval, then similarity re-ranking.
5. Return verdict + matches; non-matches are closest candidates only, never a source.

Defaults (see `config.py`): Quran near 0.85, Hadith near 0.75, hadith min words 4, candidate limit 20, DF cap 0.03.

## Evaluation

### Synthetic / contract gates (measured)

See `docs/eval/2026-12-05-verify-citation.md`. Summary:
- Retrieval (synthetic): seed7 0.983, seed11 0.986, seed13 0.988.
- `verify_citation` gates (n=500/gate, seeds 7/11/13): splice 1477/1500, one_word_changed 1456/1500 (weakest seed7 476/500), fragment exact 1500/1500, wrong-ref 1496/1500.
- Collection-scope pruning: 0 equivalence diffs on confirmed cases; latency improved (e.g. Bukhari p50 542.9ms full -> 20.7ms pruned, n=20).
- Control-gate redesign is required for spliced collection-scope controls (third-record only; post-hoc).

These are contract/synthetic measurements, not real LLM-output performance.

### Real LLM-output eval (protocol)

- Analysis plan: `docs/eval/analysis-plan.md` (locked before labeling).
- v2 is calibration only; held-out set is the only reportable evaluation.
- Human blind labeling required (text_label + ref_label). Do not open sealed verifier file before labeling.
- Scoring: `python tools/eval/score_eval.py --labels <labeled.xlsx|csv> --sealed <sealed.jsonl>`
- Workbook builder: `python tools/eval/make_labeling_workbook.py --sheet <blind.csv> --out <workbook.xlsx>`
- Draft-only machine assist (NOT ground truth): `python tools/eval/draft_label_jais.py --sheet <blind.csv> --out <draft.csv> --url http://127.0.0.1:8089`

Current v2 blind artifact (calibration set): `docs/eval/llm_eval_run/labeling_sheet_v2.csv` (90 rows, sha256_16 `34c49ff30c0e7ffb`), workbook `labeling_workbook_v2.xlsx`. Sealed verifier outputs are intentionally not committed.

## Grades

`lookup_grade` returns `RECORDED` / `NO_GRADE_RECORDED` with raw grader opinions/source. It never exposes `normalized_grade`/`grade_confidence` as a verdict.

Coverage is limited by source data: ahmad/darimi have no grade rows; bukhari/muslim/nawawi/dehlawi/qudsi are ungraded/raw-empty in the current quranlab graph.

## Limitations / not supported

- Coverage equals the loaded corpus. `NOT_FOUND` is not “fabricated”.
- Real LLM-output performance is not measured yet (human labeling blocked).
- Wrong-collection trap 32-row “mislabel” claim is unresolved (matn-vs-riwaya not confirmed).
- Hadith numbering can differ from dataset keys (e.g. Muslim `hadith_number` vs `in_book_number`); citation checks should record numbering source.
- Untagged scanning can flag common phrases; treat as possible.
- Detector drops quoted spans containing quote chars inside (known recall loss for embedded quotes).
- Results measured on Jais 7B local run are not generalizable to other models.

## Development

```bash
ruff check .
mypy src
pytest -q
```

## Data / storage

Large datasets/models stay under `D:\AI\` (not in Git). Do not commit sealed verifier files before labeling is complete (`.gitignore` ignores `verifier_sealed*.jsonl`).
