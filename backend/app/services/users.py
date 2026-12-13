"""Идентификация заранее созданных пользователей."""

from sqlalchemy.orm import Session

from app.core.errors import InvalidApiKey
from app.core.keys import DEMO_USERS, key_digest
from app.db.models import User
from app.queries.users import find_by_digest


def identify_user(session: Session, key: str | None, *, demo: bool) -> User:
    """Запретить известные демоключи в рабочем режиме даже при наличии в БД."""
    if not key or not key.strip():
        raise InvalidApiKey
    if not demo and any(key == demo_key for _, demo_key in DEMO_USERS):
        raise InvalidApiKey
    user = find_by_digest(session, key_digest(key))
    if user is None:
        raise InvalidApiKey
    return user
