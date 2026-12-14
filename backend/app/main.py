"""Точка входа ASGI-приложения Threadlane."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from os import getenv
from pathlib import Path

from fastapi import FastAPI
from fastapi_offline import FastAPIOffline

from app.api.errors import register_error_handlers
from app.api.media import router as media_router
from app.api.tweets import router as tweets_router
from app.api.users import router as users_router
from app.core.config import Settings
from app.core.signing import load_signing_key
from app.db.session import create_database_engine, create_session_factory
from app.services.maintenance import maintain_uploads
from app.web import mount_web


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Использовать один пул соединений на время работы приложения."""
    settings = Settings()
    app.state.media_signing_key = load_signing_key(settings)
    engine = create_database_engine(settings)
    try:
        app.state.sessions = create_session_factory(engine)
        app.state.demo = settings.threadlane_mode == "demo"
        stop = asyncio.Event()
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(maintain_uploads(app.state.sessions, stop))
            try:
                yield
            finally:
                stop.set()
    finally:
        engine.dispose()


def create_app(frontend: Path | None = None) -> FastAPI:
    """Собрать приложение с общими правилами маршрутизации и ответов."""
    app = FastAPIOffline(
        title="Threadlane",
        lifespan=lifespan,
        redirect_slashes=False,
        static_url="/docs/assets",
        swagger_ui_parameters={"validatorUrl": None},
    )
    routers = (users_router, tweets_router, media_router)
    register_error_handlers(app, routers)
    for router in routers:
        app.include_router(router)
    mount_web(app, frontend)
    return app


frontend_dir = getenv("THREADLANE_FRONTEND_DIR")
app = create_app(Path(frontend_dir) if frontend_dir else None)
