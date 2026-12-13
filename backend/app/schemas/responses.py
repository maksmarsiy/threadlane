"""Формат ответов общего API."""

from typing import Literal

from pydantic import BaseModel


class ErrorResponse(BaseModel):
    """Безопасное сообщение для клиента и стабильный тип ошибки."""

    result: Literal[False] = False
    error_type: str
    error_message: str
