import csv
import importlib.util
import json
import math
import sys
from pathlib import Path

import pytest


def _load(name: str):
    path = Path(__file__).resolve().parents[2] / "tools" / "eval" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_wilson_zero_n():
    score = _load("score_eval")
    lo, hi = score.wilson(0, 0)
    assert math.isnan(lo) and math.isnan(hi)


def test_wilson_bounds():
    score = _load("score_eval")
    lo, hi = score.wilson(0, 10)
    assert 0.0 <= lo <= hi <= 1.0
    assert lo == 0.0
    lo2, hi2 = score.wilson(10, 10)
    assert 0.0 <= lo2 <= hi2 <= 1.0
    assert hi2 == 1.0


def test_score_eval_refuses_under_95_percent(tmp_path, monkeypatch, capsys):
    score = _load("score_eval")
    labels = tmp_path / "labels.csv"
    with labels.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["row_id", "text_label", "ref_label"])
        w.writeheader()
        for i in range(100):
            w.writerow(
                {
                    "row_id": f"r{i}",
                    "text_label": "CORRECT_VERBATIM" if i < 94 else "",
                    "ref_label": "",
                }
            )
    sealed = tmp_path / "sealed.jsonl"
    sealed.write_text(
        "".join(
            json.dumps({"row_id": f"r{i}", "verdict": "EXACT", "candidate_ref_status": None}) + "\n"
            for i in range(100)
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        sys, "argv", ["score_eval.py", "--labels", str(labels), "--sealed", str(sealed)]
    )
    with pytest.raises(SystemExit) as e:
        score.main()
    assert "refusing to score" in str(e.value)


def test_score_eval_runs_at_95_percent(tmp_path, monkeypatch, capsys):
    score = _load("score_eval")
    labels = tmp_path / "labels.csv"
    with labels.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["row_id", "text_label", "ref_label"])
        w.writeheader()
        for i in range(100):
            w.writerow(
                {
                    "row_id": f"r{i}",
                    "text_label": "CORRECT_VERBATIM" if i < 95 else "",
                    "ref_label": "",
                }
            )
    sealed = tmp_path / "sealed.jsonl"
    sealed.write_text(
        "".join(
            json.dumps(
                {
                    "row_id": f"r{i}",
                    "prompt_id": "p1",
                    "verdict": "EXACT",
                    "candidate_ref_status": None,
                }
            )
            + "\n"
            for i in range(100)
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        sys, "argv", ["score_eval.py", "--labels", str(labels), "--sealed", str(sealed)]
    )
    score.main()
    out = capsys.readouterr().out
    assert "label counts" in out
    assert "FALSE-CONFIRM" in out
