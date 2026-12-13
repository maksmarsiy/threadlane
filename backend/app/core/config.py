"""Настройки подключения к PostgreSQL и режима запуска."""

from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings
from sqlalchemy import URL


class Settings(BaseSettings):
    """Загрузить настройки сервера из переменных окружения."""

    threadlane_mode: Literal["production", "demo"] = "production"
    media_signing_key_file: Path | None = None
    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5432
    postgres_user: str = "threadlane"
    postgres_db: str = "threadlane"
    postgres_password: SecretStr

    @property
    def database_url(self) -> URL:
        """Собрать URL Psycopg с корректной обработкой спецсимволов в пароле."""
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )
