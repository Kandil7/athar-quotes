# Contributing

Thanks for your interest in improving `athar-quotes`.

## Scope

This project verifies Arabic Qur'an/Hadith quotation wording and citations deterministically. Changes should preserve that contract.

## Development setup

```bash
uv sync
uv run ruff check .
uv run mypy src
uv run pytest -q
```

Or on Windows PowerShell:

```powershell
./scripts/run_checks.ps1
```

## Guidelines

- Keep domain logic pure and dependency-light.
- Do not add LLM-based verdicts to verification.
- Add tests for behavior changes.
- Do not commit large datasets/models/checkpoints; use `D:\AI\`.
- Do not commit sealed verifier files (`verifier_sealed*.jsonl`).
- Do not report real LLM-output performance without human-labeled held-out evaluation.

## Pull requests

- Describe the problem and the contract impact.
- Include test evidence (`ruff`, `mypy`, `pytest`).
- For eval changes, record dataset/model/seed/hash metadata.