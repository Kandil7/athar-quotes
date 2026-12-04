"""Dump verifier outcomes for a fixed case list; used by the hash-seed determinism test."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from athar_quotes.composition import build_service
from athar_quotes.domain.models import QuoteKind
from athar_quotes.infrastructure.loaders.jsonl import JsonlReferenceSource


def main(argv: list[str]) -> int:
    hadith_path, cases_path, out_path = (Path(arg) for arg in argv[1:4])
    service = build_service(hadith=list(JsonlReferenceSource(hadith_path).load()))
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    dump = []
    for case in cases:
        result = service.verify_quote(case["text"], QuoteKind.HADITH).result
        dump.append(
            {
                "id": case["id"],
                "verdict": result.verdict.value,
                "refs": sorted(match.ref for match in result.matches) if result.is_hit else [],
                "ambiguous": result.ambiguous,
            }
        )
    out_path.write_text(json.dumps(dump, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
