"""Поиск пользователей и их связей."""

from collections.abc import Sequence

from sqlalchemy import literal, select
from sqlalchemy.orm import Session

from app.db.models import MAX_ID, Follow, User


def find_by_digest(session: Session, digest: str) -> User | None:
    """Найти единственного владельца ключа."""
    return session.scalar(select(User).where(User.api_key_hash == digest))


def find_by_id(session: Session, user_id: int) -> User | None:
    """Найти профиль, в том числе в карте объектов текущей сессии."""
    if user_id > MAX_ID:
        return None
    return session.get(User, user_id)


def profile_links(session: Session, user_id: int) -> Sequence[tuple[int, str, bool]]:
    """Получить обе стороны подписок одним запросом с признаком подписчика."""
    followers = (
        select(User.id, User.name, literal(True))
        .join(Follow, Follow.follower_id == User.id)
        .where(Follow.following_id == user_id)
    )
    following = (
        select(User.id, User.name, literal(False))
        .join(Follow, Follow.following_id == User.id)
        .where(Follow.follower_id == user_id)
    )
    links = followers.union_all(following).order_by(User.id)
    return session.execute(links).all()
