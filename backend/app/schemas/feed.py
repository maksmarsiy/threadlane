"""Параметры страницы и представление ленты для обоих клиентов."""

from datetime import datetime
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PositiveInt,
    field_validator,
    model_validator,
)

from app.schemas.responses import SuccessResponse
from app.schemas.users import UserSummary


class FeedParams(BaseModel):
    """Без пары параметров возвращается вся лента."""

    offset: PositiveInt | None = Field(None, description="Номер страницы с единицы")
    limit: PositiveInt | None = Field(None, description="Число публикаций на странице")

    @field_validator("offset", "limit", mode="before")
    @classmethod
    def validate_integer(cls, value: object) -> object:
        if isinstance(value, str) and not (value.isascii() and value.isdecimal()):
            raise ValueError("Ожидается целое число")
        return value

    @model_validator(mode="after")
    def require_pair(self) -> Self:
        if (self.offset is None) != (self.limit is None):
            raise ValueError("Параметры offset и limit задаются вместе")
        return self

    @property
    def skip(self) -> int:
        """Преобразовать номер страницы в число пропускаемых публикаций."""
        if self.offset is None or self.limit is None:
            return 0
        return (self.offset - 1) * self.limit


class LikeSummary(BaseModel):
    """Пользователь, отметивший публикацию."""

    user_id: PositiveInt
    name: str


class FeedTweet(BaseModel):
    """Публикация с автором, упорядоченными ссылками и лайками."""

    id: PositiveInt
    content: str
    stamp: datetime = Field(description="Момент публикации в UTC")
    author: UserSummary
    attachments: list[str] = Field(description="Подписанные пути на один час")
    likes: list[LikeSummary]


class FeedResponse(SuccessResponse):
    """Лента в порядке убывания популярности, времени и ID."""

    tweets: list[FeedTweet]
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "result": True,
                    "tweets": [
                        {
                            "id": 9,
                            "content": "Первая запись",
                            "stamp": "2026-12-13T10:00:00Z",
                            "author": {"id": 1, "name": "Диана"},
                            "attachments": [],
                            "likes": [{"user_id": 2, "name": "Максим"}],
                        }
                    ],
                }
            ]
        }
    )
