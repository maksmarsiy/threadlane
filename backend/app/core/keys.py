"""Общий формат отпечатков и набор демонстрационных профилей."""

from hashlib import sha256

DEMO_USERS = (
    ("Диана", "test"),
    ("Максим", "demo-mikhail"),
    ("Оксана", "demo-olga"),
)


def key_digest(key: str) -> str:
    """Получить отпечаток ключа для хранения и поиска пользователя."""
    return sha256(key.encode()).hexdigest()
