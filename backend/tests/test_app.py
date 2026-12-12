"""Проверка запуска каркаса приложения через HTTP-интерфейс."""

import asyncio

from httpx import ASGITransport, AsyncClient

from app.main import app


def test_app_serves_openapi_schema() -> None:
    async def check_schema() -> None:
        transport = ASGITransport(app=app)
        async with AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            response = await client.get("/openapi.json")

        assert response.status_code == 200
        assert response.json()["info"]["title"] == "Threadlane"

    asyncio.run(check_schema())
