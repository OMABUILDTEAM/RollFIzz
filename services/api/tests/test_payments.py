"""Razorpay test-mode order, signature verification and webhook idempotency."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator

import asyncpg
import pytest

from app.core.config import Settings
from tests import helpers

WEBHOOK_SECRET = "whsec_test_rolefizz"
KEY_SECRET = "rzp_test_secret"


@pytest.fixture(autouse=True)
async def clean_orders(database: str) -> AsyncIterator[None]:
    conn = await asyncpg.connect(helpers.raw_database_url())
    try:
        await conn.execute("DELETE FROM payment_events WHERE order_id IS NULL")
        await conn.execute("DELETE FROM payment_events")
        await conn.execute("DELETE FROM orders WHERE student_id = $1", helpers.STUDENT_ID)
        yield
        await conn.execute("DELETE FROM payment_events")
        await conn.execute("DELETE FROM orders WHERE student_id = $1", helpers.STUDENT_ID)
    finally:
        await conn.close()


async def _app_with(settings: Settings, overrides: dict[str, object]) -> object:
    """Build a second app instance with Razorpay configured."""
    from app.factory import create_app

    configured = settings.model_copy(update=overrides)
    return create_app(configured)


@pytest.fixture
async def paid_client(
    client, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[object]:
    """Client wired to an app where Razorpay test credentials exist.

    The outbound HTTP call is stubbed so tests never touch the network; the
    signature and webhook crypto under test are the real implementations.
    """
    from httpx import ASGITransport, AsyncClient

    from app.services import razorpay

    async def fake_create_order(self, *, amount_paise, receipt, notes=None):  # type: ignore[no-untyped-def]
        return {
            "razorpay_order_id": f"order_test_{receipt[-12:]}",
            "key_id": self.key_id,
        }

    monkeypatch.setattr(razorpay.RazorpayClient, "create_order", fake_create_order, raising=True)

    app = await _app_with(
        settings,
        {
            "razorpay_key_id": "rzp_test_key",
            "razorpay_key_secret": KEY_SECRET,
            "razorpay_webhook_secret": WEBHOOK_SECRET,
        },
    )
    async with app.router.lifespan_context(app):  # type: ignore[attr-defined]
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as http:
            yield http


async def test_stub_order_when_razorpay_not_configured(client) -> None:
    response = await client.post(
        "/api/v1/payments/orders", headers=helpers.auth_header(helpers.STUDENT_ID)
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["stub"] is True
    assert body["currency"] == "INR"
    assert body["amount_paise"] == 49900
    assert body["status"] == "pending"
    assert body["razorpay_order_id"].startswith("stub_")


async def test_order_amount_is_in_paise(client) -> None:
    response = await client.post(
        "/api/v1/payments/orders", headers=helpers.auth_header(helpers.STUDENT_ID)
    )
    total = response.json()["amount_paise"]
    assert isinstance(total, int)
    assert total == 499 * 100


async def test_get_order_returns_owned_order(client) -> None:
    created = await client.post(
        "/api/v1/payments/orders", headers=helpers.auth_header(helpers.STUDENT_ID)
    )
    order_id = created.json()["order_id"]

    fetched = await client.get(
        f"/api/v1/payments/orders/{order_id}",
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )
    assert fetched.status_code == 200
    assert fetched.json()["order_id"] == order_id


async def test_get_order_hides_other_students_orders(client) -> None:
    created = await client.post(
        "/api/v1/payments/orders", headers=helpers.auth_header(helpers.STUDENT_ID)
    )
    order_id = created.json()["order_id"]

    response = await client.get(
        f"/api/v1/payments/orders/{order_id}",
        headers=helpers.auth_header(helpers.INTERVIEWER_ID),
    )
    assert response.status_code == 403


async def test_orders_require_student_role(client) -> None:
    response = await client.post(
        "/api/v1/payments/orders", headers=helpers.auth_header(helpers.ADMIN_ID)
    )
    assert response.status_code == 403


async def test_verify_returns_503_without_razorpay(client) -> None:
    created = await client.post(
        "/api/v1/payments/orders", headers=helpers.auth_header(helpers.STUDENT_ID)
    )

    response = await client.post(
        "/api/v1/payments/verify",
        json={
            "order_id": created.json()["order_id"],
            "razorpay_order_id": created.json()["razorpay_order_id"],
            "razorpay_payment_id": "pay_test_1",
            "razorpay_signature": "deadbeef",
        },
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "payment_unavailable"


async def test_verify_accepts_valid_signature(paid_client) -> None:
    from httpx import AsyncClient

    client: AsyncClient = paid_client  # type: ignore[assignment]
    created = await client.post(
        "/api/v1/payments/orders", headers=helpers.auth_header(helpers.STUDENT_ID)
    )
    order = created.json()
    assert order["stub"] is False

    from app.services.razorpay import sign_payment

    signature = sign_payment(
        KEY_SECRET,
        razorpay_order_id=order["razorpay_order_id"],
        razorpay_payment_id="pay_test_ok",
    )

    response = await client.post(
        "/api/v1/payments/verify",
        json={
            "order_id": order["order_id"],
            "razorpay_order_id": order["razorpay_order_id"],
            "razorpay_payment_id": "pay_test_ok",
            "razorpay_signature": signature,
        },
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )

    assert response.status_code == 200, response.text
    assert response.json()["verified"] is True
    assert response.json()["status"] == "paid"

    fetched = await client.get(
        f"/api/v1/payments/orders/{order['order_id']}",
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )
    assert fetched.json()["status"] == "paid"


async def test_verify_rejects_bad_signature(paid_client) -> None:
    from httpx import AsyncClient

    client: AsyncClient = paid_client  # type: ignore[assignment]
    created = await client.post(
        "/api/v1/payments/orders", headers=helpers.auth_header(helpers.STUDENT_ID)
    )
    order = created.json()

    response = await client.post(
        "/api/v1/payments/verify",
        json={
            "order_id": order["order_id"],
            "razorpay_order_id": order["razorpay_order_id"],
            "razorpay_payment_id": "pay_test_bad",
            "razorpay_signature": "0" * 64,
        },
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "payment_invalid"


def _webhook_body(event_id: str, order_ref: str, event: str = "payment.captured") -> bytes:
    return json.dumps(
        {
            "id": event_id,
            "event": event,
            "payload": {"payment": {"entity": {"order_id": order_ref}}},
        }
    ).encode()


async def test_webhook_rejects_missing_signature(paid_client) -> None:
    from httpx import AsyncClient

    client: AsyncClient = paid_client  # type: ignore[assignment]

    response = await client.post(
        "/api/v1/payments/webhook", content=_webhook_body("evt_1", "order_x")
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "webhook_invalid"


async def test_webhook_rejects_bad_signature(paid_client) -> None:
    from httpx import AsyncClient

    client: AsyncClient = paid_client  # type: ignore[assignment]

    response = await client.post(
        "/api/v1/payments/webhook",
        content=_webhook_body("evt_1", "order_x"),
        headers={"X-Razorpay-Signature": "not-a-real-signature"},
    )
    assert response.status_code == 400


async def test_webhook_marks_order_paid_and_is_idempotent(paid_client) -> None:
    from httpx import AsyncClient

    from app.services.razorpay import sign_webhook

    client: AsyncClient = paid_client  # type: ignore[assignment]
    created = await client.post(
        "/api/v1/payments/orders", headers=helpers.auth_header(helpers.STUDENT_ID)
    )
    order = created.json()

    body = _webhook_body("evt_capture_1", order["razorpay_order_id"])
    headers = {"X-Razorpay-Signature": sign_webhook(WEBHOOK_SECRET, body)}

    first = await client.post("/api/v1/payments/webhook", content=body, headers=headers)
    assert first.status_code == 200
    assert first.json()["status"] == "accepted"

    replay = await client.post("/api/v1/payments/webhook", content=body, headers=headers)
    assert replay.status_code == 200
    assert replay.json()["status"] == "duplicate"

    fetched = await client.get(
        f"/api/v1/payments/orders/{order['order_id']}",
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )
    assert fetched.json()["status"] == "paid"


async def test_webhook_requires_secret_configured(client) -> None:
    body = _webhook_body("evt_no_secret", "order_y")

    response = await client.post(
        "/api/v1/payments/webhook",
        content=body,
        headers={"X-Razorpay-Signature": "whatever"},
    )

    assert response.status_code == 503


async def test_webhook_rejects_payload_without_event_id(paid_client) -> None:
    from httpx import AsyncClient

    from app.services.razorpay import sign_webhook

    client: AsyncClient = paid_client  # type: ignore[assignment]
    body = json.dumps({"event": "payment.captured"}).encode()

    response = await client.post(
        "/api/v1/payments/webhook",
        content=body,
        headers={"X-Razorpay-Signature": sign_webhook(WEBHOOK_SECRET, body)},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "webhook_invalid"


async def test_payment_event_is_recorded_once(database: str, paid_client) -> None:
    from httpx import AsyncClient

    from app.services.razorpay import sign_webhook

    client: AsyncClient = paid_client  # type: ignore[assignment]
    body = _webhook_body("evt_recorded", "order_unknown")
    headers = {"X-Razorpay-Signature": sign_webhook(WEBHOOK_SECRET, body)}

    await client.post("/api/v1/payments/webhook", content=body, headers=headers)
    await client.post("/api/v1/payments/webhook", content=body, headers=headers)

    conn = await asyncpg.connect(helpers.raw_database_url())
    try:
        count = await conn.fetchval(
            "SELECT count(*) FROM payment_events WHERE razorpay_event_id = $1",
            "evt_recorded",
        )
        assert count == 1
        verified = await conn.fetchval(
            "SELECT signature_verified FROM payment_events WHERE razorpay_event_id = $1",
            "evt_recorded",
        )
        assert verified is True
    finally:
        await conn.close()


async def test_order_id_must_be_uuid(client) -> None:
    response = await client.get(
        "/api/v1/payments/orders/not-a-uuid",
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
