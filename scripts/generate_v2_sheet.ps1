param(
  [string]$Answers = "docs/eval/llm_eval_run/answers_jais37b.jsonl",
  [string]$Sheet = "docs/eval/llm_eval_run/labeling_sheet_v2.csv",
  [string]$Sealed = "docs/eval/llm_eval_run/verifier_sealed_v2.jsonl",
  [int]$MaxSpans = 150,
  [int]$Seed = 7
)
$ErrorActionPreference = "Stop"
$env:PYTHONPATH = "src"
uv run python tools/eval/make_labeling_sheet.py --answers $Answers --sheet $Sheet --sealed $Sealed --max-spans $MaxSpans --seed $Seed