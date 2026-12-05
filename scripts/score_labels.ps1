param(
  [Parameter(Mandatory=$true)][string]$Labels,
  [string]$Sealed = "docs/eval/llm_eval_run/verifier_sealed_v2.jsonl"
)
$ErrorActionPreference = "Stop"
# Run only after human labeling is complete.
uv run python tools/eval/score_eval.py --labels $Labels --sealed $Sealed