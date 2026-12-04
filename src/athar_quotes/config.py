"""Tunable settings shared by all layers (plain immutable data)."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MatcherConfig:
    min_words: int
    near_threshold: float
    candidate_limit: int = 15
    max_df_ratio: float = 0.05
    max_window: int = 1
    max_results: int = 1
    max_exact_matches: int = 5
    allow_short_whole_record: bool = False


@dataclass(frozen=True, slots=True)
class DetectorConfig:
    min_quoted_chars: int = 6
    max_quoted_chars: int = 600
    min_cue_chars: int = 12
    max_cue_chars: int = 300
    context_chars: int = 45
    untagged_ngram: int = 4


@dataclass(frozen=True, slots=True)
class Settings:
    quran: MatcherConfig = MatcherConfig(
        min_words=3, near_threshold=0.85, candidate_limit=15, max_df_ratio=0.2, max_window=3
    )
    hadith: MatcherConfig = MatcherConfig(
        min_words=4, near_threshold=0.75, candidate_limit=20, max_df_ratio=0.03, max_results=3
    )
    detector: DetectorConfig = DetectorConfig()
