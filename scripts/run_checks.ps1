$ErrorActionPreference = "Stop"
uv run ruff check .
uv run mypy src
uv run pytest -q
