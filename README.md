# athar-quotes

Deterministic detection and verification of **Qur'an** and **Hadith** quotations in Arabic text.
No LLM involved: every verdict is a lookup against a reference corpus, so it can sit behind an LLM
(RAG, chatbots) as a citation verifier.

| Verdict | Meaning |
|---|---|
| `EXACT` | verbatim after normalisation (diacritics, hamza and letter variants ignored) |
| `NEAR` | close wording; the canonical text and reference are returned |
| `NOT_FOUND` | not in the indexed sources (**not** proof of fabrication) |
| `TOO_SHORT` | too few words to verify safely |

The library verifies **wording only**. It never grades a hadith; any `grade_summary` is passed through
from the source data and must be shown attributed to its grader.

## Install

```bash
pip install -e ".[dev]"        # tests, lint, types
pip install -e ".[hf]"         # QuranLab datasets from Hugging Face
pip install -e ".[api]"        # FastAPI app
```

## Use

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

CLI (JSONL rows: `{"ref": "1:2", "text": "...", "alt_text": "..."}`):

```bash
athar-quotes --quran-jsonl quran.jsonl --hadith-jsonl hadith.jsonl --text "قال تعالى: ﴿...﴾"
athar-quotes --hf --file answer.txt
```

HTTP: `uvicorn` with `athar_quotes.interfaces.api.create_app(service)` exposes `POST /v1/check`.

## Architecture

```
interfaces/      CLI, FastAPI, presenters           (delivery mechanisms)
composition.py   wires adapters (only place that knows concrete classes)
application/     QuoteVerificationService           (use cases)
domain/          models, ports, normalisation, span detection   (pure Python)
infrastructure/  indexed matchers, similarity strategies, window policies, loaders
```

Dependencies point inwards only; `tests/test_architecture.py` enforces it (and that `domain/` has
no third-party imports). Matching is built from small strategies: `SimilarityStrategy`
(char-level for Qur'an, word-level for Hadith), `WindowPolicy` (multi-verse windows vs single
record) and an inverted word index for candidate retrieval.

## How verification works

1. **Detect spans**: quoted text (`﴿﴾ {} «» "" “”`), cue phrases (`قال تعالى`, `قال رسول الله ﷺ`),
   and optional untagged Qur'an scanning (4-word n-gram hits, flagged `possible_untagged_quran`).
2. **Normalise** query and references.
3. **Exact** substring match (also against an alternate text such as Uthmani script); several hits set `ambiguous`.
4. **Fuzzy**: word-vote candidate retrieval, then similarity re-ranking. Thresholds: Qur'an 0.85, Hadith 0.75 (see `config.py`).
5. Non-matches are exposed as `closest_non_match`, never as a `source`.

## Limitations

- Coverage equals the loaded corpus. A hadith outside it is `NOT_FOUND`, not "fabricated".
- Untagged scanning can flag common Qur'anic phrases used in everyday speech; treat as "possible".
- Linear exact scan; benchmark on the full ~35K-hadith corpus before serving at scale.
- Not validated yet on the full QuranLab data; add an evaluation on its `eval`/`verifiable_qa` configs.
- Check the licences of the datasets before redistributing any reference text.

## Development

```bash
ruff check . && mypy src && pytest --cov=athar_quotes
```
