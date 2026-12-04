"""Command line interface."""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import IO

from athar_quotes.composition import build_service
from athar_quotes.domain.errors import QuoteVerifierError
from athar_quotes.domain.models import ReferenceRecord
from athar_quotes.infrastructure.loaders.jsonl import JsonlReferenceSource
from athar_quotes.interfaces.presenters import verification_to_dict


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="athar-quotes", description="Verify Qur'an/Hadith quotations in Arabic text."
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--text", help="text to check")
    source.add_argument("--file", type=Path, help="UTF-8 file to check (default: stdin)")
    parser.add_argument("--quran-jsonl", type=Path, help="JSONL with ref,text[,alt_text]")
    parser.add_argument("--hadith-jsonl", type=Path, help="JSONL with ref,text[,grade_summary,url]")
    parser.add_argument(
        "--hf", action="store_true", help="load QuranLab datasets from Hugging Face"
    )
    parser.add_argument("--no-untagged", action="store_true", help="skip untagged Qur'an scanning")
    return parser


def main(argv: Sequence[str] | None = None, *, stdout: IO[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    out = stdout or sys.stdout
    try:
        quran, hadith = _load_references(args)
        service = build_service(quran, hadith)
        text = _read_text(args)
        results = service.check_text(text, scan_untagged=not args.no_untagged)
    except QuoteVerifierError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    json.dump([verification_to_dict(r) for r in results], out, ensure_ascii=False, indent=2)
    out.write("\n")
    return 0


def _load_references(
    args: argparse.Namespace,
) -> tuple[list[ReferenceRecord], list[ReferenceRecord]]:
    if args.hf:
        from athar_quotes.infrastructure.loaders.huggingface import (
            HuggingFaceHadithSource,
            HuggingFaceQuranSource,
        )

        return list(HuggingFaceQuranSource().load()), list(HuggingFaceHadithSource().load())
    quran: list[ReferenceRecord] = []
    hadith: list[ReferenceRecord] = []
    if args.quran_jsonl:
        quran = list(JsonlReferenceSource(args.quran_jsonl, group_separator=":").load())
    if args.hadith_jsonl:
        hadith = list(JsonlReferenceSource(args.hadith_jsonl).load())
    if not quran and not hadith:
        raise QuoteVerifierError("provide --quran-jsonl and/or --hadith-jsonl, or use --hf")
    return quran, hadith


def _read_text(args: argparse.Namespace) -> str:
    if args.text is not None:
        return str(args.text)
    if args.file is not None:
        return str(args.file.read_text(encoding="utf-8"))
    return sys.stdin.read()


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
