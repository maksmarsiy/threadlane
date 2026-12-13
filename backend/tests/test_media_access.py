"""Доступ по подписи и безопасная очистка непривязанных изображений."""

import asyncio
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from pydantic import SecretStr
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import Forbidden
from app.core.signing import load_signing_key, media_path, verify_token
from app.db.models import Media, Tweet
from app.db.session import create_session_factory
from app.main import create_app, lifespan
from app.queries.tweets import lock_media
from app.services.media import cleanup_uploads


def test_key_configuration(tmp_path: Path) -> None:
    path = tmp_path / "secret"
    settings = Settings(
        postgres_password=SecretStr("unused"),
        threadlane_mode="production",
        media_signing_key_file=None,
    )
    with pytest.raises(RuntimeError):
        load_signing_key(settings)
    settings.media_signing_key_file = path
    with pytest.raises(RuntimeError):
        load_signing_key(settings)
    path.write_bytes(secrets.token_bytes(31))
    with pytest.raises(RuntimeError):
        load_signing_key(settings)
    key = secrets.token_bytes(32)
    path.write_bytes(key)
    assert load_signing_key(settings) == key


def test_signature_and_expiry() -> None:
    key = secrets.token_bytes(32)
    token = media_path(key, 1, 100).split("/")[-1]
    assert verify_token(key, token, 3699) == 1
    with pytest.raises(Forbidden):
        verify_token(key, token, 3700)
    with pytest.raises(Forbidden):
        verify_token(secrets.token_bytes(32), token, 100)
    for invalid in [
        "",
        "текст",
        "0" + token,
        "2" + token[1:],
        token.replace(".3700.", ".3701."),
    ]:
        with pytest.raises(Forbidden):
            verify_token(key, invalid, 100)


def image(item_id: int, age: int = 0) -> Media:
    return Media(
        id=item_id,
        owner_id=1,
        content=b"data",
        content_type="image/jpeg",
        size_bytes=4,
        created_at=datetime.now(UTC) - timedelta(hours=age),
    )


@pytest.mark.anyio
async def test_image_requires_valid_token_and_attached_row(
    api: FastAPI, client: AsyncClient, users: None
) -> None:
    key = api.state.media_signing_key
    now = int(datetime.now(UTC).timestamp())
    url = media_path(key, 1, now)
    with api.state.sessions.begin() as session:
        session.add(image(1))
    assert (await client.get(url)).status_code == 404
    with api.state.sessions.begin() as session:
        item = session.get_one(Media, 1)
        item.position = 0
        session.add(Tweet(id=1, author_id=1, content="Текст", attachments=[item]))
    response = await client.get(url)
    assert response.status_code == 200 and response.content == b"data"
    assert response.headers["Content-Type"] == "image/jpeg"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Cache-Control"] == "private, no-store"
    for invalid in [url + "0", media_path(key, 1, now - 3600), "/media/bad"]:
        response = await client.get(invalid)
        assert response.status_code == 403
        assert response.json()["error_type"] == "Forbidden"

    await client.delete("/api/tweets/1", headers={"api-key": "fixture-1"})
    assert (await client.get(url)).status_code == 404


def test_cleanup_skips_locked_fresh_and_published(
    db_engine: Engine, users: None
) -> None:
    sessions = create_session_factory(db_engine)
    with sessions.begin() as session:
        session.add_all([image(1, 25), image(2, 23), image(3, 26)])

    with sessions.begin() as writer:
        item = lock_media(writer, [3])[3]
        cleanup_uploads(sessions)
        item.position = 0
        writer.add(Tweet(author_id=1, content="Текст", attachments=[item]))

    cleanup_uploads(sessions)
    with Session(db_engine) as session:
        assert set(session.scalars(select(Media.id))) == {2, 3}


@pytest.mark.anyio
async def test_demo_start_cleans_old_files_and_rotates_key(
    db_engine: Engine, users: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("THREADLANE_MODE", "demo")
    monkeypatch.delenv("MEDIA_SIGNING_KEY_FILE", raising=False)
    app = create_app()
    with Session(db_engine) as session:
        session.add(image(1, 25))
        session.commit()
    with patch("app.main.create_database_engine", return_value=db_engine):
        async with lifespan(app):
            key = app.state.media_signing_key
            await asyncio.sleep(0)
        async with lifespan(app):
            assert app.state.media_signing_key != key
    with Session(db_engine) as session:
        assert session.get(Media, 1) is None
