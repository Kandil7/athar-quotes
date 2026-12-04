"""Builds labelled cases by perturbing reference records.

Expected verdicts are true *by construction* (e.g. a shuffled sentence should not be found),
not human judgements. Treat results as a behaviour/regression check, not as ground-truth accuracy.
"""

from __future__ import annotations

import random
from collections.abc import Sequence

from athar_quotes.domain.evaluation import EvalCase
from athar_quotes.domain.models import QuoteKind, ReferenceRecord, Verdict
from athar_quotes.domain.ports import TextNormalizer

_SUBSTITUTES = "بتثجحخدذرزسشصضطظعغفقكلمنهو"


def synthetic_cases(
    quran: Sequence[ReferenceRecord],
    hadith: Sequence[ReferenceRecord],
    normalizer: TextNormalizer,
    *,
    per_type: int = 50,
    seed: int = 7,
) -> list[EvalCase]:
    rng = random.Random(seed)
    cases = _hadith_cases(hadith, normalizer, per_type, rng)
    cases += _quran_cases(quran, normalizer, per_type, rng)
    return cases


def _hadith_cases(
    records: Sequence[ReferenceRecord], norm: TextNormalizer, per_type: int, rng: random.Random
) -> list[EvalCase]:
    long_records = [r for r in records if len(r.text.split()) >= 24]
    if len(long_records) < 2:
        return []
    vocab = sorted({w for r in long_records[:2000] for w in r.text.split() if norm.normalize(w)})
    kind = QuoteKind.HADITH
    cases: list[EvalCase] = []
    for rec in rng.sample(long_records, min(per_type, len(long_records))):
        words = rec.text.split()
        other = rng.choice([r for r in long_records if r.ref != rec.ref]).text.split()
        fragment = _window(words, 12, rng)
        changed = _window(words, 16, rng)
        position = rng.randrange(2, len(changed) - 2)
        changed[position] = _different_word(changed[position], vocab, norm, rng)
        shuffled = _window(words, 16, rng)
        rng.shuffle(shuffled)
        spliced = words[:8] + other[:8]
        refs = frozenset({rec.ref})
        cases += [
            EvalCase(
                f"hf:{rec.ref}",
                "synthetic/hadith_fragment",
                " ".join(fragment),
                kind,
                Verdict.EXACT,
                refs,
            ),
            EvalCase(
                f"hc:{rec.ref}",
                "synthetic/hadith_one_word_changed",
                " ".join(changed),
                kind,
                Verdict.NEAR,
                refs,
            ),
            EvalCase(
                f"hs:{rec.ref}",
                "synthetic/hadith_shuffled",
                " ".join(shuffled),
                kind,
                Verdict.NOT_FOUND,
            ),
            EvalCase(
                f"hp:{rec.ref}",
                "synthetic/hadith_spliced",
                " ".join(spliced),
                kind,
                Verdict.NOT_FOUND,
            ),
        ]
    return cases


def _quran_cases(
    records: Sequence[ReferenceRecord], norm: TextNormalizer, per_type: int, rng: random.Random
) -> list[EvalCase]:
    eligible = [r for r in records if len(norm.normalize(r.text)) >= 15]
    if len(eligible) < 6:
        return []
    cases: list[EvalCase] = []
    for rec in rng.sample(eligible, min(per_type, len(eligible))):
        cases.append(
            EvalCase(
                f"qc:{rec.ref}",
                "synthetic/quran_one_letter_changed",
                _change_letter(rec.text, norm, rng),
                QuoteKind.QURAN,
                Verdict.NEAR,
                frozenset({rec.ref}),
            )
        )
    for i in range(min(per_type, len(eligible))):
        words = [rng.choice(rng.choice(eligible).text.split()) for _ in range(6)]
        cases.append(
            EvalCase(
                f"qf:{i}",
                "synthetic/quran_fabricated",
                " ".join(words),
                QuoteKind.QURAN,
                Verdict.NOT_FOUND,
            )
        )
    return cases


def _window(words: list[str], size: int, rng: random.Random) -> list[str]:
    start = rng.randrange(0, len(words) - size + 1)
    return list(words[start : start + size])


def _different_word(
    word: str, vocab: Sequence[str], norm: TextNormalizer, rng: random.Random
) -> str:
    for _ in range(20):
        candidate = rng.choice(vocab)
        if norm.normalize(candidate) != norm.normalize(word):
            return candidate
    return vocab[0]


def _change_letter(text: str, norm: TextNormalizer, rng: random.Random) -> str:
    positions = [i for i, ch in enumerate(text) if "\u0627" <= ch <= "\u064a"]
    for _ in range(30):
        i = rng.choice(positions)
        changed = text[:i] + rng.choice(_SUBSTITUTES) + text[i + 1 :]
        if norm.normalize(changed) != norm.normalize(text):
            return changed
    return text
