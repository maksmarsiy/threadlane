"""Лента подписок и своих публикаций, рейтинг и запросы к PostgreSQL."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import Engine, event

from app.db.models import Like, Media, Tweet
from app.schemas.feed import FeedParams

PATH = "/api/tweets"
HEADERS = {"api-key": "fixture-1"}


def test_page_number_is_one_based() -> None:
    assert FeedParams().skip == 0
    assert FeedParams(offset=2, limit=5).skip == 5


@pytest.fixture
def ranked(api: FastAPI, users: None) -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    with api.state.sessions.begin() as session:
        posts = [
            Tweet(
                id=i,
                author_id=1 if i % 2 else 2,
                content=f"Запись {i}",
                created_at=start + timedelta(hours=i // 2),
            )
            for i in range(1, 13)
        ]
        posts[3].created_at = start + timedelta(hours=4, minutes=30)
        posts[0].likes = [Like(user_id=3), Like(user_id=1)]
        posts[1].likes = [Like(user_id=4)]
        posts[1].attachments = [
            Media(
                id=i,
                owner_id=2,
                content=bytes([i]),
                size_bytes=1,
                content_type="image/png",
                position=4 - i,
            )
            for i in range(1, 5)
        ]
        posts.append(
            Tweet(
                id=13,
                author_id=3,
                content="Только читатель",
                likes=[Like(user_id=i) for i in [1, 2, 3]],
            )
        )
        session.add_all(posts)


async def ids(client: AsyncClient, query: str = "") -> list[int]:
    response = await client.get(PATH + query, headers=HEADERS)
    assert response.status_code == 200
    assert response.json()["result"] is True
    return [post["id"] for post in response.json()["tweets"]]


@pytest.mark.anyio
async def test_order_and_pagination_after_changes(
    client: AsyncClient, ranked: None
) -> None:
    expected = [1, 2, 12, 11, 10, 4, 9, 8, 7, 6, 5, 3]
    assert await ids(client) == expected
    for page in [1, 2, 3, 4]:
        assert (
            await ids(client, f"?offset={page}&limit=5")
            == expected[(page - 1) * 5 : page * 5]
        )
    assert await ids(client, "?offset=99999999999999999999&limit=5") == []
    assert await ids(client, "?offset=1&limit=99999999999999999999") == expected

    assert (await client.post(PATH + "/12/likes", headers=HEADERS)).status_code == 200
    assert await ids(client, "?offset=1&limit=2") == [1, 12]
    assert await ids(client, "?offset=2&limit=2") == [2, 11]
    await client.delete(PATH + "/12/likes", headers=HEADERS)
    assert await ids(client) == expected


@pytest.mark.anyio
async def test_card_contract_and_ordered_links(
    client: AsyncClient, ranked: None
) -> None:
    response = await client.get(PATH, headers=HEADERS)
    assert response.status_code == 200
    posts = response.json()["tweets"]
    assert posts[0] == {
        "id": 1,
        "content": "Запись 1",
        "stamp": "2026-01-01T00:00:00Z",
        "author": {"id": 1, "name": "Анна"},
        "attachments": [],
        "likes": [{"user_id": 1, "name": "Анна"}, {"user_id": 3, "name": "Саша"}],
    }
    assert posts[1]["likes"] == [{"user_id": 4, "name": "Олег"}]
    assert posts[1]["author"] == {"id": 2, "name": "Саша"}
    assert posts[2]["likes"] == []
    contents = []
    for path in posts[1]["attachments"]:
        assert path.startswith("/media/")
        image = await client.get(path)
        assert image.status_code == 200
        contents.append(image.content)
    assert contents == [bytes([i]) for i in [4, 3, 2, 1]]


@pytest.mark.anyio
async def test_constant_query_count_without_blob(
    client: AsyncClient, db_engine: Engine, ranked: None
) -> None:
    statements: list[str] = []

    def record(conn: object, cursor: object, statement: str, *args: object) -> None:
        statements.append(statement.lower())

    event.listen(db_engine, "before_cursor_execute", record)
    try:
        for query in ["?offset=1&limit=1", ""]:
            statements.clear()
            assert await ids(client, query)
            # Один запрос на идентификацию и один на всю выдачу.
            assert len(statements) == 2
            assert "media.id" in statements[1]
            assert "media.content" not in statements[1]
    finally:
        event.remove(db_engine, "before_cursor_execute", record)


@pytest.mark.anyio
async def test_empty_feed_and_errors(client: AsyncClient, users: None) -> None:
    assert await ids(client) == []
    for headers in [{}, {"api-key": "unknown"}]:
        assert (await client.get(PATH, headers=headers)).status_code == 401
    for query in [
        "offset=1",
        "limit=5",
        "offset=0&limit=1",
        "offset=2&limit=-1",
        "offset=1.0&limit=1",
        "offset=1&limit=x",
        "offset=&limit=2",
    ]:
        response = await client.get(PATH + "?" + query, headers=HEADERS)
        assert response.status_code == 422
        assert response.json()["error_type"] == "ValidationError"


@pytest.mark.anyio
async def test_feed_after_last_unfollow_and_first_refollow(
    client: AsyncClient, ranked: None
) -> None:
    """Свой автор входит в выборку ровно один раз независимо от числа подписок."""
    path = "/api/users/2/follow"
    assert (await client.delete(path, headers=HEADERS)).status_code == 200
    own = [1, 11, 9, 7, 5, 3]
    assert await ids(client) == own
    assert await ids(client, "?offset=2&limit=3") == own[3:]
    assert (await client.post(path, headers=HEADERS)).status_code == 200
    assert await ids(client, "?offset=1&limit=3") == [1, 2, 12]
