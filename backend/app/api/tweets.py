"""Операции с публикациями."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path
from pydantic import BeforeValidator

from app.api.dependencies import (
    CurrentUser,
    DatabaseSession,
    limit_request_size,
    validate_id,
)
from app.api.errors import error_responses
from app.schemas.responses import SuccessResponse
from app.schemas.tweets import TweetCreate, TweetCreated
from app.services.likes import set_like
from app.services.tweets import create_tweet, delete_tweet

TweetId = Annotated[
    int,
    Path(alias="id", gt=0, description="ID публикации"),
    BeforeValidator(validate_id),
]

router = APIRouter(
    prefix="/api/tweets",
    tags=["Публикации"],
    responses=error_responses(401, 405, 413, 422, 500),
)


@router.post(
    "",
    summary="Создать публикацию",
    max_body_size=64 * 1024,
    responses=error_responses(400, 403, 404, 409),
)
def publish(
    data: TweetCreate, session: DatabaseSession, user: CurrentUser
) -> TweetCreated:
    """Непустой текст и до четырёх собственных свободных вложений. Тело до 64 КиБ."""
    tweet_id = create_tweet(session, user.id, data)
    return TweetCreated(result=True, tweet_id=tweet_id)


@router.delete(
    "/{id}",
    summary="Удалить свою публикацию",
    dependencies=[Depends(limit_request_size)],
    responses=error_responses(403, 404),
)
def remove(
    tweet_id: TweetId, session: DatabaseSession, user: CurrentUser
) -> SuccessResponse:
    """Удалить публикацию автора вместе с изображениями и лайками."""
    delete_tweet(session, user.id, tweet_id)
    return SuccessResponse(result=True)


@router.post(
    "/{id}/likes",
    summary="Поставить лайк",
    dependencies=[Depends(limit_request_size)],
    responses=error_responses(404),
)
def like(
    tweet_id: TweetId, session: DatabaseSession, user: CurrentUser
) -> SuccessResponse:
    """Можно отметить и свою публикацию. Повторный лайк не дублируется."""
    set_like(session, tweet_id, user.id, liked=True)
    return SuccessResponse(result=True)


@router.delete(
    "/{id}/likes",
    summary="Снять лайк",
    dependencies=[Depends(limit_request_size)],
    responses=error_responses(404),
)
def unlike(
    tweet_id: TweetId, session: DatabaseSession, user: CurrentUser
) -> SuccessResponse:
    """Снять только свой лайк. Отсутствие отметки допустимо."""
    set_like(session, tweet_id, user.id, liked=False)
    return SuccessResponse(result=True)
