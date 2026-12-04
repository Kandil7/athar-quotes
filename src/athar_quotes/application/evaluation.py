"""Use case: run labelled cases through the verifier and summarise the results."""

from __future__ import annotations

import math
import random
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from typing import Any

from athar_quotes.application.service import QuoteVerificationService
from athar_quotes.config import Settings
from athar_quotes.domain.evaluation import CaseOutcome, EvalCase
from athar_quotes.domain.models import QuoteKind, ReferenceRecord, Verdict
from athar_quotes.domain.ports import TextNormalizer


@dataclass(frozen=True, slots=True)
class Prf:
    precision: float | None
    recall: float | None
    support: int


@dataclass(frozen=True, slots=True)
class GroupStats:
    n: int
    pass_rate: float
    verdict_accuracy: float
    ref_accuracy: float | None
    ref_exact_accuracy: float | None
    ambiguous: int
    p50_ms: float
    p95_ms: float


@dataclass(frozen=True, slots=True)
class EvaluationReport:
    total: int
    pass_rate: float
    groups: Mapping[str, GroupStats]
    per_verdict: Mapping[str, Prf]
    confusion: Mapping[str, Mapping[str, int]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def run_cases(
    service: QuoteVerificationService,
    cases: Iterable[EvalCase],
    clock: Callable[[], float] = time.perf_counter,
) -> list[CaseOutcome]:
    outcomes: list[CaseOutcome] = []
    for case in cases:
        started = clock()
        verification = service.verify_quote(case.text, case.kind)
        elapsed_ms = (clock() - started) * 1000
        result = verification.result
        refs = (
            frozenset(part for m in result.matches for part in _expand(m.ref))
            if result.is_hit
            else frozenset()
        )
        outcomes.append(CaseOutcome(case, result.verdict, refs, result.ambiguous, elapsed_ms))
    return outcomes


def expand_equivalent_refs(
    cases: Iterable[EvalCase],
    records: Iterable[ReferenceRecord],
    normalizer: TextNormalizer,
) -> list[EvalCase]:
    """Widen expected refs to every record whose normalised text is identical.

    Repeated refrains and duplicated matns are indistinguishable by text, so any
    of their refs is an acceptable answer. The original expected ref is preserved
    as `exact_refs` so reports can measure ref_exact and matn_identified separately.
    """
    text_of = {record.ref: normalizer.normalize(record.text) for record in records}
    refs_of: dict[str, set[str]] = defaultdict(set)
    for ref, text in text_of.items():
        refs_of[text].add(ref)
    expanded: list[EvalCase] = []
    for case in cases:
        refs = set(case.expected_refs)
        for ref in case.expected_refs:
            record_text = text_of.get(ref)
            if record_text is not None:
                refs |= refs_of[record_text]
        exact = case.exact_refs or case.expected_refs
        expanded.append(replace(case, expected_refs=frozenset(refs), exact_refs=exact))
    return expanded


def expect_too_short_below_min_words(
    cases: Iterable[EvalCase],
    settings: Settings,
    normalizer: TextNormalizer,
) -> list[EvalCase]:
    """Relabel sub-minimum quotes as TOO_SHORT when short matching is disabled."""
    limits = {
        QuoteKind.QURAN: settings.quran.min_words,
        QuoteKind.HADITH: settings.hadith.min_words,
    }
    short_matching = {
        QuoteKind.QURAN: settings.quran.allow_short_whole_record,
        QuoteKind.HADITH: settings.hadith.allow_short_whole_record,
    }
    adjusted: list[EvalCase] = []
    for case in cases:
        limit = limits.get(case.kind)
        if limit is None:
            adjusted.append(case)
            continue
        words = normalizer.normalize(case.text).split()
        if not short_matching[case.kind] and len(words) < limit:
            adjusted.append(
                replace(case, expected_verdict=Verdict.TOO_SHORT, expected_refs=frozenset())
            )
        else:
            adjusted.append(case)
    return adjusted


def sample_per_group(cases: Sequence[EvalCase], limit: int, seed: int = 7) -> list[EvalCase]:
    """Stratified cap: at most `limit` cases per group, deterministic for a given seed."""
    by_group: dict[str, list[EvalCase]] = defaultdict(list)
    for case in cases:
        by_group[case.group].append(case)
    rng = random.Random(seed)
    picked: list[EvalCase] = []
    for group in sorted(by_group):
        items = by_group[group]
        picked += items if len(items) <= limit else rng.sample(items, limit)
    return picked


def summarise(outcomes: Sequence[CaseOutcome]) -> EvaluationReport:
    groups: dict[str, list[CaseOutcome]] = defaultdict(list)
    confusion: dict[str, Counter[str]] = defaultdict(Counter)
    for item in outcomes:
        groups[item.case.group].append(item)
        confusion[item.case.expected_verdict.value][item.verdict.value] += 1
    return EvaluationReport(
        total=len(outcomes),
        pass_rate=_rate(sum(o.passed for o in outcomes), len(outcomes)),
        groups={name: _group_stats(items) for name, items in sorted(groups.items())},
        per_verdict=_per_verdict(outcomes),
        confusion={k: dict(v) for k, v in sorted(confusion.items())},
    )


def _expand(ref: str) -> tuple[str, ...]:
    """A multi-verse window reference like '1:6-1:7' cites both verses."""
    return tuple(part for part in ref.split("-") if part)


def _rate(part: int, whole: int) -> float:
    return round(part / whole, 4) if whole else 0.0


def _percentile(values: Sequence[float], pct: float) -> float:
    ordered = sorted(values)
    rank = max(1, math.ceil(pct / 100 * len(ordered)))
    return round(ordered[rank - 1], 2)


def _group_stats(items: Sequence[CaseOutcome]) -> GroupStats:
    with_refs = [o for o in items if o.ref_ok is not None]
    latencies = [o.latency_ms for o in items]
    ref_accuracy = (
        _rate(sum(bool(o.ref_ok) for o in with_refs), len(with_refs)) if with_refs else None
    )
    ref_exact_accuracy = (
        _rate(sum(bool(o.ref_exact_ok) for o in with_refs), len(with_refs)) if with_refs else None
    )
    return GroupStats(
        n=len(items),
        pass_rate=_rate(sum(o.passed for o in items), len(items)),
        verdict_accuracy=_rate(sum(o.verdict_ok for o in items), len(items)),
        ref_accuracy=ref_accuracy,
        ref_exact_accuracy=ref_exact_accuracy,
        ambiguous=sum(o.ambiguous for o in items),
        p50_ms=_percentile(latencies, 50),
        p95_ms=_percentile(latencies, 95),
    )


def _per_verdict(outcomes: Sequence[CaseOutcome]) -> dict[str, Prf]:
    result: dict[str, Prf] = {}
    for verdict in Verdict:
        expected = [o for o in outcomes if o.case.expected_verdict is verdict]
        predicted = [o for o in outcomes if o.verdict is verdict]
        hits = sum(1 for o in expected if o.verdict is verdict)
        result[verdict.value] = Prf(
            precision=round(hits / len(predicted), 4) if predicted else None,
            recall=round(hits / len(expected), 4) if expected else None,
            support=len(expected),
        )
    return result
