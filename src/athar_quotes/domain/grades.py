"""Hadith grade lookup (data-only, no verdict)."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum


class GradeStatus(str, Enum):
    RECORDED = "RECORDED"
    NO_GRADE_RECORDED = "NO_GRADE_RECORDED"


@dataclass(frozen=True, slots=True)
class GradeRecord:
    hadith_key: str
    raw_grade: str | None = None
    grade_summary: str | None = None
    grader: str | None = None
    grade_source: str | None = None


@dataclass(frozen=True, slots=True)
class GradeLookupResult:
    status: GradeStatus
    hadith_key: str
    records: tuple[GradeRecord, ...] = ()


_NO_GRADE_TOKENS = {"", "ungraded", "no_grade", "no grade", "none", "null"}


def _has_content(value: str | None) -> bool:
    text = str(value or "").strip()
    return text.lower() not in _NO_GRADE_TOKENS


def lookup_grade(
    grades_by_key: Mapping[str, tuple[GradeRecord, ...] | list[GradeRecord]],
    hadith_key: str,
) -> GradeLookupResult:
    """Lookup by exact hadith key.

    RECORDED only when at least one record has non-empty raw_grade content.
    Rows with normalized_grade='ungraded' and empty raw_grade are NO_GRADE_RECORDED.
    Never infer a verdict from normalized_grade/grade_confidence.
    """
    records = tuple(grades_by_key.get(hadith_key, ()))
    recorded = tuple(r for r in records if _has_content(r.raw_grade))
    if not recorded:
        return GradeLookupResult(GradeStatus.NO_GRADE_RECORDED, hadith_key)
    return GradeLookupResult(GradeStatus.RECORDED, hadith_key, recorded)
