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


RESUME_TEXT = """Priya Sharma
priya@rolefizz.local | +91 90000 00000

SUMMARY
Backend engineer with experience building Python services.

EXPERIENCE
- Built an async FastAPI service handling 50000 requests per day.
- Reduced p95 latency by 40% through query optimization.
- Led a team of 3 engineers to deliver an internal tool.

PROJECTS
- Designed a document pipeline that processed 1200 files daily.

EDUCATION
B.Tech in Computer Science, Demo University.

SKILLS
Python, FastAPI, PostgreSQL, Redis
"""


def make_pdf(text: str = RESUME_TEXT) -> bytes:
    """Render plain text into a real, text-extractable PDF."""
    import io

    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    page = canvas.Canvas(buffer, pagesize=A4)
    y = 800
    for line in text.split("\n"):
        page.drawString(40, y, line)
        y -= 14
        if y < 40:
            page.showPage()
            y = 800
    page.save()
    return buffer.getvalue()
