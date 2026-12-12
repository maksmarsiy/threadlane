"""Проверки начальной миграции и целостности данных в PostgreSQL."""

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect, select, text
from sqlalchemy.exc import IntegrityError

from app.db.models import Follow, Like, Media, Tweet, User
from app.db.session import create_session_factory


def test_migration_round_trip(db_engine: Engine, alembic_config: Config) -> None:
    tables = {"users", "tweets", "likes", "follows", "media", "bootstrap_state"}
    with db_engine.connect() as connection:
        alembic_config.attributes["connection"] = connection
        command.check(alembic_config)
        assert set(inspect(connection).get_table_names()) == tables | {
            "alembic_version"
        }
        connection.rollback()

        command.downgrade(alembic_config, "base")
        assert set(inspect(connection).get_table_names()) == {"alembic_version"}
        connection.rollback()

        command.upgrade(alembic_config, "head")
        assert set(inspect(connection).get_table_names()) == tables | {
            "alembic_version"
        }


@pytest.fixture
def sample_rows(db_engine: Engine) -> dict[str, int]:
    with create_session_factory(db_engine).begin() as session:
        author = User(name="Имя", api_key_hash="author-hash")
        reader = User(name="Имя", api_key_hash="reader-hash")
        tweet = Tweet(author=author, content="Публикация для проверки")
        image_fields = {
            "content": b"data",
            "content_type": "image/png",
            "size_bytes": 4,
        }
        session.add_all(
            [
                Like(tweet=tweet, user=reader),
                Follow(follower=reader, following=author),
                Media(owner=author, tweet=tweet, position=0, **image_fields),
                Media(owner=author, **image_fields),
            ]
        )
        session.flush()
        assert tweet.created_at.utcoffset() is not None
        return {"author": author.id, "reader": reader.id, "tweet": tweet.id}


@pytest.mark.parametrize(
    ("sql", "sqlstate"),
    [
        pytest.param(
            "INSERT INTO users (name, api_key_hash) VALUES ('Имя', 'author-hash')",
            "23505",
            id="unique-key-hash",
        ),
        pytest.param(
            "INSERT INTO tweets (author_id, content) VALUES (0, 'Нет автора')",
            "23503",
            id="existing-author",
        ),
        pytest.param(
            "INSERT INTO likes (tweet_id, user_id) VALUES (:tweet, :reader)",
            "23505",
            id="unique-like",
        ),
        pytest.param(
            "INSERT INTO follows (follower_id, following_id) VALUES (:reader, :author)",
            "23505",
            id="unique-follow",
        ),
        pytest.param(
            "INSERT INTO follows (follower_id, following_id) VALUES (:author, :author)",
            "23514",
            id="no-self-follow",
        ),
        pytest.param(
            "UPDATE media SET tweet_id = :tweet WHERE tweet_id IS NULL",
            "23514",
            id="attachment-needs-position",
        ),
        pytest.param(
            "UPDATE media SET position = 1 WHERE tweet_id IS NULL",
            "23514",
            id="position-needs-tweet",
        ),
        pytest.param(
            "UPDATE media SET tweet_id = :tweet, position = 0 WHERE tweet_id IS NULL",
            "23505",
            id="unique-attachment-position",
        ),
        pytest.param(
            "UPDATE media SET position = -1 WHERE tweet_id = :tweet",
            "23514",
            id="non-negative-position",
        ),
        pytest.param(
            "UPDATE media SET size_bytes = 1 WHERE tweet_id = :tweet",
            "23514",
            id="matching-media-size",
        ),
    ],
)
def test_database_constraints(
    db_engine: Engine, sample_rows: dict[str, int], sql: str, sqlstate: str
) -> None:
    with db_engine.begin() as connection, pytest.raises(IntegrityError) as error:
        with connection.begin_nested():
            connection.execute(text(sql), sample_rows)

    assert isinstance(error.value.orig, psycopg.Error)
    assert error.value.orig.sqlstate == sqlstate


def test_delete_tweet_cascades_in_postgres(
    db_engine: Engine, sample_rows: dict[str, int]
) -> None:
    sessions = create_session_factory(db_engine)
    with sessions.begin() as session:
        tweet = session.get_one(Tweet, sample_rows["tweet"])
        assert len(tweet.likes) == len(tweet.attachments) == 1
        session.delete(tweet)

    with sessions() as session:
        assert session.get(Tweet, sample_rows["tweet"]) is None
        assert session.scalars(select(Like)).all() == []
        unattached = session.scalars(select(Media)).one()
        assert unattached.tweet_id is None
        assert unattached.position is None
        assert unattached.content == b"data"
        assert len(session.scalars(select(Follow)).all()) == 1
