"""Создание публикаций, блокировки, откат и права автора."""

import asyncio
from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from httpx import AsyncClient, Response
from pydantic import ValidationError
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.db.models import Like, Media, Tweet
from app.schemas.tweets import TweetCreate

HEADERS = {"api-key": "fixture-1"}
PATH = "/api/tweets"


@pytest.mark.parametrize("text", ["", " \n\t", "a\x00b", "я" * 4097])
def test_invalid_text(text: str) -> None:
    with pytest.raises(ValidationError):
        TweetCreate(tweet_data=text)


@pytest.mark.parametrize(
    "ids", [[1, 1], [1, 2, 3, 4, 5], [0], [-1], [True], ["1"], [1.0], None]
)
def test_invalid_media_ids(ids: object) -> None:
    with pytest.raises(ValidationError):
        TweetCreate.model_validate({"tweet_data": "Текст", "tweet_media_ids": ids})


@pytest.fixture
def uploads(api: FastAPI, users: None) -> None:
    with api.state.sessions.begin() as session:
        for i in range(1, 6):
            session.add(
                Media(
                    id=i,
                    owner_id=1 if i < 5 else 2,
                    content=b"x",
                    content_type="image/png",
                    size_bytes=1,
                )
            )


async def publish(client: AsyncClient, *ids: int) -> Response:
    return await client.post(
        PATH, headers=HEADERS, json={"tweet_data": "Текст", "tweet_media_ids": ids}
    )


@pytest.mark.anyio
@pytest.mark.usefixtures("users")
async def test_text_only_and_input_errors(client: AsyncClient, api: FastAPI) -> None:
    text = " " + "🐈" * 4094 + "\n"
    response = await client.post(PATH, headers=HEADERS, json={"tweet_data": text})
    assert response.status_code == 200
    with api.state.sessions() as session:
        tweet = session.scalars(select(Tweet)).one()
        assert (tweet.content, tweet.author_id) == (text, 1)
        assert response.json() == {"result": True, "tweet_id": tweet.id}

    for payload in [
        {},
        {"tweet_data": " "},
        {"tweet_data": 47},
        {"tweet_data": "x", "tweet_media_ids": [1, 1]},
    ]:
        invalid = await client.post(PATH, headers=HEADERS, json=payload)
        assert invalid.status_code == 422
        assert invalid.json()["error_type"] == "ValidationError"
    assert (await client.post(PATH, json={"tweet_data": "x"})).status_code == 401
    assert (await client.delete(PATH + "/1")).status_code == 401


@pytest.mark.anyio
async def test_request_limit_before_json(client: AsyncClient) -> None:
    async def chunks() -> AsyncIterator[bytes]:
        yield bytes(65536)
        yield b"x"

    bodies: list[bytes | AsyncIterator[bytes]] = [bytes(65537), chunks()]
    for content in bodies:
        response = await client.post(PATH, content=content, headers=HEADERS)
        assert response.status_code == 413
        assert response.json()["error_type"] == "FileTooLarge"


@pytest.mark.anyio
async def test_attachment_ownership_order_and_delete(
    client: AsyncClient, api: FastAPI, uploads: None
) -> None:
    assert (await publish(client, 1, 2**31)).status_code == 404
    assert (await publish(client, 1, 5)).status_code == 403
    assert (await publish(client, 1, 99)).status_code == 404
    created = await publish(client, 3, 1, 4, 2)
    assert created.status_code == 200
    tweet_id = created.json()["tweet_id"]
    assert (await publish(client, 2)).status_code == 409
    url = f"{PATH}/{tweet_id}"
    with api.state.sessions.begin() as session:
        session.add(Like(tweet_id=tweet_id, user_id=2))
    other = await client.delete(url, headers={"api-key": "fixture-2"})
    assert other.status_code == 403
    assert other.json()["error_type"] == "Forbidden"
    with api.state.sessions() as session:
        tweet = session.scalars(select(Tweet)).one()
        assert [m.id for m in tweet.attachments] == [3, 1, 4, 2]
        assert [m.position for m in tweet.attachments] == list(range(4))
        assert len(tweet.likes) == 1
    deleted = await client.delete(url, headers=HEADERS)
    assert deleted.status_code == 200
    assert deleted.json() == {"result": True}
    assert (await client.delete(url, headers=HEADERS)).status_code == 404
    with api.state.sessions() as session:
        assert session.scalar(select(Tweet)) is None
        assert session.scalar(select(Like)) is None
        assert session.scalars(select(Media.id)).all() == [5]


@pytest.mark.anyio
async def test_competing_attachments(
    client: AsyncClient, api: FastAPI, uploads: None
) -> None:
    responses = await asyncio.gather(publish(client, 1, 2), publish(client, 2, 1))
    assert sorted(r.status_code for r in responses) == [200, 409]
    with api.state.sessions() as session:
        tweet = session.scalars(select(Tweet)).one()
        assert {m.id for m in tweet.attachments} == {1, 2}


@pytest.mark.anyio
async def test_failure_after_writes_rolls_back(
    client: AsyncClient, api: FastAPI, uploads: None
) -> None:
    def fail(*args: object) -> None:
        raise RuntimeError("Ошибка после SQL")

    event.listen(Session, "after_flush", fail)
    try:
        assert (await publish(client, 3, 1)).status_code == 500
    finally:
        event.remove(Session, "after_flush", fail)

    with api.state.sessions() as session:
        assert session.scalar(select(Tweet)) is None
        for item in session.scalars(select(Media)):
            assert item.tweet_id is None and item.position is None
    assert (await publish(client, 1, 3)).status_code == 200


@pytest.mark.anyio
async def test_delete_unrepresentable_id(client: AsyncClient, users: None) -> None:
    response = await client.delete(f"{PATH}/{2**31}", headers=HEADERS)
    assert response.status_code == 404
    assert response.json()["error_type"] == "NotFound"


@pytest.mark.anyio
async def test_simultaneous_deletions(
    client: AsyncClient, api: FastAPI, uploads: None
) -> None:
    """Параллельное удаление не должно подтверждать одну публикацию дважды."""
    tweet_id = (await publish(client, 1, 2)).json()["tweet_id"]
    path = f"{PATH}/{tweet_id}"
    results = await asyncio.gather(
        client.delete(path, headers=HEADERS), client.delete(path, headers=HEADERS)
    )
    assert sorted(r.status_code for r in results) == [200, 404]
    with api.state.sessions() as session:
        assert session.get(Tweet, tweet_id) is None
        assert set(session.scalars(select(Media.id))) == {3, 4, 5}
