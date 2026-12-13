"""Контракт профилей и доступ к ним через общий API."""

from collections.abc import AsyncIterator

import pytest
from httpx import AsyncClient

pytestmark = [pytest.mark.anyio, pytest.mark.usefixtures("users")]
HEADERS = {"api-key": "fixture-1"}


async def test_profile_links_and_key_switch(client: AsyncClient) -> None:
    anna = {"id": 1, "name": "Анна"}
    second = {"id": 2, "name": "Саша"}
    third = {"id": 3, "name": "Саша"}
    expected = {
        "result": True,
        "user": {**anna, "followers": [second, third], "following": [second]},
    }
    for path in ["/api/users/me", "/api/users/1"]:
        response = await client.get(path, headers=HEADERS)
        assert response.status_code == 200
        assert response.json() == expected

    other = await client.get("/api/users/3", headers=HEADERS)
    assert other.status_code == 200
    assert other.json() == {
        "result": True,
        "user": {**third, "followers": [], "following": [anna]},
    }
    switched = await client.get("/api/users/me", headers={"api-key": "fixture-3"})
    assert switched.json() == other.json()

    isolated = await client.get("/api/users/4", headers=HEADERS)
    assert isolated.json() == {
        "result": True,
        "user": {"id": 4, "name": "Олег", "followers": [], "following": []},
    }


async def test_profile_errors(client: AsyncClient) -> None:
    for suffix in ["me", "1", "99", "invalid"]:
        for headers in [{}, {"api-key": "unknown"}]:
            response = await client.get(f"/api/users/{suffix}", headers=headers)
            assert response.status_code == 401
            assert response.json()["error_type"] == "InvalidApiKey"

    for value in ["0", "-1", "1.5", "1.0", "text"]:
        response = await client.get(f"/api/users/{value}", headers=HEADERS)
        assert response.status_code == 422
        assert response.json()["error_type"] == "ValidationError"

    for user_id in (99, 2**31, 10**30):
        missing = await client.get(f"/api/users/{user_id}", headers=HEADERS)
        assert missing.status_code == 404
        assert missing.json()["error_type"] == "NotFound"


async def test_body_limit_without_content_length(client: AsyncClient) -> None:
    async def chunks() -> AsyncIterator[bytes]:
        yield bytes(64 * 1024)
        yield b"x"

    path = "/api/users/me"
    exact = await client.request("GET", path, content=bytes(64 * 1024), headers=HEADERS)
    assert exact.status_code == 200
    oversized = await client.request("GET", path, content=chunks(), headers=HEADERS)
    assert "content-length" not in oversized.request.headers
    assert oversized.status_code == 413
    assert oversized.json()["error_type"] == "FileTooLarge"
