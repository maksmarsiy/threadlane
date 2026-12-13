"""Сборка публичной ленты из результатов одной выборки."""

import time
from datetime import UTC

from sqlalchemy.orm import Session

from app.core.signing import media_path
from app.queries.feed import feed_rows
from app.schemas.feed import FeedParams, FeedTweet, LikeSummary
from app.schemas.users import UserSummary


def get_feed(
    session: Session, user_id: int, params: FeedParams, key: bytes
) -> list[FeedTweet]:
    """Выдать всем ссылкам одной страницы общий срок действия."""
    rows = feed_rows(session, user_id, params.skip, params.limit)
    now = int(time.time())
    return [
        FeedTweet(
            id=tweet.id,
            content=tweet.content,
            stamp=tweet.created_at.astimezone(UTC),
            author=UserSummary(id=tweet.author_id, name=name),
            attachments=[media_path(key, item_id, now) for item_id in ids or []],
            likes=[LikeSummary.model_validate(reader) for reader in readers or []],
        )
        for tweet, name, ids, readers in rows
    ]
