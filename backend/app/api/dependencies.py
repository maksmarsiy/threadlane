"""Общие зависимости защищённых операций API."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import APIKeyHeader
from sqlalchemy.orm import Session

from app.core.errors import InvalidApiKey
from app.db.models import User
from app.db.session import MAX_CONNECTIONS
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


# Все маршруты ждут свободного места в пуле до занятия рабочего потока.
DatabaseSession = Annotated[
    Session, Depends(get_session, scope="function", max_concurrency=MAX_CONNECTIONS)
]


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


def signing_key(request: Request) -> bytes:
    """Получить секрет процесса для выдачи и проверки ссылок."""
    key: bytes = request.app.state.media_signing_key
    return key


SigningKey = Annotated[bytes, Depends(signing_key)]


def validate_id(value: str) -> str:
    """Отсеять дробную запись вроде 1.0 до приведения к int."""
    if not value.isascii() or not value.isdecimal():
        raise ValueError("ID должен состоять из цифр")
    return value


async def limit_request_size(request: Request) -> None:
    """Проверить объём даже у запроса без Content-Length и ожидаемого тела."""
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > 64 * 1024:
            raise HTTPException(status_code=413)
