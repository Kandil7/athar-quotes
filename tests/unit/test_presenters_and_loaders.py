import json

import pytest

from athar_quotes.domain.errors import ReferenceDataError
from athar_quotes.infrastructure.loaders.jsonl import JsonlReferenceSource
from athar_quotes.interfaces.presenters import verification_to_dict


def test_non_match_never_exposes_a_source(service):
    payload = verification_to_dict(
        service.verify_quote("من قال سبحان الله مئة مرة بنى الله له قصرا في الجنة من ذهب")
    )
    assert payload["verdict"] == "NOT_FOUND" and payload["source"] is None
    assert "matches" not in payload and "closest_non_match" in payload


def test_hit_payload_has_arabic_label_and_metadata(service):
    payload = verification_to_dict(
        service.verify_quote("إنما الأعمال بالنيات وإنما لكل امرئ ما نوى")
    )
    assert payload["source"] == "hadith" and payload["verdict_ar"] == "مطابق حرفيًا"
    assert payload["matches"][0]["url"].endswith("bukhari:1")
    json.dumps(payload, ensure_ascii=False)


def test_jsonl_loader_roundtrip(jsonl_files):
    q, _ = jsonl_files
    records = list(JsonlReferenceSource(q, group_separator=":").load())
    assert len(records) == 10 and records[0].group == "1" and records[-1].alt_text


def test_jsonl_loader_errors(tmp_path):
    with pytest.raises(ReferenceDataError):
        list(JsonlReferenceSource(tmp_path / "missing.jsonl").load())
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"ref": "1"}\n', encoding="utf-8")
    with pytest.raises(ReferenceDataError):
        list(JsonlReferenceSource(bad).load())
