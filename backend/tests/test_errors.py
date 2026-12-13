"""Проверка формата ошибок вне бизнес-операций."""

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import create_app


@pytest.mark.anyio
async def test_routing_validation_and_unexpected_errors(
    caplog: pytest.LogCaptureFixture,
) -> None:
    api = create_app()

    @api.get("/api/check/{value}")
    def fail(value: int) -> None:
        raise RuntimeError("SQL: private data")

    transport = ASGITransport(app=api)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        for method, path, status, kind in [
            ("GET", "/api/missing", 404, "NotFound"),
            ("GET", "/api/check/1/", 404, "NotFound"),
            ("POST", "/api/check/1", 405, "MethodNotAllowed"),
            ("GET", "/api/check/private", 422, "ValidationError"),
            ("GET", "/api/check/1", 500, "InternalServerError"),
        ]:
            response = await client.request(method, path)
            assert response.status_code == status
            body = response.json()
            assert body.keys() == {"result", "error_type", "error_message"}
            assert body["result"] is False
            assert body["error_type"] == kind
            assert body["error_message"]
            assert "private" not in response.text
            if status == 405:
                assert response.headers["Allow"] == "GET"
    assert "RuntimeError" in caplog.text
    assert "private" not in caplog.text
