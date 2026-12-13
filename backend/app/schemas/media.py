"""Ответ после сохранения непривязанного изображения."""

from pydantic import ConfigDict, PositiveInt

from app.schemas.responses import SuccessResponse


class MediaCreated(SuccessResponse):
    """ID изображения для последующей публикации."""

    media_id: PositiveInt
    model_config = ConfigDict(
        json_schema_extra={"examples": [{"result": True, "media_id": 1}]}
    )
