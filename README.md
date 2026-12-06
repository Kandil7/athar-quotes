# athar-quotes

[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![License](https://img.shields.io/badge/license-MIT-2ea44f)](LICENSE)
[![CI](https://github.com/Kandil7/athar-quotes/actions/workflows/ci.yml/badge.svg)](https://github.com/Kandil7/athar-quotes/actions/workflows/ci.yml)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230?logo=ruff&logoColor=white)](#development)
[![Type%20checked](https://img.shields.io/badge/types-mypy-2A6DB2)](#development)
[![Status](https://img.shields.io/badge/eval-synthetic%20gates%20measured-blue)](docs/eval/2026-12-05-verify-citation.md)
[![Code Graph](https://img.shields.io/badge/code_graph-codebase--intelligence-6f42c1)](docs/CODEBASE-INTELLIGENCE.md)

> Deterministic verification for Qur'an and Hadith quotations in Arabic text.

`athar-quotes` detects quoted religious spans in free text and verifies them against a reference corpus. It is built to sit behind an LLM (RAG, chatbot, answer checker) as a citation guardrail. Verification is deterministic: no LLM decides the verdict.

> **Measurement note:** no real LLM-output performance claim yet. Current numbers are synthetic/contract gates only; human-labeled held-out evaluation is still required.

## 🧭 Quick links

- [📌 Status](#-status)
- [🚀 Quick start](#-quick-start)
- [🧩 API](#-api)
- [📜 Citation contract](#-verify_citation-contract)
- [🔎 Detector behavior](#-detector-behavior)
- [📊 Evaluation workflow](#-evaluation-workflow)
- [🛠️ Scripts and tools](#-scripts-and-tools)
- [🗂️ Project layout](#-project-layout)
- [⚠️ Limitations](#-limitations)
- [📚 Data sources and licenses](#-data-sources-and-licenses)
- [🔒 Data and safety](#-data-and-safety)
- [🧪 Development](#-development)

## 📌 Status

| Area | State |
|---|---|
| Core verification | Implemented (`check_text`, `verify_quote`, `verify_citation`) |
| Detector | Hardened; frozen at tag `detector-freeze-2026-12-05` (`11c0c1b`) |
| Tests/lint/types | `pytest` 112 passed, `ruff` clean, `mypy` clean |
| Synthetic/contract eval | Measured and documented |
| Real LLM-output performance | **Not measured** (human labeling required) |

**Blocked on human action:** blind labeling of v2/held-out sheets, specialist review for uncertain hadith/matn-vs-riwaya, and one-time held-out scoring.

## ✒️ What you get

| Verdict | Meaning | How to present it |
|---|---|---|
| `EXACT` | Normalized text matches the loaded reference | Show as exact text match in loaded reference (not a ruling/authenticity claim) |
| `NEAR` | Close wording match | Show as “close match; compare wording” |
| `NOT_FOUND` | Not confirmed in indexed sources | Not proof of fabrication |
| `TOO_SHORT` | Too little text to verify safely | Ask for more context / do not confirm |

The library verifies wording and citation. It does **not** grade hadith authenticity.

## 🚀 Quick start

### 📦 Install

```bash
pip install -e ".[dev]"        # tests, lint, types
pip install -e ".[hf]"         # Hugging Face dataset loaders
pip install -e ".[api]"        # FastAPI app
```

Requirements: Python 3.10+.

### ▶️ Verify text

```python
from athar_quotes import build_service
from athar_quotes.infrastructure.loaders.huggingface import (
    HuggingFaceHadithSource,
    HuggingFaceQuranSource,
)

service = build_service(
    quran=HuggingFaceQuranSource().load(),
    hadith=HuggingFaceHadithSource().load(),
)

items = service.check_text("قال تعالى: ﴿الحمد لله رب العالمين﴾")
for item in items:
    print(item.source, item.verdict, [m.ref for m in item.result.matches])
```

## 🧩 API

### `check_text(text, scan_untagged=True)`

Detects spans in free text and verifies each span.

- `scan_untagged=True`: also probes for untagged Quran-like phrases (treat as possible).
- Returns: `list[Verification]`.

### `verify_quote(text, kind=None, prefer_refs=None)`

Verifies a provided span directly.

- `kind`: `QuoteKind.QURAN`, `QuoteKind.HADITH`, or `QuoteKind.UNKNOWN`.
- Useful when your app already knows the span.

### `verify_citation(text, claimed_ref, kind=None)`

Verifies text against a claimed reference.

- Quran refs: `2:255`, `1:1-1:3`
- Hadith refs: `bukhari:1` (collection:number)
- Collection scope: `bukhari`, `muslim`, `abudawud`, ...

## 📜 `verify_citation` contract

| Input | Confirmed result | Not confirmed result | Notes |
|---|---|---|---|
| Specific ref (`bukhari:1`, `2:255`) | `CONFIRMED_EXACT` / `CONFIRMED_NEAR` when text matches claimed ref (or equivalent-matn ref) | `WRONG_REF` if another ref matches; `NOT_FOUND` if no confirmation | For specific-ref `NOT_FOUND`, direct compare score is kept for review |
| Collection scope (`bukhari`) | Confirmed only when a record in that collection reaches threshold | `NOT_FOUND` when no collection record confirms and no fallback hit | No best-miss score/ref is returned for collection-scope `NOT_FOUND` |

Rules:
- Kind is inferred from ref shape; conflicting explicit kind => `INVALID_REFERENCE`.
- Quran range must be same-surah, ascending, and existing.
- Hadith ranges are not supported.
- Hadith numbers may contain `.` (e.g. `bukhari:774.2`).
- Non-Bukhari numbering: dataset keys may follow a specific numbering scheme (e.g. Sunnah.com global `hadith_number`), which can differ from common printed numbering. Prefer collection-scope claims when numbering is unresolved.
- `CONFIRMED_NEAR` is a close match, not a verified quotation.

## 🔎 Detector behavior

Detection is rule-based (`src/athar_quotes/domain/detection.py`):

- **Quoted spans:** `﴿﴾`, `{}`, `«»`, `""`, `“”`, `"`.
- **Quran cues:** `قال الله/تعالى...`, `في القرآن...`, `الآية...`
- **Hadith cues:** `قال/روى/ذكر رسول الله/النبي...`, `أن النبي ... قال...`, `عن النبي...`, `أخرجه <collection>...`
- **Untagged scan:** optional n-gram probe for Quran-like phrases.

Hardening (frozen):
- Drops newline/markdown quote captures.
- Drops quote-mispairing prose (embedded quote chars / colon-intro tails).
- Drops <3 normalized-word noise; keeps 3-word spans only when cued/bracketed.
- Drops reference-header cue tails (e.g. “في سورة ...”).

Tradeoff: quranlab Quran contains 600 verses with <=3 normalized words; uncued short verses can be missed by design.

## 📊 Evaluation workflow

### Measured (synthetic/contract)

See `docs/eval/2026-12-05-verify-citation.md`.

- Retrieval: seed7 0.983, seed11 0.986, seed13 0.988.
- Citation gates (n=500/gate, seeds 7/11/13): splice 1477/1500, one_word_changed 1456/1500 (weakest seed7 476/500), fragment exact 1500/1500, wrong-ref 1496/1500.
- Collection-scope pruning: 0 equivalence diffs on confirmed cases; large latency improvement.

Some splice/control gate definitions were adjusted post-hoc after inspection (see eval report). These are synthetic/contract checks, not real LLM-output performance.

### Real LLM-output eval (human-labeled)

Protocol is locked in `docs/eval/analysis-plan.md`.

1. Generate blind sheet + sealed verifier JSONL.
2. Human labels blind sheet (`text_label` + `ref_label`).
3. Do not open sealed verifier file before labeling.
4. Score once after labeling.

```powershell
./scripts/generate_v2_sheet.ps1
./scripts/build_workbook.ps1
# human labeling happens here
./scripts/score_labels.ps1 -Labels <labeled.xlsx|csv> -Sealed docs/eval/llm_eval_run/verifier_sealed_v2.jsonl
```

Current calibration artifact:
- `docs/eval/llm_eval_run/labeling_sheet_v2.csv` (90 rows, sha256_16 `34c49ff30c0e7ffb`)
- `docs/eval/llm_eval_run/labeling_workbook_v2.xlsx`
- Sealed verifier files are local-only (`.gitignore` ignores `verifier_sealed*.jsonl`)

Draft assist (optional, not ground truth):

```powershell
./scripts/start_jais_server.ps1
./scripts/draft_label_v2.ps1
./scripts/stop_jais_server.ps1
```

## 🛠️ Scripts and tools

See [`scripts/README.md`](scripts/README.md) for full command details.

| Path | Purpose |
|---|---|
| `scripts/run_checks.ps1` | Run ruff, mypy, pytest |
| `scripts/start_jais_server.ps1` / `stop_jais_server.ps1` | Local Jais llama-server lifecycle |
| `scripts/generate_v2_sheet.ps1` | Build blind + sealed eval artifacts |
| `scripts/build_workbook.ps1` | Build human-labeling workbook |
| `scripts/draft_label_v2.ps1` | Machine draft labels (aid only) |
| `scripts/score_labels.ps1` | Score labeled sheet after human labeling |
| `tools/eval/make_labeling_sheet.py` | Span sheet generator |
| `tools/eval/ref_extraction.py` | Claimed-ref heuristic extractor |
| `tools/eval/make_labeling_workbook.py` | Workbook builder |
| `tools/eval/score_eval.py` | Metrics scorer (Wilson, 95% guard) |
| `tools/eval/draft_label_jais.py` | Jais draft-label helper |

## 🗂️ Project layout

```text
src/athar_quotes/
  application/      use cases (verification service)
  domain/           pure models/normalization/detection/refs/grades
  infrastructure/   loaders, matching, n-gram probing
  interfaces/       CLI, API, presenters
  composition.py    wiring

tools/eval/         eval scripts (sheet/workbook/scoring/draft)
scripts/            PowerShell wrappers and runbook
docs/
  STATUS.md
  eval/analysis-plan.md
  eval/2026-12-05-verify-citation.md
  eval/llm_eval_run/README.md
tests/              unit + integration + architecture tests
```

## ⚠️ Limitations

- `NOT_FOUND` means not confirmed in the loaded corpus, not “fabricated”.
- Real LLM-output performance is not measured yet.
- A small wrong-collection-trap review (32 rows flagged as near-matches in collection scope) is unresolved; it needs specialist matn-vs-riwaya confirmation and is documented in `docs/eval/2026-12-05-verify-citation.md`.
- Hadith numbering can differ from dataset keys (example: Muslim `hadith_number` vs `in_book_number`); record numbering source.
- Untagged Quran scan can flag common phrases.
- Quoted spans containing quote chars inside are rejected (known recall loss).
- Grade lookup coverage is limited by source data; never expose normalized grade/confidence as a verdict.

## 🧪 Development

```powershell
./scripts/run_checks.ps1
```

Or directly:

```bash
uv run ruff check .
uv run mypy src
uv run pytest -q
```

## 📚 Data sources and licenses

The library code is MIT-licensed. Reference texts are **not** bundled in this repo.

When you load data via Hugging Face loaders (`HuggingFaceQuranSource`, `HuggingFaceHadithSource`), you are responsible for reviewing and complying with the upstream dataset/source licenses and terms before redistribution or commercial use.

Current eval/docs reference QuranLab datasets used in this workspace:
- `quranlab/quran`
- `quranlab/hadith`
- `quranlab/islamic-corpus-graph`

Check the dataset cards/licenses on Hugging Face for the exact terms and attribution requirements.

## 🔒 Data and safety

- Large datasets/models/checkpoints belong in `D:\AI\` (not Git).
- Sealed verifier outputs are gitignored (`verifier_sealed*.jsonl`).
- Draft machine labels are not human labels and must not be reported as results.
- Do not claim eval performance without human-labeled evidence.