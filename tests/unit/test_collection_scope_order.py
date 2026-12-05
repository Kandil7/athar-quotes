from athar_quotes.composition import build_service
from athar_quotes.domain.models import CitationStatus, ReferenceRecord


def test_collection_scope_order_is_deterministic():
    # repeated calls return same result; actual_refs are sorted.
    records = [
        ReferenceRecord("bukhari:2", "كلام متطابق تماما في هذا النص الطويل للاختبار والتحقق", group="bukhari"),
        ReferenceRecord("bukhari:1", "كلام متطابق تماما في هذا النص الطويل للاختبار والتحقق", group="bukhari"),
    ]
    s = build_service(hadith=records)
    r1 = s.verify_citation("كلام متطابق تماما في هذا النص الطويل للاختبار والتحقق", "bukhari")
    r2 = s.verify_citation("كلام متطابق تماما في هذا النص الطويل للاختبار والتحقق", "bukhari")
    assert r1.status is CitationStatus.CONFIRMED_EXACT
    assert r1.actual_refs == r2.actual_refs
    assert list(r1.actual_refs) == sorted(r1.actual_refs)
