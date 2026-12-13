"""Ожидаемые ошибки бизнес-операций."""


class InvalidApiKey(Exception):
    """Ключ отсутствует или не определяет доступного пользователя."""


class NotFound(Exception):
    """Запрошенный объект отсутствует."""


class Forbidden(Exception):
    """Операция недоступна текущему пользователю."""


class MediaConflict(Exception):
    """Изображение уже прикреплено к публикации."""


class UserNotFound(NotFound):
    """Пользователь с указанным ID отсутствует."""


class SelfFollow(Exception):
    """Текущий пользователь не может быть целью собственной подписки."""
