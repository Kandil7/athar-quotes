"""athar_quotes: deterministic detection and verification of Qur'an/Hadith quotations."""

from athar_quotes.application.service import QuoteVerificationService
from athar_quotes.composition import build_service
from athar_quotes.config import DetectorConfig, MatcherConfig, Settings
from athar_quotes.domain.models import (
    DetectionMethod,
    Match,
    MatchResult,
    QuoteKind,
    ReferenceRecord,
    Span,
    Verdict,
    Verification,
)

__version__ = "0.1.0"

__all__ = [
    "DetectionMethod",
    "DetectorConfig",
    "Match",
    "MatchResult",
    "MatcherConfig",
    "QuoteKind",
    "QuoteVerificationService",
    "ReferenceRecord",
    "Settings",
    "Span",
    "Verdict",
    "Verification",
    "build_service",
]
