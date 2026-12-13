"""Единое представление ошибок в HTTP и OpenAPI."""

import logging
from collections.abc import Mapping, Sequence
from typing import Any

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.routing import APIRoute
from starlette.exceptions import HTTPException
from starlette.middleware.base import RequestResponseEndpoint

from app.core.errors import (
    FileTooLarge,
    Forbidden,
    InvalidApiKey,
    InvalidImage,
    MediaConflict,
    NotFound,
    SelfFollow,
    UnsupportedImage,
)
from app.schemas.responses import ErrorResponse

logger = logging.getLogger(__name__)

ERRORS = {
    400: ("BadRequest", "Некорректный запрос."),
    401: ("InvalidApiKey", "Ключ API отсутствует или недействителен."),
    403: ("Forbidden", "Недостаточно прав."),
    404: ("NotFound", "Запрошенный ресурс не найден."),
    405: ("MethodNotAllowed", "Метод не поддерживается для этого пути."),
    409: ("Conflict", "Операция конфликтует с текущим состоянием ресурса."),
    413: ("FileTooLarge", "Превышен допустимый размер запроса или файла."),
    415: ("UnsupportedMediaType", "Тип содержимого не поддерживается."),
    422: ("ValidationError", "Некорректные данные запроса."),
    500: ("InternalServerError", "Внутренняя ошибка сервера."),
}


def error_body(status: int) -> ErrorResponse:
    """Исключить из ответа детали исключения и исходные данные запроса."""
    kind, message = ERRORS[status]
    return ErrorResponse(result=False, error_type=kind, error_message=message)


def error_responses(*statuses: int) -> dict[int | str, dict[str, Any]]:
    """Описать применимые ошибки операции с примерами фактических ответов."""
    responses: dict[int | str, dict[str, Any]] = {}
    for status in statuses:
        body = error_body(status)
        responses[status] = {
            "model": ErrorResponse,
            "description": body.error_message,
            "content": {"application/json": {"example": body.model_dump()}},
        }
    return responses


def error_response(
    status: int, headers: Mapping[str, str] | None = None
) -> JSONResponse:
    return JSONResponse(error_body(status).model_dump(), status, headers)


def register_error_handlers(app: FastAPI, routers: Sequence[APIRouter]) -> None:
    """Перевести ошибки приложения, FastAPI и маршрутизатора в общий формат."""
    # При 405 маршрутизатор сообщает методы только первого совпавшего маршрута.
    allowed: dict[str, set[str]] = {}
    for router in routers:
        for route in router.routes:
            if isinstance(route, APIRoute) and route.methods:
                allowed.setdefault(route.path_format, set()).update(route.methods)

    @app.exception_handler(SelfFollow)
    async def self_follow(request: Request, exc: SelfFollow) -> JSONResponse:
        return error_response(400)

    @app.exception_handler(InvalidApiKey)
    async def invalid_key(request: Request, exc: InvalidApiKey) -> JSONResponse:
        return error_response(401, {"WWW-Authenticate": "APIKey"})

    @app.exception_handler(Forbidden)
    async def forbidden(request: Request, exc: Forbidden) -> JSONResponse:
        return error_response(403)

    @app.exception_handler(MediaConflict)
    async def media_conflict(request: Request, exc: MediaConflict) -> JSONResponse:
        return error_response(409)

    @app.exception_handler(NotFound)
    async def not_found(request: Request, exc: NotFound) -> JSONResponse:
        return error_response(404)

    @app.exception_handler(UnsupportedImage)
    async def unsupported(request: Request, exc: UnsupportedImage) -> JSONResponse:
        return error_response(415)

    @app.exception_handler(FileTooLarge)
    async def too_large(request: Request, exc: FileTooLarge) -> JSONResponse:
        return error_response(413)

    @app.exception_handler(InvalidImage)
    @app.exception_handler(RequestValidationError)
    async def validation(
        request: Request, exc: RequestValidationError | InvalidImage
    ) -> JSONResponse:
        return error_response(422)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        status = exc.status_code if exc.status_code in ERRORS else 500
        route = request.scope.get("route")
        if status == 405 and isinstance(route, APIRoute):
            if methods := allowed.get(route.path_format):
                return error_response(405, {"Allow": ", ".join(sorted(methods))})
        return error_response(status, exc.headers)

    @app.middleware("http")
    async def internal_error(
        request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        # Стандартный обработчик 500 повторно передаёт исключение в журнал ASGI.
        try:
            response = await call_next(request)
            # При большом Content-Length Starlette отдаёт 413 до обработчиков.
            if response.status_code == 413:
                response = error_response(413)
        except Exception as exc:
            logger.error("Внутренняя ошибка сервера (%s)", type(exc).__name__)
            response = error_response(500)
        if request.scope["path"].startswith("/api/"):
            response.headers["Cache-Control"] = "private, no-store"
        return response
