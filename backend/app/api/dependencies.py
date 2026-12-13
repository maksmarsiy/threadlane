"""Общие зависимости защищённых операций API."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import APIKeyHeader
from sqlalchemy.orm import Session

from app.core.errors import InvalidApiKey
from app.db.models import User
from app.services.users import identify_user

api_key = APIKeyHeader(
    name="api-key",
    scheme_name="ApiKey",
    description="Ключ текущего пользователя.",
    auto_error=False,
)


def get_session(request: Request) -> Iterator[Session]:
    """Закрыть сессию и откатить незавершённую транзакцию до отправки ответа."""
    with request.app.state.sessions() as session:
        yield session


DatabaseSession = Annotated[Session, Depends(get_session, scope="function")]


def current_user(
    request: Request,
    session: DatabaseSession,
    key: Annotated[str | None, Depends(api_key)],
) -> User:
    """Принимать ровно один ключ и только из заголовка."""
    if len(request.headers.getlist("api-key")) != 1:
        raise InvalidApiKey
    return identify_user(session, key, demo=request.app.state.demo)


CurrentUser = Annotated[User, Depends(current_user)]
