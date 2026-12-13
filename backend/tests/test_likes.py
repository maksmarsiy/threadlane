"""Проверки повторных и параллельных операций с лайками."""

import asyncio

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select

from app.db.models import Like, Tweet

HEADERS = {"api-key": "fixture-1"}
PATH = "/api/tweets/1/likes"
pytestmark = [pytest.mark.anyio, pytest.mark.usefixtures("posts")]


@pytest.fixture
def posts(api: FastAPI, users: None) -> None:
    with api.state.sessions.begin() as session:
        session.add_all(
            [
                Tweet(id=1, author_id=1, content="Текст", likes=[Like(user_id=2)]),
                Tweet(id=2, author_id=2, content="Текст", likes=[Like(user_id=1)]),
            ]
        )


def likes(api: FastAPI) -> list[tuple[int, int]]:
    with api.state.sessions() as session:
        return sorted(session.execute(select(Like.tweet_id, Like.user_id)))


async def test_parallel_retries_and_like_isolation(
    api: FastAPI, client: AsyncClient
) -> None:
    original = [(1, 2), (2, 1)]
    for method in ["POST", "POST", "DELETE", "DELETE"]:
        responses = await asyncio.gather(
            *(client.request(method, PATH, headers=HEADERS) for _ in range(6))
        )
        for response in responses:
            assert response.status_code == 200
            assert response.json() == {"result": True}
        assert likes(api) == ([(1, 1), *original] if method == "POST" else original)


@pytest.mark.parametrize("method", ["POST", "DELETE"])
async def test_invalid_like_preserves_rows(
    method: str, api: FastAPI, client: AsyncClient
) -> None:
    for target, headers, status, kind in [
        ("1", {}, 401, "InvalidApiKey"),
        ("1", {"api-key": "unknown"}, 401, "InvalidApiKey"),
        ("0", HEADERS, 422, "ValidationError"),
        ("1.0", HEADERS, 422, "ValidationError"),
        ("3", HEADERS, 404, "NotFound"),
        (str(2**31), HEADERS, 404, "NotFound"),
    ]:
        response = await client.request(
            method, f"/api/tweets/{target}/likes", headers=headers
        )
        assert response.status_code == status
        assert response.json()["error_type"] == kind
    assert likes(api) == [(1, 2), (2, 1)]


async def test_like_during_deletion(api: FastAPI, client: AsyncClient) -> None:
    liked, deleted = await asyncio.gather(
        client.post(PATH, headers=HEADERS),
        client.delete("/api/tweets/1", headers=HEADERS),
    )
    assert deleted.status_code == 200
    assert liked.status_code in {200, 404}
    assert likes(api) == [(2, 1)]
