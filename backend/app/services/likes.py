"""Установка и снятие отметки текущего пользователя."""

from sqlalchemy.orm import Session

from app.core.errors import NotFound
from app.queries.likes import add_like, remove_like, reserve_tweet


def set_like(session: Session, tweet_id: int, user_id: int, *, liked: bool) -> None:
    """Применять повторные запросы только к существующей публикации."""
    if not reserve_tweet(session, tweet_id):
        raise NotFound
    if liked:
        add_like(session, tweet_id, user_id)
    else:
        remove_like(session, tweet_id, user_id)
    session.commit()
