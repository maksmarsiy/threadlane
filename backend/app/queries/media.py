"""Чтение опубликованных и очистка непривязанных изображений."""

from datetime import timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.db.models import Media


def published_image(session: Session, media_id: int) -> tuple[bytes, str] | None:
    """Прочитать содержимое только при наличии связи с публикацией."""
    query = select(Media.content, Media.content_type).where(
        Media.id == media_id, Media.tweet_id.is_not(None)
    )
    return session.execute(query).one_or_none()


def delete_abandoned(session: Session) -> None:
    """Пропустить файлы в работе и повторно проверить отсутствие привязки."""
    abandoned = (
        select(Media.id)
        .where(
            Media.tweet_id.is_(None),
            Media.created_at < func.now() - timedelta(hours=24),
        )
        .with_for_update(skip_locked=True)
    )
    session.execute(
        delete(Media)
        .where(Media.id.in_(abandoned), Media.tweet_id.is_(None))
        .execution_options(synchronize_session=False)
    )
