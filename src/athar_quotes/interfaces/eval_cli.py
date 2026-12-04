"""`athar-quotes-eval`: measure the verifier on graph eval rows and/or synthetic perturbations."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import IO

from athar_quotes.application.evaluation import (
    EvaluationReport,
    expand_equivalent_refs,
    expect_too_short_below_min_words,
    run_cases,
    sample_per_group,
    summarise,
)
from athar_quotes.application.evaluation_cases import synthetic_cases
from athar_quotes.composition import build_service
from athar_quotes.config import Settings
from athar_quotes.domain.errors import QuoteVerifierError
from athar_quotes.domain.evaluation import EvalCase
from athar_quotes.domain.normalization import ArabicNormalizer
from athar_quotes.interfaces.references import add_reference_arguments, load_references


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="athar-quotes-eval", description=__doc__)
    add_reference_arguments(parser)
    parser.add_argument(
        "--graph-eval",
        action="store_true",
        help="use quranlab/islamic-corpus-graph `eval` rows (needs network)",
    )
    parser.add_argument(
        "--synthetic",
        type=int,
        default=0,
        metavar="N",
        help="generate N perturbation cases per type",
    )
    parser.add_argument("--sample", type=int, default=200, help="max cases per group")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--out", type=Path, help="write the full report as JSON")
    return parser


def format_report(report: EvaluationReport, skipped: Counter[str]) -> str:
    lines = [
        f"cases: {report.total}   overall pass rate: {report.pass_rate:.3f}",
        "",
        f"{'group':38s}{'n':>6}{'pass':>8}{'verdict':>9}{'ref':>7}{'refEx':>7}{'amb':>6}"
        f"{'p50ms':>8}{'p95ms':>8}",
    ]
    for name, g in report.groups.items():
        ref = "-" if g.ref_accuracy is None else f"{g.ref_accuracy:.3f}"
        ref_exact = "-" if g.ref_exact_accuracy is None else f"{g.ref_exact_accuracy:.3f}"
        lines.append(
            f"{name:38s}{g.n:>6}{g.pass_rate:>8.3f}{g.verdict_accuracy:>9.3f}"
            f"{ref:>7}{ref_exact:>7}{g.ambiguous:>6}{g.p50_ms:>8.1f}{g.p95_ms:>8.1f}"
        )
    lines += ["", f"{'verdict':14s}{'precision':>10}{'recall':>9}{'support':>9}"]
    for name, prf in report.per_verdict.items():
        p = "-" if prf.precision is None else f"{prf.precision:.3f}"
        r = "-" if prf.recall is None else f"{prf.recall:.3f}"
        lines.append(f"{name:14s}{p:>10}{r:>9}{prf.support:>9}")
    lines += ["", "confusion (expected -> predicted):"]
    lines += [f"  {exp}: {dict(row)}" for exp, row in report.confusion.items()]
    if skipped:
        lines += ["", f"skipped graph categories (not quotation lookups): {dict(skipped)}"]
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None, *, stdout: IO[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    out = stdout or sys.stdout
    try:
        quran, hadith = load_references(args)
        normalizer = ArabicNormalizer()
        settings = Settings()
        cases: list[EvalCase] = []
        skipped: Counter[str] = Counter()
        if args.graph_eval:
            from athar_quotes.infrastructure.loaders.graph_eval import HuggingFaceGraphEvalSource

            cases, skipped = HuggingFaceGraphEvalSource().load()
        if args.synthetic:
            cases += synthetic_cases(
                quran, hadith, normalizer, per_type=args.synthetic, seed=args.seed
            )
        if not cases:
            raise QuoteVerifierError("no cases: use --graph-eval and/or --synthetic N")
        cases = expand_equivalent_refs(cases, [*quran, *hadith], normalizer)
        cases = expect_too_short_below_min_words(cases, settings, normalizer)
        service = build_service(quran, hadith, settings=settings)
        report = summarise(run_cases(service, sample_per_group(cases, args.sample, args.seed)))
    except QuoteVerifierError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    out.write(format_report(report, skipped) + "\n")
    if args.out:
        args.out.write_text(
            json.dumps(report.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8"
        )
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
