"""Создание и удаление публикаций со всеми связанными данными."""

from sqlalchemy.orm import Session

from app.core.errors import Forbidden, MediaConflict, NotFound
from app.db.models import Media, Tweet
from app.queries.tweets import lock_media, lock_tweet
from app.schemas.tweets import TweetCreate


def prepare_attachments(
    session: Session, author_id: int, ids: list[int]
) -> list[Media]:
    """Проверить весь набор до изменения хотя бы одной строки."""
    if not ids:
        return []
    media = lock_media(session, ids)
    if len(media) != len(ids):
        raise NotFound
    if any(item.owner_id != author_id for item in media.values()):
        raise Forbidden
    if any(item.tweet_id is not None for item in media.values()):
        raise MediaConflict
    return [media[item_id] for item_id in ids]


def create_tweet(session: Session, author_id: int, data: TweetCreate) -> int:
    """Зафиксировать текст, привязки и позиции одним коммитом."""
    attachments = prepare_attachments(session, author_id, data.tweet_media_ids)
    for position, item in enumerate(attachments):
        item.position = position
    tweet = Tweet(author_id=author_id, content=data.tweet_data, attachments=attachments)
    session.add(tweet)
    session.commit()
    return tweet.id


def delete_tweet(session: Session, author_id: int, tweet_id: int) -> None:
    """Проверить авторство до каскадного удаления вложений и лайков."""
    tweet = lock_tweet(session, tweet_id)
    if tweet is None:
        raise NotFound
    if tweet.author_id != author_id:
        raise Forbidden
    session.delete(tweet)
    session.commit()
