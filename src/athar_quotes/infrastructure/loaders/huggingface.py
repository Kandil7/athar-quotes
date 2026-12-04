"""Adapters for the QuranLab datasets on Hugging Face (requires the `hf` extra)."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from athar_quotes.domain.errors import ReferenceDataError
from athar_quotes.domain.models import ReferenceRecord

DEFAULT_HADITH_CONFIGS = (
    "bukhari-ar", "muslim-ar", "abudawud-ar", "nasai-ar", "tirmidhi-ar",
    "ibnmajah-ar", "malik-ar", "ahmad-ar", "darimi-ar",
)  # fmt: skip


def _load_dataset(repo: str, config: str) -> Any:
    try:
        from datasets import load_dataset
    except ImportError as exc:  # pragma: no cover - depends on optional extra
        raise ReferenceDataError("install the 'hf' extra: pip install athar-quotes[hf]") from exc
    return load_dataset(repo, config, split="train")


@dataclass(frozen=True, slots=True)
class HuggingFaceQuranSource:
    repo: str = "quranlab/quran"
    text_config: str = "arabic-simple-clean"
    alt_config: str | None = "arabic-uthmani"

    def load(self) -> Iterator[ReferenceRecord]:  # pragma: no cover - needs network
        alt = {}
        if self.alt_config:
            alt = {r["verse_key"]: r["text"] for r in _load_dataset(self.repo, self.alt_config)}
        for row in _load_dataset(self.repo, self.text_config):
            key = row["verse_key"]
            yield ReferenceRecord(
                ref=key, text=row["text"], group=key.split(":")[0], alt_text=alt.get(key)
            )


@dataclass(frozen=True, slots=True)
class HuggingFaceHadithSource:
    repo: str = "quranlab/hadith"
    configs: tuple[str, ...] = DEFAULT_HADITH_CONFIGS

    def load(self) -> Iterator[ReferenceRecord]:  # pragma: no cover - needs network
        for config in self.configs:
            for row in _load_dataset(self.repo, config):
                yield ReferenceRecord(
                    ref=row["hadith_key"],
                    text=row["text"],
                    metadata={
                        "grade_summary": row.get("grade_summary"),
                        "url": row.get("sunnah_url"),
                    },
                )
