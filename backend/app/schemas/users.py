"""Публичные данные пользователя без ключа и его отпечатка."""

from pydantic import BaseModel, ConfigDict, Field, PositiveInt

from app.schemas.responses import SuccessResponse


class UserSummary(BaseModel):
    """Краткое представление пользователя в списке связей."""

    id: PositiveInt
    name: str


class Profile(UserSummary):
    """Профиль с двумя направлениями подписки."""

    followers: list[UserSummary] = Field(description="Кто читает пользователя")
    following: list[UserSummary] = Field(description="Кого читает пользователь")


class ProfileResponse(SuccessResponse):
    """Успешный ответ на запрос профиля."""

    user: Profile
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "result": True,
                    "user": {
                        "id": 1,
                        "name": "Диана",
                        "followers": [{"id": 2, "name": "Максим"}],
                        "following": [{"id": 3, "name": "Оксана"}],
                    },
                }
            ]
        }
    )
