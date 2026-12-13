"""Изменение лайков без гонки с удалением публикации."""

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models import MAX_ID, Like, Tweet


def reserve_tweet(session: Session, tweet_id: int) -> bool:
    """Удержать ключ до конца транзакции, разрешив другие лайки параллельно."""
    if tweet_id > MAX_ID:
        return False
    query = (
        select(Tweet.id)
        .where(Tweet.id == tweet_id)
        .with_for_update(read=True, key_share=True)
    )
    return session.scalar(query) is not None


def add_like(session: Session, tweet_id: int, user_id: int) -> None:
    """При повторе сохранить исходную отметку."""
    session.execute(
        insert(Like)
        .values(tweet_id=tweet_id, user_id=user_id)
        .on_conflict_do_nothing(index_elements=[Like.tweet_id, Like.user_id])
    )


def remove_like(session: Session, tweet_id: int, user_id: int) -> None:
    """Снять отметку только у выбранного пользователя и публикации."""
    session.execute(
        delete(Like).where(Like.tweet_id == tweet_id, Like.user_id == user_id)
    )
