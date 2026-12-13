"""Контроль общего пула при конкурентных обращениях к разным маршрутам."""

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from threading import Lock

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import Engine, create_engine, func, select
from sqlalchemy.orm import Session

from app.db.session import MAX_CONNECTIONS, MAX_OVERFLOW, POOL_SIZE


@pytest.mark.anyio
async def test_requests_share_session_limit(
    api: FastAPI, client: AsyncClient, db_engine: Engine, users: None
) -> None:
    """Запросы сверх ёмкости пула не должны блокировать все потоки FastAPI."""
    with db_engine.connect() as connection:
        schema = connection.scalar(select(func.current_schema()))
    engine = create_engine(
        db_engine.url,
        connect_args={"options": f"-csearch_path={schema}"},
        pool_size=POOL_SIZE,
        max_overflow=MAX_OVERFLOW,
        pool_timeout=0.5,
    )
    lock = Lock()
    opened = active = peak = 0

    @contextmanager
    def sessions() -> Iterator[Session]:
        nonlocal opened, active, peak
        with lock:
            opened += 1
            active += 1
            peak = max(active, peak)
        try:
            with Session(engine) as session:
                yield session
        finally:
            with lock:
                active -= 1

    api.state.sessions = sessions
    paths = ["/api/users/me", "/api/users/2", "/api/tweets"] * 27
    try:
        responses = await asyncio.gather(
            *(client.get(path, headers={"api-key": "fixture-1"}) for path in paths)
        )
    finally:
        engine.dispose()

    assert [r.status_code for r in responses] == [200] * len(paths)
    assert opened == len(paths)
    assert active == 0
    assert peak <= MAX_CONNECTIONS
