# LLM Eval Run Artifacts

This folder contains v2 calibration artifacts (not performance results).

## Files

- `answers_jais37b.jsonl`: Jais 7B local answers (generation input for span detection).
- `labeling_sheet_v2.csv`: blind labeling sheet (90 rows, sha256_16 `34c49ff30c0e7ffb`). Human labels go here (or in the workbook export).
- `labeling_workbook_v2.xlsx`: workbook built from the blind CSV for human labeling.
- `verifier_sealed_v2.jsonl` (local only, gitignored): verifier outputs for scoring. Do not open before human labeling is complete.

Removed from git on purpose: old v1 sheet (`labeling_sheet.csv`), invalid auto-labeled sheet (`labeling_sheet_labeled.csv`), and Jais draft labels (`labeling_sheet_v2_draft_jais.csv`). These are not ground truth and must not be used as eval results.

## Rules

- v2 is calibration only. No performance numbers from v2 are reported as system results.
- Do not open sealed verifier files before labeling is complete.
- Use two labels: `text_label` (text) and `ref_label` (claimed reference).
- After labeling, score once:

```bash
python tools/eval/score_eval.py --labels <labeled.xlsx|csv> --sealed docs/eval/llm_eval_run/verifier_sealed_v2.jsonl
```

- Held-out evaluation must be generated after detector freeze and scored only after human labeling.