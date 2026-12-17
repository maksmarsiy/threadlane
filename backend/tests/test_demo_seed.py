"""Проверки изоляции, однократности и атомарности демозаполнения."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256

import pytest
from sqlalchemy import Engine, delete, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db import seed
from app.db.models import Follow, Like, Media, Tweet, User, bootstrap_state
from app.db.session import create_session_factory


def test_production_skips_seed(db_engine: Engine) -> None:
    sessions = create_session_factory(db_engine)
    assert not seed.initialize_demo(Settings(threadlane_mode="production"), sessions)
    with sessions() as session:
        assert session.scalars(select(User)).all() == []
        assert session.scalars(select(bootstrap_state.c.name)).all() == []


def test_concurrent_demo_start_seeds_once(db_engine: Engine) -> None:
    sessions = create_session_factory(db_engine)
    settings = Settings(threadlane_mode="demo")

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(seed.initialize_demo, settings, sessions)
        second = pool.submit(seed.initialize_demo, settings, sessions)
        assert sorted([first.result(timeout=10), second.result(timeout=10)]) == [
            False,
            True,
        ]

    with sessions() as session:
        users = session.scalars(select(User)).all()
        assert {user.api_key_hash: user.name for user in users} == {
            sha256(b"demo-diana").hexdigest(): "Диана",
            sha256(b"demo-maxim").hexdigest(): "Максим",
            sha256(b"demo-oksana").hexdigest(): "Оксана",
        }
        diana = session.scalars(
            select(User).where(User.api_key_hash == sha256(b"demo-diana").hexdigest())
        ).one()
        subscriptions = select(Follow.following_id).where(
            Follow.follower_id == diana.id
        )
        tweets = session.scalars(
            select(Tweet).where(Tweet.author_id.in_(subscriptions))
        ).all()
        assert len(tweets) > 10
        assert {len(tweet.likes) for tweet in tweets} == {0, 1, 2}


def test_existing_demo_database_updates_keys_in_place(db_engine: Engine) -> None:
    sessions = create_session_factory(db_engine)
    settings = Settings(threadlane_mode="demo")
    old_keys = ("test", "demo-mikhail", "demo-olga")
    new_keys = ("demo-diana", "demo-maxim", "demo-oksana")
    with sessions.begin() as session:
        session.execute(bootstrap_state.insert().values(name="demo"))
        diana, maksim, oksana = [
            User(name=name, api_key_hash=sha256(key.encode()).hexdigest())
            for name, key in zip(("Диана", "Максим", "Оксана"), old_keys, strict=True)
        ]
        tweet = Tweet(author=diana, content="Сохранённая публикация")
        session.add_all(
            [
                Follow(follower=diana, following=maksim),
                Like(tweet=tweet, user=oksana),
                Media(
                    owner=diana,
                    tweet=tweet,
                    position=0,
                    content=b"image",
                    content_type="image/png",
                    size_bytes=5,
                ),
                User(name="Другой пользователь", api_key_hash="existing-hash"),
            ]
        )
        session.flush()
        diana_id, maksim_id, oksana_id, tweet_id = (
            diana.id,
            maksim.id,
            oksana.id,
            tweet.id,
        )

    assert not seed.initialize_demo(Settings(threadlane_mode="production"), sessions)
    with sessions() as session:
        assert (
            session.get_one(User, diana_id).api_key_hash == sha256(b"test").hexdigest()
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        starts = [
            pool.submit(seed.initialize_demo, settings, sessions) for _ in range(2)
        ]
        assert [start.result(timeout=10) for start in starts] == [False, False]

    with sessions() as session:
        for user_id, key in zip(
            (diana_id, maksim_id, oksana_id), new_keys, strict=True
        ):
            assert (
                session.get_one(User, user_id).api_key_hash
                == sha256(key.encode()).hexdigest()
            )
        assert session.scalar(
            select(User.name).where(User.api_key_hash == "existing-hash")
        ) == ("Другой пользователь")
        saved = session.scalars(select(Tweet)).one()
        assert (saved.id, saved.author_id, saved.content) == (
            tweet_id,
            diana_id,
            "Сохранённая публикация",
        )
        assert session.scalars(select(Like.user_id)).one() == oksana_id
        assert session.get(Follow, (diana_id, maksim_id)) is not None
        image = session.scalars(select(Media)).one()
        assert (image.owner_id, image.tweet_id, image.content) == (
            diana_id,
            tweet_id,
            b"image",
        )


def test_key_rotation_preserves_an_existing_new_key_owner(db_engine: Engine) -> None:
    sessions = create_session_factory(db_engine)
    with sessions.begin() as session:
        session.add_all(
            User(name=key, api_key_hash=sha256(key.encode()).hexdigest())
            for key in ("demo-mikhail", "demo-maxim", "demo-olga")
        )

    assert not seed.initialize_demo(Settings(threadlane_mode="demo"), sessions)
    with sessions() as session:
        assert {
            user.name: user.api_key_hash for user in session.scalars(select(User))
        } == {
            "demo-mikhail": sha256(b"demo-mikhail").hexdigest(),
            "demo-maxim": sha256(b"demo-maxim").hexdigest(),
            "demo-olga": sha256(b"demo-oksana").hexdigest(),
        }


def test_seed_preserves_existing_database_and_never_repopulates(
    db_engine: Engine,
) -> None:
    sessions = create_session_factory(db_engine)
    settings = Settings(threadlane_mode="demo")
    with sessions.begin() as session:
        session.add(
            User(name="Существующий пользователь", api_key_hash="existing-hash")
        )

    assert not seed.initialize_demo(settings, sessions)
    with sessions.begin() as session:
        assert session.scalars(select(User.name)).one() == "Существующий пользователь"
        session.execute(delete(User))

    assert not seed.initialize_demo(settings, sessions)
    with sessions() as session:
        assert session.scalars(select(User)).all() == []


def test_seed_does_not_restore_deleted_demo_records(db_engine: Engine) -> None:
    sessions = create_session_factory(db_engine)
    settings = Settings(threadlane_mode="demo")
    assert seed.initialize_demo(settings, sessions)
    with sessions.begin() as session:
        session.execute(delete(Like))
        session.execute(delete(Tweet))
        session.execute(delete(Follow))
        session.execute(delete(User))

    assert not seed.initialize_demo(settings, sessions)
    with sessions() as session:
        assert session.scalars(select(User)).all() == []
        assert session.scalars(select(Tweet)).all() == []


def test_seed_failure_leaves_empty_database_for_retry(
    db_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    sessions = create_session_factory(db_engine)
    settings = Settings(threadlane_mode="demo")

    def fail_after_write(session: Session) -> None:
        session.add(User(name="Незавершённая запись", api_key_hash="partial-hash"))
        session.flush()
        raise RuntimeError("ошибка заполнения")

    with monkeypatch.context() as patch:
        patch.setattr(seed, "add_demo_data", fail_after_write)
        with pytest.raises(RuntimeError, match="ошибка заполнения"):
            seed.initialize_demo(settings, sessions)

    with sessions() as session:
        assert session.scalars(select(User)).all() == []
        assert session.scalars(select(bootstrap_state.c.name)).all() == []
    assert seed.initialize_demo(settings, sessions)
