"""Направление, изоляция и повторяемость подписок."""

import asyncio
from unittest.mock import Mock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.core.errors import SelfFollow
from app.db.models import Follow
from app.services.follows import set_following

HEADERS = {"api-key": "fixture-1"}


@pytest.mark.parametrize("following", [True, False])
def test_self_follow_rejected_before_write(following: bool) -> None:
    session = Mock(spec=Session)
    with pytest.raises(SelfFollow):
        set_following(session, 1, 1, following=following)
    session.execute.assert_not_called()
    session.commit.assert_not_called()


def links(engine: Engine) -> set[tuple[int, int]]:
    with Session(engine) as session:
        return set(session.execute(select(Follow.follower_id, Follow.following_id)))


@pytest.mark.anyio
@pytest.mark.usefixtures("users")
async def test_follow_and_unfollow_update_both_profiles(
    client: AsyncClient, db_engine: Engine
) -> None:
    path = "/api/users/3/follow"
    original = links(db_engine)
    for method in ["POST", "POST", "DELETE", "DELETE"]:
        response = await client.request(method, path, headers=HEADERS)
        assert response.status_code == 200
        assert response.json() == {"result": True}

        active = method == "POST"
        assert links(db_engine) == (original | {(1, 3)} if active else original)
        own = (await client.get("/api/users/me", headers=HEADERS)).json()["user"]
        other = (await client.get("/api/users/3", headers=HEADERS)).json()["user"]
        assert [user["id"] for user in own["following"]] == ([2, 3] if active else [2])
        assert [user["id"] for user in other["followers"]] == ([1] if active else [])
        assert [user["id"] for user in own["followers"]] == [2, 3]
        assert [user["id"] for user in other["following"]] == [1]


@pytest.mark.anyio
@pytest.mark.usefixtures("users")
async def test_only_key_owner_can_change_their_links(
    client: AsyncClient, db_engine: Engine
) -> None:
    path = "/api/users/1/follow"
    original = links(db_engine)
    for method in ["POST", "DELETE"]:
        response = await client.request(
            method,
            path,
            headers={"api-key": "fixture-4"},
            json={"follower_id": 2},
        )
        assert response.status_code == 200
        expected = original | {(4, 1)} if method == "POST" else original
        assert links(db_engine) == expected


@pytest.mark.anyio
@pytest.mark.usefixtures("users")
@pytest.mark.parametrize("method", ["POST", "DELETE"])
async def test_rejected_request_preserves_links(
    client: AsyncClient, db_engine: Engine, method: str
) -> None:
    original = links(db_engine)
    for target, headers, status, kind in [
        ("1", HEADERS, 400, "BadRequest"),
        ("2", {}, 401, "InvalidApiKey"),
        ("3", {"api-key": "unknown"}, 401, "InvalidApiKey"),
        ("99", HEADERS, 404, "NotFound"),
        (str(2**31), HEADERS, 404, "NotFound"),
        ("0", HEADERS, 422, "ValidationError"),
        ("1.0", HEADERS, 422, "ValidationError"),
        ("abc", HEADERS, 422, "ValidationError"),
    ]:
        response = await client.request(
            method, f"/api/users/{target}/follow", headers=headers
        )
        assert response.status_code == status
        assert response.json()["result"] is False
        assert response.json()["error_type"] == kind
        assert links(db_engine) == original


@pytest.mark.anyio
@pytest.mark.usefixtures("users")
async def test_concurrent_retries(client: AsyncClient, db_engine: Engine) -> None:
    original = links(db_engine)
    for method in ["POST", "DELETE"]:
        responses = await asyncio.gather(
            *(
                client.request(method, "/api/users/4/follow", headers=HEADERS)
                for _ in range(6)
            )
        )
        for response in responses:
            assert response.status_code == 200
            assert response.json() == {"result": True}
        expected = original | {(1, 4)} if method == "POST" else original
        assert links(db_engine) == expected


@pytest.mark.anyio
@pytest.mark.usefixtures("users")
async def test_failed_commit_rolls_back(client: AsyncClient, db_engine: Engine) -> None:
    original = links(db_engine)
    with patch.object(Session, "commit", side_effect=RuntimeError("private")):
        response = await client.post("/api/users/3/follow", headers=HEADERS)
    assert response.status_code == 500
    assert response.json()["error_type"] == "InternalServerError"
    assert "private" not in response.text
    assert links(db_engine) == original
