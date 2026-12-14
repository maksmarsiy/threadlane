"""Проверки раздачи Folio и готовности приложения."""

from pathlib import Path
from typing import Never

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.main import create_app


@pytest.mark.anyio
async def test_folio_routes_are_separate_from_api(tmp_path: Path) -> None:
    html = "<!doctype html><title>Folio</title>"
    (tmp_path / "index.html").write_text(html, encoding="utf-8")
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "app.js").write_text("export {};", encoding="utf-8")
    app = create_app(tmp_path)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        for path in ("/", "/login", "/profile/2", "/profile/too-large"):
            page = await client.get(path)
            assert page.text == html
            assert page.headers["cache-control"] == "no-cache"
            assert (await client.head(path)).status_code == 200
        script = await client.get("/assets/app.js")
        assert script.text == "export {};"
        assert "javascript" in script.headers["content-type"]
        for path in ("/unknown", "/assets/missing.js", "/api/missing", "/media/"):
            response = await client.get(path)
            assert response.status_code == 404
            assert response.json()["result"] is False
        for path in ("/docs", "/redoc"):
            assert (await client.get(path)).status_code == 200

    assert app.openapi()["paths"] == create_app().openapi()["paths"]


@pytest.mark.anyio
async def test_readiness_checks_database(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert (await client.get("/healthz")).status_code == 200

    def unavailable(*args: object, **kwargs: object) -> Never:
        raise OperationalError("SELECT 1", None, OSError("disconnected"))

    monkeypatch.setattr(Session, "execute", unavailable)
    response = await client.get("/healthz")
    assert response.status_code == 503
    assert not response.content
