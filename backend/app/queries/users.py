"""Поиск пользователей по отпечатку ключа."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import User


def find_by_digest(session: Session, digest: str) -> User | None:
    """Найти единственного владельца ключа."""
    return session.scalar(select(User).where(User.api_key_hash == digest))
