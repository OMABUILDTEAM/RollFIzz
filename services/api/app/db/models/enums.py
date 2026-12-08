"""SQLAlchemy mappings for the Postgres enums created by migration 0001.

The database owns the enum types, so every ENUM here uses
``create_type=False`` and never tries to emit ``CREATE TYPE``.
"""

from __future__ import annotations

from sqlalchemy.dialects.postgresql import ENUM

USER_ROLE = ENUM(
    "student",
    "interviewer",
    "admin",
    "college",
    name="user_role",
    create_type=False,
)

RESUME_SOURCE = ENUM("upload", "scratch", name="resume_source", create_type=False)

ORDER_STATUS = ENUM("pending", "paid", "failed", "refunded", name="order_status", create_type=False)

ENTITLEMENT_SOURCE = ENUM(
    "payment", "sponsored_seat", "retry", name="entitlement_source", create_type=False
)

ENTITLEMENT_STATUS = ENUM(
    "available", "consumed", "revoked", name="entitlement_status", create_type=False
)

OUTBOX_STATUS = ENUM("pending", "sent", "failed", name="outbox_status", create_type=False)
