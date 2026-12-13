"""Проверка содержимого и сохранение изображений."""

import time
from io import BytesIO

from PIL import Image
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import FileTooLarge, InvalidImage, NotFound, UnsupportedImage
from app.core.signing import verify_token
from app.db.models import Media
from app.queries.media import delete_abandoned, published_image

MAX_FILE_SIZE = 5 * 1024 * 1024
# У пустого заключительного блока IEND фиксированные длина и CRC.
PNG_END = bytes.fromhex("00000000 49454e44 ae426082")
IMAGE_TYPES = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}


def image_type(content: bytes) -> str:
    """Проверить структуру и декодировать кадры без доверия к метаданным формы."""
    if len(content) > MAX_FILE_SIZE:
        raise FileTooLarge
    if not content:
        raise InvalidImage
    if not (
        content.startswith((b"\xff\xd8", b"\x89PNG"))
        or (content.startswith(b"RIFF") and content[8:12] == b"WEBP")
    ):
        raise UnsupportedImage

    formats = list(IMAGE_TYPES)
    try:
        with Image.open(BytesIO(content), formats=formats) as image:
            if image.format is None:
                raise InvalidImage
            if image.format == "PNG" and not content.endswith(PNG_END):
                raise InvalidImage
            mime = IMAGE_TYPES.get(image.format)
            if mime is None:
                raise UnsupportedImage
            # Не допускать превышения порога Pillow и при анимации.
            pixels = image.width * image.height * getattr(image, "n_frames", 1)
            if Image.MAX_IMAGE_PIXELS is not None and pixels > Image.MAX_IMAGE_PIXELS:
                raise FileTooLarge
            image.verify()
        # После verify() Pillow требует заново открыть поток для чтения пикселей.
        with Image.open(BytesIO(content), formats=formats) as image:
            for index in range(getattr(image, "n_frames", 1)):
                image.seek(index)
                image.load()
        return mime
    except Image.DecompressionBombError as exc:
        raise FileTooLarge from exc
    except (OSError, ValueError, SyntaxError, EOFError, OverflowError) as exc:
        raise InvalidImage from exc


def save_upload(session: Session, owner_id: int, content: bytes) -> int:
    """Сохранить проверенный файл до привязки к публикации."""
    item = Media(
        owner_id=owner_id,
        content=content,
        size_bytes=len(content),
        content_type=image_type(content),
    )
    session.add(item)
    session.commit()
    return item.id


def get_image(session: Session, key: bytes, token: str) -> tuple[bytes, str]:
    """Доступ по подписи не требует передачи ключа пользователя в браузере."""
    media_id = verify_token(key, token, int(time.time()))
    result = published_image(session, media_id)
    if result is None:
        raise NotFound
    return result


def cleanup_uploads(sessions: sessionmaker[Session]) -> None:
    """Зафиксировать удаление забытых файлов отдельной транзакцией."""
    with sessions.begin() as session:
        delete_abandoned(session)
