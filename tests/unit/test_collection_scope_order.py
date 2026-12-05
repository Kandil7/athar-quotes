from athar_quotes.composition import build_service
from athar_quotes.domain.models import CitationStatus, ReferenceRecord


def test_collection_scope_order_is_deterministic():
    # repeated calls return same result; actual_refs are sorted.
    records = [
        ReferenceRecord(
            "bukhari:2", "كلام متطابق تماما في هذا النص الطويل للاختبار والتحقق", group="bukhari"
        ),
        ReferenceRecord(
            "bukhari:1", "كلام متطابق تماما في هذا النص الطويل للاختبار والتحقق", group="bukhari"
        ),
    ]
    s = build_service(hadith=records)
    r1 = s.verify_citation("كلام متطابق تماما في هذا النص الطويل للاختبار والتحقق", "bukhari")
    r2 = s.verify_citation("كلام متطابق تماما في هذا النص الطويل للاختبار والتحقق", "bukhari")
    assert r1.status is CitationStatus.CONFIRMED_EXACT
    assert r1.actual_refs == r2.actual_refs
    assert list(r1.actual_refs) == sorted(r1.actual_refs)


def test_collection_scope_tie_actual_refs_sorted_and_stable():
    # Two different refs with identical normalized text: equal score tie.
    # actual_refs must be deterministically sorted and identical across calls.
    text = "من صلى علي صلاة واحدة صلى الله عليه بها عشرا وصلى الله عليه وسلم كثيرا"
    records = [
        ReferenceRecord("bukhari:20", text, group="bukhari"),
        ReferenceRecord("bukhari:10", text, group="bukhari"),
    ]
    s = build_service(hadith=records)
    query = text.replace("كثيرا", "كبيرا")  # NEAR, not exact
    r1 = s.verify_citation(query, "bukhari")
    r2 = s.verify_citation(query, "bukhari")
    assert r1.status in (CitationStatus.CONFIRMED_NEAR, CitationStatus.CONFIRMED_EXACT)
    assert r1.actual_refs == r2.actual_refs
    assert list(r1.actual_refs) == sorted(r1.actual_refs)
    # both refs present (parallel matn)
    assert "bukhari:10" in r1.actual_refs
    assert "bukhari:20" in r1.actual_refs
