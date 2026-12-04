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
    # Original reference(s) before equivalent-matn expansion. When empty, same as expected_refs.
    exact_refs: frozenset[str] = frozenset()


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
        """Matn-identified: any equivalent reference counts (None when no ref expected)."""
        if not self.case.expected_refs:
            return None
        return bool(self.refs & self.case.expected_refs)

    @property
    def ref_exact_ok(self) -> bool | None:
        """Exact reference only (no equivalent-matn credit). None when no ref expected."""
        expected = self.case.exact_refs or self.case.expected_refs
        if not expected:
            return None
        return bool(self.refs & expected)

    @property
    def passed(self) -> bool:
        return self.verdict_ok and self.ref_ok is not False
