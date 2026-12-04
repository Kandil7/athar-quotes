"""Evaluation entities: a labelled quotation and the outcome of verifying it."""

from __future__ import annotations

from dataclasses import dataclass

from athar_quotes.domain.models import QuoteKind, Verdict


@dataclass(frozen=True, slots=True)
class EvalCase:
    case_id: str
    group: str
    text: str
    kind: QuoteKind
    expected_verdict: Verdict
    expected_refs: frozenset[str] = frozenset()


@dataclass(frozen=True, slots=True)
class CaseOutcome:
    case: EvalCase
    verdict: Verdict
    refs: frozenset[str]
    ambiguous: bool
    latency_ms: float

    @property
    def verdict_ok(self) -> bool:
        return self.verdict is self.case.expected_verdict

    @property
    def ref_ok(self) -> bool | None:
        """None when the case carries no reference expectation."""
        if not self.case.expected_refs:
            return None
        return bool(self.refs & self.case.expected_refs)

    @property
    def passed(self) -> bool:
        return self.verdict_ok and self.ref_ok is not False
