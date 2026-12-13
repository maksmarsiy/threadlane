"""Блокировки публикаций и вложений внутри транзакции сервиса."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Media, Tweet


def lock_media(session: Session, ids: list[int]) -> dict[int, Media]:
    """Блокировать строки в одном порядке независимо от порядка вложений."""
    query = select(Media).where(Media.id.in_(ids)).order_by(Media.id).with_for_update()
    return {item.id: item for item in session.scalars(query)}


def lock_tweet(session: Session, tweet_id: int) -> Tweet | None:
    """Исключить параллельное удаление той же публикации."""
    return session.get(Tweet, tweet_id, with_for_update=True)
