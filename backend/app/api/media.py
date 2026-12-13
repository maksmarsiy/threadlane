"""Загрузка изображений и доступ по подписанным ссылкам."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Path, Response, UploadFile

from app.api.dependencies import (
    CurrentUser,
    DatabaseSession,
    SigningKey,
    limit_request_size,
)
from app.api.errors import error_responses
from app.schemas.media import MediaCreated
from app.services.media import IMAGE_TYPES, MAX_FILE_SIZE, get_image, save_upload

router = APIRouter(tags=["Изображения"])


@router.post(
    "/api/medias",
    summary="Загрузить изображение",
    max_body_size=6 * 1024 * 1024,
    form_limits={"max_files": 1, "max_fields": 0},
    responses=error_responses(400, 401, 405, 413, 415, 422, 500),
)
def upload(
    file: Annotated[UploadFile, File(description="JPEG, PNG или WebP до 5 МиБ")],
    session: DatabaseSession,
    user: CurrentUser,
) -> MediaCreated:
    """Одно поле file. Вся форма до 6 МиБ. Привязка доступна только владельцу."""
    content = file.file.read(MAX_FILE_SIZE + 1)
    return MediaCreated(result=True, media_id=save_upload(session, user.id, content))


@router.get(
    "/media/{token}",
    summary="Получить опубликованное изображение",
    response_class=Response,
    responses={
        200: {
            "description": "Исходное изображение",
            "content": {
                mime: {"schema": {"type": "string", "format": "binary"}}
                for mime in IMAGE_TYPES.values()
            },
            "headers": {
                "Cache-Control": {
                    "schema": {"type": "string", "const": "private, no-store"}
                },
                "X-Content-Type-Options": {
                    "schema": {"type": "string", "const": "nosniff"}
                },
            },
        },
        **error_responses(403, 404, 405, 413, 422, 500),
    },
    dependencies=[Depends(limit_request_size)],
)
def download(
    token: Annotated[str, Path(description="Подписанный токен из ссылки в ленте")],
    session: DatabaseSession,
    key: SigningKey,
) -> Response:
    """Ссылка действует 3600 секунд без api-key. Ошибка подписи или срока даёт 403."""
    content, mime = get_image(session, key, token)
    return Response(
        content,
        media_type=mime,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )
