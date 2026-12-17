"""Общий формат отпечатков и набор демонстрационных профилей."""

from hashlib import sha256

DEMO_USERS = (
    ("Диана", "demo-diana"),
    ("Максим", "demo-maxim"),
    ("Оксана", "demo-oksana"),
)
LEGACY_DEMO_KEYS = {
    "test": "demo-diana",
    "demo-mikhail": "demo-maxim",
    "demo-olga": "demo-oksana",
}
RESERVED_DEMO_KEYS = frozenset(key for _, key in DEMO_USERS).union(LEGACY_DEMO_KEYS)


def key_digest(key: str) -> str:
    """Получить отпечаток ключа для хранения и поиска пользователя."""
    return sha256(key.encode()).hexdigest()
