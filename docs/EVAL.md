# Evaluation

## Principle

Real LLM-output performance is only reportable after human-labeled held-out evaluation.

## Artifacts

- Blind sheet: human-labeling input (no sealed verdicts).
- Sealed verifier JSONL: model/verifier outputs for scoring only after labeling.
- Workbook: labeling UI (`text_label` + `ref_label`).

Current calibration artifact:
- `docs/eval/llm_eval_run/labeling_sheet_v2.csv` (90 rows, sha256_16 `34c49ff30c0e7ffb`)
- `docs/eval/llm_eval_run/labeling_workbook_v2.xlsx`

## Workflow

1. Freeze detector and record commit/tag/hash.
2. Generate blind sheet + sealed JSONL.
3. Human-label blind sheet (30-row dual-label sample recommended).
4. Keep sealed file closed during labeling.
5. Score once after labeling.

Commands:

```powershell
./scripts/generate_v2_sheet.ps1
./scripts/build_workbook.ps1
./scripts/score_labels.ps1 -Labels <labeled.xlsx|csv> -Sealed docs/eval/llm_eval_run/verifier_sealed_v2.jsonl
```

## Draft assist (optional)

`tools/eval/draft_label_jais.py` can generate machine draft labels. Drafts are not ground truth and must not be used as held-out labels.

## Safety rules

- No sealed-file access during labeling.
- No v2 performance claims (v2 is calibration only).
- No threshold tuning after seeing held-out results.
- Record model, dataset, hashes, seeds, and commit/tag.