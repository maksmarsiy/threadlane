"""Периодическая очистка на время жизни приложения."""

import asyncio
import logging

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.services.media import cleanup_uploads

logger = logging.getLogger(__name__)


async def maintain_uploads(
    sessions: sessionmaker[Session], stop: asyncio.Event
) -> None:
    """Очищать при запуске и затем каждый час, не блокируя обработку HTTP."""
    while not stop.is_set():
        try:
            await asyncio.to_thread(cleanup_uploads, sessions)
        except SQLAlchemyError as exc:
            logger.error("Ошибка очистки изображений (%s)", type(exc).__name__)
        try:
            await asyncio.wait_for(stop.wait(), timeout=3600)
        except TimeoutError:
            continue
