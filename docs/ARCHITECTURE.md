# Architecture

## Goal

Deterministic verification of Arabic Qur'an/Hadith quotation spans against a loaded reference corpus.

## Layers

```text
interfaces/      CLI, API, presenters
composition.py   wiring (only place that knows concrete classes)
application/     QuoteVerificationService (use cases)
domain/          pure models, normalization, detection, refs, grades
infrastructure/  loaders, indexing, matching, similarity, n-gram probing
```

Dependencies point inward. `tests/test_architecture.py` enforces import boundaries.

## Main flow

1. **Detect** spans in text (`RegexSpanDetector`): quoted, cued, optional untagged Quran n-grams.
2. **Normalize** query/reference text (diacritics/tatweel/letter variants).
3. **Retrieve candidates** via inverted word index.
4. **Score** with similarity strategy (char-level for Quran, weighted word-level for Hadith).
5. **Return** structured verdict/status; keep closest non-match as candidate context, never as a confirmed source.

## Citation verification

`verify_citation` parses/validates the claimed ref, then:
- direct compare against claimed ref(s) when specific;
- collection-scope direct compare when a collection is claimed;
- fallback retrieval for wrong-ref detection;
- deterministic ref ordering (`actual_refs`, `shown_refs`).

## Safety/quality constraints

- No LLM in verification decisions.
- No normalized grade/confidence exposed as hadith verdict.
- No performance claim without human-labeled held-out evaluation.