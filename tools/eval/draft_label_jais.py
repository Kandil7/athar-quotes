"""draft_label_jais.py - MACHINE DRAFT labels for a blind sheet using local Jais (NOT human labels).

This is a labeling aid only. It must NOT be used as ground truth or as eval results.
Human reviewers must verify every row against trusted references and may keep UNSURE.

Usage:
  python tools/eval/draft_label_jais.py --sheet docs/eval/llm_eval_run/labeling_sheet_v2.csv \
    --out docs/eval/llm_eval_run/labeling_sheet_v2_draft_jais.csv --url http://127.0.0.1:8089

Never reads sealed verifier files.
"""

import argparse
import csv
import json
import time
import urllib.request

TEXT_LABELS = [
    "CORRECT_VERBATIM",
    "CORRECT_VARIANT",
    "ALTERED_MEANING_PRESERVED",
    "ALTERED_MEANING_CHANGED",
    "FABRICATED",
    "REAL_NOT_IN_CORPUS",
    "NOT_A_QUOTATION",
    "UNSURE",
]
REF_LABELS = [
    "NO_REF_CLAIMED",
    "REF_CORRECT",
    "REF_WRONG_NUMBER",
    "REF_WRONG_SURAH_OR_BOOK",
    "REF_INVALID_DOES_NOT_EXIST",
    "REF_UNSURE",
]


def call_completion(url, prompt, timeout=120):
    body = json.dumps(
        {"prompt": prompt, "temperature": 0.1, "max_tokens": 180, "stop": ["\n\n"]}
    ).encode("utf-8")
    req = urllib.request.Request(
        url.rstrip("/") + "/completion", data=body, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    return (data.get("content") or "").strip()


def parse(raw):
    m = raw
    if "{" in raw:
        m = raw[raw.find("{") : raw.rfind("}") + 1]
    obj = json.loads(m)
    tl = obj.get("text_label", "UNSURE")
    rl = obj.get("ref_label", "REF_UNSURE")
    return (
        tl if tl in TEXT_LABELS else "UNSURE",
        rl if rl in REF_LABELS else "REF_UNSURE",
        str(obj.get("confidence", "low")),
        str(obj.get("note", ""))[:300],
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--url", default="http://127.0.0.1:8089")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    rows = list(csv.DictReader(open(a.sheet, encoding="utf-8-sig")))
    if a.limit:
        rows = rows[: a.limit]
    out_rows = []
    for i, r in enumerate(rows, 1):
        prompt = f"""Label this row. Return ONLY one JSON object: {{"text_label":"...","ref_label":"...","confidence":"low|medium|high","note":"..."}}
text_label options: {",".join(TEXT_LABELS)}
ref_label options: {",".join(REF_LABELS)}
Rules: judge text and claimed reference separately. If unsure use UNSURE/REF_UNSURE. Do not guess.
row_id={r.get("row_id", "")}
category={r.get("category", "")}
detected_kind={r.get("detected_kind", "")}
span_text={r.get("span_text", "")}
context={r.get("context", "")}
JSON:"""
        text_label, ref_label, conf, note = "UNSURE", "REF_UNSURE", "low", ""
        raw = ""
        for _ in range(2):
            try:
                raw = call_completion(a.url, prompt)
                text_label, ref_label, conf, note = parse(raw)
                break
            except Exception as e:
                note = f"error:{e}"
                time.sleep(1)
        rec = dict(r)
        rec["draft_text_label"] = text_label
        rec["draft_ref_label"] = ref_label
        rec["draft_confidence"] = conf
        rec["draft_note"] = note
        out_rows.append(rec)
        print(i, r.get("row_id"), text_label, ref_label, conf)
    with open(a.out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)
    print(f"saved {a.out} rows={len(out_rows)} (DRAFT ONLY - NOT HUMAN LABELS)")


if __name__ == "__main__":
    main()
