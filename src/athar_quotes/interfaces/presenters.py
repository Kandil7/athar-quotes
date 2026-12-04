"""Maps domain results to JSON-friendly dicts. Non-matches never expose a 'source'."""


from typing import Any

from athar_quotes.domain.models import Match, Verdict, Verification

VERDICT_LABEL_AR = {
    Verdict.EXACT: "مطابق حرفيًا",
    Verdict.NEAR: "قريب من النص مع اختلاف لفظي",
    Verdict.NOT_FOUND: "لم يوجد في المصادر المفهرسة",
    Verdict.TOO_SHORT: "المقطع قصير جدًا للتحقق",
}


def _match_to_dict(match: Match) -> dict[str, Any]:
    return {"ref": match.ref, "text": match.text, "score": match.score, **dict(match.metadata)}


def verification_to_dict(item: Verification) -> dict[str, Any]:
    result = item.result
    payload: dict[str, Any] = {
        "span": {"start": item.span.start, "end": item.span.end, "text": item.span.text},
        "claimed_kind": item.span.claimed_kind.value,
        "detected_by": item.span.method.value,
        "verdict": result.verdict.value,
        "verdict_ar": VERDICT_LABEL_AR[result.verdict],
        "ambiguous": result.ambiguous,
        "note": item.note,
    }
    matches = [_match_to_dict(m) for m in result.matches]
    if result.is_hit:
        payload["source"] = item.source.value
        payload["matches"] = matches
    else:
        payload["source"] = None
        payload["closest_non_match"] = matches
    return payload
