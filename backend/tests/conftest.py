"""Изолировать каждый интеграционный тест в собственной схеме PostgreSQL."""

import os
import secrets
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.schema import CreateSchema, DropSchema

from app.core.config import Settings
from app.core.keys import key_digest
from app.db.models import Follow, User
from app.db.session import create_database_engine, create_session_factory
from app.main import create_app


@pytest.fixture
def alembic_config() -> Config:
    return Config(Path(__file__).resolve().parents[1] / "alembic.ini")


@pytest.fixture
def db_engine(alembic_config: Config) -> Iterator[Engine]:
    if os.getenv("THREADLANE_TEST_DB") != "1":
        pytest.skip("Для тестов PostgreSQL задайте THREADLANE_TEST_DB=1 и POSTGRES_*")

    settings = Settings()
    schema = f"test_{uuid4().hex}"
    admin = create_database_engine(settings)
    engine = create_engine(
        settings.database_url, connect_args={"options": f"-csearch_path={schema}"}
    )
    try:
        with admin.begin() as connection:
            connection.execute(CreateSchema(schema))
        try:
            with engine.connect() as connection:
                alembic_config.attributes["connection"] = connection
                command.upgrade(alembic_config, "head")
            yield engine
        finally:
            engine.dispose()
            with admin.begin() as connection:
                connection.execute(DropSchema(schema, cascade=True))
    finally:
        admin.dispose()


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def api(db_engine: Engine) -> FastAPI:
    """Подключить приложение к изолированной схеме без запуска рабочего пула."""
    app = create_app()
    app.state.sessions = create_session_factory(db_engine)
    app.state.demo = False
    app.state.media_signing_key = secrets.token_bytes(32)
    return app


@pytest.fixture
async def client(api: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(
        transport=ASGITransport(app=api), base_url="http://testserver"
    ) as http:
        yield http


@pytest.fixture
def users(api: FastAPI) -> None:
    """Создать одноимённых читателей, взаимную подписку и отдельный профиль."""
    with api.state.sessions.begin() as session:
        first, second, third, fourth = [
            User(id=i, name=name, api_key_hash=key_digest(f"fixture-{i}"))
            for i, name in enumerate(["Анна", "Саша", "Саша", "Олег"], start=1)
        ]
        session.add_all(
            [
                Follow(follower=first, following=second),
                Follow(follower=second, following=first),
                Follow(follower=third, following=first),
                fourth,
            ]
        )
