"""Идентификация по заголовку и изоляция демонстрационного режима."""

from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy.orm import Session

from app.api.dependencies import CurrentUser
from app.core.errors import InvalidApiKey
from app.core.keys import key_digest
from app.db.models import User
from app.services.users import identify_user

DEMO_KEYS = (
    "demo-diana",
    "demo-maxim",
    "demo-oksana",
    "test",
    "demo-mikhail",
    "demo-olga",
)


@pytest.mark.parametrize("key", [None, "", "  ", *DEMO_KEYS])
def test_production_rejects_key_before_lookup(key: str | None) -> None:
    session = Mock(spec=Session)
    with pytest.raises(InvalidApiKey):
        identify_user(session, key, demo=False)
    session.scalar.assert_not_called()


@pytest.mark.anyio
async def test_key_must_identify_exactly_one_user(
    api: FastAPI, client: AsyncClient
) -> None:
    @api.get("/identity")
    def identity(user: CurrentUser) -> int:
        return user.id

    with api.state.sessions.begin() as session:
        session.add_all(
            [
                User(id=1, name="А", api_key_hash=key_digest("demo-diana")),
                User(id=2, name="Б", api_key_hash=key_digest("fixture-key")),
            ]
        )

    for headers in [
        [],
        [("api-key", "")],
        [("api-key", "unknown")],
        [("api-key", "demo-diana")],
        [("api-key", "fixture-key"), ("api-key", "unknown")],
    ]:
        response = await client.get("/identity", headers=headers)
        assert response.status_code == 401
        assert response.headers["WWW-Authenticate"] == "APIKey"
        assert response.json() == {
            "result": False,
            "error_type": "InvalidApiKey",
            "error_message": "Ключ API отсутствует или недействителен.",
        }
    valid = await client.get("/identity", headers={"Api-Key": "fixture-key"})
    assert valid.status_code == 200
    assert valid.json() == 2

    api.state.demo = True
    for key in ("demo-diana", "test"):
        demo = await client.get("/identity", headers={"api-key": key})
        assert demo.status_code == 200
        assert demo.json() == 1

    for key in ("demo-mikhail", "demo-olga"):
        assert (
            await client.get("/identity", headers={"api-key": key})
        ).status_code == 401


@pytest.mark.anyio
async def test_all_operations_reject_seeded_demo_users_in_production(
    api: FastAPI, client: AsyncClient
) -> None:
    """Даже при наличии демоданных ни одна операция не принимает эти ключи."""
    with api.state.sessions.begin() as session:
        session.add_all(
            User(name=f"Демопрофиль {index}", api_key_hash=key_digest(key))
            for index, key in enumerate(DEMO_KEYS)
        )
    for key in DEMO_KEYS:
        headers = {"api-key": key}
        responses = [
            await client.get("/api/users/me", headers=headers),
            await client.get("/api/users/2", headers=headers),
            await client.get("/api/tweets", headers=headers),
            await client.post("/api/tweets", headers=headers, json={"tweet_data": "x"}),
            await client.post(
                "/api/medias", headers=headers, files={"file": ("file.png", b"x")}
            ),
            await client.delete("/api/tweets/1", headers=headers),
            await client.post("/api/tweets/1/likes", headers=headers),
            await client.delete("/api/tweets/1/likes", headers=headers),
            await client.post("/api/users/2/follow", headers=headers),
            await client.delete("/api/users/2/follow", headers=headers),
        ]
        for response in responses:
            assert response.status_code == 401
            assert response.json()["error_type"] == "InvalidApiKey"
