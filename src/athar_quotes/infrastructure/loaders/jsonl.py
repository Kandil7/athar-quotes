

import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from athar_quotes.domain.errors import ReferenceDataError
from athar_quotes.domain.models import ReferenceRecord


@dataclass(frozen=True, slots=True)
class JsonlReferenceSource:
    """One JSON object per line. `group_separator` derives the group from the ref (e.g. '2:9' -> '2')."""

    path: Path
    ref_field: str = "ref"
    text_field: str = "text"
    alt_field: str | None = "alt_text"
    group_separator: str | None = None
    metadata_fields: tuple[str, ...] = ("grade_summary", "url")

    def load(self) -> Iterator[ReferenceRecord]:
        if not Path(self.path).is_file():
            raise ReferenceDataError(f"reference file not found: {self.path}")
        with Path(self.path).open(encoding="utf-8") as handle:
            for line_no, line in enumerate(handle, start=1):
                if line.strip():
                    yield self._parse(line, line_no)

    def _parse(self, line: str, line_no: int) -> ReferenceRecord:
        try:
            row = json.loads(line)
            ref, text = str(row[self.ref_field]), str(row[self.text_field])
        except (json.JSONDecodeError, KeyError) as exc:
            raise ReferenceDataError(f"{self.path}:{line_no}: invalid record ({exc})") from exc
        alt = row.get(self.alt_field) if self.alt_field else None
        group = ref.split(self.group_separator)[0] if self.group_separator else None
        metadata = {name: row.get(name) for name in self.metadata_fields if name in row}
        return ReferenceRecord(ref=ref, text=text, group=group, alt_text=alt, metadata=metadata)
