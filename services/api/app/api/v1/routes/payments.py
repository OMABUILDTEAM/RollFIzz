from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy import select

from app.api.deps import SessionDep, require_roles
from app.core.config import Settings
from app.core.errors import AppError, not_found
from app.core.logging import get_logger
from app.core.security import CurrentUser
from app.db.models import Order, PaymentEvent
from app.schemas.resume import OrderResponse, PaymentVerifyRequest, PaymentVerifyResponse
from app.services.razorpay import RazorpayClient, RazorpayError

router = APIRouter(prefix="/payments", tags=["payments"])
logger = get_logger(__name__)

StudentUser = Annotated[CurrentUser, Depends(require_roles("student"))]


def _settings(request: Request) -> Settings:
    return request.app.state.settings


@router.post("/orders", status_code=201, response_model=OrderResponse)
async def create_order(request: Request, session: SessionDep, user: StudentUser) -> OrderResponse:
    """Create a test-mode Razorpay order in paise.

    Without Razorpay keys the endpoint returns a clearly labelled stub so the
    frontend can still build the checkout flow locally.
    """
    settings = _settings(request)
    order = Order(
        id=uuid.uuid4(),
        student_id=user.id,
        amount_paise=settings.razorpay_amount_paise,
        currency="INR",
        status="pending",
        receipt=f"rolefizz_{uuid.uuid4().hex[:12]}",
    )

    if not settings.razorpay_enabled:
        order.razorpay_order_id = f"stub_{order.id.hex[:16]}"
        session.add(order)
        await session.commit()
        return OrderResponse(
            order_id=str(order.id),
            razorpay_order_id=order.razorpay_order_id,
            key_id=None,
            amount_paise=order.amount_paise,
            currency=order.currency,
            status=order.status,
            stub=True,
        )

    client = RazorpayClient(settings)
    try:
        created = await client.create_order(
            amount_paise=order.amount_paise,
            receipt=order.receipt or "",
            notes={"student_id": str(user.id), "order_id": str(order.id)},
        )
    except RazorpayError as exc:
        raise AppError("payment_unavailable", "Could not start checkout.", 502) from exc

    order.razorpay_order_id = created["razorpay_order_id"]
    session.add(order)
    await session.commit()

    return OrderResponse(
        order_id=str(order.id),
        razorpay_order_id=order.razorpay_order_id,
        key_id=created["key_id"],
        amount_paise=order.amount_paise,
        currency=order.currency,
        status=order.status,
        stub=False,
    )


@router.get("/orders/{order_id}", response_model=OrderResponse)
async def get_order(
    request: Request, session: SessionDep, user: StudentUser, order_id: uuid.UUID
) -> OrderResponse:
    settings = _settings(request)
    order = await session.get(Order, order_id)
    if order is None or order.student_id != user.id:
        raise not_found("Order not found")
    return OrderResponse(
        order_id=str(order.id),
        razorpay_order_id=order.razorpay_order_id,
        key_id=settings.razorpay_key_id or None,
        amount_paise=order.amount_paise,
        currency=order.currency,
        status=order.status,
        stub=not settings.razorpay_enabled,
    )


@router.post("/verify", response_model=PaymentVerifyResponse)
async def verify_payment(
    request: Request, session: SessionDep, user: StudentUser, payload: PaymentVerifyRequest
) -> PaymentVerifyResponse:
    """Verify the checkout signature and mark the order paid."""
    settings = _settings(request)
    try:
        order_id = uuid.UUID(payload.order_id)
    except ValueError as exc:
        raise AppError("validation_error", "Invalid order id", 422) from exc

    order = await session.get(Order, order_id)
    if order is None or order.student_id != user.id:
        raise not_found("Order not found")

    if not settings.razorpay_enabled:
        raise AppError(
            "payment_unavailable", "Razorpay is not configured in this environment.", 503
        )

    client = RazorpayClient(settings)
    verified = client.verify_payment_signature(
        razorpay_order_id=payload.razorpay_order_id,
        razorpay_payment_id=payload.razorpay_payment_id,
        razorpay_signature=payload.razorpay_signature,
    )
    if not verified:
        raise AppError("payment_invalid", "Payment signature could not be verified.", 400)

    order.status = "paid"
    await session.commit()
    return PaymentVerifyResponse(order_id=str(order.id), status=order.status, verified=True)


@router.post("/webhook", status_code=200)
async def razorpay_webhook(
    request: Request,
    session: SessionDep,
    x_razorpay_signature: Annotated[str | None, Header()] = None,
) -> dict[str, str]:
    """HMAC-verified webhook. Insert-first so replays are no-ops."""
    settings = _settings(request)
    body = await request.body()

    if not settings.razorpay_webhook_secret:
        raise AppError("webhook_invalid", "Webhook secret is not configured.", 503)
    if not x_razorpay_signature:
        raise AppError("webhook_invalid", "Missing signature header.", 400)

    client = RazorpayClient(settings)
    if not client.verify_webhook(body, x_razorpay_signature):
        raise AppError("webhook_invalid", "Signature verification failed.", 400)

    payload: dict[str, Any] = await _json_body(body)
    event_id = str(payload.get("id") or payload.get("event_id") or "")
    event_type = str(payload.get("event") or "unknown")
    if not event_id:
        raise AppError("webhook_invalid", "Webhook payload has no event id.", 400)

    existing = (
        await session.execute(
            select(PaymentEvent).where(PaymentEvent.razorpay_event_id == event_id)
        )
    ).scalar_one_or_none()
    if existing is not None:
        return {"status": "duplicate", "event_id": event_id}

    order_ref = _order_reference(payload)
    order_id: uuid.UUID | None = None
    if order_ref:
        order = (
            await session.execute(select(Order).where(Order.razorpay_order_id == order_ref))
        ).scalar_one_or_none()
        if order is not None:
            order_id = order.id
            if event_type == "payment.captured":
                order.status = "paid"
            elif event_type == "payment.failed":
                order.status = "failed"

    session.add(
        PaymentEvent(
            razorpay_event_id=event_id,
            event_type=event_type,
            order_id=order_id,
            payload=payload,
            signature_verified=True,
        )
    )
    await session.commit()

    return {"status": "accepted", "event_id": event_id}


async def _json_body(body: bytes) -> dict[str, Any]:
    import json

    try:
        parsed = json.loads(body or b"{}")
    except json.JSONDecodeError as exc:
        raise AppError("webhook_invalid", "Webhook body is not valid JSON.", 400) from exc
    if not isinstance(parsed, dict):
        raise AppError("webhook_invalid", "Webhook body must be an object.", 400)
    return parsed


def _order_reference(payload: dict[str, Any]) -> str | None:
    payload_block = payload.get("payload")
    if not isinstance(payload_block, dict):
        return None
    payment = payload_block.get("payment")
    if not isinstance(payment, dict):
        return None
    entity = payment.get("entity")
    if not isinstance(entity, dict):
        return None
    value = entity.get("order_id")
    return value if isinstance(value, str) else None
