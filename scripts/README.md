# Scripts

Operational scripts for the athar-quotes project (Windows/PowerShell). Run from repo root:

```powershell
cd D:\AI\Projects\athar-quotes
```

## Prerequisites

- Python env managed by `uv` (`uv sync` / `uv run ...`).
- Dev deps for checks: `uv run ruff ...`, `uv run mypy ...`, `uv run pytest ...`.
- HF datasets cached locally under `D:\AI\Datasets\HuggingFace` (see storage policy).
- Local Jais GGUF model: `D:\AI\Models\gguf\jais-3-7b\Jais-3-7B-Q6_K.gguf`.
- llama-server binary: `D:\AI\tools\llama-bin\llama-server.exe`.
- `openpyxl` is needed for workbook building (`uv run --with openpyxl ...` handles it).

## Development

### `run_checks.ps1`

Runs the standard verification suite.

```powershell
./scripts/run_checks.ps1
```

Equivalent commands:

```powershell
uv run ruff check .
uv run mypy src
uv run pytest -q
```

## Local Jais (llama-server)

### `start_jais_server.ps1`

Starts local Jais 7B on `http://127.0.0.1:8089` (hidden window).

```powershell
./scripts/start_jais_server.ps1
# optional:
./scripts/start_jais_server.ps1 -Port 8089 -Model D:\AI\Models\gguf\jais-3-7b\Jais-3-7B-Q6_K.gguf
```

### `stop_jais_server.ps1`

Stops `llama-server` processes.

```powershell
./scripts/stop_jais_server.ps1
```

## Evaluation workflow

All eval scripts are in `tools/eval/` (Python) with PowerShell wrappers in `scripts/`.

### 1) Generate blind sheet + sealed verifier JSONL

Script: `tools/eval/make_labeling_sheet.py` (requires `ref_extraction.py` in same folder).

```powershell
./scripts/generate_v2_sheet.ps1
# optional:
./scripts/generate_v2_sheet.ps1 -Answers docs/eval/llm_eval_run/answers_jais37b.jsonl -Sheet docs/eval/llm_eval_run/labeling_sheet_v2.csv -Sealed docs/eval/llm_eval_run/verifier_sealed_v2.jsonl -MaxSpans 150 -Seed 7
```

Outputs:
- blind CSV (for human labeling) - does not include candidate verifier refs/status columns.
- sealed JSONL (verifier verdicts + candidate refs) - **do not open before human labeling is complete**.

### 2) Build human labeling workbook

Script: `tools/eval/make_labeling_workbook.py`.

```powershell
./scripts/build_workbook.ps1
# optional:
./scripts/build_workbook.ps1 -Sheet docs/eval/llm_eval_run/labeling_sheet_v2.csv -Out docs/eval/llm_eval_run/labeling_workbook_v2.xlsx
```

Workbook columns include `text_label` and `ref_label` (separate decisions) and auto-aid columns (candidate ref/link/flags). Auto columns are not truth.

### 3) Machine draft labels (optional aid, NOT human labels)

Script: `tools/eval/draft_label_jais.py`.

```powershell
./scripts/start_jais_server.ps1
./scripts/draft_label_v2.ps1
./scripts/stop_jais_server.ps1
```

Important:
- Draft labels are machine suggestions only.
- Not ground truth, not eval results.
- Human reviewers must verify against trusted references and keep `UNSURE` where needed.

### 4) Score after human labeling

Script: `tools/eval/score_eval.py`.

```powershell
./scripts/score_labels.ps1 -Labels <labeled.xlsx|csv> -Sealed docs/eval/llm_eval_run/verifier_sealed_v2.jsonl
```

Safety/behavior:
- Refuses to score unless >=95% rows have `text_label`.
- Exits on row-id mismatch (sheet/sealed version mismatch).
- Reports text and citation metrics separately with Wilson intervals.
- Row-level intervals are optimistic (rows clustered by prompt).

## Python scripts (tools/eval)

- `tools/eval/make_labeling_sheet.py` - detect spans from answers JSONL, write blind CSV + sealed JSONL.
- `tools/eval/ref_extraction.py` - heuristic claimed-reference extractor used by sheet generation (aid only).
- `tools/eval/make_labeling_workbook.py` - build xlsx workbook from blind CSV.
- `tools/eval/score_eval.py` - compute metrics from labeled file + sealed JSONL (after labeling only).
- `tools/eval/draft_label_jais.py` - local Jais draft label assist via llama-server `/completion` (draft only).

## Eval safety rules

- Do not open `verifier_sealed*.jsonl` before human labeling is complete.
- Do not treat v2 as performance results (v2 is calibration only).
- Do not treat Jais draft labels as human labels.
- Record sheet/sealed/workbook hashes and detector commit/tag for every eval run.