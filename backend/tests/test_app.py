"""Проверка запуска каркаса приложения через HTTP-интерфейс."""

import asyncio
import re

import pytest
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


@pytest.mark.anyio
async def test_swagger_uses_only_local_assets() -> None:
    """Swagger должен открываться без CDN и стороннего валидатора."""
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        page = await client.get("/docs")
        assert page.status_code == 200
        assets = re.findall(r'(?:src|href)="([^"]+)"', page.text)
        assert any(path.endswith(".js") for path in assets)
        assert any(path.endswith(".css") for path in assets)
        for path in assets:
            assert path.startswith("/docs/")
            response = await client.get(path)
            assert response.status_code == 200
            assert response.content
            assert "text/html" not in response.headers["content-type"]
        assert "/openapi.json" in page.text
        assert '"validatorUrl": null' in page.text


def test_user_openapi_contract() -> None:
    schema = app.openapi()
    components = schema["components"]
    scheme = components["securitySchemes"]["ApiKey"]
    assert (scheme["type"], scheme["in"], scheme["name"]) == (
        "apiKey",
        "header",
        "api-key",
    )
    common = {"200", "401", "405", "413", "500"}
    by_id = common | {"404", "422"}
    for method, path, statuses in [
        ("get", "/api/users/me", common),
        ("get", "/api/users/{id}", by_id),
        ("post", "/api/users/{id}/follow", by_id | {"400"}),
        ("delete", "/api/users/{id}/follow", by_id | {"400"}),
    ]:
        operation = schema["paths"][path][method]
        success = "ProfileResponse" if method == "get" else "SuccessResponse"
        assert components["schemas"][success]["examples"][0]["result"] is True
        assert operation["security"] == [{"ApiKey": []}]
        if "{id}" in path:
            (parameter,) = operation["parameters"]
            assert parameter["name"] == "id"
            assert parameter["schema"]["type"] == "integer"
            assert parameter["schema"]["exclusiveMinimum"] == 0
        responses = operation["responses"]
        assert responses.keys() == statuses
        for status, response in responses.items():
            media = response["content"]["application/json"]
            model = success if status == "200" else "ErrorResponse"
            assert media["schema"]["$ref"] == f"#/components/schemas/{model}"
            if status != "200":
                assert media["example"]["result"] is False
                assert media["example"]["error_type"]
                assert media["example"]["error_message"]
    assert "api_key_hash" not in str(schema)
