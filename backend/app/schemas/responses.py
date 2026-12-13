"""Формат ответов общего API."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class ErrorResponse(BaseModel):
    """Безопасное сообщение для клиента и стабильный тип ошибки."""

    result: Literal[False]
    error_type: str
    error_message: str


class SuccessResponse(BaseModel):
    """Подтверждение успешного выполнения операции."""

    result: Literal[True]
    model_config = ConfigDict(json_schema_extra={"examples": [{"result": True}]})
