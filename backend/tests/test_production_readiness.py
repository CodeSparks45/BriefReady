"""Phase 7 focused production-readiness tests."""

from __future__ import annotations

import pathlib
import sys

import pytest

BACKEND_ROOT = pathlib.Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import normalize_database_url  # noqa: E402


@pytest.mark.parametrize(
    "raw,expected",
    [
        (
            "postgres://user:p%40ss@host.example:5432/briefready",
            "postgresql+psycopg://user:p%40ss@host.example:5432/briefready",
        ),
        (
            "postgresql://user:pass@host.example:5432/briefready?sslmode=require",
            "postgresql+psycopg://user:pass@host.example:5432/briefready?sslmode=require",
        ),
        (
            "postgresql+psycopg://user:pass@host.example:5432/briefready",
            "postgresql+psycopg://user:pass@host.example:5432/briefready",
        ),
        (
            "sqlite:///./briefready_dev.db",
            "sqlite:///./briefready_dev.db",
        ),
        (
            "",
            "sqlite:///./briefready_dev.db",
        ),
    ],
)
def test_normalize_database_url(raw: str, expected: str) -> None:
    assert normalize_database_url(raw) == expected


def test_render_blueprint_present_and_contains_no_secrets() -> None:
    render_yaml = REPO_ROOT / "render.yaml"
    assert render_yaml.is_file()
    content = render_yaml.read_text(encoding="utf-8")
    assert "alembic upgrade head" in content
    assert "/api/health" in content
    assert "gemini-3.5-flash-lite" in content
    assert "gemini-2.0-flash" not in content
    assert "AIza" not in content
