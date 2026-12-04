"""Enforces the dependency rule: imports may only point inwards."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "src" / "athar_quotes"
FORBIDDEN = {
    "domain": {"application", "infrastructure", "interfaces", "composition"},
    "application": {"infrastructure", "interfaces", "composition"},
    "infrastructure": {"application", "interfaces", "composition"},
    "interfaces": {"infrastructure.matching"},
}


def _imports(path: Path):
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if (
            isinstance(node, ast.ImportFrom)
            and node.module
            and node.module.startswith("athar_quotes.")
        ):
            yield node.module.removeprefix("athar_quotes.")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("athar_quotes."):
                    yield alias.name.removeprefix("athar_quotes.")


def test_dependency_rule():
    violations = []
    for layer, banned in FORBIDDEN.items():
        for file in (ROOT / layer).rglob("*.py"):
            for target in _imports(file):
                if any(target == b or target.startswith(b + ".") for b in banned):
                    violations.append(f"{file.relative_to(ROOT)} -> {target}")
    assert not violations, violations


def test_domain_has_no_third_party_imports():
    for file in (ROOT / "domain").rglob("*.py"):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import | ast.ImportFrom):
                root = (
                    (node.module or "").split(".")[0]
                    if isinstance(node, ast.ImportFrom)
                    else node.names[0].name.split(".")[0]
                )
                assert root in {
                    "athar_quotes",
                    "__future__",
                    "collections",
                    "dataclasses",
                    "enum",
                    "re",
                    "typing",
                    "",
                }, (file, root)
