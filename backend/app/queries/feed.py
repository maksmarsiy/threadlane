"""Фильтрация и пагинация ленты в одном снимке PostgreSQL."""

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.selectable import CTE

from app.db.models import Follow, Like, Media, Tweet, User

type FeedRow = tuple[Tweet, str, list[int] | None, list[dict[str, object]] | None]

# Число публикаций не может превысить диапазон положительных ID типа INTEGER.
MAX_TWEETS = 2**31 - 1


def ranked_page(user_id: int, skip: int, limit: int | None) -> CTE:
    """Выбрать страницу до присоединения вложений, сохранив записи без лайков."""
    authors = select(Follow.following_id).where(Follow.follower_id == user_id)
    score = func.count(Like.user_id).label("score")
    page = (
        select(Tweet.id, score)
        .outerjoin(Like, Like.tweet_id == Tweet.id)
        .where((Tweet.author_id == user_id) | Tweet.author_id.in_(authors))
        .group_by(Tweet.id)
        .order_by(score.desc(), Tweet.created_at.desc(), Tweet.id.desc())
    )
    if limit is not None:
        page = page.offset(skip).limit(min(limit, MAX_TWEETS))
    return page.cte("page")


def feed_rows(
    session: Session, user_id: int, skip: int, limit: int | None
) -> Sequence[FeedRow]:
    """Собрать два независимых списка для страницы без чтения media.content."""
    if skip >= MAX_TWEETS:
        return []
    page = ranked_page(user_id, skip, limit)
    media_ids = func.array_agg(Media.id).aggregate_order_by(Media.position)
    images = (
        select(Media.tweet_id, media_ids.label("ids"))
        .join(page, page.c.id == Media.tweet_id)
        .group_by(Media.tweet_id)
        .subquery()
    )
    reader = func.json_build_object("user_id", User.id, "name", User.name)
    readers = func.json_agg(reader).aggregate_order_by(User.id)
    likes = (
        select(Like.tweet_id, readers.label("readers"))
        .join(page, page.c.id == Like.tweet_id)
        .join(User, User.id == Like.user_id)
        .group_by(Like.tweet_id)
        .subquery()
    )
    query = (
        select(Tweet, User.name, images.c.ids, likes.c.readers)
        .select_from(Tweet)
        .join(page, page.c.id == Tweet.id)
        .join(User, User.id == Tweet.author_id)
        .outerjoin(images, images.c.tweet_id == Tweet.id)
        .outerjoin(likes, likes.c.tweet_id == Tweet.id)
        .order_by(page.c.score.desc(), Tweet.created_at.desc(), Tweet.id.desc())
    )
    return session.execute(query).all()
