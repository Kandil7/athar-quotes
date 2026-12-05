param(
  [string]$Sheet = "docs/eval/llm_eval_run/labeling_sheet_v2.csv",
  [string]$Out = "docs/eval/llm_eval_run/labeling_workbook_v2.xlsx"
)
$ErrorActionPreference = "Stop"
uv run --with openpyxl python tools/eval/make_labeling_workbook.py --sheet $Sheet --out $Out