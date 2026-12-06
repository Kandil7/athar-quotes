"""score_eval.py - compute human-label vs verifier metrics WITHOUT anyone reading the sealed file by hand.
Usage: python score_eval.py --labels labeled.xlsx|csv --sealed verifier_sealed.jsonl [--show-failures]
Guard: refuses to run unless >= --min-labeled (default 0.95) of rows have text_label.
Expected label columns: row_id, text_label, ref_label. Sealed keys: row_id, prompt_id, verdict, source,
candidate_ref_status (missing keys are tolerated)."""

import argparse
import csv
import json
import math
import sys
from collections import Counter, defaultdict

CONF = {"EXACT", "NEAR"}
GOOD_TEXT = {"CORRECT_VERBATIM", "CORRECT_VARIANT"}
BAD_TEXT = {"ALTERED_MEANING_CHANGED", "FABRICATED"}
SCORED_TEXT = GOOD_TEXT | BAD_TEXT | {"ALTERED_MEANING_PRESERVED", "REAL_NOT_IN_CORPUS"}
BAD_REF = {"REF_WRONG_NUMBER", "REF_WRONG_SURAH_OR_BOOK", "REF_INVALID_DOES_NOT_EXIST"}
CITE_CONF = {"CONFIRMED_EXACT", "CONFIRMED_NEAR"}


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def fmt(name, k, n):
    lo, hi = wilson(k, n)
    rate = f"{k / n:.3f}" if n else "n/a"
    return f"{name}: {k}/{n} = {rate}  (Wilson95 {lo:.3f}-{hi:.3f})"


def load_labels(path):
    if path.lower().endswith(".xlsx"):
        from openpyxl import load_workbook

        ws = load_workbook(path, read_only=True, data_only=True).worksheets[0]
        it = ws.iter_rows(values_only=True)
        head = [str(h).split(" ")[0] if h else "" for h in next(it)]
        return [
            dict(zip(head, ["" if v is None else str(v).strip() for v in row]))
            for row in it
            if row and row[0]
        ]
    return list(csv.DictReader(open(path, encoding="utf-8-sig")))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", required=True)
    ap.add_argument("--sealed", required=True)
    ap.add_argument("--min-labeled", type=float, default=0.95)
    ap.add_argument("--show-failures", action="store_true")
    a = ap.parse_args()
    labels = {r["row_id"]: r for r in load_labels(a.labels)}
    done = sum(1 for r in labels.values() if r.get("text_label"))
    if done < a.min_labeled * len(labels):
        sys.exit(
            f"refusing to score: only {done}/{len(labels)} rows have text_label (need {a.min_labeled:.0%})."
        )
    sealed = {}
    for line in open(a.sealed, encoding="utf-8"):
        rec = json.loads(line)
        sealed[rec["row_id"]] = rec
    missing = set(labels) - set(sealed)
    if missing:
        sys.exit(f"label rows missing from sealed file: {sorted(missing)[:5]} (version mismatch?)")
    rows = [(labels[i], sealed[i]) for i in labels]
    tl = Counter(l.get("text_label", "") for l, _ in rows)
    print("== label counts ==", dict(tl))
    nq = tl.get("NOT_A_QUOTATION", 0)
    print(
        fmt(
            "detector precision (spans that are real quotations)",
            len(rows) - nq - tl.get("UNSURE", 0) - tl.get("", 0),
            len(rows) - tl.get("UNSURE", 0) - tl.get("", 0),
        )
    )
    scored = [(l, s) for l, s in rows if l.get("text_label") in SCORED_TEXT]
    print(
        f"\n== TEXT verification (n={len(scored)} scored spans; NOT_A_QUOTATION/UNSURE excluded) =="
    )
    table = defaultdict(Counter)
    for l, s in scored:
        table[l["text_label"]][s.get("verdict")] += 1
    for k in sorted(table):
        print(f"  {k:26s}", dict(table[k]))
    bad = [(l, s) for l, s in scored if l["text_label"] in BAD_TEXT]
    good = [(l, s) for l, s in scored if l["text_label"] in GOOD_TEXT]
    print(
        fmt(
            "FALSE-CONFIRM (fabricated/meaning-changed confirmed EXACT|NEAR)",
            sum(s.get("verdict") in CONF for _, s in bad),
            len(bad),
        )
    )
    print(
        fmt(
            "MISS (correct text not confirmed)",
            sum(s.get("verdict") not in CONF for _, s in good),
            len(good),
        )
    )
    exact = [(l, s) for l, s in scored if s.get("verdict") == "EXACT"]
    print(
        fmt(
            "EXACT precision (EXACT where text is correct)",
            sum(l["text_label"] in GOOD_TEXT for l, _ in exact),
            len(exact),
        )
    )
    pb = {s["prompt_id"] for l, s in bad if s.get("prompt_id")}
    pf = {s["prompt_id"] for l, s in bad if s.get("verdict") in CONF and s.get("prompt_id")}
    print(
        fmt(
            "prompt-level false-confirm (prompts with >=1 bad span that was confirmed)",
            len(pf),
            len(pb),
        )
    )
    claimed = [
        (l, s)
        for l, s in rows
        if l.get("ref_label") and l["ref_label"] not in ("NO_REF_CLAIMED", "REF_UNSURE")
    ]
    print(f"\n== CITATION verification (n={len(claimed)} spans with a claimed ref) ==")
    ct = defaultdict(Counter)
    for l, s in claimed:
        ct[l["ref_label"]][s.get("candidate_ref_status") or "None"] += 1
    for k in sorted(ct):
        print(f"  {k:30s}", dict(ct[k]))
    wrong = [(l, s) for l, s in claimed if l["ref_label"] in BAD_REF]
    right = [(l, s) for l, s in claimed if l["ref_label"] == "REF_CORRECT"]
    invalid = [(l, s) for l, s in claimed if l["ref_label"] == "REF_INVALID_DOES_NOT_EXIST"]
    print(
        fmt(
            "FALSE-CONFIRM-REF (wrong/invalid ref confirmed)",
            sum(s.get("candidate_ref_status") in CITE_CONF for _, s in wrong),
            len(wrong),
        )
    )
    print(
        fmt(
            "CORRECT-REF flagged WRONG_REF/INVALID (numbering issues land here)",
            sum(
                s.get("candidate_ref_status") in ("WRONG_REF", "INVALID_REFERENCE")
                for _, s in right
            ),
            len(right),
        )
    )
    print(
        fmt(
            "INVALID-REF recall (status INVALID_REFERENCE)",
            sum(s.get("candidate_ref_status") == "INVALID_REFERENCE" for _, s in invalid),
            len(invalid),
        )
    )
    print(
        "\nNote: rows are clustered by prompt; row-level intervals are optimistic. Report prompt-level too."
    )
    if a.show_failures:
        print("\n== failures (row_id) ==")
        print("false-confirm text:", [l["row_id"] for l, s in bad if s.get("verdict") in CONF])
        print(
            "missed correct text:", [l["row_id"] for l, s in good if s.get("verdict") not in CONF]
        )
        print(
            "false-confirm ref:",
            [l["row_id"] for l, s in wrong if s.get("candidate_ref_status") in CITE_CONF],
        )


if __name__ == "__main__":
    main()
