"""Изолировать каждый интеграционный тест в собственной схеме PostgreSQL."""

import os
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine
from sqlalchemy.schema import CreateSchema, DropSchema

from app.core.config import Settings
from app.db.session import create_database_engine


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
