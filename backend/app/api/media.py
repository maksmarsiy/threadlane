"""HTTP-интерфейс загрузки изображений."""

from typing import Annotated

from fastapi import APIRouter, File, UploadFile

from app.api.dependencies import CurrentUser, DatabaseSession
from app.api.errors import error_responses
from app.schemas.media import MediaCreated
from app.services.media import MAX_FILE_SIZE, save_upload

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
