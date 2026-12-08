"""Razorpay integration: order creation, payment signature and webhook HMAC.

Only the parts needed for the prototype: create a test-mode order in paise,
verify a checkout signature, and verify + record webhook events idempotently.
"""

from __future__ import annotations

import hashlib
import hmac

import httpx

from app.core.config import Settings
from app.core.logging import get_logger

logger = get_logger(__name__)

RAZORPAY_API = "https://api.razorpay.com/v1"


class RazorpayError(RuntimeError):
    pass


class RazorpayClient:
    def __init__(self, settings: Settings) -> None:
        self._key_id = settings.razorpay_key_id
        self._key_secret = settings.razorpay_key_secret
        self._webhook_secret = settings.razorpay_webhook_secret
        if not self._key_id or not self._key_secret:
            raise RazorpayError("Razorpay keys are not configured")

    @property
    def key_id(self) -> str:
        return self._key_id

    async def create_order(
        self, *, amount_paise: int, receipt: str, notes: dict[str, str] | None = None
    ) -> dict[str, str]:
        payload = {
            "amount": amount_paise,
            "currency": "INR",
            "receipt": receipt,
            "payment_capture": 1,
            "notes": notes or {},
        }
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(
                f"{RAZORPAY_API}/orders",
                json=payload,
                auth=(self._key_id, self._key_secret),
            )
        if response.status_code >= 300:
            logger.warning("razorpay_order_failed", status=response.status_code)
            raise RazorpayError("Could not create Razorpay order")
        body = response.json()
        order_id = body.get("id")
        if not isinstance(order_id, str):
            raise RazorpayError("Razorpay response missing order id")
        return {"razorpay_order_id": order_id, "key_id": self._key_id}

    def verify_payment_signature(
        self, *, razorpay_order_id: str, razorpay_payment_id: str, razorpay_signature: str
    ) -> bool:
        message = f"{razorpay_order_id}|{razorpay_payment_id}".encode()
        expected = hmac.new(self._key_secret.encode(), message, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, razorpay_signature)

    def verify_webhook(self, body: bytes, signature: str) -> bool:
        if not self._webhook_secret:
            return False
        expected = hmac.new(self._webhook_secret.encode(), body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature)


def sign_payment(key_secret: str, *, razorpay_order_id: str, razorpay_payment_id: str) -> str:
    """Test/dev helper: produce the signature Razorpay would send."""
    message = f"{razorpay_order_id}|{razorpay_payment_id}".encode()
    return hmac.new(key_secret.encode(), message, hashlib.sha256).hexdigest()


def sign_webhook(webhook_secret: str, body: bytes) -> str:
    return hmac.new(webhook_secret.encode(), body, hashlib.sha256).hexdigest()
