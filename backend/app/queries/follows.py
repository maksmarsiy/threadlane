"""Изменение одной направленной связи между пользователями."""

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models import Follow


def add_follow(session: Session, follower_id: int, following_id: int) -> None:
    """Сохранить подписку один раз даже при параллельных запросах."""
    session.execute(
        insert(Follow)
        .values(follower_id=follower_id, following_id=following_id)
        .on_conflict_do_nothing(
            index_elements=[Follow.follower_id, Follow.following_id]
        )
    )


def remove_follow(session: Session, follower_id: int, following_id: int) -> None:
    """Удалить только указанную пару, если она существует."""
    session.execute(
        delete(Follow).where(
            Follow.follower_id == follower_id, Follow.following_id == following_id
        )
    )
