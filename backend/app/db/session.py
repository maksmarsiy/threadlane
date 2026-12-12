"""Подключение к PostgreSQL и создание синхронных сессий."""

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings


def create_database_engine(settings: Settings) -> Engine:
    """Проверять соединения при выдаче из пула и скрывать параметры SQL в ошибках."""
    return create_engine(
        settings.database_url, pool_pre_ping=True, hide_parameters=True
    )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Создать фабрику сессий для отдельных единиц работы."""
    return sessionmaker(engine, expire_on_commit=False)
