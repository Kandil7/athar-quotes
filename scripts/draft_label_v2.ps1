param(
  [string]$Sheet = "docs/eval/llm_eval_run/labeling_sheet_v2.csv",
  [string]$Out = "docs/eval/llm_eval_run/labeling_sheet_v2_draft_jais.csv",
  [string]$Url = "http://127.0.0.1:8089"
)
$ErrorActionPreference = "Stop"
# DRAFT ONLY - NOT HUMAN LABELS, NOT EVAL RESULTS
uv run python tools/eval/draft_label_jais.py --sheet $Sheet --out $Out --url $Url