"""Проверка режима образа до миграций и подключения к базе."""

import os
import subprocess
from pathlib import Path

import pytest

ENTRYPOINT = Path(__file__).resolve().parents[1] / "entrypoint.sh"


@pytest.mark.parametrize(
    ("expected", "marker", "allowed"),
    [
        ("production", "production", True),
        ("demo", "demo", True),
        ("production", "demo", False),
        ("demo", "production", False),
        ("production", None, False),
        ("demo", "", False),
        ("unknown", "unknown", False),
        ("", "production", False),
    ],
)
def test_mode_guard(
    tmp_path: Path, expected: str, marker: str | None, allowed: bool
) -> None:
    if marker is not None:
        (tmp_path / "frontend-mode").write_text(marker + "\n")

    # Не запускаем настоящие миграции, заполнение БД и HTTP-сервер.
    for command in ("alembic", "python", "uvicorn"):
        stub = tmp_path / command
        stub.write_text('#!/bin/sh\necho "${0##*/} $*"\n')
        stub.chmod(0o700)

    result = subprocess.run(
        ["sh", str(ENTRYPOINT)],
        cwd=tmp_path,
        env={"PATH": f"{tmp_path}:{os.defpath}", "THREADLANE_MODE": expected},
        capture_output=True,
        text=True,
        timeout=5,
    )
    if allowed:
        assert result.returncode == 0, result.stderr
        assert result.stdout.splitlines() == [
            "alembic upgrade head",
            "python -m app.db.seed",
            "uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-access-log",
        ]
    else:
        assert result.returncode != 0
        assert result.stderr
        assert not result.stdout
