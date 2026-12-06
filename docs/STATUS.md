# Project Status

Last updated: 2026-12-05 (local workspace)

## Completed

- Core library: detection, normalization, indexing/matching, `verify_quote`, `verify_citation`, grade lookup.
- Detector hardening and regression tests (commit `11c0c1b`, tag `detector-freeze-2026-12-05`).
- Eval tooling: workbook builder, scorer (Wilson + 95% guard), draft Jais label assist (draft only), analysis plan.
- Synthetic/contract evaluation documented in `docs/eval/2026-12-05-verify-citation.md`.
- v2 blind calibration artifacts generated (90 rows) from Jais 7B answers.

## Current artifacts

- Blind sheet: `docs/eval/llm_eval_run/labeling_sheet_v2.csv` (90 rows, sha256_16 `34c49ff30c0e7ffb`)
- Workbook: `docs/eval/llm_eval_run/labeling_workbook_v2.xlsx` (built from that CSV)
- Answers: `docs/eval/llm_eval_run/answers_jais37b.jsonl`
- Draft machine labels (NOT human): `docs/eval/llm_eval_run/labeling_sheet_v2_draft_jais.csv` (Jais-generated; unreviewed; do not use as ground truth)
- Sealed verifier outputs: local only, ignored by git (`verifier_sealed*.jsonl`)

## Blocked (requires human action)

1. Human blind labeling of v2 workbook (text_label + ref_label), 30-row dual-label agreement.
2. Specialist review for uncertain hadith/matn-vs-riwaya rows.
3. Held-out question set generation/selection, answer generation, blind sheet generation, human labeling.
4. Run `tools/eval/score_eval.py` once after held-out labeling is complete.

## Not claimed

- No real LLM-output performance claim.
- No claim that wrong-collection trap rows are mislabeled.
- No full hadith grade coverage claim.

## Verification commands

```bash
ruff check .
mypy src
pytest -q
```

## Docs

- [Docs index](README.md)
- [API](API.md)
- [Architecture](ARCHITECTURE.md)
- [Evaluation](EVAL.md)
