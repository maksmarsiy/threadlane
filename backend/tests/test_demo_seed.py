"""Проверки изоляции, однократности и атомарности демозаполнения."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256

import pytest
from sqlalchemy import Engine, delete, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db import seed
from app.db.models import Follow, Like, Tweet, User, bootstrap_state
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
            sha256(b"test").hexdigest(): "Диана",
            sha256(b"demo-mikhail").hexdigest(): "Максим",
            sha256(b"demo-olga").hexdigest(): "Оксана",
        }
        test_user = session.scalars(
            select(User).where(User.api_key_hash == sha256(b"test").hexdigest())
        ).one()
        subscriptions = select(Follow.following_id).where(
            Follow.follower_id == test_user.id
        )
        tweets = session.scalars(
            select(Tweet).where(Tweet.author_id.in_(subscriptions))
        ).all()
        assert len(tweets) > 10
        assert {len(tweet.likes) for tweet in tweets} == {0, 1, 2}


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
