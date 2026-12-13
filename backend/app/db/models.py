"""Модели данных и ограничения целостности Threadlane."""

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# Верхняя граница положительных идентификаторов PostgreSQL INTEGER.
MAX_ID = 2**31 - 1


class Base(DeclarativeBase):
    """Общая metadata для SQLAlchemy и Alembic."""


bootstrap_state = Table(
    "bootstrap_state",
    Base.metadata,
    Column("name", String, primary_key=True),
)


class CreatedAtMixin:
    """Назначить время создания на стороне PostgreSQL."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class User(CreatedAtMixin, Base):
    """Заранее созданный пользователь с уникальным отпечатком ключа."""

    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("api_key_hash", name="uq_users_api_key_hash"),)

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    name: Mapped[str]
    api_key_hash: Mapped[str]


class Tweet(CreatedAtMixin, Base):
    """Публикация с автором, отметками и вложениями."""

    __tablename__ = "tweets"
    __table_args__ = (Index("ix_tweets_author_created_at", "author_id", "created_at"),)

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    content: Mapped[str] = mapped_column(Text)

    author: Mapped[User] = relationship()
    likes: Mapped[list[Like]] = relationship(
        back_populates="tweet", passive_deletes="all"
    )
    attachments: Mapped[list[Media]] = relationship(
        back_populates="tweet", order_by="Media.position", passive_deletes="all"
    )


class Like(CreatedAtMixin, Base):
    """Одна отметка от пользователя на публикацию."""

    __tablename__ = "likes"

    tweet_id: Mapped[int] = mapped_column(
        ForeignKey("tweets.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)

    tweet: Mapped[Tweet] = relationship(back_populates="likes")
    user: Mapped[User] = relationship()


class Follow(CreatedAtMixin, Base):
    """Направленная связь от читающего пользователя к автору."""

    __tablename__ = "follows"
    __table_args__ = (
        CheckConstraint(
            "follower_id <> following_id", name="ck_follows_distinct_users"
        ),
        Index("ix_follows_following_follower", "following_id", "follower_id"),
    )

    follower_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    following_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)

    follower: Mapped[User] = relationship(foreign_keys=[follower_id])
    following: Mapped[User] = relationship(foreign_keys=[following_id])


class Media(CreatedAtMixin, Base):
    """Изображение владельца с необязательной привязкой к публикации."""

    __tablename__ = "media"
    __table_args__ = (
        CheckConstraint(
            "(tweet_id IS NULL) = (position IS NULL)", name="ck_media_binding"
        ),
        CheckConstraint("position >= 0", name="ck_media_position"),
        CheckConstraint(
            "size_bytes > 0 AND size_bytes = octet_length(content)",
            name="ck_media_size",
        ),
        UniqueConstraint("tweet_id", "position", name="uq_media_tweet_position"),
        Index(
            "ix_media_unattached_created_at",
            "created_at",
            postgresql_where=text("tweet_id IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    tweet_id: Mapped[int | None] = mapped_column(
        ForeignKey("tweets.id", ondelete="CASCADE")
    )
    content: Mapped[bytes] = mapped_column(deferred=True)
    content_type: Mapped[str]
    size_bytes: Mapped[int]
    position: Mapped[int | None]

    owner: Mapped[User] = relationship()
    tweet: Mapped[Tweet | None] = relationship(back_populates="attachments")
