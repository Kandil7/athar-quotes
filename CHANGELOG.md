# Changelog

## 0.1.0 (2026-12-05)

- Initial public package.
- Deterministic Quran/Hadith span detection (quoted/cued/untagged).
- `verify_quote` and `verify_citation` with explicit verdict/status contracts.
- Collection-scope citation verification and lossless pruning for weighted matcher.
- Hadith grade lookup (raw source records only; no normalized verdict).
- Eval tooling: blind sheet builder, workbook builder, scorer, draft-label helper.
- Documentation: README, status, analysis plan, eval report, scripts, contributing/security.
- Known limitation: real LLM-output performance is not yet measured (human-labeled held-out eval required).