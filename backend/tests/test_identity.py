"""Идентификация по заголовку и изоляция демонстрационного режима."""

from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy.orm import Session

from app.api.dependencies import CurrentUser
from app.core.errors import InvalidApiKey
from app.core.keys import DEMO_USERS, key_digest
from app.db.models import User
from app.services.users import identify_user


@pytest.mark.parametrize("key", [None, "", "  ", *(key for _, key in DEMO_USERS)])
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
                User(id=1, name="А", api_key_hash=key_digest("test")),
                User(id=2, name="Б", api_key_hash=key_digest("fixture-key")),
            ]
        )

    for headers in [
        [],
        [("api-key", "")],
        [("api-key", "unknown")],
        [("api-key", "test")],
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
    demo = await client.get("/identity", headers={"api-key": "test"})
    assert demo.status_code == 200
    assert demo.json() == 1
