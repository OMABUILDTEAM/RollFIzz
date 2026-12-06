"""Shared constants and token helpers for the test suite."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt

TEST_JWT_SECRET = "rolefizz-test-secret-at-least-32-bytes-long"

STUDENT_ID = UUID("00000000-0000-0000-0000-000000000001")
INTERVIEWER_ID = UUID("00000000-0000-0000-0000-000000000002")
ADMIN_ID = UUID("00000000-0000-0000-0000-000000000003")
COLLEGE_USER_ID = UUID("00000000-0000-0000-0000-000000000004")
COLLEGE_ID = UUID("00000000-0000-0000-0000-0000000000c0")

DEFAULT_DATABASE_URL = "postgresql+asyncpg://postgres@127.0.0.1:55432/postgres"


def database_url() -> str:
    """Prefer an explicit test URL so CI can point at a service container."""
    return os.getenv("TEST_DATABASE_URL") or os.getenv("DATABASE_URL") or DEFAULT_DATABASE_URL


def raw_database_url() -> str:
    return database_url().replace("postgresql+asyncpg://", "postgresql://", 1)


def mint_token(
    user_id: UUID,
    *,
    secret: str = TEST_JWT_SECRET,
    lifetime: timedelta = timedelta(hours=1),
    audience: str = "authenticated",
) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": str(user_id),
            "aud": audience,
            "role": "authenticated",
            "iat": now,
            "exp": now + lifetime,
            "email": f"{user_id}@rolefizz.test",
        },
        secret,
        algorithm="HS256",
    )


def auth_header(
    user_id: UUID,
    *,
    secret: str = TEST_JWT_SECRET,
    lifetime: timedelta = timedelta(hours=1),
) -> dict[str, str]:
    return {"Authorization": f"Bearer {mint_token(user_id, secret=secret, lifetime=lifetime)}"}
