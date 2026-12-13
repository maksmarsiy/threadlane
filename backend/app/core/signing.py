"""Подписанные пути для чтения опубликованных изображений."""

import hmac
import re
import secrets

from app.core.config import Settings
from app.core.errors import Forbidden

LINK_TTL = 3600
TOKEN = re.compile(r"([1-9][0-9]{0,9})\.([1-9][0-9]{0,10})\.([0-9a-f]{64})")


def load_signing_key(settings: Settings) -> bytes:
    """Разрешить случайный ключ процесса только для демонстрации."""
    path = settings.media_signing_key_file
    if path is None:
        if settings.threadlane_mode == "demo":
            return secrets.token_bytes(32)
        raise RuntimeError("Не задан MEDIA_SIGNING_KEY_FILE")
    try:
        key = path.read_bytes()
    except OSError:
        raise RuntimeError("Не удалось прочитать секрет подписи") from None
    if len(key) < 32:
        raise RuntimeError("Для подписи требуется не менее 32 байт")
    return key


def _signature(key: bytes, media_id: int, expires: int) -> str:
    payload = f"media:{media_id}:{expires}".encode("ascii")
    return hmac.digest(key, payload, "sha256").hex()


def media_path(key: bytes, media_id: int, now: int) -> str:
    """Выдать путь от корня сайта со сроком действия один час."""
    expires = now + LINK_TTL
    return f"/media/{media_id}.{expires}.{_signature(key, media_id, expires)}"


def verify_token(key: bytes, token: str, now: int) -> int:
    """Вернуть ID только после проверки формата, подписи и срока."""
    match = TOKEN.fullmatch(token)
    if not match:
        raise Forbidden
    media_id, expires = int(match[1]), int(match[2])
    if not hmac.compare_digest(_signature(key, media_id, expires), match[3]):
        raise Forbidden
    if now >= expires:
        raise Forbidden
    return media_id
