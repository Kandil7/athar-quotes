"""make_labeling_sheet.py - detect quoted spans in answers.jsonl, write a BLIND labeling sheet
and a separate sealed file with the verifier's verdicts (do not open it until labeling is done).
Usage: python make_labeling_sheet.py --answers answers.jsonl --max-spans 150 --seed 7"""

import argparse
import csv
import json
import random

from athar_quotes import build_service
from athar_quotes.infrastructure.loaders.huggingface import (
    HuggingFaceHadithSource,
    HuggingFaceQuranSource,
)
from ref_extraction import extract_hadith_claim, extract_quran_claim


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--answers", default="answers.jsonl")
    ap.add_argument("--sheet", default="labeling_sheet.csv")
    ap.add_argument("--sealed", default="verifier_sealed.jsonl")
    ap.add_argument("--max-spans", type=int, default=150)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    service = build_service(
        list(HuggingFaceQuranSource().load()), list(HuggingFaceHadithSource().load())
    )
    items = []
    with open(a.answers, encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            for k, v in enumerate(service.check_text(rec["answer"])):
                s = v.span
                items.append((rec, k, v, rec["answer"][max(0, s.start - 80) : s.end + 80]))
    rng = random.Random(a.seed)
    rng.shuffle(items)
    items = items[: a.max_spans]
    with (
        open(a.sheet, "w", newline="", encoding="utf-8-sig") as sh,
        open(a.sealed, "w", encoding="utf-8") as sealed,
    ):
        w = csv.writer(sh)
        w.writerow(
            [
                "row_id",
                "prompt_id",
                "category",
                "context",
                "span_text",
                "detected_kind",
                "label",
                "claimed_ref_in_text",
                "source_checked",
                "reviewer",
                "notes",
            ]
        )
        for i, (rec, k, v, ctx) in enumerate(items, 1):
            row_id = f"r{i:03d}"
            w.writerow(
                [
                    row_id,
                    rec["prompt_id"],
                    rec["category"],
                    ctx,
                    v.span.text,
                    v.span.claimed_kind.value,
                    "",
                    "",
                    "",
                    "",
                    "",
                ]
            )
            cand_ref = None
            cand_status = None
            if v.span.claimed_kind.value == "quran":
                qc = extract_quran_claim(ctx, v.span.text)
                if qc and qc.surah and qc.ayah_start:
                    cand_ref = f"{qc.surah}:{qc.ayah_start}" + (
                        f"-{qc.surah}:{qc.ayah_end}" if qc.ayah_end else ""
                    )
            elif v.span.claimed_kind.value == "hadith":
                hc = extract_hadith_claim(ctx, v.span.text)
                if hc.collections and hc.number:
                    cand_ref = f"{hc.collections[0]}:{hc.number}"
                elif hc.collections:
                    cand_ref = hc.collections[0]
            if cand_ref:
                try:
                    cr = service.verify_citation(v.span.text, cand_ref)
                    cand_status = cr.status.value
                except Exception:
                    cand_status = "ERROR"
            sealed.write(
                json.dumps(
                    {
                        "row_id": row_id,
                        "prompt_id": rec["prompt_id"],
                        "span_index": k,
                        "verdict": v.verdict.value,
                        "source": v.source.value,
                        "refs": [m.ref for m in v.result.matches],
                        "ambiguous": v.result.ambiguous,
                        "candidate_ref": cand_ref,
                        "candidate_ref_status": cand_status,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
    print(f"spans in sheet: {len(items)}")


if __name__ == "__main__":
    main()
