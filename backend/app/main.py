"""Точка входа ASGI-приложения Threadlane."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.errors import register_error_handlers
from app.api.media import router as media_router
from app.api.tweets import router as tweets_router
from app.api.users import router as users_router
from app.core.config import Settings
from app.db.session import create_database_engine, create_session_factory


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Использовать один пул соединений на время работы приложения."""
    settings = Settings()
    engine = create_database_engine(settings)
    try:
        app.state.sessions = create_session_factory(engine)
        app.state.demo = settings.threadlane_mode == "demo"
        yield
    finally:
        engine.dispose()


def create_app() -> FastAPI:
    """Собрать приложение с общими правилами маршрутизации и ответов."""
    app = FastAPI(title="Threadlane", lifespan=lifespan, redirect_slashes=False)
    register_error_handlers(app)
    app.include_router(users_router)
    app.include_router(tweets_router)
    app.include_router(media_router)
    return app


app = create_app()
