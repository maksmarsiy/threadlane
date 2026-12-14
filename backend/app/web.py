"""Раздача собранного интерфейса и проверка готовности приложения."""

from pathlib import Path

from fastapi import FastAPI, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.dependencies import DatabaseSession


def mount_web(app: FastAPI, frontend: Path | None) -> None:
    """Разрешить прямые ссылки только на маршруты интерфейса."""

    @app.get("/healthz", include_in_schema=False)
    def readiness(session: DatabaseSession) -> Response:
        """Проверить подключение к базе без идентификации пользователя."""
        try:
            session.execute(text("SELECT 1"))
        except SQLAlchemyError:
            return Response(status_code=503)
        return Response(status_code=200)

    if frontend is None:
        return

    index = frontend / "index.html"
    if not index.is_file():
        raise RuntimeError("В сборке интерфейса отсутствует index.html")
    app.mount(
        "/assets", StaticFiles(directory=frontend / "assets"), name="folio-assets"
    )

    @app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
    @app.api_route("/login", methods=["GET", "HEAD"], include_in_schema=False)
    @app.api_route("/profile/{id}", methods=["GET", "HEAD"], include_in_schema=False)
    def folio() -> FileResponse:
        """Вернуть оболочку React с обязательной проверкой свежести HTML."""
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
