import io
import json

import pytest

from athar_quotes.interfaces.cli import main


def test_cli_outputs_json(jsonl_files):
    q, h = jsonl_files
    buffer = io.StringIO()
    code = main(
        [
            "--quran-jsonl",
            str(q),
            "--hadith-jsonl",
            str(h),
            "--text",
            "قال تعالى: ﴿الحمد لله رب العالمين﴾",
        ],
        stdout=buffer,
    )
    payload = json.loads(buffer.getvalue())
    assert (
        code == 0 and payload[0]["verdict"] == "EXACT" and payload[0]["matches"][0]["ref"] == "1:2"
    )


def test_cli_reads_file(jsonl_files, tmp_path):
    q, h = jsonl_files
    f = tmp_path / "in.txt"
    f.write_text("قال رسول الله ﷺ: «إنما الأعمال بالنيات وإنما لكل امرئ ما نوى»", encoding="utf-8")
    buffer = io.StringIO()
    assert (
        main(["--hadith-jsonl", str(h), "--quran-jsonl", str(q), "--file", str(f)], stdout=buffer)
        == 0
    )
    assert json.loads(buffer.getvalue())[0]["source"] == "hadith"


def test_cli_requires_reference_data(capsys):
    assert main(["--text", "x"]) == 2
    assert "provide --quran-jsonl" in capsys.readouterr().err


def test_api_check_endpoint(service):
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    from athar_quotes.interfaces.api import create_app

    client = TestClient(create_app(service))
    assert client.get("/health").json() == {"status": "ok"}
    body = client.post("/v1/check", json={"text": "قال تعالى: ﴿اهدنا الصراط المستقيم﴾"}).json()
    assert body["results"][0]["matches"][0]["ref"] == "1:6"
