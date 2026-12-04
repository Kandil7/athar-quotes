"""Regression guard: verifier output must not depend on Python's string hash order."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).with_name("_hash_seed_dump.py")
SRC = Path(__file__).resolve().parents[2] / "src"
SHARED = "الحمد لله رب العالمين"


def _write_corpus(path: Path) -> None:
    rows = [{"ref": f"t:a{i}", "text": f"سبحان {SHARED}"} for i in range(20)]
    rows += [{"ref": f"t:b{i}", "text": f"يسبح {SHARED}"} for i in range(20)]
    path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows), encoding="utf-8"
    )


def _write_cases(path: Path) -> None:
    cases = [
        # Every record earns the same number of candidate votes here, so the
        # selected documents (and therefore the returned refs) are decided by
        # the tie-break alone.
        {"id": "tie-probe", "text": f"سبحان يسبح {SHARED}"},
        {"id": "exact", "text": f"سبحان {SHARED}"},
    ]
    path.write_text(json.dumps(cases, ensure_ascii=False), encoding="utf-8")


def _run(corpus: Path, cases: Path, out: Path, hash_seed: str) -> list[dict]:
    env = os.environ.copy()
    env["PYTHONHASHSEED"] = hash_seed
    env["PYTHONPATH"] = os.pathsep.join(
        part for part in (str(SRC), env.get("PYTHONPATH", "")) if part
    )
    subprocess.run(
        [sys.executable, str(SCRIPT), str(corpus), str(cases), str(out)],
        check=True,
        env=env,
    )
    return json.loads(out.read_text(encoding="utf-8"))


def test_verifier_output_does_not_depend_on_python_hash_seed(tmp_path):
    corpus, cases = tmp_path / "hadith.jsonl", tmp_path / "cases.json"
    _write_corpus(corpus)
    _write_cases(cases)

    first = _run(corpus, cases, tmp_path / "first.json", "0")
    second = _run(corpus, cases, tmp_path / "second.json", "1")

    assert first == second
    probe = next(row for row in first if row["id"] == "tie-probe")
    assert probe["verdict"] == "NEAR"
    assert len(probe["refs"]) == 3
