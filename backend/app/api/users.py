"""Профили и управление подписками."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Request
from pydantic import BeforeValidator

from app.api.dependencies import CurrentUser, DatabaseSession
from app.api.errors import error_responses
from app.schemas.responses import SuccessResponse
from app.schemas.users import ProfileResponse
from app.services.follows import set_following
from app.services.users import get_profile, require_user


def validate_id(value: str) -> str:
    """Отсеять дробную запись вроде 1.0 до приведения к int."""
    if not value.isascii() or not value.isdecimal():
        raise ValueError("ID должен состоять из цифр")
    return value


UserId = Annotated[
    int,
    Path(alias="id", gt=0, description="ID пользователя"),
    BeforeValidator(validate_id),
]


async def limit_request_size(request: Request) -> None:
    """Проверить объём даже у запроса без Content-Length и ожидаемого тела."""
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > 64 * 1024:
            raise HTTPException(status_code=413)


router = APIRouter(
    prefix="/api/users",
    tags=["Пользователи"],
    dependencies=[Depends(limit_request_size)],
    responses=error_responses(401, 405, 413, 500),
)


@router.get("/me", summary="Получить свой профиль")
def my_profile(session: DatabaseSession, user: CurrentUser) -> ProfileResponse:
    """Вернуть профиль владельца ключа с подписчиками и подписками."""
    return ProfileResponse(result=True, user=get_profile(session, user))


@router.get(
    "/{id}",
    summary="Получить профиль по ID",
    responses=error_responses(404, 422),
)
def user_profile(
    user_id: UserId, session: DatabaseSession, _user: CurrentUser
) -> ProfileResponse:
    """Вернуть профиль указанного пользователя с подписчиками и подписками."""
    target = require_user(session, user_id)
    return ProfileResponse(result=True, user=get_profile(session, target))


@router.post(
    "/{id}/follow",
    summary="Подписаться на пользователя",
    responses=error_responses(400, 404, 422),
)
def follow(
    user_id: UserId, session: DatabaseSession, user: CurrentUser
) -> SuccessResponse:
    """Подписаться на другого пользователя. Повторный запрос не создаёт дубликат."""
    set_following(session, user.id, user_id, following=True)
    return SuccessResponse(result=True)


@router.delete(
    "/{id}/follow",
    summary="Отписаться от пользователя",
    responses=error_responses(400, 404, 422),
)
def unfollow(
    user_id: UserId, session: DatabaseSession, user: CurrentUser
) -> SuccessResponse:
    """Отписаться от другого пользователя. Отсутствие связи допустимо."""
    set_following(session, user.id, user_id, following=False)
    return SuccessResponse(result=True)
