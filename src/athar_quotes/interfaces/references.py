"""Shared CLI wiring: where reference corpora come from."""

from __future__ import annotations

import argparse
from pathlib import Path

from athar_quotes.domain.errors import QuoteVerifierError
from athar_quotes.domain.models import ReferenceRecord
from athar_quotes.infrastructure.loaders.jsonl import JsonlReferenceSource


def add_reference_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--quran-jsonl", type=Path, help="JSONL with ref,text[,alt_text]")
    parser.add_argument("--hadith-jsonl", type=Path, help="JSONL with ref,text[,grade_summary,url]")
    parser.add_argument("--hf", action="store_true", help="load QuranLab data from Hugging Face")


def load_references(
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
