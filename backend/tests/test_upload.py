"""Декодирование данных и ограничения загрузки через multipart."""

from collections.abc import AsyncIterator
from io import BytesIO

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from PIL import Image
from PIL.PngImagePlugin import PngInfo
from sqlalchemy import select

from app.core.errors import FileTooLarge, InvalidImage
from app.db.models import Media
from app.services.media import MAX_FILE_SIZE, image_type

PATH = "/api/medias"
HEADERS = {"api-key": "fixture-1"}


def picture(fmt: str = "PNG") -> bytes:
    stream = BytesIO()
    with Image.new("RGB", (4, 3)) as pixels:
        pixels.save(stream, format=fmt)
    return stream.getvalue()


def stereo_mpo() -> bytes:
    """Декодер JPEG распознаёт стереопару как отдельный формат MPO."""
    stream = BytesIO()
    with Image.new("RGB", (4, 3)) as left, Image.new("RGB", (4, 3), "red") as right:
        left.save(stream, format="MPO", save_all=True, append_images=[right])
    return stream.getvalue()


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
def test_decode_and_reject_truncated_image(fmt: str) -> None:
    data = picture(fmt)
    assert image_type(data) == "image/" + fmt.lower()
    with pytest.raises(InvalidImage):
        image_type(data[: len(data) // 2])


def test_png_requires_complete_end_chunk() -> None:
    data = picture()
    for broken in [data[:-1], data[:-4], data[:-1] + b"\x00"]:
        with pytest.raises(InvalidImage):
            image_type(broken)


def test_image_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    data = picture()
    # Дополнительный блок PNG содержит 12 служебных байтов.
    info = PngInfo()
    info.add(b"paDd", bytes(MAX_FILE_SIZE - len(data) - 12))
    stream = BytesIO()
    with Image.new("RGB", (4, 3)) as pixels:
        pixels.save(stream, format="PNG", pnginfo=info)
    assert len(stream.getvalue()) == MAX_FILE_SIZE
    assert image_type(stream.getvalue()) == "image/png"
    with pytest.raises(FileTooLarge):
        image_type(bytes(MAX_FILE_SIZE + 1))
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 4)
    with pytest.raises(FileTooLarge):
        image_type(data)


@pytest.mark.anyio
async def test_real_format_wins_over_filename_and_header(
    client: AsyncClient, api: FastAPI, users: None
) -> None:
    content = picture("WEBP")
    files = {"file": ("file.txt", content, "text/plain")}
    assert (await client.post(PATH, files=files)).status_code == 401
    response = await client.post(PATH, headers=HEADERS, files=files)
    assert response.status_code == 200
    with api.state.sessions() as session:
        item = session.scalars(select(Media)).one()
        assert response.json() == {"result": True, "media_id": item.id}
        assert item.owner_id == 1 and item.tweet_id is None
        assert item.content_type == "image/webp"
        assert item.content == content and item.size_bytes == len(content)


@pytest.mark.anyio
async def test_bad_uploads_leave_no_records(
    client: AsyncClient, api: FastAPI, users: None
) -> None:
    for data, status, kind in [
        (b"", 422, "ValidationError"),
        (b"<svg/>", 415, "UnsupportedMediaType"),
        (picture("GIF"), 415, "UnsupportedMediaType"),
        (stereo_mpo(), 415, "UnsupportedMediaType"),
        (picture()[:40], 422, "ValidationError"),
        (picture()[:-1], 422, "ValidationError"),
        (bytes(MAX_FILE_SIZE + 1), 413, "FileTooLarge"),
    ]:
        response = await client.post(
            PATH, headers=HEADERS, files={"file": ("a.png", data, "image/png")}
        )
        assert response.status_code == status
        assert response.json()["error_type"] == kind

    part = ("file", ("file.png", picture()))
    duplicate = await client.post(PATH, headers=HEADERS, files=[part, part])
    assert duplicate.status_code == 400
    assert duplicate.json()["error_type"] == "BadRequest"
    wrong = await client.post(PATH, headers=HEADERS, files={"other": part[1]})
    assert wrong.status_code == 422
    with api.state.sessions() as session:
        assert session.scalar(select(Media.id)) is None


@pytest.mark.anyio
async def test_multipart_limit_includes_overhead(
    client: AsyncClient, users: None
) -> None:
    async def stream() -> AsyncIterator[bytes]:
        yield b"--test\r\n"
        yield b'Content-Disposition: form-data; name="file"; filename="a"\r\n\r\n'
        for _ in range(6):
            yield bytes(1024 * 1024)
        yield b"\r\n--test--\r\n"

    headers = {**HEADERS, "Content-Type": "multipart/form-data; boundary=test"}
    response = await client.post(PATH, headers=headers, content=stream())
    assert response.status_code == 413
    assert response.json()["error_type"] == "FileTooLarge"
