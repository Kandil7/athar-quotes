import io
import json

from athar_quotes.interfaces.eval_cli import main


def test_eval_cli_runs_synthetic_cases_and_writes_json(jsonl_files, tmp_path):
    q, h = jsonl_files
    report_path = tmp_path / "report.json"
    buffer = io.StringIO()
    code = main(
        [
            "--quran-jsonl",
            str(q),
            "--hadith-jsonl",
            str(h),
            "--synthetic",
            "3",
            "--out",
            str(report_path),
        ],
        stdout=buffer,
    )
    assert code == 0 and "overall pass rate" in buffer.getvalue()
    assert json.loads(report_path.read_text(encoding="utf-8"))["total"] > 0


def test_eval_cli_requires_cases(jsonl_files, capsys):
    q, h = jsonl_files
    assert main(["--quran-jsonl", str(q), "--hadith-jsonl", str(h)]) == 2
    assert "no cases" in capsys.readouterr().err
