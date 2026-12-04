"""Turns rows of quranlab/islamic-corpus-graph (config `eval`) into verifier test cases.

Only categories that exercise *quotation verification* are used:
  exact_quote_check -> the required Qur'an quote must be EXACT and cite an allowed verse
  source_holdout    -> a hadith text must be EXACT and resolve to the allowed hadith key
LLM-behaviour categories (wrong_context_abstention, fake_hadith_reference, ...) are skipped and
counted, because they grade a model's answer rather than a quotation lookup.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any

from athar_quotes.domain.errors import ReferenceDataError
from athar_quotes.domain.evaluation import EvalCase
from athar_quotes.domain.models import QuoteKind, Verdict


def case_from_row(row: Mapping[str, Any]) -> EvalCase | None:
    category = row.get("category")
    behaviour = _as_obj(row.get("expected_behavior"))
    refs = frozenset(str(key) for key in behaviour.get("allowed_keys") or [])
    if not refs:
        return None
    kind = _kind_for(row, refs)
    if category == "exact_quote_check" and behaviour.get("required_quote"):
        return EvalCase(
            str(row["eval_id"]),
            "graph/exact_quote_check",
            str(behaviour["required_quote"]),
            kind,
            Verdict.EXACT,
            refs,
        )
    if category == "source_holdout":
        context = _as_obj(row.get("context"))
        text = context[0].get("text") if isinstance(context, list) and context else None
        if text:
            return EvalCase(
                str(row["eval_id"]),
                "graph/source_holdout",
                str(text),
                kind,
                Verdict.EXACT,
                refs,
            )
    return None


def _kind_for(row: Mapping[str, Any], refs: frozenset[str]) -> QuoteKind:
    """`dataset` is authoritative; numeric surah:ayah keys are the fallback."""
    dataset = row.get("dataset")
    if dataset == "quran":
        return QuoteKind.QURAN
    if dataset == "hadith":
        return QuoteKind.HADITH
    if all(_is_verse_key(ref) for ref in refs):
        return QuoteKind.QURAN
    return QuoteKind.HADITH


def _is_verse_key(ref: str) -> bool:
    surah, separator, ayah = ref.partition(":")
    return bool(separator) and surah.isdigit() and ayah.isdigit()


def cases_from_rows(rows: Iterable[Mapping[str, Any]]) -> tuple[list[EvalCase], Counter[str]]:
    cases: list[EvalCase] = []
    skipped: Counter[str] = Counter()
    for row in rows:
        case = case_from_row(row)
        if case is None:
            skipped[str(row.get("category"))] += 1
        else:
            cases.append(case)
    return cases, skipped


class HuggingFaceGraphEvalSource:  # pragma: no cover - needs network
    def __init__(self, repo: str = "quranlab/islamic-corpus-graph", config: str = "eval") -> None:
        self._repo = repo
        self._config = config

    def load(self) -> tuple[list[EvalCase], Counter[str]]:
        try:
            from datasets import load_dataset
        except ImportError as exc:
            message = "install the 'hf' extra: pip install athar-quotes[hf]"
            raise ReferenceDataError(message) from exc
        return cases_from_rows(load_dataset(self._repo, self._config, split="test"))


def _as_obj(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return {}
    return value if value is not None else {}
