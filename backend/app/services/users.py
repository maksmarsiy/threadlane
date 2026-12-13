"""Идентификация заранее созданных пользователей."""

from sqlalchemy.orm import Session

from app.core.errors import InvalidApiKey, UserNotFound
from app.core.keys import DEMO_USERS, key_digest
from app.db.models import User
from app.queries.users import find_by_digest, find_by_id, profile_links
from app.schemas.users import Profile, UserSummary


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


def require_user(session: Session, user_id: int) -> User:
    """Проверить существование запрошенного пользователя."""
    user = find_by_id(session, user_id)
    if user is None:
        raise UserNotFound
    return user


def get_profile(session: Session, user: User) -> Profile:
    """Разделить читателей и авторов, сохранив взаимные связи в обоих списках."""
    followers: list[UserSummary] = []
    following: list[UserSummary] = []
    for user_id, name, is_follower in profile_links(session, user.id):
        contacts = followers if is_follower else following
        contacts.append(UserSummary(id=user_id, name=name))
    return Profile(id=user.id, name=user.name, followers=followers, following=following)
