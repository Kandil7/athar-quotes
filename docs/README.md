# Documentation

## Index

- [`STATUS.md`](STATUS.md) - current project status, what is done, and what is blocked.
- [`API.md`](API.md) - public API, data models, and citation contract.
- [`ARCHITECTURE.md`](ARCHITECTURE.md) - code structure and verification flow.
- [`EVAL.md`](EVAL.md) - evaluation workflow, artifacts, and safety rules.
- [`eval/analysis-plan.md`](eval/analysis-plan.md) - locked analysis plan (pre-labeling).
- [`eval/2026-12-05-verify-citation.md`](eval/2026-12-05-verify-citation.md) - synthetic/contract eval report.
- [`eval/llm_eval_run/README.md`](eval/llm_eval_run/README.md) - local eval artifact rules.

## Key rules

- Do not claim real LLM-output performance without human-labeled held-out evaluation.
- Do not open sealed verifier files before human labeling is complete.
- Do not treat machine draft labels as ground truth.
- Keep large datasets/models under `D:\AI\` (not Git).