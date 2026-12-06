from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel

from app.core.errors import AppError, error_payload, register_exception_handlers


def test_error_payload_shape() -> None:
    payload = error_payload("forbidden", "Nope", {"reason": "role"}, "req_123")

    assert payload == {
        "error": {
            "code": "forbidden",
            "message": "Nope",
            "details": {"reason": "role"},
            "request_id": "req_123",
        }
    }


async def test_404_uses_error_envelope(client) -> None:
    response = await client.get("/does-not-exist")

    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "not_found"
    assert body["error"]["request_id"].startswith("req_")


async def test_request_id_header_is_echoed(client) -> None:
    response = await client.get("/healthz", headers={"X-Request-ID": "req_client_supplied"})

    assert response.headers["X-Request-ID"] == "req_client_supplied"


async def test_auth_error_includes_www_authenticate(client) -> None:
    response = await client.get("/api/v1/me")

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert response.json()["error"]["code"] == "unauthorized"


@pytest.fixture
async def validation_client() -> AsyncIterator[AsyncClient]:
    app = FastAPI()
    register_exception_handlers(app)

    class Payload(BaseModel):
        count: int

    @app.post("/echo")
    async def echo(payload: Payload) -> dict[str, int]:
        return {"count": payload.count}

    @app.get("/boom")
    async def boom() -> None:
        raise AppError("teapot", "Short and stout", 418, {"kettle": True})

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as http:
        yield http


async def test_validation_error_envelope(validation_client: AsyncClient) -> None:
    response = await validation_client.post("/echo", json={"count": "many"})

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["details"]["fields"]
    assert body["error"]["details"]["fields"][0]["loc"] == "body.count"


async def test_app_error_handler_preserves_status_and_details(
    validation_client: AsyncClient,
) -> None:
    response = await validation_client.get("/boom", headers={"X-Request-ID": "req_teapot"})

    assert response.status_code == 418
    body = response.json()
    assert body["error"]["code"] == "teapot"
    assert body["error"]["details"] == {"kettle": True}
    assert body["error"]["request_id"] == "req_teapot"


async def test_method_not_allowed_envelope(client) -> None:
    response = await client.post("/healthz")

    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"
