"""Данные для публикации и подтверждение её создания."""

from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PositiveInt,
    StrictInt,
    field_validator,
)

from app.schemas.responses import SuccessResponse


class TweetCreate(BaseModel):
    """Текст и до четырёх изображений в порядке выбора."""

    tweet_data: str = Field(min_length=1, max_length=4096, examples=["Первая запись"])
    tweet_media_ids: list[Annotated[StrictInt, Field(gt=0)]] = Field(
        default_factory=list, max_length=4, json_schema_extra={"uniqueItems": True}
    )

    @field_validator("tweet_data")
    @classmethod
    def validate_text(cls, value: str) -> str:
        """Сохранить пробелы, исключив пустой текст и недопустимый в PostgreSQL NUL."""
        if not value.strip() or "\x00" in value:
            raise ValueError("Недопустимый текст")
        return value

    @field_validator("tweet_media_ids")
    @classmethod
    def unique_media(cls, ids: list[int]) -> list[int]:
        if len(set(ids)) != len(ids):
            raise ValueError("Повторяющиеся ID вложений")
        return ids


class TweetCreated(SuccessResponse):
    """Идентификатор созданной публикации."""

    tweet_id: PositiveInt
    model_config = ConfigDict(
        json_schema_extra={"examples": [{"result": True, "tweet_id": 1}]}
    )
